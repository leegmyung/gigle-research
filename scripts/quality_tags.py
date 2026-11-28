"""확인 날짜 꼬리표 — 값마다 '어디서 · 언제 확인 · 얼마나 확실'을 한 표로 모은다 (2026-11-29).

    python3 scripts/quality_tags.py            # → docs/lab/data/quality_tags.csv

대상: 오늘 상위 300 후보 + 정답 팀, 그 팀들이 선 공연장, 그 팀들의 정답 기록.
칸: entity(team·venue·outcome) · key · field · source(출처) · checked_at(마지막 확인 날짜) · confidence(확신도)
field: debut(데뷔일) · genre(장르) · link:<플랫폼> · photo(사진) · player(바로 듣기) · venue_coords(좌표) · venue_size(크기) · venue_type(종류) · outcome(정답)

꼬리표는 이미 있는 기록을 다시 쓴다(새로 묻지 않음):
  사람이 고친 값      config/debut_overrides.json · genre_overrides.json 의 checked
  멜론·스포티파이·인스타 프로필  data/raw/raw_artist_profile_*.csv 의 collected_at (팀·출처별 가장 최근)
  iTunes·MusicBrainz·유튜브 채널  data/raw/state/*.json 의 checked
  인스타 계정         프로필 원본이 없으면 인디스트릿·인디고 팀 페이지 확인 날(data/raw/state/*_sns.json 의 checked)
  사진               data/raw/state/artist_images.json 의 checked (선택 칸 — 2026-11-29부터 수집기가 적음)
  공연장 좌표·크기    config/venues_kr.json geo_checked·geo_confidence · config/venue_capacity.json checked·confidence
  공연장 종류        config/venues_kr.json type_basis·type_checked·type_confidence (없으면 근거 글로 — venue_profiles.type_tags)
  정답               data/raw/raw_outcome_*.csv 의 collected_at
원칙: 틀린 값보다 빈칸 — 어디서 확인했는지 모르면 날짜를 지어내지 않고 비워 둔다(점수판이 '날짜 없음'으로 센다).
원본(data/raw/)이 없는 곳(공개 저장소)에서는 아무것도 덮지 않고 끝낸다.
"""
from __future__ import annotations

import csv
import glob
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "docs" / "lab" / "data"
RAW = ROOT / "data" / "raw"
STATE = RAW / "state"
CONFIG = ROOT / "config"
OUT = LAB / "quality_tags.csv"
TOP_N = 300
COLUMNS = ["entity", "key", "field", "source", "checked_at", "confidence"]
MANUAL_CONFIDENCE = "high"
GUESSED_GENRE = {"inferred", "inferred_low", "review", "press"}   # 프로필이 아니라 우리 데이터로 매일 다시 계산하는 장르
NOT_VENUE = {"", "공연장 미정"}
GIG_BRANCH = "공연"
INSTA_HANDLE = re.compile(r"instagram\.com/([A-Za-z0-9_.]+)")
Profiles = Dict[Tuple[str, str], dict]


@dataclass(frozen=True)
class Sources:
    """꼬리표를 만들 때 읽는 기록들 (없는 것은 빈 값)."""
    as_of: str = ""
    debut_overrides: Mapping[str, dict] = field(default_factory=dict)
    genre_overrides: Mapping[str, dict] = field(default_factory=dict)
    profiles: Profiles = field(default_factory=dict)
    itunes: Mapping[str, dict] = field(default_factory=dict)
    musicbrainz: Mapping[str, dict] = field(default_factory=dict)
    yt_teams: Mapping[str, dict] = field(default_factory=dict)
    image_state: Mapping[str, dict] = field(default_factory=dict)
    ig_confidence: Mapping[Tuple[str, str], str] = field(default_factory=dict)
    sns_ig: Mapping[Tuple[str, str], Tuple[str, str]] = field(default_factory=dict)   # (팀, 계정) → (목록 사이트, 확인 날짜)
    id_confidence: Mapping[Tuple[str, str], str] = field(default_factory=dict)        # (플랫폼, 번호) → high·mid (id_confidence())
    video_checked: Mapping[str, str] = field(default_factory=dict)                    # 영상 번호 → 그 영상을 받은 날


def _tag(entity: str, key: str, fld: str, source: str = "", checked: str = "", confidence: str = "") -> dict:
    return {"entity": entity, "key": key, "field": fld, "source": source, "checked_at": (checked or "")[:10],
            "confidence": confidence or ""}


