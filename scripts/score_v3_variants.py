"""점수 v3 발매 수 변형 시험 — 중복 제거·ln·상한 (메모리 시험, 점수 정의는 바꾸지 않음) → docs/score_v3_2026-12-01.md 6절 숫자

    nice -n 10 .venv/bin/python scripts/score_v3_variants.py [--reps 1000] [--json docs/data/score_v3_variants.json]

변형 (모두 기준일 전 12개월 벅스·포크라노스·뮤즈플랫폼 발매, 기준일마다 표준화 — features.sql rel_transform 과 같은 계산):
  now = 처음 v3 정의(같은 날 출처 중복을 2건으로 셈, 가중치 +1 고정) — 비교용
  A   = 같은 팀·같은 날 1건(중복 제거)만          (rel_transform = raw)
  B   = 중복 제거 + ln(1+n)                       (rel_transform = log)
  C   = 중복 제거 + 상한 4건                      (rel_transform = cap4)
방법 = score_options 와 같다: v2 위에 더해, 가중치는 미리 정한 {+0.3, +0.5, +1}(GRID) 중 원래 기준일 6개 평균 AUC로 고르고
안 본 기준일 4개(2021~2022)·페스티벌 판에 그대로 쓴다. 팀 묶음 부트스트랩으로 v2와 짝 비교.
오늘 목록: candidates.sql(앱 '발굴'과 같은 후보군·순위 규칙) v2 점수에 같은 방식으로 더해 상위 20의 v2 겹침·'v2 300위 밖에서 올라온 팀' 수.
테스트: tests/test_score_v3_variants.py
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402

GRID = (0.3, 0.5, 1.0)
NOW_WEIGHT = 1.0
VARIANTS = ("now", "A", "B", "C")
LABELS = {"now": "처음 v3 (중복 포함, raw)", "A": "A 중복 제거", "B": "B 중복 제거 + ln(1+n)", "C": "C 중복 제거 + 상한 4건"}
CAP = 4
FAR = 300          # 'v2 300위 밖에서 올라온 팀'
TOP = 20


# ---------- 순수 계산 ----------

def variant_value(dates: Sequence[date], start: date, cutoff: date, variant: str) -> float:
    """start ≤ 날짜 < cutoff 발매 → 변형 값. now 는 행 수(중복 포함), 나머지는 서로 다른 날 수에서."""
    inside = [d for d in dates if start <= d < cutoff]
    if variant == "now":
        return float(len(inside))
    n = len(set(inside))
    return {"A": float(n), "B": math.log1p(n), "C": float(min(n, CAP))}[variant]


def pick(fit: Dict[float, float]) -> float:
    """GRID 중 평균 AUC 가장 높은 가중치 (동점이면 작은 값)."""
    return max(sorted(fit), key=lambda w: (fit[w], -w))


def top_stats(v2_order: Sequence[str], new_order: Sequence[str], top: int = TOP, far: int = FAR) -> dict:
    """새 순위 상위 top 중 v2 상위 top 과 겹친 수, v2 순위가 far 밖이던 팀 수."""
    rank2 = {k: i + 1 for i, k in enumerate(v2_order)}
    head = list(new_order[:top])
    return {"overlap": len(set(head) & set(v2_order[:top])),
            "from_far": sum(1 for k in head if rank2.get(k, far + 1) > far)}


# ---------- 데이터 ----------

def release_dates(con) -> Dict[str, List[date]]:
    import score_options as so
    from feature_lab_release import _to_date
    out = defaultdict(list)
    q = f"SELECT team_key, signal_date FROM signals WHERE branch = '발매' AND source IN {tuple(so.RELEASE_SOURCES)}"
    for k, d in con.execute(q).fetchall():
        out[k].append(_to_date(d))
    return out


def ftab_for(rel: Dict[str, List[date]], cutoffs: Sequence[str]) -> dict:
    out = {}
    for c in cutoffs:
        cd = date.fromisoformat(c)
        ya = cd.replace(year=cd.year - 1)
        out[c] = {v: {k: variant_value(ds, ya, cd, v) for k, ds in rel.items()} for v in VARIANTS}
    return out


def today_tops(con, rel, weights: Dict[str, float]) -> dict:
    """오늘 후보(앱 '발굴' 목록) — v2 점수 + w × 표준화 변형 값, 앱 순위 규칙(소수 둘째 자리 → 마지막 신호 → md5)."""
    import score_tune as st
    from feature_lab_release import standardize
    meta = json.loads((lab_sql.DATA_DIR / "meta.json").read_text(encoding="utf-8"))
    rows = lab_sql.query(con, "candidates.sql", as_of=f"'{meta['data_end']}'", limit="1000000", w_release="0")
    keys = [r["team_key"] for r in rows]
    names = {r["team_key"]: r["display_name"] for r in rows}
    ties = st.tie_ranks(keys, [r.get("last_seen") for r in rows])
    v2 = [float(r["score"]) for r in rows]
    order2 = [keys[i] for i in st.app_order(v2, [], ties=ties)]
    rank2 = {k: i + 1 for i, k in enumerate(order2)}
    cd = date.fromisoformat(meta["data_end"])
    ya = cd.replace(year=cd.year - 1)
    out = {"as_of": meta["data_end"], "pool": len(rows)}
    for v, w in weights.items():
        z = standardize([variant_value(rel.get(k, []), ya, cd, v) for k in keys])
        order = [keys[i] for i in st.app_order([a + w * b for a, b in zip(v2, z)], [], ties=ties)]
        out[v] = {**top_stats(order2, order), "weight": w, "max_points": round(w * max(z), 2),
                  "top": [{"name": names[k], "v2_rank": rank2[k]} for k in order[:TOP]]}
    return out


def run(reps: int) -> dict:
    import score_options as so
    import score_tune as st
    import validation_expand as ve
    from feature_lab_release import make_data, mean_auc
    cutoffs = ve.CUTOFFS_EARLY + ve.CUTOFFS_ORIGINAL
    fest = so.festival_rows()
    rows = {}
    for b in ("award", "festival"):
        con_b = so.board_con(b, False, fest)
        rows[b] = {c: st.features(con_b, c) for c in cutoffs}
    con = lab_sql.connect()
    rel = release_dates(con)
    ftab = ftab_for(rel, cutoffs)
    v2 = dict(ve.V2)
    base = {b: so._scores(rows[b], v2, {}, ftab) for b in rows}
    index = {t: i for i, t in enumerate(sorted({r["team_key"] for rs in rows["award"].values() for r in rs}))}
    results, weights = {}, {}
    for v in VARIANTS:
        if v == "now":
            fit, w = {}, NOW_WEIGHT
        else:
            fit = {g: mean_auc(make_data(rows["award"], so._scores(rows["award"], v2, {v: g}, ftab), index),
                               ve.CUTOFFS_ORIGINAL) for g in GRID}
            w = pick(fit)
        weights[v] = w
        res = {"label": LABELS[v], "weight": w, "fit_original6": {f"{g:+g}": round(x, 4) for g, x in fit.items()}}
        for b in rows:
            res[b] = so._compare(rows[b], rows[b], base[b], so._scores(rows[b], v2, {v: w}, ftab), reps)
        results[v] = res
    return {"reps": reps, "cutoffs": cutoffs, "results": results, "today": today_tops(con, rel, weights)}


def table(out: dict) -> str:
    def ci(m: dict) -> str:
        lo, hi = m["auc_diff_ci"]
        return f"{m['auc_diff']:+.3f} [{lo:+.3f}, {hi:+.3f}]"
    lines = ["| 변형 | 가중치 | 수상·선정 10개 | 수상·선정 안 본 4개 | 페스티벌 10개 | 페스티벌 안 본 4개 | 상위 50 적중 (수상·선정 10개) "
             "| 오늘 상위 20 v2 겹침 | 오늘 상위 20 중 v2 300위 밖 | 오늘 최대 발매 점수 |", "|---|---|---|---|---|---|---|---|---|---|"]
    t = out["today"]
    for v, r in out["results"].items():
        a10, a4, f10, f4 = r["award"]["all_10"], r["award"]["unseen_4"], r["festival"]["all_10"], r["festival"]["unseen_4"]
        lines.append(f"| {r['label']} | {r['weight']:+g} | {ci(a10)} | {ci(a4)} | {ci(f10)} | {ci(f4)} | "
                     f"{a10['v2_hits']} → {a10['new_hits']} | {t[v]['overlap']} | {t[v]['from_far']} | +{t[v]['max_points']} |")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="점수 v3 발매 수 변형 시험 (메모리)")
    ap.add_argument("--reps", type=int, default=1000)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)
    out = run(args.reps)
    if args.json:
        args.json.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float) + "\n", encoding="utf-8")
    print(table(out))
    for v, r in out["results"].items():
        print(v, "원래 6개 적합:", r["fit_original6"], "· 안 본 4개 상위 50:", r["award"]["unseen_4"]["v2_hits"], "→",
              r["award"]["unseen_4"]["new_hits"], "· 원래 6개 상위 50:", r["award"]["original_6"]["v2_hits"], "→",
              r["award"]["original_6"]["new_hits"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
