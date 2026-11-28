"""항목별 정확도 표본 검사 — 매달 항목마다 30개를 고정 씨앗으로 뽑아 사람이 맞음/틀림을 본다 (2026-11-29).

    python3 scripts/quality_sample.py            # → docs/lab/data/quality_sample.csv (같은 달이면 그대로 둠)
    python3 scripts/quality_sample.py --force    # 이번 달 표본을 다시 뽑기 (씨앗이 같아 대상이 같으면 결과도 같음)

왜: 자동 검사·출처 대조는 '의심스러운 것'만 잡는다. 멀쩡해 보이는 값이 실제로 얼마나 맞는지는 무작위로 뽑아 봐야 안다.
대상: 오늘 상위 300 후보 + 정답 팀. 항목: 데뷔일 · 장르 · 링크 · 공연 출연진 · 정답 — 항목마다 팀당 한 줄, 최대 30줄.
씨앗 = '<달>:<항목>' — 누가 돌려도 같은 표본. 달 안에서는 표본을 바꾸지 않는다(순위가 바뀌어도 검수 중인 목록이 흔들리지 않게).
앱 #/review 가 '표본 · <항목>' 묶음으로 보여 주고, 결과는 scripts/apply_review.py 가 모아
정확도 = 맞음 / (맞음 + 틀림) 으로 점수판(scripts/quality_scorecard.py)에 넣는다. '모름'은 분모에서 뺀다.
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quality_tags as qt  # noqa: E402
import sample_precheck as sp  # noqa: E402

OUT = qt.LAB / "quality_sample.csv"
SAMPLE_N = 30
PRIORITY = "5"                                   # 검수 화면에서 '의심' 묶음(1~4) 뒤에
ITEMS: Dict[str, str] = {"debut": "데뷔일", "genre": "장르", "link": "링크", "lineup": "공연 출연진", "outcome": "수상·선정"}
COLUMNS = ["priority", "reason", "reason_label", "team_key", "display_name", "rank", "is_outcome", "detail",
           "evidence_url", "month", "item"]
LINK_PLATFORMS = ("melon", "spotify", "youtube", "instagram")
LINK_LABEL = {"melon": "멜론", "spotify": "스포티파이", "youtube": "유튜브", "instagram": "인스타그램"}
RESULT_LABEL = {"selected": "선정", "winner": "수상", "nominee": "후보", "finalist": "결선", "shortlist": "최종 후보"}
CONFIDENCE_LABEL = {"profile": "프로필 확인", "press": "기사 확인", "inferred": "짐작", "inferred_low": "약한 짐작",
                    "review": "리뷰로 짐작"}


# ---------- 순수 함수 (tests/test_quality_sample.py) ----------
def draw(population: Iterable[str], n: int, seed: str) -> List[str]:
    """고정 씨앗 무작위 추출 — 입력 순서와 무관하게 같은 결과(먼저 정렬), 모자라면 전부."""
    pool = sorted(set(population))
    if len(pool) <= n:
        return pool
    return random.Random(seed).sample(pool, n)


def _pick(rows: Sequence[Mapping], seed: str) -> Mapping:
    """한 팀의 여러 줄 중 하나 — 같은 씨앗이면 같은 줄."""
    return rows[random.Random(seed).randrange(len(rows))]


def _candidates(scope: Mapping[str, Optional[int]], teams: Mapping[str, Mapping], links: Iterable[Mapping],
                signals: Iterable[Mapping], outcomes: Iterable[Mapping]) -> Dict[str, Dict[str, List[dict]]]:
    """항목 → 팀 → 확인할 줄 후보 [{detail, evidence_url}] (값이 있는 것만)."""
    out: Dict[str, Dict[str, List[dict]]] = {item: {} for item in ITEMS}
    first_link: Dict[str, str] = {}
    for r in sorted(links, key=lambda x: (x.get("team_key", ""), x.get("platform", ""), x.get("url", ""))):
        key, platform = r.get("team_key", ""), r.get("platform", "")
        if key not in scope or platform not in LINK_PLATFORMS:
            continue
        if platform == "melon":
            first_link.setdefault(key, r.get("url", ""))
        out["link"].setdefault(key, []).append(
            {"detail": f"{LINK_LABEL[platform]} 연결이 이 팀 것이 맞나요? — {r.get('url', '')}", "evidence_url": r.get("url", "")})
    for key in scope:
        t = teams.get(key)
        if not t:
            continue
        if (t.get("first_release") or "").strip():
            out["debut"][key] = [{"detail": f"데뷔(첫 발매) {t['first_release']} — 맞나요?", "evidence_url": first_link.get(key, "")}]
        if (t.get("primary_genre") or "").strip():
            how = CONFIDENCE_LABEL.get(t.get("genre_confidence") or "", "근거 표시 없음")
            out["genre"][key] = [{"detail": f"대표 장르 '{t['primary_genre']}' ({how}) — 맞나요?", "evidence_url": first_link.get(key, "")}]
    for s in sorted(signals, key=lambda x: (x.get("team_key", ""), x.get("signal_date", ""), x.get("venue", ""))):
        key, venue = s.get("team_key", ""), (s.get("venue") or "").strip()
        if key in scope and s.get("branch") == qt.GIG_BRANCH and venue not in qt.NOT_VENUE:
            out["lineup"].setdefault(key, []).append(
                {"detail": f"{s.get('signal_date', '')} '{venue}' 공연에 출연했나요? (출처 {s.get('source', '')})", "evidence_url": ""})
    for o in sorted(outcomes, key=lambda x: (x.get("team_key", ""), x.get("announced_date", ""), x.get("program_label", ""))):
        key = o.get("team_key", "")
        if key in scope:
            result = RESULT_LABEL.get(o.get("result", ""), o.get("result", ""))
            out["outcome"].setdefault(key, []).append(
                {"detail": f"{o.get('announced_date', '')} {o.get('program_label', '')} — '{result}'이 맞나요?",
                 "evidence_url": o.get("evidence_url", "")})
    return out


def build_sample(month: str, scope: Mapping[str, Optional[int]], teams: Mapping[str, Mapping], links: Iterable[Mapping],
                 signals: Iterable[Mapping], outcomes: Iterable[Mapping], n: int = SAMPLE_N) -> List[dict]:
    """scope = {팀 키: 순위 또는 None(정답 팀만)} → 검수 화면이 읽는 줄. 항목마다 팀당 한 줄, 최대 n줄."""
    outcome_rows = list(outcomes)
    counted = {o.get("team_key") for o in outcome_rows if o.get("counted") == "true"}
    cands = _candidates(scope, teams, list(links), list(signals), outcome_rows)
    rows: List[dict] = []
    for item, label in ITEMS.items():
        for key in draw(cands[item], n, f"{month}:{item}"):
            c = _pick(cands[item][key], f"{month}:{item}:{key}")
            rank = scope.get(key)
            rows.append({"priority": PRIORITY, "reason": f"sample_{item}@{month}", "reason_label": f"표본 · {label}",
                         "team_key": key, "display_name": (teams.get(key) or {}).get("display_name") or key,
                         "rank": "" if rank is None else str(rank), "is_outcome": "1" if key in counted else "0",
                         "detail": c["detail"], "evidence_url": c["evidence_url"], "month": month, "item": item})
    return rows


def is_current(existing: Sequence[Mapping], month: str) -> bool:
    """이미 이번 달 표본이 있나 — 있으면 다시 뽑지 않는다."""
    return bool(existing) and all(r.get("month") == month for r in existing)


# ---------- 실행 ----------
def _machine_text(rows: Sequence[Mapping]) -> str:
    total = {"agree": 0, "disagree": 0, "unknown": 0}
    for c in sp.summary(rows).values():
        for k in total:
            total[k] += c[k]
    return f"일치 {total['agree']} · 불일치 {total['disagree']} · 판단 안 함 {total['unknown']}"


def precheck_context(rows: Sequence[Mapping]) -> "sp.Context":
    """표본 팀들에 대해 다른 출처가 뭐라고 하는지 모은다 (scripts/sample_precheck.py 의 재료)."""
    import genre as genre_mod
    import newcomer_audit as na
    import review_assist as ra
    keys = {r["team_key"] for r in rows}
    key_of = qt.make_key_of()
    bugs = {k: e for k, e in qt.read_json(qt.STATE / "bugs_artists.json", {}).items() if e.get("match") in ("linked", "search")}
    labels = {k: b["label"] for k, b in genre_mod.load_config()["buckets"].items()}
    year_name = {"itunes": "iTunes", "mb_begin": "MusicBrainz", "mb_first": "MusicBrainz"}
    years: Dict[str, Dict[str, str]] = {}
    for team, sources in na.earliest_by_source(na.gather_rows(key_of)).items():
        if team in keys:
            for source, (day, _what) in sources.items():
                name = year_name.get(source)
                if name and day[:4] < years.setdefault(team, {}).get(name, "9999"):
                    years[team][name] = day[:4]
    for team in keys & set(bugs):
        year = min([y for y in (str(bugs[team].get("debut") or ""), str(bugs[team].get("first_album") or "")[:4]) if y], default="")
        if year:
            years.setdefault(team, {})["벅스"] = year
    source_name = {"melon": "멜론", "spotify": "스포티파이", "bugs": "벅스", "genie": "지니", "flo": "FLO", "poclanos": "포크라노스"}
    tags: Dict[str, Dict[str, List[str]]] = {}
    for pattern in ("raw_artist_profile_*.csv", "raw_kr_release_*.csv"):
        for f in sorted(qt.RAW.glob(pattern)):
            for r in qt.read_csv(f):
                if r.get("artist_key") in keys and r.get("genre"):
                    tags.setdefault(r["artist_key"], {}).setdefault(source_name.get(r.get("source", ""), r.get("source", "")), []).append(r["genre"])
    for team in keys & set(bugs):
        if bugs[team].get("genre"):
            tags.setdefault(team, {}).setdefault("벅스", []).append(bugs[team]["genre"])
    votes = {team: {s: labels[genre_mod.bucket_of("|".join(g))] for s, g in by.items() if genre_mod.bucket_of("|".join(g)) in labels}
             for team, by in tags.items()}
    other_ig: Dict[str, set] = {}
    for team, handle in ra.confirmed_instagram({s: qt.read_json(qt.STATE / f"{s}_sns.json", {}) for s in ("indiego", "indistreet")},
                                               qt.read_json(qt.STATE / "musicbrainz.json", {})):
        other_ig.setdefault(team, set()).add(handle)
    conf = {(t["key"], t["field"].split(":", 1)[1]): t["confidence"] for t in qt.read_csv(qt.OUT)
            if t["field"].startswith("link:") and t.get("confidence")}
    gigs: Dict[tuple, set] = {}
    for s in qt.read_csv(qt.LAB / "signals.csv"):
        if s.get("team_key") in keys and s.get("branch") == qt.GIG_BRANCH:
            gigs.setdefault((s["team_key"], s.get("signal_date", "")), set()).add(s.get("source", ""))
    evidence: Dict[tuple, set] = {}
    for f in sorted(qt.RAW.glob("raw_outcome_*.csv")):
        for r in qt.read_csv(f):
            k = (key_of(r.get("artist_text") or ""), (r.get("announced_at") or "")[:10])
            if k[0] in keys and r.get("url"):
                evidence.setdefault(k, set()).add(r["url"])
    return sp.Context(teams={r["team_key"]: r for r in qt.read_csv(qt.LAB / "teams.csv") if r["team_key"] in keys},
                      other_years=years, genre_votes=votes, other_instagram=other_ig, link_confidence=conf, gig_sources=gigs,
                      outcome_evidence={k: len(v) for k, v in evidence.items()})


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="정확도 표본 검사 목록 만들기")
    ap.add_argument("--month", default=date.today().strftime("%Y-%m"), help="표본 달 YYYY-MM (기본: 이번 달)")
    ap.add_argument("--force", action="store_true", help="같은 달 표본이 있어도 다시 뽑기")
    args = ap.parse_args(argv)
    existing = qt.read_csv(OUT)
    if not args.force and is_current(existing, args.month):
        # 표본은 그대로 두고, '기계가 먼저 본 답'(다른 출처와 일치·불일치)만 다시 붙인다 — 출처가 늘면 답도 바뀌므로 매번
        if qt.STATE.exists():
            rows = sp.annotate(existing, precheck_context(existing))
            qt.write_csv(rows, OUT, COLUMNS + sp.COLUMNS)
            print(f"ℹ️ {args.month} 표본은 그대로 · 기계 미리 보기 갱신 ({_machine_text(rows)}) → {OUT.relative_to(qt.ROOT)}")
        else:
            print(f"ℹ️ {args.month} 표본이 이미 있어 그대로 둡니다 ({OUT.relative_to(qt.ROOT)})")
        return 0
    _as_of, ranks, scope_keys, outcomes = qt.load_scope()
    scope = {k: ranks.get(k) if ranks.get(k, 10 ** 9) <= qt.TOP_N else None for k in scope_keys}
    teams = {r["team_key"]: r for r in qt.read_csv(qt.LAB / "teams.csv")}
    urls = {k: v.get("url", "") for k, v in qt.raw_outcome_index(qt.make_key_of()).items()} if qt.RAW.exists() else {}
    outcomes = [{**o, "evidence_url": urls.get((o["team_key"], o.get("announced_date", "")), "")} for o in outcomes]
    rows = build_sample(args.month, scope, teams, qt.read_csv(qt.LAB / "links.csv"), qt.read_csv(qt.LAB / "signals.csv"), outcomes)
    if qt.STATE.exists():
        rows = sp.annotate(rows, precheck_context(rows))
    qt.write_csv(rows, OUT, COLUMNS + sp.COLUMNS)
    counts = ", ".join(f"{label} {sum(1 for r in rows if r['item'] == item)}" for item, label in ITEMS.items())
    print(f"✅ {args.month} 표본 {len(rows)}줄 ({counts}) → {OUT.relative_to(qt.ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
