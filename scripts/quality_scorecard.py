"""주간 품질 점수판 — 메타데이터가 얼마나 채워졌고·서로 맞고·최근에 확인됐고·실제로 맞는지 숫자 네 가지로 (2026-11-29).

    python3 scripts/quality_scorecard.py     # → docs/data/quality_scorecard.json + docs/quality_scorecard.md

대상 셋: 상위 50 · 상위 300(오늘 점수 순위) · 정답 팀(집계 대상 수상·선정 팀).
숫자 넷 (기준: docs/metadata_quality.md):
  채움률  값이 있는 팀 ÷ 대상 팀 — 데뷔일·장르·플랫폼별 링크·사진·바로 듣기, 공연장 좌표·크기(분모 = 그 팀들이 선 공연장)
  일치율  두 출처가 다 있는 값 중 같은 비율 — 데뷔 연도(멜론↔스포티파이·iTunes·MusicBrainz), 인스타 계정, 페스티벌 날짜
  최신성  확인 날짜 꼬리표(scripts/quality_tags.py)로 본 '30일 넘게 다시 확인 안 한 비율' + 지난 날 중앙값 + 날짜 없는 비율
  정확도  달마다 뽑은 표본(scripts/quality_sample.py)을 사람이 본 결과 — 맞음 ÷ (맞음 + 틀림)
주마다 한 줄씩 기록을 쌓아(history, 최근 52주) 지난주 값과 ▲▼ 로 비교한다. 같은 주에 다시 돌리면 그 주 줄만 바뀐다.
수집 원본(data/raw/)이 없는 곳(공개 저장소)에서는 아무것도 덮지 않고 끝낸다.
"""
from __future__ import annotations

import argparse
import csv
import io
import statistics
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quality_tags as qt  # noqa: E402

OUT_JSON = qt.ROOT / "docs" / "data" / "quality_scorecard.json"
OUT_MD = qt.ROOT / "docs" / "quality_scorecard.md"
SAMPLE_RESULTS = qt.CONFIG / "quality_sample_results.json"
SAMPLE_CSV = qt.LAB / "quality_sample.csv"
KST = timezone(timedelta(hours=9))
TOP_SMALL, TOP_LARGE = 50, 300
STALE_DAYS = 30
HISTORY_WEEKS = 52
SCOPES: Tuple[Tuple[str, str], ...] = (("top50", "상위 50"), ("top300", "상위 300"), ("outcome", "정답 팀"))
ALL = "all"
GROUPS: Dict[str, Tuple[str, str]] = {
    "fill": ("채움률", "값이 있는 비율 — 높을수록 좋음"),
    "agree": ("일치율", "두 출처가 다 있는 값 중 같은 비율 — 높을수록 좋음"),
    "fresh": ("최신성", f"{STALE_DAYS}일 넘게 다시 확인 안 한 비율 — 낮을수록 좋음"),
    "acc": ("정확도", "표본을 사람이 확인한 결과, 맞음 ÷ (맞음+틀림) — 높을수록 좋음"),
}
CONFIRMED_GENRE = {"profile", "press"}                    # 프로필·기사로 확인한 장르 (짐작 inferred·review 는 뺌)
LINK_FILL = (("melon", "멜론"), ("spotify", "스포티파이"), ("youtube", "유튜브"), ("instagram", "인스타그램"))
YEAR_GROUP = {"melon_debut": "melon", "melon_first": "melon", "spotify": "spotify", "itunes": "itunes",
              "mb_begin": "musicbrainz", "mb_first": "musicbrainz"}
YEAR_PAIRS = (("spotify", "스포티파이"), ("itunes", "iTunes"), ("musicbrainz", "MusicBrainz"))
FRESH_FIELDS = (("debut", "데뷔일", "team"), ("genre", "장르", "team"), ("link", "링크", "team"), ("photo", "사진", "team"),
                ("player", "바로 듣기", "team"), ("venue_coords", "공연장 좌표", "venue"), ("venue_size", "공연장 크기", "venue"),
                ("venue_type", "공연장 종류", "venue"),
                ("outcome", "정답", "outcome"))
