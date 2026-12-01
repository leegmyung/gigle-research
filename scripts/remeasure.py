"""성적 재측정 한 번에 — 적재 뒤 성적 숫자를 같은 순서로 전부 다시 재고 '전 대비 달라진 숫자' 한 장을 쓴다

    bash scripts/remeasure_all.sh                 # 전부 (score_leak_audit 교차 검증은 몇 시간 걸릴 수 있음)
    bash scripts/remeasure_all.sh --skip-slow     # score_leak_audit 건너뜀 (그 숫자는 전 값 그대로)
    bash scripts/remeasure_all.sh --date 2026-11-30

순서 (앞 단계 결과를 뒤 단계가 읽음):
  validation_expand(→docs/data/validation_expand.json) → festival_outcome_retest(→festival_validation.json) → score_review
  (festival 결과를 읽음, → score_review.json·score_tuning.md) → score_leak_audit(→score_leak_audit.json, 느림) → score_model
  (앞 결과들을 읽음) → score_options(→score_options.json, 사람 해석 docs/score_options_notes.md 는 그대로) →
  score_options --promotion(→pending_promotion.json) → prediction_log(채점만, 다시 고정 안 함) → sync_score_lines(README·methods 숫자)
- 한 단계가 실패해도 다음 단계로 간다(실패는 요약·문서에 남김). 단계 로그는 data/raw/state/remeasure/<단계>.log (커밋 안 함).
- 시작 전과 끝난 뒤 JSON 의 대표 숫자를 떠서 docs/remeasure_<날짜>.md 에 '지표·전·후·차이'와 score_options·승격 시험의
  '지금 바꿀 것' 판정이 유지되는지 쓴다. 점수 정의·정답 등급은 바꾸지 않는다(제안만). 전체 적재(load_pg·export)는 하지 않는다.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, List, Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / ".venv" / "bin" / "python"
LOG_DIR = ROOT / "data" / "raw" / "state" / "remeasure"
KST = timezone(timedelta(hours=9))
REPS = "1000"


@dataclass(frozen=True)
class Step:
    name: str
    args: List[str] = field(default_factory=list)
    slow: bool = False


STEPS = [
    Step("validation_expand", ["scripts/validation_expand.py", "--reps", REPS, "--json", "docs/data/validation_expand.json"]),
    Step("festival_outcome_retest", ["scripts/festival_outcome_retest.py", "--reps", REPS, "--json", "docs/data/festival_validation.json"]),
    Step("score_review", ["scripts/score_review.py"]),
    Step("score_leak_audit", ["scripts/score_leak_audit.py", "--json", "docs/data/score_leak_audit.json"], slow=True),
    Step("score_model", ["scripts/score_model.py"]),
    Step("score_options", ["scripts/score_options.py", "--reps", REPS]),
    Step("score_options_promotion", ["scripts/score_options.py", "--promotion", "--reps", REPS]),
    Step("prediction_log", ["scripts/prediction_log.py"]),
    Step("sync_score_lines", ["scripts/sync_score_lines.py"]),
]

# 기본 점수 판 이름 — 2026-12-01부터 v3(v2 + 최근 12개월 발매 수). 지표 키(award_v2 등)는 문서 표시와 맞추려고 옛 이름 그대로,
# 값은 각 스크립트의 '지금 기본 점수'(lab_sql.DEFAULTS)다.
BASE = "v3"
METRICS = [   # 지표 키 → 이름 (문서 표 순서)
    ("award_v2", f"수상·선정 판 {BASE}"), ("award_cv", "수상·선정 판 교차 검증"),
    ("festival_v2", f"페스티벌 판 {BASE}"), ("festival_cv", "페스티벌 판 교차 검증"),
    ("festival_minus_gigs", f"페스티벌 판 {BASE} − 공연 수만"),
    ("festival_minus_gigs_lo", f"페스티벌 판 {BASE} − 공연 수만 구간 아래"),
    ("festival_minus_gigs_hi", f"페스티벌 판 {BASE} − 공연 수만 구간 위"),
    ("festival_gigs", "페스티벌 판 공연 수만"), ("festival_teams", "페스티벌 판 정답 팀"),
    ("expand_all10", f"확대 검증 {BASE} (기준일 10개)"), ("expand_unseen4", f"확대 검증 {BASE} (안 본 기준일 4개)"),
    ("expand_orig6", f"확대 검증 {BASE} (원래 기준일 6개)"), ("expand_pos", "확대 검증 정답 행 (10개)"),
    ("expand_hits", "확대 검증 상위 50 적중 (10개)"), ("expand_minus_gigs", f"확대 검증 {BASE} − 공연 수만 (10개)"),
    ("expand_v3_minus_v2", "확대 검증 v3 − v2 (10개)"), ("expand_unseen4_v3_minus_v2", "확대 검증 v3 − v2 (안 본 4개)"),
    ("expand_v2_all10", "확대 검증 v2 (기준일 10개, 비교용)"),
    ("review_default", f"점수 재검토 {BASE} (기준일 6개)"), ("review_pick", "점수 재검토 교차 검증"),
    ("review_wins", "점수 재검토 우세 기준일 수"),
    ("same_basis_v2", f"같은 기준 판 {BASE}"), ("same_basis_cv", "같은 기준 판 교차 검증"),
    ("signals", "신호 행"), ("teams", "팀"), ("outcomes", "정답 행"),
]
VERDICT_TEXT = {"now": "지금 바꿀 것", "later": "멜론 수집 뒤", "drop": "버릴 것", None: "—"}


# ---------- 단계 실행 ----------

def run_steps(steps: Sequence[Step], runner: Callable[[Step], int], skip_slow: bool = False) -> List[dict]:
    out = []
    for s in steps:
        if skip_slow and s.slow:
            out.append({"name": s.name, "status": "skip", "seconds": 0.0})
            continue
        t0 = time.time()
        try:
            rc = runner(s)
        except Exception as e:   # 한 단계가 어떻게 실패해도 다음 단계로 간다
            print(f"⚠️ {s.name}: {e}", file=sys.stderr)
            rc = 1
        out.append({"name": s.name, "status": "ok" if rc == 0 else "fail", "seconds": round(time.time() - t0, 1)})
    return out


def summary_line(results: Sequence[dict]) -> str:
    fail = [r["name"] for r in results if r["status"] == "fail"]
    skip = [r["name"] for r in results if r["status"] == "skip"]
    ok = sum(1 for r in results if r["status"] == "ok")
    return (f"재측정: 성공 {ok} · 실패 {len(fail)}" + (f" ({', '.join(fail)})" if fail else "")
            + f" · 건너뜀 {len(skip)}" + (f" ({', '.join(skip)})" if skip else ""))


def subprocess_runner(step: Step) -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    print(f"▶ {step.name} …", flush=True)
    with open(LOG_DIR / f"{step.name}.log", "w", encoding="utf-8") as log:
        rc = subprocess.run([str(PY), *step.args], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT).returncode
    print(f"  {'✅' if rc == 0 else '❌'} {step.name} (로그 {LOG_DIR.relative_to(ROOT)}/{step.name}.log)", flush=True)
    return rc


# ---------- 숫자 뜨기 ----------

def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _get(d: dict, *keys, index: Optional[int] = None):
    cur = d
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    if index is not None:
        return cur[index] if isinstance(cur, (list, tuple)) and len(cur) > index else None
    return cur


def _base(ve: dict, board: str) -> str:
    """validation_expand.json 판의 기본 점수 이름 — 2026-12-01 전 결과에는 표시가 없어 v2."""
    return _get(ve, board, "base") or "v2"


def snapshot(root: Path) -> dict:
    data, lab = root / "docs" / "data", root / "docs" / "lab" / "data"
    fv, ve, sr = _read(data / "festival_validation.json"), _read(data / "validation_expand.json"), _read(data / "score_review.json")
    la, so, pp, meta = (_read(data / "score_leak_audit.json"), _read(data / "score_options.json"),
                        _read(data / "pending_promotion.json"), _read(lab / "meta.json"))
    m = {
        "award_v2": _get(fv, "awards", "auc_v2"), "award_cv": _get(fv, "awards", "auc_cv"),
        "festival_v2": _get(fv, "festival", "auc_v2"), "festival_cv": _get(fv, "festival", "auc_cv"),
        "festival_minus_gigs": _get(fv, "festival", "v2_minus_gigs", index=0),
        "festival_minus_gigs_lo": _get(fv, "festival", "v2_minus_gigs", index=1),
        "festival_minus_gigs_hi": _get(fv, "festival", "v2_minus_gigs", index=2),
        "festival_gigs": _get(fv, "festival", "auc_gigs"), "festival_teams": _get(fv, "answers", "teams"),
        "expand_all10": _get(ve, "all_10", "scorers", _base(ve, "all_10"), "auc"),
        "expand_unseen4": _get(ve, "early_4_unseen", "scorers", _base(ve, "early_4_unseen"), "auc"),
        "expand_orig6": _get(ve, "original_6", "scorers", _base(ve, "original_6"), "auc"),
        "expand_pos": _get(ve, "all_10", "positives"),
        "expand_hits": _get(ve, "all_10", "scorers", _base(ve, "all_10"), "hits"),
        "expand_minus_gigs": _get(ve, "all_10", "pairs", f"{_base(ve, 'all_10')}_vs_gigs_only", "auc_diff"),
        "expand_v3_minus_v2": _get(ve, "all_10", "pairs", "v3_vs_v2", "auc_diff"),
        "expand_unseen4_v3_minus_v2": _get(ve, "early_4_unseen", "pairs", "v3_vs_v2", "auc_diff"),
        "expand_v2_all10": _get(ve, "all_10", "scorers", "v2", "auc"),
        "review_default": _get(sr, "mean_default"), "review_pick": _get(sr, "mean_pick"), "review_wins": _get(sr, "wins"),
        "same_basis_v2": _get(la, "D_untargeted_debut", "auc_v2"), "same_basis_cv": _get(la, "D_untargeted_debut", "auc_cv"),
        "signals": _get(meta, "rows", "signals"), "teams": _get(meta, "rows", "teams"), "outcomes": _get(meta, "rows", "outcomes"),
    }
    verdicts, labels = {}, {}
    for prefix, src in (("options", so), ("promotion", pp)):
        for k, r in (src.get("results") or {}).items():
            verdicts[f"{prefix}:{k}"] = r.get("verdict")
            labels[f"{prefix}:{k}"] = r.get("label", k)
    return {"metrics": m, "verdicts": verdicts, "labels": labels}


# ---------- 문서 ----------

def _fmt(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}"
    return f"{float(v):.3f}"


def _diff(a, b) -> str:
    if a is None or b is None:
        return "—"
    if isinstance(a, int) and isinstance(b, int):
        return f"{b - a:+,}".replace("-", "−")
    d = float(b) - float(a)
    return "±0.000" if abs(d) < 0.0005 else f"{d:+.3f}".replace("-", "−")


def render_diff(before: dict, after: dict, results: Sequence[dict], day: str) -> str:
    lines = [f"# 성적 재측정 — 전 대비 달라진 숫자 ({day})", "",
             f"> 자동 생성: `bash scripts/remeasure_all.sh` (`scripts/remeasure.py`) · {summary_line(results)}. "
             "'전'은 이번 재측정 직전 JSON 값, '후'는 재측정 뒤 값이다. 점수 정의·정답 등급은 바꾸지 않았다(제안만).",
             f"> 기본 점수 판: **{BASE}** (2026-12-01부터 v2 + 최근 12개월 발매 수, docs/score_v3_2026-12-01.md). "
             "v3로 바뀐 뒤 첫 재측정이면 '전' 칸은 v2 숫자다.", "",
             "## 1. 지표", "", "| 지표 | 전 | 후 | 차이 |", "|---|---|---|---|"]
    for key, label in METRICS:
        a, b = before["metrics"].get(key), after["metrics"].get(key)
        lines.append(f"| {label} | {_fmt(a)} | {_fmt(b)} | {_diff(a, b)} |")
    keys = sorted(set(before["verdicts"]) | set(after["verdicts"]))
    labels = {**before.get("labels", {}), **after.get("labels", {})}
    was_now = [k for k in keys if before["verdicts"].get(k) == "now"]
    lines += ["", "## 2. '지금 바꿀 것' 판정 (score_options · 승격 시험)", ""]
    if was_now:
        kept = [k for k in was_now if after["verdicts"].get(k) == "now"]
        gone = [k for k in was_now if k not in kept]
        lines.append(f"- 전에 '지금 바꿀 것'이던 {len(was_now)}개 중 **유지 {len(kept)}개**"
                     + (f": {', '.join(labels.get(k, k) for k in kept)}" if kept else "")
                     + (f" · **바뀜**: {', '.join(labels.get(k, k) for k in gone)}" if gone else ""))
    else:
        lines.append("- 전에는 '지금 바꿀 것'이 없었다.")
    new_now = [k for k in keys if after["verdicts"].get(k) == "now" and before["verdicts"].get(k) != "now"]
    if new_now:
        lines.append(f"- 새로 '지금 바꿀 것': {', '.join(labels.get(k, k) for k in new_now)}")
    lines += ["", "| 후보 | 전 | 후 | |", "|---|---|---|---|"]
    for k in keys:
        a, b = before["verdicts"].get(k), after["verdicts"].get(k)
        lines.append(f"| {labels.get(k, k)} (`{k}`) | {VERDICT_TEXT.get(a, a)} | {VERDICT_TEXT.get(b, b)} | {'유지' if a == b else '바뀜'} |")
    lines += ["", "## 3. 단계", "", "| 단계 | 결과 | 걸린 시간 |", "|---|---|---|"]
    word = {"ok": "✅ 성공", "fail": "❌ 실패", "skip": "➖ 건너뜀(--skip-slow, 전 값 그대로)"}
    lines += [f"| {r['name']} | {word.get(r['status'], r['status'])} | {r['seconds']:.0f}초 |" for r in results]
    lines += ["", "- 자세한 숫자: [확대 검증](validation_expand_2026-11-29.md) · [점수 후보 종합](score_options_2026-11-29.md) · "
              "[승격 시험](pending_promotion_2026-11-29.md) · [점수 모델](score_model.md). 실패 단계 로그는 data/raw/state/remeasure/."]
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="성적 재측정 한 번에 + 전 대비 한 장")
    ap.add_argument("--skip-slow", action="store_true", help="score_leak_audit(교차 검증, 몇 시간) 건너뜀")
    ap.add_argument("--date", help="문서 날짜 (기본: 오늘 KST)")
    args = ap.parse_args(argv)
    day = args.date or f"{datetime.now(KST):%Y-%m-%d}"
    before = snapshot(ROOT)
    results = run_steps(STEPS, subprocess_runner, skip_slow=args.skip_slow)
    after = snapshot(ROOT)
    out = ROOT / "docs" / f"remeasure_{day}.md"
    out.write_text(render_diff(before, after, results, day), encoding="utf-8")
    print(summary_line(results))
    print(f"✅ → {out.relative_to(ROOT)}")
    return 1 if any(r["status"] == "fail" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
