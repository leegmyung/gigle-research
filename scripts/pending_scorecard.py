"""검증 대기(pending) 출처 성적표 한 장 → docs/pending_sources_<날짜>.md

    .venv/bin/python scripts/pending_scorecard.py

docs/lab/sql/source_scorecard.sql 과 같은 방법(기준일·관찰 기간은 scripts/source_review.py 와 같음)으로,
검증 대기 출처마다 '나중에 정답 받은 팀을 얼마나 먼저·정확하게 짚었나'를 한 표로 본다.
KOPIS 는 공연 규모(gig_scale → 신호 program 칸)로 소형·대형·크기 모름을 따로 센다.
점수·출처 역할은 바꾸지 않는다 — 승격·내림은 제안만 (사용자 결정).
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_review as sr  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SQL = ROOT / "docs" / "lab" / "sql" / "source_scorecard.sql"
SRC_EXPR = "branch || ':' || CASE WHEN branch = '선정·지원' THEN program ELSE source END"
KOPIS_SPLIT = ("CASE WHEN branch = '공연' AND source = 'kopis' THEN '공연:kopis(' || "
               "CASE program WHEN 'small' THEN '소형' WHEN 'big' THEN '대형' ELSE '크기 모름' END || ')' "
               f"ELSE {SRC_EXPR} END")
PENDING = ("공연:kopis", "공연:regional", "공연:indiego", "공연:instagram", "발매:bugs", "발매:muzeplatform",
           "선정·지원:hello_rookie_applicant", "큐레이션:hiphople", "큐레이션:trackzero")
KOPIS_PARTS = ("공연:kopis(소형)", "공연:kopis(대형)", "공연:kopis(크기 모름)")
PROMOTE_LIFT = 1.5         # 배수 1.5 이상이고
PROMOTE_FIRST = 3          #   수상 팀을 가장 먼저 잡은 게 3팀 이상이면 → 발굴 승격 후보
CONTEXT_LIFT = 1.0         # 배수 1 미만이고 이 출처만 잡은 팀이 없으면 → 점수엔 안 씀(맥락·제외 쪽)
VERDICTS = {"promote": "발굴로 승격 후보", "hold": "더 지켜봄", "context": "점수엔 안 씀(맥락·제외 쪽)",
            "small": "표본 부족", "none": "기록 없음"}


def read_scorecard_sql() -> str:
    return SQL.read_text(encoding="utf-8")


def split_kopis_sql(sql: str) -> str:
    anchor = f"{SRC_EXPR} AS src"
    if anchor not in sql:
        raise ValueError("source_scorecard.sql 의 출처 칸 식이 바뀜 — split_kopis_sql 을 맞춰 주세요")
    return sql.replace(anchor, f"{KOPIS_SPLIT} AS src", 1)


def _empty(src: str) -> dict:
    return {"src": src, "role": "pending", "since_date": None, "signal_rows": 0, "teams": 0, "hits": 0, "rate": None,
            "lift": None, "base_rate": None, "winners_seen": 0, "first_to_see": 0, "only_source": 0,
            "median_lead_months": None}


def pick(rows: Iterable[dict], split_rows: Iterable[dict]) -> List[dict]:
    """성적표 줄 중 대상 출처만 (정한 순서, KOPIS 바로 아래에 규모별 줄 — 있는 것만). 줄이 없는 출처는 '기록 없음'."""
    by = {r["src"]: r for r in rows}
    parts = {r["src"]: r for r in split_rows if r["src"] in KOPIS_PARTS}
    out = []
    for src in PENDING:
        out.append(by.get(src) or _empty(src))
        if src == "공연:kopis":
            out += [parts[p] for p in KOPIS_PARTS if p in parts]
    return out


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def verdict(r: dict) -> Tuple[str, str]:
    teams, lift = int(_num(r.get("teams"))), _num(r.get("lift"))
    first, only = int(_num(r.get("first_to_see"))), int(_num(r.get("only_source")))
    if not teams:
        return "none", VERDICTS["none"]
    if teams < sr.MIN_TEAMS:
        return "small", f"{VERDICTS['small']} (후보 {teams}팀 < {sr.MIN_TEAMS})"
    if lift >= PROMOTE_LIFT and first >= PROMOTE_FIRST:
        return "promote", f"{VERDICTS['promote']} (배수 {lift:g} ≥ {PROMOTE_LIFT:g}, 가장 먼저 {first}팀)"
    if lift < CONTEXT_LIFT and only == 0:
        return "context", f"{VERDICTS['context']} (배수 {lift:g} < 1, 이 출처만 잡은 팀 없음)"
    return "hold", VERDICTS["hold"]


def _cell(v, suffix: str = "") -> str:
    return "—" if v in (None, "") else f"{v}{suffix}"


def render(rows: Sequence[dict], cuts: Sequence[str], since: str, data_end: str) -> str:
    base = next((r.get("base_rate") for r in rows if r.get("base_rate") is not None), None)
    lines = [f"# 검증 대기 출처 성적표 ({data_end})", "",
             "`.venv/bin/python scripts/pending_scorecard.py` 가 만듦 — `docs/lab/sql/source_scorecard.sql` 과 같은 방법.",
             f"- 적중률 = 기준일({', '.join(cuts)}) 전 3년 안에 이 출처에 나온 후보 팀 중 기준일 뒤 {sr.HORIZON_MONTHS}개월 안에 "
             f"정답 받은 비율(기준일 합산), 배수 = 적중률 ÷ 기준선({_cell(base, '%')}).",
             f"- 수상 팀 = {since} 이후 첫 정답을 받은 팀: 정답 전에 이 출처에 나온 수 / 가장 먼저 잡은 수 / 이 출처만 잡은 수 / "
             "앞선 개월(중앙값). 같은 주최의 정답은 세지 않음.",
             "- KOPIS 는 공연 규모별로 따로: 소형 = 객석 300 이하·대형 표시 없음, 대형 = 대형 기획(점수엔 원래 안 씀).",
             "- **승격·내림은 제안만** — 출처 역할(config/source_roles.json)·점수는 바꾸지 않았다.", "",
             "| 출처 | 기록 시작 | 신호 줄 | 후보 팀 | 적중 | 적중률 | 배수 | 수상 팀 나옴 | 가장 먼저 | 이 출처만 | 앞선 개월 | 판단 |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        lines.append(f"| {r['src']} | {str(r.get('since_date') or '—')[:10]} | {_cell(r.get('signal_rows'))} | "
                     f"{_cell(r.get('teams'))} | {_cell(r.get('hits'))} | {_cell(r.get('rate'), '%')} | {_cell(r.get('lift'))} | "
                     f"{_cell(r.get('winners_seen'))} | {_cell(r.get('first_to_see'))} | {_cell(r.get('only_source'))} | "
                     f"{_cell(r.get('median_lead_months'))} | {verdict(r)[1]} |")
    promote = [r["src"] for r in rows if verdict(r)[0] == "promote"]
    context = [r["src"] for r in rows if verdict(r)[0] == "context"]
    lines += ["", "## 제안 (결정은 사용자)", "",
              f"- 발굴로 승격 후보: {', '.join(promote) or '없음'} — 기준: 배수 ≥ {PROMOTE_LIFT:g} 그리고 수상 팀을 가장 먼저 "
              f"{PROMOTE_FIRST}팀 이상.",
              f"- 점수엔 안 쓰는 쪽(맥락·제외) 후보: {', '.join(context) or '없음'} — 기준: 배수 < 1 이고 이 출처만 잡은 팀 0.",
              "- 나머지는 검증 대기 유지(기록이 짧거나 배수가 애매). 기록이 짧은 출처(2026-11 수집 시작)는 과거 기준일에 신호가 "
              "거의 없어 후보 팀·적중이 작게 나온다 — 되짚기(backfill)한 출처만 판단이 의미 있음.", ""]
    return "\n".join(lines)


def main() -> int:
    import lab_sql
    data_end = sr._load(sr.META_FILE, {}).get("data_end") or date.today().isoformat()
    cuts, since = sr.review_cutoffs(data_end)
    params = {"cutoffs": sr.cutoffs_sql(cuts), "since": f"'{since}'", "horizon_months": str(sr.HORIZON_MONTHS)}
    con = lab_sql.connect()
    rows = lab_sql.query(con, "source_scorecard.sql", **params)
    cur = con.execute(lab_sql.fill(split_kopis_sql(read_scorecard_sql()), **params))
    cols = [c[0] for c in cur.description]
    split = [dict(zip(cols, x)) for x in cur.fetchall()]
    picked = pick(rows, split)
    out = ROOT / "docs" / f"pending_sources_{data_end}.md"
    out.write_text(render(picked, cuts, since, data_end) + "\n", encoding="utf-8")
    print(json.dumps({r["src"]: verdict(r)[0] for r in picked}, ensure_ascii=False))
    print(f"✅ → {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
