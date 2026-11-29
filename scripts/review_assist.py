"""검수 도우미 — 사람이 보기 전에 데이터로 풀 수 있는 것을 풀고, 남은 줄에는 판단 근거를 붙인다 (2026-11-29).

scripts/review_queue.py 가 부른다 (따로 실행하지 않음). 하는 일:
  1. 기성 의심     출처를 독립된 묶음(멜론 · 스포티파이 · iTunes · MusicBrainz · 우리 신호 · 수상 기록)으로 세어
                  2곳 이상이 5년보다 이르면 '확실' — config/debut_overrides.json 제안 후보로 따로 적는다.
  2. 연결 애매     인스타 계정을 두 번째 출처(인디고·인디스트릿 팀 페이지, MusicBrainz)가 똑같이 적었으면 확인된 것으로 보고 뺀다.
  3. 프로필 없는 팀  '신인 미확인'과 '장르 추정' 두 줄을 한 줄로 — 원인(멜론·스포티파이 프로필 없음)이 하나라서.
  4. 신인 미확인    벅스 발매 기록의 첫 발매일을 힌트로 붙인다 (벅스 기록은 2022년부터라 2022년이면 '더 이를 수 있음').
  5. 줄마다 근거    summary(한 줄 요약: 첫 포착·첫 발매·장르·공연/발매 수) · links(팀 링크 묶음, 중복 의심은 상대 팀 링크도).
  6. 오늘 먼저 볼 20개  상위 50 팀의 문제 10 → 수상·선정 팀 5 → 표본 검사 항목마다 1개씩 5 (한 팀은 두 줄까지).
자동으로 '확정'하지 않는 것: 신인 판정·장르 값 자체 — 점수에 들어가는 값이라 제안으로만 남긴다.
"""
from __future__ import annotations

import json
import re
from datetime import date
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

YEARS = 5
SOURCE_GROUP = {"profile": "멜론", "melon_debut": "멜론", "melon_first": "멜론", "spotify": "스포티파이", "itunes": "iTunes",
                "mb_begin": "MusicBrainz", "mb_first": "MusicBrainz", "signal": "우리 신호(공연·발매)", "outcome": "수상·선정 기록"}
BUGS_HISTORY_FLOOR = "2023-01-01"      # 벅스 과거 발매 기록은 2022년부터 — 그해 첫 발매는 '기록이 시작된 해'일 수 있다
PROFILELESS = "프로필 없음"
LINK_LABEL = {"melon": "멜론", "spotify": "스포티파이", "youtube": "유튜브", "instagram": "인스타그램", "bugs": "벅스", "genie": "지니"}
LINK_ORDER = ("melon", "spotify", "youtube", "instagram", "bugs", "genie")
MAX_LINKS = 8
CONFIDENCE_LABEL = {"profile": "프로필 확인", "press": "기사 확인", "inferred": "짐작", "inferred_low": "약한 짐작", "review": "리뷰로 짐작"}
BRANCHES = ("공연", "발매", "큐레이션", "선정·지원")
OTHER_KEY = re.compile(r"'[^']*'\(([^)]+)\)와 같은 팀")
TODAY_SIZES = (10, 5)                  # 상위 50 팀 · 수상·선정 팀 (표본은 항목마다 1개)
TODAY_TOP = 50
TODAY_PER_TEAM = 2
TODAY_GROUPS = ("상위 50 팀", "수상·선정 팀", "표본 검사")
SAMPLE_ITEMS = ("debut", "genre", "link", "lineup", "outcome")
Evidence = Mapping[str, Tuple[str, str]]


# ---------- 1. 기성 의심 ----------
def _cutoff(as_of: str, years: int) -> str:
    y, m, d = map(int, as_of.split("-"))
    return date(y - years, m, min(d, 28) if m == 2 else d).isoformat()


