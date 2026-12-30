"""취향 추천 1차 — '비슷한 팀' (implicit ALS) → docs/data/similar/<팀 키 sha1 앞 2글자>.json

    .venv/bin/python scripts/taste_als.py                # 전체 자료로 학습, 팀마다 이웃 30
    .venv/bin/python scripts/taste_als.py --neighbors 50

행렬 = 팀 × 맥락 (같이 나온 묶음 하나가 맥락 하나, 값은 1)
- 이벤트 출연: docs/data/events.parquet 의 한 이벤트 출연진 (페스티벌 원본만으로 된 이벤트는 아래 페스티벌과 겹쳐 뺌)
- 페스티벌 라인업: config/festival_lineups.json 의 페스티벌·연도 한 회 (국내 팀만)
- 매체 기사: data/raw/raw_press_*.csv 의 기사·글 하나에 함께 나온 팀 (공연장 라인업 공지는 이벤트 쪽에 이미 있어 뺌)
- 같은 레이블: data/raw/raw_kr_release_*.csv 의 label_text (팀이 그 레이블로 처음 낸 날을 함께 둠)
- 같은 소속사: docs/lab/data/teams.csv 의 agency (날짜가 없는 지금 기록 → 평가에서는 뺌, recommend_eval.py)
팀이 2팀 미만인 맥락과 MAX_CONTEXT_TEAMS 팀이 넘는 맥락(큰 유통사 등)은 뺀다.

가중치: implicit 의 bm25_weight(K1=1.2, B=0.75 — 검증 기간에서 예제 값 K1=100 보다 나음). 맥락이 클수록(많은 팀이 같이 나올수록)
한 팀에게 주는 무게가 줄고, 흔한 팀이 모두와 비슷해지는 것을 누른다.
모델: implicit AlternatingLeastSquares(factors 64, regularization 0.01, iterations 20), 맥락을 '사용자', 팀을 '아이템'으로 본다.
이웃: 팀 벡터(길이 1로 맞춤)끼리 코사인 유사도 상위 N. 이웃 파일의 팀과 이웃은 랩 팀 표(teams.csv)에 있는 팀만
(출연진을 잘못 읽은 글자·공연장 계정을 뺌), 맥락이 MIN_TEAM_CONTEXTS 건 이상인 팀만.

나눠 저장: 앱이 필요한 팀 조각만 읽도록 팀 키의 sha1 16진수 앞 2글자(00~ff, 최대 256개) 파일에 나눈다.
  docs/data/similar/3f.json = {"팀 키": [["이웃 키", 0.873], …], …},  docs/data/similar/index.json = 모델·날짜·나누기 규칙
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # implicit 권장: BLAS 스레드는 1개 (사용자 웹서핑에 지장 없게도)
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np  # noqa: E402
from scipy.sparse import csr_matrix  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
EVENTS = ROOT / "docs" / "data" / "events.parquet"
FESTIVALS = ROOT / "config" / "festival_lineups.json"
TEAMS = ROOT / "docs" / "lab" / "data" / "teams.csv"
OUT_DIR = ROOT / "docs" / "data" / "similar"
KST = timezone(timedelta(hours=9))

MAX_CONTEXT_TEAMS = 300
MIN_CONTEXT_TEAMS = 2
N_NEIGHBORS = 30
MIN_TEAM_CONTEXTS = 2       # 이웃 파일에 올릴 팀의 최소 맥락 수 (1건뿐인 팀은 벡터가 그 한 묶음에 휘둘림)
# 값은 검증 기간(2026-04-01 컷오프, 4~6월 시험)에서 고름: factors 32·64·128 × reg 0.01·0.05·0.2 × bm25 (100, 0.8)·(1.2, 0.75)
FACTORS, REGULARIZATION, ITERATIONS, SEED, THREADS = 64, 0.01, 20, 42, 2
BM25_K1, BM25_B = 1.2, 0.75
ITEM2VEC_MAX_WINDOW = 20  # 창이 너무 크면(큰 맥락 수백 팀) gensim 계산이 넘침
SCORE_DIGITS = 3
CHUNK = 1024


# ---------- 1. 맥락 모으기 ----------

def _teams(keys) -> list:
    return list(dict.fromkeys(k for k in keys if k and not str(k).startswith("@")))


def event_contexts(rows) -> list:
    out = []
    for r in rows:
        if list(r.get("sources") or []) == ["festival"]:
            continue
        out.append({"id": f"ev:{r['event_id']}", "kind": "event", "date": str(r["date"])[:10],
                    "teams": _teams(r.get("lineup") or []), "venue": r.get("venue_key") or ""})
    return out


def festival_contexts(data: dict, key_of: Callable) -> list:
    out = []
    for fkey, fest in (data.get("festivals") or {}).items():
        for year, ed in (fest.get("editions") or {}).items():
            teams = _teams(key_of(a["name"]) for a in ed.get("acts") or [] if a.get("korean") and a.get("name"))
            days = sorted(d for d in ed.get("days") or [] if d)
            out.append({"id": f"fest:{fkey}:{year}", "kind": "festival", "date": days[0] if days else f"{year}-01-01",
                        "teams": teams})
    return out


def _press_team(r: dict, key_of: Callable, by_handle: dict) -> str:
    handle = (r.get("artist_handle") or "").strip().lstrip("@").lower()
    if handle and by_handle.get(handle):
        return by_handle[handle]
    name = (r.get("artist_text") or "").strip()
    return key_of(name) if name else ""


def article_contexts(rows, key_of: Callable, by_handle: dict) -> list:
    groups: dict = {}
    for r in rows:
        url = (r.get("url") or "").strip()
        if not url or r.get("pick_label") == "venue_lineup":
            continue
        g = groups.setdefault(url, {"id": f"art:{url}", "kind": "article", "date": (r.get("published_at") or "")[:10] or None,
                                    "teams": []})
        team = _press_team(r, key_of, by_handle)
        if team and team not in g["teams"] and not team.startswith("@"):
            g["teams"].append(team)
    return list(groups.values())


def label_contexts(rows, key_of: Callable) -> list:
    groups: dict = {}
    for r in rows:
        label = " ".join((r.get("label_text") or "").lower().split())
        name, day = (r.get("artist_text") or "").strip(), (r.get("released_at") or "")[:10]
        if not label or not name or not day:
            continue
        team = key_of(name)
        dates = groups.setdefault(label, {})
        if team and (team not in dates or day < dates[team]):
            dates[team] = day
    return [{"id": f"label:{label}", "kind": "label", "date": min(dates.values()), "teams": list(dates),
             "member_dates": dates} for label, dates in groups.items()]


def agency_contexts(rows) -> list:
    groups: dict = {}
    for r in rows:
        agency = (r.get("agency") or "").strip()
        if agency and r.get("team_key"):
            groups.setdefault(agency, []).append(r["team_key"])
    return [{"id": f"agency:{a}", "kind": "agency", "date": None, "teams": _teams(t)} for a, t in groups.items()]


def select(contexts: list, cutoff: Optional[str] = None, max_size: int = MAX_CONTEXT_TEAMS) -> list:
    """학습에 쓸 맥락. cutoff(YYYY-MM-DD)를 주면 그 날 전 것만 — 날짜 없는 맥락은 빼고, 레이블은 그 전에 낸 팀만 남긴다."""
    out = []
    for c in contexts:
        teams = list(c["teams"])
        if cutoff:
            if not c.get("date") or c["date"] >= cutoff:
                continue
            if c.get("member_dates"):
                teams = [t for t in teams if c["member_dates"].get(t, "9999") < cutoff]
        teams = _teams(teams)
        if MIN_CONTEXT_TEAMS <= len(teams) <= max_size:
            out.append({**c, "teams": teams})
    return out


# ---------- 2. 행렬·모델 ----------

def build_matrix(contexts: list) -> tuple:
    """→ (팀 목록, {팀: 줄 번호}, 팀 × 맥락 0/1 희소 행렬)."""
    teams = sorted({t for c in contexts for t in c["teams"]})
    index = {t: i for i, t in enumerate(teams)}
    rows, cols = [], []
    for j, c in enumerate(contexts):
        for t in dict.fromkeys(c["teams"]):
            rows.append(index[t])
            cols.append(j)
    m = csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, cols)), shape=(len(teams), len(contexts)))
    return teams, index, m


def _unit(vec: np.ndarray) -> np.ndarray:
    """줄마다 길이 1로. NaN·무한대가 섞인 줄(학습이 터진 팀)은 0 — 이웃도 후보도 아님."""
    vec = np.where(np.isfinite(vec).all(axis=1, keepdims=True), vec, 0).astype(vec.dtype)
    norm = np.linalg.norm(vec, axis=1, keepdims=True)
    return np.divide(vec, norm, out=np.zeros_like(vec), where=norm > 0)


def fit_als(matrix, factors: int = FACTORS, iterations: int = ITERATIONS, regularization: float = REGULARIZATION,
            seed: int = SEED, threads: int = THREADS) -> np.ndarray:
    """팀 × 맥락 행렬 → 팀 벡터(길이 1). bm25 가중 뒤 맥락을 '사용자'로 ALS."""
    from implicit.als import AlternatingLeastSquares
    from implicit.nearest_neighbours import bm25_weight
    weighted = bm25_weight(matrix, K1=BM25_K1, B=BM25_B).tocsr()
    model = AlternatingLeastSquares(factors=factors, regularization=regularization, iterations=iterations,
                                    random_state=seed, num_threads=threads)
    model.fit(weighted.T.tocsr().astype(np.float32), show_progress=False)
    factors_ = model.item_factors
    factors_ = factors_.to_numpy() if hasattr(factors_, "to_numpy") else np.asarray(factors_)
    return _unit(factors_.astype(np.float32))


def fit_item2vec(contexts: list, index: dict, dim: int = FACTORS, epochs: int = 15, seed: int = SEED,
                 workers: int = 1) -> np.ndarray:
    """gensim Word2Vec(skip-gram)으로 맥락 하나를 '문장', 팀을 '낱말'로 학습 (item2vec). 창은 맥락 전체(최대 ITEM2VEC_MAX_WINDOW)."""
    from gensim.models import Word2Vec
    rng = random.Random(seed)
    sentences = []
    for c in contexts:
        s = [t for t in c["teams"] if t in index]
        rng.shuffle(s)
        if len(s) >= MIN_CONTEXT_TEAMS:
            sentences.append(s)
    window = min(max((len(s) for s in sentences), default=2), ITEM2VEC_MAX_WINDOW)
    model = Word2Vec(sentences, vector_size=dim, window=window, min_count=1, sg=1, negative=10, sample=0,
                     epochs=epochs, seed=seed, workers=workers)
    vec = np.zeros((len(index), dim), dtype=np.float32)
    for t, i in index.items():
        if t in model.wv:
            vec[i] = model.wv[t]
    return _unit(vec)


def top_neighbors(vec: np.ndarray, teams: list, n: int = N_NEIGHBORS, rows: Optional[list] = None,
                  allowed: Optional[set] = None) -> dict:
    """팀(rows, 기본 전체)마다 코사인 상위 n 이웃 → {팀: [(이웃, 점수), …]}. 벡터가 0인 팀과
    allowed(주면) 밖의 팀은 이웃도 후보도 아님 — 출연진을 잘못 읽은 글자·공연장 계정이 끼지 않게."""
    alive = np.linalg.norm(vec, axis=1) > 0
    if allowed is not None:
        alive &= np.array([t in allowed for t in teams], dtype=bool)
    rows = [i for i in (rows if rows is not None else range(len(teams))) if alive[i]]
    out: dict = {}
    k = min(n, max(int(alive.sum()) - 1, 0))
    if k <= 0:
        return out
    for start in range(0, len(rows), CHUNK):
        chunk = rows[start:start + CHUNK]
        with np.errstate(all="ignore"):          # macOS Accelerate 가 정상 값에도 내는 헛경고
            sims = vec[chunk] @ vec.T
        sims[:, ~alive] = -np.inf
        sims[np.arange(len(chunk)), chunk] = -np.inf
        top = np.argpartition(-sims, k - 1, axis=1)[:, :k]
        for r, i in enumerate(chunk):
            order = top[r][np.argsort(-sims[r, top[r]])]
            out[teams[i]] = [(teams[j], float(sims[r, j])) for j in order if np.isfinite(sims[r, j])]
    return out


# ---------- 3. 나눠 저장 ----------

def shard_of(key: str) -> str:
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:2]


def write_shards(neighbors: dict, out_dir: Path, meta: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    shards: dict = {}
    for key in sorted(neighbors):
        shards.setdefault(shard_of(key), {})[key] = [[k, round(s, SCORE_DIGITS)] for k, s in neighbors[key]]
    for name, data in shards.items():
        (out_dir / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                                              encoding="utf-8")
    for old in out_dir.glob("*.json"):
        if old.stem not in shards and old.name != "index.json":
            old.unlink()
    info = {**meta, "teams": len(neighbors), "shards": len(shards),
            "shard_rule": "팀 키(UTF-8)의 sha1 16진수 앞 2글자 → <2글자>.json"}
    (out_dir / "index.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------- 읽기·실행 ----------

def _csv_rows(pattern: str) -> list:
    rows: list = []
    for path in sorted(glob.glob(pattern)):
        with open(path, encoding="utf-8", newline="") as f:
            rows.extend(csv.DictReader(f))
    return rows


def load_event_rows(path: Path = EVENTS) -> list:
    import duckdb
    con = duckdb.connect()
    cur = con.execute(f"SELECT event_id, CAST(date AS VARCHAR) AS date, lineup, sources, venue_key FROM '{path}'")
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def load_all_contexts(raw_dir: Path = RAW_DIR) -> list:
    """학습 재료 맥락 전부 (날짜 자르기 전). 팀 키는 artist_xref 연결표 규칙."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from artist_xref import canonical_key, load_xref
    index = load_xref(raw_dir / "state" / "artist_xref.json")

    def key_of(name):
        return canonical_key(name, index)

    fest = json.loads(FESTIVALS.read_text(encoding="utf-8"))
    teams = _csv_rows(str(TEAMS))
    return (event_contexts(load_event_rows())
            + festival_contexts(fest, key_of)
            + article_contexts(_csv_rows(str(raw_dir / "raw_press_*.csv")), key_of, index.get("by_handle") or {})
            + label_contexts(_csv_rows(str(raw_dir / "raw_kr_release_*.csv")), key_of)
            + agency_contexts(teams))


