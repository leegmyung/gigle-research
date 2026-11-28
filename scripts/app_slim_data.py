"""앱 첫 진입용 날씬한 파일 → docs/lab/data/app/ (signals·teams·links 를 core·rest 두 벌로).

    .venv/bin/python scripts/app_slim_data.py [--data-dir 폴더]   (scripts/build_app_extras.sh — meta_extras 앞)

앱(docs/app/db.js)은 첫 화면에 core 만 받고, rest 는 첫 화면을 그린 뒤 뒤에서·팀 페이지·검증·SQL 을 열 때 받는다.
전체 파일(export_lab_data 결과 signals.csv 등)은 그대로 둔다 — 파이썬 분석·검증 문서·SQL 문서가 읽는다. core + rest = 전체.

rest 로 옮기는 것 (기본 설정 — 기준일 = data_end, 신인 3년 — 의 홈·발굴·차트 숫자가 바뀌지 않는 것만):
  ① 오래된 발매만 있는 팀: 신호가 모두 '발매' 갈래, 정답 없음, 최근 60일 신호 없음, 첫 발매일(없으면 첫 등장)이 기준일 3년 전보다 이름
     → 팀 줄·신호 모두 (신인이 아니라 발굴·단계·차트 후보가 아님)
  ② 남의 언급(발매 아닌·제외 출처 아닌 신호, 기준일 전)이 있는 팀의 오래된(60일 넘은) 발매 줄 중 점수에 안 쓰는 역할(검증 대기·제외)
     → 단계·모멘텀은 '남의 언급'만 보고, 점수는 발견·맥락 역할만 봄
  정답 팀은 통째로 남김(선례의 '첫 신호~정답 개월'). 링크는 스포티파이·유튜브(바로 듣기)만 core.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402

KEEP_DAYS = 60          # 최근 이만큼의 신호는 남김 (홈 '이번 주 새 신호' 수, 여유 있게)
NEWCOMER_YEARS = 3      # 앱 기본 신인 기준 (state.js DEFAULTS.newcomer_years)
RELEASE = "발매"
SCORED_ROLES = {"discovery", "context"}
PLAY_PLATFORMS = ("spotify", "youtube")
TABLES = ("signals", "teams", "links")


@dataclass(frozen=True)
class Split:
    core_signals: List[dict]
    rest_signals: List[dict]
    core_teams: List[dict]
    rest_teams: Set[str]


def years_before(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year - years)
    except ValueError:              # 2월 29일
        return d.replace(year=d.year - years, day=28)


def _old_release_only(team: dict, sigs: List[dict], newcomer_cut: str, recent_cut: str) -> bool:
    if not sigs or any(s.get("branch") != RELEASE for s in sigs):
        return False
    if any((s.get("signal_date") or "") >= recent_cut for s in sigs):
        return False
    basis = (team.get("first_release") or "").strip() or (team.get("first_seen") or "").strip()
    return bool(basis) and basis < newcomer_cut


def split_rows(signals: Sequence[dict], teams: Sequence[dict], outcomes: Iterable[dict], data_end: date,
               keep_days: int = KEEP_DAYS, newcomer_years: int = NEWCOMER_YEARS) -> Split:
    end = data_end.isoformat()
    recent_cut = (data_end - timedelta(days=keep_days)).isoformat()
    newcomer_cut = years_before(data_end, newcomer_years).isoformat()
    winners = {o.get("team_key") for o in outcomes}
    by_team: Dict[str, List[dict]] = {}
    for s in signals:
        by_team.setdefault(s.get("team_key"), []).append(s)
    mentioned = {k for k, rows in by_team.items()
                 if any(r.get("branch") != RELEASE and r.get("role") != "excluded" and (r.get("signal_date") or "9") < end
                        for r in rows)}
    rest_teams = {t["team_key"] for t in teams
                  if t["team_key"] not in winners
                  and _old_release_only(t, by_team.get(t["team_key"], []), newcomer_cut, recent_cut)}

    def to_rest(s: dict) -> bool:
        k = s.get("team_key")
        if k in rest_teams:
            return True
        d = s.get("signal_date") or ""
        return (s.get("branch") == RELEASE and k in mentioned and k not in winners
                and s.get("role") not in SCORED_ROLES and bool(d) and d < recent_cut)

    core, rest = [], []
    for s in signals:
        (rest if to_rest(s) else core).append(s)
    return Split(core, rest, [t for t in teams if t["team_key"] not in rest_teams], rest_teams)


def valid_genres(teams: Sequence[dict]) -> List[str]:
    """전체 팀의 장르를 많은 순(같으면 이름 순)으로 — 앱 장르 필터·차트 기본 장르 순서 (db.js parseTeamsCsvIndex 와 같은 규칙)."""
    counts: Dict[str, int] = {}
    for t in teams:
        g = (t.get("primary_genre") or "").strip()
        if g:
            counts[g] = counts.get(g, 0) + 1
    return [g for g, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def split_links(links: Sequence[dict]) -> Tuple[List[dict], List[dict]]:
    core = [r for r in links if r.get("platform") in PLAY_PLATFORMS]
    rest = [r for r in links if r.get("platform") not in PLAY_PLATFORMS]
    return core, rest


def read_csv(path: Path) -> Tuple[List[str], List[dict]]:
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def write_csv_atomic(path: Path, header: List[str], rows: Sequence[dict]) -> None:
    """반쯤 쓴 파일을 앱이 읽지 않게 임시 파일에 쓰고 바꿔 끼운다."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}.", suffix=".csv")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        os.chmod(tmp, 0o644)   # 웹에 올릴 파일 — 다른 사용자도 읽게
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def main(data_dir: Path, out_dir: Path) -> dict:
    meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8"))
    data_end = date.fromisoformat(str(meta.get("data_end") or date.today().isoformat())[:10])
    sig_h, signals = read_csv(data_dir / "signals.csv")
    team_h, teams = read_csv(data_dir / "teams.csv")
    _, outcomes = read_csv(data_dir / "outcomes.csv")
    link_h, links = read_csv(data_dir / "links.csv")
    sp = split_rows(signals, teams, outcomes, data_end)
    link_core, link_rest = split_links(links)
    out_dir.mkdir(parents=True, exist_ok=True)
    parts = {
        "signals": (sig_h, sp.core_signals, sp.rest_signals),
        "teams": (team_h, sp.core_teams, [t for t in teams if t["team_key"] in sp.rest_teams]),
        "links": (link_h, link_core, link_rest),
    }
    rows = {}
    for name in TABLES:
        header, core, rest = parts[name]
        write_csv_atomic(out_dir / f"{name}_core.csv", header, core)
        write_csv_atomic(out_dir / f"{name}_rest.csv", header, rest)
        rows[f"{name}_core"], rows[f"{name}_rest"] = len(core), len(rest)
    slim = {"source_generated_at": meta.get("generated_at", ""), "data_end": data_end.isoformat(),
            "keep_days": KEEP_DAYS, "newcomer_years": NEWCOMER_YEARS, "rows": rows, "valid_genres": valid_genres(teams)}
    (out_dir / "slim_meta.json").write_text(json.dumps(slim, ensure_ascii=False, indent=1), encoding="utf-8")
    return slim


def cli(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="앱 첫 진입용 날씬한 파일(core·rest) 만들기")
    ap.add_argument("--data-dir", type=Path, default=lab_sql.DATA_DIR)
    args = ap.parse_args(argv)
    try:
        slim = main(args.data_dir, args.data_dir / "app")
    except (FileNotFoundError, ValueError) as err:
        print(f"❌ 날씬한 파일을 만들지 못했어요: {err}", file=sys.stderr)
        return 1
    r = slim["rows"]
    print("✅ " + " · ".join(f"{t} {r[f'{t}_core']:,}+{r[f'{t}_rest']:,}" for t in TABLES) + " (core+나중)")
    return 0


if __name__ == "__main__":
    sys.exit(cli())