def established_notes(ev: Mapping[str, Evidence], keys: Iterable[str], as_of: str, years: int = YEARS) -> Dict[str, dict]:
    """팀 → {earliest, sources(독립 출처 묶음), sure(2곳 이상), detail} — 기준일 years 년보다 이른 기록이 있는 팀만."""
    cutoff, out = _cutoff(as_of, years), {}
    for key in keys:
        old: Dict[str, Tuple[str, str]] = {}                 # 출처 묶음 → (가장 이른 날, 보여 줄 이름)
        for source, (day, what) in (ev.get(key) or {}).items():
            group = SOURCE_GROUP.get(source, source)
            if day < cutoff and (group not in old or day < old[group][0]):
                old[group] = (day, f"우리 신호({what})" if source == "signal" and what else group)
        if not old:
            continue
        ordered = sorted(old.items(), key=lambda kv: kv[1][0])
        sure = len(old) >= 2
        out[key] = {"earliest": ordered[0][1][0], "sources": [g for g, _ in ordered], "sure": sure,
                    "detail": f"가장 이른 기록 {ordered[0][1][0]} — " + " · ".join(f"{name} {d}" for _, (d, name) in ordered)
                              + f" · {years}년보다 이름, 독립 출처 {len(old)}곳{' (확실)' if sure else ''}"}
    return out


def debut_candidates(notes: Mapping[str, Mapping], teams: Mapping[str, Mapping], ranks: Mapping[str, int]) -> List[dict]:
    """'확실'한 기성 의심 → config/debut_overrides.json 제안 후보 (근거 링크는 사람이 붙인다)."""
    rows = [{"team_key": k, "display_name": (teams.get(k) or {}).get("display_name") or k, "rank": ranks.get(k),
             "debut": n["earliest"], "sources": list(n["sources"])} for k, n in notes.items() if n["sure"]]
    return sorted(rows, key=lambda r: (r["rank"] is None, r["rank"] or 0, r["team_key"]))


def debut_hint_candidates(hints: Iterable[Mapping], teams: Mapping[str, Mapping], ranks: Mapping[str, int]) -> List[dict]:
    """데뷔 힌트(scripts/debut_hints.py) 중 press 급 독립 출처 2곳 이상이 같은 해를 말하는 팀 → debut_overrides 제안 후보."""
    rows = [{"team_key": h["team_key"], "display_name": (teams.get(h["team_key"]) or {}).get("display_name") or h["team_key"],
             "rank": ranks.get(h["team_key"]), "debut": h["debut_hint"], "sources": h.get("sources", "")}
            for h in hints if str(h.get("press_sources") or "0").isdigit() and int(h.get("press_sources") or 0) >= 2]
    return sorted(rows, key=lambda r: (r["rank"] is None, r["rank"] or 0, r["team_key"]))


# ---------- 2. 연결 애매 ----------
def confirmed_instagram(sns: Mapping[str, Mapping[str, Mapping]], musicbrainz: Mapping[str, Mapping]) -> Set[Tuple[str, str]]:
    """두 번째 출처가 적은 (팀, 인스타 계정 소문자) — 인디고·인디스트릿 팀 페이지, MusicBrainz 링크."""
    out: Set[Tuple[str, str]] = set()
    for site in sns.values():
        for team, e in site.items():
            if isinstance(e, Mapping) and e.get("instagram"):
                out.add((team, str(e["instagram"]).lstrip("@").lower()))
    for team, e in musicbrainz.items():
        for h in ((e or {}).get("urls") or {}).get("instagram") or []:
            out.add((team, str(h).lstrip("@").lower()))
    return out


# ---------- 3. 프로필 없는 팀 ----------
def fold_profileless(rows: Sequence[Mapping]) -> Tuple[List[dict], int]:
    """프로필 없는 팀의 '장르' 줄을 '신인 미확인' 줄에 합친다 (원인이 같아 한 번 보면 됨). (새 줄들, 합친 수)"""
    genre = {r["team_key"]: r for r in rows if r["reason"] == "genre"}
    fold = {r["team_key"] for r in rows if r["reason"] == "newcomer_unverified" and PROFILELESS in r["detail"]} & set(genre)
    out = []
    for r in rows:
        if r["team_key"] in fold and r["reason"] == "genre":
            continue
        if r["team_key"] in fold and r["reason"] == "newcomer_unverified":
            g = genre[r["team_key"]]                          # 합친 줄에 장르 줄의 핵심 값 지문도 담는다 — 확인은 이유별로 따로 적힌다
            out.append({**r, "detail": f"{r['detail']} · {g['detail']}",
                        "sub_keys": json.dumps([{"reason": "genre", "key_hash": g.get("key_hash", "")}], ensure_ascii=False)})
        else:
            out.append(dict(r))
    return out, len(fold)


