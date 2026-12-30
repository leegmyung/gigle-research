"""RA(Resident Advisor, ra.co) 서울 파티 수집 — aside 브라우저로 목록·이벤트 페이지를 읽는다 (하루 1번).

- 일반 요청은 봇 차단(403)이라 aside 브라우저(aside repl)로 연다. robots.txt 가 막은 /api·/pro·/user·/widget 은 열지 않고,
  화면 밖 자료 창구(/graphql)도 쓰지 않는다. 목록 https://ra.co/events/kr/seoul → 이벤트 https://ra.co/events/<번호>.
  일부러 쉬는 시간은 두지 않고 페이지가 뜰 때까지만 기다린다 (CLAUDE.md).
- 화면 자료: 페이지의 __NEXT_DATA__ 안 apolloState(Event:·Venue:·Artist: 객체)를 먼저 읽고, 없으면 화면 글자(제목 h1,
  /clubs/ 링크 = 장소, /dj/ 링크 = 출연, 'Sat, 9 Jan 2027' 날짜, '22:00 - 06:00' 시간)로 읽는다.
  ※ 2026-12-30 작성 시 aside 가 연결되지 않아 실제 RA 화면으로는 확인하지 못했다 — 첫 실행 결과를 보고 고친다.
- 목록에서 장소·출연이 빠진 이벤트와 목록 자료에 없는 이벤트만 이벤트 페이지를 연다(하루 최대 MAX_DETAILS 개).
- kind 는 파티가 기본(공연 낱말만 있으면 공연). 장소는 우리 공연장 표(venue_xref + config/venues_kr.json 별칭)와 짝짓고,
  못 찾은 장소는 data/raw/state/ra_new_venues.json 에 센다. ticket_url 은 RA 예매가 있는 이벤트(isTicketed)만 RA 주소.
→ data/raw/raw_kr_event_<날짜>_ra.jsonl (build_events 가 읽음)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import collect_gigs as cg
import collect_moss as cm
import event_schema as es
import run_log
from artist_xref import load_xref

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
NEW_VENUES = RAW_DIR / "state" / "ra_new_venues.json"
KST = timezone(timedelta(hours=9))
SOURCE = "ra"
BASE = "https://ra.co"
LIST_URL = f"{BASE}/events/kr/seoul"
MAX_DETAILS = 40          # 하루에 여는 이벤트 페이지 최대 수
DETAIL_BATCH = 10         # aside 한 번에 여는 페이지 수 (repl 제한 시간 150초 안)
LIST_SCROLLS = 4
EVENT_ID = re.compile(r"/events/(\d+)(?:[/?#]|$)")
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
EN_DATE = re.compile(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{4})")
KO_DATE = re.compile(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일")
ISO_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
AMOUNT = re.compile(r"\d{1,3}(?:,\d{3})+|\d{4,7}")
FREE = re.compile(r"free|무료", re.I)
MAX_PRICES = 3

# 화면 자료에서 필요한 칸만 남긴다 (repl 출력이 너무 커지지 않게).
PICK_JS = """
const KEEP = ['__typename','__ref','id','title','date','startTime','endTime','contentUrl','cost','isTicketed','venue','artists','name','address'];
const pick = (v) => Array.isArray(v) ? v.map(pick) : (v && typeof v === 'object')
  ? Object.fromEntries(Object.entries(v).filter(([k]) => KEEP.includes(k)).map(([k, x]) => [k, pick(x)])) : v;
