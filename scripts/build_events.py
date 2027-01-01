"""공연·파티 한 줄 표 만들기 → docs/data/events.parquet + docs/data/events_upcoming.json (오늘~90일)

    .venv/bin/python scripts/build_events.py                 # 오늘 기준
    .venv/bin/python scripts/build_events.py --today 2026-12-30 --days 90

읽는 것 (모두 data/raw/, 커밋 안 함)
- raw_kr_gig_*.csv: 인디고·인디스트릿·KOPIS·상상마당·지역·페스티벌 공연 원본 (한 줄 = 공연 하나의 출연 팀 하나)
- raw_press_*.csv 의 pick_label = venue_lineup: 공연장 인스타 라인업 공지 (event_date 가 있는 것 —
  빈 날짜는 state/insta_caption_dates.json(insta_caption_dates.py, 글을 다시 열어 캡션 전체에서 뽑은 날짜)으로 채움)
- raw_kr_event_*.jsonl: 파티 수집기(collect_moss.py · collect_visla_parties.py)가 공통 형식으로 쓴 원본
- state/venue_xref.json (공연장 표기 → 대표 이름), state/artist_xref.json (팀 표기·인스타 계정 → 팀 키)
- docs/lab/data/signals.csv: 공연 갈래 신호가 이벤트 표에 얼마나 들어왔는지 맞춰 보는 데만 쓴다

하는 일 (docs/events_schema.md)
1. 출처별 후보 만들기: 같은 출처·같은 번호·같은 날은 매일 다시 받은 것이라 하나로(출연 팀 합집합, 처음·마지막 본 시각).
2. 합치기: 같은 날 + 같은 공연장(별칭 포함 대표 이름이 같음, 우리 표에 없는 장소는 이름 포함도) + (겹치는 출연 팀 1팀 이상 또는 같은 제목)이면 한 이벤트.
   잇는 관계를 따라 묶고(A~B, B~C → A·B·C), 합친 근거를 merge_reasons 에 남긴다.
3. 칸 고르기: 제목·시간·티켓 링크·가격은 출처 우선순위(SOURCE_PRIORITY) 순으로 처음 채워진 값.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import sys
import tempfile
from collections import defaultdict
from datetime import date as Date
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

import event_schema as es
import insta_caption_dates as icd
import ticket_links as tl
import venue_xref as vx
from artist_xref import load_xref

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
SIGNALS = ROOT / "docs" / "lab" / "data" / "signals.csv"
OUT_PARQUET = ROOT / "docs" / "data" / "events.parquet"
OUT_UPCOMING = ROOT / "docs" / "data" / "events_upcoming.json"
KST = timezone(timedelta(hours=9))
UPCOMING_DAYS = 90
TITLE_MAX = 120

SOURCE_PRIORITY = ["indiego", "indistreet", "sangsangmadang", "moss", "visla", "ra", "regional", "festival", "kopis", "instagram"]
TICKET_SOURCES = {"indiego", "sangsangmadang"}      # 원본 페이지가 곧 예매 페이지인 출처
NOT_WORD = re.compile(r"[\W_]+")
MIN_TITLE_CONTAIN = 6    # 제목 포함으로 이을 때 짧은 쪽 제목 최소 글자 수 (정규화 뒤)
MIN_VENUE_CONTAIN = 2    # 우리 표에 없는 장소끼리 이름 포함으로 같은 곳이라 볼 최소 글자 수
MIN_NAME_IN_TITLE = 3    # 팀 이름이 제목에 있다고 볼 최소 글자 수 ('슬'·'다운' 같은 짧은 이름은 아무 글에나 걸림)


def _rank(source: str) -> int:
    return SOURCE_PRIORITY.index(source) if source in SOURCE_PRIORITY else len(SOURCE_PRIORITY)


def _clip(text: str) -> str:
    t = " ".join((text or "").split())
    return t if len(t) <= TITLE_MAX else t[:TITLE_MAX - 1] + "…"


def _add_unique(items: list, value) -> None:
    if value and value not in items:
        items.append(value)


# ---------- 1. 출처별 후보 ----------

def read_gig_rows(raw_dir: Path = RAW_DIR) -> list:
    rows: list = []
    for path in sorted(glob.glob(str(Path(raw_dir) / "raw_kr_gig_*.csv"))):
        with open(path, encoding="utf-8", newline="") as f:
            rows.extend(csv.DictReader(f))
    return rows


def read_insta_rows(raw_dir: Path = RAW_DIR, caption_dates: Optional[dict] = None) -> list:
    """공연장 인스타 라인업 행. caption_dates(insta_caption_dates 상태)를 주면 날짜 없는 행을 캡션 전체에서 뽑은 날짜로 채운다."""
    rows: list = []
    for path in sorted(glob.glob(str(Path(raw_dir) / "raw_press_*.csv"))):
        with open(path, encoding="utf-8", newline="") as f:
            rows.extend(r for r in csv.DictReader(f) if r.get("pick_label") == "venue_lineup")
    return icd.fill_dates(rows, caption_dates) if caption_dates else rows


def _new_candidate(source: str, source_id: str, title: str, day: str, venue_text: str, matcher) -> dict:
    venue_key, known = matcher.match(venue_text)
    return {"source": source, "source_id": source_id, "kind": es.KIND_GIG, "title": _clip(title), "date": day,
            "end_date": None, "start_time": None, "venue_key": venue_key, "venue_name": vx.gig_detail(venue_text),
            "venue_known": known, "lineup": [], "ticket_url": None, "price": None, "source_urls": [],
            "first_seen": None, "updated": None}


def _seen(c: dict, at: str) -> None:
    if at:
        c["first_seen"] = min(filter(None, [c["first_seen"], at]))
        c["updated"] = max(filter(None, [c["updated"], at]))


def gig_candidates(rows: list, matcher, key_of: Callable) -> list:
    """공연 원본 행 → 후보 (출처·번호·날짜가 같으면 하나)."""
    groups: dict = {}
    for r in rows:
        day, source = (r.get("gig_date") or "").strip(), (r.get("source") or "").strip()
        sid = (r.get("source_id") or r.get("gig_url") or "").strip()
        if not day or not source or not sid:
            continue
        c = groups.get((source, sid, day))
        if c is None:
            c = groups[(source, sid, day)] = _new_candidate(source, sid, r.get("title", ""), day, r.get("venue_text", ""), matcher)
        c["start_time"] = c["start_time"] or es.norm_time(r.get("gig_time"))
        url = (r.get("gig_url") or "").strip()
        _add_unique(c["source_urls"], url)
        if source in TICKET_SOURCES and url:
            c["ticket_url"] = c["ticket_url"] or url
        if (r.get("artist_text") or "").strip():
            _add_unique(c["lineup"], key_of(r["artist_text"].strip()))
        _seen(c, r.get("collected_at", ""))
    for c in groups.values():
        c["kind"] = es.classify_kind(c["title"])
    return list(groups.values())


def insta_candidates(rows: list, matcher, by_handle: dict, key_of: Callable) -> list:
    """공연장 인스타 라인업 공지 → 후보 (글 하나·공연 날짜 하나 = 후보 하나).
    출연 팀 키: 태그 계정이 연결표에 있으면 그 팀 → 글에 적힌 이름(artist_text, 계정명과 다를 때) → '@계정'."""
    groups: dict = {}
    for r in rows:
        day, url = (r.get("event_date") or "").strip(), (r.get("url") or "").strip()
        if r.get("pick_label") != "venue_lineup" or not day or not url:
            continue
        c = groups.get((url, day))
        if c is None:
            venue = (r.get("venue_text") or r.get("outlet") or "").strip()
            c = groups[(url, day)] = _new_candidate("instagram", f"{url}#{day}", r.get("title", ""), day, venue, matcher)
            c["source_urls"] = [url]
            if venue.startswith("@") and (not c["venue_known"] or c["venue_key"].startswith("@")):
                c.update(_venue_from_post(r.get("title", ""), venue, matcher))
        _add_unique(c["lineup"], _insta_team(r, by_handle, key_of))
        _seen(c, r.get("collected_at", ""))
    for c in groups.values():
        c["kind"] = es.classify_kind(c["title"])
    return list(groups.values())


HANDLE_IN_TEXT = re.compile(r"@([A-Za-z0-9_](?:[A-Za-z0-9._]*[A-Za-z0-9_])?)")


def _venue_from_post(text: str, outlet: str, matcher) -> dict:
    """공연장 표에 없는 계정(기획사·레이블·페스티벌·파티 크루)의 글: 계정을 공연장으로 삼지 않는다.
    글에 공연장 계정이 하나만 적혀 있으면 그곳으로, 없거나 여럿이면 공연장 칸을 비운다(앱에는 안 나옴)."""
    found = set()
    for h in HANDLE_IN_TEXT.findall(text or ""):
        handle = f"@{h.lower()}"
        if handle == outlet.lower():
            continue
        rep, known = matcher.match(handle)
        if known and not rep.startswith("@"):   # 연결표가 계정을 자기 자신으로 적어 둔 것은 공연장이 아님
            found.add(rep)
    if len(found) == 1:
        rep = found.pop()
        return {"venue_key": rep, "venue_name": rep, "venue_known": True}
    return {"venue_key": "", "venue_name": "", "venue_known": False}


def _insta_team(r: dict, by_handle: dict, key_of: Callable) -> str:
    name = (r.get("artist_text") or "").strip()
    handle = (r.get("artist_handle") or name).strip().lstrip("@").lower()
    if handle and by_handle.get(handle):
        return by_handle[handle]
    if name and name.lstrip("@").lower() != handle:
        return key_of(name)
    return f"@{handle}" if handle else ""


def party_candidates(raw_events: list, matcher) -> list:
    """파티 수집기 원본(jsonl) → 후보. 매일 다시 받은 같은 이벤트는 최신 내용으로 하나, 처음 본 시각은 가장 이른 것.
    공연장은 지금의 연결표로 다시 짝짓는다(그사이 별칭이 늘었을 수 있음)."""
    latest: dict = {}
    for r in raw_events:
        if not r.get("source") or not r.get("source_id") or not r.get("date"):
            continue
        k = (r["source"], str(r["source_id"]), r["date"])
        prev = latest.get(k)
        merged = {**(prev or {}), **r}
        if prev:
            merged["first_seen"] = min(filter(None, [prev.get("first_seen"), r.get("first_seen")]), default=None)
            merged["updated"] = max(filter(None, [prev.get("updated"), r.get("updated"), r.get("first_seen")]), default=None)
        latest[k] = merged
    out = []
    for r in latest.values():
        c = _new_candidate(r["source"], str(r["source_id"]), r.get("title", ""), r["date"], r.get("venue_name", ""), matcher)
        if not c["venue_known"] and r.get("venue_known") and r.get("venue_key"):   # 수집기가 공식 이름으로 짝지은 곳
            c.update({"venue_key": r["venue_key"], "venue_known": True})
        c.update({"kind": r.get("kind") or es.KIND_PARTY, "end_date": r.get("end_date"),
                  "start_time": es.norm_time(r.get("start_time")), "lineup": list(r.get("lineup") or []),
                  "ticket_url": r.get("ticket_url"), "price": r.get("price"),
                  "source_urls": list(r.get("source_urls") or []), "first_seen": r.get("first_seen"),
                  "updated": r.get("updated") or r.get("first_seen")})
        out.append(c)
    return out


# ---------- 2. 합치기 ----------

def _title_key(title: str) -> str:
    return NOT_WORD.sub("", (title or "").lower())


def _title_contains(a: dict, b: dict) -> bool:
    """한쪽 제목(정규화 MIN_TITLE_CONTAIN자 이상)이 다른 쪽 제목 안에 통째로 있음 — 인스타 글 첫머리에 공연 이름이 적힌 경우."""
    ka, kb = _title_key(a["title"]), _title_key(b["title"])
    short, long_ = sorted((ka, kb), key=len)
    return len(short) >= MIN_TITLE_CONTAIN and short != long_ and short in long_


def _name_in_title(a: dict, b: dict) -> list:
    """한쪽 출연 팀 키(MIN_NAME_IN_TITLE자 이상, '@계정' 제외)가 다른 쪽 제목에 있음."""
    hits = []
    for x, y in ((a, b), (b, a)):
        ty = _title_key(y["title"])
        hits += [t for t in x["lineup"] if not t.startswith("@") and len(_title_key(t)) >= MIN_NAME_IN_TITLE
                 and _title_key(t) in ty]
    return list(dict.fromkeys(hits))


def _link_reason(a: dict, b: dict) -> Optional[str]:
    """같은 날·같은 공연장 두 후보를 이을 근거 (강한 것부터: 겹치는 출연 → 같은 제목 → 제목 포함 → 팀 이름이 제목에)."""
    shared = [t for t in a["lineup"] if t in set(b["lineup"])]
    if shared:
        why = f"겹치는 출연 {len(shared)}팀({', '.join(shared[:3])})"
    elif _title_key(a["title"]) and _title_key(a["title"]) == _title_key(b["title"]):
        why = "같은 제목"
    elif _title_contains(a, b):
        why = "제목 포함(한쪽 제목이 다른 쪽 글에 통째로 있음)"
    elif _name_in_title(a, b):
        why = f"출연 팀 이름이 다른 쪽 제목에 있음({', '.join(_name_in_title(a, b)[:3])})"
    else:
        return None
    venue = a["venue_key"]
    if a["venue_name"] != b["venue_name"]:
        venue += f" — 표기 '{a['venue_name']}' / '{b['venue_name']}'"
    return f"{a['source']}:{a['source_id']} + {b['source']}:{b['source_id']} — 같은 날({a['date']})·같은 공연장({venue})·{why}"


def _find(parent: list, i: int) -> int:
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i


def _combine(members: list, reasons: list) -> dict:
    members = sorted(members, key=lambda c: (_rank(c["source"]), c["source_id"]))
    first = members[0]

    def pick(field):
        return next((m[field] for m in members if m.get(field)), None)

    lineup, sources, urls = [], [], []
    for m in members:
        for t in m["lineup"]:
            _add_unique(lineup, t)
        _add_unique(sources, m["source"])
        for u in m["source_urls"]:
            _add_unique(urls, u)
    anchor = min(f"{m['source']}:{m['source_id']}" for m in members)
    return {"event_id": es.make_event_id(first["date"], first["venue_key"], anchor),
            "kind": es.KIND_PARTY if any(m["kind"] == es.KIND_PARTY for m in members) else es.KIND_GIG,
            "title": pick("title") or "", "date": first["date"],
            "end_date": max((m["end_date"] for m in members if m.get("end_date")), default=None),
            "start_time": pick("start_time"), "venue_key": first["venue_key"], "venue_name": first["venue_name"],
            "venue_known": any(m["venue_known"] for m in members), "lineup": lineup,
            "ticket_url": pick("ticket_url"), "price": pick("price"), "sources": sources, "source_urls": urls,
            "first_seen": min((m["first_seen"] for m in members if m.get("first_seen")), default=None),
            "updated": max((m["updated"] for m in members if m.get("updated")), default=None),
            "merge_reasons": reasons}


def _vkey(c: dict) -> str:
    return vx.venue_key(c["venue_key"]) or c["venue_key"]


def same_venue(a: dict, b: dict) -> bool:
    """대표 이름(정규화 키)이 같으면 같은 곳. 한쪽이라도 우리 표에 없는 장소면, 짧은 쪽 이름(MIN_VENUE_CONTAIN자 이상)이
    긴 쪽에 통째로 들어 있을 때도 같은 곳으로 본다 ('베지스' ⊂ '서대문구 홍연길 87, 1층 베지스')."""
    ka, kb = _vkey(a), _vkey(b)
    if ka == kb:
        return True
    if a["venue_known"] and b["venue_known"]:
        return False
    short, long_ = sorted((ka, kb), key=len)
    return len(short) >= MIN_VENUE_CONTAIN and short in long_


def merge_candidates(cands: list) -> list:
    """같은 날·같은 공연장(same_venue) 후보 중 겹치는 출연/같은 제목 등으로 이어진 것을 한 이벤트로."""
    buckets: dict = defaultdict(list)
    for c in cands:
        buckets[c["date"]].append(c)
    events = []
    for group in buckets.values():
        parent = list(range(len(group)))
        reasons: dict = defaultdict(list)
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                why = same_venue(group[i], group[j]) and _link_reason(group[i], group[j])
                if why and _find(parent, i) != _find(parent, j):
                    ri, rj = _find(parent, i), _find(parent, j)
                    parent[rj] = ri
                    reasons[ri] += reasons.pop(rj, []) + [why]
        clusters: dict = defaultdict(list)
        for i in range(len(group)):
            clusters[_find(parent, i)].append(group[i])
        events += [_combine(members, reasons.get(root, [])) for root, members in clusters.items()]
    return sorted(events, key=lambda e: (e["date"], e["start_time"] or "", e["venue_key"], e["event_id"]))


# ---------- 3. 숫자·출력 ----------

def _share(n: int, d: int) -> float:
    return round(n / d, 3) if d else 0.0


def stats(cands: list, events: list) -> dict:
    by_source: dict = {}
    for s in sorted({c["source"] for c in cands}, key=_rank):
        by_source[s] = {"candidates": sum(c["source"] == s for c in cands),
                        "events": sum(s in e["sources"] for e in events),
                        "only_here": sum(e["sources"] == [s] for e in events)}
    return {"before_merge": len(cands), "after_merge": len(events),
            "merged_events": sum(len(e["sources"]) > 1 or bool(e["merge_reasons"]) for e in events),
            "by_source": by_source,
            "kinds": {k: sum(e["kind"] == k for e in events) for k in (es.KIND_GIG, es.KIND_PARTY)},
            "start_time_fill": _share(sum(bool(e["start_time"]) for e in events), len(events)),
            "ticket_url_fill": _share(sum(bool(e["ticket_url"]) for e in events), len(events)),
            "price_fill": _share(sum(bool(e["price"]) for e in events), len(events)),
            "venue_known": _share(sum(bool(e["venue_known"]) for e in events), len(events))}


def _window(today: str, days: int) -> tuple:
    end = (Date.fromisoformat(today) + timedelta(days=days)).isoformat()
    return today, end


def upcoming(events: list, today: str, days: int = UPCOMING_DAYS) -> list:
    start, end = _window(today, days)
    return [e for e in events if start <= e["date"] <= end]


def signal_coverage(signals: list, events: list, today: str, days: int = UPCOMING_DAYS) -> dict:
    """최근 days일 공연 갈래 신호(팀·날짜) 중 이벤트 표의 같은 날 출연진에 있는 비율."""
    start = (Date.fromisoformat(today) - timedelta(days=days)).isoformat()
    have = {(t, e["date"]) for e in events for t in e["lineup"]}
    recent = [s for s in signals if s.get("branch") == "공연" and start <= (s.get("signal_date") or "") <= today]
    found = sum((s.get("team_key"), s.get("signal_date")) in have for s in recent)
    return {"signals": len(recent), "found": found, "share": _share(found, len(recent))}


PARQUET_COLUMNS = {
    "event_id": "VARCHAR", "kind": "VARCHAR", "title": "VARCHAR", "date": "DATE", "end_date": "DATE",
    "start_time": "VARCHAR", "venue_key": "VARCHAR", "venue_name": "VARCHAR", "venue_known": "BOOLEAN",
    "lineup": "VARCHAR[]", "ticket_url": "VARCHAR", "price": "VARCHAR", "sources": "VARCHAR[]",
    "source_urls": "VARCHAR[]", "first_seen": "VARCHAR", "updated": "VARCHAR", "merge_reasons": "VARCHAR[]"}


def write_parquet(events: list, path: Path) -> None:
    import duckdb   # .venv 에만 있음 — 다른 함수는 duckdb 없이도 시험할 수 있게 여기서 부른다
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", encoding="utf-8", delete=False) as f:
        for e in events:
            f.write(json.dumps({k: e.get(k) for k in es.FIELDS}, ensure_ascii=False) + "\n")
        tmp = f.name
    try:
        cols = ", ".join(f"'{k}': '{v}'" for k, v in PARQUET_COLUMNS.items())
        con = duckdb.connect()
        con.execute(f"COPY (SELECT * FROM read_json(?, format='newline_delimited', columns={{{cols}}}) ORDER BY date, event_id) "
                    f"TO '{path}' (FORMAT parquet, COMPRESSION zstd)", [tmp])
    finally:
        Path(tmp).unlink(missing_ok=True)


def write_outputs(events: list, summary: dict, parquet_path: Path, json_path: Path, today: str, days: int) -> None:
    write_parquet(events, parquet_path)
    keep = [k for k in es.FIELDS if k not in ("merge_reasons", "first_seen")]
    data = {"as_of": today, "window_days": days, "stats": summary,
            "events": [{k: e.get(k) for k in keep} for e in upcoming(events, today, days)]}
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _read_signals(path: Path) -> list:
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return [r for r in csv.DictReader(f) if r.get("branch") == "공연"]
    except OSError:
        return []


# ---------- 잘못 뽑힌 출연 팀 이름 거르기 ----------
# 원본(공연 제목·인스타 글)에서 팀 이름을 뽑다가 제목 조각·날짜·소개 글·기관 이름이 팀 키로 들어온 것.
# teams.csv(연구판)는 그대로 두고, 이벤트 표를 만들 때만 뺀다. 진짜 팀(○○트리오·○○밴드)을 지우지 않게 좁게 잡는다.
BAD_TEAM_PATTERNS = [
    re.compile(r"^\d{4}년|^\d{6,8}|\d{1,2}월\d{1,2}일"),                                   # 날짜가 붙은 글
    re.compile(r"^\d{1,2}(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]{3,}"),     # '28november…'
    re.compile(r"(naver|gmail|hanmail|daum|kakao)(com|net)"),                              # 이메일 주소
    re.compile(r"문화예술회관|문화회관|예술회관|아트센터|예술의전당|문화재단"),               # 기관·공연장 이름
    re.compile(r"(장르|송년기획|신년기획|기획공연|공연이벤트|개최소식|단독공연|단독콘서트|연말콘서트|티켓오픈"
               r"|주년기념|(첫|두|세|네|다섯|여섯|일곱|여덟|아홉|열)번째)$"),                     # 제목 꼬리
    re.compile(r"출신으로|활동하는|자존심|함께하는|함께밤을|형제가|건넨"),                     # 소개 글
]


def is_bad_team_key(key: str) -> bool:
    """출연 팀 키가 팀 이름이 아니라 글 조각인지. '@계정'은 그대로 둔다."""
    if not key or key.startswith("@"):
        return False
    return any(p.search(key) for p in BAD_TEAM_PATTERNS)


def drop_bad_teams(cands: list) -> tuple:
    """후보마다 잘못 뽑힌 팀 키를 뺀 새 후보 목록과 {뺀 키: 횟수}를 돌려준다 (원래 후보는 그대로)."""
    dropped: dict = defaultdict(int)
    cleaned = []
    for c in cands:
        bad = [t for t in c["lineup"] if is_bad_team_key(t)]
        for t in bad:
            dropped[t] += 1
        cleaned.append({**c, "lineup": [t for t in c["lineup"] if t not in bad]} if bad else c)
    return cleaned, dict(dropped)


def with_ticket_links(cands: list, raw_dir: Path) -> list:
    """ticket_links.py 가 원래 페이지(인디스트릿·KOPIS)에서 찾아 둔 예매 링크·가격으로 빈 칸을 채운다."""
    links = tl.load_state(Path(raw_dir) / "state" / "ticket_links.json")
    return tl.apply_links(cands, links) if links else cands


def build(raw_dir: Path, today: str, days: int) -> tuple:
    matcher = es.VenueMatcher.load(raw_dir / "state" / "venue_xref.json")
    index = load_xref(raw_dir / "state" / "artist_xref.json")
    cands = (gig_candidates(read_gig_rows(raw_dir), matcher, lambda n: es.team_key(n, index))
             + insta_candidates(read_insta_rows(raw_dir, icd.load_state(raw_dir / "state" / "insta_caption_dates.json")), matcher, index.get("by_handle") or {}, lambda n: es.team_key(n, index))
             + party_candidates(es.read_raw_events(raw_dir), matcher))
    cands = with_ticket_links(cands, raw_dir)
    cands, dropped = drop_bad_teams(cands)
    events = merge_candidates(cands)
    start, end = _window(today, days)
    up_cands = [c for c in cands if start <= c["date"] <= end]
    summary = {"all": stats(cands, events), "upcoming": stats(up_cands, upcoming(events, today, days)),
               "gig_signal_coverage_last_90d": signal_coverage(_read_signals(SIGNALS), events, today, days),
               "dropped_team_keys": {"keys": len(dropped), "mentions": sum(dropped.values())}}
    return events, summary


def _print_summary(summary: dict) -> None:
    for label in ("all", "upcoming"):
        s = summary[label]
        print(f"[{label}] 합치기 전 {s['before_merge']:,} → 후 {s['after_merge']:,} (여러 출처 합친 이벤트 {s['merged_events']:,}) · "
              f"공연 {s['kinds']['공연']:,} / 파티 {s['kinds']['파티']:,} · 시간 {s['start_time_fill']:.1%} · "
              f"티켓 링크 {s['ticket_url_fill']:.1%} · 가격 {s['price_fill']:.1%} · 공연장 짝 {s['venue_known']:.1%}")
        for src, v in s["by_source"].items():
            print(f"   {src:15s} 후보 {v['candidates']:6,} · 들어간 이벤트 {v['events']:6,} · 여기만 {v['only_here']:6,}")
    bad = summary["dropped_team_keys"]
    print(f"잘못 뽑힌 출연 팀 이름 {bad['keys']:,}개(출연 {bad['mentions']:,}번) 걸러냄")
    cov = summary["gig_signal_coverage_last_90d"]
    print(f"최근 90일 공연 신호 {cov['signals']:,}건 중 이벤트 출연진에 있음 {cov['found']:,} ({cov['share']:.1%})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--today", default=datetime.now(KST).date().isoformat())
    ap.add_argument("--days", type=int, default=UPCOMING_DAYS)
    ap.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    args = ap.parse_args()
    events, summary = build(args.raw_dir, args.today, args.days)
    if not events:
        print("⚠️ 이벤트가 하나도 없음 — 원본(data/raw/raw_kr_gig_*.csv)을 확인하세요", file=sys.stderr)
        sys.exit(1)
    write_outputs(events, summary, OUT_PARQUET, OUT_UPCOMING, args.today, args.days)
    _print_summary(summary)
    print(f"→ {OUT_PARQUET.relative_to(ROOT)} ({len(events):,}건), {OUT_UPCOMING.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
