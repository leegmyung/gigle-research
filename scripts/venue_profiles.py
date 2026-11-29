"""공연장 프로필 — 앱 공연장 상세(Chartmetric 공연장 페이지처럼)에 쓸 데이터 → docs/lab/data/venue_profiles.json

공연장마다: 대표 이름·체급·수용 인원·도시, 월별 공연 날짜 수, 최근 1년 선 팀 수, 첫 출연 팀 수(신인 비율),
그 공연장에 섰던 팀 중 나중에 정답 받은 팀('정답 전에 섰던'만), 지금 후보 상위 팀, 전후 공연장 흐름 상위 5.
발굴 주목도(discovery: 최근 12개월 공연일 × 첫 출연 신인 비율 × 정답 전 출연 비율 → 0~100, 정렬용·점수 미반영,
정의는 docs/methods.md '공연장 발굴 주목도'), 지도용 좌표(lat·lon·geo_confidence, config/venues_kr.json 에서 복사).

- 입력(읽기만): 랩 데이터(docs/lab/data/signals.csv·teams.csv·outcomes.csv·snapshots/·meta.json),
  config/venue_capacity.json(체급·수용 인원 출처), config/venues_kr.json(도시·종류·별칭 — 없으면 빈칸),
  config/venue_aliases.json(묶인 표기·묶지 않음 근거), 전후 흐름은 venue_ladder 와 같은 계산.
- 시점: 기준 날짜(meta.json data_end) 뒤의 공연은 '예정 공연'으로만 세고 나머지 숫자에는 넣지 않는다.
  '나중에 정답 받은 팀' = 센 정답(counted)의 첫 발표일보다 '엄격하게 앞서' 그 공연장에 선 팀.
- 공개 데이터만: 팀 키·이름, 공연장 이름, 숫자 (주소·연락처 없음).
- 지도용 가벼운 프로필(map_only, add_map_only — 2026-11-29): 프로필이 없던 KOPIS 대형 공연만 있는 곳(kopis_major, scene mainstream)·
  앞으로 공연만 있는 곳(upcoming_only)도 도시 지도·공연장 목록에 나오게 넣는다. 인디 숫자는 0·빈칸이라 발굴 주목도·후보 계산에 안 섞인다.

실행: .venv/bin/python scripts/venue_profiles.py [--data-dir 폴더] [--out 경로]   (21~23시엔 docs/lab/data 에 쓰지 말 것)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import math
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_sql  # noqa: E402
import venue_display as vdisp  # noqa: E402
import venue_genres as vgen  # noqa: E402
import venue_ladder as vl  # noqa: E402
import venues_kr as vk  # noqa: E402

OUT = lab_sql.DATA_DIR / "venue_profiles.json"
CITIES = lab_sql.ROOT / "config" / "venues_kr.json"
ALIASES = lab_sql.ROOT / "config" / "venue_aliases.json"
PHOTOS = lab_sql.ROOT / "config" / "venue_photos.json"
YEAR = timedelta(days=365)
CANDIDATE_LOOKBACK_YEARS = 3   # '지금 후보 상위 팀' = 최근 3년 안에 이 공연장에 선 후보 (점수 v2 신호 창과 같게)
TOP_CANDIDATES = 5
TOP_WINNERS = 10
TOP_FLOW = 5
SKIP = {"", "공연장 미정"}
# 발굴 주목도 (정렬용, 후보 점수엔 안 씀 — docs/methods.md '공연장 발굴 주목도')
DISCOVERY_PRIOR_TEAMS = 10      # 팀 수가 적은 공연장의 비율을 전체 평균 쪽으로 당기는 세기(팀 10명분)
DISCOVERY_FULL_NIGHTS = 365     # 최근 12개월 매일 공연 = 활동 만점 (로그 눈금)
DISCOVERY_FULL_WINNER = 0.10    # 처음 선 팀의 10% 이상이 나중에 정답 = 정답 만점
WINNER_MIN_AGE = YEAR           # 정답 전 출연 비율은 '처음 선 지 1년 넘은 팀'만 센다(정답 받을 시간)

Gig = Tuple[str, date, str]


# ---------- 읽기 ----------

def load_cities(path: Path = CITIES) -> Dict[str, str]:
    """config/venues_kr.json → {공연장: 도시}. 파일이 없거나 모양이 다르면 빈 표(도시 칸은 빈칸).
    받는 모양: {"venues": {이름: {"city"|"region": …}}}, {이름: {…}}, {이름: "도시"}, {"venues": [{"venue": 이름, "city": …}]}."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    body = raw.get("venues", raw) if isinstance(raw, dict) else raw
    items: Iterable[Tuple[str, object]]
    if isinstance(body, list):
        items = ((d.get("venue") or d.get("name") or "", d) for d in body if isinstance(d, dict))
    elif isinstance(body, dict):
        items = ((k, v) for k, v in body.items() if not k.startswith("_"))
    else:
        return {}
    out = {}
    for name, val in items:
        city = val if isinstance(val, str) else (val.get("city") or val.get("region") or "") if isinstance(val, dict) else ""
        if name and city:
            out[name] = city
    return out


