"""큰 페스티벌 본무대 '첫 출연'을 정답으로 쓰면 검증이 좋아지나 — 페스티벌 라인업(config/festival_lineups.json)으로 다시 시험 (메모리에서만).

    .venv/bin/python scripts/festival_outcome_retest.py                  # 결과 요약 출력
    .venv/bin/python scripts/festival_outcome_retest.py --out /tmp/r.json --reps 1000

판 4개 (점수 정의·정답 원본·config 는 그대로 — DuckDB 메모리 표에만 넣는다):
  A  지금 정답만
  B  A + 큰 페스티벌 본무대 첫 출연 = 정답 B (가중치 1)
  C  A + 같은 행을 한 칸 낮은 등급 C (가중치 0.5 — 지금 등급 S3·A2·B1 아래)
  F  페스티벌 첫 출연만 정답 (지금 정답은 모두 뺌) — '점수가 큰 페스티벌 출연을 미리 맞히는가'
큰 페스티벌(BIG): 펜타포트·그랜드민트·뷰민라·렛츠락·사운드플래닛·전주 얼티밋·히어로 락 (관객 수만 명 규모 야외 페스티벌).
  부산록페 본무대는 이미 정답(burock_main, B) · DMZ 피스트레인 라인업은 이미 점수 신호(dmz_lineup)라 뺌 ·
  잔다리·경기인디·블록파티 등 쇼케이스·지역 인디 페스티벌은 '큰 무대'가 아니라 뺌.
정답 행 규칙 (지금 정답과 같게):
  - 국내 팀만(korean), 동명 위험 unlinked·루키 무대(rookie_stage)는 뺌.
  - 같은 해 펜타 슈퍼루키(지금 정답 A) 팀의 펜타포트 출연은 뺌(같은 행사 — 슈퍼루키 덕에 선 무대).
  - 팀마다 남은 출연 중 가장 이른 것 하나 = 첫 출연 (우리 라인업 2021~2026 안에서).
  - 발표일 = 11-27 검토 파일의 차수 발표일(펜타·그랜드민트·뷰민라), 없으면 첫 공연일 60일 전(실제보다 이르게 — 누수 방지 쪽).
  - 기성(첫 출연 발표일에 첫 발매 5년 넘음)·첫 발매 모름은 세지 않음(지금 정답의 5년 규칙과 같음) → 정답 표에 넣지 않음.
  - 기획사 아이돌·팀 아님·기성 확인 팀(outcome_rules·candidate_rules 의 excluded_teams)은 뺌.
지표: score_tune 과 같은 기준일 6개·관찰 24개월·후보군. 앱 순서 가중 AUC(v2 = 지금 기본값, 고른 가중치 = 기준일 하나 빼고 고르기),
      상위 20/50 적중, 부트스트랩 95% 구간(기준일마다 후보 팀을 다시 뽑아 같은 표본으로 판끼리 비교 — 보통 가중 AUC).
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402
import score_tune as st  # noqa: E402

ROOT = lab_sql.ROOT
LINEUPS = ROOT / "config" / "festival_lineups.json"
ROLES = ROOT / "config" / "source_roles.json"
REVIEW = ROOT / "data" / "raw" / "review" / "raw_outcome_2026-11-27_review_festival_main.csv"
BIG = ("penta", "gmf", "bml", "letsrock", "soundplanet", "jumf", "herorock")
REVIEW_PROGRAM = {"penta_main": "penta", "gmf_main": "gmf", "bml_main": "bml"}
ANNOUNCE_LEAD_DAYS = 60          # 발표일 모르면 첫 공연일 60일 전 (11-27 시험과 같은 규칙)
CAREER_YEARS = 5                 # ref.settings career_filter_years 와 같음
GRADE_WEIGHT = {"B": 1, "C": 0.5}
PROGRAM = "festival_main_first"
PROGRAM_LABEL = "큰 페스티벌 본무대 첫 출연(시험)"
BOOT_REPS = 1000

Key = Callable[[str], Optional[str]]
PerCut = Dict[str, Dict[str, Tuple[float, float]]]     # 기준일 → 팀 → (점수, 정답 가중치)


def _date(s) -> Optional[date]:
    if isinstance(s, date):
        return s
    try:
        return date.fromisoformat(str(s or "")[:10])
    except ValueError:
        return None


# ---------- 정답 행 만들기 ----------

def appearances(cfg: dict, festivals: Sequence[str], key_of: Key) -> List[dict]:
    """큰 페스티벌 국내 팀 출연 (해외·동명 위험 unlinked·루키 무대 뺌)."""
    out = []
    for fest in festivals:
        for year, e in (cfg["festivals"].get(fest) or {}).get("editions", {}).items():
            for a in e["acts"]:
                if not a.get("korean") or a.get("unlinked") or a.get("rookie_stage"):
                    continue
                team, day = key_of(a["name"]), _date(a["day"])
                if team and day:
                    out.append({"team": team, "festival": fest, "year": year, "day": day, "name": a["name"]})
    return out


def announce_date(app: dict, review_dates: Dict[tuple, date]) -> date:
    """차수 발표일(검토 파일) — 없으면 첫 공연일 60일 전."""
    return review_dates.get((app["festival"], app["year"], app["team"])) or app["day"] - timedelta(days=ANNOUNCE_LEAD_DAYS)


def first_rows(apps: Sequence[dict], review_dates: Dict[tuple, date], teams: Dict[str, dict], excluded: Set[str],
               superrookie: Set[tuple]) -> Tuple[List[dict], dict]:
    """팀마다 첫 출연 하나 → 센 정답(5년 규칙) 행과 빠진 이유 수."""
    stats = {"appearances": len(apps), "excluded": 0, "superrookie_same_year": 0, "established": 0,
             "unknown_release": 0, "counted": 0}
    first: Dict[str, dict] = {}
    for a in apps:
        if a["festival"] == "penta" and (a["team"], a["year"]) in superrookie:
            stats["superrookie_same_year"] += 1
            continue
        ann = announce_date(a, review_dates)
        if a["team"] not in first or ann < first[a["team"]]["announced_date"]:
            first[a["team"]] = {**a, "announced_date": ann}
    rows = []
    for team, a in sorted(first.items()):
        if team in excluded:
            stats["excluded"] += 1
            continue
        fr = _date((teams.get(team) or {}).get("first_release"))
        if not fr:
            stats["unknown_release"] += 1
            continue
        if (a["announced_date"] - fr).days / 365.25 > CAREER_YEARS:
            stats["established"] += 1
            continue
        rows.append({"team_key": team, "announced_date": a["announced_date"], "festival": a["festival"],
                     "year": a["year"], "name": a["name"]})
    stats["counted"] = len(rows)
    stats["teams_first"] = len(first)
    return sorted(rows, key=lambda r: (r["announced_date"], r["team_key"])), stats


def outcome_record(row: dict, grade: str) -> dict:
    """랩 정답 표(outcomes) 한 행."""
    return {"team_key": row["team_key"], "program": PROGRAM, "program_label": PROGRAM_LABEL, "tier": "mid",
            "result": "selected", "announced_date": row["announced_date"], "counted": True, "grade": grade,
            "weight": GRADE_WEIGHT[grade], "same_house_sources": "", "same_house_scored": False}


# ---------- 지표 ----------

def mean_auc(per: PerCut) -> Optional[float]:
    vals = []
    for teams in per.values():
        v = st.weighted_auc([s for s, _ in teams.values()], [w for _, w in teams.values()])
        if v is not None:
            vals.append(v)
    return sum(vals) / len(vals) if vals else None


def _sample_auc(teams: Dict[str, Tuple[float, float]], keys: Sequence[str]) -> Optional[float]:
    got = [teams[k] for k in keys if k in teams]
    return st.weighted_auc([s for s, _ in got], [w for _, w in got])


def _ci(vals: Sequence[float]) -> Tuple[Optional[float], Optional[float]]:
    if not vals:
        return (None, None)
    s = sorted(vals)
    return (s[int(0.025 * (len(s) - 1))], s[int(round(0.975 * (len(s) - 1)))])


def paired_bootstrap(variants: Dict[str, PerCut], base: str, reps: int = BOOT_REPS, seed: int = 0) -> Dict[str, dict]:
    """판마다 평균 가중 AUC와 95% 구간, base 와의 차이(평균·구간). 기준일마다 후보 팀(판들의 합집합)을 다시 뽑아
    같은 표본으로 모든 판을 채점한다(판마다 후보군이 조금 다름 — 기준일 전 정답 팀은 후보에서 빠지므로)."""
    rng = random.Random(seed)
    cutoffs = sorted({c for per in variants.values() for c in per})
    union = {c: sorted({k for per in variants.values() for k in per.get(c, {})}) for c in cutoffs}
    draws: Dict[str, List[float]] = {v: [] for v in variants}
    diffs: Dict[str, List[float]] = {v: [] for v in variants if v != base}
    for _ in range(reps):
        sample = {c: [rng.choice(union[c]) for _ in union[c]] for c in cutoffs}
        means = {}
        for v, per in variants.items():
            vals = [x for x in (_sample_auc(per.get(c, {}), sample[c]) for c in cutoffs) if x is not None]
            means[v] = sum(vals) / len(vals) if vals else None
        for v, m in means.items():
            if m is not None:
                draws[v].append(m)
        for v in diffs:
            if means[v] is not None and means[base] is not None:
                diffs[v].append(means[v] - means[base])
    out = {}
    for v, per in variants.items():
        out[v] = {"mean": mean_auc(per), "ci": _ci(draws[v])}
        if v in diffs:
            d = diffs[v]
            out[v]["diff"] = (sum(d) / len(d), *_ci(d)) if d else None
    return out


# ---------- 실행 ----------

def load_inputs() -> dict:
    import festival_profiles as fp
    roles = json.loads(ROLES.read_text(encoding="utf-8"))
    excluded = set((roles.get("outcome_rules") or {}).get("excluded_teams") or {}) | \
        set((roles.get("candidate_rules") or {}).get("excluded_teams") or {})
    with open(lab_sql.DATA_DIR / "teams.csv", encoding="utf-8") as f:
        teams = {r["team_key"]: r for r in csv.DictReader(f)}
    with open(lab_sql.DATA_DIR / "outcomes.csv", encoding="utf-8") as f:
        existing = list(csv.DictReader(f))
    key_of = fp.make_key_of()
    review: Dict[tuple, date] = {}
    if REVIEW.exists():
        with open(REVIEW, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                fest, d = REVIEW_PROGRAM.get(r["program"]), _date(r["announced_at"])
                if fest and d:
                    k = (fest, str(r.get("round") or d.year), key_of(r["artist_text"]))
                    review[k] = min(review.get(k, d), d)
    superrookie = {(o["team_key"], str(o["announced_date"])[:4]) for o in existing if o["program"] == "penta_superrookie"}
    cfg = json.loads(LINEUPS.read_text(encoding="utf-8"))
    return {"cfg": cfg, "teams": teams, "existing": existing, "excluded": excluded, "key_of": key_of,
            "review": review, "superrookie": superrookie}


def connect(extra: Sequence[dict], replace: bool = False):
    """메모리 DuckDB — extra 정답 행을 더한다(replace=True 면 지금 정답을 모두 지우고 extra 만)."""
    con = lab_sql.connect()
    if replace:
        con.execute("DELETE FROM outcomes")
    if extra:
        cols = [r[0] for r in con.execute("DESCRIBE outcomes").fetchall()]
        con.executemany(f"INSERT INTO outcomes ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                        [[o.get(c) for c in cols] for o in extra])
        pcols = [r[0] for r in con.execute("DESCRIBE programs").fetchall()]
        con.execute(f"INSERT INTO programs ({', '.join(pcols)}) VALUES ({', '.join('?' for _ in pcols)})",
                    [{"program": PROGRAM, "label": PROGRAM_LABEL, "kind": "outcome"}.get(c) for c in pcols])
    return con


def _feature_matrix(rows: Sequence[dict]):
    """st.score 와 같은 변환을 한 특징 행렬 (열 = st.SCORE_KEYS 순서 — V0_WEIGHTS + 발매 수)."""
    import numpy as np
    cap = st.OUTLET_CAP
    cols = {"w_branch": lambda f: f["n_branch"] - 1, "w_stage": lambda f: f["best_stage"],
            "w_peer": lambda f: f["peer_selected"], "w_dmz": lambda f: f["dmz"],
            "w_gigs": lambda f: np.log1p(f["gigs_1y"]), "w_outlets": lambda f: min(f["outlets"], cap),
            "w_recent": lambda f: np.log1p(f["recent180"]), "w_venues": lambda f: np.log1p(f["venues"]),
            "w_winner": lambda f: f["peer_winner"], "w_context": lambda f: min(f.get("context_outlets", 0) or 0, cap),
            "w_collab": lambda f: np.log1p(f.get("collab_est", 0) or 0),
            st.RELEASE_KEY: lambda f: float(f.get("release_z") or 0)}   # 점수 v3 발매 수 (SQL 이 기준일별 표준화)
    return np.array([[float(cols[k](r)) for k in st.SCORE_KEYS] for r in rows])


def grid_eval(data: Dict[str, List[dict]], grid: Sequence[dict], chunk: int = 400):
    """가중치 후보 전체를 행렬로 한 번에 채점 — st.evaluate 와 같은 앱 순서 가중 AUC·상위 50 적중 (빠른 판)."""
    import numpy as np
    keys = list(st.SCORE_KEYS)
    W = np.array([[float(w.get(k, 0)) for k in keys] for w in grid])
    ties = st.data_ties(data)
    auc = {c: np.empty(len(grid)) for c in data}
    hits = {c: np.empty(len(grid), dtype=int) for c in data}
    for c, rows in data.items():
        X = _feature_matrix(rows)
        n = len(rows)
        hw = np.array([float(r.get("hit_weight") or 0) for r in rows])
        y = np.array([int(r["is_hit"]) for r in rows])
        tie = np.array(ties[c], dtype=np.int64)
        neg, total = float((hw == 0).sum()), float(hw.sum())
        for a in range(0, len(grid), chunk):
            with np.errstate(all="ignore"):                                # macOS Accelerate 의 거짓 경고만 끔(값은 st.evaluate 와 같음)
                S = X @ W[a:a + chunk].T                                   # n × k
            R = np.sign(S) * np.floor(np.abs(S) * 100 + 0.5 + 1e-9)          # 앱 반올림(소수 둘째 자리) × 100
            key = -R.astype(np.int64) * (n + 1) + tie[:, None]
            order = np.argsort(key, axis=0, kind="stable")
            Wt = hw[order]
            neg_above = np.cumsum(Wt == 0, axis=0)
            auc[c][a:a + chunk] = (Wt * (neg - neg_above)).sum(axis=0) / neg / total if neg and total else np.nan
            hits[c][a:a + chunk] = y[order[:50]].sum(axis=0)
    return auc, hits


def fast_tune(con) -> dict:
    """st.tune 과 같은 후보군·가중치 후보·기준일 하나 빼고 고르기(loco_pick) — 행렬 채점으로 빠르게."""
    import itertools
    data = {c: st.features(con, c) for c in st.CUTOFFS}
    space = st.active_grid(data)
    grid = [w for w in (dict(zip(space, combo)) for combo in itertools.product(*space.values())) if any(w.values())]
    auc, hits = grid_eval(data, grid)
    table = {str(i): {c: (None if auc[c][i] != auc[c][i] else float(auc[c][i])) for c in st.CUTOFFS}
             for i in range(len(grid))}
    picks = st.loco_pick(table)
    evals = {int(i): {c: {"auc": table[i][c], "hits50": int(hits[c][int(i)])} for c in st.CUTOFFS} for i in set(picks.values())}
    ties = st.data_ties(data)
    ref = {"공연 수만": st.evaluate(data, st._single("w_gigs"), ties)}
    return {"data": data, "evals": evals, "picks": picks, "ref_evals": ref, "names": dict(enumerate(grid))}


def run_variant(con) -> dict:
    """score_tune 과 같은 교차 검증 + 부트스트랩용 기준일별 (v2 점수, 정답 가중치)·(공연 수만 점수)."""
    res = fast_tune(con)
    data, evals, picks, ref = res["data"], res["evals"], res["picks"], res["ref_evals"]
    ties = st.data_ties(data)
    v2w = st.default_weights()   # 지금 기본 점수(v3) — JSON 키 이름 auc_v2 등은 옛 이름 그대로(remeasure·화면이 읽음)
    v2 = st.evaluate(data, v2w, ties)
    gigs_w = {k: (1.0 if k == "w_gigs" else 0.0) for k, _ in st.V0_WEIGHTS}
    per = {c: {"n": v2[c]["n"], "pos": v2[c]["pos"], "v2": v2[c]["auc"], "pick": evals[int(picks[c])][c]["auc"],
               "gigs": ref["공연 수만"][c]["auc"], "hits50_v2": v2[c]["hits50"], "hits20_v2": v2[c]["hits20"],
               "hits50_pick": evals[int(picks[c])][c]["hits50"]} for c in st.CUTOFFS}

    def mean(k: str) -> Optional[float]:
        vals = [p[k] for p in per.values() if p[k] is not None]
        return sum(vals) / len(vals) if vals else None

    boot_v2 = {c: {r["team_key"]: (st.score(r, v2w), float(r.get("hit_weight") or 0)) for r in rows}
               for c, rows in data.items()}
    boot_gigs = {c: {r["team_key"]: (st.score(r, gigs_w), float(r.get("hit_weight") or 0)) for r in rows}
                 for c, rows in data.items()}
    return {"per_cutoff": per, "mean_v2": mean("v2"), "mean_pick": mean("pick"), "mean_gigs": mean("gigs"),
            "hits50_v2": sum(p["hits50_v2"] for p in per.values()), "hits20_v2": sum(p["hits20_v2"] for p in per.values()),
            "hits50_pick": sum(p["hits50_pick"] for p in per.values()),
            "pos": sum(p["pos"] for p in per.values()), "n": sum(p["n"] for p in per.values()),
            "boot_v2": boot_v2, "boot_gigs": boot_gigs}


def new_answer_stats(rows: Sequence[dict], existing: Sequence[dict]) -> dict:
    """새 정답 팀 중 지금 정답이 없는 팀 / 지금 첫 정답보다 일찍 정답이 되는 팀 / 이미 먼저 정답이 있는 팀."""
    first_old: Dict[str, date] = {}
    for o in existing:
        d = _date(o["announced_date"])
        if str(o.get("counted")).lower() == "true" and d:
            first_old[o["team_key"]] = min(first_old.get(o["team_key"], d), d)
    brand = [r["team_key"] for r in rows if r["team_key"] not in first_old]
    earlier = [r["team_key"] for r in rows if r["team_key"] in first_old and r["announced_date"] < first_old[r["team_key"]]]
    later = [r["team_key"] for r in rows if r["team_key"] in first_old and r["announced_date"] >= first_old[r["team_key"]]]
    by_fest: Dict[str, int] = {}
    for r in rows:
        by_fest[r["festival"]] = by_fest.get(r["festival"], 0) + 1
    return {"brand_new": brand, "earlier": earlier, "already_answered": later, "by_festival": by_fest}


def _strip(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("boot_")}


def _r(v):
    """공개 파일용 반올림(소수 넷째 자리) — 튜플·리스트는 리스트로."""
    if isinstance(v, (list, tuple)):
        return [_r(x) for x in v]
    return round(v, 4) if isinstance(v, float) else v


def summary_json(runs: Dict[str, dict], boot: Dict[str, dict], boot_f: Dict[str, dict], stats: dict,
                 data_end: str, reps: int) -> dict:
    """두 번째 검증 지표 공개 결과(docs/data/festival_validation.json): 수상·선정 판(지금 정답)과 페스티벌 판을 나란히.
    숫자·팀 수만 넣는다(팀 이름 목록은 안 넣음). 성적을 내는 곳(score_review·score_model·앱 백테스트·홈)이 이 파일을 읽는다."""
    def board(run: dict, b: dict) -> dict:
        return {"auc_v2": _r(run["mean_v2"]), "auc_cv": _r(run["mean_pick"]), "auc_gigs": _r(run["mean_gigs"]),
                "hits50_v2": run["hits50_v2"], "hits20_v2": run["hits20_v2"], "pos": run["pos"], "n": run["n"],
                "ci": _r(list(b["ci"]))}
    fest = board(runs["F"], boot_f["v2"])
    fest["v2_minus_gigs"] = _r(list(boot_f["v2"]["diff"]))
    return {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"), "data_end": data_end,
            "doc": "docs/festival_outcome_test_2026-11-29.md",
            "rule": "큰 페스티벌(펜타포트·그랜드민트·뷰민라·렛츠락·사운드플래닛·전주 얼티밋·히어로 락) 본무대 첫 출연 = 정답(페스티벌 판). "
                    "지금 정답에는 섞지 않는다(2026-11-29 사용자 결정) — 성적을 두 판 나란히 본다.",
            "festivals": list(BIG), "reps": reps,
            "answers": {"teams": stats["counted"], "appearances": stats["appearances"], "first_appearance_teams": stats["teams_first"],
                        "excluded": stats["excluded"], "established": stats["established"],
                        "unknown_release": stats["unknown_release"], "superrookie_same_year": stats["superrookie_same_year"],
                        "brand_new": len(stats["brand_new"]), "earlier": len(stats["earlier"]),
                        "already_answered": len(stats["already_answered"]), "by_festival": stats["by_festival"]},
            "awards": board(runs["A"], boot["A"]),
            "festival": fest,
            "mixed": {v: {"auc_v2": _r(runs[v]["mean_v2"]), "diff": _r(list(boot[v]["diff"]))} for v in ("B", "C")}}


def main(argv: Optional[Sequence[str]] = None) -> int:
    global ANNOUNCE_LEAD_DAYS
    ap = argparse.ArgumentParser(description="큰 페스티벌 본무대 첫 출연 = 시험용 정답 — 메모리에서만 비교")
    ap.add_argument("--reps", type=int, default=BOOT_REPS)
    ap.add_argument("--lead-days", type=int, default=ANNOUNCE_LEAD_DAYS, help="발표일 모를 때 첫 공연일 며칠 전으로 둘지(민감도 확인)")
    ap.add_argument("--out", type=Path, help="자세한 결과 JSON — 팀 이름 포함이라 저장소 밖 권장")
    ap.add_argument("--json", type=Path, help="공개 요약(두 판 숫자) — 예: docs/data/festival_validation.json")
    args = ap.parse_args(argv)
    ANNOUNCE_LEAD_DAYS = args.lead_days
    inp = load_inputs()
    apps = appearances(inp["cfg"], BIG, inp["key_of"])
    rows, stats = first_rows(apps, inp["review"], inp["teams"], inp["excluded"], inp["superrookie"])
    stats.update(new_answer_stats(rows, inp["existing"]))
    print(f"출연 {stats['appearances']} → 첫 출연 팀 {stats['teams_first']} → 센 정답 {stats['counted']}팀 "
          f"(뺌: 제외 목록 {stats['excluded']} · 기성 {stats['established']} · 첫 발매 모름 {stats['unknown_release']} · "
          f"같은 해 슈퍼루키 출연 {stats['superrookie_same_year']}) · 지금 정답 없는 팀 {len(stats['brand_new'])} · "
          f"더 이른 정답 {len(stats['earlier'])} · 이미 먼저 정답 {len(stats['already_answered'])}")
    runs = {"A": run_variant(connect([])),
            "B": run_variant(connect([outcome_record(r, "B") for r in rows])),
            "C": run_variant(connect([outcome_record(r, "C") for r in rows])),
            "F": run_variant(connect([outcome_record(r, "B") for r in rows], replace=True))}
    boot = paired_bootstrap({v: runs[v]["boot_v2"] for v in "ABC"}, base="A", reps=args.reps)
    boot_f = paired_bootstrap({"v2": runs["F"]["boot_v2"], "gigs": runs["F"]["boot_gigs"]}, base="gigs", reps=args.reps)
    for v in "ABCF":
        r = runs[v]
        b = boot.get(v) or boot_f["v2"]
        d = b.get("diff") if v in "BC" else None
        print(f"[{v}] 정답(기준일 합) {r['pos']} · 평균 AUC v2 {r['mean_v2']:.3f} [{b['ci'][0]:.3f}~{b['ci'][1]:.3f}]"
              f" · 고른 가중치 {r['mean_pick']:.3f} · 공연 수만 {r['mean_gigs']:.3f} · 상위50(v2) {r['hits50_v2']}"
              f" · 상위20 {r['hits20_v2']}" + (f" · A와 차이 {d[0]:+.3f} [{d[1]:+.3f}~{d[2]:+.3f}]" if d else ""))
    g = boot_f["v2"]["diff"]
    print(f"[F] v2 − 공연 수만: {g[0]:+.3f} [{g[1]:+.3f}~{g[2]:+.3f}]")
    if args.json:
        meta = json.loads((lab_sql.DATA_DIR / "meta.json").read_text(encoding="utf-8"))
        summary = summary_json(runs, boot, boot_f, stats, str(meta.get("data_end", "")), args.reps)
        args.json.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"✅ → {args.json}")
    if args.out:
        report = {"stats": stats, "rows": [{**r, "announced_date": r["announced_date"].isoformat()} for r in rows],
                  "runs": {v: _strip(r) for v, r in runs.items()}, "boot": boot, "boot_f": boot_f, "reps": args.reps}
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(f"✅ → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
