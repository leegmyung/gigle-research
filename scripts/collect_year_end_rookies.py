"""연말 결산 '올해의 신인' 수집기 → data/raw/raw_outcome_<날짜>_yearend.csv (정답: musicy_rookie · izm_rookie)

    .venv/bin/python scripts/collect_year_end_rookies.py              # 두 곳, 음악취향Y 는 첫 쪽만 (12·1월 매일 돌려도 됨)
    .venv/bin/python scripts/collect_year_end_rookies.py --all        # 음악취향Y 목록 전체(7쪽) — 처음 한 번
    .venv/bin/python scripts/collect_year_end_rookies.py --site izm

- 왜: 예측 명단 채점(docs/predictions)에 새 정답이 제때 들어와야 한다. 정답은 거의 수동인데, 연말 결산 두 곳은 공개 목록이
  구조화돼 있어 자동으로 받을 수 있다(docs/outcome_calendar.md).
- 음악취향Y: Y-Choice '올해의 신인' 목록 http://musicy.kr/?c=choice&cidx=5&gp=N — 한 해 5팀, 순위(1위 = winner, 나머지 shortlist).
  결산 글이 12월 말 또는 다음 해 1월에 올라와서, 회차(round) = 작성일이 7월 이후면 그해, 아니면 전해.
  robots.txt 없음(404), http 만 열림(config/webzines.json 과 같음).
- IZM: API 제목 검색 '올해의 아티스트' → 'YYYY 올해의 아티스트 & 신인' 글의 <b>올해의 신인 - 이름</b>. 2025년 시작, 한 해 1팀.
  robots.txt 없음(404).
- 이미 넣은 정답(data/raw/raw_outcome_*.csv 의 같은 프로그램·회차·팀 키)은 다시 쓰지 않는다. 아이돌 등은 정답 정리 규칙
  (config/source_roles.json outcome_rules)이 적재 때 거른다.
"""
from __future__ import annotations

import argparse
import csv
import glob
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
from typing import Iterable, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from csv_schema import TABLES  # noqa: E402
from normalize import artist_key  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
COLUMNS = [f.name for f in TABLES["raw_outcome"]["fields"]]
USER_AGENT = "gigle-research/0.1 (+https://github.com/leegmyung/gigle-research)"
KST = timezone(timedelta(hours=9))
MUSICY_LIST = "http://musicy.kr/?c=choice&cidx=5&gp={page}"
MUSICY_VIEW = "http://musicy.kr/?c=choice&s=1&cidx=5&gbn=view&ix={ix}"
MUSICY_PAGES = 7
IZM_SEARCH = "https://api.izm.co.kr/api/content/?search={q}&page_size=20"
IZM_ITEM = "https://api.izm.co.kr/api/content/{id}/"
IZM_POST = "https://www.izm.co.kr/posts?id={id}"
DELAY_SEC = 1.0
TIMEOUT_SEC = 20
ROUND_SAME_YEAR_FROM_MONTH = 7     # 7월 이후 작성 = 그해 결산, 1~6월 = 전해 결산

ITEM = re.compile(r"<li>(.*?)</li>", re.S)
IX = re.compile(r"gbn=view&(?:amp;)?ix=(\d+)")
RANK = re.compile(r'class="y_ranking"><strong>(\d+)</strong>')
ALBUM = re.compile(r'class="y_album">(.*?)</strong>', re.S)
ARTIST = re.compile(r'class="y_artist">(.*?)</span>', re.S)
PUBLISHED = re.compile(r'class="by">.*?<span>(\d{4})\.(\d{2})\.(\d{2})</span>', re.S)
IZM_TITLE = re.compile(r"^\s*(\d{4})\s*올해의 아티스트\s*&\s*신인")
IZM_ROOKIE = re.compile(r"<b>\s*올해의 신인\s*-\s*(.*?)\s*</b>", re.S)
TAG = re.compile(r"<[^>]+>")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", text or ""))).strip()


# ---------- 음악취향Y ----------

def parse_musicy_choice(page: str) -> List[dict]:
    out, seen = [], set()
    for li in ITEM.findall(page or ""):
        m_ix, m_ar, m_pub = IX.search(li), ARTIST.search(li), PUBLISHED.search(li)
        if not (m_ix and m_ar and m_pub) or m_ix.group(1) in seen or not _clean(m_ar.group(1)):
            continue
        seen.add(m_ix.group(1))
        m_rank, m_al = RANK.search(li), ALBUM.search(li)
        out.append({"ix": m_ix.group(1), "artist": _clean(m_ar.group(1)), "album": _clean(m_al.group(1)) if m_al else "",
                    "rank": int(m_rank.group(1)) if m_rank else 0, "published": "-".join(m_pub.groups())})
    return out


