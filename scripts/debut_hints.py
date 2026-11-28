"""데뷔 힌트 — 프로필 첫 발매(first_release)가 없는 팀에 다른 출처의 가장 이른 기록을 확신도와 함께 붙인다 (2026-11-29).

    .venv/bin/python scripts/debut_hints.py        # → docs/lab/data/debut_hints.csv

대상: 오늘 상위 300 후보 + 정답 팀 중 teams.csv 의 first_release 가 빈 팀.
이건 '힌트'다 — 신인 판정(teams.csv first_release · newcomer_check)과 점수는 건드리지 않는다.
벅스 발매 기록은 2022년 하반기부터라 그 전에 낸 팀을 신인으로 잘못 볼 수 있어서(2026-11-29 결정: 힌트로만).

출처와 확신도 (profile > press > inferred > inferred_low — 프로필 값은 이미 first_release 에 있어 여기엔 없음):
  press         벅스 아티스트 화면(발매 앨범 목록의 가장 이른 발매일 · '데뷔' 칸 — scripts/collect_bugs_artists.py)
                · MusicBrainz 활동 시작·첫 발매 · iTunes(곡 제목이 우리 발매 기록과 일치한 프로필)
  inferred      iTunes(이름·연도만 맞음) · 우리 발매 기록의 가장 이른 줄(벅스·포크라노스·멜론·지니·FLO 신보 목록)
  inferred_low  벅스 기록뿐이고 2022년(기록이 시작된 해) — 실제 데뷔는 더 이를 수 있음
칸: team_key · debut_hint(YYYY-MM-DD) · confidence · source(고른 출처) · sources(본 출처 전부 '이름 연도') · note
    · press_sources(힌트와 같은 해를 말하는 press 급 독립 출처 수 — 벅스·MusicBrainz·iTunes 제목 일치. 2 이상이면
      scripts/review_queue.py 가 review_auto.json 에 debut_overrides 후보로 올린다. 적용은 사람이.)
점수판(scripts/quality_scorecard.py)이 읽어 '데뷔일 (힌트 포함)' 채움률을 따로 보여 준다.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quality_tags as qt  # noqa: E402

OUT = qt.LAB / "debut_hints.csv"
COLUMNS = ["team_key", "debut_hint", "confidence", "source", "sources", "note", "press_sources"]
RELEASE_BRANCH = "발매"
BUGS_FLOOR = "2023-01-01"               # 벅스 과거 발매 기록이 시작된 해(2022) 다음 날짜
RAW_GROUP = {"mb_begin": "musicbrainz", "mb_first": "musicbrainz"}
# 고르는 순서와 확신도 — 앞에 있을수록 먼저 쓴다
ORDER: Tuple[Tuple[str, str], ...] = (("bugs_album", "press"), ("musicbrainz", "press"), ("itunes_titles", "press"),
                                      ("bugs_profile", "press"), ("itunes_year", "inferred"))
PRESS_GROUP = {"bugs_album": "bugs", "bugs_profile": "bugs", "musicbrainz": "musicbrainz", "itunes_titles": "itunes"}   # 독립 출처 묶음
BUGS_OK = ("linked", "search")          # 동명 의심(suspect)·못 찾은 팀의 벅스 값은 쓰지 않는다
Evidence = Mapping[str, Mapping[str, Tuple[str, str]]]


# ---------- 순수 함수 (tests/test_debut_hints.py) ----------
def source_dates(ev: Evidence, signals: Iterable[Mapping], itunes: Mapping[str, Mapping],
                 bugs: Optional[Mapping[str, Mapping]] = None) -> Dict[str, Dict[str, str]]:
    """팀 → {출처: 가장 이른 날짜}. 프로필(멜론·스포티파이)과 공연·기사 신호는 뺀다(프로필은 first_release, 공연은 데뷔가 아님)."""
    out: Dict[str, Dict[str, str]] = {}

    def put(team: str, source: str, day: str) -> None:
        cur = out.setdefault(team, {})
        if day and (source not in cur or day < cur[source]):
            cur[source] = day

    for team, sources in ev.items():
        for source, (day, _what) in sources.items():
            if source in RAW_GROUP:
                put(team, RAW_GROUP[source], day)
            elif source == "itunes":
                put(team, "itunes_titles" if (itunes.get(team) or {}).get("confidence") == "titles" else "itunes_year", day)
    for s in signals:
        if s.get("branch") == RELEASE_BRANCH and s.get("team_key"):
            put(s["team_key"], f"release:{s.get('source') or ''}", (s.get("signal_date") or "")[:10])
    for team, e in (bugs or {}).items():
        if e.get("match") in BUGS_OK:
            put(team, "bugs_album", str(e.get("first_album") or ""))
            put(team, "bugs_profile", f"{e['debut']}-01-01" if e.get("debut") else "")
    return {t: d for t, d in out.items() if d}


def pick_hint(dates: Mapping[str, str]) -> Optional[dict]:
    """한 팀의 {출처: 날짜} → 힌트 한 줄(팀 키 빼고). 아는 것이 없으면 None."""
    if not dates:
        return None
    source = next((s for s, _ in ORDER if s in dates), None)
    confidence = dict(ORDER).get(source or "", "inferred")
    notes: List[str] = []
    if source is None:                                    # 발매 기록만 있음 → 가장 이른 줄
        source = min(dates, key=lambda s: (dates[s], s))
        if all(s == "release:bugs" for s in dates) and dates[source] < BUGS_FLOOR:
            confidence = "inferred_low"
            notes.append("벅스 기록이 2022년부터라 실제 데뷔는 더 이를 수 있음")
    other_years = sorted({d[:4] for s, d in dates.items() if s != source and d[:4] != dates[source][:4]})
    if other_years:
        notes.append(f"다른 출처는 {'·'.join(other_years)}년")
    year = dates[source][:4]
    press = {PRESS_GROUP[s] for s, d in dates.items() if s in PRESS_GROUP and d[:4] == year} if confidence == "press" else set()
    return {"debut_hint": dates[source], "confidence": confidence, "source": source,
            "sources": " · ".join(f"{s} {d[:4]}" for s, d in sorted(dates.items(), key=lambda kv: kv[1])), "note": " · ".join(notes),
            "press_sources": len(press)}


def build_hints(scope: Sequence[str], teams: Mapping[str, Mapping], dates: Mapping[str, Mapping[str, str]]) -> List[dict]:
    rows = []
    for key in scope:
        if (teams.get(key) or {}).get("first_release", "").strip() or key not in teams:
            continue
        hint = pick_hint(dates.get(key) or {})
        if hint:
            rows.append({"team_key": key, **hint})
    return rows


# ---------- 실행 ----------
def main(argv: Optional[Sequence[str]] = None) -> int:
    if not qt.STATE.exists():
        print("ℹ️ 수집 원본(data/raw/state)이 없어 데뷔 힌트 표를 그대로 둡니다")
        return 0
    import newcomer_audit as na
    _as_of, _ranks, scope, _outcomes = qt.load_scope()
    teams = {r["team_key"]: r for r in qt.read_csv(qt.LAB / "teams.csv")}
    ev = na.earliest_by_source(na.gather_rows(qt.make_key_of()))
    dates = source_dates(ev, qt.read_csv(qt.LAB / "signals.csv"), qt.read_json(qt.STATE / "itunes.json", {}),
                         qt.read_json(qt.STATE / "bugs_artists.json", {}))
    rows = build_hints(scope, teams, dates)
    qt.write_csv(rows, OUT, COLUMNS)
    blank = sum(1 for k in scope if k in teams and not (teams[k].get("first_release") or "").strip())
    by: Dict[str, int] = {}
    for r in rows:
        by[r["confidence"]] = by.get(r["confidence"], 0) + 1
    print(f"✅ 데뷔 힌트 {len(rows)}팀 / 첫 발매 빈 팀 {blank} ({', '.join(f'{k} {v}' for k, v in sorted(by.items()))})"
          f" → {OUT.relative_to(qt.ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
