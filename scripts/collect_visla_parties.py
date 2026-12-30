"""VISLA 파티·클럽 이벤트 소개 글 수집기 → data/raw/raw_kr_event_<날짜>_visla.jsonl (공통 이벤트 형식, docs/events_schema.md)

    .venv/bin/python scripts/collect_visla_parties.py              # 최근 120일 글
    .venv/bin/python scripts/collect_visla_parties.py --days 365

- VISLA 공개 워드프레스 API(/wp-json/wp/v2/posts?search=…)로 '파티·클럽·레이브·DJ·공연 정보' 글을 찾는다.
  robots.txt 는 /wp/wp-admin/ 만 막는다. 매체 기사 수집(collect_webzines.py)과 같은 API, 다른 목적(이벤트 안내).
- 본문의 '일시 │ … / 장소 │ … / 입장료 │ …' 또는 'Date: … / Venue: … / Ticket: …' 칸에서 날짜·시간·장소·가격을 읽는다.
  **날짜와 장소가 둘 다 있는 글만** 남긴다(인터뷰·리뷰는 대개 빠짐). 글 날짜보다 30일 넘게 앞선 행사는 지난 행사 후기로 보고 빼고,
  전시·워크숍 같은 음악 아닌 행사도 뺀다.
- 제목은 VISLA 식 '설명, 이벤트 이름'에서 쉼표 뒤를 쓴다. 티켓 링크는 본문 링크 중 VISLA·SNS 가 아닌 첫 링크.
- kind: 파티 낱말이 있으면 파티, 공연 낱말만 있으면 공연, 둘 다 없으면 파티.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date as Date
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import event_schema as es
import run_log
import venue_xref as vx

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
KST = timezone(timedelta(hours=9))
USER_AGENT = "gigle-research/0.1 (+https://github.com/leegmyung/gigle-research)"
SOURCE = "visla"
API = "https://visla.kr/wp-json/wp/v2/posts"
SEARCH_TERMS = ("파티", "클럽", "레이브", "DJ", "공연 정보")
PER_PAGE = 50
MAX_PAGES = 2
DEFAULT_DAYS = 120
REQUEST_DELAY_SEC = 0.3
TIMEOUT_SEC = 30
PAST_EVENT_DAYS = 30        # 글 날짜보다 이만큼 넘게 앞선 행사 = 지난 행사 후기

SEP = r"\s*[│|:：]\s*"
DATE_LABEL = re.compile(rf"^(?:일시|일자|날짜|date|when){SEP}?(.*)$", re.I)
VENUE_LABEL = re.compile(rf"^(?:장소|venue|where|location){SEP}?(.*)$", re.I)
PRICE_LABEL = re.compile(rf"^(?:입장료|티켓|가격|ticket|tickets|admission){SEP}?(.*)$", re.I)
FULL_DATE = re.compile(r"(20\d{2})\s*[년./-]\s*(\d{1,2})\s*[월./-]\s*(\d{1,2})")
MONTH_DAY = re.compile(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일")
CLOCK = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})")
HOUR = re.compile(r"(?<!\d)(\d{1,2})\s*시(?!간)")
HREF = re.compile(r'href="(https?://[^"]+)"')
NOT_TICKET_HOSTS = ("visla.kr", "instagram.com", "facebook.com", "youtube.com", "youtu.be", "twitter.com", "x.com")
BLOCK_END = re.compile(r"<br\s*/?>|</(?:p|div|li|h\d|tr)>", re.I)
TAG = re.compile(r"<[^>]+>")


def plain_text(content_html: str) -> str:
    """본문 HTML → 줄 단위 글 (줄바꿈 태그·문단은 줄로, 빈 줄은 뺌)."""
    t = htmllib.unescape(TAG.sub("", BLOCK_END.sub("\n", content_html or "")))
    return "\n".join(" ".join(line.split()) for line in t.splitlines() if line.strip())


def _labelled(lines: list, pattern: re.Pattern) -> Optional[str]:
    """'라벨 │ 값' 이 한 줄이면 값, '라벨 │' 다음 줄에 값이 오면 다음 줄."""
    for i, line in enumerate(lines):
        m = pattern.match(line)
        if not m:
            continue
        value = m.group(1).strip()
        if not value and i + 1 < len(lines):
            value = lines[i + 1].strip()
        if value:
            return value
    return None


def _date(value: str, year: int) -> Optional[str]:
    m = FULL_DATE.search(value)
    y, mo, d = (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else (year, 0, 0)
    if not m:
        md = MONTH_DAY.search(value)
        if not md:
            return None
        mo, d = int(md.group(1)), int(md.group(2))
    try:
        return Date(y, mo, d).isoformat()
    except ValueError:
        return None


def _time(value: str) -> Optional[str]:
    m = CLOCK.search(value)
    if m:
        return es.norm_time(f"{m.group(1)}:{m.group(2)}")
    h = HOUR.search(value)
    return es.norm_time(f"{h.group(1)}:00") if h else None


def parse_info(text: str, year: int) -> dict:
    """본문 글 → {date, start_time, venue, price_text}. 해가 없는 날짜는 글이 올라온 해(year)."""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    when = _labelled(lines, DATE_LABEL) or ""
    return {"date": _date(when, year) if when else None, "start_time": _time(when) if when else None,
            "venue": _labelled(lines, VENUE_LABEL), "price_text": _labelled(lines, PRICE_LABEL)}


def _title(rendered: str) -> tuple:
    full = " ".join(htmllib.unescape(TAG.sub("", rendered or "")).split())
    tail = full.rsplit(", ", 1)[-1].strip()
    return full, (tail if len(tail) >= 2 else full)


def _ticket(content_html: str) -> Optional[str]:
    for url in HREF.findall(content_html or ""):
        url = htmllib.unescape(url)
        if not any(h in urllib.parse.urlparse(url).netloc for h in NOT_TICKET_HOSTS):
            return url
    return None


def to_event(post: dict, matcher, at: str) -> Optional[dict]:
    """워드프레스 글 → 공통 형식 한 줄. 날짜·장소가 없거나 지난 행사 후기면 None."""
    content = (post.get("content") or {}).get("rendered", "")
    text = plain_text(content)
    posted = (post.get("date") or "")[:10]
    try:
        post_day = Date.fromisoformat(posted)
    except ValueError:
        return None
    info = parse_info(text, post_day.year)
    if not info["date"] or not info["venue"]:
        return None
    if Date.fromisoformat(info["date"]) < post_day - timedelta(days=PAST_EVENT_DAYS):
        return None
    full, title = _title((post.get("title") or {}).get("rendered", ""))
    if es.is_non_music(full, text):
        return None
    venue_key, known = matcher.match(info["venue"])
    return {"source": SOURCE, "source_id": str(post.get("id")), "kind": es.classify_kind(full, text, default=es.KIND_PARTY),
            "title": title, "date": info["date"], "end_date": None, "start_time": info["start_time"],
            "venue_key": venue_key, "venue_name": vx.gig_detail(info["venue"]), "venue_known": known,
            "lineup": [], "ticket_url": _ticket(content), "price": es.parse_price(info["price_text"] or ""),
            "source_urls": [post.get("link")] if post.get("link") else [], "first_seen": at, "updated": at}


def fetch_posts(term: str, after: str) -> list:
    posts = []
    for page in range(1, MAX_PAGES + 1):
        q = urllib.parse.urlencode({"search": term, "per_page": PER_PAGE, "page": page, "after": after,
                                    "_fields": "id,date,link,title,content"})
        req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
                batch = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            if err.code == 400:          # 마지막 쪽을 넘김
                break
            raise
        posts += batch if isinstance(batch, list) else []
        if len(batch) < PER_PAGE:
            break
        time.sleep(REQUEST_DELAY_SEC)
    return posts


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS, help="최근 며칠 글")
    args = ap.parse_args()
    now = datetime.now(KST)
    day, at = now.date().isoformat(), now.isoformat(timespec="seconds")
    after = (now - timedelta(days=args.days)).strftime("%Y-%m-%dT00:00:00")
    by_id: dict = {}
    try:
        for term in SEARCH_TERMS:
            for p in fetch_posts(term, after):
                by_id.setdefault(p.get("id"), p)
            time.sleep(REQUEST_DELAY_SEC)
    except (urllib.error.URLError, TimeoutError, ValueError) as err:
        print(f"⚠️ VISLA 검색 실패: {err}", file=sys.stderr)
        sys.exit(1)
    matcher = es.VenueMatcher.load()
    events = [e for e in (to_event(p, matcher, at) for p in by_id.values()) if e]
    out = RAW_DIR / f"raw_kr_event_{day}_{SOURCE}.jsonl"
    es.write_raw_events(out, events)
    run_log.record_run(SOURCE + "_parties", "raw_kr_event", len(events), day)
    print(f"VISLA 파티: 검색 글 {len(by_id)} · 날짜·장소 있는 이벤트 {len(events)} "
          f"(파티 {sum(e['kind'] == es.KIND_PARTY for e in events)}) · 공연장 짝 {sum(e['venue_known'] for e in events)} → {out.name}")


if __name__ == "__main__":
    main()