# ---------- 4. 벅스 첫 발매 힌트 ----------
def bugs_first_releases(releases: Iterable[Mapping]) -> Dict[str, dict]:
    """벅스 발매 원본 줄 → 팀 → {first(가장 이른 발매일), count, artist_ids(벅스 아티스트 번호들)}."""
    out: Dict[str, dict] = {}
    seen: Dict[str, Set[str]] = {}
    for r in releases:
        key, day = r.get("artist_key") or "", (r.get("released_at") or "")[:10]
        if not key or not day:
            continue
        cur = out.setdefault(key, {"first": day, "count": 0, "artist_ids": []})
        cur["first"] = min(cur["first"], day)
        cur["count"] += 1
        if r.get("artist_source_id"):
            seen.setdefault(key, set()).add(str(r["artist_source_id"]))
    for key, ids in seen.items():
        out[key]["artist_ids"] = sorted(ids)
    return out


def newcomer_hint(first: Optional[Mapping]) -> str:
    if not first:
        return ""
    hint = f"벅스 발매 기록 첫 발매 {first['first']} (발매 {first['count']}건)"
    if first["first"] < BUGS_HISTORY_FLOOR:
        hint += " — 벅스 기록이 2022년부터라 실제 데뷔는 더 이를 수 있음"
    if len(first.get("artist_ids") or []) > 1:
        hint += f" — 벅스 아티스트 번호가 {len(first['artist_ids'])}개라 동명 팀이 섞였을 수 있음"
    return hint


def add_newcomer_hints(rows: Sequence[Mapping], bugs_first: Mapping[str, Mapping]) -> List[dict]:
    return [{**r, "detail": f"{r['detail']} · {newcomer_hint(bugs_first[r['team_key']])}"}
            if r["reason"] == "newcomer_unverified" and r["team_key"] in bugs_first else dict(r) for r in rows]


# ---------- 5. 줄마다 근거 ----------
def team_summary(key: str, teams: Mapping[str, Mapping], counts: Mapping[str, Mapping[str, int]],
                 outcome_counts: Mapping[str, int]) -> str:
    """판단에 쓰는 사실 한 줄 — 첫 포착 · 첫 발매 · 장르(확신도) · 갈래별 신호 수 · 수상·선정 수 · 멜론 팬."""
    t = teams.get(key) or {}
    genre = (t.get("primary_genre") or "").strip()
    how = CONFIDENCE_LABEL.get(t.get("genre_confidence") or "", "")
    parts = [f"첫 포착 {t.get('first_seen') or '모름'}", f"첫 발매 {(t.get('first_release') or '').strip() or '모름'}",
             f"장르 {genre}{f'({how})' if how else ''}" if genre else "장르 모름"]
    parts += [f"{b} {counts.get(key, {}).get(b)}" for b in BRANCHES if counts.get(key, {}).get(b)]
    if outcome_counts.get(key):
        parts.append(f"수상·선정 {outcome_counts[key]}")
    if (t.get("fan_count") or "").strip():
        parts.append(f"멜론 팬 {t['fan_count']}")
    return " · ".join(parts)


def team_links(row: Mapping, links: Mapping[str, Mapping[str, str]]) -> List[List[str]]:
    """그 줄을 판단할 때 열어 볼 링크 [[이름, 주소]] — 줄의 근거 주소 먼저, 팀 링크, (중복 의심이면) 상대 팀 링크."""
    mine = links.get(row["team_key"]) or {}
    out: List[List[str]] = []

    def add(label: str, url: str) -> None:
        if url and all(url != u for _, u in out) and len(out) < MAX_LINKS:
            out.append([label, url])

    ev = row.get("evidence_url") or ""
    add(next((LINK_LABEL[p] for p in LINK_ORDER if mine.get(p) == ev), "근거"), ev)
    for p in LINK_ORDER:
        add(LINK_LABEL[p], mine.get(p, ""))
    m = OTHER_KEY.search(row.get("detail") or "") if row.get("reason") == "duplicate" else None
    for p in LINK_ORDER if m else ():
        add(f"상대 팀 {LINK_LABEL[p]}", (links.get(m.group(1)) or {}).get(p, ""))
    return out


def annotate(rows: Sequence[Mapping], teams: Mapping[str, Mapping], links: Mapping[str, Mapping[str, str]],
             counts: Mapping[str, Mapping[str, int]], outcome_counts: Mapping[str, int]) -> List[dict]:
    """줄마다 선택 칸 summary · links(JSON)를 붙인 새 줄들."""
    out = []
    for r in rows:
        summary = team_summary(r["team_key"], teams, counts, outcome_counts)
        m = OTHER_KEY.search(r.get("detail") or "") if r.get("reason") == "duplicate" else None
        if m:
            summary += f" ‖ 상대 팀: {team_summary(m.group(1), teams, counts, outcome_counts)}"
        out.append({**r, "summary": summary, "links": json.dumps(team_links(r, links), ensure_ascii=False)})
    return out


