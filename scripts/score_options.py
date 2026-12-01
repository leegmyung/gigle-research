"""'점수에 넣을지' 후보 종합 비교 — 같은 확대 검증으로 기본 점수 대비 한 장 (점수 정의는 바꾸지 않음, 메모리에서만)

2026-12-01: (b)가 본 점수(v3)에 들어갔다. 기준은 v3, (b)는 'v3 − v2'로 따로 잰다(같은 정의라 숫자가 예전 (b) 시험과 거의 같아야 함).

    .venv/bin/python scripts/score_options.py                 # 부트스트랩 1,000번 → docs/score_options_2026-11-29.md · docs/data/score_options.json
    .venv/bin/python scripts/score_options.py --reps 200 --no-write   # 빨리 보기

후보 (2026-11-29까지 쌓인 것):
  (a) 트랙제로 = 발굴 출처 (메모리에서 signals.role 만 바꿈 — 후보군이 달라짐)
  (b) 최근 12개월 발매 수 (벅스·포크라노스·뮤즈플랫폼 발매 신호, 기준일 전 1년, 같은 팀·같은 날은 1건 — 12-01 중복 고침)
  (c) 오픈마이크·신인 무대 공연 수 (공연 제목에 오픈마이크·OPEN MIC·루키·rookie·신인·오디션, 기준일 전 3년)
      — 랩 신호에는 공연 제목이 없어 data/raw 공연 원본 제목으로 (팀, 날짜)를 찾아 붙인다
  (d) 추천 가중치 (docs/data/score_review.json recommended — 마지막 점수 재검토 결과를 그대로 읽음)
  (e) 주 활동 도시 지방 기반 (city_profiles.city_features local_base_2y — 기준일 전 공연만으로 다시 계산, 미래 정보 없음)
  + 유망한 조합 (단독에서 '버릴 것'이 아닌 후보를 함께)

방법 (validation_expand·feature_lab_release 와 같음):
  - 기준일 10개(2021-01~2025-07), 관찰 24개월, 등급 가중 AUC, 앱과 같은 순위 규칙, 팀 묶음 부트스트랩(기본 1,000번)으로 v2와 짝 비교.
  - 특징 (b)(c)(e)는 기준일마다 표준편차 1로 맞추고, 미리 정한 후보 {−0.3, +0.1, +0.3, +0.5, +1.0}점 중 **원래 기준일 6개**
    (v2를 고를 때 본 시험) 평균 AUC가 가장 높은 것을 고른다. 그 가중치를 **안 본 기준일 4개(2021~2022)** 와 페스티벌 판에 그대로 쓴다.
  - 판 두 개: 수상·선정 판(지금 정답) · 페스티벌 판(큰 페스티벌 본무대 첫 출연만 정답, festival_outcome_retest 와 같은 정답 행).
  - (d)는 기준일 6개 전체로 고른 값이라 원래 6개 숫자는 낙관적이다 — 안 본 4개가 공정한 시험이다.
권장 규칙 (verdict): 지금 바꿀 것 = 기준일 10개와 안 본 4개 모두 차이 구간이 0 위 · 페스티벌 판이 분명히 나빠지지 않음.
  버릴 것 = 10개 차이가 0 이하이거나 안 본 4개에서 0.02 넘게 나빠짐. 나머지 = 멜론 수집 뒤(데이터가 늘면) 다시 볼 것.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402

ROOT = lab_sql.ROOT
DOC = ROOT / "docs" / "score_options_2026-11-29.md"
SUMMARY = ROOT / "docs" / "data" / "score_options.json"
NOTES = ROOT / "docs" / "score_options_notes.md"   # 사람 해석 — 자동 문서가 붙이기만 하고 덮어쓰지 않는다
SCORE_REVIEW = ROOT / "docs" / "data" / "score_review.json"
RAW_DIR = ROOT / "data" / "raw"
GRID = (-0.3, 0.1, 0.3, 0.5, 1.0)
RELEASE_SOURCES = ("bugs", "poclanos", "muzeplatform")
ROOKIE_YEARS = 3
REPS = 1000
UNSEEN_WORSE = 0.02          # 안 본 기준일에서 이보다 더 나빠지면 '버릴 것'
ROOKIE_TITLE = re.compile(r"오픈\s?마이크|open\s?mic\b|(?<![가-힣])루키|\brookies?\b|신인|오디션", re.I)

LABELS = {"a": "(a) 트랙제로 = 발굴 출처", "b": "(b) 최근 12개월 발매 수", "c": "(c) 오픈마이크·신인 무대 공연 수",
          "d": "(d) 점수 재검토 추천 가중치", "e": "(e) 주 활동 도시 지방 기반"}
RISKS = {"a": "많은 팀을 실어 후보군이 커짐(11-27 시험에선 구분력이 흐려짐)",
         "b": "발매 출처가 해마다 고르지 않음(벅스 목록 2022 하반기~, 뮤즈플랫폼 등록순) — 최근 기준일에 유리",
         "c": "오픈마이크는 공연장 몇 곳(인디스트릿)에 몰림 · 공연 원본 제목으로만 찾음",
         "d": "기준일 6개 전체로 고른 값 — 원래 6개 숫자는 낙관적",
         "e": "도시 아는 공연만 · 지방 공연 수집이 2026-11부터 늘어 옛 기준일엔 지방 팀이 적게 잡힘"}
VERDICT_TEXT = {"now": "지금 바꿀 것", "later": "멜론 수집 뒤 다시 볼 것", "drop": "버릴 것"}
BASE = lab_sql.SCORE_VERSION   # 비교 기준 = 지금 기본 점수 (2026-12-01부터 v3 = v2 + (b)). (b)는 v3 − v2 로 따로 보여 준다


# ---------- 특징 (순수 계산) ----------

def is_rookie_title(title: str) -> bool:
    return bool(ROOKIE_TITLE.search(title or ""))


def rookie_team_dates(rows: Iterable[dict], aliases: Dict[str, str]) -> Set[Tuple[str, str]]:
    """공연 원본 행 → 신인 무대 (팀 키, 날짜). 팀 키는 normalize.artist_key + 옛 키 → 새 키."""
    from normalize import artist_key
    out = set()
    for r in rows:
        if not is_rookie_title(r.get("title", "")) or not r.get("gig_date"):
            continue
        k = artist_key(r.get("artist_text", ""))
        if k:
            out.add((aliases.get(k, k), str(r["gig_date"])[:10]))
    return out


def rookie_counts(gigs: Iterable[Tuple[str, date, str]], rookie: Set[Tuple[str, str]], cutoff: date,
                  years: int = ROOKIE_YEARS) -> Dict[str, int]:
    start = date(cutoff.year - years, cutoff.month, cutoff.day)
    out: Counter = Counter()
    for t, d, _ in gigs:
        if start <= d < cutoff and (t, d.isoformat()) in rookie:
            out[t] += 1
    return dict(out)


def merged_weights(v2: Dict[str, float], change: Dict[str, float]) -> Dict[str, float]:
    return {k: float(change.get(k, v)) for k, v in v2.items()}


def pick_weight(fit: Dict[float, float]) -> float:
    best = 0.0
    for w, v in sorted(fit.items()):
        if w != 0.0 and v == v and v > fit.get(best, float("-inf")) + 1e-9:
            best = w
    return best


PAIRS = (("a", "b"), ("b", "d"))   # 따로 보고 싶은 짝 (발매 수 + 트랙제로 / 발매 수 + 추천 가중치)


def combos_for(keep: Sequence[str]) -> Dict[str, List[str]]:
    """'버릴 것'이 아닌 후보 모두 + 미리 정한 짝(둘 다 남았을 때). 같은 묶음은 한 번만."""
    out: Dict[str, List[str]] = {}
    if len(keep) >= 2:
        out["+".join(keep)] = list(keep)
    for pair in PAIRS:
        if all(p in keep for p in pair):
            out.setdefault("+".join(pair), list(pair))
    return out


def verdict(res: dict) -> str:
    a10, a4, f10 = res["award"]["all_10"], res["award"]["unseen_4"], res["festival"]["all_10"]
    if a10["auc_diff"] <= 0 or a4["auc_diff"] <= -UNSEEN_WORSE:
        return "drop"
    if a10["auc_diff_ci"][0] > 0 and a4["auc_diff_ci"][0] > 0 and f10["auc_diff_ci"][1] >= 0:
        return "now"
    return "later"


def _f(v: float) -> str:
    return f"{v:+.3f}".replace("-", "−")


def _diff(m: dict) -> str:
    lo, hi = m["auc_diff_ci"]
    return f"{_f(m['auc_diff'])} [{_f(lo)}, {_f(hi)}]"


def table_row(key: str, res: dict) -> str:
    a10, a4, f10 = res["award"]["all_10"], res["award"]["unseen_4"], res["festival"]["all_10"]
    w = res.get("weights") or {}
    wtxt = (" · 가중치 " + ", ".join(f"{k} {v:+g}" for k, v in w.items())) if w else ""
    return (f"| {res['label']}{wtxt} | {_diff(a10)} | {_diff(a4)} | {a10.get('v2_hits', '')} → {a10.get('new_hits', '')} "
            f"| {_diff(f10)} | {res.get('risk', '')} |")


# ---------- 데이터 ----------

def _aliases() -> Dict[str, str]:
    try:
        with open(lab_sql.DATA_DIR / "key_aliases.csv", encoding="utf-8") as f:
            return {r["old_key"]: r["new_key"] for r in csv.DictReader(f)}
    except OSError:
        return {}


def load_raw_gigs(raw_dir: Path = RAW_DIR) -> List[dict]:
    rows = []
    for p in sorted(glob.glob(str(raw_dir / "raw_kr_gig_*.csv"))):
        with open(p, encoding="utf-8") as f:
            rows.extend({"title": r.get("title", ""), "artist_text": r.get("artist_text", ""),
                         "gig_date": r.get("gig_date", "")} for r in csv.DictReader(f))
    return rows


def festival_rows() -> list:
    import festival_outcome_retest as fr
    inp = fr.load_inputs()
    apps = fr.appearances(inp["cfg"], fr.BIG, inp["key_of"])
    rows, _ = fr.first_rows(apps, inp["review"], inp["teams"], inp["excluded"], inp["superrookie"])
    return rows


def board_con(board: str, trackzero: bool, fest_rows: Sequence[dict] = ()):
    """판별 메모리 DuckDB — festival 이면 정답을 큰 페스티벌 첫 출연만으로 바꾼다."""
    import festival_outcome_retest as fr
    con = fr.connect([fr.outcome_record(r, "B") for r in fest_rows], replace=True) if board == "festival" else lab_sql.connect()
    if trackzero:
        con.execute("UPDATE signals SET role = 'discovery' WHERE source = 'trackzero'")
    return con


def feature_tables(con, cutoffs: Sequence[str]) -> Tuple[dict, dict]:
    """기준일 → 특징(b·c·e) → 팀 → 값. 판과 상관없이 기준일 전 신호로만 계산."""
    import city_profiles as cp
    import feature_lab as fl
    import foreign_teams as ft
    from feature_lab_release import _to_date, count_between
    rel = defaultdict(set)   # 같은 팀·같은 날은 1건 (출처 둘이 같은 발매를 각각 실은 중복 제거, 2026-12-01 — features.sql 과 같음)
    q = f"SELECT team_key, signal_date FROM signals WHERE branch = '발매' AND source IN {tuple(RELEASE_SOURCES)}"
    for k, d in con.execute(q).fetchall():
        rel[k].add(_to_date(d))
    sigs, _ = fl.load_events(con)
    all_gigs = fl.gigs(sigs)
    disc_gigs = fl.gigs([s for s in sigs if s["role"] == "discovery"])
    rookie = rookie_team_dates(load_raw_gigs(), _aliases())
    city_of, _ = cp.load_city_map(v for _, _, v in all_gigs)
    foreign = ft.load_foreign()
    out = {}
    for c in cutoffs:
        cd = date.fromisoformat(c)
        year_ago = cd.replace(year=cd.year - 1)
        city = cp.city_features(disc_gigs, city_of, cd, foreign=foreign)
        out[c] = {"b": {k: float(count_between(v, year_ago, cd)) for k, v in rel.items()},
                  "c": {k: float(v) for k, v in rookie_counts(all_gigs, rookie, cd).items()},
                  "e": {k: v["local_base_2y"] for k, v in city.items()}}
    stats = {"rookie_pairs": len(rookie),
             "rookie_matched_gigs": sum(1 for t, d, _ in all_gigs if (t, d.isoformat()) in rookie),
             "release_teams": len(rel)}
    return out, stats


# ---------- 평가 ----------

def _scores(rows_by: dict, weights: Dict[str, float], feats: Dict[str, float], ftab: dict) -> dict:
    import score_tune as st
    from feature_lab_release import standardize
    out = {}
    for c, rows in rows_by.items():
        base = [st.score(r, weights) for r in rows]
        for f, w in feats.items():
            z = standardize([ftab[c][f].get(r["team_key"], 0.0) for r in rows])
            base = [b + w * zi for b, zi in zip(base, z)]
        out[c] = base
    return out


def _round(v):
    if isinstance(v, tuple):
        return tuple(round(float(x), 4) for x in v)
    return round(float(v), 4) if isinstance(v, float) else v


def _compare(base_rows: dict, new_rows: dict, base_scores: dict, new_scores: dict, reps: int) -> dict:
    import validation_expand as ve
    from feature_lab_release import make_data, mean_auc
    teams = sorted({r["team_key"] for rb in (base_rows, new_rows) for rows in rb.values() for r in rows})
    index = {t: i for i, t in enumerate(teams)}
    d_b, d_n = make_data(base_rows, base_scores, index), make_data(new_rows, new_scores, index)
    out = {}
    for label, cs in (("unseen_4", ve.CUTOFFS_EARLY), ("all_10", list(base_rows)), ("original_6", ve.CUTOFFS_ORIGINAL)):
        sb, sn = {c: d_b[c] for c in cs}, {c: d_n[c] for c in cs}
        pair = ve.paired_difference(sn, sb, len(teams), reps)
        out[label] = {"v2_auc": round(mean_auc(sb, cs), 4), "new_auc": round(mean_auc(sn, cs), 4),
                      "v2_hits": ve._metrics(sb, None, ve.TOP_K)[1], "new_hits": ve._metrics(sn, None, ve.TOP_K)[1],
                      "v2_pos": int(sum(int(r["is_hit"]) for c in cs for r in base_rows[c])),
                      "new_pos": int(sum(int(r["is_hit"]) for c in cs for r in new_rows[c])),
                      **{k: _round(v) for k, v in pair.items()}}
    return out


def _choose(rows_by: dict, base_scores: dict, ftab: dict, v2: Dict[str, float], f: str) -> dict:
    """원래 기준일 6개 평균 AUC로 특징 f 의 가중치를 고른다 (수상·선정 판)."""
    import validation_expand as ve
    from feature_lab_release import make_data, mean_auc
    index = {t: i for i, t in enumerate(sorted({r["team_key"] for rs in rows_by.values() for r in rs}))}
    fit = {0.0: mean_auc(make_data(rows_by, base_scores, index), ve.CUTOFFS_ORIGINAL)}
    for w in GRID:
        fit[w] = mean_auc(make_data(rows_by, _scores(rows_by, v2, {f: w}, ftab), index), ve.CUTOFFS_ORIGINAL)
    return {"weight": pick_weight(fit), "fit_original6": {f"{k:+g}": round(v, 4) for k, v in sorted(fit.items())}}


def run(reps: int = REPS) -> dict:
    import score_tune as st
    import validation_expand as ve
    cutoffs = ve.CUTOFFS_EARLY + ve.CUTOFFS_ORIGINAL
    fest = festival_rows()
    rows = {}
    for b in ("award", "festival"):
        for tz in (False, True):
            con = board_con(b, tz, fest)
            rows[(b, tz)] = {c: st.features(con, c) for c in cutoffs}
    ftab, fstats = feature_tables(lab_sql.connect(), cutoffs)
    recommended = json.loads(SCORE_REVIEW.read_text(encoding="utf-8")).get("recommended", {})
    v2, base_w = dict(ve.V2), dict(ve.V3)          # 2026-12-01부터 기준 = 지금 기본 점수(v3 = v2 + (b))
    rec_w = merged_weights(base_w, recommended)
    v2_scores = {b: _scores(rows[(b, False)], v2, {}, ftab) for b in ("award", "festival")}
    base_scores = {b: _scores(rows[(b, False)], base_w, {}, ftab) for b in ("award", "festival")}
    chosen = {"b": _choose(rows[("award", False)], v2_scores["award"], ftab, v2, "b"),   # (b)는 v2 위에서 고른 기록(참고)
              **{f: _choose(rows[("award", False)], base_scores["award"], ftab, base_w, f) for f in ("c", "e")}}

    def variant(trackzero: bool, weights: Dict[str, float], feats: Dict[str, float]) -> dict:
        return {b: _compare(rows[(b, False)], rows[(b, trackzero)], base_scores[b],
                            _scores(rows[(b, trackzero)], weights, feats, ftab), reps) for b in ("award", "festival")}

    results = {"b": {"label": LABELS["b"] + f" — {BASE}에 들어감 (v2 대비)", "risk": RISKS["b"], "in_base": True,
                     "weights": {"w_release": base_w.get("w_release", 0)},
                     **{b: _compare(rows[(b, False)], rows[(b, False)], v2_scores[b], base_scores[b], reps)
                        for b in ("award", "festival")}}}
    results["b"]["verdict"] = verdict(results["b"])
    singles = {"a": (True, base_w, {}), "c": (False, base_w, {"c": chosen["c"]["weight"]}), "d": (False, rec_w, {}),
               "e": (False, base_w, {"e": chosen["e"]["weight"]})}
    for k, (tz, w, feats) in singles.items():
        if feats and not any(feats.values()):
            results[k] = {"label": LABELS[k], "risk": RISKS[k], "verdict": "drop",
                          "skipped": f"원래 기준일 6개에서 어떤 가중치도 {BASE}보다 낫지 않음(0 선택)"}
            continue
        results[k] = {"label": LABELS[k], "risk": RISKS[k], "weights": {f"w_{f}": v for f, v in feats.items()},
                      **variant(tz, w, feats)}
        results[k]["verdict"] = verdict(results[k])
    keep = [k for k in "acde" if results[k]["verdict"] in ("now", "later")]   # (b)는 이미 기본 점수에 있어 조합에서 뺌
    for name, parts in combos_for(keep).items():
        feats = {f: chosen[f]["weight"] for f in ("c", "e") if f in parts}
        res = {"label": "조합 " + " + ".join(LABELS[p].split(" ")[0] for p in parts), "risk": "단독 위험을 모두 가짐",
               "weights": {f"w_{f}": v for f, v in feats.items()},
               **variant("a" in parts, rec_w if "d" in parts else base_w, feats)}
        res["verdict"] = verdict(res)
        results[name] = res
    meta = json.loads((lab_sql.DATA_DIR / "meta.json").read_text(encoding="utf-8"))
    return {"base": BASE, "data_end": meta.get("data_end"), "reps": reps, "cutoffs": cutoffs, "chosen": chosen,
            "recommended": recommended, "feature_stats": fstats, "results": results,
            "positives": {b: int(sum(int(r["is_hit"]) for rs in rows[(b, False)].values() for r in rs))
                          for b in ("award", "festival")}}


# ---------- 문서 ----------

def render(out: dict) -> str:
    res, p = out["results"], out["positives"]
    order = list("abcde") + [k for k in res if k not in "abcde"]
    lines = ["# 점수에 넣을지 — 후보 종합 비교 (2026-11-29)", "",
             f"> 자동 생성: `scripts/score_options.py` (테스트 `tests/test_score_options.py`) · 랩 데이터 기준일 {out['data_end']} · "
             f"부트스트랩 {out['reps']:,}번. **점수 정의는 바꾸지 않았다** — 모두 메모리 시험이고, 바꿀지는 사용자가 정한다.",
             f"> 정답 행(기준일 10개 합): 수상·선정 판 {p['award']} · 페스티벌 판 {p['festival']}. "
             "방법은 [확대 검증](validation_expand_2026-11-29.md)과 같다(기준일 10개, 안 본 2021~2022 기준일 4개 따로).", "",
             f"> 2026-12-01부터 비교 기준은 **지금 기본 점수({out.get('base', 'v2')})**다. (b) 최근 12개월 발매 수는 v3에 들어가 있어 "
             "'v3 − v2'로 따로 적는다(조합에서도 뺀다).", "",
             f"## 0. 한 장 표 ({out.get('base', 'v2')} 대비 AUC 차이 [95% 구간], (b)만 v3 − v2)", "",
             "| 후보 | 수상·선정 판 기준일 10개 | 안 본 기준일 4개 | 상위 50 적중 (10개 합) | 페스티벌 판 10개 | 위험 |",
             "|---|---|---|---|---|---|"]
    for k in order:
        r = res[k]
        lines.append(f"| {r['label']} | 0 (가중치 0 선택) | — | — | — | {r['skipped']} |" if r.get("skipped") else table_row(k, r))
    buckets = defaultdict(list)
    for k in order:
        buckets[res[k]["verdict"]].append(res[k]["label"])
    lines += ["", "## 1. 쉬운 말 권장", ""]
    lines += [f"- **{VERDICT_TEXT[v]}:** " + (", ".join(buckets[v]) or "없음") for v in ("now", "later", "drop")]
    lines += ["", "규칙: '지금 바꿀 것'은 기준일 10개와 안 본 4개 모두 구간이 0 위이고 페스티벌 판이 분명히 나빠지지 않는 것. "
              f"'버릴 것'은 10개 차이가 0 이하이거나 안 본 4개에서 {UNSEEN_WORSE} 넘게 나빠지는 것. "
              "나머지는 데이터(멜론 프로필·발매 이력)가 늘면 다시 잰다.", "",
              f"## 2. 고른 가중치 (원래 기준일 6개 평균 AUC, 0 = 기준 그대로 — (b)는 v2 위에서, 나머지는 {out.get('base', 'v2')} 위에서)", ""]
    lines += [f"- {LABELS[f]}: **{c['weight']:+g}점/표준편차** · " + " · ".join(f"{k}: {v}" for k, v in c["fit_original6"].items())
              for f, c in out["chosen"].items()]
    fs = out["feature_stats"]
    lines += [f"- {LABELS['d']}: " + ", ".join(f"{k} {v}" for k, v in out["recommended"].items()),
              f"- (b) 발매 신호가 있는 팀 {fs['release_teams']:,} · (c) 신인 무대 공연 원본 (팀, 날짜) {fs['rookie_pairs']:,}쌍 → "
              f"랩 공연 신호와 맞은 것 {fs['rookie_matched_gigs']:,}건", "",
              "## 3. 자세한 숫자", "",
              "| 후보 | 판 | 범위 | 기준 AUC | 새 AUC | 정답 행 기준→새 | 상위 50 기준→새 |", "|---|---|---|---|---|---|---|"]
    for k in order:
        r = res[k]
        if r.get("skipped"):
            continue
        for b, bl in (("award", "수상·선정"), ("festival", "페스티벌")):
            for s, sl in (("all_10", "10개"), ("unseen_4", "안 본 4개"), ("original_6", "원래 6개")):
                m = r[b][s]
                lines.append(f"| {r['label']} | {bl} | {sl} | {m['v2_auc']:.3f} | {m['new_auc']:.3f} | "
                             f"{m['v2_pos']}→{m['new_pos']} | {m['v2_hits']}→{m['new_hits']} |")
    notes = NOTES.read_text(encoding="utf-8") if NOTES.exists() else ""
    return "\n".join(lines) + "\n\n" + notes_section(notes)


def notes_section(notes: str) -> str:
    """사람 해석(docs/score_options_notes.md)을 그대로 붙인다 — 스크립트를 다시 돌려도 해석은 지워지지 않는다."""
    head = "> 아래 4절은 사람이 쓴 해석이다. 원본은 [score_options_notes.md](score_options_notes.md) — 숫자가 바뀌면 그 파일만 고친다.\n\n"
    body = notes.strip()
    return head + (body if body else "## 4. 사람이 읽은 해석\n\n아직 없음.") + "\n"


# ---------- 검증 대기 출처 승격 시험 (--promotion, 2026-11-29) ----------

PROMO_DOC = ROOT / "docs" / "pending_promotion_2026-11-29.md"
PROMO_SUMMARY = ROOT / "docs" / "data" / "pending_promotion.json"   # remeasure 가 판정 유지 여부를 비교
PROMOTIONS = {   # 키 → (이름, 발굴로 바꿀 신호 조건) — docs/pending_sources_2026-11-29.md 의 승격 후보 + KOPIS 소형 공연
    "r": ("공연:regional = 발굴", "source = 'regional'"),
    "t": ("큐레이션:trackzero = 발굴", "source = 'trackzero'"),
    "k": ("공연:kopis 소형 = 발굴", "source = 'kopis' AND program = 'small'"),
}
PROMO_SETS = {"r": ["r"], "t": ["t"], "k": ["k"], "r+t": ["r", "t"], "r+t+k": ["r", "t", "k"]}
PROMO_LABELS = {k: " + ".join(PROMOTIONS[p][0] for p in parts) for k, parts in PROMO_SETS.items()}
PROMO_RISKS = {"r": "지역 음악창작소·지역 페스티벌 라인업 — 2018~ 기록이라 과거 기준일에도 신호가 있음",
               "t": "많은 팀을 실어 후보군이 커짐(11-27 시험에선 구분력이 흐려짐)",
               "k": "KOPIS 2024-11~ 되짚기라 기준일 10개 중 대부분(2021~2025-07)엔 신호가 거의 없음",
               "r+t": "두 출처 위험을 모두 가짐", "r+t+k": "세 출처 위험을 모두 가짐"}


def promotion_sql(keys: Sequence[str]) -> List[str]:
    return [f"UPDATE signals SET role = 'discovery' WHERE {PROMOTIONS[k][1]}" for k in keys]


def run_promotion(reps: int = REPS) -> dict:
    """검증 대기 출처를 메모리에서만 발굴로 바꿔(가중치는 기본 점수 그대로) 수상·선정 판·페스티벌 판을 기본 점수와 짝 비교."""
    import score_tune as st
    import validation_expand as ve
    cutoffs = ve.CUTOFFS_EARLY + ve.CUTOFFS_ORIGINAL
    fest = festival_rows()
    v2 = dict(ve.V3)   # 이름은 옛 그대로 — 2026-12-01부터 지금 기본 점수(v3)

    def rows_for(board: str, keys: Sequence[str]) -> dict:
        con = board_con(board, False, fest)
        for sql in promotion_sql(keys):
            con.execute(sql)
        return {c: st.features(con, c) for c in cutoffs}

    base = {b: rows_for(b, []) for b in ("award", "festival")}
    base_scores = {b: _scores(base[b], v2, {}, {}) for b in base}
    results = {}
    for name, keys in PROMO_SETS.items():
        res = {"label": PROMO_LABELS[name], "risk": PROMO_RISKS[name], "weights": {}}
        for b in ("award", "festival"):
            new = rows_for(b, keys)
            res[b] = _compare(base[b], new, base_scores[b], _scores(new, v2, {}, {}), reps)
        res["verdict"] = verdict(res)
        results[name] = res
    meta = json.loads((lab_sql.DATA_DIR / "meta.json").read_text(encoding="utf-8"))
    return {"data_end": meta.get("data_end"), "reps": reps, "cutoffs": cutoffs, "results": results,
            "positives": {b: int(sum(int(r["is_hit"]) for rs in base[b].values() for r in rs)) for b in base}}


def render_promotion(out: dict) -> str:
    res, p = out["results"], out["positives"]
    lines = ["# 검증 대기 출처를 '발굴'로 바꾸면 — 확대 검증 (2026-11-29)", "",
             f"> 자동 생성: `scripts/score_options.py --promotion` (테스트 `tests/test_score_options_promotion.py`) · 랩 데이터 기준일 "
             f"{out['data_end']} · 부트스트랩 {out['reps']:,}번. 출처 역할·점수는 **바꾸지 않았다**(메모리 시험) — 승격은 제안만, 결정은 사용자.",
             f"> 정답 행(기준일 10개 합): 수상·선정 판 {p['award']} · 페스티벌 판 {p['festival']}. 가중치는 기본 점수({BASE}) 그대로, 바뀌는 것은 "
             "발굴 신호(후보군·공연 수·공연장 수 등 특징)뿐. 출처별 성적은 [검증 대기 출처 성적표](pending_sources_2026-11-29.md).", "",
             f"## 0. 한 장 표 ({BASE} 대비 AUC 차이 [95% 구간])", "",
             "| 후보 | 수상·선정 판 기준일 10개 | 안 본 기준일 4개 | 상위 50 적중 (10개 합) | 페스티벌 판 10개 | 위험 |",
             "|---|---|---|---|---|---|"]
    lines += [table_row(k, res[k]) for k in PROMO_SETS]
    buckets = defaultdict(list)
    for k in PROMO_SETS:
        buckets[res[k]["verdict"]].append(res[k]["label"])
    lines += ["", "## 1. 쉬운 말 (제안만)", ""]
    lines += [f"- **{VERDICT_TEXT[v]}:** " + (", ".join(buckets[v]) or "없음") for v in ("now", "later", "drop")]
    lines += ["", "규칙은 [점수 후보 종합 비교](score_options_2026-11-29.md)와 같다 — '지금 바꿀 것'은 기준일 10개와 안 본 기준일 4개 "
              "모두 구간이 0 위이고 페스티벌 판이 분명히 나빠지지 않는 것.", "",
              "## 2. 자세한 숫자 (수상·선정 판 · 페스티벌 판, 안 본 기준일 따로)", "",
              "| 후보 | 판 | 범위 | 기준 AUC | 새 AUC | 정답 행 기준→새 | 상위 50 기준→새 |", "|---|---|---|---|---|---|---|"]
    for k in PROMO_SETS:
        r = res[k]
        for b, bl in (("award", "수상·선정"), ("festival", "페스티벌")):
            for s, sl in (("all_10", "10개"), ("unseen_4", "안 본 4개"), ("original_6", "원래 6개")):
                m = r[b][s]
                lines.append(f"| {r['label']} | {bl} | {sl} | {m['v2_auc']:.3f} | {m['new_auc']:.3f} | "
                             f"{m['v2_pos']}→{m['new_pos']} | {m['v2_hits']}→{m['new_hits']} |")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="점수 후보 종합 비교 (메모리 시험)")
    ap.add_argument("--reps", type=int, default=REPS)
    ap.add_argument("--no-write", action="store_true", help="문서·요약을 쓰지 않고 출력만")
    ap.add_argument("--promotion", action="store_true",
                    help="검증 대기 출처(regional·trackzero·KOPIS 소형)를 발굴로 바꾼 시험만 → docs/pending_promotion_2026-11-29.md")
    args = ap.parse_args(argv)
    if args.promotion:
        out = run_promotion(args.reps)
        for k, r in out["results"].items():
            print(f"{table_row(k, r)} {VERDICT_TEXT[r['verdict']]}")
        if not args.no_write:
            PROMO_DOC.write_text(render_promotion(out), encoding="utf-8")
            PROMO_SUMMARY.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float) + "\n", encoding="utf-8")
            print(f"✅ → {PROMO_DOC.relative_to(ROOT)} · {PROMO_SUMMARY.relative_to(ROOT)}")
        return 0
    out = run(args.reps)
    for k, r in out["results"].items():
        print(f"{r['label']}: {r['skipped']}" if r.get("skipped") else f"{table_row(k, r)} {VERDICT_TEXT[r['verdict']]}")
    if not args.no_write:
        DOC.write_text(render(out), encoding="utf-8")
        SUMMARY.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float) + "\n", encoding="utf-8")
        print(f"✅ → {DOC.relative_to(ROOT)} · {SUMMARY.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
