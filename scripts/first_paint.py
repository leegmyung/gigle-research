"""앱 첫 화면 미리 떠 두기 → docs/lab/data/first_paint.json (홈·발굴 기본 화면 HTML + 숫자 서명).

    .venv/bin/python scripts/first_paint.py [--data-dir 폴더]   (scripts/build_app_extras.sh 맨 끝)

진짜 앱(docs/dashboard.html)을 헤드리스 크롬으로 열어(scripts/first_paint.mjs) 다 그려진 홈·발굴 화면을 그대로 떠 둔다.
앱(docs/app/first_paint.js)은 이 화면을 DB 엔진(DuckDB 약 5MB)·전체 CSV 보다 먼저 보여 주고, 엔진이 준비되면 다시 그려 갈아 끼운다.
같은 코드로 그린 화면이라 숫자가 같다(다르면 앱이 엔진 값을 남기고 콘솔 경고). node·크롬이 없거나 90초를 넘거나 검사에 걸리면
조용히 건너뛴다(코드 0 — 다른 단계를 막지 않음). 옛 파일이 지금 데이터로 만든 것이 아니면 지우고 meta.json 목록에서 빼서
앱이 예전처럼 엔진을 기다리게 한다(앱도 generated_at·extras_updated_at 이 다르면 안 씀).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402

FP_VERSION = 1
SCREENS = ("home", "discover")
MIN_HTML = 1000              # 이보다 짧으면 덜 그려진 화면
MAX_HTML = 400_000           # 이보다 길면 '작은 JSON'이 아님 (지금 홈 약 42KB·발굴 약 106KB, 압축 약 19KB)
REQUIRED_SIG = {"home": ("picks",), "discover": ("presets", "rows")}   # 비면 안 되는 서명 칸
NODE_TIMEOUT_S = 90         # 매일 실행 상한 (지금 약 20초)
GENERATOR = Path(__file__).resolve().parent / "first_paint.mjs"


def validate(fp: dict, meta: dict) -> List[str]:
    """first_paint.json 내용 검사 — 문제 목록(없으면 빈 목록)."""
    errs = []
    if not isinstance(fp, dict) or fp.get("version") != FP_VERSION:
        return [f"판(version)이 {FP_VERSION} 이 아님"]
    if fp.get("generated_at") != meta.get("generated_at") or fp.get("data_end") != meta.get("data_end"):
        errs.append("지금 랩 데이터(meta.json generated_at·data_end)로 만든 것이 아님")
    if "extras_updated_at" in fp and fp["extras_updated_at"] != meta.get("extras_updated_at", ""):
        errs.append("지금 보조 데이터(meta.json extras_updated_at)로 만든 것이 아님")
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


def run_cmd(cmd: Sequence[str], timeout_s: int) -> int:
    """명령 실행 — 시간 상한을 넘으면 그 명령이 띄운 크롬까지 묶음째 끄고 124, 명령이 없으면 127."""
    try:
        proc = subprocess.Popen(list(cmd), start_new_session=True)
    except OSError:
        return 127
    try:
        return proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.wait()
        print(f"⚠️ {timeout_s}초 안에 끝나지 않아 껐어요", file=sys.stderr)
        return 124


def run_node(out: Path) -> int:
    node = shutil.which("node")
    if not node:
        print("⚠️ node 가 없어요", file=sys.stderr)
        return 127
    return run_cmd([node, str(GENERATOR), "--out", str(out)], NODE_TIMEOUT_S)


def write_json_atomic(path: Path, data: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}.", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=2))
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def drop_from_meta(meta_path: Path) -> None:
    """meta.json 보조 파일 목록에서 first_paint 를 뺌 — 앱은 미리 만든 화면을 받지 않고 엔진을 기다린다(다른 칸은 그대로)."""
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    extras = [x for x in meta.get("extras", []) if x != "first_paint"]
    rows = {k: v for k, v in (meta.get("extras_rows") or {}).items() if k != "first_paint.json"}
    if extras == meta.get("extras", []) and rows == (meta.get("extras_rows") or {}):
        return
    write_json_atomic(meta_path, {**meta, "extras": extras, "extras_rows": rows})


def build(data_dir: Path, meta: dict, runner: Callable[[Path], int]) -> Optional[str]:
    """새로 떠서 바꿔 끼움. 성공이면 None, 아니면 건너뛴 까닭."""
    tmp = data_dir / ".first_paint.tmp.json"
    try:
        rc = runner(tmp)
        if rc != 0:
            return {127: "node·크롬 없음", 124: f"{NODE_TIMEOUT_S}초 넘음"}.get(rc, f"화면 뜨기 실패(코드 {rc})")
        fp = json.loads(tmp.read_text(encoding="utf-8"))
        errs = validate(fp, meta)
        if errs:
            return "검사 실패: " + " · ".join(errs)
        os.chmod(tmp, 0o644)
        os.replace(tmp, data_dir / "first_paint.json")
        sizes = " · ".join(f"{k} {len(fp['screens'][k]['html']) // 1024}KB" for k in SCREENS)
        print(f"✅ 첫 화면 {sizes} → {data_dir / 'first_paint.json'}")
        return None
    except (OSError, ValueError) as err:
        return f"파일 오류: {err}"
    finally:
        tmp.unlink(missing_ok=True)


def main(data_dir: Path, runner: Callable[[Path], int] = run_node) -> int:
    """매일 실행에서 다른 단계를 막지 않게 — 크롬 없음·시간 초과·화면 오류면 조용히 건너뛰고 0.
    건너뛸 때 옛 파일이 지금 데이터로 만든 것이면 그대로 두고, 아니면 지우고 meta 목록에서 뺀다(앱은 엔진으로)."""
    meta_path = data_dir / "meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        print(f"❌ meta.json 을 읽지 못했어요: {err}", file=sys.stderr)
        return 1
    reason = build(data_dir, meta, runner)
    if reason is None:
        return 0
    out = data_dir / "first_paint.json"
    try:
        old_ok = out.is_file() and not validate(json.loads(out.read_text(encoding="utf-8")), meta)
    except (OSError, ValueError):
        old_ok = False
    if old_ok:
        print(f"⚠️ 첫 화면 건너뜀({reason}) — 옛 파일이 지금 데이터와 맞아 그대로 씀")
        return 0
    out.unlink(missing_ok=True)
    try:
        drop_from_meta(meta_path)
    except (OSError, ValueError) as err:
        print(f"⚠️ meta.json 에서 first_paint 를 빼지 못했어요: {err}", file=sys.stderr)
    print(f"⚠️ 첫 화면 건너뜀({reason}) — 앱은 엔진으로 그림(meta 목록에서 뺌)")
    return 0


def cli(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="앱 홈·발굴 첫 화면 미리 떠 두기 (first_paint.json)")
    ap.add_argument("--data-dir", type=Path, default=lab_sql.DATA_DIR)
    args = ap.parse_args(argv)
    return main(args.data_dir)


if __name__ == "__main__":
    sys.exit(cli())