# ---------- 순수 함수 (tests/test_quality_tags.py) ----------
def latest_profiles(rows: Iterable[Mapping]) -> Profiles:
    """프로필 원본 줄 → {(팀 키, 출처): {checked(가장 최근 수집 날), has_debut, has_genre}}. 인스타는 ('@계정', 'instagram')으로도."""
    out: Profiles = {}
    for r in rows:
        source, day = str(r.get("source") or ""), str(r.get("collected_at") or "")[:10]
        if not source or not day:
            continue
        keys = [str(r.get("artist_key") or "")]
        if source == "instagram" and r.get("artist_source_id"):
            keys.append("@" + str(r["artist_source_id"]).lower())
        for k in filter(None, keys):
            cur = out.setdefault((k, source), {"checked": day, "has_debut": False, "has_genre": False})
            cur["checked"] = max(cur["checked"], day)
            cur["has_debut"] = cur["has_debut"] or bool(r.get("debut_date") or r.get("first_release_date"))
            cur["has_genre"] = cur["has_genre"] or bool(r.get("genre"))
    return out


def _debut_tag(key: str, team: Mapping, src: Sources) -> dict:
    if key in src.debut_overrides:
        return _tag("team", key, "debut", "manual:debut_overrides", src.debut_overrides[key].get("checked", ""), MANUAL_CONFIDENCE)
    found: List[Tuple[str, str]] = []                     # (출처, 확인 날짜)
    for source in ("melon", "spotify"):
        p = src.profiles.get((key, source))
        if p and p["has_debut"]:
            found.append((source, p["checked"]))
    it = src.itunes.get(key) or {}
    if it.get("first_year"):
        found.append(("itunes", str(it.get("checked") or "")))
    mb = src.musicbrainz.get(key) or {}
    if mb.get("begin") or mb.get("first_release"):
        found.append(("musicbrainz", str(mb.get("checked") or "")))
    return _tag("team", key, "debut", "+".join(s for s, _ in found), max((d for _, d in found), default=""),
                str(team.get("newcomer_check") or ""))


def _genre_tag(key: str, team: Mapping, src: Sources) -> dict:
    conf = str(team.get("genre_confidence") or "")
    if key in src.genre_overrides:
        return _tag("team", key, "genre", "manual:genre_overrides", src.genre_overrides[key].get("checked", ""), MANUAL_CONFIDENCE)
    if conf in GUESSED_GENRE:
        return _tag("team", key, "genre", "derived", src.as_of, conf)   # 매일 우리 데이터로 다시 계산 → 기준일이 확인 날짜
    found = [(s, src.profiles[(key, s)]["checked"]) for s in ("melon", "spotify")
             if (key, s) in src.profiles and src.profiles[(key, s)]["has_genre"]]
    return _tag("team", key, "genre", "+".join(s for s, _ in found), max((d for _, d in found), default=""), conf)


def id_confidence(melon: Mapping[str, Optional[Mapping]], spotify: Mapping[str, Optional[Mapping]],
                  pins: Iterable[Mapping]) -> Dict[Tuple[str, str], str]:
    """플랫폼 연결 확신도 {(플랫폼, 번호): high·mid} — 수집 때 남긴 이름 찾기 기록을 되짚는다.
    high = 같은 이름이 한 명뿐이거나, 수집기가 다른 근거로 확인했거나(confidence 칸), 사람이 번호를 고정함(artist_aliases platform_ids).
    mid  = 같은 이름이 여럿인데 이름으로 고른 연결."""
    out: Dict[Tuple[str, str], str] = {}
    for platform, matches in (("melon", melon), ("spotify", spotify)):
        for m in matches.values():
            if not m or not m.get("id"):
                continue
            conf = str(m.get("confidence") or ("high" if int(m.get("namesakes") or 1) <= 1 else "mid"))
            k = (platform, str(m["id"]))
            out[k] = "high" if "high" in (conf, out.get(k)) else conf
    for pin in pins:
        if pin.get("platform") and pin.get("id"):
            out[(str(pin["platform"]), str(pin["id"]))] = "high"
    return out


def video_checked(rows: Iterable[Mapping]) -> Dict[str, str]:
    """영상 원본 줄 → {영상 번호: 가장 최근에 받은 날} (무대·검색 영상의 확인 날짜)."""
    out: Dict[str, str] = {}
    for r in rows:
        vid, day = str(r.get("video_id") or ""), str(r.get("collected_at") or "")[:10]
        if vid and day > out.get(vid, ""):
            out[vid] = day
    return out