def links_by_team(link_rows: Iterable[Mapping]) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    for r in link_rows:
        out.setdefault(r.get("team_key", ""), {}).setdefault(r.get("platform", ""), r.get("url", ""))
    return out


def branch_counts(signals: Iterable[Mapping], keys: Set[str]) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {}
    for s in signals:
        if s.get("team_key") in keys:
            by = out.setdefault(s["team_key"], {})
            by[s.get("branch", "")] = by.get(s.get("branch", ""), 0) + 1
    return out


# ---------- 5.5 웹 확인 기록 ----------
def add_web_checks(rows: Sequence[Mapping], checks: Mapping[str, Mapping]) -> List[dict]:
    """사람에게 넘기기 전에 웹 검색으로 먼저 확인한 기록(config/review_web_checks.json — 키 = 팀 키|이유 코드)을 줄에 붙인다.
    web_checked(날짜)·web_note(검색 결과 한 줄 — '검색했지만 근거 없음' 포함)·web_links(JSON 주소 목록).
    기록에 key_hash 가 있는데 지금 줄의 핵심 값 지문과 다르면 붙이지 않는다(값이 바뀌었으니 다시 검색)."""
    out: List[dict] = []
    for r in rows:
        c = checks.get(f"{r.get('team_key')}|{r.get('reason')}") or {}
        stale = bool(c.get("key_hash") and r.get("key_hash") and c["key_hash"] != r["key_hash"])
        if not c.get("checked") or stale:
            out.append({**r, "web_checked": "", "web_note": "", "web_links": ""})
            continue
        links = [u for u in c.get("links") or [] if re.match(r"https?://", str(u), re.I)]
        out.append({**r, "web_checked": str(c["checked"]), "web_note": str(c.get("note") or ""),
                    "web_links": json.dumps(links, ensure_ascii=False)})
    return out


# ---------- 6. 오늘 먼저 볼 것 ----------
def _take(pool: Sequence[Mapping], n: int, used: Dict[str, int], taken: Set[Tuple[str, str]]) -> List[Mapping]:
    out: List[Mapping] = []
    for r in pool:
        k = (r["team_key"], r["reason"])
        if len(out) >= n:
            break
        if k in taken or used.get(r["team_key"], 0) >= TODAY_PER_TEAM:
            continue
        out.append(r)
        taken.add(k)
        used[r["team_key"]] = used.get(r["team_key"], 0) + 1
    return out


def pick_today(queue: Sequence[Mapping], sample: Sequence[Mapping]) -> List[dict]:
    """오늘 먼저 볼 줄 — 상위 50 팀의 문제(우선순위 → 순위) → 수상·선정 팀 → 표본 검사 항목마다 첫 줄.
    앞 묶음이 모자라면 다음 묶음에서 채운다. 한 팀은 두 줄까지.
    검수 목록 줄은 웹 검색으로 먼저 확인한(web_checked) 줄만 올린다 — 검색 한 번이면 풀리는 줄을 사람에게 먼저 넘기지 않는다."""
    queue = [r for r in queue if r.get("web_checked")]
    def rank(r: Mapping) -> int:
        return int(r["rank"]) if str(r.get("rank") or "").isdigit() else 10 ** 9

    top = sorted((r for r in queue if rank(r) <= TODAY_TOP), key=lambda r: (int(r["priority"]), rank(r), r["team_key"], r["reason"]))
    won = sorted((r for r in queue if r.get("is_outcome") == "1"), key=lambda r: (int(r["priority"]), r["team_key"], r["reason"]))
    used: Dict[str, int] = {}
    taken: Set[Tuple[str, str]] = set()
    total = sum(TODAY_SIZES)
    a = _take(top, TODAY_SIZES[0], used, taken)
    b = _take(won, total - len(a), used, taken)
    a = a + _take(top, total - len(a) - len(b), used, taken)
    c = [next(r for r in sample if r.get("item") == item) for item in SAMPLE_ITEMS if any(r.get("item") == item for r in sample)]
    out: List[dict] = []
    for group, rows in zip(TODAY_GROUPS, (a, b, c)):
        out += [{**r, "today_group": group} for r in rows]
    return [{**r, "today_order": str(i)} for i, r in enumerate(out, 1)]