def musicy_round(published: str) -> str:
    y, m = int(published[:4]), int(published[5:7])
    return str(y if m >= ROUND_SAME_YEAR_FROM_MONTH else y - 1)


def musicy_rows(items: Iterable[dict], collected_at: str) -> List[dict]:
    return [{"collected_at": collected_at, "source": "musicy", "collector": "script", "program": "musicy_rookie",
             "round": musicy_round(it["published"]), "announced_at": it["published"],
             "result": "winner" if it["rank"] == 1 else "shortlist", "artist_text": it["artist"],
             "url": MUSICY_VIEW.format(ix=it["ix"]),
             "note": f"{it['rank']}위; 음악취향Y 올해의 신인(Y-Choice); 앨범 '{it['album']}'; 작성일 {it['published']}"}
            for it in items]


# ---------- IZM ----------

def parse_izm_rookie(item: dict) -> List[dict]:
    m = IZM_TITLE.search(item.get("title") or "")
    if not m:
        return []
    names = [_clean(n) for n in IZM_ROOKIE.findall(item.get("content") or "")]
    return [{"round": m.group(1), "name": n, "date": str(item.get("created") or "")[:10],
             "url": IZM_POST.format(id=item.get("id"))} for n in names if n]


def izm_rows(found: Iterable[dict], collected_at: str) -> List[dict]:
    return [{"collected_at": collected_at, "source": "izm", "collector": "script", "program": "izm_rookie",
             "round": f["round"], "announced_at": f["date"], "result": "winner", "artist_text": f["name"],
             "url": f["url"], "note": f"IZM {f['round']} 올해의 신인(연말결산 '올해의 아티스트 & 신인')"} for f in found]


# ---------- 이미 넣은 정답 ----------

def known_outcomes(raw_dir: Path = RAW) -> Set[Tuple[str, str, str]]:
    out = set()
    for p in glob.glob(str(Path(raw_dir) / "raw_outcome_*.csv")):
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out.add((r.get("program", ""), str(r.get("round", "")), artist_key(r.get("artist_text", ""))))
    return out


def drop_known(rows: Iterable[dict], known: Set[Tuple[str, str, str]]) -> List[dict]:
    return [r for r in rows if (r["program"], r["round"], artist_key(r["artist_text"])) not in known]


# ---------- 받기 ----------

def http_get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    time.sleep(DELAY_SEC)
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as res:
        return res.read().decode("utf-8", errors="replace")


def collect_musicy(pages: int, collected_at: str) -> List[dict]:
    items = []
    for p in range(1, pages + 1):
        got = parse_musicy_choice(http_get(MUSICY_LIST.format(page=p)))
        if not got:
            break
        items.extend(got)
    return musicy_rows(items, collected_at)


def collect_izm(collected_at: str) -> List[dict]:
    res = json.loads(http_get(IZM_SEARCH.format(q=urllib.parse.quote("올해의 아티스트"))))
    found = []
    for it in res.get("results", []):
        if IZM_TITLE.search(it.get("title") or ""):
            found.extend(parse_izm_rookie(json.loads(http_get(IZM_ITEM.format(id=it["id"])))))
    return izm_rows(found, collected_at)


def write_csv(rows: List[dict], out_dir: Path, day: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"raw_outcome_{day}_yearend.csv"
    if path.exists():   # 원본은 고치지 않는다
        path = out_dir / f"raw_outcome_{day}_yearend_{datetime.now(KST):%H%M%S}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="연말 결산 올해의 신인 (음악취향Y·IZM) → raw_outcome")
    ap.add_argument("--site", choices=("musicy", "izm"), action="append", help="한 곳만 (여러 번 가능)")
    ap.add_argument("--all", action="store_true", help=f"음악취향Y 목록 전체({MUSICY_PAGES}쪽)")
    args = ap.parse_args(argv)
    now = datetime.now(KST).replace(microsecond=0)
    sites = args.site or ["musicy", "izm"]
    rows, report = [], []
    for site in sites:
        try:
            got = collect_musicy(MUSICY_PAGES if args.all else 1, now.isoformat()) if site == "musicy" else collect_izm(now.isoformat())
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            report.append(f"⚠️ {site}: 실패 ({e})")
            continue
        report.append(f"  {site}: 목록 {len(got)}행")
        rows.extend(got)
    fresh = drop_known(rows, known_outcomes())
    path = write_csv(fresh, RAW, f"{now:%Y-%m-%d}") if fresh else None
    print("\n".join(report + [f"✅ 새 정답 {len(fresh)}행 (이미 있는 {len(rows) - len(fresh)}행 뺌)" + (f" → {path}" if path else "")]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