PLATFORM_ID = {"melon": re.compile(r"artistId=(\d+)"), "spotify": re.compile(r"open\.spotify\.com/artist/([A-Za-z0-9]+)")}
YT_LISTED = {"links", "indistreet", "indiego", "musicbrainz", "instagram"}   # 팀 페이지·프로필에 적힌 채널 (yt_search = 이름 검색)


def _link_tag(key: str, platform: str, url: str, src: Sources) -> dict:
    fld = f"link:{platform}"
    if platform in ("melon", "spotify"):
        p = src.profiles.get((key, platform))
        m = PLATFORM_ID[platform].search(url or "")
        conf = src.id_confidence.get((platform, m.group(1)), "") if m else ""
        return _tag("team", key, fld, f"{platform}_profile" if p else "", p["checked"] if p else "", conf)
    if platform == "youtube":
        y = src.yt_teams.get(key) or {}
        source = str(y.get("source") or "")
        return _tag("team", key, fld, source, str(y.get("checked") or ""), "high" if source in YT_LISTED else "mid" if source else "")
    if platform == "instagram":
        m = INSTA_HANDLE.search(url or "")
        handle = m.group(1).lower() if m else ""
        p = src.profiles.get(("@" + handle, "instagram")) or src.profiles.get((key, "instagram"))
        conf = src.ig_confidence.get((key, handle), "")
        if p:
            return _tag("team", key, fld, "instagram_profile", p["checked"], conf)
        site, day = src.sns_ig.get((key, handle), ("", ""))      # 인디스트릿·인디고 팀 페이지에 적힌 계정
        return _tag("team", key, fld, site, day, conf)
    return _tag("team", key, fld)


def _photo_tag(key: str, image: Mapping, src: Sources) -> dict:
    source = str(image.get("source") or "")
    state = src.yt_teams.get(key) if source == "youtube" else src.image_state.get(key)
    return _tag("team", key, "photo", source, str((state or {}).get("checked") or ""))


def _player_tag(key: str, player: Mapping, src: Sources) -> dict:
    kind = str(player.get("kind") or "")
    if kind == "itunes":
        checked = str((src.itunes.get(key) or {}).get("checked") or "")
    elif kind == "spotify":
        checked = (src.profiles.get((key, "spotify")) or {}).get("checked", "")
    elif player.get("source") == "official":
        checked = str((src.yt_teams.get(key) or {}).get("checked") or "")
    else:
        checked = src.video_checked.get(str(player.get("id") or ""), "")   # 무대·검색 영상 = 그 영상을 받은 날 (원본에 없으면 빈칸)
    return _tag("team", key, "player", f"{kind}:{player.get('source') or ''}".rstrip(":"), checked)


def team_tags(scope: Sequence[str], teams: Mapping[str, Mapping], links: Iterable[Mapping], images: Iterable[Mapping],
              players: Iterable[Mapping], src: Sources) -> List[dict]:
    """팀 값 꼬리표 — 값이 있는 칸만(빈 값엔 꼬리표 없음). 링크는 팀·플랫폼마다 첫 줄, 사진·바로 듣기는 팀마다 첫 줄."""
    in_scope = set(scope)
    first_link: Dict[str, Dict[str, str]] = {}
    for r in links:
        if r.get("team_key") in in_scope:
            first_link.setdefault(r["team_key"], {}).setdefault(str(r.get("platform") or ""), str(r.get("url") or ""))
    first_image: Dict[str, Mapping] = {}
    for r in images:
        first_image.setdefault(str(r.get("team_key")), r)
    first_player: Dict[str, Mapping] = {}
    for r in players:
        first_player.setdefault(str(r.get("team_key")), r)
    out: List[dict] = []
    for key in scope:
        t = teams.get(key)
        if not t:
            continue
        if (t.get("first_release") or "").strip():
            out.append(_debut_tag(key, t, src))
        if (t.get("primary_genre") or "").strip():
            out.append(_genre_tag(key, t, src))
        out += [_link_tag(key, p, url, src) for p, url in first_link.get(key, {}).items()]
        if key in first_image:
            out.append(_photo_tag(key, first_image[key], src))
        if key in first_player:
            out.append(_player_tag(key, first_player[key], src))
    return out