def load_geo(names: Iterable[str], path: Path = CITIES) -> Dict[str, dict]:
    """우리 공연장 이름 → 마스터 목록(config/venues_kr.json)의 좌표·확실도·도시. 짝짓기는 venues_kr 와 같은 규칙
    (our_names 정확히 → 이름·별칭 정규화 키). 짝이 없으면 빠지고, 짝은 있는데 좌표가 없으면 lat·lon = None."""
    master = (vk.load_json(path, {}) or {}).get("venues", [])
    if not isinstance(master, list):
        return {}
    match = vk.match_our_venues(master, list(names))
    return {n: {"lat": master[i].get("lat"), "lon": master[i].get("lon"),
                "geo_confidence": master[i].get("geo_confidence"), "city": master[i].get("city") or ""}
            for n, i in match.items()}


def _read_csv(path: Path) -> List[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _day(s: str) -> Optional[date]:
    try:
        return date.fromisoformat((s or "")[:10])
    except ValueError:
        return None


def load_lab(data_dir: Path = lab_sql.DATA_DIR):
    """(공연, 팀 이름, 정답, 최신 스냅샷 {팀: (순위, 점수)}, 기준 날짜)."""
    gigs = sorted({(r["team_key"], d, r["venue"].strip()) for r in _read_csv(data_dir / "signals.csv")
                   if r["branch"] == "공연" and r["venue"].strip() not in SKIP and r.get("role") != "excluded"
                   and (d := _day(r["signal_date"]))})   # 제외 출처(큰 페스티벌 본무대 등)는 공연장 계산에 안 씀
    teams = {r["team_key"]: r.get("display_name") or r["team_key"] for r in _read_csv(data_dir / "teams.csv")}
    outcomes = [{"team_key": r["team_key"], "announced_date": d, "counted": r.get("counted") == "true",
                 "program_label": r.get("program_label") or r.get("program", ""), "grade": r.get("grade", "")}
                for r in _read_csv(data_dir / "outcomes.csv") if (d := _day(r["announced_date"]))]
    snap: Dict[str, Tuple[int, float]] = {}
    try:
        latest = json.loads((data_dir / "snapshots" / "index.json").read_text(encoding="utf-8"))["dates"][0]
        snap = {r["team_key"]: (int(r["rank"]), float(r["score"]))
                for r in _read_csv(data_dir / "snapshots" / f"{latest}.csv")}
    except (OSError, ValueError, KeyError, IndexError):
        pass
    return gigs, teams, outcomes, snap, vl.data_end(data_dir)


# ---------- 계산 ----------

def _months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month)


def first_counted_outcome(outcomes: Iterable[dict]) -> Dict[str, dict]:
    """팀마다 센 정답(counted) 중 가장 이른 것."""
    first: Dict[str, dict] = {}
    for o in sorted((o for o in outcomes if o["counted"]), key=lambda o: o["announced_date"]):
        first.setdefault(o["team_key"], o)
    return first


_DATE = re.compile(r"(20\d{2}-\d{2}-\d{2})")


def type_tags(e: dict) -> dict:
    """공연장 종류의 확인 날짜·확신도 (품질 기준 — 값마다 출처·확인 날짜·확신도). 마스터에 type_checked·type_confidence 가 있으면 그것,
    없으면 근거 글로: 공식 소개를 사람이 확인('수동: 공식') = high, 그 밖의 수동·인디고·KOPIS·이름·수용 인원 규칙 = mid,
    '이전 조사' = low. 확인 날짜는 근거 글 속 날짜 → 마스터 checked 순. 종류가 없으면 둘 다 None."""
    basis = str(e.get("type_basis") or "")
    if not e.get("type"):
        return {"type_checked": None, "type_confidence": None}
    conf = e.get("type_confidence")
    if not conf:
        conf = ("high" if basis.startswith("수동:") and "공식" in basis else
                "low" if basis.startswith("이전 조사") else "mid" if basis else "low")
    m = _DATE.search(basis)
    checked = e.get("type_checked") or (m.group(1) if m else None) or e.get("checked") or None
    return {"type_checked": checked, "type_confidence": conf}


def load_master_meta(names: Iterable[str], path: Path = CITIES) -> Dict[str, dict]:
    """우리 공연장 이름 → 마스터 목록의 종류(type·type_label·type_basis)·별칭(마스터 aliases + 우리 이름과 다른 대표 이름).
    짝짓기는 load_geo 와 같은 규칙. type 이 비면 None(= 앱 '유형 미정')."""
    raw = vk.load_json(path, {}) or {}
    master = raw.get("venues", [])
    if not isinstance(master, list):
        return {}
    labels = raw.get("types") if isinstance(raw.get("types"), dict) else {}
    status_labels = raw.get("statuses") if isinstance(raw.get("statuses"), dict) else {}
    out = {}
    for n, i in vk.match_our_venues(master, list(names)).items():
        e = master[i]
        code = str(e.get("type") or "").strip() or None
        alias = {a for a in (e.get("aliases") or []) if isinstance(a, str) and a.strip()}
        if e.get("name") and e["name"] != n:
            alias.add(e["name"])
        status = str(e.get("status") or "").strip() or None
        out[n] = {"type": code, "type_label": labels.get(code) if code else None,
                  "type_basis": e.get("type_basis") or None, "aliases": sorted(alias - {n}),
                  "status": status, "status_label": status_labels.get(status) if status else None,
                  "status_note": e.get("status_note") or None, "moved_to": e.get("moved_to") or None,
                  "mainstream": bool(e.get("mainstream")), **type_tags(e),
                  "genre_manual": vgen.parse_manual(e.get("genre_manual")),
                  "genre_manual_note": e.get("genre_manual_note") or "",
                  "status_checked": e.get("status_checked") or e.get("checked") or None,
                  "sources": [{"url": x.get("url"), "note": x.get("note") or ""} for x in (e.get("sources") or [])
                              if isinstance(x, dict) and str(x.get("url") or "").startswith("http")][:SOURCES_MAX]}
    return out