def kind_counts(contexts: list) -> dict:
    out: dict = {}
    for c in contexts:
        out[c["kind"]] = out.get(c["kind"], 0) + 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--neighbors", type=int, default=N_NEIGHBORS)
    ap.add_argument("--min-contexts", type=int, default=MIN_TEAM_CONTEXTS)
    args = ap.parse_args()
    contexts = select(load_all_contexts())
    teams, index, m = build_matrix(contexts)
    vec = fit_als(m)
    counts = np.asarray(m.sum(axis=1)).ravel()
    rows = [i for i in range(len(teams)) if counts[i] >= args.min_contexts]
    allowed = {r["team_key"] for r in _csv_rows(str(TEAMS))} or None   # 랩 팀 표에 있는 팀만 (없으면 제한 없음)
    neighbors = top_neighbors(vec, teams, args.neighbors, rows, allowed)
    meta = {"model": "implicit ALS (bm25)", "as_of": datetime.now(KST).date().isoformat(), "factors": FACTORS,
            "iterations": ITERATIONS, "regularization": REGULARIZATION, "neighbors": args.neighbors,
            "min_team_contexts": args.min_contexts, "contexts": kind_counts(contexts), "matrix_teams": len(teams)}
    write_shards(neighbors, OUT_DIR, meta)
    print(f"비슷한 팀: 맥락 {len(contexts):,} {kind_counts(contexts)} · 행렬 팀 {len(teams):,} · "
          f"이웃 파일 팀 {len(neighbors):,}(맥락 {args.min_contexts}건 이상) → {OUT_DIR.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