const apolloOf = () => {
  const nd = document.getElementById('__NEXT_DATA__');
  if (!nd) return null;
  try {
    const j = JSON.parse(nd.textContent), p = j.props || {};
    const st = p.apolloState || (p.pageProps && p.pageProps.apolloState) || {};
    const out = {};
    for (const [k, v] of Object.entries(st)) if (/^(Event|Venue|Artist):/.test(k)) out[k] = pick(v);
    return out;
  } catch (e) { return null; }
};
"""

LIST_JS = """
await (async () => {
  const t = await openTab(%(url)s); await sleep(4000);
  for (let i = 0; i < %(scrolls)d; i++) { await t.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await sleep(1500); }
  const d = await t.evaluate(() => { %(pick)s
    return { apollo: apolloOf(), links: [...document.querySelectorAll('a[href*="/events/"]')].map(a => a.href) };
  });
  await closeTab(t);
  console.log('RESULT ' + JSON.stringify(d));
})();
"""

DETAIL_JS = """
await (async () => {
  const out = [];
  for (const u of %(urls)s) {
    let t;
    try {
      t = await openTab(u); await sleep(3000);
      const d = await t.evaluate(() => { %(pick)s
        const txt = document.body.innerText || '';
        const h1 = document.querySelector('h1');
        const date = txt.match(/(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\\s+\\d{1,2}\\s+[A-Za-z]{3}[a-z]*\\.?\\s+\\d{4}/);
        const time = txt.match(/\\d{1,2}:\\d{2}\\s*-\\s*\\d{1,2}:\\d{2}/);
        const cost = txt.match(/Cost\\s*\\n\\s*([^\\n]+)/);
        const venue = document.querySelector('a[href*="/clubs/"]');
        return { url: location.href, apollo: apolloOf(), dom: {
          url: location.href, title: h1 ? h1.innerText : '', dateText: date ? date[0] : '', time: time ? time[0] : '',
          venue: venue ? venue.innerText : '', cost: cost ? cost[1] : '',
          artists: [...document.querySelectorAll('a[href*="/dj/"]')].map(a => a.innerText.trim()).filter(Boolean) } };
      });
      out.push(d);
    } catch (e) { out.push({ url: u, error: String(e) }); }
    if (t) await closeTab(t);
  }
  console.log('RESULT ' + JSON.stringify(out));
})();
"""


# ---------- 화면 자료 → 한 모양 ----------

def _deref(state: dict, value):
    if isinstance(value, dict) and "__ref" in value:
        return state.get(value["__ref"]) or {}
    return value if isinstance(value, dict) else {}


def _hhmm(value) -> Optional[str]:
    m = re.search(r"T?(\d{1,2}:\d{2})", str(value or ""))
    return es.norm_time(m.group(1)) if m else None


def apollo_events(state) -> List[dict]:
    """apolloState → [{id, title, date, start_time, venue, artists, cost, ticketed, url}]."""
    if not isinstance(state, dict):
        return []
    out = []
    for key, ev in state.items():
        if not key.startswith("Event:") or not isinstance(ev, dict):
            continue
        eid = str(ev.get("id") or key.split(":", 1)[1])
        venue = _deref(state, ev.get("venue"))
        artists = [(_deref(state, a).get("name") or "").strip() for a in ev.get("artists") or []]
        m = ISO_DATE.match(str(ev.get("date") or ""))
        out.append({"id": eid, "title": (ev.get("title") or "").strip(), "date": m.group(0) if m else None,
                    "start_time": _hhmm(ev.get("startTime")), "venue": (venue.get("name") or "").strip(),
                    "artists": [a for a in dict.fromkeys(artists) if a], "cost": ev.get("cost") or "",
                    "ticketed": ev.get("isTicketed"), "url": f"{BASE}/events/{eid}"})
    return out


def parse_ra_date(text: str) -> Optional[str]:
    t = text or ""
    m = EN_DATE.search(t)
    if m and m.group(2).lower() in MONTHS:
        return f"{m.group(3)}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    m = KO_DATE.search(t)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = ISO_DATE.search(t)
    return m.group(0) if m else None


def dom_event(d: dict) -> dict:
    """이벤트 페이지 화면 글자(DETAIL_JS 의 dom) → 한 모양."""
    m = EVENT_ID.search(d.get("url") or "")
    return {"id": m.group(1) if m else "", "title": (d.get("title") or "").strip(), "date": parse_ra_date(d.get("dateText")),
            "start_time": _hhmm(d.get("time")), "venue": (d.get("venue") or "").strip(),
            "artists": [a for a in dict.fromkeys(x.strip() for x in d.get("artists") or []) if a],
            "cost": d.get("cost") or "", "ticketed": None, "url": d.get("url") or ""}


def event_ids(links: List[str]) -> List[str]:
    ids = []
    for link in links or []:
        m = EVENT_ID.search(link or "")
        if m and m.group(1) not in ids:
            ids.append(m.group(1))
    return ids


def list_result(data) -> Tuple[List[dict], List[str]]:
    if not isinstance(data, dict):
        return [], []
    return apollo_events(data.get("apollo")), event_ids(data.get("links") or [])


def needs_detail(e: dict) -> bool:
    return not e.get("venue") or not e.get("artists") or not e.get("date")


def merge_details(base: List[dict], details: List[dict]) -> List[dict]:
    """목록 자료에 이벤트 페이지 자료를 덧씌운 새 목록 (빈 값은 덮지 않음, 목록에 없던 이벤트는 더함)."""
    out = {e["id"]: dict(e) for e in base}
    for d in details:
        cur = out.setdefault(d["id"], dict(d))
        for k, v in d.items():
            if v not in (None, "", []):
                cur[k] = v
    return list(out.values())


def detail_events(results: list) -> List[dict]:
    """DETAIL_JS 결과 → 한 모양 (화면 자료에 그 이벤트가 있으면 그것, 없으면 화면 글자)."""
    out = []
    for r in results or []:
        if not isinstance(r, dict) or r.get("error"):
            continue
        m = EVENT_ID.search(r.get("url") or "")
        eid = m.group(1) if m else ""
        hit = next((e for e in apollo_events(r.get("apollo")) if e["id"] == eid), None)
        e = hit or dom_event(r.get("dom") or {})
        if e.get("id"):
            out.append(e)
    return out


# ---------- 공통 형식 ----------

def ra_price(cost: str) -> Optional[str]:
    amounts = []
    for a in AMOUNT.findall(cost or ""):
        label = f"{int(a.replace(',', '')):,}원"
        if label not in amounts:
            amounts.append(label)
    if amounts:
        return " / ".join(amounts[:MAX_PRICES])
    return "무료" if FREE.search(cost or "") else None


def to_event(n: dict, matcher, key_of: Callable, at: str) -> Optional[dict]:
    """한 모양 → 공통 형식 한 줄. 날짜·제목 없음, 음악 아닌 행사는 None. 밤샘 파티는 시작한 날 하루 행사로 본다."""
    title = (n.get("title") or "").strip()
    if not n.get("date") or not title or es.is_non_music(title):
        return None
    venue = n.get("venue") or ""
    venue_key, known = matcher.match(venue)
    names = list(n.get("artists") or [])
    url = n.get("url") or f"{BASE}/events/{n.get('id')}"
    return {"source": SOURCE, "source_id": str(n.get("id")), "kind": es.classify_kind(title, default=es.KIND_PARTY),
            "title": title, "date": n["date"], "end_date": None, "start_time": n.get("start_time"),
            "venue_key": venue_key, "venue_name": venue, "venue_known": known, "venues_all": [venue] if venue else [],
            "lineup": [key_of(x) for x in names], "lineup_names": names,
            "ticket_url": url if n.get("ticketed") else None, "price": ra_price(n.get("cost") or ""),
            "source_urls": [url], "first_seen": at, "updated": at}


# ---------- 받기 ----------

def collect(today: str, max_details: int, repl: Callable = cg.run_repl) -> Tuple[List[dict], dict]:
    data = repl(LIST_JS % {"url": json.dumps(LIST_URL), "scrolls": LIST_SCROLLS, "pick": PICK_JS})
    base, ids = list_result(data)
    if not base and not ids:
        raise RuntimeError("RA 서울 목록이 0건 — 페이지를 못 읽었어요 (aside·인터넷·화면 구조 확인)")
    base = [e for e in base if (e.get("date") or today) >= today]
    known = {e["id"] for e in base}
    todo = [i for i in ids if i not in known] + [e["id"] for e in base if needs_detail(e)]
    todo = list(dict.fromkeys(todo))[:max_details]
    details, failed = [], 0
    for i in range(0, len(todo), DETAIL_BATCH):
        urls = [f"{BASE}/events/{x}" for x in todo[i:i + DETAIL_BATCH]]
        try:
            got = repl(DETAIL_JS % {"urls": json.dumps(urls), "pick": PICK_JS})
        except (RuntimeError, subprocess.TimeoutExpired) as err:
            failed += len(urls)
            print(f"  ⚠️ 이벤트 페이지 묶음 실패: {err}", file=sys.stderr)
            continue
        details.extend(detail_events(got))
    events = [e for e in merge_details(base, details) if (e.get("date") or "") >= today]
    return events, {"list_events": len(base), "links": len(ids), "detail_pages": len(todo), "detail_failed": failed}


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description="RA 서울 파티 수집 (aside 브라우저)")
    ap.add_argument("--max-details", type=int, default=MAX_DETAILS, help="하루에 여는 이벤트 페이지 최대 수")
    args = ap.parse_args(argv)
    now = datetime.now(KST)
    day, at = now.date().isoformat(), now.isoformat(timespec="seconds")
    try:
        normalized, counts = collect(day, args.max_details)
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as err:
        print(f"⚠️ RA 수집 실패: {err}", file=sys.stderr)
        return 1
    matcher = es.VenueMatcher.load()
    index = load_xref()
    rows = [r for r in (to_event(n, matcher, lambda s: es.team_key(s, index), at) for n in normalized) if r]
    es.write_raw_events(RAW_DIR / f"raw_kr_event_{day}_{SOURCE}.jsonl", rows)
    try:
        prev = json.loads(NEW_VENUES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prev = {}
    NEW_VENUES.parent.mkdir(parents=True, exist_ok=True)
    NEW_VENUES.write_text(json.dumps(cm.new_venue_candidates(rows, prev, day), ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
    run_log.record_run(SOURCE, "raw_kr_event", len(rows), day)
    known = sum(r["venue_known"] for r in rows)
    print(f"RA 서울: 목록 자료 {counts['list_events']} · 링크 {counts['links']} · 이벤트 페이지 {counts['detail_pages']}"
          f"(실패 {counts['detail_failed']}) → 남김 {len(rows)} · 공연장 짝 {known}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
