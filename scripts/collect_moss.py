"""모스(moss.events) 이벤트 수집기 → data/raw/raw_kr_event_<날짜>_moss.jsonl (공통 이벤트 형식, docs/events_schema.md)

    .venv/bin/python scripts/collect_moss.py              # 첫 화면의 이벤트 + 각 이벤트 페이지
    .venv/bin/python scripts/collect_moss.py --max 40     # 이벤트 페이지 최대 40개만

- 모스: 인스타 글을 모아 보여 주는 DIY·인디·언더그라운드 이벤트 캘린더 (VISLA 2026-12-21 기획자 인터뷰).
- robots.txt: 전체 허용, /api·/admin·/auth·/settings·/e/new 등은 막힘 → 이 수집기는 첫 화면('/')과 이벤트 페이지
  ('/e/<uuid>')만 읽는다(ALLOWED_PATH). 공개 API(/api)는 쓰지 않는다. 사이트맵에는 이벤트 주소가 없다.
- 페이지는 Next.js 화면이라 이벤트 자료가 self.__next_f.push([...]) 조각 안 JSON 으로 들어 있다:
  제목·start_on·start_time·event_venue_entries(장소)·event_lineup_entries(출연)·event_url(원래 인스타 글).
  설명(description)이 '$30' 같은 참조면 같은 흐름의 '30:T<길이>,<본문>' 줄에서 읽고, 본문에서 가격·티켓 링크를 뽑는다.
- 전시·워크숍·마켓 같은 음악 아닌 행사와 출연진 없는 긴 기간 행사(전시 기간 등)는 뺀다.
- kind: 파티 낱말(파티·DJ·레이브 …)이 있으면 파티, 공연 낱말만 있으면 공연, 둘 다 없으면 파티(모스는 파티 출처).
- 장소는 우리 공연장 대표 이름(venue_xref)과 짝짓고, 못 찾은 장소는 data/raw/state/moss_new_venues.json 에
  '새 장소 후보'로 센다(횟수·처음 본 날·예시 주소 3개).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date as Date
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

import event_schema as es
import run_log
from artist_xref import load_xref

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
NEW_VENUES = RAW_DIR / "state" / "moss_new_venues.json"
KST = timezone(timedelta(hours=9))
USER_AGENT = "gigle-research/0.1 (+https://github.com/leegmyung/gigle-research)"
SOURCE = "moss"
BASE = "https://moss.events"
TIMEOUT_SEC = 30
MAX_EVENT_PAGES = 80
MAX_RANGE_DAYS = 3          # 출연진 없이 이보다 긴 기간이면 전시·시즌 행사로 보고 뺀다
EXAMPLES_PER_VENUE = 3

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
ALLOWED_PATH = re.compile(rf"^/(?:e/{UUID})?$")
PUSH = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')
EVENT_START = re.compile(rf'\{{"id":"{UUID}","created_by_user_id"')
LINK = re.compile(rf'href="/e/({UUID})"')
URL = re.compile(r"https?://[^\s\"'<>)\]]+")
NOT_TICKET_HOSTS = ("instagram.com", "facebook.com", "youtube.com", "youtu.be", "supabase.co")


# ---------- 페이지 읽기 ----------

def rsc_stream(html: str) -> str:
    """self.__next_f.push([1, "…"]) 조각들을 이어 붙인 화면 자료 흐름."""
    parts = []
    for raw in PUSH.findall(html or ""):
        try:
            parts.append(json.loads(raw))
        except ValueError:
            continue
    return "".join(parts)


def stream_events(stream: str) -> list:
    """흐름 안 이벤트 객체들 (같은 번호는 한 번)."""
    dec, out, seen = json.JSONDecoder(), [], set()
    for m in EVENT_START.finditer(stream):
        try:
            obj, _ = dec.raw_decode(stream, m.start())
        except ValueError:
            continue
        if obj.get("id") not in seen:
            seen.add(obj.get("id"))
            out.append(obj)
    return out


def resolve_text(stream: str, value) -> str:
    """'$30' 같은 참조 → 흐름의 '30:T<16진 바이트 길이>,<본문>'. 참조가 아니면 그대로, 없으면 ''."""
    if not isinstance(value, str):
        return ""
    if not re.fullmatch(r"\$[0-9a-f]+", value):
        return value
    m = re.search(r"(?:^|\n|\])" + re.escape(value[1:]) + r":T([0-9a-f]+),", stream)
    if not m:
        return ""
    return stream[m.end():].encode("utf-8")[:int(m.group(1), 16)].decode("utf-8", "ignore")


def event_links(html: str) -> list:
    return list(dict.fromkeys(LINK.findall(html or "")))


def ticket_link(text: str) -> Optional[str]:
    """본문의 첫 링크 중 인스타·유튜브 같은 SNS·그림 주소가 아닌 것 (예매·신청 폼 링크)."""
    for url in URL.findall(text or ""):
        url = url.rstrip(".,;")
        if not any(h in url for h in NOT_TICKET_HOSTS):
            return url
    return None


# ---------- 공통 형식으로 ----------

def _range_days(ev: dict) -> int:
    try:
        return (Date.fromisoformat(ev["end_on"]) - Date.fromisoformat(ev["start_on"])).days
    except (KeyError, TypeError, ValueError):
        return 0


def _ordered_names(entries) -> list:
    rows = sorted((e for e in entries or [] if (e.get("name") or "").strip()), key=lambda e: e.get("position") or 0)
    return [e["name"].strip() for e in rows]


def _match_venue(entries, matcher) -> tuple:
    """첫 장소를 짝짓는다. 모스가 공식 이름(venueNameKo·venueNameEn)을 붙여 둔 장소는 그 이름부터 본다."""
    rows = sorted((e for e in entries or [] if (e.get("name") or "").strip()), key=lambda e: e.get("position") or 0)
    if not rows:
        return matcher.match("")
    first = rows[0]
    for name in (first.get("venueNameKo"), first.get("venueNameEn")):
        if name and name.strip():
            key, known = matcher.match(name.strip())
            if known:
                return key, known
    return matcher.match(first["name"].strip())


def to_event(ev: dict, desc: str, matcher, key_of: Callable, at: str) -> Optional[dict]:
    """모스 이벤트 객체 → 공통 형식 한 줄. 날짜 없음·음악 아닌 행사·출연진 없는 긴 기간 행사는 None."""
    title = (ev.get("title") or "").strip()
    if not ev.get("start_on") or not title:
        return None
    names = _ordered_names(ev.get("event_lineup_entries"))
    if es.is_non_music(title, desc) or (not names and _range_days(ev) > MAX_RANGE_DAYS):
        return None
    venues = _ordered_names(ev.get("event_venue_entries"))
    venue_key, known = _match_venue(ev.get("event_venue_entries"), matcher)
    page = f"{BASE}/e/{ev['id']}"
    urls = [page] + ([ev["event_url"]] if ev.get("event_url") else [])
    return {"source": SOURCE, "source_id": ev["id"], "kind": es.classify_kind(title, desc, default=es.KIND_PARTY),
            "title": title, "date": ev["start_on"],
            "end_date": ev.get("end_on") if ev.get("end_on") and ev.get("end_on") != ev["start_on"] else None,
            "start_time": es.norm_time(ev.get("start_time")), "venue_key": venue_key,
            "venue_name": venues[0] if venues else "", "venue_known": known, "venues_all": venues,
            "lineup": [key_of(n) for n in names], "lineup_names": names,
            "ticket_url": ticket_link(desc), "price": es.parse_price(desc), "source_urls": urls,
            "first_seen": at, "updated": at}


def new_venue_candidates(events: list, prev: dict, today: str) -> dict:
    """우리 공연장 표에 없는 장소 → {이름: {count, first_seen, examples}} (이전 기록에 더함)."""
    out = {k: {**v, "examples": list(v.get("examples", []))} for k, v in (prev or {}).items()}
    for e in events:
        name = e.get("venue_name")
        if not name or e.get("venue_known"):
            continue
        rec = out.setdefault(name, {"count": 0, "first_seen": today, "examples": []})
        rec["count"] += 1
        url = (e.get("source_urls") or [""])[0]
        if url and url not in rec["examples"] and len(rec["examples"]) < EXAMPLES_PER_VENUE:
            rec["examples"].append(url)
    return out


# ---------- 받기 ----------

def fetch(path: str) -> str:
    if not ALLOWED_PATH.match(path):
        raise ValueError(f"robots 규칙상 읽지 않는 주소: {path}")
    req = urllib.request.Request(BASE + path, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
        return resp.read().decode("utf-8", "replace")


def collect(max_pages: int, matcher, key_of: Callable, at: str) -> tuple:
    """첫 화면 → 이벤트 번호들 → 각 페이지(본문 포함). 페이지를 못 읽으면 첫 화면의 객체(본문 없음)로 대신."""
    home = fetch("/")
    from_home = {e["id"]: e for e in stream_events(rsc_stream(home))}
    ids = list(dict.fromkeys(event_links(home) + list(from_home)))[:max_pages]
    events, skipped, failed = [], 0, 0
    for eid in ids:
        ev, desc = from_home.get(eid), ""
        try:
            stream = rsc_stream(fetch(f"/e/{eid}"))
            page_ev = next((e for e in stream_events(stream) if e.get("id") == eid), None)
            if page_ev:
                ev, desc = page_ev, resolve_text(stream, page_ev.get("description"))
        except (urllib.error.URLError, TimeoutError, ValueError) as err:
            failed += 1
            print(f"  ⚠️ {eid}: {err}", file=sys.stderr)
        row = to_event(ev, desc, matcher, key_of, at) if ev else None
        if row:
            events.append(row)
        else:
            skipped += 1
    return events, {"links": len(ids), "kept": len(events), "skipped_non_music_or_no_date": skipped, "page_failed": failed}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--max", type=int, default=MAX_EVENT_PAGES, help="이벤트 페이지 최대 수")
    args = ap.parse_args()
    now = datetime.now(KST)
    day, at = now.date().isoformat(), now.isoformat(timespec="seconds")
    matcher = es.VenueMatcher.load()
    index = load_xref()
    try:
        events, counts = collect(args.max, matcher, lambda n: es.team_key(n, index), at)
    except (urllib.error.URLError, TimeoutError) as err:
        print(f"⚠️ 모스 첫 화면을 못 읽음: {err}", file=sys.stderr)
        sys.exit(1)
    out = RAW_DIR / f"raw_kr_event_{day}_{SOURCE}.jsonl"
    es.write_raw_events(out, events)
    try:
        prev = json.loads(NEW_VENUES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prev = {}
    venues = new_venue_candidates(events, prev, day)
    NEW_VENUES.parent.mkdir(parents=True, exist_ok=True)
    NEW_VENUES.write_text(json.dumps(venues, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    run_log.record_run(SOURCE, "raw_kr_event", len(events), day)
    kinds = {k: sum(e["kind"] == k for e in events) for k in (es.KIND_GIG, es.KIND_PARTY)}
    print(f"모스: 링크 {counts['links']} · 남김 {counts['kept']} (공연 {kinds['공연']} / 파티 {kinds['파티']}) · "
          f"뺌 {counts['skipped_non_music_or_no_date']} · 페이지 실패 {counts['page_failed']} · "
          f"공연장 짝 {sum(e['venue_known'] for e in events)}/{len(events)} · 새 장소 후보 누적 {len(venues)}곳 → {out.name}")


if __name__ == "__main__":
    main()