PHOTO_FIELDS = ("file", "thumb", "artist", "license", "license_url", "url", "checked", "kind", "caption")
PHOTO_IMG = re.compile(r"^https://(upload|thumb)\.wikimedia\.org/")
PHOTO_PAGE = re.compile(r"^https://commons\.wikimedia\.org/wiki/File:")
FREE_LICENSE = re.compile(r"^(CC BY(-SA)? \d\.\d|CC0|Public domain)", re.I)


def _usable_photo(e: object) -> bool:
    """위키미디어 공용 썸네일·파일 문서 주소 + 저작자 + 자유 라이선스가 다 있어야 화면에 낸다 (앱 venue_locator.js isUsablePhoto 와 같은 조건)."""
    return (isinstance(e, dict) and bool(PHOTO_IMG.match(str(e.get("thumb") or "")))
            and bool(PHOTO_PAGE.match(str(e.get("url") or ""))) and bool(str(e.get("artist") or "").strip())
            and bool(FREE_LICENSE.match(str(e.get("license") or "").strip())))


def load_photos(path: Path = PHOTOS) -> Dict[str, dict]:
    """config/venue_photos.json {photos: {공연장: {file·thumb·artist·license·license_url·url·checked·kind}}} →
    조건을 지킨 것만. 파일이 없거나 모양이 다르면 빈 표(사진 없음 = 위치 그림만)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    photos = raw.get("photos") if isinstance(raw, dict) else None
    if not isinstance(photos, dict):
        return {}
    return {v: {k: e.get(k) for k in PHOTO_FIELDS if e.get(k)} for v, e in photos.items() if _usable_photo(e)}


def load_alias_notes(path: Path = ALIASES) -> Dict[str, dict]:
    """config/venue_aliases.json → {대표 이름: {variants: 묶인 표기('@계정' 제외), not_merged: [{names, reason}]}}.
    '묶지 않음' 근거는 거기 이름이 나온 공연장마다 붙인다(앱 공연장 상세 접힌 칸)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: Dict[str, dict] = defaultdict(lambda: {"variants": [], "not_merged": []})
    for rule in raw.get("aliases", []) or []:
        venue = rule.get("venue")
        if not venue:
            continue
        out[venue]["variants"].extend(v for v in rule.get("variants", []) if v and not str(v).startswith("@"))
    for rule in raw.get("_묶지_않음", []) or []:
        item = {"names": list(rule.get("names", [])), "reason": rule.get("reason", "")}
        for n in item["names"]:
            out[n]["not_merged"].append(item)
    return {k: {"variants": sorted(set(v["variants"])), "not_merged": v["not_merged"]} for k, v in out.items()}


def _extra_fields(v: str, cap: dict, meta: dict, notes: dict) -> dict:
    """종류·별칭·'묶지 않음'·수용 인원 출처 칸 (없으면 None·빈 목록). display_name = 화면 이름(venue_display — 키는 그대로,
    떼어 낸 옛 이름·다른 글자 이름과 원래 표기는 별칭으로)."""
    display, extra = vdisp.display_name(v)
    extra_aliases = set(extra) | ({v} if display != v else set())
    aliases = sorted((set(meta.get("aliases", [])) | set(notes.get("variants", [])) | extra_aliases) - {display})
    return {"display_name": display, "type": meta.get("type"), "type_label": meta.get("type_label"), "type_basis": meta.get("type_basis"),
            "status": meta.get("status"), "status_label": meta.get("status_label"),
            "status_note": meta.get("status_note"), "moved_to": meta.get("moved_to"),
            "type_checked": meta.get("type_checked"), "type_confidence": meta.get("type_confidence"),
            "status_checked": meta.get("status_checked"),
            "aliases": aliases, "not_merged": notes.get("not_merged", []),
            "capacity_source": cap.get("source") or None, "capacity_note": cap.get("source_note") or None,
            "capacity_confidence": cap.get("confidence") or None, "capacity_checked": cap.get("checked") or None,
            "sources": meta.get("sources") or []}


BIG_TIERS = ("L", "XL")
SOURCES_MAX = 6          # 공연장 페이지 '근거 링크' 최대 개수 (마스터 목록 sources — 공식 인스타·인디고·KOPIS 등)
CAREER_YEARS = 5         # 첫 발매가 첫 공연보다 이만큼 넘게 앞서면 기성 팀 — 첫 무대 신인에서 뺌 (정답의 5년 규칙과 같음)
DEBUT_EXAMPLES = 5


def load_team_meta(data_dir: Path = lab_sql.DATA_DIR) -> Dict[str, dict]:
    """팀 → {first_release: date|None, kopis_only: bool} (teams.csv — kopis_only = KOPIS 에만 나오는 이름, 신인 후보 아님)."""
    try:
        rows = _read_csv(data_dir / "teams.csv")
    except OSError:
        return {}
    return {r["team_key"]: {"first_release": _day(r.get("first_release") or ""),
                            "kopis_only": (r.get("newcomer_check") or "") == "kopis_only"} for r in rows}