def venue_tags(venues: Iterable[str], match: Mapping[str, int], master: Sequence[Mapping],
               capacity: Mapping[str, Mapping]) -> List[dict]:
    """공연장 좌표·크기 꼬리표 — match = 우리 공연장 이름 → 마스터 목록 번호(scripts/venues_kr.py match_our_venues)."""
    out: List[dict] = []
    for v in venues:
        m = master[match[v]] if v in match else {}
        if m.get("lat") is not None and m.get("lon") is not None:
            out.append(_tag("venue", v, "venue_coords", str(m.get("geo_method") or ""), str(m.get("geo_checked") or ""),
                            str(m.get("geo_confidence") or "")))
        if m.get("type"):                                   # 종류 — 출처 = 근거 종류, 확인 날짜·확신도 = venue_profiles.type_tags
            import venue_profiles as vp
            tags = vp.type_tags(m)
            basis = str(m.get("type_basis") or "")
            src = ("manual" if basis.startswith("수동:") else "indiego" if "인디고" in basis else "kopis" if "KOPIS" in basis
                   else "rule" if basis and not basis.startswith("이전 조사") else "earlier")
            out.append(_tag("venue", v, "venue_type", src, str(tags["type_checked"] or ""), str(tags["type_confidence"] or "")))
        cap = capacity.get(v) or {}
        if cap.get("capacity"):
            out.append(_tag("venue", v, "venue_size", "venue_capacity", str(cap.get("checked") or ""), str(cap.get("confidence") or "")))
        elif m.get("capacity"):
            out.append(_tag("venue", v, "venue_size", "venues_kr", str(m.get("checked") or "")))
    return out


def outcome_tags(outcomes: Iterable[Mapping], raw: Mapping[Tuple[str, str], Mapping]) -> List[dict]:
    """정답 기록 꼬리표 — 원본 줄(팀·발표일)과 짝지어 수집 날짜를 붙인다. 못 찾으면 날짜 빈칸. 확신도 = 등급."""
    out = []
    for o in outcomes:
        hit = raw.get((o.get("team_key", ""), o.get("announced_date", "")))
        key = f"{o.get('team_key')}|{o.get('program')}|{o.get('announced_date')}"
        out.append(_tag("outcome", key, "outcome", f"raw_outcome:{hit['source']}" if hit else "",
                        hit["checked"] if hit else "", str(o.get("grade") or "")))
    return out


def field_group(fld: str) -> str:
    return "link" if fld.startswith("link:") else fld


def coverage(tags: Iterable[Mapping]) -> List[dict]:
    """항목별로 꼬리표 세 가지가 얼마나 채워졌나 — [{field, total, sourced, dated, with_confidence}]."""
    by: Dict[str, dict] = {}
    for t in tags:
        row = by.setdefault(field_group(t["field"]), {"field": field_group(t["field"]), "total": 0, "sourced": 0,
                                                      "dated": 0, "with_confidence": 0})
        row["total"] += 1
        row["sourced"] += bool(t.get("source"))
        row["dated"] += bool(t.get("checked_at"))
        row["with_confidence"] += bool(t.get("confidence"))
    return list(by.values())


