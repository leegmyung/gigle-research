"""정답 확대 검증 — 기준일을 늘리고(2021~), 팀 묶음 부트스트랩으로 신뢰구간과 기준선 대비 차이를 잰다.

왜: 과거 시험의 정답 행이 기준일 6개 합 109개뿐이라 숫자가 우연인지 알기 어렵다. 이 스크립트는
  ① 기준일을 2021-01 ~ 2025-07(반년마다 10개)로 넓혀 정답 행을 늘리고 — v2 가중치는 2023~2025 기준일로 골랐으므로
     2021~2022 기준일은 '고를 때 안 본 시험'이다,
  ② 같은 팀이 여러 기준일에 다시 나오는 것을 고려해 '팀'을 단위로 다시 뽑는 부트스트랩(팀 묶음)으로 95% 구간을 내고,
  ③ v2를 무작위·공연 수만·최근 활동만·v0와 같은 다시 뽑기로 짝지어 비교해 차이의 구간이 0을 지나는지 본다.
후보·정답·특징·순위 규칙은 score_tune 과 같다(앱과 같은 순서: 점수 → 마지막 신호 최근 순 → md5).

실행: .venv/bin/python scripts/validation_expand.py [--reps 1000] [--json 결과.json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402
import score_tune as st  # noqa: E402

CUTOFFS_ORIGINAL = list(st.CUTOFFS)                                   # v2를 고를 때 본 기준일 (2023-01 ~ 2025-07)
CUTOFFS_EARLY = ["2021-01-01", "2021-07-01", "2022-01-01", "2022-07-01"]  # 고를 때 안 본 기준일
TOP_K = 50
REPS = 1000
SEED = 20261129

V2 = {k: float(lab_sql.DEFAULTS[k]) for k, _ in st.V0_WEIGHTS}   # 점수 v2 (발매 수 없음 — 비교용)
V3 = st.default_weights()                                          # 점수 v3 = 지금 기본 (v2 + 최근 12개월 발매 수)
BASE = lab_sql.SCORE_VERSION                                       # 결과 JSON 에서 기본 점수 이름 ("v3")
V0 = dict(st.V0_WEIGHTS)
GIGS_ONLY = {k: (1.0 if k == "w_gigs" else 0.0) for k, _ in st.V0_WEIGHTS}
RECENT_ONLY = {k: (1.0 if k == "w_recent" else 0.0) for k, _ in st.V0_WEIGHTS}


# ---------- 지표 (행은 이미 순위 순서로 정렬돼 있다고 본다: 위 → 아래) ----------

def weighted_auc(pos_w: np.ndarray, counts: np.ndarray) -> float:
    """등급 가중 AUC: 정답 i(무게 pos_w[i])가 비정답보다 위일 확률. counts = 부트스트랩에서 그 행이 뽑힌 횟수.
    정답 i 한 번당 '아래 있는 비정답 수'(뽑힌 횟수 합)를 세어, 정답 무게·횟수로 가중 평균한다."""
    neg = (pos_w == 0).astype(float) * counts
    pos = pos_w * counts
    total_neg = neg.sum()
    if pos.sum() == 0 or total_neg == 0:
        return float("nan")
    neg_below = total_neg - np.cumsum(neg)          # 행 i보다 아래(뒤)에 있는 비정답 횟수
    return float((pos * neg_below).sum() / (pos.sum() * total_neg))


def top_k_hits(is_hit: np.ndarray, counts: np.ndarray, k: int) -> int:
    """순위 위에서부터 뽑힌 횟수만큼 복사본을 채워 k자리 안에 든 정답 복사본 수."""
    c = np.cumsum(counts)
    take = np.clip(k - (c - counts), 0, counts)      # 각 행에서 k자리 안에 들어가는 복사본 수
    return int(round(float((take * is_hit).sum())))


def random_top_k_expected(n: int, pos: int, k: int) -> float:
    """무작위 순서일 때 상위 k에 드는 정답 수 기대값."""
    return k * pos / n if n else 0.0


def random_top_k_pvalue(n: int, pos: int, k: int, hits: int) -> float:
    """무작위 순서에서 상위 k에 정답이 hits개 이상 들 확률(초기하분포 꼬리)."""
    if hits <= 0:
        return 1.0
    total = math.comb(n, k)
    tail = sum(math.comb(pos, j) * math.comb(n - pos, k - j) for j in range(hits, min(pos, k) + 1))
    return tail / total


# ---------- 부트스트랩 ----------

def _team_counts(rng: np.random.Generator, n_teams: int) -> np.ndarray:
    return np.bincount(rng.integers(0, n_teams, n_teams), minlength=n_teams).astype(float)


def _metrics(data: Dict[str, dict], team_counts: Optional[np.ndarray], k: int):
    aucs, hits = {}, {}
    for c, d in data.items():
        counts = np.ones(len(d["teams"])) if team_counts is None else team_counts[d["teams"]]
        aucs[c] = weighted_auc(d["pos_w"], counts)
        hits[c] = top_k_hits(d["is_hit"], counts, k)
    vals = [v for v in aucs.values() if not math.isnan(v)]
    return (float(np.mean(vals)) if vals else float("nan")), sum(hits.values()), aucs, hits


def _ci(values: Sequence[float]) -> tuple:
    arr = np.array([v for v in values if not math.isnan(v)])
    if not len(arr):
        return (float("nan"), float("nan"))
    lo, hi = np.percentile(arr, [2.5, 97.5])
    return (round(float(lo), 4), round(float(hi), 4))


def cluster_bootstrap(data: Dict[str, dict], n_teams: int, reps: int = REPS, k: int = TOP_K, seed: int = SEED) -> dict:
    """팀 묶음 부트스트랩: 팀을 복원 추출해 그 팀의 모든 기준일 행을 함께 넣는다. data[기준일] = 순위 순서로 정렬된
    teams(팀 번호)·pos_w(정답 등급 무게, 비정답 0)·is_hit. 평균 AUC(기준일 평균)·상위 k 적중 합과 기준일별 구간."""
    rng = np.random.default_rng(seed)
    auc, hits, by_auc, by_hits = _metrics(data, None, k)
    boot_auc, boot_hits = [], []
    boot_by = {c: ([], []) for c in data}
    for _ in range(reps):
        a, h, ba, bh = _metrics(data, _team_counts(rng, n_teams), k)
        boot_auc.append(a)
        boot_hits.append(h)
        for c in data:
            boot_by[c][0].append(ba[c])
            boot_by[c][1].append(bh[c])
    return {"auc": auc, "auc_ci": _ci(boot_auc), "hits": hits, "hits_ci": _ci(boot_hits),
            "by_cutoff": {c: {"auc": by_auc[c], "auc_ci": _ci(boot_by[c][0]), "hits": by_hits[c],
                              "hits_ci": _ci(boot_by[c][1])} for c in data}}


def paired_difference(data_a: Dict[str, dict], data_b: Dict[str, dict], n_teams: int, reps: int = REPS,
                      k: int = TOP_K, seed: int = SEED) -> dict:
    """같은 팀 다시 뽑기로 점수 A − 점수 B 의 평균 AUC·상위 k 적중 차이와 95% 구간(0을 지나면 '차이 있다'고 못 함)."""
    rng = np.random.default_rng(seed)
    a_auc, a_hits, _, _ = _metrics(data_a, None, k)
    b_auc, b_hits, _, _ = _metrics(data_b, None, k)
    d_auc, d_hits = [], []
    for _ in range(reps):
        tc = _team_counts(rng, n_teams)
        aa, ah, _, _ = _metrics(data_a, tc, k)
        ba, bh, _, _ = _metrics(data_b, tc, k)
        d_auc.append(aa - ba)
        d_hits.append(ah - bh)
    share = float(np.mean([d > 0 for d in d_auc]))
    return {"auc_diff": round(a_auc - b_auc, 4), "auc_diff_ci": _ci(d_auc), "hits_diff": a_hits - b_hits,
            "hits_diff_ci": _ci(d_hits), "share_a_better": round(share, 3)}


# ---------- 데이터 ----------

def scored_data(rows_by_cutoff: Dict[str, List[dict]], weights: dict, team_index: Dict[str, int]) -> Dict[str, dict]:
    """기준일마다 점수 → 앱 순서로 정렬 → 팀 번호·정답 무게·적중 배열."""
    out = {}
    for c, rows in rows_by_cutoff.items():
        scores = [st.score(r, weights) for r in rows]
        ties = st.tie_ranks([r["team_key"] for r in rows], [r.get("last_seen") for r in rows])
        order = st.app_order(scores, [], ties=ties)
        out[c] = {"teams": np.array([team_index[rows[i]["team_key"]] for i in order]),
                  "pos_w": np.array([float(rows[i].get("hit_weight") or 0) if int(rows[i]["is_hit"]) else 0.0
                                     for i in order]),
                  "is_hit": np.array([int(rows[i]["is_hit"]) for i in order])}
    return out


def load_rows(cutoffs: Sequence[str], con=None) -> Dict[str, List[dict]]:
    con = con or lab_sql.connect()
    return {c: st.features(con, c) for c in cutoffs}


def evaluate(rows_by_cutoff: Dict[str, List[dict]], reps: int = REPS) -> dict:
    """v3(지금 기본)·v2·v0·공연 수만·최근 활동만 각각의 구간과, 기본 점수(BASE)와 짝 비교. 무작위 기준선은 계산식으로.
    옛 키(v2_vs_*)도 함께 남긴다 — 2026-12-01 전 결과와 견주기용."""
    teams = sorted({r["team_key"] for rows in rows_by_cutoff.values() for r in rows})
    index = {t: i for i, t in enumerate(teams)}
    scorers = {BASE: V3, "v2": V2, "v0": V0, "gigs_only": GIGS_ONLY, "recent_only": RECENT_ONLY}
    data = {name: scored_data(rows_by_cutoff, w, index) for name, w in scorers.items()}
    res = {name: cluster_bootstrap(d, len(teams), reps) for name, d in data.items()}
    pairs = {f"{BASE}_vs_{name}": paired_difference(data[BASE], data[name], len(teams), reps)
             for name in scorers if name != BASE}
    pairs.update({f"v2_vs_{name}": paired_difference(data["v2"], data[name], len(teams), reps)
                  for name in ("v0", "gigs_only", "recent_only")})
    random = {}
    for c, rows in rows_by_cutoff.items():
        n, pos = len(rows), sum(int(r["is_hit"]) for r in rows)
        random[c] = {"n": n, "pos": pos, "expected_hits": round(random_top_k_expected(n, pos, TOP_K), 2),
                     "p_v2_hits": random_top_k_pvalue(n, pos, TOP_K, res["v2"]["by_cutoff"][c]["hits"]),
                     f"p_{BASE}_hits": random_top_k_pvalue(n, pos, TOP_K, res[BASE]["by_cutoff"][c]["hits"])}
    return {"base": BASE, "cutoffs": list(rows_by_cutoff), "teams": len(teams),
            "positives": sum(v["pos"] for v in random.values()), "rows": sum(v["n"] for v in random.values()),
            "scorers": res, "pairs": pairs, "random": random,
            "random_expected_hits": round(sum(v["expected_hits"] for v in random.values()), 1)}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="정답 확대 검증 (팀 묶음 부트스트랩)")
    ap.add_argument("--reps", type=int, default=REPS)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)
    con = lab_sql.connect()
    rows_all = load_rows(CUTOFFS_EARLY + CUTOFFS_ORIGINAL, con)
    out = {"original_6": evaluate({c: rows_all[c] for c in CUTOFFS_ORIGINAL}, args.reps),
           "early_4_unseen": evaluate({c: rows_all[c] for c in CUTOFFS_EARLY}, args.reps),
           "all_10": evaluate(rows_all, args.reps)}
    text = json.dumps(out, ensure_ascii=False, indent=1, default=float)
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    for name, r in out.items():
        b, v2, d = r["scorers"][BASE], r["scorers"]["v2"], r["pairs"][f"{BASE}_vs_v2"]
        print(f"{name}: 기준일 {len(r['cutoffs'])} · 정답 행 {r['positives']} · {BASE} AUC {b['auc']:.3f} {b['auc_ci']} · "
              f"상위50 {b['hits']} {b['hits_ci']} (무작위 기대 {r['random_expected_hits']}) · v2 AUC {v2['auc']:.3f} 상위50 {v2['hits']} · "
              f"{BASE}−v2 {d['auc_diff']:+.3f} {d['auc_diff_ci']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