def load_team_genres(data_dir: Path = lab_sql.DATA_DIR) -> Dict[str, str]:
    """팀 → 확인된 장르 (teams.csv profile·press 만, venue_genres.confirmed_genres)."""
    try:
        return vgen.confirmed_genres(_read_csv(data_dir / "teams.csv"))
    except OSError:
        return {}


def _established(meta: Optional[dict], first_day: date) -> Optional[bool]:
    """첫 공연 날 기준 기성 팀인가 — 첫 발매를 모르면 None."""
    fr = (meta or {}).get("first_release")
    if not fr:
        return None
    return (first_day - fr).days / 365.25 > CAREER_YEARS
TIER_TEXT = {"S": "S(~150명)", "M": "M(151~400명)", "L": "L(401~1,000명)", "XL": "XL(1,001명~)"}


def venue_scene(prof: dict) -> Tuple[str, str]:
    """(scene, 근거): indie = 인디 공연이 있었던 곳 / mainstream = 대형·대중 공연장 (앱 공연장 목록 기본 보기는 indie).
    지금 후보 상위 팀 공연·수상·선정 전에 선 팀이 있으면 크기와 관계없이 indie. 그런 흔적 없이 체급 L·XL 이거나
    공연장 목록의 mainstream(대형·공공) 표시면 mainstream. 나머지(소형·중형·크기 모름)는 indie."""
    if prof.get("later_winners_total"):
        return "indie", f"수상·선정 전에 선 팀 {prof['later_winners_total']}팀"
    if prof.get("top_candidates"):
        return "indie", f"지금 후보 상위 팀 공연 {len(prof['top_candidates'])}팀"
    tier = prof.get("tier")
    if tier in BIG_TIERS:
        return "mainstream", f"체급 {TIER_TEXT[tier]} · 후보·수상 팀 공연 없음"
    if prof.get("mainstream"):
        return "mainstream", "공연장 목록의 대형·공공 공연장 표시 · 후보·수상 팀 공연 없음"
    return "indie", f"체급 {TIER_TEXT[tier]}" if tier in TIER_TEXT else "체급 모름 — 인디 쪽으로 둠"


def build_profiles(gigs: Sequence[Gig], teams: Dict[str, str], outcomes: Sequence[dict],
                   snapshot: Dict[str, Tuple[int, float]], cfg: dict, cities: Dict[str, str],
                   as_of: date, geo: Optional[Dict[str, dict]] = None,
                   meta: Optional[Dict[str, dict]] = None, alias_notes: Optional[Dict[str, dict]] = None,
                   team_meta: Optional[Dict[str, dict]] = None,
                   photos: Optional[Dict[str, dict]] = None,
                   team_genre: Optional[Dict[str, str]] = None) -> Dict[str, dict]:
    """team_meta(load_team_meta): KOPIS 에만 나오는 이름은 팀 수·첫 출연·흐름에서 빼고(공연 날짜 수에는 남김),
    첫 무대 신인에서 기성 팀(첫 발매 5년 넘음)을 뺀다. team_genre(load_team_genres): 확인된 장르 → 대표 장르(venue_genres)."""
    skip = vl.not_venues(cfg)
    team_meta = team_meta or {}
    kopis_only = {t for t, m in team_meta.items() if m.get("kopis_only")}
    # '@계정' = 기획·레이블·행사 계정 글이라 어느 공연장인지 모름 → 공연장 목록에 넣지 않음 (2026-11-29 표시 정돈)
    all_rows = [g for g in gigs if g[2] not in skip and g[2] not in SKIP and not g[2].startswith("@")]
    rows = [g for g in all_rows if g[0] not in kopis_only]
    past = [g for g in rows if g[1] <= as_of]
    first_gig: Dict[str, Tuple[date, str]] = {}
    for t, d, v in sorted(past, key=lambda g: (g[1], g[2])):
        first_gig.setdefault(t, (d, v))
    first_out = first_counted_outcome(o for o in outcomes if o["announced_date"] <= as_of)
    journey = vl.venue_journey(past, min_teams=1)
    caps = cfg["venues"]
    by_venue: Dict[str, List[Tuple[str, date]]] = defaultdict(list)
    for t, d, v in past:
        by_venue[v].append((t, d))
    nights_by_venue: Dict[str, set] = defaultdict(set)             # 공연 날짜는 KOPIS 에만 나오는 이름까지 (공연이 열린 건 맞음)
    for _, d, v in all_rows:
        if d <= as_of:
            nights_by_venue[v].add(d)
    upcoming = Counter(v for _, v in {(d, v) for _, d, v in all_rows if d > as_of})
    tier_of = {v: (c or {}).get("tier") for v, c in cfg["venues"].items()}
    gigs_by_team: Dict[str, List[Tuple[date, str]]] = defaultdict(list)
    for t, d, v in past:
        gigs_by_team[t].append((d, v))
    geo = geo or {}
    meta = meta or {}
    alias_notes = alias_notes or {}
    manual = {v: {"genres": m.get("genre_manual"), "note": m.get("genre_manual_note")}
              for v, m in meta.items() if m.get("genre_manual")}
    genres = vgen.venue_genres(past, team_genre or {}, as_of, manual)
    out = {}
    for v in set(by_venue) | set(nights_by_venue):
        items = by_venue.get(v, [])
        g = geo.get(v, {})
        prof = _profile(v, items, caps.get(v, {}), cities.get(v) or g.get("city", ""), first_gig, first_out,
                        snapshot, teams, journey.get(v, {"before": [], "after": []}), upcoming.get(v, 0), as_of,
                        team_meta=team_meta, nights_all=nights_by_venue.get(v))
        prof["debut_path"] = debut_path(v, items, first_gig, first_out, gigs_by_team, tier_of, team_meta, teams, as_of)
        scene, basis = venue_scene({**prof, "mainstream": meta.get(v, {}).get("mainstream")})
        out[v] = {**prof, "lat": g.get("lat"), "lon": g.get("lon"), "geo_confidence": g.get("geo_confidence"),
                  **_extra_fields(v, caps.get(v, {}), meta.get(v, {}), alias_notes.get(v, {})),
                  "scene": scene, "scene_basis": basis, "photo": (photos or {}).get(v),
                  "genres": genres.get(v, {}).get("genres", []),
                  "genre_basis": genres.get(v, {}).get("genre_basis") or "최근 2년 공연 없음 — 장르 정하지 않음"}
    prior_new, prior_win = discovery_priors(out)
    return {v: {**p, "discovery": discovery_block({**p, **p["discovery"]}, prior_new, prior_win)}
            for v, p in out.items()}


