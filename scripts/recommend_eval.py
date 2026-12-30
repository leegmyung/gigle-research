"""취향 추천 1차 평가 — ALS·item2vec 과 기준선(인기순·같은 장르·같은 공연장 겹침)을 같은 시험으로 비교
(해설은 docs/recommend_eval_2026-12-30.md — 이 스크립트는 결과 표만 찍고, --out 을 주면 그 파일에 표를 쓴다)

    .venv/bin/python scripts/recommend_eval.py                      # 컷오프 2026-07-01, 화면에 표
    .venv/bin/python scripts/recommend_eval.py --cutoff 2026-06-01 --out /tmp/x.md

시험 (미래 정보가 새지 않게, 학습은 컷오프 전 맥락만 — taste_als.select)
1. 새로 같이 선 팀 쌍 Recall@20: 컷오프 뒤 이벤트에서 '처음' 같은 무대에 선 쌍(학습 기간에 같이 선 적 없음, 두 팀 다 학습에 있음).
   팀마다 이미 같이 선 팀을 빼고 상위 20을 뽑아, 새 상대 중 몇이나 들어왔나 (분모 = min(새 상대 수, 20)).
   출연 팀이 MAX_EVENT_TEAMS 넘는 이벤트(페스티벌형 공연)는 쌍이 너무 많아 시험에서 뺀다.
2. 페스티벌 라인업 반쪽 맞히기 MAP@10: 컷오프 뒤 페스티벌 회차의 (학습에 있는) 국내 팀을 고정 시드로 반으로 나눠,
   앞 반쪽으로 나머지 반쪽을 맞힌다(앞 반쪽 팀들과의 점수 평균으로 줄 세움).
기록 3건 미만(학습 맥락 수) 팀은 따로 센다.

미래가 샐 수 있는 곳: 소속사(teams.csv agency)는 날짜가 없어 학습에서 뺐다. '같은 장르' 기준선의 장르(teams.csv primary_genre)는
지금 기록이라 기준선이 조금 유리할 수 있다(장르 짐작에 같은 무대가 쓰임).
"""
from __future__ import annotations

import argparse
import csv
import random
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import numpy as np

import taste_als as ta

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
CUTOFF = "2026-07-01"
K_PAIRS, K_FEST = 20, 10
FEW_RECORDS = 3
MAX_EVENT_TEAMS = 12
MIN_FEST_TEAMS = 6
SEED = 7
HYBRID_WEIGHT = 1.0     # 검증 기간(2026-04-01 컷오프)에서 새 쌍 Recall 이 가장 높던 값
ITEM2VEC_DIM = 32       # 검증 기간에서 32·64·128 중 가장 나았던 값


# ---------- 시험 문제 ----------

def co_stage(events: list) -> dict:
    partners: dict = defaultdict(set)
    for e in events:
        for a in e["teams"]:
            partners[a].update(t for t in e["teams"] if t != a)
    return partners


def new_pair_targets(train_events: list, test_events: list, known: set) -> dict:
    """학습 뒤 처음 같은 무대에 선 쌍 → {팀: {새 상대}} (두 팀 모두 학습에 있는 경우만)."""
    before = co_stage(train_events)
    out: dict = defaultdict(set)
    for e in test_events:
        teams = [t for t in e["teams"] if t in known]
        if len(e["teams"]) > MAX_EVENT_TEAMS:
            continue
        for a in teams:
            out[a].update(b for b in teams if b != a and b not in before.get(a, set()))
    return {a: s for a, s in out.items() if s}


def festival_halves(fests: list, known: set, seed: int = SEED, min_size: int = MIN_FEST_TEAMS) -> list:
    out = []
    for f in fests:
        teams = sorted(t for t in dict.fromkeys(f["teams"]) if t in known)
        if len(teams) < min_size:
            continue
        random.Random(f"{seed}:{f.get('id', '')}").shuffle(teams)
        half = len(teams) // 2
        out.append((teams[:half], teams[half:]))
    return out


# ---------- 지표 ----------

def rank(scores: np.ndarray, exclude: set, k: int) -> list:
    s = np.asarray(scores, dtype=np.float64).copy()
    if exclude:
        s[list(exclude)] = -np.inf
    k = min(k, int(np.isfinite(s).sum()))
    if k <= 0:
        return []
    top = np.argpartition(-s, k - 1)[:k]
    return [int(i) for i in top[np.argsort(-s[top], kind="stable")]]


def recall_at_k(ranked: list, relevant: set, k: int) -> float:
    if not relevant:
        return 0.0
    return len(set(ranked[:k]) & relevant) / min(len(relevant), k)


