"""신인 경연 공개 명단 → data/raw/raw_kr_selection_<날짜>_contests.csv (후보 신호: 선정·지원, 작고 이른 단계)

    .venv/bin/python scripts/collect_contest_lists.py            # 아직 안 쓴 명단만 CSV로
    .venv/bin/python scripts/collect_contest_lists.py --verify   # 원문 기사에 팀 이름이 다 있는지 먼저 확인

- 왜: [정답 전 흔적 조사](../docs/early_traces_2026-11-29.md)·[출처 넓히기](../docs/source_expansion_2026-11-29.md) 4절.
  대학가요제·실연자연합회 인디 콘테스트·지역 음악창작소 선정처럼 한 해 한 번 공개되는 작은 신인 경연 명단을 후보 신호로 모은다.
- 왜 설정 파일인가: 명단이 해마다 기사·공지 한 편으로만 나오고 형식이 제각각이라, 매일 긁는 대신 팀 이름을 config/contest_lists.json 에
  옮겨 적고(원문 주소와 함께) --verify 로 원문에 그 이름이 실제로 있는지 기계로 확인한다. 팀 이름만 적는다.
- 프로그램 코드는 csv_schema.SELECTION_PROGRAMS, 연결된 정답이 없음을 NO_LINKED_OUTCOME 에 적었다. 출처 역할은 '선정·지원:<코드>' = 검증 대기.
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
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from csv_schema import NO_LINKED_OUTCOME, SAME_PROGRAM, SELECTION_PROGRAMS, STAGES, TABLES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "contest_lists.json"
STATE = ROOT / "data" / "raw" / "state" / "contest_lists.json"
COLUMNS = [f.name for f in TABLES["raw_kr_selection"]["fields"]]
USER_AGENT = "gigle-research/0.1 (+https://github.com/leegmyung/gigle-research)"
KST = timezone(timedelta(hours=9))
TIMEOUT_SEC = 20
REQUEST_DELAY_SEC = 0.5
TAG = re.compile(r"<[^>]+>")


def load_config(path: Path = CONFIG) -> List[dict]:
    """설정을 읽고 프로그램 코드·단계·팀 목록을 검사한다(틀리면 ValueError)."""
    entries = json.loads(Path(path).read_text(encoding="utf-8")).get("lists", [])
    for e in entries:
        prog = e.get("program")
        if prog not in SELECTION_PROGRAMS or not (prog in NO_LINKED_OUTCOME or prog in SAME_PROGRAM):
            raise ValueError(f"후보 프로그램 코드가 아니거나 정답 연결 확인이 없음: {prog}")
        if e.get("stage") not in STAGES or not e.get("teams") or not e.get("url"):
            raise ValueError(f"단계·팀·주소를 확인: {prog} {e.get('round')}")
    return entries


def to_rows(entries: Iterable[dict], collected_at: str) -> List[dict]:
    rows = []
    for e in entries:
        for t in e["teams"]:
            note = "; ".join(x for x in (e.get("note", ""), t.get("note", "")) if x)
            rows.append({"collected_at": collected_at, "source": "contest", "collector": "manual",
                         "program": e["program"], "round": str(e["round"]), "stage": e["stage"],
                         "announced_at": e["announced_at"], "artist_text": t["name"], "url": e["url"], "note": note})
    return rows


def row_key(row: dict) -> str:
    return "|".join((row["program"], row["round"], row["stage"], row["artist_text"]))


def drop_written(rows: Iterable[dict], written: set) -> List[dict]:
    return [r for r in rows if row_key(r) not in written]


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", html.unescape(TAG.sub(" ", text or ""))).lower()


def missing_names(entry: dict, page: str) -> List[str]:
    """원문(HTML)에 없는 팀 이름 — 띄어쓰기·대소문자는 무시."""
    body = _squash(page)
    return [t["name"] for t in entry["teams"] if _squash(t["name"]) not in body]


def http_fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    time.sleep(REQUEST_DELAY_SEC)
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as res:
        return res.read().decode("utf-8", errors="replace")


def _load_written(path: Path) -> set:
    try:
        return set(json.loads(path.read_text(encoding="utf-8")).get("written", []))
    except (OSError, ValueError):
        return set()


def write_csv(rows: List[dict], out_dir: Path, day: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"raw_kr_selection_{day}_contests.csv"
    if path.exists():   # 원본은 고치지 않는다
        path = out_dir / f"raw_kr_selection_{day}_contests_{datetime.now(KST):%H%M%S}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="신인 경연 공개 명단 (config/contest_lists.json → raw_kr_selection)")
    ap.add_argument("--verify", action="store_true", help="원문 기사에 팀 이름이 있는지 먼저 확인(없으면 그 명단은 쓰지 않음)")
    args = ap.parse_args(argv)
    try:
        entries = load_config()
    except (OSError, ValueError) as e:
        print(f"❌ 설정 확인: {e}", file=sys.stderr)
        return 2
    if args.verify:
        ok = []
        for e in entries:
            try:
                miss = missing_names(e, http_fetch(e["url"]))
            except (urllib.error.URLError, TimeoutError, OSError) as err:
                print(f"⚠️ {e['program']} {e['round']}: 원문 못 읽음 ({err}) — 이번엔 뺌")
                continue
            print(f"  {e['program']} {e['round']}: 팀 {len(e['teams'])} · 원문에 없음 {miss or '없음'}")
            if not miss:
                ok.append(e)
        entries = ok
    now = datetime.now(KST).replace(microsecond=0)
    written = _load_written(STATE)
    rows = drop_written(to_rows(entries, now.isoformat()), written)
    path = write_csv(rows, ROOT / "data" / "raw", f"{now:%Y-%m-%d}") if rows else None
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"written": sorted(written | {row_key(r) for r in rows})}, ensure_ascii=False), encoding="utf-8")
    print(f"✅ 경연 명단 새 {len(rows)}행" + (f" → {path}" if path else " (새 것 없음)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