ACC_ITEMS = (("debut", "데뷔일"), ("genre", "장르"), ("link", "링크"), ("lineup", "공연 출연진"), ("outcome", "정답"))
BASELINE = qt.CONFIG / "quality_baseline.json"      # 고정 비교 시점(예: 11-28 아침)의 채움률 — 아침 보고용 한 줄 요약
BASELINE_SCOPE = "top300"
BASELINE_ITEMS = (("fill.debut", "데뷔일"), ("fill.genre_confirmed", "장르 확인"), ("fill.photo", "사진"),
                  ("fill.player", "바로 듣기"), ("fill.link_instagram", "인스타"))
Scopes = Mapping[str, Sequence[str]]


# ---------- 순수 함수 (tests/test_quality_scorecard.py) ----------
def pct(n: int, d: int) -> Optional[float]:
    return round(100.0 * n / d, 1) if d else None


def value(n: int, d: int, sub: str = "") -> dict:
    return {"pct": pct(n, d), "n": n, "d": d, "sub": sub}


def _row(group: str, rid: str, label: str, values: Mapping[str, dict], better: str = "high") -> dict:
    return {"group": group, "id": rid, "label": label, "better": better, "values": dict(values)}


def scope_sets(ranks: Mapping[str, int], outcomes: Iterable[Mapping]) -> Dict[str, List[str]]:
    ordered = [k for k, _ in sorted(ranks.items(), key=lambda kv: kv[1])]
    return {"top50": [k for k in ordered if ranks[k] <= TOP_SMALL], "top300": [k for k in ordered if ranks[k] <= TOP_LARGE],
            "outcome": sorted({o["team_key"] for o in outcomes if o.get("counted") == "true"})}


def fill_rows(scopes: Scopes, teams: Mapping[str, Mapping], links: Iterable[Mapping], images: Iterable[Mapping],
              players: Iterable[Mapping], team_venues: Mapping[str, Sequence[str]],
              venue_ok: Mapping[str, Mapping[str, bool]], debut_hints: Iterable[str] = ()) -> List[dict]:
    """채움률 — 팀 값은 대상 팀이 분모, 공연장 좌표·크기는 그 팀들이 선 공연장이 분모.
    debut_hints = 데뷔 힌트가 있는 팀(scripts/debut_hints.py) — 프로필 첫 발매와 따로 '힌트 포함' 줄로 센다."""
    hinted = set(debut_hints)
    linked: Dict[str, set] = {}
    for r in links:
        linked.setdefault(r.get("platform", ""), set()).add(r.get("team_key"))
    with_photo = {r.get("team_key") for r in images}
    with_player = {r.get("team_key") for r in players}

    def team(key: str) -> Mapping:
        return teams.get(key) or {}

    checks: List[Tuple[str, str, Callable[[str], bool]]] = [
        ("fill.debut", "데뷔일(첫 발매)", lambda k: bool((team(k).get("first_release") or "").strip())),
        ("fill.debut_hint", "데뷔일 (힌트 포함: 발매 기록·iTunes·MusicBrainz)",
         lambda k: bool((team(k).get("first_release") or "").strip()) or k in hinted),
        ("fill.genre", "장르 (짐작 포함)", lambda k: bool((team(k).get("primary_genre") or "").strip())),
        ("fill.genre_confirmed", "장르 (프로필·기사로 확인)",
         lambda k: bool((team(k).get("primary_genre") or "").strip()) and team(k).get("genre_confidence") in CONFIRMED_GENRE),
    ]
    checks += [(f"fill.link_{p}", f"링크 · {label}", (lambda k, p=p: k in linked.get(p, ()))) for p, label in LINK_FILL]
    checks += [("fill.photo", "사진", lambda k: k in with_photo), ("fill.player", "바로 듣기", lambda k: k in with_player)]
    rows = [_row("fill", rid, label, {s: value(sum(1 for k in keys if ok(k)), len(keys)) for s, keys in scopes.items()})
            for rid, label, ok in checks]
    for rid, label, what in (("fill.venue_coords", "공연장 좌표", "coords"), ("fill.venue_size", "공연장 크기", "size")):
        vals = {}
        for s, keys in scopes.items():
            venues = {v for k in keys for v in team_venues.get(k, ())}
            vals[s] = value(sum(1 for v in venues if (venue_ok.get(v) or {}).get(what)), len(venues))
        rows.append(_row("fill", rid, label, vals))
    return rows


