"""발매·응모 별도 특징 실험 (시험만 — 점수 정의는 바꾸지 않음) → docs/feature_lab_2026-11-29.md 의 숫자

왜: 발매(포크라노스)를 '발굴 출처'로 그대로 넣으면 발매만 있는 팀이 후보로 들어와 순위가 나빠졌다
(docs/source_expansion_2026-11-29.md). 그래서 후보군은 그대로 두고, v2 점수에 별도 특징을 하나씩 더해 본다.
  (a) recent_releases : 기준일 전 12개월 본인 발매 수(벅스·포크라노스 발매 신호)
  (b) early_stage     : 첫 발매(발매 신호의 가장 이른 날) 뒤 지난 달 수가 적을수록 가점 — max(0, 1 − 달/36)
  (c) applied         : 기준일 전 3년 안 헬로루키 응모 횟수(응모 달 마지막 날 기준). 같은 프로그램 정답(헬로루키)만으로 적중인 행은
                        응모한 팀에서 적중을 뺀다(SAME_PROGRAM) — 이 실험의 v2 기준선도 같은 정답으로 다시 잰다
  (d) release_and_gig : 3년 안에 발매도 있고 공연도 있는 팀이면 1
방법(feature_lab 과 같은 원칙): 특징은 기준일마다 표준편차 1로 맞추고, 가중치(점)는 GRID 중에서 **원래 기준일 6개**
(v2를 고를 때 본 시험) 평균 AUC로 하나 고른다. 그 가중치로 **안 본 기준일 4개**(2021~2022)와 10개 전체를
팀 묶음 부트스트랩(validation_expand)으로 v2와 짝 비교한다.

실행: .venv/bin/python scripts/feature_lab_release.py [--reps 500] [--json 결과.json]
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402
import record_splits  # noqa: E402
import score_tune as st  # noqa: E402
import validation_expand as ve  # noqa: E402
from normalize import artist_key  # noqa: E402

ROOT = lab_sql.ROOT
GRID = (-0.3, 0.1, 0.3, 0.5, 1.0)      # 표준편차 1만큼의 특징에 줄 점(미리 정함). 0 = v2 그대로
RELEASE_SOURCES = ("bugs", "poclanos")
EARLY_MONTHS = 36
LOOKBACK_YEARS = 3
HELLO_PROGRAMS = ("hello_rookie", "hello_rookie_year")
FEATURES = ("recent_releases", "early_stage", "applied", "release_and_gig")


# ---------- 특징 (날짜 목록은 정렬돼 있지 않아도 됨) ----------

def count_between(dates: Sequence[date], start: date, cutoff: date) -> int:
    """start 이상 cutoff 미만인 날짜 수."""
    return sum(1 for d in dates if start <= d < cutoff)


def count_before(dates: Sequence[date], cutoff: date) -> int:
    return sum(1 for d in dates if d < cutoff)


def early_stage(release_dates: Sequence[date], cutoff: date, months: int = EARLY_MONTHS) -> float:
    """기준일 전 첫 발매 뒤 지난 달 수 m → max(0, 1 − m/months). 기준일 전 발매가 없으면 0."""
    before = [d for d in release_dates if d < cutoff]
    if not before:
        return 0.0
    m = (cutoff - min(before)).days / 30.4375
    return max(0.0, 1.0 - m / months)


def both_flag(release_dates: Sequence[date], gig_dates: Sequence[date], cutoff: date, years: int = LOOKBACK_YEARS) -> int:
    start = cutoff.replace(year=cutoff.year - years)
    return int(count_between(release_dates, start, cutoff) > 0 and count_between(gig_dates, start, cutoff) > 0)


def drop_same_program_hits(rows: Sequence[dict], applied: set, window_programs: Dict[str, Sequence[str]]) -> List[dict]:
    """응모한 팀의 적중이 같은 프로그램(헬로루키) 정답뿐이면 적중에서 뺀다 — 새 목록을 돌려준다."""
    out = []
    for r in rows:
        progs = window_programs.get(r["team_key"], [])
        if int(r["is_hit"]) and r["team_key"] in applied and progs and all(p in HELLO_PROGRAMS for p in progs):
            out.append({**r, "is_hit": 0, "hit_weight": 0})
        else:
            out.append(r)
    return out


def standardize(values: Sequence[float]) -> List[float]:
    sd = statistics.pstdev(values) if len(values) > 1 else 0.0
    if not sd:
        return [0.0] * len(values)
    mean = statistics.fmean(values)
    return [(v - mean) / sd for v in values]


def add_points(base: Sequence[float], z: Sequence[float], weight: float) -> List[float]:
    return [b + weight * x for b, x in zip(base, z)]


# ---------- 데이터 ----------

def _to_date(v) -> date:
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


def _month_end(ym: str) -> date:
    y, m = int(ym[:4]), int(ym[5:7])
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return nxt - timedelta(days=1)


def load_applications(raw_dir: Path = ROOT / "data" / "raw") -> Dict[str, List[date]]:
    """헬로루키 응모 원본 → 팀 키(연결표 대표 키)별 응모 달 마지막 날 목록. 응모 횟수는 note 의 '그해 응모 N번'까지 센다."""
    xref = {}
    try:
        for a in json.loads((raw_dir / "state" / "artist_xref.json").read_text(encoding="utf-8")):
            for k in a["keys"]:
                xref[k] = a["artist_key"]
    except (OSError, ValueError):
        pass
    out = defaultdict(list)
    splits = record_splits.load()   # 동명 다른 팀 응모 한 줄 떼어내기 (load_pg 와 같은 규칙)
    for path in sorted(glob.glob(str(raw_dir / "raw_kr_selection_*hello_rookie_applicants*.csv"))):
        with open(path, encoding="utf-8", newline="") as fh:
            for r in (record_splits.apply(x, splits) for x in csv.DictReader(fh)):
                k = artist_key(r["artist_text"])
                n = 1
                if "그해 응모 " in r.get("note", ""):
                    try:
                        n = int(r["note"].split("그해 응모 ")[1].split("번")[0])
                    except (IndexError, ValueError):
                        n = 1
                out[xref.get(k, k)].extend([_month_end(r["announced_at"])] * n)
    return out


def team_dates(con) -> tuple:
    rel, gig = defaultdict(list), defaultdict(list)
    q = "SELECT team_key, branch, source, signal_date FROM signals WHERE branch IN ('발매','공연')"
    for k, b, s, d in con.execute(q).fetchall():
        if b == "발매" and s in RELEASE_SOURCES:
            rel[k].append(_to_date(d))
        elif b == "공연":
            gig[k].append(_to_date(d))
    return rel, gig


def window_programs(con, cutoff: str, months: int = st.HORIZON_MONTHS) -> Dict[str, List[str]]:
    q = (f"SELECT team_key, program FROM outcomes WHERE counted AND announced_date > DATE '{cutoff}' "
         f"AND announced_date <= DATE '{cutoff}' + INTERVAL {months} MONTH")
    out = defaultdict(list)
    for k, p in con.execute(q).fetchall():
        out[k].append(p)
    return out


def feature_values(rows: Sequence[dict], cutoff: str, rel, gig, apps) -> Dict[str, List[float]]:
    c = date.fromisoformat(cutoff)
    year_ago = c.replace(year=c.year - 1)
    return {
        "recent_releases": [float(count_between(rel.get(r["team_key"], []), year_ago, c)) for r in rows],
        "early_stage": [early_stage(rel.get(r["team_key"], []), c) for r in rows],
        "applied": [float(count_between(apps.get(r["team_key"], []), c.replace(year=c.year - LOOKBACK_YEARS), c))
                    for r in rows],   # 다른 신호처럼 기준일 전 3년 안 응모만 (옛 응모 팀은 이미 기성)
        "release_and_gig": [float(both_flag(rel.get(r["team_key"], []), gig.get(r["team_key"], []), c)) for r in rows],
    }


def make_data(rows_by_cutoff, scores_by_cutoff, team_index) -> Dict[str, dict]:
    out = {}
    for c, rows in rows_by_cutoff.items():
        ties = st.tie_ranks([r["team_key"] for r in rows], [r.get("last_seen") for r in rows])
        order = st.app_order(scores_by_cutoff[c], [], ties=ties)
        out[c] = {"teams": np.array([team_index[rows[i]["team_key"]] for i in order]),
                  "pos_w": np.array([float(rows[i].get("hit_weight") or 0) if int(rows[i]["is_hit"]) else 0.0 for i in order]),
                  "is_hit": np.array([int(rows[i]["is_hit"]) for i in order])}
    return out


def mean_auc(data: Dict[str, dict], cutoffs: Sequence[str]) -> float:
    vals = [ve.weighted_auc(data[c]["pos_w"], np.ones(len(data[c]["pos_w"]))) for c in cutoffs]
    vals = [v for v in vals if not math.isnan(v)]
    return float(np.mean(vals)) if vals else float("nan")


def run(reps: int = 500) -> dict:
    con = lab_sql.connect()
    cutoffs = ve.CUTOFFS_EARLY + ve.CUTOFFS_ORIGINAL
    rows_all = {c: st.features(con, c) for c in cutoffs}
    rel, gig = team_dates(con)
    apps = load_applications()
    results, chosen = {}, {}
    for feat in FEATURES + ("combo",):
        rows_by = dict(rows_all)
        if feat in ("applied", "combo"):          # 응모 팀의 헬로루키만 적중은 빼고 기준선도 같은 정답으로
            rows_by = {c: drop_same_program_hits(
                rows_all[c], {r["team_key"] for r in rows_all[c]
                              if count_between(apps.get(r["team_key"], []),
                                               date.fromisoformat(c).replace(year=int(c[:4]) - LOOKBACK_YEARS),
                                               date.fromisoformat(c))},
                window_programs(con, c)) for c in cutoffs}
        teams = sorted({r["team_key"] for rows in rows_by.values() for r in rows})
        index = {t: i for i, t in enumerate(teams)}
        base = {c: [st.score(r, ve.V2) for r in rows_by[c]] for c in cutoffs}
        raw = {c: feature_values(rows_by[c], c, rel, gig, apps) for c in cutoffs}
        z = {c: {f: standardize(v) for f, v in raw[c].items()} for c in cutoffs}

        def scores_for(weights: Dict[str, float]):
            return {c: [b + sum(w * z[c][f][i] for f, w in weights.items()) for i, b in enumerate(base[c])]
                    for c in cutoffs}

        res = {}
        if feat == "combo":
            weights = {f: w for f, w in chosen.items() if w > 0}
            if len(weights) < 2:
                continue
        else:
            best_w = 0.0
            fit = {0.0: mean_auc(make_data(rows_by, base, index), ve.CUTOFFS_ORIGINAL)}
            for w in GRID:
                fit[w] = mean_auc(make_data(rows_by, scores_for({feat: w}), index), ve.CUTOFFS_ORIGINAL)
                if fit[w] > fit[best_w] + 1e-9:
                    best_w = w
            chosen[feat] = best_w
            weights = {feat: best_w}
            res["fit_original6"] = {str(k): round(v, 4) for k, v in fit.items()}
            res["nonzero_rows"] = {c: sum(1 for x in raw[c][feat] if x) for c in cutoffs}
            res["nonzero_hits"] = {c: sum(1 for x, r in zip(raw[c][feat], rows_by[c]) if x and int(r["is_hit"]))
                                   for c in cutoffs}
        res["weights"] = weights
        res["positives"] = sum(int(r["is_hit"]) for rows in rows_by.values() for r in rows)
        d_base = make_data(rows_by, base, index)
        d_new = make_data(rows_by, scores_for(weights), index)
        for label, cs in (("unseen_4", ve.CUTOFFS_EARLY), ("all_10", cutoffs), ("original_6", ve.CUTOFFS_ORIGINAL)):
            sub_b, sub_n = {c: d_base[c] for c in cs}, {c: d_new[c] for c in cs}
            pair = ve.paired_difference(sub_n, sub_b, len(teams), reps)
            res[label] = {"v2_auc": round(mean_auc(sub_b, cs), 4), "new_auc": round(mean_auc(sub_n, cs), 4),
                          "v2_hits": ve._metrics(sub_b, None, ve.TOP_K)[1], "new_hits": ve._metrics(sub_n, None, ve.TOP_K)[1],
                          **pair}
        results[feat] = res
    return {"features": results, "applicant_teams": len(apps)}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="발매·응모 별도 특징 실험 (시험만)")
    ap.add_argument("--reps", type=int, default=500)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)
    out = run(args.reps)
    if args.json:
        args.json.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    for f, r in out["features"].items():
        u, a = r["unseen_4"], r["all_10"]
        print(f"{f}: 가중치 {r['weights']} · 안 본 4: AUC {u['v2_auc']}→{u['new_auc']} {u['auc_diff_ci']} 상위50 {u['v2_hits']}→{u['new_hits']}"
              f" · 10개: AUC {a['v2_auc']}→{a['new_auc']} {a['auc_diff_ci']} 상위50 {a['v2_hits']}→{a['new_hits']} {a['hits_diff_ci']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
