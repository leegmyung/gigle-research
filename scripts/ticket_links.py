"""예매 링크·가격 보강 — 공연 원본에 없는 예매 링크를 원래 페이지에서 찾아 모아 둔다 (하루 1번).

- 인디스트릿: 공연 페이지(/gigs/…, robots.txt 허용 — 막힌 곳은 /api/·/tickets/·?preview= 등)를 일반 요청으로 읽어
  화면 자료(self.__next_f)의 bookingLink(외부 예매처 또는 인디스트릿 자체 예매)를 쓰고, 없으면 공연 소개글 안
  예매처 링크(인터파크·예스24·티켓링크·멜론티켓·네이버 예약 등, 또는 '예매' 줄의 링크)를 쓴다. 가격 줄도 읽는다.
- KOPIS: 공연상세 API(pblprfr/{ID})의 relates(예매처)와 pcseguidance(가격). 키는 .env 의 KOPIS_API_KEY 로만 읽는다.
- 인디고·상상마당은 원래 페이지가 곧 예매 페이지라 build_events 가 바로 넣으므로 여기서 읽지 않는다.

순서: 다가오는 공연(가까운 날부터) → 지난 공연(최근부터). 링크를 찾은 곳은 다시 읽지 않고, 못 찾은 다가오는 공연은
7일 뒤 다시 본다(예매가 늦게 열리는 일이 많아서). 못 읽은(오류) 곳은 기록하지 않아 다음 실행에서 다시 시도한다.
결과: data/raw/state/ticket_links.json {공연 원본 주소: {ticket_url, price, checked}} → build_events 가 채워 넣는다.
"""
from __future__ import annotations

import argparse
import csv
import glob
import gzip
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date as Date
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import collect_moss as cm
import event_schema as es

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
STATE_PATH = RAW_DIR / "state" / "ticket_links.json"
KST = timezone(timedelta(hours=9))
USER_AGENT = "gigle-research/0.1 (+https://github.com/leegmyung/gigle-research)"
TIMEOUT_SEC = 20
RECHECK_DAYS = 7          # 링크 못 찾은 다가오는 공연을 다시 보는 간격
SAVE_EVERY = 50
MAX_FAILS = 10            # 이만큼 넘게, 성공보다 많이 실패하면 사이트·인터넷 문제로 보고 멈춤
DEFAULT_LIMITS = {"indistreet": 300, "kopis": 300}   # 하루 상한 (인디스트릿 1쪽 약 70KB 압축, KOPIS 호출 0.6초 간격)
SOURCES = ("indistreet", "kopis")
ALLOWED_PAGE = re.compile(r"^https://indistreet\.com/gigs/[^?#]+$")   # robots.txt 가 허용한 공연 페이지만

TICKET_HOSTS = ("interpark.com", "nol.yanolja.com", "ticket.yes24.com", "ticketlink.co.kr", "ticket.melon.com",
                "booking.naver.com", "indiego.co.kr", "moss.events", "tixx.kr", "forms.gle")
SNS_HOSTS = ("instagram.com", "youtube.com", "youtu.be", "facebook.com", "twitter.com", "x.com")   # 예매 링크로 안 봄
NOT_TICKET_HOSTS = SNS_HOSTS + ("linktr.ee",)   # 글 속 링크일 때만 뺌 (공연 정보의 예매 칸에 적힌 linktr.ee 는 씀)
URL = re.compile(r"https?://[^\s\"'<>()\[\]]+")
BOOKING_LINE = re.compile(r"예매|티켓|ticket|booking|reservation|신청", re.I)
PRICE_LINE = re.compile(r"가격|티켓|예매|입장|요금|현매|ticket|price|admission|door|entry", re.I)


# ---------- 글에서 찾기 ----------

def _host_in(url: str, hosts: Tuple[str, ...]) -> bool:
    h = (urllib.parse.urlparse(url).hostname or "").lower()
    return any(h == x or h.endswith("." + x) for x in hosts)


def _urls(text: str) -> List[str]:
    return [u.rstrip(".,;:!?…") for u in URL.findall(text or "")]