def source_years(ev: Mapping[str, Mapping[str, Tuple[str, str]]]) -> Dict[str, Dict[str, str]]:
    """출처별 가장 이른 날짜(scripts/newcomer_audit.py earliest_by_source) → 팀 → {출처 묶음: 가장 이른 해}."""
    out: Dict[str, Dict[str, str]] = {}
    for team, sources in ev.items():
        for source, (day, _detail) in sources.items():
            group = YEAR_GROUP.get(source)
            if group and (group not in out.setdefault(team, {}) or day[:4] < out[team][group]):
                out[team][group] = day[:4]
    return {t: y for t, y in out.items() if y}


def year_agreement_rows(scopes: Scopes, years: Mapping[str, Mapping[str, str]]) -> List[dict]:
    """데뷔 연도 일치율 — 멜론과 다른 출처 한 곳씩, 그리고 '2곳 이상 있는 팀 중 모두 같은 해'."""
    rows = []
    for other, label in YEAR_PAIRS:
        vals = {}
        for s, keys in scopes.items():
            both = [years[k] for k in keys if "melon" in years.get(k, {}) and other in years.get(k, {})]
            vals[s] = value(sum(1 for y in both if y["melon"] == y[other]), len(both))
        rows.append(_row("agree", f"agree.debut_melon_{other}", f"데뷔 연도 · 멜론 ↔ {label}", vals))
    vals = {}
    for s, keys in scopes.items():
        multi = [years[k] for k in keys if len(years.get(k, {})) >= 2]
        vals[s] = value(sum(1 for y in multi if len(set(y.values())) == 1), len(multi))
    rows.append(_row("agree", "agree.debut_all", "데뷔 연도 · 출처 2곳 이상이 모두 같은 해", vals))
    return rows


def handle_agreement_row(rid: str, label: str, scopes: Scopes, ours: Mapping[str, str], theirs: Mapping[str, str]) -> dict:
    """계정 이름 일치율 — 두 출처에 다 있는 팀 중 같은 계정(대소문자 무시)."""
    vals = {}
    for s, keys in scopes.items():
        both = [k for k in keys if ours.get(k) and theirs.get(k)]
        vals[s] = value(sum(1 for k in both if ours[k].lower() == theirs[k].lower()), len(both))
    return _row("agree", rid, label, vals)


def festival_date_row(lineups: Mapping, catalog: Mapping, lineup_key_of: Callable[[str], Optional[str]]) -> dict:
    """페스티벌 날짜 일치율 — 라인업 표(나무위키 등)와 페스티벌라이프 목록에 다 있는 회차 중 날짜가 같은 비율."""
    same = total = 0
    fests = (lineups or {}).get("festivals", {})
    for name, f in ((catalog or {}).get("festivals", {})).items():
        key = lineup_key_of(name)
        for year, ed in (f.get("editions") or {}).items():
            ours = ((fests.get(key) or {}).get("editions") or {}).get(year, {}).get("days") if key else None
            theirs = ed.get("dates")
            if ours and theirs:
                total += 1
                same += set(ours) == set(theirs)
    return _row("agree", "agree.festival_dates", "페스티벌 날짜 · 라인업 표 ↔ 페스티벌라이프", {ALL: value(same, total)})


def _fresh_value(tags: Sequence[Mapping], today: date) -> dict:
    ages = [(today - date.fromisoformat(t["checked_at"])).days for t in tags if t.get("checked_at")]
    v = value(sum(1 for a in ages if a > STALE_DAYS), len(ages))
    median = int(statistics.median(ages)) if ages else None
    undated = pct(len(tags) - len(ages), len(tags))
    parts = [f"중앙값 {median}일" if median is not None else "", f"날짜 없음 {undated}%" if undated else ""]
    return {**v, "median_days": median, "undated_pct": undated, "sub": " · ".join(p for p in parts if p)}


def freshness_rows(scopes: Scopes, tags: Iterable[Mapping], team_venues: Mapping[str, Sequence[str]], today: date) -> List[dict]:
    """최신성 — 확인 날짜 꼬리표 기준. 값 = 날짜 있는 것 중 30일 넘은 비율(낮을수록 좋음)."""
    by_field: Dict[str, List[Mapping]] = {}
    for t in tags:
        by_field.setdefault(qt.field_group(t["field"]), []).append(t)
    rows = []
    for fld, label, entity in FRESH_FIELDS:
        vals = {}
        for s, keys in scopes.items():
            in_scope = set(keys)
            if entity == "venue":
                in_scope = {v for k in keys for v in team_venues.get(k, ())}
            mine = [t for t in by_field.get(fld, [])
                    if (t["key"].split("|")[0] if entity == "outcome" else t["key"]) in in_scope]
            vals[s] = _fresh_value(mine, today)
        rows.append(_row("fresh", f"fresh.{fld}", label, vals, better="low"))
    return rows