MAP_ONLY_TEXT = {"kopis_major": "KOPIS 대형 공연만 있는 곳 — 후보·점수 계산에서 빼는 출처라 공연 날짜 수 0, 지도·목록용",
                 "upcoming_only": "앞으로 공연만 있는 곳 — 기준일까지 공연이 없어 숫자는 0, 지도·목록용"}


def load_map_rows(data_dir: Path = lab_sql.DATA_DIR) -> List[Tuple[str, date, str]]:
    """signals.csv 의 모든 공연 줄(출처 분류 role 포함) → [(공연장, 날짜, role)] — 지도용 가벼운 프로필(add_map_only)의 입력."""
    return sorted({(r["venue"].strip(), d, r.get("role") or "") for r in _read_csv(data_dir / "signals.csv")
                   if r["branch"] == "공연" and r["venue"].strip() not in SKIP and (d := _day(r["signal_date"]))})


def add_map_only(profiles: Dict[str, dict], rows: Iterable[Tuple[str, date, str]], cfg: dict, cities: Dict[str, str],
                 as_of: date, geo: Optional[Dict[str, dict]] = None, meta: Optional[Dict[str, dict]] = None,
                 alias_notes: Optional[Dict[str, dict]] = None, photos: Optional[Dict[str, dict]] = None) -> Dict[str, dict]:
    """프로필이 없는 진짜 공연장에 지도·목록용 가벼운 프로필(map_only)을 더한 새 dict (기존 프로필·입력은 그대로).
    - kopis_major: KOPIS '제외' 출처(대형 공연)만 있는 곳 → scene mainstream, 그 공연 날짜는 major_nights·major_upcoming_nights 로만
    - upcoming_only: 기준일 뒤 공연만 있는 곳 → upcoming_nights, scene 은 기존 크기·종류 규칙(venue_scene)
    인디 숫자(공연 날짜·팀·첫 출연·정답 전·후보·흐름·발굴 주목도)는 모두 0·빈칸 — discovery_priors 도 바뀌지 않는다.
    '@계정'·'공연장 미정'·공연장 아님(not_venue)은 넣지 않는다."""
    skip = vl.not_venues(cfg)
    geo, meta, alias_notes = geo or {}, meta or {}, alias_notes or {}
    by_venue: Dict[str, List[Tuple[date, str]]] = defaultdict(list)
    for v, d, role in rows:
        if v in profiles or v in skip or v in SKIP or v.startswith("@"):
            continue
        by_venue[v].append((d, role))
    out = dict(profiles)
    for v, items in sorted(by_venue.items()):
        major = all(role == "excluded" for _, role in items)
        past_major = sorted({d for d, role in items if role == "excluded" and d <= as_of})
        g, cap = geo.get(v, {}), cfg["venues"].get(v, {})
        prof = {"tier": cap.get("tier"), "capacity": cap.get("capacity"), "city": cities.get(v) or g.get("city", ""),
                "nights": 0, "first_night": past_major[0].isoformat() if past_major else None,
                "last_night": past_major[-1].isoformat() if past_major else None,
                "upcoming_nights": len({d for d, role in items if role != "excluded" and d > as_of}),
                "monthly": {}, "teams_1y": 0, "first_timers_1y": 0, "first_timer_share_1y": None,
                "later_winners_total": 0, "later_winners": [], "top_candidates": [], "before": [], "after": [],
                "debut_path": {"newcomers": 0, "newcomers_big": 0, "newcomers_won": 0, "unknown": 0, "unknown_big": 0,
                               "unknown_won": 0, "established": 0, "examples": []},
                "map_only": "kopis_major" if major else "upcoming_only",
                "major_nights": len(past_major),
                "major_upcoming_nights": len({d for d, role in items if role == "excluded" and d > as_of})}
        scene, basis = (("mainstream", "KOPIS 대형 공연만 — 인디 공연 기록 없음") if major
                        else venue_scene({**prof, "mainstream": meta.get(v, {}).get("mainstream")}))
        out[v] = {**prof, "lat": g.get("lat"), "lon": g.get("lon"), "geo_confidence": g.get("geo_confidence"),
                  **_extra_fields(v, cap, meta.get(v, {}), alias_notes.get(v, {})),
                  "scene": scene, "scene_basis": basis, "photo": (photos or {}).get(v),
                  "genres": [], "genre_basis": MAP_ONLY_TEXT[prof["map_only"]],
                  "discovery": discovery_block({"nights_12m": 0, "teams_1y": 0, "first_timers_1y": 0,
                                                "winner_base": 0, "winner_hits": 0}, 0.0, 0.0)}
    return out