def ticket_from_text(text: str) -> Optional[str]:
    """글 속 예매 링크. 알려진 예매처 주소가 먼저, 없으면 '예매·티켓' 줄에 있는 링크(인스타·유튜브 등 빼고)."""
    known = [u for u in _urls(text) if _host_in(u, TICKET_HOSTS)]
    if known:
        return known[0]
    for line in (text or "").splitlines():
        if BOOKING_LINE.search(line):
            for u in _urls(line):
                if not _host_in(u, NOT_TICKET_HOSTS):
                    return u
    return None


def price_from_text(text: str) -> Optional[str]:
    """가격·티켓·입장 줄에서만 금액을 읽는다 (날짜·수용 인원 숫자를 가격으로 잘못 읽지 않게)."""
    lines = [line for line in (text or "").splitlines() if PRICE_LINE.search(line)]
    return es.parse_price("\n".join(lines)) if lines else None


# ---------- 인디스트릿 ----------

def _value_after(stream: str, key: str):
    """화면 자료 흐름에서 "key": 뒤 JSON 값 하나 (못 읽으면 None)."""
    i = stream.find(f'"{key}":')
    if i < 0:
        return None
    try:
        value, _ = json.JSONDecoder().raw_decode(stream, i + len(key) + 3)
    except ValueError:
        return None
    return value


def _booking_url(value, page_url: str) -> Optional[str]:
    url = value.get("url") if isinstance(value, dict) else value
    if not isinstance(url, str) or not url or url.startswith("$"):
        return None
    full = urllib.parse.urljoin(page_url, url)
    return None if _host_in(full, SNS_HOSTS) else full


def parse_indistreet(html: str, page_url: str) -> Dict[str, Optional[str]]:
    stream = cm.rsc_stream(html)
    description = cm.resolve_text(stream, _value_after(stream, "gigDescription"))
    ticket = _booking_url(_value_after(stream, "bookingLink"), page_url) or ticket_from_text(description)
    return {"ticket_url": ticket, "price": price_from_text(description)}