def machine_agreement_row(sample: Iterable[Mapping]) -> dict:
    """표본 줄에 붙은 '기계가 먼저 본 답'(scripts/sample_precheck.py)의 일치율 — 일치 ÷ (일치 + 불일치).
    사람이 확인한 '정확도'와 섞지 않고 일치율 묶음에 따로 둔다(2026-11-29 결정). 견줄 출처가 없던 줄은 분모에서 뺀다."""
    rows = list(sample)
    agree = sum(1 for r in rows if r.get("machine") == "agree")
    off = sum(1 for r in rows if r.get("machine") == "disagree")
    sub = f"판단 없음 {len(rows) - agree - off} · 표본 {len(rows)}" if rows else ""
    return _row("agree", "agree.sample_machine", "표본 · 다른 출처와 일치율 (기계가 먼저 본 답)", {ALL: value(agree, agree + off, sub)})


def accuracy_rows(results: Mapping, sample_sizes: Mapping[str, int], month: str) -> List[dict]:
    """정확도 — 결과가 있는 가장 최근 달(없으면 지금 표본 달). '모름'은 분모에서 뺀다."""
    months = (results or {}).get("months", {})
    rows = []
    for item, label in ACC_ITEMS:
        hit = max((m for m, items in months.items() if item in items), default="")
        c = months.get(hit, {}).get(item, {"right": 0, "wrong": 0, "unsure": 0})
        decided = c["right"] + c["wrong"]
        size = sample_sizes.get(item, 0)
        sub = (f"모름 {c['unsure']} · 표본 {size} · {hit}" if decided else f"검수 전 · 표본 {size} · {month}")
        rows.append(_row("acc", f"acc.{item}", label, {ALL: value(c["right"], decided, sub)}))
    return rows


def baseline_summary(rows: Sequence[Mapping], baseline: Mapping, scope: str = BASELINE_SCOPE) -> Optional[dict]:
    """고정 비교 시점(config/quality_baseline.json) 대비 한 줄 요약 — {label, scope, items[{id,label,before,after,delta}], text}."""
    if not (baseline or {}).get("values"):
        return None
    now = {r["id"]: (r["values"].get(scope) or {}).get("pct") for r in rows}
    items, parts = [], []
    for rid, label in BASELINE_ITEMS:
        before, after = (baseline["values"].get(rid) or {}).get(scope), now.get(rid)
        delta = round(after - before, 1) if before is not None and after is not None else None
        items.append({"id": rid, "label": label, "before": before, "after": after, "delta": delta})
        arrow = "" if delta is None else " (→)" if delta == 0 else f" ({'▲' if delta > 0 else '▼'}{abs(delta)})"
        parts.append(f"{label} {'없음' if before is None else before} → {'없음' if after is None else f'{after}%'}{arrow}")
    scope_label = dict(SCOPES).get(scope, scope)
    return {"label": baseline.get("label", ""), "scope": scope, "items": items,
            "text": f"{baseline.get('label', '')} 대비 ({scope_label}): " + " · ".join(parts)}


def week_label(day: date) -> str:
    iso = day.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def prev_week(history: Sequence[Mapping], week: str) -> str:
    return max((h["week"] for h in history if h["week"] < week), default="")


def with_deltas(rows: Sequence[Mapping], history: Sequence[Mapping], week: str) -> List[dict]:
    """지난 기록(이번 주보다 앞선 가장 최근 주)과의 차이를 값마다 prev·delta 로 붙인다."""
    before = prev_week(history, week)
    prev = next((h["values"] for h in history if h["week"] == before), {})
    out = []
    for r in rows:
        vals = {}
        for s, v in r["values"].items():
            p = (prev.get(r["id"]) or {}).get(s)
            vals[s] = {**v, "prev": p, "delta": round(v["pct"] - p, 1)} if p is not None and v["pct"] is not None else dict(v)
        out.append({**r, "values": vals})
    return out