def discovery_priors(profiles: Dict[str, dict]) -> Tuple[float, float]:
    """전체 평균(모든 공연장을 합친 비율): (첫 출연 신인 / 최근 1년 팀, 정답 전 출연 / 처음 선 지 1년 넘은 팀)."""
    teams = sum(p["teams_1y"] for p in profiles.values())
    new = sum(p["first_timers_1y"] for p in profiles.values())
    base = sum(p["discovery"]["winner_base"] for p in profiles.values())
    hits = sum(p["discovery"]["winner_hits"] for p in profiles.values())
    return (new / teams if teams else 0.0), (hits / base if base else 0.0)


def discovery_block(raw: dict, prior_new: float, prior_win: float) -> dict:
    """발굴 주목도 0~100 = 100 × (활동 × 첫 출연 신인 비율 × 정답 만점 비율)^(1/3).
    세 값을 곱한 것과 순서가 같고(세제곱근은 순서를 안 바꿈) 0~100으로 읽기 쉽게 한 것.
    - 활동 = log(1 + 최근 12개월 공연일) / log(1 + 365), 1이 상한
    - 첫 출연 신인 비율 = (첫 출연 팀 + 10 × 전체 평균) / (최근 1년 팀 + 10)  ← 팀 적은 곳은 평균 쪽으로
    - 정답 전 출연 비율 = (정답 전에 선 팀 + 10 × 전체 평균) / (처음 선 지 1년 넘은 팀 + 10), 10%면 만점
    최근 12개월 공연이 없으면 점수 None(빈칸)."""
    k = DISCOVERY_PRIOR_TEAMS
    n12, teams, new = raw["nights_12m"], raw["teams_1y"], raw["first_timers_1y"]
    base, hits = raw["winner_base"], raw["winner_hits"]
    activity = min(1.0, math.log1p(n12) / math.log1p(DISCOVERY_FULL_NIGHTS))
    newcomer_adj = (new + k * prior_new) / (teams + k)
    winner_adj = (hits + k * prior_win) / (base + k)
    winner_norm = min(1.0, winner_adj / DISCOVERY_FULL_WINNER)
    score = round(100 * (activity * newcomer_adj * winner_norm) ** (1 / 3), 1) if n12 else None
    return {"score": score, "nights_12m": n12, "activity": round(activity, 4),
            "newcomer_share": round(new / teams, 4) if teams else None, "newcomer_adj": round(newcomer_adj, 4),
            "winner_base": base, "winner_hits": hits,
            "winner_share": round(hits / base, 4) if base else None, "winner_adj": round(winner_adj, 4),
            "winner_norm": round(winner_norm, 4)}


def debut_path(v: str, items: List[Tuple[str, date]], first_gig: Dict[str, Tuple[date, str]], first_out: Dict[str, dict],
               gigs_by_team: Dict[str, List[Tuple[date, str]]], tier_of: Dict[str, Optional[str]],
               team_meta: Dict[str, dict], teams: Dict[str, str], as_of: date) -> dict:
    """'여기서 첫 무대를 연 신인이 그 뒤 어디까지' — 우리 기록의 첫 공연이 여기인 팀을 첫 발매로 나눠
    (신인 = 첫 발매 5년 이내 · 첫 발매 모름 · 기성 = 5년 넘음(뺌)), 그 뒤 다른 큰 공연장(L·XL)에 섰는지·수상·선정을 받았는지."""
    out = {"newcomers": 0, "newcomers_big": 0, "newcomers_won": 0, "unknown": 0, "unknown_big": 0, "unknown_won": 0,
           "established": 0, "examples": []}
    ex = []
    for t in sorted({t for t, _ in items if first_gig.get(t, (None, ""))[1] == v}):
        d0 = first_gig[t][0]
        est = _established(team_meta.get(t), d0)
        if est:
            out["established"] += 1
            continue
        bucket = "unknown" if est is None else "newcomers"
        out[bucket] += 1
        big = next(((d, u) for d, u in sorted(gigs_by_team.get(t, [])) if d0 < d <= as_of and u != v
                    and tier_of.get(u) in BIG_TIERS), None)
        o = first_out.get(t)
        won = bool(o and d0 < o["announced_date"] <= as_of)
        out[f"{bucket}_big"] += bool(big)
        out[f"{bucket}_won"] += won
        if bucket == "newcomers" and (big or won):
            ex.append({"team_key": t, "name": teams.get(t, t), "big_venue": big[1] if big else None,
                       "big_date": big[0].isoformat() if big else None, "outcome": o["program_label"] if won else None,
                       "first_here": d0.isoformat()})
    ex.sort(key=lambda x: (x["big_date"] or "9999", x["team_key"]))
    out["examples"] = ex[:DEBUT_EXAMPLES]
    return out


