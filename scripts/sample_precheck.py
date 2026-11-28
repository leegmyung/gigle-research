"""표본 검사 미리 보기 — 사람이 누르기 전에 기계가 다른 출처와 견줘 '일치·불일치'를 붙인다 (2026-11-29).

scripts/quality_sample.py 가 부른다 (따로 실행하지 않음). 표본 줄마다 선택 칸 두 개를 붙인다:
  machine       agree(다른 출처와 일치) · disagree(불일치) · 빈칸(견줄 출처가 없거나 기계가 판단하지 않음)
  machine_note  한 줄 근거 (어느 출처가 뭐라고 하는지)
규칙:
  데뷔일      프로필 첫 발매 연도 vs iTunes · MusicBrainz · 벅스(아티스트 화면) 연도 — 모두 같으면 일치, 하나라도 다르면 불일치
  장르        출처별 장르(멜론·스포티파이 프로필, 발매 플랫폼별, 벅스 아티스트 화면) — 2곳 이상이 모두 대표 장르와 같으면 일치,
              다른 갈래를 말하는 출처가 있으면 불일치, 출처가 하나뿐이면 판단 안 함
  링크        인스타: 다른 출처(인디고·인디스트릿 팀 페이지, MusicBrainz)가 같은 계정이면 일치, 다른 계정을 적었으면 불일치
              멜론·스포티파이·유튜브: 수집 때 남긴 연결 확신도(scripts/quality_tags.py)가 high 면 일치, mid(동명 여럿)면 판단 안 함
  공연 출연진  같은 날 그 팀 공연이 다른 출처에도 있으면 일치
  수상·선정    근거 링크(원본 줄)가 2개 이상이면 일치
기계의 답은 '참고'다 — 정확도(맞음 ÷ (맞음+틀림))는 사람이 누른 것만 센다. 사람은 불일치와 빈칸부터 보면 된다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Mapping, Sequence, Set, Tuple

AGREE, DISAGREE, UNKNOWN = "agree", "disagree", ""
COLUMNS = ["machine", "machine_note"]
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
INSTA = re.compile(r"instagram\.com/([A-Za-z0-9_.]+)")
PLATFORM_HOST = (("melon.com", "melon", "멜론"), ("spotify.com", "spotify", "스포티파이"), ("youtube.com", "youtube", "유튜브"),
                 ("youtu.be", "youtube", "유튜브"))
Verdict = Tuple[str, str]


@dataclass(frozen=True)
class Context:
    """견줄 재료 (없는 것은 빈 값)."""
    teams: Mapping[str, Mapping] = field(default_factory=dict)
    other_years: Mapping[str, Mapping[str, str]] = field(default_factory=dict)        # 팀 → {출처 이름: 연도} (프로필 밖 출처)
    genre_votes: Mapping[str, Mapping[str, str]] = field(default_factory=dict)        # 팀 → {출처 이름: 대표 장르 이름}
    other_instagram: Mapping[str, Set[str]] = field(default_factory=dict)             # 팀 → 다른 출처가 적은 인스타 계정(소문자)
    link_confidence: Mapping[Tuple[str, str], str] = field(default_factory=dict)      # (팀, 플랫폼) → high·mid
    gig_sources: Mapping[Tuple[str, str], Set[str]] = field(default_factory=dict)     # (팀, 날짜) → 그날 공연을 적은 출처들
    outcome_evidence: Mapping[Tuple[str, str], int] = field(default_factory=dict)     # (팀, 발표일) → 근거 링크 수


# ---------- 항목별 규칙 ----------
def _debut(row: Mapping, ctx: Context) -> Verdict:
    year = ((ctx.teams.get(row["team_key"]) or {}).get("first_release") or "")[:4]
    others = ctx.other_years.get(row["team_key"]) or {}
    if not year or not others:
        return UNKNOWN, "견줄 다른 출처 없음"
    said = " · ".join(f"{s} {y}" for s, y in sorted(others.items()))
    return (AGREE if all(y == year for y in others.values()) else DISAGREE), said


def _genre(row: Mapping, ctx: Context) -> Verdict:
    genre = ((ctx.teams.get(row["team_key"]) or {}).get("primary_genre") or "").strip()
    votes = ctx.genre_votes.get(row["team_key"]) or {}
    off = {s: g for s, g in votes.items() if g != genre}
    if genre and off:
        return DISAGREE, " · ".join(f"{s} {g}" for s, g in sorted(off.items()))
    if genre and len(votes) >= 2:
        return AGREE, f"{' · '.join(sorted(votes))} 모두 {genre}"
    return UNKNOWN, "장르를 적은 출처가 하나뿐" if votes else "견줄 다른 출처 없음"


def _link(row: Mapping, ctx: Context) -> Verdict:
    url, key = row.get("evidence_url") or "", row["team_key"]
    ig = INSTA.search(url)
    if ig:
        handle, others = ig.group(1).lower(), ctx.other_instagram.get(key) or set()
        if handle in others:
            return AGREE, "다른 출처(팀 페이지·MusicBrainz)도 같은 계정"
        if others:
            return DISAGREE, "다른 출처는 " + ", ".join(f"@{h}" for h in sorted(others))
        return UNKNOWN, "견줄 다른 출처 없음"
    for host, platform, label in PLATFORM_HOST:
        if host in url:
            conf = ctx.link_confidence.get((key, platform), "")
            if conf == "high":
                return AGREE, f"{label}: 같은 이름의 다른 아티스트가 없거나 팀 페이지에 적힌 연결"
            return UNKNOWN, (f"{label}: 같은 이름이 여럿이거나 이름 검색으로 찾음 — 직접 확인" if conf else "연결 근거 기록 없음")
    return UNKNOWN, ""


def _lineup(row: Mapping, ctx: Context) -> Verdict:
    day = DATE.search(row.get("detail") or "")
    stated = re.search(r"\(출처 ([^)]+)\)", row.get("detail") or "")
    sources = set(ctx.gig_sources.get((row["team_key"], day.group(0)), set())) if day else set()
    others = sources - ({stated.group(1)} if stated else set())
    return (AGREE, f"{', '.join(sorted(others))} 에도 같은 날 공연") if others else (UNKNOWN, "이 공연을 적은 출처가 하나뿐")


def _outcome(row: Mapping, ctx: Context) -> Verdict:
    day = DATE.search(row.get("detail") or "")
    n = ctx.outcome_evidence.get((row["team_key"], day.group(0)), 0) if day else 0
    return (AGREE, f"근거 링크 {n}개가 같은 결과") if n >= 2 else (UNKNOWN, "근거 링크 1개 — 눌러서 확인" if n else "근거 링크 없음")


RULES = {"debut": _debut, "genre": _genre, "link": _link, "lineup": _lineup, "outcome": _outcome}


# ---------- 순수 함수 (tests/test_sample_precheck.py) ----------
def precheck(row: Mapping, ctx: Context) -> Verdict:
    """표본 한 줄 → (agree·disagree·'' , 한 줄 근거)."""
    rule = RULES.get(str(row.get("item") or ""))
    return rule(row, ctx) if rule else (UNKNOWN, "")


def annotate(rows: Sequence[Mapping], ctx: Context) -> List[dict]:
    out = []
    for r in rows:
        verdict, note = precheck(r, ctx)
        out.append({**r, "machine": verdict, "machine_note": note})
    return out


def summary(rows: Iterable[Mapping]) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {}
    for r in rows:
        c = out.setdefault(str(r.get("item") or ""), {"agree": 0, "disagree": 0, "unknown": 0})
        c[r.get("machine") or "unknown"] += 1
    return out
