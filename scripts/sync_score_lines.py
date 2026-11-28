"""문서 성적 숫자 자동 정렬 — README·methods 의 표시(<!--score:키-->값<!--/score-->) 안 숫자를 JSON 결과로 채운다

    .venv/bin/python scripts/sync_score_lines.py            # README.md · docs/methods.md
    .venv/bin/python scripts/sync_score_lines.py --check    # 바꾸지 않고 다른 곳만 알려 줌 (다르면 종료 코드 1)

- 숫자는 remeasure.snapshot 과 같은 곳에서 읽는다(docs/data/festival_validation.json·validation_expand.json·score_review.json·
  score_leak_audit.json·docs/lab/data/meta.json). 키 목록은 remeasure.METRICS.
- 표시 사이 글자만 바꾸고 문장은 건드리지 않는다. 소수는 셋째 자리, 정수는 쉼표. 모르는 키는 그대로 두고 알려 준다.
- 표시는 HTML 주석이라 화면에는 숫자만 보인다. 새 숫자를 자동으로 맞추고 싶으면 그 숫자를 표시로 감싼다.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
FILES = [ROOT / "README.md", ROOT / "docs" / "methods.md"]
MARK = re.compile(r"<!--score:([a-z0-9_]+)-->(.*?)<!--/score-->")


def _fmt(v) -> str:
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}"
    return f"{float(v):.3f}"


def fill(text: str, values: Dict[str, object]) -> Tuple[str, int, List[str]]:
    """(새 글, 바뀐 표시 수, 모르는 키)."""
    changed, missing = 0, []

    def rep(m: re.Match) -> str:
        nonlocal changed
        key, old = m.group(1), m.group(2)
        v = values.get(key)
        if v is None:
            missing.append(key)
            return m.group(0)
        new = _fmt(v)
        if new != old:
            changed += 1
        return f"<!--score:{key}-->{new}<!--/score-->"

    return MARK.sub(rep, text), changed, missing


def main(argv: Optional[List[str]] = None) -> int:
    import remeasure
    ap = argparse.ArgumentParser(description="README·methods 성적 숫자를 JSON 결과로 맞춤")
    ap.add_argument("--check", action="store_true", help="쓰지 않고 다른 곳만 알려 줌")
    args = ap.parse_args(argv)
    values = remeasure.snapshot(ROOT)["metrics"]
    total = 0
    for path in FILES:
        text = path.read_text(encoding="utf-8")
        new, changed, missing = fill(text, values)
        total += changed
        marks = len(MARK.findall(text))
        print(f"  {path.relative_to(ROOT)}: 표시 {marks}곳 · 바뀜 {changed}" + (f" · 모르는 키 {sorted(set(missing))}" if missing else ""))
        if changed and not args.check:
            path.write_text(new, encoding="utf-8")
    print(("ℹ️ 다른 숫자 " if args.check else "✅ 맞춘 숫자 ") + f"{total}곳")
    return 1 if (args.check and total) else 0


if __name__ == "__main__":
    sys.exit(main())