def update_history(history: Sequence[Mapping], week: str, day: str, rows: Sequence[Mapping],
                   keep: int = HISTORY_WEEKS) -> List[dict]:
    """주별 기록 — 같은 주는 바꿔 쓰고, 주 순서대로, 최근 keep 주만."""
    entry = {"week": week, "date": day,
             "values": {r["id"]: {s: v["pct"] for s, v in r["values"].items() if v["pct"] is not None} for r in rows}}
    entry["values"] = {k: v for k, v in entry["values"].items() if v}
    merged = [dict(h) for h in history if h["week"] != week] + [entry]
    return sorted(merged, key=lambda h: h["week"])[-keep:]


def _cell(v: Optional[Mapping]) -> str:
    if not v or v.get("pct") is None:
        return "—" + (f" ({v['sub']})" if v and v.get("sub") else "")
    delta = v.get("delta")
    arrow = "" if delta is None else (" →" if delta == 0 else f" {'▲' if delta > 0 else '▼'}{abs(delta)}")
    return f"{v['pct']}%{arrow} ({v['n']}/{v['d']})" + (f" · {v['sub']}" if v.get("sub") else "")


def render_md(card: Mapping) -> str:
    cols = [s for s, _ in SCOPES] + [ALL]
    lines = [f"# 메타데이터 품질 점수판 ({card['week']})", "",
             f"> 자동 생성: `scripts/quality_scorecard.py` · 만든 때 {card['generated']} · 데이터 기준일 {card['as_of']} · "
             f"비교 대상 {card.get('prev_week') or '없음(첫 주)'}", ">",
             "> 기준과 읽는 법은 [metadata_quality.md](metadata_quality.md). 칸 = `값% ▲▼지난주와 차이 (분자/분모)`. "
             "최신성만 낮을수록 좋습니다.", "",
             "대상: " + " · ".join(f"{s['label']} {s['teams']}팀" for s in card["scopes"]), ""]
    if card.get("baseline"):
        lines += [f"**{card['baseline']['text']}**", ""]
    for gid, (name, note) in GROUPS.items():
        rows = [r for r in card["rows"] if r["group"] == gid]
        if not rows:
            continue
        lines += [f"## {name}", "", note, "", "| 항목 | 상위 50 | 상위 300 | 정답 팀 | 전체 |", "|---|---:|---:|---:|---:|"]
        lines += ["| " + " | ".join([r["label"]] + [_cell(r["values"].get(c)) if c in r["values"] else "" for c in cols]) + " |"
                  for r in rows]
        lines.append("")
    if card.get("tag_coverage"):
        lines += ["## 확인 날짜 꼬리표가 붙은 정도", "",
                  "값마다 출처·확인 날짜·확신도가 적혀 있는 비율입니다 (`docs/lab/data/quality_tags.csv`, 대상 = 상위 300 + 정답 팀).", "",
                  "| 항목 | 값 개수 | 출처 있음 | 확인 날짜 있음 | 확신도 있음 |", "|---|---:|---:|---:|---:|"]
        label = {f: lab for f, lab, _ in FRESH_FIELDS}
        lines += [f"| {label.get(c['field'], c['field'])} | {c['total']} | {pct(c['sourced'], c['total'])}% | "
                  f"{pct(c['dated'], c['total'])}% | {pct(c['with_confidence'], c['total'])}% |" for c in card["tag_coverage"]]
        lines.append("")
    if card.get("history"):
        keys = (("fill.debut", "top300", "데뷔일 채움"), ("fill.genre_confirmed", "top300", "장르 확인"),
                ("fill.photo", "top300", "사진"), ("agree.debut_all", "top300", "데뷔 연도 일치"), ("fresh.link", "top300", "링크 30일↑"))
        lines += ["## 주별 기록 (상위 300)", "", "| 주 | 날짜 | " + " | ".join(k[2] for k in keys) + " |",
                  "|---|---|" + "---:|" * len(keys)]
        for h in card["history"]:
            vals = [(h["values"].get(k) or {}).get(s) for k, s, _ in keys]
            lines.append(f"| {h['week']} | {h['date']} | " + " | ".join("—" if v is None else f"{v}%" for v in vals) + " |")
        lines.append("")
    return "\n".join(lines)


