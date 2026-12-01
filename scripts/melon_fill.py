"""멜론 아티스트 상세(detail.htm)가 '페이지를 찾을 수 없습니다'일 때(2026-11-28~) 빈칸 채우기 — 순수 함수만.

- 소속사·장르: 본인 최신 앨범 상세(album/detail.htm)의 정보 칸 → album_facts
  (collect_platforms.parse_melon_detail 을 그대로 씀. 소속사 = 기획사. 발매사는 유통·레이블이라 소속사로 안 씀)
- 국적(과 장르 예비): 검색 결과 카드 글(outcome_melon_match.json 의 desc) → card_facts
  통합검색 카드: '아티스트명 태유 대한민국/남성/솔로 음악장르 발라드, 인디음악 곡재생 … 팬 62'
  아티스트 검색 카드: '… 국적 대한민국 활동유형 남성, 그룹 활동년대 2020 활동장르 댄스, 랩/힙합 데뷔(곡) …'
collect_artists.py 가 쓴다 (tests/test_collect_artists.py DetailDownFillTest).
"""
from __future__ import annotations

import re
from typing import Dict, Mapping, Optional

from collect_platforms import parse_melon_detail

_NATION_LABEL = re.compile(r"국적\s+(\S+)")
_NATION_TRIPLE = re.compile(r"(?:^|\s)([^\s/]+)/(?:남성|여성|혼성)/")
_GENRE = re.compile(r"(?:음악장르|활동장르)(.*?)(?=\s(?:곡재생|팬맺기|팬|데뷔|활동년대)\b|$)")


def _genres(text: str) -> str:
    return "|".join(g.strip() for g in (text or "").split(",") if g.strip())


def album_facts(html: Optional[str]) -> Dict[str, str]:
    """앨범 상세 정보 칸 HTML → {genre: 'A|B', agency: 기획사}. 칸이 없으면 빈칸."""
    if not html:
        return {"genre": "", "agency": ""}
    d = parse_melon_detail(html)
    return {"genre": d.get("genre", ""), "agency": d.get("label", "")}


def card_facts(desc: Optional[str]) -> Dict[str, str]:
    """검색 결과 카드 글 → {nationality, genre: 'A|B'}. 못 읽으면 빈칸."""
    d = desc or ""
    m = _NATION_LABEL.search(d) or _NATION_TRIPLE.search(d)
    g = _GENRE.search(d)
    return {"nationality": m.group(1) if m else "", "genre": _genres(g.group(1)) if g else ""}


def fill_from_card(row: Mapping[str, str], desc: Optional[str]) -> Dict[str, str]:
    """프로필 줄의 빈 국적·장르만 카드 글로 채운 새 dict (원본은 그대로)."""
    facts = card_facts(desc)
    return {**row, **{k: v for k, v in facts.items() if v and not (row.get(k) or "").strip()}}


def rematch_misses(matches: Mapping, misses: Mapping, en: Mapping, matcher) -> tuple:
    """이름 불일치로 남은 이름을 저장된 검색 후보 + 영문 활동명(en_names.json)으로 다시 맞춤 — 멜론 요청 없음.
    matcher = collect_artists.loose_match. → (새 matches, 새 misses, 맞춘 이름 목록). 원본은 그대로."""
    new_m, new_mi, fixed = dict(matches), dict(misses), []
    for name, miss in misses.items():
        if matches.get(name, "") is not None or (miss or {}).get("kind") != "mismatch" or not en.get(name):
            continue
        hit = matcher(name, miss.get("candidates") or [], en[name])
        if hit:
            new_m[name] = {**hit, "source": "en_names"}
            new_mi.pop(name, None)
            fixed.append(name)
    return new_m, new_mi, fixed
