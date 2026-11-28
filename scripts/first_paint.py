"""앱 첫 화면 미리 떠 두기 → docs/lab/data/first_paint.json (홈·발굴 기본 화면 HTML + 숫자 서명).

    .venv/bin/python scripts/first_paint.py [--data-dir 폴더]   (scripts/build_app_extras.sh 맨 끝)

진짜 앱(docs/dashboard.html)을 헤드리스 크롬으로 열어(scripts/first_paint.mjs) 다 그려진 홈·발굴 화면을 그대로 떠 둔다.
앱(docs/app/first_paint.js)은 이 화면을 DB 엔진(DuckDB 약 5MB)·전체 CSV 보다 먼저 보여 주고, 엔진이 준비되면 다시 그려 갈아 끼운다.
같은 코드로 그린 화면이라 숫자가 같다(다르면 앱이 엔진 값을 남기고 콘솔 경고). node·크롬이 없거나 검사에 걸리면
옛 파일을 그대로 둔다 — 앱은 generated_at 이 다르면 미리 만든 화면을 안 쓰고 예전처럼 엔진을 기다린다.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402

FP_VERSION = 1
SCREENS = ("home", "discover")
MIN_HTML = 1000              # 이보다 짧으면 덜 그려진 화면
MAX_HTML = 400_000           # 이보다 길면 '작은 JSON'이 아님 (지금 홈 약 42KB·발굴 약 106KB, 압축 약 19KB)
REQUIRED_SIG = {"home": ("picks",), "discover": ("presets", "rows")}   # 비면 안 되는 서명 칸
NODE_TIMEOUT_S = 300
GENERATOR = Path(__file__).resolve().parent / "first_paint.mjs"


def validate(fp: dict, meta: dict) -> List[str]:
    """first_paint.json 내용 검사 — 문제 목록(없으면 빈 목록)."""
    errs = []
    if not isinstance(fp, dict) or fp.get("version") != FP_VERSION:
        return [f"판(version)이 {FP_VERSION} 이 아님"]
    if fp.get("generated_at") != meta.get("generated_at") or fp.get("data_end") != meta.get("data_end"):
        errs.append("지금 랩 데이터(meta.json generated_at·data_end)로 만든 것이 아님")
    screens = fp.get("screens") or {}
    for name in SCREENS:
        sc = screens.get(name)
        if not isinstance(sc, dict):
            errs.append(f"{name} 화면 없음")
            continue
        html = sc.get("html") or ""
        if not MIN_HTML <= len(html) <= MAX_HTML:
            errs.append(f"{name} 화면 크기 {len(html):,}자 (허용 {MIN_HTML:,}~{MAX_HTML:,})")
        if "skeleton-wrap" in html:
            errs.append(f"{name} 화면이 뼈대(불러오는 중) 상태로 떠짐")
        sig = sc.get("signature") or {}
        errs += [f"{name} 서명 {k} 가 비었음" for k in REQUIRED_SIG[name] if not sig.get(k)]
    return errs


def run_node(out: Path) -> int:
    node = shutil.which("node")
    if not node:
        print("❌ node 가 없어요 — 첫 화면을 떠 두지 못함(앱은 예전처럼 엔진을 기다림)", file=sys.stderr)
        return 127
    try:
        return subprocess.run([node, str(GENERATOR), "--out", str(out)], timeout=NODE_TIMEOUT_S).returncode
    except subprocess.TimeoutExpired:
        print(f"❌ {NODE_TIMEOUT_S}초 안에 끝나지 않음", file=sys.stderr)
        return 124


def main(data_dir: Path, runner: Callable[[Path], int] = run_node) -> int:
    try:
        meta = json.loads((data_dir / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        print(f"❌ meta.json 을 읽지 못했어요: {err}", file=sys.stderr)
        return 1
    tmp = data_dir / ".first_paint.tmp.json"
    out = data_dir / "first_paint.json"
    try:
        rc = runner(tmp)
        if rc != 0:
            print(f"❌ 첫 화면 뜨기 실패(코드 {rc}) — 옛 파일 그대로", file=sys.stderr)
            return 1
        fp = json.loads(tmp.read_text(encoding="utf-8"))
        errs = validate(fp, meta)
        if errs:
            print("❌ 첫 화면 검사 실패 — 옛 파일 그대로: " + " · ".join(errs), file=sys.stderr)
            return 1
        os.chmod(tmp, 0o644)
        os.replace(tmp, out)
    except (OSError, ValueError) as err:
        print(f"❌ 첫 화면 파일을 만들지 못했어요: {err}", file=sys.stderr)
        return 1
    finally:
        tmp.unlink(missing_ok=True)
    sizes = " · ".join(f"{k} {len(fp['screens'][k]['html']) // 1024}KB" for k in SCREENS)
    print(f"✅ 첫 화면 {sizes} → {out}")
    return 0


def cli(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="앱 홈·발굴 첫 화면 미리 떠 두기 (first_paint.json)")
    ap.add_argument("--data-dir", type=Path, default=lab_sql.DATA_DIR)
    args = ap.parse_args(argv)
    return main(args.data_dir)


if __name__ == "__main__":
    sys.exit(cli())