# ---------- 읽기·실행 ----------
def _venue_ok(venues: Iterable[str]) -> Dict[str, Dict[str, bool]]:
    venues = sorted(set(venues))
    master, capacity = qt.venue_master()
    match = qt.match_venues(master, venues)
    tiers = qt.read_json(qt.LAB / "venue_index.json", {}).get("venues", {})
    out = {}
    for v in venues:
        m = master[match[v]] if v in match else {}
        out[v] = {"coords": m.get("lat") is not None and m.get("lon") is not None,
                  "size": bool((tiers.get(v) or {}).get("tier") or (capacity.get(v) or {}).get("capacity") or m.get("capacity"))}
    return out


def _first_instagram(links: Iterable[Mapping]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for r in links:
        m = qt.INSTA_HANDLE.search(r.get("url", "")) if r.get("platform") == "instagram" else None
        if m:
            out.setdefault(r["team_key"], m.group(1))
    return out


def _agreement(scopes: Scopes, links: Sequence[Mapping]) -> List[dict]:
    import festival_profiles as fp
    import newcomer_audit as na
    rows = year_agreement_rows(scopes, source_years(na.earliest_by_source(na.gather_rows(qt.make_key_of()))))
    sns = {site: {k: str(e["instagram"]) for k, e in qt.read_json(qt.STATE / f"{site}_sns.json", {}).items()
                  if isinstance(e, dict) and e.get("instagram")} for site in ("indiego", "indistreet")}
    mb = {k: str(e["urls"]["instagram"][0]) for k, e in qt.read_json(qt.STATE / "musicbrainz.json", {}).items()
          if isinstance(e, dict) and (e.get("urls") or {}).get("instagram")}
    rows.append(handle_agreement_row("agree.ig_sites", "인스타 계정 · 인디고 ↔ 인디스트릿", scopes, sns["indiego"], sns["indistreet"]))
    rows.append(handle_agreement_row("agree.ig_musicbrainz", "인스타 계정 · 우리 링크 ↔ MusicBrainz", scopes, _first_instagram(links), mb))

    def lineup_key(name: str) -> Optional[str]:
        fest = next((fk for word, fk in fp.CATALOG_MATCH if word in name.replace(" ", "")), None)
        return (fp.BY_KEY[fest].lineup or None) if fest in fp.BY_KEY else None
    rows.append(festival_date_row(qt.read_json(qt.CONFIG / "festival_lineups.json", {}),
                                  qt.read_json(qt.CONFIG / "festival_catalog.json", {}), lineup_key))
    return rows


def build_card(today: date) -> dict:
    as_of, ranks, _scope, outcomes = qt.load_scope()
    scopes = scope_sets(ranks, outcomes)
    everyone = sorted({k for keys in scopes.values() for k in keys})
    teams = {r["team_key"]: r for r in qt.read_csv(qt.LAB / "teams.csv")}
    links = qt.read_csv(qt.LAB / "links.csv")
    team_venues = qt.scope_venues(everyone, qt.read_csv(qt.LAB / "signals.csv"))
    tags = qt.read_csv(qt.OUT)
    sample = qt.read_csv(SAMPLE_CSV)
    sizes = {item: sum(1 for r in sample if r.get("item") == item) for item, _ in ACC_ITEMS}
    rows = fill_rows(scopes, teams, links, qt.read_csv(qt.LAB / "images.csv"), qt.read_csv(qt.LAB / "players.csv"),
                     team_venues, _venue_ok(v for vs in team_venues.values() for v in vs),
                     debut_hints={r["team_key"] for r in qt.read_csv(qt.LAB / "debut_hints.csv")})
    rows += _agreement(scopes, links)
    rows.append(machine_agreement_row(sample))
    rows += freshness_rows(scopes, tags, team_venues, today)
    rows += accuracy_rows(qt.read_json(SAMPLE_RESULTS, {}), sizes, (sample[0].get("month") if sample else today.strftime("%Y-%m")))
    week = week_label(today)
    history = qt.read_json(OUT_JSON, {}).get("history", [])
    return {"generated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"), "as_of": as_of, "week": week,
            "prev_week": prev_week(history, week),
            "scopes": [{"id": s, "label": label, "teams": len(scopes[s])} for s, label in SCOPES],
            "groups": [{"id": g, "label": name, "note": note} for g, (name, note) in GROUPS.items()],
            "rows": with_deltas(rows, history, week), "tag_coverage": qt.coverage(tags),
            "baseline": baseline_summary(rows, qt.read_json(BASELINE, {})),
            "history": update_history(history, week, today.isoformat(), rows)}


