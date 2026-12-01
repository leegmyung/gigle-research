"""예측 명단 고정·채점 — '앞으로 실제로 맞는지' 보는 장치 (docs/predictions/)

- 왜: 과거 기준일 검증(백테스트)은 이미 아는 결과로 고른 점수라 낙관적일 수 있다. 오늘 점수 상위 명단을 날짜와 함께
  고정해 두고, 고정한 '뒤에' 발표된 정답·큰 페스티벌 첫 출연과 맞춰 보면 속일 수 없는 검증이 된다.
- 고정(freeze): 오늘 후보 순위(앱과 같은 SQL docs/lab/sql/candidates.sql, 기본 가중치 — 2026-12-01부터 v3) 상위 100(앞 50 포함)을
  docs/predictions/<날짜>.json(+사람이 읽는 .md)에 쓴다. **한 번 쓰면 덮어쓰지 않는다.** 커밋 해시·데이터 기준일·점수 판·
  가중치·후보 전체 키(무작위 기대치 계산용)를 함께 남긴다. 이미 센 정답이 있는 팀은 후보에서 빠져 있다(앱과 같음).
- 채점(score): 명단마다 고정일 '뒤'에 발표된 센 정답(outcomes.csv counted) 팀, 고정일 뒤 열린 큰 페스티벌(penta_main·gmf·bml)
  본무대에 처음 나온 팀(고정 때 이미 큰 페스티벌에 나왔던 팀 제외)을 센다. 무작위 기대치 = K × (후보 전체 중 적중 팀 수) / 후보 수,
  p값은 초기하분포 꼬리(validation_expand 와 같은 식).
- 결과: docs/predictions/README.md(표, 자동 갱신) · docs/predictions/index.json(앱 '검증 › 앞으로 검증' 화면).

실행: .venv/bin/python scripts/prediction_log.py            # 채점만 (README·index 갱신)
      .venv/bin/python scripts/prediction_log.py --freeze   # 오늘 명단 고정(이미 있으면 그대로) + 채점
매주 월요일 --freeze (daily_run 에 넣을 줄은 제안으로). docs/lab/data 는 읽기만 한다.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "predictions"
LAB_DIR = ROOT / "docs" / "lab" / "data"
KST = timezone(timedelta(hours=9))
TOP_N = 100
KS = (50, 100)
BIG_FESTIVALS = ("penta_main", "gmf", "bml")
from lab_sql import SCORE_VERSION  # noqa: E402  — 점수 판 이름(v3부터 발매 수 포함). 11-29·11-30 명단은 v2로 고정된 그대로 둔다
POOL_LIMIT = "1000000"     # 후보 전체(무작위 기대치용)
SHOW_HITS = 30             # README 에 적는 적중 팀 수 상한(명단마다)

PTS_LABELS = {
    "pts_branch": "갈래 수", "pts_stage": "선정 단계", "pts_outlets": "발굴 매거진", "pts_venues": "공연장 다양성",
    "pts_winner": "수상 팀과 같은 무대", "pts_context": "맥락 매거진", "pts_recent": "최근 활동", "pts_gigs": "공연",
    "pts_peer": "선정 팀과 같은 무대", "pts_dmz": "DMZ 피크닉", "pts_release": "최근 1년 발매",
}


# ---------- 고정 ----------

def reason_line(row: dict) -> str:
    """점수에 가장 많이 보탠 구성 두 개 — '공연장 다양성 2.0 · 수상 팀과 같은 무대 2.0'."""
    labels = {**PTS_LABELS, "pts_release": f"최근 1년 발매 {int(row.get('rel12') or 0)}건"}   # 점수 v3
    parts = sorted(((float(row.get(k) or 0), label) for k, label in labels.items()), key=lambda x: -x[0])
    top = [f"{label} {v:.1f}" for v, label in parts[:2] if v > 0]
    return " · ".join(top) if top else "점수 구성 없음"


def _entry(rank: int, row: dict) -> dict:
    return {"rank": rank, "team_key": row["team_key"], "name": row.get("display_name") or row["team_key"],
            "score": round(float(row["score"]), 3), "reason": reason_line(row),
            "gigs_1y": int(row.get("gigs_1y") or 0), "outlets": int(row.get("outlets") or 0)}


def render_prediction_md(pred: dict) -> str:
    lines = [f"# 예측 명단 {pred['date']} (고정 — 고치지 않음)", "",
             f"- 데이터 기준일 {pred['data_end']} · 점수 판 {pred['score_version']} · 커밋 `{pred['commit']}`",
             f"- 후보 {pred['pool_size']:,}팀 중 상위 {len(pred['top'])}팀 (이미 센 정답이 있는 팀은 후보에서 빠짐)",
             "- 채점은 [README](README.md) — 고정일 뒤에 발표된 정답·큰 페스티벌 첫 출연만 적중으로 센다.", "",
             "| 순위 | 팀 | 점수 | 이유 (점수에 가장 많이 보탠 것) |", "|---|---|---|---|"]
    lines += [f"| {t['rank']} | {t['name']} | {t['score']:.2f} | {t['reason']} |" for t in pred["top"]]
    return "\n".join(lines) + "\n"


def freeze(rows: Sequence[dict], pool: Iterable[str], day: str, meta: dict, out_dir: Path,
           top: int = TOP_N, festival_known: Iterable[str] = ()) -> bool:
    """rows(앱 순서, 위→아래)의 상위 top 을 <day>.json/.md 로 쓴다. 이미 있으면 아무것도 안 하고 False."""
    out_dir = Path(out_dir)
    path = out_dir / f"{day}.json"
    if path.exists():
        return False
    pool = sorted(set(pool))
    kept = [r for r in rows if not r.get("had_outcome")]
    pred = {"date": day, "data_end": meta.get("data_end"), "commit": meta.get("commit"),
            "score_version": meta.get("score_version", SCORE_VERSION), "weights": meta.get("weights", {}),
            "frozen_at": datetime.now(KST).replace(microsecond=0).isoformat(),
            "pool_size": len(pool), "top": [_entry(i, r) for i, r in enumerate(kept[:top], 1)],
            "festival_known": sorted(set(festival_known) & set(pool)), "pool": pool}
    out_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(pred, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / f"{day}.md").write_text(render_prediction_md(pred), encoding="utf-8")
    return True


# ---------- 채점 ----------

def _edition_date(year: str, ed: dict) -> str:
    return str(ed.get("date") or f"{year}-12-31")


def festival_teams_until(festivals: dict, until: Optional[str] = None) -> set:
    """큰 페스티벌 본무대에 나온 팀(until 이 있으면 그날까지 열린 회차만)."""
    out = set()
    for fk in BIG_FESTIVALS:
        for year, ed in (festivals.get(fk, {}).get("editions") or {}).items():
            if until is None or _edition_date(year, ed) <= until:
                out |= {t["team_key"] for t in ed.get("teams", []) if t.get("team_key")}
    return out


def festival_after(festivals: dict, since: str, today: str) -> Dict[str, dict]:
    """since 뒤 ~ today 까지 열린 큰 페스티벌 회차의 출연 팀 → 가장 이른 출연(첫 출연 거르기는 호출하는 쪽)."""
    found = []
    for fk in BIG_FESTIVALS:
        fest = festivals.get(fk, {})
        for year, ed in (fest.get("editions") or {}).items():
            d = _edition_date(year, ed)
            if since < d <= today:
                found += [(d, t["team_key"], fk, fest.get("label", fk)) for t in ed.get("teams", []) if t.get("team_key")]
    out = {}
    for d, key, fk, label in sorted(found):
        out.setdefault(key, {"program": fk, "label": label, "date": d})
    return out


def answers_after(outcomes: Iterable[dict], since: str, today: str) -> Dict[str, dict]:
    """since 뒤 ~ today 까지 발표된 센 정답 팀 → 가장 이른 정답."""
    out = {}
    for o in sorted(outcomes, key=lambda r: str(r.get("announced_date") or "")):
        d = str(o.get("announced_date") or "")
        if str(o.get("counted")).lower() != "true" or not (since < d <= today):
            continue
        out.setdefault(o["team_key"], {"program": o.get("program"), "label": o.get("program_label") or o.get("program"),
                                       "date": d, "grade": o.get("grade")})
    return out


def _table(top_keys: List[str], pool: set, found: Dict[str, dict], ks: Sequence[int]) -> Dict[str, dict]:
    from validation_expand import random_top_k_expected, random_top_k_pvalue
    pool_hits = sum(1 for k in found if k in pool)
    out = {}
    for k in ks:
        kk = min(k, len(top_keys))
        hits = [t for t in top_keys[:k] if t in found]
        out[str(k)] = {"k": kk, "hits": hits, "pool_hits": pool_hits,
                       "expected": random_top_k_expected(len(pool), pool_hits, kk),
                       "p_value": random_top_k_pvalue(len(pool), pool_hits, kk, len(hits)) if pool else 1.0}
    return out


def score_prediction(pred: dict, outcomes: Iterable[dict], festivals: dict, today: str,
                     ks: Sequence[int] = KS) -> dict:
    """고정 명단 하나를 today 기준으로 채점한다."""
    since = pred["date"]
    pool = set(pred.get("pool") or [])
    top_keys = [t["team_key"] for t in pred["top"]]
    ans = answers_after(outcomes, since, today)
    known = set(pred.get("festival_known") or []) | festival_teams_until(festivals, since)
    fest = {k: v for k, v in festival_after(festivals, since, today).items() if k not in known}
    return {"date": since, "data_end": pred.get("data_end"), "commit": pred.get("commit"),
            "score_version": pred.get("score_version"), "pool_size": len(pool),
            "days": (date.fromisoformat(today) - date.fromisoformat(since)).days,
            "answers": _table(top_keys, pool, ans, ks), "festival_first": _table(top_keys, pool, fest, ks),
            "answer_detail": {k: ans[k] for k in top_keys if k in ans},
            "festival_detail": {k: fest[k] for k in top_keys if k in fest}}


# ---------- 보고 ----------

def _cell(t: dict) -> str:
    return f"{len(t['hits'])} (무작위 {t['expected']:.1f})"


def render_readme(scores: Sequence[dict], today: str, names: Optional[Dict[str, str]] = None) -> str:
    names = names or {}
    ordered = sorted(scores, key=lambda x: x["date"], reverse=True)
    lines = ["# 앞으로 검증 — 예측 명단과 고정일 이후 적중", "",
             f"> 자동 생성: `scripts/prediction_log.py` · 채점 기준일 {today}. 손으로 고치지 않는다.", "",
             "## 어떻게 보나", "",
             "- 매주 월요일 그날 점수 상위 100팀(앞 50 포함)을 날짜별 파일로 **고정**한다. 고정한 파일은 다시 쓰지 않는다.",
             "- 그 뒤에 **새로 발표된 정답**(수상·선정, 센 것만)과 **큰 페스티벌(펜타포트·GMF·뷰민라) 본무대 첫 출연**만 적중으로 센다.",
             "- '무작위'는 같은 후보 전체에서 아무렇게나 50·100팀을 골랐을 때 기대되는 적중 수다. 적중이 무작위보다 많을수록 점수가 앞을 맞힌다는 뜻이다.",
             "- 정답은 1년에 몇 번 몰려서 발표되므로(한대음 2월, 헬로루키 가을 등) 처음 몇 달은 0이 정상이다. 최소 6~12개월은 지나야 판단할 수 있다.",
             "- 정답·페스티벌 출연 목록은 매일 수집으로 늘어난다. 고정일 뒤 날짜로 새로 들어온 것만 센다.", "",
             "## 적중 표", "",
             "| 고정일 | 지난 날 | 후보 수 | 정답 적중 상위 50 | 정답 적중 상위 100 | 후보 전체 새 정답 | 페스티벌 첫 출연 상위 50 | 상위 100 | 후보 전체 첫 출연 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in ordered:
        a, f = s["answers"], s["festival_first"]
        lines.append(f"| {s['date']} | {s['days']}일 | {s['pool_size']:,} | {_cell(a['50'])} | {_cell(a['100'])} | {a['100']['pool_hits']} "
                     f"| {_cell(f['50'])} | {_cell(f['100'])} | {f['100']['pool_hits']} |")
    detail = []
    for s in ordered:
        rows = [(k, v, "정답") for k, v in (s.get("answer_detail") or {}).items()]
        rows += [(k, v, "페스티벌 첫 출연") for k, v in (s.get("festival_detail") or {}).items()]
        detail += [f"| {s['date']} | {names.get(k, k)} | {kind} | {v.get('label')} | {v.get('date')} |" for k, v, kind in rows[:SHOW_HITS]]
    lines += ["", "## 적중한 팀", ""]
    lines += (["| 고정일 | 팀 | 종류 | 무엇 | 날짜 |", "|---|---|---|---|---|"] + detail) if detail else ["아직 없다."]
    lines += ["", "## 명단 파일", ""]
    lines += [f"- [{s['date']}]({s['date']}.md) — 커밋 `{s.get('commit')}` · 데이터 기준일 {s.get('data_end')} · 점수 판 {s.get('score_version')}"
              for s in ordered]
    return "\n".join(lines) + "\n"


def build_index(preds: Sequence[dict], scores: Sequence[dict], today: str) -> dict:
    """앱 화면용 — 명단(이름·순위·이유·적중 표시)과 적중 표. 후보 전체 키는 뺀다(크기)."""
    by_date = {s["date"]: s for s in scores}
    lists = []
    for p in sorted(preds, key=lambda x: x["date"], reverse=True):
        s = by_date[p["date"]]
        hit = {**{k: f"정답 · {v.get('label')} ({v.get('date')})" for k, v in s["answer_detail"].items()},
               **{k: f"페스티벌 첫 출연 · {v.get('label')} ({v.get('date')})" for k, v in s["festival_detail"].items()}}
        lists.append({"date": p["date"], "data_end": p.get("data_end"), "commit": p.get("commit"),
                      "score_version": p.get("score_version"), "pool_size": s["pool_size"], "days": s["days"],
                      "answers": s["answers"], "festival_first": s["festival_first"],
                      "top": [{**t, "hit": hit.get(t["team_key"], "")} for t in p["top"]]})
    return {"scored_at": today, "lists": lists}


# ---------- 실행 ----------

def load_predictions(out_dir: Path = OUT_DIR) -> List[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(out_dir).glob("????-??-??.json"))]


def _git_commit() -> str:
    """커밋 해시. 작업 트리에 커밋 안 된 변경이 있으면 끝에 -dirty."""
    try:
        return subprocess.run(["git", "describe", "--always", "--dirty"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _festivals() -> dict:
    return json.loads((LAB_DIR / "festival_profiles.json").read_text(encoding="utf-8")).get("festivals", {})


def do_freeze(day: str) -> bool:
    import lab_sql
    meta = json.loads((LAB_DIR / "meta.json").read_text(encoding="utf-8"))
    con = lab_sql.connect()
    rows = lab_sql.query(con, "candidates.sql", as_of=f"'{meta['data_end']}'", limit=POOL_LIMIT)
    weights = {k: v for k, v in lab_sql.DEFAULTS.items() if k.startswith("w_") or k in ("outlet_cap", "venue_years")}
    info = {"data_end": meta["data_end"], "commit": _git_commit(), "score_version": SCORE_VERSION, "weights": weights}
    return freeze(rows, [r["team_key"] for r in rows], day, info, OUT_DIR, festival_known=festival_teams_until(_festivals()))


def do_score(today: str) -> List[dict]:
    preds = load_predictions()
    with open(LAB_DIR / "outcomes.csv", encoding="utf-8", newline="") as fh:
        outcomes = list(csv.DictReader(fh))
    festivals = _festivals()
    scores = [score_prediction(p, outcomes, festivals, today) for p in preds]
    names = {t["team_key"]: t["name"] for p in preds for t in p["top"]}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "README.md").write_text(render_readme(scores, today, names), encoding="utf-8")
    (OUT_DIR / "index.json").write_text(json.dumps(build_index(preds, scores, today), ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    return scores


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="예측 명단 고정·채점 (docs/predictions/)")
    ap.add_argument("--freeze", action="store_true", help="오늘 명단 고정(이미 있으면 그대로 둠)")
    ap.add_argument("--date", help="고정일·채점일 YYYY-MM-DD (기본: 오늘, KST)")
    args = ap.parse_args(argv)
    today = args.date or f"{datetime.now(KST):%Y-%m-%d}"
    try:
        date.fromisoformat(today)
    except ValueError:
        print("❌ --date 는 YYYY-MM-DD 형식", file=sys.stderr)
        return 2
    if args.freeze:
        try:
            wrote = do_freeze(today)
        except (OSError, ImportError, KeyError, ValueError) as e:
            print(f"❌ 명단 고정 실패 (랩 데이터·duckdb 확인): {e}", file=sys.stderr)
            return 1
        print(f"✅ {today} 명단 고정" if wrote else f"ℹ️ {today} 명단은 이미 있어 그대로 둠")
    scores = do_score(today)
    for s in scores:
        a = s["answers"]["100"]
        print(f"  {s['date']}: {s['days']}일 · 정답 적중 상위 100 {len(a['hits'])} (무작위 {a['expected']:.1f})")
    print(f"✅ 채점 {len(scores)}개 명단 → docs/predictions/README.md · index.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