def _profile(v: str, items: List[Tuple[str, date]], cap: dict, city: str, first_gig: Dict[str, Tuple[date, str]],
             first_out: Dict[str, dict], snapshot: Dict[str, Tuple[int, float]], teams: Dict[str, str],
             journey: dict, upcoming: int, as_of: date, team_meta: Optional[Dict[str, dict]] = None,
             nights_all: Optional[set] = None) -> dict:
    team_meta = team_meta or {}
    nights = sorted(nights_all if nights_all else {d for _, d in items})
    year_ago = as_of - YEAR
    teams_1y = {t for t, d in items if d > year_ago}
    first_timers = {t for t in teams_1y if first_gig[t][1] == v and first_gig[t][0] > year_ago
                    and not _established(team_meta.get(t), first_gig[t][0])}
    first_here: Dict[str, date] = {}
    last_here: Dict[str, date] = {}
    for t, d in sorted(items, key=lambda x: x[1]):
        first_here.setdefault(t, d)
        last_here[t] = d
    winners = []
    for t, d0 in first_here.items():
        o = first_out.get(t)
        if o and d0 < o["announced_date"]:
            winners.append({"team_key": t, "name": teams.get(t, t), "first_here": d0.isoformat(),
                            "outcome": o["program_label"], "grade": o["grade"],
                            "outcome_date": o["announced_date"].isoformat(),
                            "lead_months": _months_between(d0, o["announced_date"])})
    winners.sort(key=lambda w: (w["outcome_date"], w["team_key"]), reverse=True)
    old_enough = as_of - WINNER_MIN_AGE
    winner_base = {t for t, d0 in first_here.items() if d0 <= old_enough}
    winner_hits = {w["team_key"] for w in winners if w["team_key"] in winner_base}
    since = date(as_of.year - CANDIDATE_LOOKBACK_YEARS, as_of.month, as_of.day)
    cands = sorted((t for t in last_here if t in snapshot and last_here[t] >= since), key=lambda t: snapshot[t][0])
    return {
        "tier": cap.get("tier"), "capacity": cap.get("capacity"), "city": city,
        "nights": len(nights), "first_night": nights[0].isoformat(), "last_night": nights[-1].isoformat(),
        "upcoming_nights": upcoming,
        "monthly": dict(sorted(Counter(d.strftime("%Y-%m") for d in nights).items())),
        "teams_1y": len(teams_1y), "first_timers_1y": len(first_timers),
        "first_timer_share_1y": round(len(first_timers) / len(teams_1y), 4) if teams_1y else None,
        "later_winners_total": len(winners), "later_winners": winners[:TOP_WINNERS],
        "top_candidates": [{"team_key": t, "name": teams.get(t, t), "rank": snapshot[t][0], "score": snapshot[t][1],
                            "last_here": last_here[t].isoformat()} for t in cands[:TOP_CANDIDATES]],
        "before": [[u, c] for u, c in journey["before"][:TOP_FLOW]],
        "after": [[u, c] for u, c in journey["after"][:TOP_FLOW]],
        "discovery": {"nights_12m": sum(1 for d in nights if d > year_ago),
                      "winner_base": len(winner_base), "winner_hits": len(winner_hits)},
    }