def fetch_page(url: str) -> str:
    if not ALLOWED_PAGE.match(url):
        raise ValueError(f"robots.txt 허용 범위 밖 주소: {url[:80]}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
        body = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
    return body.decode("utf-8", "replace")


# ---------- KOPIS ----------

def parse_kopis(root) -> Dict[str, Optional[str]]:
    db = root.find("db") if root is not None else None
    if db is None:
        return {"ticket_url": None, "price": None}
    urls = [(r.findtext("relateurl") or "").strip() for r in db.findall("relates/relate")]
    urls = [u for u in urls if u.startswith("http")]
    return {"ticket_url": urls[0] if urls else None, "price": es.parse_price(db.findtext("pcseguidance") or "")}


# ---------- 대상 고르기·실행 ----------

def _due(entry: Optional[dict], day: str, today: str) -> bool:
    if not entry:
        return True
    if entry.get("ticket_url") or day < today:
        return False
    checked = (entry.get("checked") or "")[:10]
    return not checked or (Date.fromisoformat(today) - Date.fromisoformat(checked)).days >= RECHECK_DAYS


def targets(rows: List[dict], state: dict, source: str, today: str, limit: int) -> List[dict]:
    """읽을 공연: 다가오는 공연(가까운 날부터) → 지난 공연(최근부터). 같은 주소는 한 번."""
    seen: Dict[str, dict] = {}
    for r in rows:
        url, day = (r.get("gig_url") or "").strip(), (r.get("gig_date") or "").strip()
        if r.get("source") != source or not url or not day or url in seen:
            continue
        if _due(state.get(url), day, today):
            seen[url] = {"url": url, "date": day, "source_id": (r.get("source_id") or "").strip()}
    items = list(seen.values())
    upcoming = sorted((t for t in items if t["date"] >= today), key=lambda t: (t["date"], t["url"]))
    past = sorted((t for t in items if t["date"] < today), key=lambda t: (t["date"], t["url"]), reverse=True)
    return (upcoming + past)[:limit]


def _read_one(source: str, fetch: Callable, t: dict) -> Dict[str, Optional[str]]:
    if source == "indistreet":
        return parse_indistreet(fetch(t["url"]), t["url"])
    return parse_kopis(fetch(t["source_id"]))


def _run_source(source: str, todo: List[dict], fetch: Callable, state: dict, today: str,
                save: Optional[Callable[[dict], None]]) -> str:
    found = failed = done = 0
    for t in todo:
        try:
            got = _read_one(source, fetch, t)
        except (OSError, ValueError, urllib.error.URLError) as e:
            failed += 1
            if failed > MAX_FAILS and failed > done:
                return f"  ⚠️ {source}: 실패가 많아 멈춤 ({type(e).__name__}) · {done}건 읽음 · 실패 {failed}"
            continue
        except RuntimeError as e:                    # KOPIS 오류 코드(KopisError) — 바로 멈춤
            return f"  ⚠️ {source}: {str(e)[:120]} · {done}건 읽음"
        state[t["url"]] = {"ticket_url": got.get("ticket_url"), "price": got.get("price"), "checked": today}
        done += 1
        found += bool(got.get("ticket_url"))
        if save and done % SAVE_EVERY == 0:
            save(state)
    return f"  {source}: {done}건 읽음 · 예매 링크 찾음 {found} · 실패 {failed} (대상 {len(todo)})"


def run(rows: List[dict], state: dict, today: str, fetch_page: Optional[Callable[[str], str]],
        fetch_kopis: Optional[Callable[[str], object]], limits: Dict[str, int],
        save: Optional[Callable[[dict], None]] = None) -> Tuple[dict, List[str]]:
    """새 상태(입력은 고치지 않음)와 보고 줄을 돌려준다."""
    new = {k: dict(v) for k, v in state.items()}
    report: List[str] = []
    for source in SOURCES:
        todo = targets(rows, new, source, today, limits.get(source, 0))
        fetch = fetch_page if source == "indistreet" else fetch_kopis
        if not todo:
            continue
        if fetch is None:
            report.append(f"  {source}: 읽을 방법 없음 — {len(todo)}건 건너뜀")
            continue
        report.append(_run_source(source, todo, fetch, new, today, save))
    return new, report


def apply_links(cands: List[dict], links: dict) -> List[dict]:
    """후보의 빈 예매 링크·가격을 모아 둔 결과로 채운 새 목록 (원래 값이 있으면 그대로)."""
    out = []
    for c in cands:
        hit = next((links[u] for u in c.get("source_urls") or [] if u in links), None)
        if not hit:
            out.append(c)
            continue
        out.append({**c, "ticket_url": c.get("ticket_url") or hit.get("ticket_url"),
                    "price": c.get("price") or hit.get("price")})
    return out


# ---------- 파일 ----------

def read_rows(raw_dir: Path) -> List[dict]:
    rows: List[dict] = []
    for path in sorted(glob.glob(str(Path(raw_dir) / "raw_kr_gig_*.csv"))):
        with open(path, encoding="utf-8", newline="") as f:
            rows.extend(r for r in csv.DictReader(f) if r.get("source") in SOURCES)
    return rows


def load_state(path: Path = STATE_PATH) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_state(data: dict, path: Path = STATE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def kopis_fetcher() -> Optional[Callable[[str], object]]:
    import kopis_api as ka
    try:
        client = ka.Client(ka.load_key())
    except ka.KopisError:
        return None
    def fetch(pid: str):
        try:
            return client.get(f"pblprfr/{pid}")
        except ka.KopisError as e:
            if "NODATA" in str(e):        # 지워진 공연 — '링크 없음'으로 적고 다음으로
                return None
            raise
    return fetch


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description="예매 링크·가격 보강 (인디스트릿 공연 페이지·KOPIS 공연상세)")
    ap.add_argument("--limit-indistreet", type=int, default=DEFAULT_LIMITS["indistreet"])
    ap.add_argument("--limit-kopis", type=int, default=DEFAULT_LIMITS["kopis"])
    args = ap.parse_args(argv)
    today = datetime.now(KST).date().isoformat()
    new, report = run(read_rows(RAW_DIR), load_state(), today, fetch_page, kopis_fetcher(),
                      {"indistreet": args.limit_indistreet, "kopis": args.limit_kopis}, save=save_state)
    save_state(new)
    total = sum(1 for v in new.values() if v.get("ticket_url"))
    print("\n".join(["예매 링크 보강"] + report + [f"  모아 둔 공연 {len(new):,}곳 중 예매 링크 {total:,}곳"]))
    return 1 if any("⚠️" in line for line in report) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
