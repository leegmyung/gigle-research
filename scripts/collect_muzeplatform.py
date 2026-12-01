"""뮤즈플랫폼 신보 수집기 → data/raw/raw_kr_release_<날짜>_muzeplatform.csv (후보 신호: 발매, 셀프 유통)

    .venv/bin/python scripts/collect_muzeplatform.py          # 새로 나온 것만 (본 것이 나오는 쪽에서 멈춤)
    .venv/bin/python scripts/collect_muzeplatform.py --all    # 처음 한 번: 목록 끝까지 (약 29쪽 × 60장)

- 왜: [정답 전 흔적 조사](../docs/early_traces_2026-11-29.md)에서 가장 흔한 첫 흔적이 음원 발매였다. 포크라노스 말고
  공개 신보 목록을 가진 인디·셀프 유통사를 찾았더니 뮤즈플랫폼(누구나 신청하는 셀프 유통)이 목록을 공개한다.
  미러볼뮤직(사이트 없음·인스타만)·사운드리퍼블리카(사이트에 발매 목록 없음)·OGQ 블렌딩(앱 화면뿐, 사이트맵 없음)은 목록이 없다.
- 어디서: https://www.muzeplatform.com/albums/released/ (쪽당 60장, 최신순). robots.txt 허용(/admin·/player·/media 만 막음).
  표지 그림(/media)은 받지 않는다. 장르는 같은 목록의 장르 거르기(?genre=)로 붙인다.
- 저장: 앨범 제목·아티스트·발매일·UPC(링크 번호)만. 음원·표지·연락처는 저장하지 않는다.
- 동요·태교·오디오북 같은 음악 아닌 장르와 트로트·성인가요는 뺀다(인디 신인 대상 아님).
- 형식: docs/csv_spec.md / scripts/csv_schema.py raw_kr_release. 출처 역할은 config/source_roles.json '발매:muzeplatform' = 검증 대기.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from csv_schema import TABLES  # noqa: E402
from normalize import artist_key, title_key  # noqa: E402
import run_log  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.muzeplatform.com"
LIST_URL = BASE + "/albums/released/?genre={genre}&q=&page={page}"
USER_AGENT = "gigle-research/0.1 (+https://github.com/leegmyung/gigle-research)"
KST = timezone(timedelta(hours=9))
COLUMNS = [f.name for f in TABLES["raw_kr_release"]["fields"]]
STATE = ROOT / "data" / "raw" / "state" / "muzeplatform_seen.json"
MAX_PAGES = 60
REQUEST_DELAY_SEC = 0.3
TIMEOUT_SEC = 20
DISTRIBUTOR = "뮤즈플랫폼"
# 장르 거르기로 확인해 붙이는 장르(사이트 표기 그대로). SKIP 장르는 저장하지 않는다.
TAG_GENRES = ("록", "Alternative", "팝", "랩/힙합", "R&B/소울", "인디", "재즈", "포크", "발라드", "블루스", "메탈",
              "일렉트로니카", "EDM", "댄스", "클럽/댄스", "국악", "뉴에이지", "OST", "라틴", "J-POP", "뮤지컬", "게임음악")
SKIP_GENRES = frozenset({"태교", "시낭송", "어린이", "오디오북", "나레이션", "키즈팝", "트로트", "성인가요", "캐롤",
                         "종교음악", "CCM", "뮤직테라피", "성악/가곡", "오페라", "클래식", "민중가요"})

CARD = re.compile(r'<a href="/links/(\d+)">(.*?)(?=<a href="/links/|\Z)', re.S)
TITLE = re.compile(r"<h3[^>]*>(.*?)</h3>", re.S)
ARTIST = re.compile(r'<p class="text-sm[^"]*">(.*?)</p>', re.S)
DATE = re.compile(r'<p class="text-xs[^"]*">\s*(\d{4}-\d{2}-\d{2})\s*</p>')
PAGE_NO = re.compile(r"[?&]page=(\d+)")
TAG = re.compile(r"<[^>]+>")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", text or ""))).strip()


def parse_page(page: str) -> List[dict]:
    """목록 쪽 HTML → [{upc, title, artist, date}]. 아티스트·발매일이 없는 카드는 뺀다."""
    out, seen = [], set()
    for upc, body in CARD.findall(page or ""):
        m_t, m_a, m_d = TITLE.search(body), ARTIST.search(body), DATE.search(body)
        if upc in seen or not (m_t and m_a and m_d) or not _clean(m_a.group(1)):
            continue
        seen.add(upc)
        out.append({"upc": upc, "title": _clean(m_t.group(1)), "artist": _clean(m_a.group(1)), "date": m_d.group(1)})
    return out


def last_page(page: str) -> int:
    nums = [int(n) for n in PAGE_NO.findall(page or "")]
    return max(nums) if nums else 1


def drop_seen(items: Iterable[dict], seen: set) -> List[dict]:
    return [i for i in items if i["upc"] not in seen]


def to_rows(items: Iterable[dict], genres: Dict[str, str], collected_at: str) -> List[dict]:
    rows = []
    for it in items:
        genre = genres.get(it["upc"], "")
        if genre in SKIP_GENRES:
            continue
        rows.append({**{c: "" for c in COLUMNS},
                     "collected_at": collected_at, "source": "muzeplatform", "collector": "script",
                     "source_id": it["upc"], "released_at": it["date"], "artist_text": it["artist"],
                     "title": it["title"], "genre": genre, "release_url": f"{BASE}/links/{it['upc']}",
                     "distributor_text": DISTRIBUTOR, "artist_key": artist_key(it["artist"]),
                     "title_key": title_key(it["title"])})
    return rows


def collect_list(fetch: Callable[[str], str], seen: set, max_pages: int = MAX_PAGES, genre: str = "",
                 stop_on_seen: bool = True) -> List[dict]:
    """1쪽부터 넘기며 카드를 모은다. 빈 쪽, 마지막 쪽, (stop_on_seen 이면) 전부 본 카드뿐인 쪽에서 멈춘다."""
    items, page, last = [], 1, max_pages
    while page <= min(last, max_pages):
        html_text = fetch(LIST_URL.format(genre=urllib.parse.quote(genre), page=page))
        cards = parse_page(html_text)
        if not cards:
            break
        if page == 1:
            last = last_page(html_text)
        fresh = drop_seen(cards, seen | {i["upc"] for i in items})   # 넘기는 동안 목록이 밀려 같은 앨범이 다시 나올 수 있음
        items.extend(fresh)
        if stop_on_seen and not fresh:
            break
        page += 1
    return items


def genre_map(fetch: Callable[[str], str], wanted: set, max_pages: int) -> Dict[str, str]:
    """장르 거르기 목록을 넘기며 wanted(UPC) 에 장르를 붙인다. 한 앨범이 여러 장르면 처음 본 것."""
    out: Dict[str, str] = {}
    for g in TAG_GENRES + tuple(sorted(SKIP_GENRES)):
        if wanted <= set(out):
            break
        for it in collect_list(fetch, set(), max_pages=max_pages, genre=g, stop_on_seen=False):
            if it["upc"] in wanted:
                out.setdefault(it["upc"], g)
    return out


def http_fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    time.sleep(REQUEST_DELAY_SEC)
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as res:
        return res.read().decode("utf-8", errors="replace")


def _load_seen(path: Path) -> set:
    try:
        return set(json.loads(path.read_text(encoding="utf-8")).get("seen", []))
    except (OSError, ValueError):
        return set()


def write_csv(rows: List[dict], out_dir: Path, day: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"raw_kr_release_{day}_muzeplatform.csv"
    if path.exists():   # 원본은 고치지 않는다
        path = out_dir / f"raw_kr_release_{day}_muzeplatform_{datetime.now(KST):%H%M%S}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="뮤즈플랫폼 신보 수집 (후보 신호: 발매)")
    ap.add_argument("--all", action="store_true", help="목록 끝까지 (처음 한 번)")
    args = ap.parse_args(argv)
    now = datetime.now(KST).replace(microsecond=0)
    seen = _load_seen(STATE)
    try:
        items = drop_seen(collect_list(http_fetch, seen, stop_on_seen=not args.all), seen)
        genres = genre_map(http_fetch, {i["upc"] for i in items}, MAX_PAGES if args.all else 2) if items else {}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"❌ 뮤즈플랫폼 수집 실패: {e}", file=sys.stderr)
        return 1
    rows = to_rows(items, genres, now.isoformat())
    path = write_csv(rows, ROOT / "data" / "raw", f"{now:%Y-%m-%d}") if rows else None
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"seen": sorted(seen | {i["upc"] for i in items})}), encoding="utf-8")
    skipped = len(items) - len(rows)
    run_log.record_run("muzeplatform", "raw_kr_release", len(rows), f"{now:%Y-%m-%d}")   # 새 앨범 0장인 조용한 날도 '잘 돈 날'
    print(f"✅ 뮤즈플랫폼 새 앨범 {len(items)}장 → {len(rows)}행" + (f" (음악 아닌 장르 {skipped}장 뺌)" if skipped else "")
          + (f" → {path}" if path else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