def payload(profiles: Dict[str, dict], as_of: date) -> dict:
    order = sorted(profiles, key=lambda v: (-profiles[v]["nights"], v))
    return {"as_of": as_of.isoformat(),
            "notes": {"nights": "공연 날짜 수(같은 날·같은 공연장 = 1), 기준 날짜까지",
                      "later_winners": "센 정답 첫 발표일보다 먼저 이 공연장에 선 팀",
                      "scene": "indie = 인디 공연이 있었던 곳(후보 상위·수상 전 팀 공연, 또는 소형·중형·크기 모름) / "
                               "mainstream = 그런 흔적 없는 체급 L·XL 또는 대형·공공 공연장 — 앱 목록 기본 보기는 indie, "
                               "scene_basis = 근거",
                      "display_name": "display_name = 화면 이름(scripts/venue_display.py — '[폐관]'·'(재)'·'(구. 옛 이름)'·"
                                      "한영 병기 끝 괄호를 뗌, 떼어 낸 이름·원래 표기는 aliases). 키(주소·연결)는 원래 이름 그대로",
                      "genres": "genres = 대표 장르 1~2개(최근 2년 이 공연장에 선 팀 중 멜론 프로필·기사로 장르가 확인된 팀의 "
                                "가장 많은 장르 + 25% 넘는 두 번째, 확인된 팀 5팀 미만이면 빈 목록). config/venues_kr.json "
                                "genre_manual 이 있으면 그것. genre_basis = 근거(팀 수·비율 또는 '사람이 정함')",
                      "first_timers_1y": "최근 1년 이 공연장에 선 팀 중 우리 데이터의 첫 공연이 여기였던 팀",
                      "top_candidates": f"최근 {CANDIDATE_LOOKBACK_YEARS}년 이 공연장에 선 팀 중 최신 점수 순위 상위",
                      "before_after": "이 공연장에 처음 선 팀들이 그 전 1년에 선 곳 / 그 뒤 1년에 처음 선 곳 (팀 수, 페스티벌 제외)",
                      "discovery": "발굴 주목도 0~100(정렬용, 후보 점수엔 안 씀) = 100 × (활동 × 첫 출연 신인 비율 × 정답 전 출연 "
                                   "비율 정규화)^(1/3). 활동 = log(1+최근 12개월 공연일)/log(366), 비율은 팀 10명분만큼 전체 평균 쪽으로 "
                                   "당김, 정답 전 출연은 처음 선 지 1년 넘은 팀 중 정답 발표 전에 선 팀(10%면 만점). "
                                   "최근 12개월 공연이 없으면 빈칸. docs/methods.md '공연장 발굴 주목도'",
                      "type": "type·type_label·type_basis = config/venues_kr.json 공연장 종류(라이브클럽·홀·소극장·창작소·카페·페스티벌)와 근거. "
                              "없으면 null(앱 '유형 미정')",
                      "status": "status·status_label·status_note·moved_to = config/venues_kr.json 운영 상태(open 운영·unknown 확인 필요·"
                                "paused 휴업·closed 폐업)·근거 메모·옮긴 곳. 마스터에 없으면 null",
                      "aliases": "aliases = 마스터 목록 별칭·대표 이름 + config/venue_aliases.json 묶인 표기('@계정' 제외), "
                                 "not_merged = 묶지 않은 비슷한 이름과 근거",
                      "capacity_source": "capacity_source·note·confidence·checked = config/venue_capacity.json 수용 인원 출처·"
                                         "설명·확실도(high·medium·low)·확인일",
                      "photo": "photo = config/venue_photos.json 위키미디어 공용 사진(file·thumb·artist 저작자·license·license_url·"
                               "url 원본 문서·checked 확인일·kind). 공용 주소·저작자·자유 라이선스가 다 있을 때만, 없으면 null",
                      "map_only": "map_only = 지도·목록용 가벼운 프로필(kopis_major = KOPIS 대형 공연만 있는 곳, upcoming_only = 앞으로 "
                                  "공연만 있는 곳). 인디 숫자(공연 날짜·팀·후보·발굴 주목도)는 0·빈칸이고 후보 점수·인디 계산에 안 씀. "
                                  "major_nights·major_upcoming_nights = KOPIS 대형 공연 날짜 수(기준일까지·뒤). 일반 프로필엔 이 칸이 없음",
                      "geo": "lat·lon·geo_confidence = config/venues_kr.json 좌표(OpenStreetMap Nominatim, "
                             "high 건물 · medium 도로 · low 이름 검색). 없으면 null"},
            "venues": {v: profiles[v] for v in order}}


def summary(profiles: Dict[str, dict]) -> str:
    n = len(profiles)
    with_tier = sum(1 for p in profiles.values() if p["tier"])
    with_city = sum(1 for p in profiles.values() if p["city"])
    with_win = sum(1 for p in profiles.values() if p["later_winners_total"])
    with_geo = sum(1 for p in profiles.values() if p.get("lat") is not None)
    scored = sorted(((p["discovery"]["score"], v) for v, p in profiles.items() if p["discovery"]["score"] is not None),
                    reverse=True)
    top = sorted(profiles.items(), key=lambda kv: -kv[1]["later_winners_total"])[:5]
    light = sum(1 for p in profiles.values() if p.get("map_only"))
    return (f"공연장 {n}곳(그중 지도용 가벼운 프로필 {light}) · 체급 있음 {with_tier} · 도시 있음 {with_city} · 좌표 있음 {with_geo} · "
            f"나중 정답 팀이 선 곳 {with_win}\n"
            "나중 정답 팀 많은 곳: " + ", ".join(f"{v} {p['later_winners_total']}" for v, p in top) + "\n"
            f"발굴 주목도 (점수 있는 곳 {len(scored)}) 상위: " + ", ".join(f"{v} {s}" for s, v in scored[:8]))


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="공연장 프로필 → docs/lab/data/venue_profiles.json")
    ap.add_argument("--data-dir", type=Path, default=lab_sql.DATA_DIR)
    ap.add_argument("--config", type=Path, default=vl.CONFIG)
    ap.add_argument("--cities", type=Path, default=CITIES)
    ap.add_argument("--aliases", type=Path, default=ALIASES)
    ap.add_argument("--photos", type=Path, default=PHOTOS)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    gigs, teams, outcomes, snap, as_of = load_lab(args.data_dir)
    map_rows = load_map_rows(args.data_dir)
    names = {v for _, _, v in gigs} | {v for v, _, _ in map_rows}
    geo = load_geo(names, args.cities)
    cfg, cities, meta, notes = (vl.load_config(args.config), load_cities(args.cities),
                                load_master_meta(names, args.cities), load_alias_notes(args.aliases))
    photos = load_photos(args.photos)
    prof = build_profiles(gigs, teams, outcomes, snap, cfg, cities, as_of,
                          geo=geo, meta=meta, alias_notes=notes,
                          team_meta=load_team_meta(args.data_dir), photos=photos,
                          team_genre=load_team_genres(args.data_dir))
    prof = add_map_only(prof, map_rows, cfg, cities, as_of, geo=geo, meta=meta, alias_notes=notes, photos=photos)
    args.out.write_text(json.dumps(payload(prof, as_of), ensure_ascii=False, separators=(",", ":")) + "\n",
                        encoding="utf-8")
    print(summary(prof))
    print(f"✅ → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