def ap_at_k(ranked: list, relevant: set, k: int) -> float:
    hits, total = 0, 0.0
    for i, item in enumerate(ranked[:k], start=1):
        if item in relevant:
            hits += 1
            total += hits / i
    return total / min(len(relevant), k) if relevant else 0.0


# ---------- 점수 매기는 방법 ----------

class VectorScorer:
    """팀 벡터(길이 1) — 질문 팀들과의 코사인 평균."""

    def __init__(self, vec: np.ndarray):
        norm = np.linalg.norm(vec, axis=1, keepdims=True)
        self.vec = np.divide(vec, norm, out=np.zeros_like(vec, dtype=np.float64), where=norm > 0)

    def scores(self, query: list) -> np.ndarray:
        with np.errstate(all="ignore"):          # macOS Accelerate 헛경고
            return (self.vec @ self.vec[query].T).mean(axis=1)


class PopularityScorer:
    """인기순: 학습 맥락 수가 많은 팀부터 (질문과 무관)."""

    def __init__(self, counts: np.ndarray):
        self.counts = np.asarray(counts, dtype=np.float64)

    def scores(self, query: list) -> np.ndarray:
        return self.counts


def _tiebreak(counts: np.ndarray) -> np.ndarray:
    c = np.asarray(counts, dtype=np.float64)
    return c / (c.max() + 1.0) if len(c) else c


class GenreScorer:
    """같은 장르: 질문 팀들의 장르와 같은 팀을 먼저, 그 안에서 인기순."""

    def __init__(self, genres: list, counts: np.ndarray):
        self.genres = np.array([g or "" for g in genres], dtype=object)
        self.tie = _tiebreak(counts)

    def scores(self, query: list) -> np.ndarray:
        wanted = {self.genres[q] for q in query if self.genres[q]}
        same = np.isin(self.genres, list(wanted)) & (self.genres != "")
        return same.astype(np.float64) + self.tie


class VenueScorer:
    """같은 공연장 겹침: 질문 팀들이 선 공연장에 함께 선 공연장 수(겹칠수록 위), 같으면 인기순."""

    def __init__(self, venues: list, counts: np.ndarray):
        self.venues = venues
        self.tie = _tiebreak(counts)
        by_venue: dict = defaultdict(list)
        for i, vs in enumerate(venues):
            for v in vs:
                by_venue[v].append(i)
        self.by_venue = {v: np.array(ix) for v, ix in by_venue.items()}

    def scores(self, query: list) -> np.ndarray:
        s = self.tie.copy()
        for q in query:
            for v in self.venues[q]:
                s[self.by_venue[v]] += 1.0
        return s


class HybridScorer:
    """두 점수 섞기: 앞 점수 + weight × (뒤 점수 / 뒤 점수 최댓값). 예: ALS 코사인 + 같은 공연장 겹침."""

    def __init__(self, first, second, weight: float = 1.0):
        self.first, self.second, self.weight = first, second, weight

    def scores(self, query: list) -> np.ndarray:
        extra = self.second.scores(query)
        top = float(np.max(extra)) if len(extra) else 0.0
        return self.first.scores(query) + self.weight * (extra / top if top > 0 else extra)


def evaluate_pairs(scorer, targets: dict, index: dict, known_partners: dict, counts: np.ndarray, k: int = K_PAIRS) -> dict:
    groups: dict = {"all": [], "few": [], "many": []}
    for team, partners in targets.items():
        qi = index[team]
        exclude = {qi} | {index[p] for p in known_partners.get(team, ()) if p in index}
        r = recall_at_k(rank(scorer.scores([qi]), exclude, k), {index[p] for p in partners}, k)
        groups["all"].append(r)
        groups["few" if counts[qi] < FEW_RECORDS else "many"].append(r)
    return {g: {"recall": round(float(np.mean(v)), 4) if v else 0.0, "n": len(v)} for g, v in groups.items()}


def evaluate_festival(scorer, halves: list, index: dict, k: int = K_FEST) -> dict:
    aps = []
    for query, hidden in halves:
        q = [index[t] for t in query]
        aps.append(ap_at_k(rank(scorer.scores(q), set(q), k), {index[t] for t in hidden}, k))
    return {"map": round(float(np.mean(aps)), 4) if aps else 0.0, "n": len(aps)}


# ---------- 실행 ----------

def _teams_csv() -> dict:
    with open(ta.TEAMS, encoding="utf-8", newline="") as f:
        return {r["team_key"]: r for r in csv.DictReader(f)}