# ---------- 읽기·실행 ----------
def read_csv(path: Path) -> List[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_csv(rows: Sequence[Mapping], path: Path, columns: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(columns), extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def write_json(data, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)


def latest_snapshot(snap_dir: Path = LAB / "snapshots") -> Tuple[str, Dict[str, int]]:
    files = sorted(p for p in snap_dir.glob("*.csv") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.csv", p.name))
    if not files:
        return "", {}
    return files[-1].stem, {r["team_key"]: int(r["rank"]) for r in read_csv(files[-1]) if (r.get("rank") or "").isdigit()}


def load_scope(top_n: int = TOP_N) -> Tuple[str, Dict[str, int], List[str], List[dict]]:
    """(기준일, 순위, 대상 팀 = 상위 top_n + 집계 대상 정답 팀, 정답 줄)."""
    as_of, ranks = latest_snapshot()
    outcomes = read_csv(LAB / "outcomes.csv")
    scope = [k for k, r in sorted(ranks.items(), key=lambda kv: kv[1]) if r <= top_n]
    seen = set(scope)
    for o in outcomes:
        if o.get("counted") == "true" and o["team_key"] not in seen:
            seen.add(o["team_key"])
            scope.append(o["team_key"])
    return as_of, ranks, scope, outcomes


def scope_venues(scope: Iterable[str], signals: Iterable[Mapping]) -> Dict[str, List[str]]:
    """팀 → 그 팀이 선 공연장 이름들(공연 갈래, 이름 있는 곳만)."""
    in_scope = set(scope)
    out: Dict[str, List[str]] = {}
    for s in signals:
        v = (s.get("venue") or "").strip()
        if s.get("team_key") in in_scope and s.get("branch") == GIG_BRANCH and v not in NOT_VENUE:
            if v not in out.setdefault(s["team_key"], []):
                out[s["team_key"]].append(v)
    return out


def venue_master() -> Tuple[List[dict], Dict[str, dict]]:
    return (read_json(CONFIG / "venues_kr.json", {}).get("venues", []),
            read_json(CONFIG / "venue_capacity.json", {}).get("venues", {}))


def match_venues(master: Sequence[dict], names: Iterable[str]) -> Dict[str, int]:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import venues_kr
    return venues_kr.match_our_venues(master, names)


def raw_outcome_index(key_of: Callable[[str], str]) -> Dict[Tuple[str, str], dict]:
    out: Dict[Tuple[str, str], dict] = {}
    for f in sorted(glob.glob(str(RAW / "raw_outcome_*.csv"))):
        for r in read_csv(Path(f)):
            k = (key_of(r.get("artist_text") or ""), (r.get("announced_at") or "")[:10])
            day = (r.get("collected_at") or "")[:10]
            if k not in out or day > out[k]["checked"]:
                out[k] = {"checked": day, "source": r.get("source") or "", "url": r.get("url") or ""}
    return out


def load_sources(as_of: str) -> Sources:
    profile_rows: List[dict] = []
    for f in sorted(glob.glob(str(RAW / "raw_artist_profile_*.csv"))):
        profile_rows += read_csv(Path(f))
    ig = {(a.get("artist_key", ""), str(i.get("handle") or "").lstrip("@").lower()): str(i.get("confidence") or "")
          for a in read_json(STATE / "artist_xref.json", []) for i in a.get("instagram") or []}
    sns: Dict[Tuple[str, str], Tuple[str, str]] = {}
    for site in ("indiego", "indistreet"):
        for team, e in read_json(STATE / f"{site}_sns.json", {}).items():
            if isinstance(e, dict) and e.get("instagram"):
                k = (team, str(e["instagram"]).lower())
                if str(e.get("checked") or "") > sns.get(k, ("", ""))[1]:
                    sns[k] = (site, str(e.get("checked") or ""))
    video_rows: List[dict] = []
    for f in sorted(RAW.glob("raw_video_2*.csv")):
        video_rows += read_csv(f)
    return Sources(
        as_of=as_of, sns_ig=sns, video_checked=video_checked(video_rows),
        id_confidence=id_confidence(read_json(STATE / "outcome_melon_match.json", {}), read_json(STATE / "spotify_match.json", {}),
                                    read_json(CONFIG / "artist_aliases.json", {}).get("platform_ids", [])),
        debut_overrides=read_json(CONFIG / "debut_overrides.json", {}).get("teams", {}),
        genre_overrides=read_json(CONFIG / "genre_overrides.json", {}).get("teams", {}),
        profiles=latest_profiles(profile_rows),
        itunes=read_json(STATE / "itunes.json", {}),
        musicbrainz=read_json(STATE / "musicbrainz.json", {}),
        yt_teams=read_json(STATE / "yt_channels.json", {}).get("teams", {}),
        image_state=read_json(STATE / "artist_images.json", {}),
        ig_confidence=ig,
    )


def make_key_of() -> Callable[[str], str]:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import artist_xref as ax
    index = ax.load_xref() if (STATE / "artist_xref.json").exists() else None
    return (lambda n: ax.canonical_key(n, index)) if index else ax.name_key


def main(argv: Optional[Sequence[str]] = None) -> int:
    if not STATE.exists():
        print("ℹ️ 수집 원본(data/raw/state)이 없어 꼬리표 표를 그대로 둡니다")
        return 0
    as_of, _ranks, scope, outcomes = load_scope()
    teams = {r["team_key"]: r for r in read_csv(LAB / "teams.csv")}
    in_scope = set(scope)
    tags = team_tags(scope, teams, read_csv(LAB / "links.csv"), read_csv(LAB / "images.csv"),
                     read_csv(LAB / "players.csv"), load_sources(as_of))
    venues = sorted({v for vs in scope_venues(scope, read_csv(LAB / "signals.csv")).values() for v in vs})
    master, capacity = venue_master()
    tags += venue_tags(venues, match_venues(master, venues), master, capacity)
    tags += outcome_tags([o for o in outcomes if o["team_key"] in in_scope], raw_outcome_index(make_key_of()))
    write_csv(tags, OUT, COLUMNS)
    cov = ", ".join(f"{c['field']} {c['dated']}/{c['total']}" for c in coverage(tags))
    print(f"✅ 확인 날짜 꼬리표 {len(tags)}줄 (날짜 있는 것/전체: {cov}) → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
