"""인디고 공연장 페이지의 소개 글 모으기 → data/raw/state/indiego_venue_intros.json (커밋 안 함, 공연장 종류의 공개 근거).

    .venv/bin/python scripts/venue_intros.py            # 사이트맵의 공연장 페이지를 읽어 캐시에 더함 (이미 읽은 곳은 건너뜀)

인디고(indiego.co.kr) robots.txt 는 /venues/ 를 허용한다. 페이지마다 JSON-LD(MusicVenue)에 이름·소개·주소가 있다.
소개 글의 낱말로 종류를 정하는 규칙(intro_type)은 scripts/venue_types.py --fill-undecided 가 '미정' 공연장에만 쓴다.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "raw" / "state" / "indiego_venue_intros.json"
SITEMAP = "https://www.indiego.co.kr/venues/sitemap.xml"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"

# (종류, 낱말) — 위가 먼저: '라이브 카페'는 카페, '라이브 클럽·하우스'는 라이브클럽
INTRO_RULES: List[Tuple[str, str]] = [
    ("creation_center", r"음악\s?창작소|창작\s?지원"),
    ("cafe", r"라이브\s?카페|카페|커피|라운지|살롱|펍|술집|와인\s?바|재즈\s?바|LP\s?바|뮤직\s?바|\b바\b|바\(bar\)|\bbar\b"),
    ("live_club", r"라이브\s?클럽|라이브\s?하우스|재즈\s?클럽|live\s?club|live\s?house|클럽"),
    ("theater", r"소극장|블랙박스\s?극장|씨어터|시어터"),
    ("hall", r"아트\s?홀|대공연장|공연장\s?홀|콘서트\s?홀|아트센터"),
    # 마지막: '…에 있는 공연장이다'처럼 단독 공연장이라고 쓴 문장 = 작은 단독 공연장(라이브클럽).
    # 인디고 기본 문구('이름 공연장')는 문장이 아니라 안 걸림
    ("live_club", r"공연\s?(?:장|공간)(?:이다|이자|으로|겸)|겸\s?(?:라이브\s?)?공연장|규모의\s?공연장"),
]


def parse_sitemap(xml: str) -> List[str]:
    return re.findall(r"<loc>([^<]+/venues/[^<]+)</loc>", xml or "")


def parse_venue_page(html: str) -> Optional[dict]:
    """JSON-LD MusicVenue → {name, description, url, address}. 없으면 None."""
    for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html or "", re.S):
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        for d in data if isinstance(data, list) else [data]:
            if isinstance(d, dict) and d.get("@type") == "MusicVenue":
                addr = d.get("address")
                addr = addr.get("streetAddress", "") if isinstance(addr, dict) else str(addr or "")
                same = d.get("sameAs") or []
                return {"name": str(d.get("name") or ""), "description": str(d.get("description") or ""),
                        "url": str(d.get("url") or ""), "address": addr,
                        "same_as": [str(x) for x in (same if isinstance(same, list) else [same]) if x]}   # 공식 계정·누리집
    return None


HALL_SEATS = 401   # 소개 글에 이만큼 이상 객석·수용이 적혀 있으면 홀 (venue_types.HALL_MIN 과 같음)


def _quote(text: str, m) -> str:
    s, e = max(0, m.start() - 15), min(len(text), m.end() + 10)
    return text[s:e].strip()


def intro_type(text: str) -> Tuple[str, str]:
    """(종류, 걸린 낱말이 든 짧은 인용) — 못 정하면 ('', ''). 창작소 → 객석 401석 이상(홀) → 낱말 규칙 순."""
    text = text or ""
    m = re.search(INTRO_RULES[0][1], text, re.I)
    if m:
        return INTRO_RULES[0][0], _quote(text, m)
    for m in re.finditer(r"([0-9][0-9,]{2,})\s?(?:석|명)", text):
        if int(m.group(1).replace(",", "")) >= HALL_SEATS:
            return "hall", _quote(text, m)
    for kind, pat in INTRO_RULES[1:]:
        m = re.search(pat, text, re.I)
        if m:
            return kind, _quote(text, m)
    return "", ""


def _fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")


def crawl(fetch: Callable[[str], str], cache: Dict[str, dict]) -> Dict[str, dict]:
    """사이트맵의 공연장 페이지 중 캐시에 없는 것만 읽어 캐시(같은 사전)에 더하고 돌려줌."""
    for url in parse_sitemap(fetch(SITEMAP)):
        if url in cache:
            continue
        try:
            got = parse_venue_page(fetch(url))
        except OSError:
            continue
        if got:
            cache[url] = {**got, "url": got.get("url") or url}
    return cache


def load_cache(path: Path = CACHE) -> Dict[str, dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def main(argv=None) -> int:
    argparse.ArgumentParser(description="인디고 공연장 소개 글 → data/raw/state/indiego_venue_intros.json").parse_args(argv)
    cache = load_cache()
    before = len(cache)
    crawl(_fetch, cache)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    typed = sum(1 for x in cache.values() if intro_type(x.get("description", ""))[0])
    print(f"인디고 공연장 소개 {len(cache)}곳 (새로 {len(cache) - before}) · 소개 글로 종류가 정해지는 곳 {typed} → {CACHE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
