"""수집기 '성공 실행' 기록 → data/raw/state/collect_runs.json (커밋 안 함)

새 줄이 없으면 원본 파일을 안 쓰는 수집기(선정 명단·상상마당 공연 등)도 잘 돈 날을 남겨,
진행판 수집 현황(build_site_data)과 '출처별 마지막 수집' 검사(data_checks)가 '안 돈 것'과 '새 줄 없음'을 구분하게 한다.
수집기는 읽기에 성공했을 때만 record_run 을 부른다 (실패하면 안 부름 → 그대로 오래된 것으로 보임).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
RUN_LOG = ROOT / "data" / "raw" / "state" / "collect_runs.json"
KST = timezone(timedelta(hours=9))


def _read(path: Path) -> Dict[str, dict]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def record_run(source: str, table: str, rows: int, day: Optional[str] = None, path: Optional[Path] = None) -> dict:
    """성공 실행 한 번 기록 (같은 출처·표는 마지막 날만 남김). 돌려준 값 = 새 기록 전체."""
    path = Path(path or RUN_LOG)
    day = day or datetime.now(KST).date().isoformat()
    data = {**_read(path), f"{source}({table})": {"source": source, "table": table, "last_ok": day, "last_rows": int(rows)}}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return data


def load_runs(path: Optional[Path] = None) -> List[dict]:
    """수집 현황 runs 와 같은 모양 — rows 는 0(줄 수는 원본 파일에서 셈), ran = True."""
    return [{"date": v["last_ok"], "source": v["source"], "table": v["table"], "rows": 0, "file_ok": True, "ran": True}
            for v in _read(Path(path or RUN_LOG)).values()
            if isinstance(v, dict) and v.get("last_ok") and v.get("source") and v.get("table")]