def _git_csv(rev: str, path: str) -> Optional[List[dict]]:
    """그 커밋의 CSV 줄들 — 그때 파일이 없었으면 None."""
    r = subprocess.run(["git", "-C", str(qt.ROOT), "show", f"{rev}:{path}"], capture_output=True, text=True)
    return list(csv.DictReader(io.StringIO(r.stdout))) if r.returncode == 0 else None


def make_baseline(rev: str, label: str) -> dict:
    """지난 커밋의 랩 데이터로 그때의 채움률(BASELINE_ITEMS)을 다시 계산한다 — 그때의 상위 50·300·정답 팀 기준."""
    lab = "docs/lab/data"
    names = subprocess.run(["git", "-C", str(qt.ROOT), "ls-tree", "-r", "--name-only", rev, f"{lab}/snapshots"],
                           capture_output=True, text=True).stdout.split()
    snaps = sorted(n for n in names if n.rsplit("/", 1)[-1][:4].isdigit() and n.endswith(".csv"))
    ranks = {r["team_key"]: int(r["rank"]) for r in (_git_csv(rev, snaps[-1]) or []) if (r.get("rank") or "").isdigit()} if snaps else {}
    files = {n: _git_csv(rev, f"{lab}/{n}.csv") for n in ("teams", "links", "images", "players", "outcomes")}
    scopes = scope_sets(ranks, files["outcomes"] or [])
    rows = fill_rows(scopes, {r["team_key"]: r for r in files["teams"] or []}, files["links"] or [], files["images"] or [],
                     files["players"] or [], {}, {})
    missing = {"fill.photo": files["images"] is None, "fill.player": files["players"] is None}
    values = {r["id"]: {sc: (None if missing.get(r["id"]) else v["pct"]) for sc, v in r["values"].items()}
              for r in rows if r["id"] in dict(BASELINE_ITEMS)}
    when = subprocess.run(["git", "-C", str(qt.ROOT), "show", "-s", "--format=%cI", rev], capture_output=True, text=True).stdout.strip()
    return {"_설명": "품질 점수판의 고정 비교 시점 (scripts/quality_scorecard.py --make-baseline <커밋> --label <이름> 으로 다시 만듦). "
                    "values = 그 커밋의 랩 데이터로 다시 계산한 채움률(%) — 그때의 상위 50·상위 300·정답 팀 기준, 그때 표가 없던 항목은 null.",
            "label": label, "commit": rev, "committed_at": when, "snapshot": snaps[-1].rsplit("/", 1)[-1][:-4] if snaps else "",
            "teams": {sc: len(keys) for sc, keys in scopes.items()}, "values": values}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="주간 품질 점수판")
    ap.add_argument("--make-baseline", metavar="커밋", help="그 커밋의 데이터로 고정 비교 시점(config/quality_baseline.json)을 만든다")
    ap.add_argument("--label", default="", help="비교 시점 이름 (예: '11-28 아침')")
    args = ap.parse_args(argv)
    if args.make_baseline:
        base = make_baseline(args.make_baseline, args.label or args.make_baseline)
        qt.write_json(base, BASELINE)
        print(f"✅ 비교 시점 '{base['label']}' ({base['commit']} · {base['committed_at']}) → {BASELINE.relative_to(qt.ROOT)}")
        return 0
    if not qt.STATE.exists():
        print("ℹ️ 수집 원본(data/raw/state)이 없어 점수판을 그대로 둡니다")
        return 0
    card = build_card(datetime.now(KST).date())
    qt.write_json(card, OUT_JSON)
    OUT_MD.write_text(render_md(card), encoding="utf-8")
    top = {r["id"]: r["values"].get("top300", r["values"].get(ALL, {})).get("pct") for r in card["rows"]}
    print(f"✅ 품질 점수판 {card['week']} (상위 300: 데뷔일 {top['fill.debut']}% · 장르 확인 {top['fill.genre_confirmed']}% · "
          f"사진 {top['fill.photo']}% · 데뷔 연도 일치 {top['agree.debut_all']}% · 링크 30일↑ {top['fresh.link']}%) "
          f"→ {OUT_JSON.relative_to(qt.ROOT)}, {OUT_MD.relative_to(qt.ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
