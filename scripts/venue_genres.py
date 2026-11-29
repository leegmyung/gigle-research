"""공연장 대표 장르 (2026-11-29 사용자 피드백 '공연장마다 장르도 설정') — venue_profiles.py 가 불러 genres·genre_basis 를 붙인다.

규칙:
- 그 공연장에 최근 2년(기준일 포함, 예정 공연 제외) 선 팀을 팀당 한 번씩 센다.
- 장르가 '확인된' 팀만 쓴다 = teams.csv genre_confidence 가 profile(멜론 프로필)·press(기사 장르 표시).
  추정(inferred·review)은 쓰지 않는다 (docs/genre_fill.md 2026-11-27 결정과 같은 기준).
  (genre_fill.py 는 거꾸로 공연장 장르 분포로 '팀' 장르를 추정하는 것 — 여기 결과를 쓰지 않는다.)
- 확인된 팀이 MIN_TEAMS 미만이면 정하지 않는다(빈 목록 + 근거에 팀 수).
- 확인된 팀이 모자라면 이름에 장르가 박힌 곳(재즈·힙합·메탈·포크)만 그 장르(근거 '이름').
- 대표 장르 = 가장 많은 장르 1개 + 비율 SECOND_SHARE 이상인 두 번째 장르(최대 2개).
- 사람이 config/venues_kr.json 의 genre_manual(글자 또는 목록, 최대 2개)·genre_manual_note 를 적으면 그것이 이긴다.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

WINDOW = timedelta(days=730)
MIN_TEAMS = 5
SECOND_SHARE = 0.25
MAX_GENRES = 2
CONFIRMED = frozenset({"profile", "press"})
# 확인된 팀이 모자랄 때만: 이름에 장르가 박힌 곳 (재즈클럽·힙합 라운지) — 근거에 '이름' 으로 남김
NAME_HINTS = ((re.compile(r"재즈|jazz", re.I), "재즈"), (re.compile(r"힙합|hip-?hop", re.I), "힙합"),
              (re.compile(r"메탈|metal", re.I), "메탈·하드코어"), (re.compile(r"포크|folk", re.I), "포크·싱어송라이터"))

Gig = Tuple[str, date, str]


def confirmed_genres(team_rows: Iterable[dict]) -> Dict[str, str]:
    """teams.csv 줄 → {팀: 확인된 장르}."""
    return {r["team_key"]: r["primary_genre"].strip() for r in team_rows
            if (r.get("genre_confidence") or "") in CONFIRMED and (r.get("primary_genre") or "").strip()}


def parse_manual(value: object) -> List[str]:
    """genre_manual 칸: '재즈' 또는 ['록·밴드', '재즈'] → 최대 2개 목록."""
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, (list, tuple)):
        items = [x for x in value if isinstance(x, str)]
    else:
        return []
    return [x.strip() for x in items if x.strip()][:MAX_GENRES]


def name_hint(venue: str) -> str:
    return next((g for rx, g in NAME_HINTS if rx.search(venue or "")), "")


def _basis(n: int, counts: Counter) -> str:
    shares = " · ".join(f"{g} {c / n:.0%}" for g, c in counts.most_common(3))
    return f"최근 2년 장르 확인된 팀 {n}팀: {shares}"


def pick(counts: Counter) -> List[str]:
    """가장 많은 장르 + 비율 25% 이상인 두 번째 장르."""
    n = sum(counts.values())
    ranked = counts.most_common()
    out = [ranked[0][0]]
    if len(ranked) > 1 and ranked[1][1] / n >= SECOND_SHARE:
        out.append(ranked[1][0])
    return out


def venue_genres(gigs: Sequence[Gig], team_genre: Dict[str, str], as_of: date,
                 manual: Optional[Dict[str, dict]] = None) -> Dict[str, dict]:
    """{공연장: {genres: [...], genre_basis: 글, genre_counts: {장르: 팀 수}}}. manual = {공연장: {genres, note}}."""
    start = as_of - WINDOW
    teams_at: Dict[str, set] = defaultdict(set)
    for t, d, v in gigs:
        if start < d <= as_of:
            teams_at[v].add(t)
    out: Dict[str, dict] = {}
    for v, teams in teams_at.items():
        counts = Counter(team_genre[t] for t in teams if t in team_genre)
        n = sum(counts.values())
        if n < MIN_TEAMS:
            hint = name_hint(v)
            few = f"최근 2년 장르 확인된 팀 {n}팀"
            out[v] = {"genres": [hint] if hint else [], "genre_counts": dict(counts),
                      "genre_basis": f"이름에 '{hint}' 표시 ({few}이라 이름으로)" if hint
                      else f"{few} — {MIN_TEAMS}팀 미만이라 정하지 않음"}
        else:
            out[v] = {"genres": pick(counts), "genre_counts": dict(counts), "genre_basis": _basis(n, counts)}
    for v, m in (manual or {}).items():
        genres = parse_manual(m.get("genres"))
        if not genres:
            continue
        note = (m.get("note") or "").strip()
        auto = out.get(v, {})
        out[v] = {"genres": genres, "genre_counts": auto.get("genre_counts", {}),
                  "genre_basis": "사람이 정함" + (f" — {note}" if note else "")
                  + (f" (자동 계산: {auto['genre_basis']})" if auto.get("genre_basis") else "")}
    return out