def run(cutoff: str, until: str) -> dict:
    all_ctx = ta.load_all_contexts()
    train = ta.select(all_ctx, cutoff=cutoff)
    teams, index, m = ta.build_matrix(train)
    counts = np.asarray(m.sum(axis=1)).ravel()
    known = set(teams)
    train_events = [c for c in train if c["kind"] == "event"]
    test_events = [c for c in ta.select(all_ctx, max_size=10 ** 6)
                   if c["kind"] == "event" and cutoff <= c["date"] <= until]
    test_fests = [c for c in all_ctx if c["kind"] == "festival" and c["date"] >= cutoff]
    targets = new_pair_targets(train_events, test_events, known)
    halves = festival_halves(test_fests, known)
    partners = co_stage(train_events)
    info = _teams_csv()
    venues = [set() for _ in teams]
    for e in train_events:
        for t in e["teams"]:
            if e.get("venue"):
                venues[index[t]].add(e["venue"])
    timings, scorers = {}, {}
    t0 = time.time()
    scorers["ALS (implicit, bm25)"] = VectorScorer(ta.fit_als(m))
    timings["ALS (implicit, bm25)"] = time.time() - t0
    t0 = time.time()
    scorers["item2vec (gensim)"] = VectorScorer(ta.fit_item2vec(train, index, dim=ITEM2VEC_DIM, workers=2))
    timings["item2vec (gensim)"] = time.time() - t0
    scorers["기준선: 인기순"] = PopularityScorer(counts)
    scorers["기준선: 같은 장르"] = GenreScorer([info.get(t, {}).get("primary_genre", "") for t in teams], counts)
    scorers["기준선: 같은 공연장 겹침"] = VenueScorer(venues, counts)
    scorers[f"ALS + 같은 공연장 겹침 (w={HYBRID_WEIGHT})"] = HybridScorer(scorers["ALS (implicit, bm25)"],
                                                                     scorers["기준선: 같은 공연장 겹침"], HYBRID_WEIGHT)
    results = {name: {"pairs": evaluate_pairs(s, targets, index, partners, counts),
                      "festival": evaluate_festival(s, halves, index)} for name, s in scorers.items()}
    return {"cutoff": cutoff, "until": until, "train_contexts": ta.kind_counts(train), "train_teams": len(teams),
            "few_teams": int((counts < FEW_RECORDS).sum()), "test_events": len(test_events),
            "target_teams": len(targets), "target_pairs": sum(len(v) for v in targets.values()) // 2,
            "festival_halves": len(halves), "festival_ids": [f["id"] for f in test_fests],
            "results": results, "fit_seconds": {k: round(v, 1) for k, v in timings.items()}}


def render(r: dict) -> str:
    rows = []
    for name, v in r["results"].items():
        p, f = v["pairs"], v["festival"]
        rows.append(f"| {name} | **{p['all']['recall']:.3f}** | {p['many']['recall']:.3f} | {p['few']['recall']:.3f} | **{f['map']:.3f}** |")
    any_ = next(iter(r["results"].values()))
    return "\n".join([
        "## 결과",
        "",
        f"- 학습: {r['cutoff']} 전 맥락 {sum(r['train_contexts'].values()):,}개 {r['train_contexts']}, 팀 {r['train_teams']:,}"
        f" (그중 기록 {FEW_RECORDS}건 미만 {r['few_teams']:,})",
        f"- 시험 1: {r['cutoff']}~{r['until']} 이벤트 {r['test_events']:,}개에서 처음 같이 선 쌍 {r['target_pairs']:,}쌍,"
        f" 질문 팀 {r['target_teams']:,} (기록 {FEW_RECORDS}건 이상 {any_['pairs']['many']['n']:,} · 미만 {any_['pairs']['few']['n']:,})",
        f"- 시험 2: 컷오프 뒤 페스티벌 회차 {len(r['festival_ids'])}개 중 학습에 있는 국내 팀 {MIN_FEST_TEAMS}팀 이상인 {r['festival_halves']}회",
        f"- 학습 시간(초): {r['fit_seconds']}",
        "",
        f"| 방법 | 새 쌍 Recall@{K_PAIRS} (전체) | 기록 {FEW_RECORDS}건 이상 | 기록 {FEW_RECORDS}건 미만 | 페스티벌 반쪽 MAP@{K_FEST} |",
        "|---|---:|---:|---:|---:|",
        *rows,
        "",
    ])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cutoff", default=CUTOFF)
    ap.add_argument("--until", default=datetime.now(KST).date().isoformat())
    ap.add_argument("--out", type=Path, default=None, help="결과 표를 쓸 파일 (없으면 화면에만)")
    args = ap.parse_args()
    r = run(args.cutoff, args.until)
    text = render(r)
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"→ {args.out}")


if __name__ == "__main__":
    main()
