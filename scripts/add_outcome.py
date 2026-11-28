"""수동 정답 넣기 도우미 — 발표를 보고 한 줄 명령으로 raw_outcome 원본을 형식대로 쓰고 형식 검사까지

    .venv/bin/python scripts/add_outcome.py --program kma_rookie --year 2027 --result nominee \\
        --date 2027-02-03 --url https://www.koreanmusicawards.com "천둥오리" "칩 포스트 갱" "새 팀"
    (--note "한대음 2027 올해의 신인 후보" 는 선택, --date 를 빼면 오늘)

- 결과: data/raw/raw_outcome_<발표일>_manual_<프로그램>.csv (같은 이름이 있으면 시각을 붙인 새 파일 — 원본은 고치지 않음)
- 이미 넣은 정답(같은 프로그램·회차·팀 키)은 건너뛴다.
- 팀 이름마다 우리 팀 표(docs/lab/data/teams.csv 팀 키·표시 이름, key_aliases 옛 키)에 있는지 알려 주고,
  없으면 비슷한 이름을 제안한다(오타면 고쳐서 다시 넣고, 정말 새 팀이면 그대로 둬도 된다 — 적재 때 새 팀으로 생김).
- 프로그램·결과 코드는 scripts/csv_schema.py (PROGRAMS·RESULTS), 일정·출처는 docs/outcome_calendar.md.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_year_end_rookies import drop_known, known_outcomes  # noqa: E402
from csv_schema import PROGRAMS, RESULTS, TABLES  # noqa: E402
from normalize import artist_key  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
LAB = ROOT / "docs" / "lab" / "data"
COLUMNS = [f.name for f in TABLES["raw_outcome"]["fields"]]
KST = timezone(timedelta(hours=9))
SUGGEST_N = 3
SUGGEST_CUTOFF = 0.6


def build_rows(program: str, year: str, result: str, day: str, url: str, names: Iterable[str],
               collected_at: str, note: str = "") -> List[dict]:
    if program not in PROGRAMS:
        raise ValueError(f"모르는 프로그램 코드: {program} (csv_schema.PROGRAMS: {', '.join(sorted(PROGRAMS))})")
    if result not in RESULTS:
        raise ValueError(f"모르는 결과 코드: {result} ({', '.join(sorted(RESULTS))})")
    return [{"collected_at": collected_at, "source": "manual", "collector": "manual", "program": program,
             "round": str(year), "announced_at": day, "result": result, "artist_text": n.strip(), "url": url, "note": note}
            for n in names if n and n.strip()]


def team_index(teams: Iterable[dict], aliases: Dict[str, str]) -> Dict[str, str]:
    """이름 정규화 키 → 팀 키 (팀 키·표시 이름·옛 키)."""
    idx: Dict[str, str] = {}
    for t in teams:
        idx.setdefault(t["team_key"], t["team_key"])
        if t.get("display_name"):
            idx.setdefault(artist_key(t["display_name"]), t["team_key"])
    for old, new in aliases.items():
        idx.setdefault(old, new)
    return idx


def match_name(name: str, idx: Dict[str, str]) -> Tuple[Optional[str], List[str]]:
    k = artist_key(name)
    if k in idx:
        return idx[k], []
    return None, sorted({idx[c] for c in difflib.get_close_matches(k, list(idx), n=SUGGEST_N, cutoff=SUGGEST_CUTOFF)})


def write_rows(rows: List[dict], raw_dir: Path, day: str) -> Tuple[Optional[Path], List[dict]]:
    fresh = drop_known(rows, known_outcomes(raw_dir))
    if not fresh:
        return None, []
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"raw_outcome_{day}_manual_{fresh[0]['program']}.csv"
    if path.exists():
        path = raw_dir / f"raw_outcome_{day}_manual_{fresh[0]['program']}_{datetime.now(KST):%H%M%S}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(fresh)
    return path, fresh


def _read(path: Path) -> List[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="수동 정답 넣기 (raw_outcome 원본 + 형식 검사)")
    ap.add_argument("--program", required=True, help="정답 프로그램 코드 (예: kma_rookie, hello_rookie_year)")
    ap.add_argument("--year", required=True, help="회차·연도 (round)")
    ap.add_argument("--result", required=True, help="winner / finalist / selected / nominee / shortlist …")
    ap.add_argument("--url", required=True, help="근거 주소 (공식 발표·기사)")
    ap.add_argument("--date", help="발표일 YYYY-MM-DD (기본: 오늘)")
    ap.add_argument("--note", default="", help="상 이름·순위 등")
    ap.add_argument("names", nargs="+", help="팀 이름들")
    args = ap.parse_args(argv)
    now = datetime.now(KST).replace(microsecond=0)
    day = args.date or f"{now:%Y-%m-%d}"
    try:
        datetime.strptime(day, "%Y-%m-%d")
        rows = build_rows(args.program, args.year, args.result, day, args.url, args.names, now.isoformat(), args.note)
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        return 2
    idx = team_index(_read(LAB / "teams.csv"), {r["old_key"]: r["new_key"] for r in _read(LAB / "key_aliases.csv")})
    for r in rows:
        key, sugg = match_name(r["artist_text"], idx)
        print(f"  {r['artist_text']}: " + (f"우리 팀 표에 있음 → {key}" if key else
                                          "우리 팀 표에 없음" + (f" — 비슷한 이름: {', '.join(sugg)}" if sugg else " (새 팀이면 그대로)")))
    path, fresh = write_rows(rows, RAW, day)
    if not path:
        print("ℹ️ 모두 이미 넣은 정답 — 새로 쓴 파일 없음")
        return 0
    import validate_csv
    errors = [i for i in validate_csv.validate_file(str(path)) if i.level == "error"]
    for i in errors:
        print(f"   [오류] {i.row}행 {i.column}: {i.message}")
    print(f"{'❌' if errors else '✅'} {len(fresh)}행 → {path.relative_to(ROOT)} (이미 있는 {len(rows) - len(fresh)}행 뺌)"
          + ("" if errors else " — 다음 적재(load_pg) 때 들어감"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
