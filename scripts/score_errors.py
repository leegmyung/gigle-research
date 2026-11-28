"""점수가 틀린 곳과 이유 → docs/score_errors_2026-11-29.md

과거 기준일(score_tune.CUTOFFS)마다 점수 v2 후보 순위(missed_analysis.Scorer — 백테스트와 같은 후보군·점수·동점 규칙)를 매기고
  (1) 놓친 정답: 기준일 뒤 24개월 안에 센 정답(백테스트 적중과 같은 정의)을 받았는데 상위 100 밖이었던 팀
  (2) 헛짚은 팀: 상위 100 안이었는데 24개월 안에 아무 정답도 없던 팀 (관찰 기간이 끝난 기준일만 — 2025년 기준일은 따로)
을 뽑아 원인을 하나씩 고른다(아래 순서대로 먼저 걸리는 것). 장르·지역은 원인과 겹치는 꼬리표로 따로 센다.
  놓친 정답: 이름 연결 실패 → 신인·유명 규칙 → (기준일 전 신호 없음이면) 수집 시작 전 / 신호 0 → 점수 밖 출처뿐 → 점수·가중치
  헛짚은 팀: 이름 연결 실패(상은 다른 키로) → 기성 팀 섞임 → 공연 횟수만으로 오름 → 뚜렷한 원인 없음
점수 정의는 바꾸지 않는다. '고치면'은 그 원인만 없앴을 때 상위 100 적중이 몇 건 느는지의 추정이다.

실행: .venv/bin/python scripts/score_errors.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402
import missed_analysis as ma  # noqa: E402
import score_tune as st  # noqa: E402

OUT = lab_sql.ROOT / "docs" / "score_errors_2026-11-29.md"
TOP = ma.TOP
HORIZON = st.HORIZON_MONTHS
WEAK_GIG_GENRES = {"힙합", "R&B·소울", "재즈"}        # 공연 출처(인디스트릿·상상마당)에 잘 안 잡히는 장르 (genre_bias.md)
STRONG_DUP_KINDS = {"띄어쓰기·대소문자·the", "표기 흔들림", "같은 링크 주소", "로마자 표기"}   # 짧은 이름·한 글자 차이는 다른 팀이 흔해 뺌
GIG_ONLY_SHARE = 0.8      # 점수 중 공연 관련(공연 수·최근 공연·공연장 수) 몫이 이 이상이면 '공연 횟수만으로 오름'
ALBUMS_ESTABLISHED = 10
EXAMPLES = 3
FEATURES = {"n_branch": "여러 갈래(2갈래+)", "best_stage": "선정 이력", "outlets": "발굴 매거진", "context_outlets": "맥락 매거진",
            "venues": "공연장", "peer_winner": "수상 팀과 같은 무대", "gigs_1y": "최근 1년 공연"}
FIRST_RELEASE_LABEL = "첫 발매일을 앎(멜론 프로필)"
FIXABLE_FP = ("name_link", "established", "peer_glow", "gig_volume")   # '빼면' 추정을 보여 줄 원인 (나머지는 구조적)

MISSED = {
    "name_link": ("이름 연결 실패 (표기·동명)", "고칠 수 있음 — 같은 팀을 한 키로 묶기(config/artist_aliases.json)"),
    "rule_established": ("신인·유명 규칙에 걸림", "정의상 일부러 뺌 — 첫 발매 3년 넘어 상을 받은 '늦게 뜬 팀'(신인 기준을 바꿀지는 따로 결정)"),
    "before_collection": ("수집 시작 전", "구조적 — 그 출처가 기준일 뒤에 생기거나 수집을 시작함(과거 자료가 없으면 못 메움)"),
    "no_signal": ("신호 0 (우리 출처가 못 닿음)", "새 출처가 필요 — 아래 '나중에 잡은 출처' 표"),
    "unscored_only": ("점수에 안 쓰는 출처에만 나옴", "고칠 수 있음(검증 뒤) — 그 출처를 발굴로 넣으면"),
    "low_rank": ("점수·가중치 (신호는 있었지만 순위 낮음)", "일부 — 101~200위는 가중치 조정 거리, 그 아래는 신호가 약함"),
}
FALSE_POS = {
    "name_link": ("이름 연결 실패 (상은 다른 이름으로 받음)", "고칠 수 있음 — 같은 팀 묶기"),
    "established": ("기성 팀 섞임", "고칠 수 있음 — 첫 발매일·음반 수 수집을 늘리면 신인 규칙이 걸러 냄"),
    "peer_glow": ("수상 팀과 같은 무대 덕에 오름, 선정 이력 없음 (점수·가중치)",
                  "점수 정의 변경 필요 — '수상 팀과 같은 무대'(가중치 2)를 낮추거나 선정 이력과 묶기, 백테스트로 따로 검증"),
    "gig_volume": ("공연 횟수만으로 오름 (점수·가중치)", "일부 — 공연만 많은 팀을 낮추면 점수 정의가 바뀜(따로 검증 필요)"),
    "unknown": ("뚜렷한 원인 없음 (그냥 안 뜸)", "구조적 — 신인 대부분은 상을 못 받음(기준 적중률)"),
}


# ---------- 순수 함수 ----------

def classify_missed(info: dict, cutoff: date, top: int = TOP) -> str:
    if info["in_pool"] and info["rank"] is not None and info["rank"] <= top:
        return "caught"
    if info.get("partner_rank") is not None:
        return "name_link"
    if info.get("rule_excluded"):
        return "rule_established"
    if not info.get("signals_window"):
        start = info.get("late_sources_start")
        return "before_collection" if start is not None and start >= cutoff else "no_signal"
    if info.get("unscored_only"):
        return "unscored_only"
    return "low_rank"


def classify_false_pos(info: dict) -> str:
    if info.get("partner_hit"):
        return "name_link"
    if info.get("established"):
        return "established"
    if info.get("peer_winner") and not info.get("best_stage"):
        return "peer_glow"
    if info.get("gig_share", 0) >= GIG_ONLY_SHARE and not info.get("best_stage") and not info.get("outlets"):
        return "gig_volume"
    return "unknown"


def established_evidence(team: dict, cutoff: date) -> List[str]:
    """기성 팀이라는 근거(지금 아는 정보 — 진단용, 점수엔 안 씀)."""
    flags = []
    if team.get("profile_status") in ("famous", "established"):
        flags.append("지금 유명 판정" if team["profile_status"] == "famous" else "지금 기성 판정")
    if (team.get("album_count") or 0) >= ALBUMS_ESTABLISHED:
        flags.append(f"음반 {ALBUMS_ESTABLISHED}장+")
    fr = team.get("first_release")
    if fr is not None and fr < ma.minus_months(cutoff, 12 * ma.LOOKBACK_YEARS):
        flags.append("첫 발매 3년 넘음")
    return flags


def gig_share(f: dict, w: dict) -> float:
    """점수 중 공연 관련 항목(공연 수·최근 공연·공연장 수)이 차지하는 몫 (양수 항목만 셈)."""
    gig = (w["w_gigs"] * math.log(1 + f["gigs_1y"]) + w["w_recent"] * math.log(1 + f["recent180"])
           + w["w_venues"] * math.log(1 + f["venues"]))
    other = (w["w_branch"] * (f["n_branch"] - 1) + w["w_stage"] * f["best_stage"] + w["w_peer"] * f["peer_selected"]
             + w["w_dmz"] * f["dmz"] + w["w_outlets"] * min(f["outlets"], st.OUTLET_CAP) + w["w_winner"] * f["peer_winner"]
             + w.get("w_context", 0) * min(f.get("context_outlets", 0), st.OUTLET_CAP)
             + w.get("w_collab", 0) * math.log(1 + f.get("collab_est", 0)))
    total = max(gig, 0) + max(other, 0)
    return max(gig, 0) / total if total > 0 else 0.0


def removal_gain(hits_by_rank: Sequence[int], removed: Set[int], k: int = TOP) -> int:
    """순위 순서 정답 여부에서 removed(0부터 센 자리)를 빼면 상위 k 적중이 몇 건 달라지나."""
    before = sum(hits_by_rank[:k])
    kept = [h for i, h in enumerate(hits_by_rank) if i not in removed]
    return sum(kept[:k]) - before


def window_complete(cutoff: date, data_end: date, months: int = HORIZON) -> bool:
    return ma.minus_months(data_end, months) >= cutoff


def region(city: Optional[str]) -> str:
    c = (city or "").strip()
    return "모름" if not c else ("서울" if c == "서울" else "지방")


def is_weak_genre(genre: Optional[str]) -> bool:
    return (genre or "") in WEAK_GIG_GENRES


def pick_examples(rows: Sequence[dict], n: int = EXAMPLES) -> List[dict]:
    """대표 사례: 정답 무게(또는 순위 점수) 큰 순 — 같은 팀은 한 번만, 처음엔 서로 다른 프로그램부터 고르고 모자라면 채운다."""
    ordered = sorted(rows, key=lambda r: -float(r.get("weight") or 0))
    out: List[dict] = []
    names: Set[str] = set()
    progs: Set[str] = set()
    for strict in (True, False):
        for r in ordered:
            if len(out) >= n:
                return out
            if r["name"] in names or (strict and r.get("program") and r.get("program") in progs):
                continue
            out.append(r)
            names.add(r["name"])
            if r.get("program"):
                progs.add(r["program"])
    return out


def rule_basis(team: dict) -> str:
    """신인 규칙이 무엇으로 판정했나 — 첫 발매일(멜론)을 알면 그것, 모르면 우리 데이터의 첫 기록일."""
    return "첫 발매일" if team.get("first_release") is not None else "우리 첫 기록일"


# ---------- 데이터 ----------

def dup_partners(con) -> Dict[str, Set[str]]:
    """같은 팀 의심 짝(강한 종류만) — data_checks.duplicate_candidates 재사용."""
    import data_checks as dc
    keys = [k for (k,) in con.execute("SELECT team_key FROM teams UNION SELECT team_key FROM outcomes").fetchall()]
    links_path = lab_sql.DATA_DIR / "links.csv"
    links = list(csv.DictReader(links_path.open(encoding="utf-8"))) if links_path.exists() else []
    alias_path = lab_sql.ROOT / "config" / "artist_aliases.json"
    curated = json.loads(alias_path.read_text(encoding="utf-8")) if alias_path.exists() else None
    out: Dict[str, Set[str]] = defaultdict(set)
    for kind, a, b, _ in dc.duplicate_candidates(keys, links, curated):
        if kind in STRONG_DUP_KINDS:
            out[a].add(b)
            out[b].add(a)
    return out


def window_outcomes(con, cutoff: date) -> Dict[str, dict]:
    """기준일 뒤 24개월 안 센 정답(백테스트 적중과 같은 정의), 기준일 전 정답이 없는 팀만 — 팀마다 가장 무거운 정답."""
    c = cutoff.isoformat()
    rows = con.execute(f"""
        SELECT team_key, announced_date, grade, program_label, weight FROM outcomes
        WHERE counted AND NOT COALESCE(CAST(same_house_scored AS BOOLEAN), false)
          AND announced_date >= DATE '{c}' AND announced_date < DATE '{c}' + INTERVAL {HORIZON} MONTH
          AND team_key NOT IN (SELECT team_key FROM outcomes WHERE counted AND announced_date < DATE '{c}')""").fetchall()
    best: Dict[str, dict] = {}
    for k, d, g, label, w in rows:
        cur = best.get(k)
        if cur is None or float(w or 0) > cur["weight"] or (float(w or 0) == cur["weight"] and d < cur["date"]):
            best[k] = {"team_key": k, "date": d, "grade": g, "program": label, "weight": float(w or 0)}
    return best


def source_starts(con) -> Dict[str, date]:
    return dict(con.execute(f"SELECT {ma.SRC_KEY}, MIN(signal_date) FROM signals GROUP BY 1").fetchall())


def first_late_source(con, k: str, cutoff: date) -> Optional[str]:
    row = con.execute(f"SELECT {ma.SRC_KEY} FROM signals WHERE team_key = ? AND signal_date >= DATE '{cutoff}' "
                      "ORDER BY signal_date LIMIT 1", [k]).fetchone()
    return row[0] if row else None


def team_attrs(con) -> Dict[str, dict]:
    from score_model import ANALYSIS_GENRE_SQL
    q = f"""SELECT t.team_key, t.display_name, t.profile_status, t.album_count, t.first_release, t.first_seen,
                   {ANALYSIS_GENRE_SQL} AS genre, tc.home_city
            FROM teams t LEFT JOIN team_cities tc USING (team_key)"""
    cols = ("team_key", "name", "profile_status", "album_count", "first_release", "first_seen", "genre", "home_city")
    return {r[0]: dict(zip(cols, r)) for r in con.execute(q).fetchall()}


def analyse(con) -> dict:
    scorer = ma.Scorer(con)
    w2 = scorer.w2
    partners = dup_partners(con)
    attrs = team_attrs(con)
    starts = source_starts(con)
    data_end = con.execute("SELECT MAX(announced_date) FROM outcomes").fetchone()[0]
    missed, false_pos, per_cut = [], [], []
    prevalence = {"hit": Counter(), "fp": Counter()}
    for cs in st.CUTOFFS:
        cutoff = date.fromisoformat(cs)
        rows, rk = scorer.pool(cutoff)
        outs = window_outcomes(con, cutoff)
        complete = window_complete(cutoff, data_end)
        order = sorted(rk, key=rk.get)
        hits_by_rank = [int(rows[k]["is_hit"]) for k in order]
        caught = 0
        for k, o in outs.items():
            info = ma.team_info(con, k, cutoff, o["date"])
            prt = [rk[p] for p in partners.get(k, ()) if p in rk]
            in_pool = k in rows
            own_rank = rk.get(k)
            d = {"in_pool": in_pool, "rank": own_rank,
                 "partner_rank": (min(prt) if prt and (own_rank is None or min(prt) < own_rank) else None),
                 "rule_excluded": (not in_pool) and bool(info["famous"] or info["too_old"]) and bool(info["signals_window"]),
                 "signals_window": info["signals_window"],
                 "unscored_only": (not in_pool) and bool(info["signals_window"]) and not info["scored_signals"]}
            late = first_late_source(con, k, cutoff) if not info["signals_window"] else None
            d["late_sources_start"] = starts.get(late) if late else None
            cause = classify_missed(d, cutoff)
            if cause == "caught":
                caught += 1
                continue
            a = attrs.get(k, {})
            res = {**o, "cutoff": cutoff, "cause": cause, "rank": own_rank, "partner_rank": d["partner_rank"],
                   "name": a.get("name") or info.get("name") or k, "genre": a.get("genre") or "미분류",
                   "region": region(a.get("home_city")), "late_source": late, "pool_size": len(rows),
                   "rule_basis": rule_basis(a) if cause == "rule_established" else ""}
            if cause == "unscored_only":
                wi = {s: scorer.pool(cutoff, s)[1].get(k) for s in ma.unscored_sources(con, k, cutoff)}
                res["what_if"] = wi
                res["gain"] = int(any(v is not None and v <= TOP for v in wi.values()))
            elif cause == "name_link":
                res["gain"] = int(d["partner_rank"] <= TOP)
            missed.append(res)
        fp_rows = []
        for k in order[:TOP]:
            r = rows[k]
            if r["is_hit"]:
                continue
            a = attrs.get(k, {})
            partner_hit = any(p in outs for p in partners.get(k, ()))
            info = {"partner_hit": partner_hit, "established": established_evidence(a, cutoff),
                    "gig_share": gig_share(r, w2), "best_stage": r["best_stage"], "outlets": r["outlets"],
                    "peer_winner": r["peer_winner"]}
            fp_rows.append({"team_key": k, "cutoff": cutoff, "rank": rk[k], "cause": classify_false_pos(info),
                            "name": a.get("name") or k, "genre": a.get("genre") or "미분류", "region": region(a.get("home_city")),
                            "evidence": info["established"], "gig_share": info["gig_share"], "complete": complete,
                            "weight": -rk[k]})
        for cause in FALSE_POS:
            removed = {rk[f["team_key"]] - 1 for f in fp_rows if f["cause"] == cause}
            for f in fp_rows:
                if f["cause"] == cause:
                    f["cut_gain"] = removal_gain(hits_by_rank, removed)
        false_pos += fp_rows
        if complete:
            for k in order[:TOP]:
                r = rows[k]
                bucket = prevalence["hit" if r["is_hit"] else "fp"]
                bucket["n"] += 1
                for f, label in FEATURES.items():
                    bucket[label] += int(((r.get(f) or 0) - (1 if f == "n_branch" else 0)) > 0)
                bucket[FIRST_RELEASE_LABEL] += int(attrs.get(k, {}).get("first_release") is not None)
        per_cut.append({"cutoff": cutoff, "complete": complete, "hits": sum(hits_by_rank[:TOP]), "pool": len(rows),
                        "window_teams": len(outs), "caught": caught, "missed": len(outs) - caught,
                        "false_pos": len(fp_rows),
                        "fp_gain": {c: removal_gain(hits_by_rank, {rk[f["team_key"]] - 1 for f in fp_rows if f["cause"] == c})
                                    for c in FALSE_POS}})
    return {"missed": missed, "false_pos": false_pos, "per_cut": per_cut, "data_end": data_end,
            "prevalence": prevalence, "weights": w2}


# ---------- 문서 ----------

def _ex_missed(r: dict) -> str:
    extra = {"low_rank": f"{r['rank']}위", "name_link": f"다른 키 {r['partner_rank']}위",
             "no_signal": f"나중에 {r['late_source'] or '안 잡힘'}", "before_collection": f"나중에 {r['late_source']}",
             "unscored_only": "·".join(r.get("what_if", {}))}.get(r["cause"], "")
    return f"{r['name']} ({r['cutoff']:%Y-%m} → {r['program']} {r['grade']}{', ' + extra if extra else ''})"


def _ex_fp(f: dict) -> str:
    extra = {"established": "·".join(f["evidence"]), "gig_volume": f"공연 몫 {f['gig_share']:.0%}"}.get(f["cause"], "")
    return f"{f['name']} ({f['cutoff']:%Y-%m} {f['rank']}위{', ' + extra if extra else ''})"


def _tags(group: Iterable[dict]) -> str:
    g = list(group)
    weak = sum(1 for r in g if is_weak_genre(r["genre"]))
    local = sum(1 for r in g if r["region"] == "지방")
    return f"힙합·R&B·재즈 {weak} · 지방 {local}"


def build(res: dict) -> List[str]:
    missed, fps, per_cut = res["missed"], res["false_pos"], res["per_cut"]
    complete_cuts = [p for p in per_cut if p["complete"]]
    fp_done = [f for f in fps if f["complete"]]
    mc = Counter(r["cause"] for r in missed)
    fc = Counter(f["cause"] for f in fp_done)
    n_m, n_f = len(missed), len(fp_done)
    gain_m = {c: sum(r.get("gain", 0) for r in missed if r["cause"] == c) for c in MISSED}
    gain_f = {c: sum(p["fp_gain"][c] for p in complete_cuts) for c in FALSE_POS}
    hits_done = sum(p["hits"] for p in complete_cuts)
    top_m = mc.most_common(1)[0] if mc else ("", 0)
    top_f = fc.most_common(1)[0] if fc else ("", 0)
    lines = ["# 점수가 틀린 곳과 이유 (2026-11-29)", "",
             "_자동 생성: `.venv/bin/python scripts/score_errors.py` — 점수 정의는 그대로, 오늘 정답·데이터 기준_", "",
             "## 쉬운 말 요약", "",
             f"- 과거 기준일 {len(per_cut)}개(2023-01 ~ 2025-07)마다 그때 점수로 상위 100팀을 뽑고, 그 뒤 2년 동안 상을 받았는지 봤다.",
             f"- **놓친 정답** {n_m}건: 나중에 상을 받았는데 그때 상위 100 밖이던 팀. 가장 큰 이유는 **{MISSED[top_m[0]][0] if top_m[0] else '-'}**({top_m[1]}건).",
             f"- **헛짚은 팀** {n_f}건(2년이 다 지난 기준일 {len(complete_cuts)}개만): 상위 100 안이었는데 끝내 아무 상도 없던 팀. "
             f"가장 큰 이유는 **{FALSE_POS[top_f[0]][0] if top_f[0] else '-'}**({top_f[1]}건) — 신인 대부분은 원래 상을 못 받는다.",
             f"- 그 기준일들에서 상위 100이 맞힌 건 합쳐 {hits_done}건. 원인별로 고쳤을 때의 추정: 같은 팀 묶기 +{gain_m['name_link'] + gain_f['name_link']}건, "
             f"기성 팀 걸러 내기 +{gain_f['established']}건, 검증 대기 출처 넣기 +{gain_m['unscored_only']}건, "
             f"'수상 팀과 같은 무대'만으로 오른 팀 낮추기 +{gain_f['peer_glow']}건 — **지금 데이터로는 '빨리 고칠 것'이 적중을 거의 못 올린다**. "
             "많이 놓치는 진짜 이유는 출처가 그 팀에 닿지 않았거나(신호 0) 신인 규칙으로 일부러 뺀 팀이다.",
             f"- 헛짚은 팀은 상위에 오른 이유가 '수상 팀과 같은 무대'·매거진 소개인데 선정 이력은 없는 경우가 많다(아래 4절). "
             f"점수 v2는 공연 횟수에 가중치를 주지 않아(w_gigs {res['weights']['w_gigs']:g}) '공연만 많은 팀'이 오르는 일은 없다.",
             f"- 구조적 한계: 기준일엔 아직 활동 기록이 없던 팀(신호 0의 대부분 — 출처는 있었고 팀이 늦게 나타남)·오디션·경연으로만 뜬 팀"
             f"(지금도 어느 출처에도 없음 {sum(1 for r in missed if r['cause'] == 'no_signal' and not r['late_source'])}건)·그냥 안 뜬 신인은 점수를 고쳐도 못 맞힌다. "
             f"수집 시작 전 때문에 놓친 팀은 {mc.get('before_collection', 0)}건.", "",
             "## 1. 기준일별", "", "| 기준일 | 후보 | 2년 안 정답 팀 | 상위 100이 맞힘 | 놓친 정답 | 헛짚은 팀 | 관찰 끝남 |", "|---|---|---|---|---|---|---|"]
    for p in per_cut:
        lines.append(f"| {p['cutoff']} | {p['pool']:,} | {p['window_teams']} | {p['hits']} | {p['missed']} | {p['false_pos']} | "
                     f"{'예' if p['complete'] else '아니오 (2년 안 지남)'} |")
    lines += ["", "## 2. 놓친 정답 — 원인별", "",
              f"(기준일 × 팀 {n_m}건, 같은 팀이 여러 기준일에 나올 수 있음. 장르·지역은 겹치는 꼬리표)", "",
              "| 원인 | 건 | 비율 | S·A | 꼬리표 | 대표 사례 | 고치면 (+적중) | 고칠 수 있나 |", "|---|---|---|---|---|---|---|---|"]
    groups = []
    for c, (label, fix) in MISSED.items():
        g = [r for r in missed if r["cause"] == c]
        if c == "no_signal":
            groups.append((c, label + " — 그 뒤에야 우리 출처에 나타남", [r for r in g if r["late_source"]],
                           "구조적 — 출처는 그때도 있었고 팀이 기준일 뒤에 활동을 시작(6개월~2년 앞서 알 신호가 아직 없었음)"))
            groups.append((c, label + " — 지금도 어느 출처에도 없음", [r for r in g if not r["late_source"]],
                           "새 출처가 필요 — 오디션·경연·방송형 정답이 많음(아래 표)"))
        else:
            groups.append((c, label, g, fix))
    for c, label, g, fix in groups:
        if not g:
            continue
        sa = sum(1 for r in g if r["grade"] in ("S", "A"))
        ex = "; ".join(_ex_missed(r) for r in pick_examples(g))
        est = (f"+{gain_m[c]}" if c in ("name_link", "unscored_only")
               else (f"101~200위 {sum(1 for r in g if r['rank'] and r['rank'] <= 200)}건" if c == "low_rank" else "—"))
        lines.append(f"| {label} | {len(g)} | {len(g) / n_m:.0%} | {sa} | {_tags(g)} | {ex} | {est} | {fix} |")
    late = Counter(r["late_source"] for r in missed if r["cause"] in ("no_signal", "before_collection") and r["late_source"])
    lines += ["", "**기준일 뒤 처음 잡힌 출처** (신호 0 팀이 나중에 처음 나온 곳 — 모두 기준일 전부터 수집하던 출처라 '수집 시작 전'은 0건: "
              "출처가 늦은 게 아니라 팀이 늦게 나타났다)", "", "| 출처 | 건 |", "|---|---|"] + [f"| {s} | {n} |" for s, n in late.most_common(8)]
    absent = [r for r in missed if r["cause"] == "no_signal" and not r["late_source"]]
    lines += [f"| (지금도 어디에도 없음) | {len(absent)} |", ""]
    if absent:
        lines += ["'지금도 어디에도 없음' 팀이 받은 정답: " + ", ".join(f"{p} {n}" for p, n in Counter(r["program"] for r in absent).most_common(5))
                  + " — 공연·매거진 출처로는 닿지 않는 경로(오디션·경연)라 그 정답 쪽 예선·후보 명단을 출처로 보는 것이 길이다.", ""]
    rules = Counter(r["rule_basis"] for r in missed if r["cause"] == "rule_established")
    if rules:
        lines += [f"**신인·유명 규칙에 걸린 {sum(rules.values())}건**의 판정 근거: " + " · ".join(f"{b} {n}건" for b, n in rules.most_common())
                  + " — 거의 모두 멜론 첫 발매일로 판정됐다. 그런데 첫 발매일은 정답 팀 위주로 받아 둬서(4절), 정답 없는 팀은 같은 규칙에 덜 걸린다.", ""]
    if not mc.get("name_link"):
        lines += ["**이름 연결 실패는 0건** — 2026-11-28에 같은 팀 34쌍을 묶은 뒤 남은 '같은 팀 의심' 짝(강한 종류)은 몇십 팀뿐이고, "
                  "그중 놓친 정답과 엮인 팀은 없었다. 다만 '지금도 어디에도 없음' 팀 중엔 우리가 모르는 다른 표기로 기록된 팀이 섞여 있을 수 있다.", ""]
    lines += ["## 3. 헛짚은 팀 — 원인별", "",
              f"(관찰 기간 2년이 끝난 기준일 {len(complete_cuts)}개의 상위 100 중 정답 없음 {n_f}건)", "",
              "| 원인 | 건 | 비율 | 꼬리표 | 대표 사례 | 빼면 (+적중, 다음 순위가 올라옴) | 고칠 수 있나 |", "|---|---|---|---|---|---|---|"]
    for c, (label, fix) in FALSE_POS.items():
        g = [f for f in fp_done if f["cause"] == c]
        if not g:
            continue
        ex = "; ".join(_ex_fp(f) for f in pick_examples(g))
        est = f"+{gain_f[c]}" if c in FIXABLE_FP else "—"
        lines.append(f"| {label} | {len(g)} | {len(g) / n_f:.0%} | {_tags(g)} | {ex} | {est} | {fix} |")
    open_fp = [f for f in fps if not f["complete"]]
    if open_fp:
        oc = Counter(f["cause"] for f in open_fp)
        lines += ["", f"2025년 기준일(아직 2년 안 지남)의 상위 100 중 지금까지 정답 없음 {len(open_fp)}건 — "
                  + ", ".join(f"{FALSE_POS[c][0]} {n}" for c, n in oc.most_common()) + " (앞으로 상을 받으면 줄어듦)."]
    prev = res["prevalence"]
    nh, nfp = prev["hit"]["n"], prev["fp"]["n"]
    if nh and nfp:
        lines += ["", "## 4. 상위 100 안에서 맞힌 팀 vs 헛짚은 팀 — 무엇이 달랐나", "",
                  f"(관찰 끝난 기준일 {len(complete_cuts)}개의 상위 100 — 맞힌 {nh}건 · 헛짚은 {nfp}건, 그 특징이 있던 비율)", "",
                  "| 특징 | 맞힌 팀 | 헛짚은 팀 |", "|---|---|---|"]
        for label in [*FEATURES.values(), FIRST_RELEASE_LABEL]:
            lines.append(f"| {label} | {prev['hit'][label] / nh:.0%} | {prev['fp'][label] / nfp:.0%} |")
        lines += ["", "→ 맞힌 팀은 **선정 이력**이 훨씬 흔하고, 헛짚은 팀은 '수상 팀과 같은 무대'·매거진만 있는 경우가 많다. "
                  "가중치를 바꾸는 판단은 백테스트로 따로 검증한다(이 문서는 점수 정의를 바꾸지 않음).",
                  "→ 첫 발매일을 아는 비율이 맞힌 팀 쪽이 높은 것은 멜론 프로필을 정답 팀부터 받은 탓이다(사후 수집 편향 — methods.md). "
                  "그래서 신인 규칙은 정답 팀을 더 잘 걸러 내고(2절 신인·유명 규칙), 첫 발매일을 모르는 헛짚은 팀은 못 거른다(3절 기성 팀 섞임)."]
    lines += ["", "## 5. 고칠 수 있는 것 / 구조적 한계", "",
              "| 구분 | 원인 | 무엇을 하면 |", "|---|---|---|",
              "| 고칠 수 있음 | 이름 연결 실패 | 같은 팀 의심 짝을 묶기(data_checks '같은 팀 중복 의심' 목록 → config/artist_aliases.json) |",
              "| 고칠 수 있음 | 기성 팀 섞임 | 첫 발매일(멜론 프로필) 수집을 늘리기 — 지금은 첫 발매일을 아는 팀이 일부라 신인 규칙이 우리 첫 기록일에 기댐 |",
              "| 검증 뒤 | 점수에 안 쓰는 출처 | 출처 성적표에서 검증된 뒤 발굴로 넣기(같은 집안 효과 주의) |",
              "| 점수 정의 변경 필요 | 수상 팀과 같은 무대 덕에 오름 · 순위 낮음 | '수상 팀과 같은 무대'를 선정 이력과 묶거나 낮추는 등 가중치·특징을 바꾸는 일 — 이 문서에선 안 하고 백테스트로 따로 검증 |",
              "| 구조적 | 팀이 늦게 나타남(신호 0의 대부분) | 기준일엔 아직 활동 기록이 없던 팀 — 6개월~2년 앞서 맞히려면 데뷔 전 신호가 필요 |",
              "| 구조적 | 수집 시작 전 | 이번엔 0건(인스타그램 등 늦게 시작한 출처는 2025년 말 이후라 과거 기준일과 겹치지 않음) |",
              "| 구조적 | 신호 0 · 장르(힙합·R&B·재즈) · 지방 | 그 장르·지역 공연 출처가 약함 — 새 출처 조사(research_2026-11-27_hiphop_rnb_sources.md, regional) |",
              "| 구조적 | 그냥 안 뜸 | 신인 대부분은 상을 못 받음 — 상위 100 적중률 자체의 한계 |", ""]
    lines += ["## 부록. 원인 고르는 규칙", "",
              "- 놓친 정답: ① 같은 팀 의심 짝(강한 종류: 띄어쓰기·대소문자·the / 표기 흔들림 / 같은 링크 / 로마자)이 그 기준일에 더 높은 순위로 후보였으면 이름 연결 실패 "
              "② 후보군 밖인데 기준일 전 3년 신호가 있고 유명·신인 규칙에 걸렸으면 규칙 ③ 기준일 전 3년 신호가 없으면: 기준일 뒤 처음 나온 출처가 기준일 뒤에 생겼으면 수집 시작 전, 아니면 신호 0 "
              "④ 신호가 점수에 안 쓰는 출처뿐이면 그것 ⑤ 나머지(후보였지만 100위 밖)는 점수·가중치.",
              "- 헛짚은 팀: ① 같은 팀 의심 짝이 그 기간에 상을 받았으면 이름 연결 실패 ② 지금 아는 정보로 기성 팀 근거(유명·기성 판정, 음반 10장+, 첫 발매 3년 넘음)가 있으면 기성 팀 섞임 "
              f"③ '수상 팀과 같은 무대'가 있고 선정 이력이 없으면 그 덕에 오름 ④ 점수의 {GIG_ONLY_SHARE:.0%} 이상이 공연 관련이고 선정·매거진이 없으면 공연 횟수만으로 오름 ⑤ 나머지.",
              "- '고치면': 이름 연결은 짝의 순위가 100 안이면 +1, 점수 밖 출처는 그 출처를 발굴로 바꿔 다시 매긴 순위가 100 안이면 +1, "
              "헛짚은 팀은 그 원인 팀을 상위 100에서 빼고 다음 순위가 올라왔을 때 늘어나는 적중 수. 서로 겹칠 수 있어 더하면 과대평가.",
              "- 기성 팀 근거는 '지금' 아는 정보라 그때 알 수 있었는지는 따로다(점수엔 안 씀, 진단용).", ""]
    return lines


def main() -> int:
    con = lab_sql.connect()
    res = analyse(con)
    lines = build(res)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:40]))
    print(f"✅ → {OUT.relative_to(lab_sql.ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
