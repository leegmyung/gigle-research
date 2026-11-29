"""KOPIS 공연시설 → 우리 공연장 목록(config/venues_kr.json) 짝짓기·추가, 객석으로 체급(config/venue_capacity.json) 채우기

    python3 scripts/kopis_venue_link.py            # 숫자만 (파일 안 바꿈)
    python3 scripts/kopis_venue_link.py --apply    # venues_kr.json·venue_capacity.json 갱신 → 그다음 collect_kopis --rebuild

왜: KOPIS 공연장 칸은 'KT&G 상상마당 라이브홀 [마포]'·'Vel.R 벨르 (구. 벨로주 [홍대])'처럼 우리 목록과 표기가 다르고,
끝의 [지역] 괄호는 공연장 묶기(venue_xref) 키에서 지워져 마포·부산 상상마당이 한 곳으로 섞인다. 그래서
  1) 공연 상세의 '시설 (홀)'에서 홀을 읽어 '공연장 = 시설의 홀 하나'로 본다 (올림픽공원 → 올림픽홀·KSPO DOME 따로, 객석도 홀별).
  2) 우리 목록과 짝 (시·도가 다르면 짝짓지 않음), 짝이면 그 항목에 kopis_ids(근거 = KOPIS 시설·홀 ID)를 붙인다.
     · 이름(대표·별칭·our_names·config/venue_aliases.json 다른 표기) 같고 + 도로명 주소 같음 / 좌표 300m 안 /
       같은 구(좌표가 10km 넘게 어긋나지 않을 때) → 짝.
     · 이름이 달라도 도로명 주소가 같고, 일반 낱말(아트홀·클럽·라이브 …)을 뺀 이름이 겹치고(한글 2·영문 3글자),
       같은 기관의 다른 홀(이화여대 영산극장/삼성홀)이 아니며, 그 주소의 후보가 하나 → 짝 (여럿이면 옛 이름 괄호를 빼고
       지금 이름이 통째로 들어간 항목 → 홀 이름이 들어간 항목 순으로 고름).
     · 주소만 같고 이름이 전혀 안 겹치면 사람 확인(추가도 안 함). 같은 주소에 다른 홀만 있으면 새 공연장.
     · 홀로 짝이 없으면 홀 3개 이하 시설은 시설 이름으로 짝 (올림픽공원·벡스코 같은 큰 단지는 홀별로 따로).
  3) 짝이 없으면 KOPIS 시설 상세(주소·좌표·객석)로 새 항목 추가 (added_by = kopis, 이름 앞에 [지역]을 옮겨 '부산 KBS홀',
     시·도를 모르는 해외 공연장은 추가 안 함, 객석 2,000 이상은 mainstream).
  4) 객석 = 체급: venue_capacity.json 에 그 공연장이 없을 때만 KOPIS 객석으로 넣는다 (좌석 기준, confidence mid).
collect_kopis 는 venue_names() 로 공연장 칸에 우리 목록 이름(our_venue 우선)을 쓴다.
다른 작업자도 venues_kr.json 을 고치므로 --apply 는 쓰기 직전에 파일을 새로 읽고 바뀐 항목만 고친다.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import kopis_api as ka
import venue_xref as vx
import venues_kr as vk

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "venues_kr.json"
CAPACITY = ROOT / "config" / "venue_capacity.json"
ALIASES = ROOT / "config" / "venue_aliases.json"
REVIEW_OUT = ROOT / "data" / "raw" / "state" / "kopis_venue_review.json"   # 사람 확인할 짝 → review_queue 이유 venue   # 같은 곳 다른 표기(사람 확인) — 이름이 달라도 짝
KST = timezone(timedelta(hours=9))
NEAR_KM = 0.3              # 이름이 같을 때 같은 곳으로 보는 거리
DISTRICT_KM = 10.0         # 이름·구가 같을 때 좌표가 이보다 멀면 다른 곳 (좌표 오류는 구 안쪽으로 봄)
FALLBACK_MAX_HALLS = 3     # 홀로 짝이 없을 때 시설 이름으로 짝지어도 되는 홀 수 (올림픽공원·벡스코 같은 큰 단지는 홀별로 둠)
SAME_SPOT_KM = 0.05        # 이름이 달라도 같은 곳으로 보는 거리 (같은 건물)
BIG_SEATS = 2000           # 이 이상이면 mainstream (출처 공백 목록에서 뺌)
OPEN_DAYS = 365            # 마지막 KOPIS 공연이 이 안이면 status open
NO_MATCH = "짝 없음"
ADDRESS_ONLY = "주소만 같음(이름이 달라 사람 확인 필요)"
REGION_TAG = re.compile(r"^(?P<base>.*?)\s*\[(?P<tag>[^\]]+)\]\s*$")
TRAILING_PAREN = re.compile(r"\s*\([^()]*\)\s*$")

Site = Dict[str, object]


# ---------- 이름·홀 ----------

def split_hall(fcltynm: str) -> Tuple[str, str]:
    """상세의 '시설 (홀)' → (시설, 홀). 괄호 안 괄호도 한 덩어리로."""
    t = " ".join((fcltynm or "").split())
    if not t.endswith(")"):
        return t, ""
    depth = 0
    for i in range(len(t) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(t[i], 0)
        if depth == 0:
            return t[:i].strip() or t, t[i + 1:-1].strip()
    return t, ""


def region_front(name: str) -> str:
    """'KBS홀 [부산]' → '부산 KBS홀' — 끝 [지역]은 venue_xref 키에서 지워져 지점이 섞이므로 앞으로 옮긴다."""
    m = REGION_TAG.match(" ".join((name or "").split()))
    if not m:
        return " ".join((name or "").split())
    base, tag = m.group("base").strip(), m.group("tag").strip()
    return base if base.startswith(tag) else f"{tag} {base}"


def _squash(text: str) -> str:
    return vx.NOT_WORD.sub("", unicodedata.normalize("NFKC", text or "").lower())


def _key(name: str) -> str:
    return "" if not name or vx.is_generic(name) else vx.venue_key(name)


def _same_hall(hall: str, name: str) -> bool:
    a, b = _squash(hall), _squash(name)
    return bool(a) and bool(b) and (a == b or (len(a) >= 2 and len(b) >= 2 and (a in b or b in a)))


def _in_facility(hall: str, facility: str) -> bool:
    return bool(_squash(hall)) and _squash(hall) in _squash(facility)


def _hall_site_name(facility: str, hall: str) -> str:
    if _in_facility(hall, facility):
        return region_front(facility)
    tag = REGION_TAG.match(facility)
    if hall.split()[:1] == facility.split()[:1]:
        return region_front(f"{hall} [{tag.group('tag')}]" if tag else hall)
    return f"{region_front(facility)} {hall}"


def site(fac: dict, hall_name: str) -> Site:
    """KOPIS 시설 상세 + 공연 상세의 홀 이름 → 공연장 하나 (id = 홀 ID, 홀이 하나뿐이거나 모르면 시설 ID)."""
    halls = fac.get("halls") or []
    facility = " ".join((fac.get("fcltynm") or "").split())
    multi = len(halls) > 1 or (fac.get("mt13cnt") or 1) > 1
    base = {"mt10id": fac.get("mt10id", ""), "facility": facility, "adres": fac.get("adres", ""),
            "la": fac.get("la"), "lo": fac.get("lo"), "fcltychartr": fac.get("fcltychartr", ""),
            "n_halls": max(len(halls), fac.get("mt13cnt") or 1)}
    if not multi:
        seats = fac.get("seatscale") or (halls[0].get("seats") if halls else None)
        return {**base, "id": fac.get("mt10id", ""), "name": region_front(facility), "hall": "", "seats": seats or None,
                "main": True}
    hits = [h for h in halls if hall_name and _same_hall(hall_name, h.get("name", ""))]
    if len(hits) != 1:
        return {**base, "id": fac.get("mt10id", ""), "name": region_front(facility), "hall": "", "seats": None,
                "main": False}
    h = hits[0]
    return {**base, "id": h.get("id") or fac.get("mt10id", ""), "name": _hall_site_name(facility, h["name"]),
            "hall": h["name"], "seats": h.get("seats") or None, "main": _in_facility(h["name"], facility)}


def tier_of(capacity: Optional[int], tiers: Sequence[dict]) -> Optional[str]:
    if not capacity:
        return None
    for t in tiers:
        if t.get("max") is None or capacity <= t["max"]:
            return t["tier"]
    return None


# ---------- 짝짓기 ----------

def _km(a_lat, a_lon, b_lat, b_lon) -> Optional[float]:
    if None in (a_lat, a_lon, b_lat, b_lon):
        return None
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def _entry_keys(e: dict) -> set:
    return {k for k in (_key(n) for n in [e.get("name", ""), *e.get("aliases", []), *e.get("our_names", [])]) if k}


def _site_keys(s: Site) -> set:
    if s["hall"] and not s["main"]:
        names = [s["name"], s["hall"]]
    else:
        names = [s["name"], region_front(str(s["facility"]))]   # 끝 [지역]이 남은 원래 이름은 키에서 지역이 지워져 쓰지 않음
    return {k for k in (_key(str(n)) for n in names) if k}


def _address(adres: str) -> str:
    return TRAILING_PAREN.sub("", adres or "").strip()


GENERIC_PARTS = ("복합문화공간", "문화공간", "아트센터", "아트홀", "라이브홀", "라이브하우스", "공연장", "소극장", "스튜디오",
                 "극장", "센터", "클럽", "카페", "라이브", "아트", "홀", "livehouse", "livehall", "studio", "center",
                 "theater", "club", "cafe", "hall", "live", "art", "the")
HANGUL = re.compile(r"[가-힣]")
# 곁 홀 증거에서 빼는 흔한 낱말 — '티켓링크 라이브 아레나'의 '라이브'가 '뮤즈라이브' 안에 있다고 붙던 일 (2026-11-29).
# '대극장'·'소극장'처럼 홀을 가르는 낱말은 남긴다(서강대 메리홀 대극장).
HALL_GENERIC = frozenset({"라이브", "아레나", "홀", "스테이지", "아트", "live", "arena", "hall", "stage", "art"})
AREA_WORDS = {"홍대", "마포", "합정", "신촌", "이태원", "망원", "상수", "연남", "서교", "강남", "을지로", "성수", "대학로"}


def _core(name: str) -> str:
    c = _squash(name)
    for g in GENERIC_PARTS:
        c = c.replace(g, "")
    return c


def _overlap(a: str, b: str) -> bool:
    """한글은 2글자, 영문·숫자는 3글자 이상 겹치면 겹침 ('ve'·'el' 같은 영문 2글자는 우연)."""
    short, long_ = sorted((a, b), key=len)
    for n in (2, 3):
        for i in range(len(short) - n + 1):
            piece = short[i:i + n]
            if (n == 2) == bool(HANGUL.search(piece)) and piece in long_:
                return True
    return False


def _tokens(name: str, area: set) -> set:
    return {w for w in (_squash(x) for x in re.split(r"[\s()\[\],·&/]+", name)) if w and w not in area}


SAME, OTHER_HALL, UNKNOWN = "same", "other_hall", "unknown"


def _similar(site_name: str, entry_name: str, e: dict) -> str:
    """이름이 다를 때: SAME = 일반 낱말을 뺀 이름이 2글자 이상 겹침 · OTHER_HALL = 같은 기관의 다른 홀(이화여대 영산극장/삼성홀)
    · UNKNOWN = 겹치는 이름 없음(사람 확인)."""
    area = AREA_WORDS | set(vk.SIDO) | {_squash(e.get("city", "")), _squash(re.sub(r"[구군시]$", "", e.get("district", "")))}
    if not _overlap(_core(site_name), _core(entry_name)):
        return UNKNOWN
    ta, tb = _tokens(site_name, area), _tokens(entry_name, area)
    if ta & tb:
        la = {w for w in ta - tb if _core(w)}
        lb = {w for w in tb - ta if _core(w)}
        if la and lb and not _overlap(_core(" ".join(la)), _core(" ".join(lb))):
            return OTHER_HALL
    return SAME


def _main_name(name: str) -> str:
    """'Vel.R 벨르 (구. 벨로주 [홍대])' → 'Vel.R 벨르' (옛 이름 괄호 뺌)."""
    return re.sub(r"\s*\(\s*구\s*[.,]?[^()]*(?:\([^()]*\)[^()]*)*\)", "", name).strip() or name


def _hall_evidence(s: Site, entry_names: Iterable[str], e: dict) -> bool:
    """곁 홀의 '홀만의 낱말'(시설 이름·지역 낱말을 뺀 것, 2글자 이상)이 우리 항목 이름에 그대로 들어 있는가."""
    area = AREA_WORDS | set(vk.SIDO) | {_squash(e.get("city", ""))}
    own = _tokens(str(s["hall"]), area) - _tokens(str(s["facility"]), area) - HALL_GENERIC
    names = [_squash(n) for n in entry_names if n]
    return any(len(w) >= 2 and any(w in n for n in names) for w in own)


def _alias_names(master: Sequence[dict], rules: Iterable[dict]) -> Dict[int, List[str]]:
    """config/venue_aliases.json 규칙 → {목록 번호: 다른 표기들} (규칙의 대표 이름이 그 항목의 이름·our_venue·별칭일 때)."""
    out: Dict[int, List[str]] = {}
    for r in rules:
        for i, e in enumerate(master):
            if r.get("venue") in {e.get("name"), e.get("our_venue"), *e.get("aliases", [])}:
                out.setdefault(i, []).extend(r.get("variants", []))
    return out


def link(s: Site, master: Sequence[dict], alias_rules: Iterable[dict] = ()) -> Tuple[Optional[int], str]:
    """KOPIS 공연장 → (우리 목록 번호 또는 None, 근거)."""
    prov = _region(s)["province"]
    road = vx.address_key(str(s["adres"]))
    keys = _site_keys(s)
    extra = _alias_names(master, alias_rules)
    district = _region(s)["district"]
    strong, weak, other, addr_only = [], [], [], []
    for i, e in enumerate(master):
        if prov and e.get("province") and e["province"] != prov:
            continue
        same_road = bool(road) and road == vx.address_key(e.get("address", ""))
        dist = _km(s["la"], s["lo"], e.get("lat"), e.get("lon"))
        names = _entry_keys(e) | {k for k in (_key(n) for n in extra.get(i, [])) if k}
        same_district = (bool(district) and district == e.get("district")
                         and (dist is None or dist <= DISTRICT_KM))      # 좌표가 구 밖으로 멀면 다른 곳
        if keys & names and (same_road or (dist is not None and dist <= NEAR_KM) or same_district):
            how = "도로명 주소" if same_road else "좌표 300m 안" if dist is not None and dist <= NEAR_KM else "시·도·구"
            strong.append((i, same_road, how))
        elif s["main"] and same_road:
            e_names = [n for n in (e.get("name", ""), *e.get("aliases", []), *extra.get(i, [])) if n]
            verdicts = {_similar(n, en, e) for n in (str(s["name"]), str(s["facility"])) for en in e_names}
            (weak if SAME in verdicts else other if OTHER_HALL in verdicts else addr_only).append(i)
        elif s["hall"] and same_road and _hall_evidence(s, [e.get("name", ""), *e.get("aliases", []), *extra.get(i, [])], e):
            weak.append(i)                    # 곁 홀: 그 홀 이름이 우리 항목 이름에 있음 (서강대 메리홀 대극장)
    if len(strong) == 1:
        return strong[0][0], f"이름·{strong[0][2]} 같음"
    if len(strong) > 1:
        by_road = [i for i, r, _ in strong if r]
        return (by_road[0], "이름·도로명 주소 같음") if len(by_road) == 1 else (None, "이름 같은 후보 여러 곳")
    if len(weak) > 1:                        # 옛 이름 괄호를 빼고 다시 (Vel.R 벨르 (구. 벨로주 [홍대]) → 벨르)
        main = _main_name(str(s["name"]))
        weak = [i for i in weak if any(_similar(main, n, master[i]) == SAME
                                       for n in (master[i].get("name", ""), *master[i].get("aliases", [])) if n)]
        mc = _core(main)
        inside = [i for i in weak if any(len(c) >= 2 and (c in mc or mc in c)
                                         for c in (_core(n) for n in (master[i].get("name", ""), *master[i].get("aliases", [])) if n))]
        weak = inside if len(inside) == 1 else weak      # 지금 이름이 통째로 들어간 항목 (벨르 ⊂ Vel.R 벨르)
        if len(weak) > 1 and s["hall"]:      # 같은 건물 여러 층: 홀 이름이 들어간 항목 (부산 상상마당 3층 라이브홀)
            weak = [i for i in weak if any(_squash(str(s["hall"])) in _squash(n)
                                           for n in (master[i].get("name", ""), *master[i].get("aliases", [])) if n)]
        if len(weak) != 1:
            return None, "후보 여러 곳"
    if len(weak) == 1:
        return weak[0], "도로명 주소 같고 이름 일부 같음" if s["main"] else "도로명 주소·홀 이름 같음"
    if addr_only:
        return None, ADDRESS_ONLY
    if s["hall"] and not s["main"] and int(s.get("n_halls") or 1) <= FALLBACK_MAX_HALLS:
        i, why = link({**s, "hall": "", "main": False, "name": region_front(str(s["facility"]))}, master, alias_rules)
        if i is not None and why.startswith("이름"):
            return i, "시설 이름으로 짝(홀 구분 없음) — " + why
    return None, NO_MATCH                    # 같은 주소에 다른 홀만 있으면 새 공연장


# ---------- 새 항목·체급 ----------

def _where(s: Site) -> str:
    return str(s["facility"]) + (f" · {s['hall']}" if s.get("hall") else "")


def _region(s: Site) -> Dict[str, str]:
    """주소 → 시·도/도시/구 · 주소가 없거나 못 읽으면 시설 이름의 [지역] 괄호(부산 등) · 해외면 빈 시·도."""
    region = vk.parse_region(_address(str(s["adres"])))
    if region["province"]:
        return region
    tag = REGION_TAG.match(str(s["facility"]))
    prov = vk.SIDO.get(tag.group("tag").split()[0], "") if tag else ""
    return {"province": prov, "city": prov if prov in vk.METRO else "", "district": ""}


LIVE_WORDS = re.compile(r"클럽|club|라이브|live|펍|pub|재즈|jazz|바$|\bbar\b", re.I)
PUBLIC_HALL = ("공공(문예회관)", "국립")


def venue_type(name: str, chartr: str) -> str:
    """이름 규칙(venues_kr.guess_type)은 아무 낱말도 안 맞으면 'live_club'으로 떨어지므로, 이름에 근거가 있을 때만 쓴다.
    근거가 없으면 KOPIS 시설 특성이 문예회관·국립이면 hall, 아니면 빈칸(유형 미정 — 대강당·체육관·도서관 등)."""
    guess = vk.guess_type(name)
    if guess != "live_club" or LIVE_WORDS.search(name):
        return guess
    return "hall" if chartr.startswith(PUBLIC_HALL) else ""


def new_entry(s: Site, today: str) -> Optional[dict]:
    """KOPIS 시설 → 새 목록 항목. 시·도를 모르면(해외 공연장 등) None."""
    region = _region(s)
    if not region["province"]:
        return None
    seats = s.get("seats")
    last = str(s.get("last") or "")
    recent = bool(last) and (date.fromisoformat(today) - date.fromisoformat(last[:10])).days <= OPEN_DAYS
    e = {"name": s["name"], "aliases": [], "our_names": [], "province": region["province"],
         "city": region["city"] or region["province"], "district": region["district"],
         "address": _address(str(s["adres"])), "type": venue_type(str(s["name"]), str(s.get("fcltychartr") or "")),
         "type_basis": f"자동: 이름 규칙 · KOPIS 시설 특성 '{s.get('fcltychartr') or '?'}'",
         "capacity": seats, "status": "open" if recent else "unknown",
         "status_note": f"KOPIS 대중음악 공연 {s.get('nights', 0)}일, 마지막 {last or '?'} ({today} 확인)",
         "sources": [{"url": ka.facility_url(str(s["mt10id"])), "note": f"KOPIS 공연시설 정보 — {_where(s)}: 주소·좌표·객석"}],
         "checked": today, "added_by": "kopis", "kopis_ids": [s["id"]]}
    if seats:
        e["capacity_note"] = f"KOPIS 등록 객석 수 {seats}석 (좌석 기준 — 스탠딩은 더 많을 수 있음)"
    if s.get("la") and s.get("lo"):
        e.update({"lat": round(float(s["la"]), 6), "lon": round(float(s["lo"]), 6), "geo_confidence": "high",
                  "geo_method": "kopis", "geo_checked": today})
    if seats and seats >= BIG_SEATS:
        e["mainstream"] = True
    return e


def capacity_entry(s: Site, tiers: Sequence[dict], today: str) -> Optional[dict]:
    seats = s.get("seats")
    if not seats:
        return None
    return {"capacity": seats, "tier": tier_of(seats, tiers), "checked": today, "seats": seats, "standing": None,
            "source": ka.facility_url(str(s["mt10id"])),
            "source_note": f"KOPIS 공연시설 정보 '{_where(s)}' 등록 객석 {seats}석 (좌석 기준 — 스탠딩은 더 많을 수 있음)",
            "confidence": "mid", "added_by": "kopis"}


def venue_names(cfg: dict) -> Dict[str, str]:
    """{KOPIS 시설·홀 ID: 공연 원본 공연장 칸에 쓸 이름(our_venue 우선)}"""
    return {k: e.get("our_venue") or e["name"] for e in cfg.get("venues", []) for k in e.get("kopis_ids", [])}


def _unique_name(name: str, s: Site, taken: set) -> str:
    if name not in taken:
        return name
    region = _region(s)
    for pre in (region["city"], region["district"]):
        cand = f"{pre} {name}" if pre and not name.startswith(pre) else ""
        if cand and cand not in taken:
            return cand
    return f"{name} {s['id']}"


def _fill(e: dict, s: Site, today: str, has_cap: bool) -> None:
    if e.get("capacity") is None and s.get("seats") and not has_cap:
        e["capacity"] = s["seats"]
        e["capacity_note"] = f"KOPIS 등록 객석 수 {s['seats']}석 (좌석 기준 — 스탠딩은 더 많을 수 있음, {today} 확인)"
    if e.get("lat") is None and s.get("la") and s.get("lo"):
        e.update({"lat": round(float(s["la"]), 6), "lon": round(float(s["lo"]), 6), "geo_confidence": "high",
                  "geo_method": "kopis", "geo_checked": today})


def apply(sites: Iterable[Site], cfg: dict, cap: dict, today: str,
          alias_rules: Iterable[dict] = ()) -> Tuple[dict, dict, Dict[str, str], dict]:
    """(새 venues_kr, 새 venue_capacity, {KOPIS ID: 공연장 이름}, 숫자). 입력은 바꾸지 않는다. 여러 번 돌려도 같다."""
    cfg, cap = copy.deepcopy(cfg), copy.deepcopy(cap)
    master: List[dict] = cfg.setdefault("venues", [])
    caps: Dict[str, dict] = cap.setdefault("venues", {})
    tiers = cap.get("tiers") or []
    by_id = {k: i for i, e in enumerate(master) for k in e.get("kopis_ids", [])}
    report: dict = {"linked": 0, "added": 0, "skipped": 0, "capacity_added": 0, "reasons": {}}
    names: Dict[str, str] = {}
    for s in sorted(sites, key=lambda x: (-int(x.get("nights") or 0), str(x["id"]))):
        i = by_id.get(str(s["id"]))
        if i is None:
            i, why = link(s, master, alias_rules)
            report["reasons"][why] = report["reasons"].get(why, 0) + 1
            if i is not None:
                master[i]["kopis_ids"] = sorted({*master[i].get("kopis_ids", []), str(s["id"])})
                report["linked"] += 1
            else:
                e = None if why != NO_MATCH else new_entry(
                    {**s, "name": _unique_name(str(s["name"]), s, {m["name"] for m in master})}, today)
                if e is None:               # 후보가 여럿(사람 확인 필요)이거나 해외 공연장 → 그대로 둠
                    report["skipped"] += 1
                    continue
                master.append(e)
                i = len(master) - 1
                report["added"] += 1
            by_id[str(s["id"])] = i
        e = master[i]
        name = e.get("our_venue") or e["name"]
        _fill(e, s, today, name in caps)
        if name not in caps:
            c = capacity_entry(s, tiers, today)
            if c:
                caps[name] = c
                report["capacity_added"] += 1
        names[str(s["id"])] = name
    return cfg, cap, names, report


def review_items(sites: Iterable[Site], master: Sequence[dict], alias_rules: Iterable[dict] = (),
                 linked: Iterable[str] = ()) -> List[dict]:
    """짝도 새 공연장도 아닌 것(주소만 같음·후보 여러 곳) → 사람 확인 목록 (scripts/review_queue.py 이유 venue)."""
    done, rules, out = set(linked), list(alias_rules), []
    for s in sorted(sites, key=lambda x: (-int(x.get("nights") or 0), str(x["id"]))):
        if str(s["id"]) in done:
            continue
        i, why = link(s, master, rules)
        if i is not None or why == NO_MATCH:
            continue
        road = vx.address_key(str(s["adres"]))
        cands = [e["name"] for e in master if road and vx.address_key(e.get("address", "")) == road]
        out.append({"id": str(s["id"]), "kopis_name": str(s["name"]), "address": _address(str(s["adres"])),
                    "nights": int(s.get("nights") or 0), "why": why, "candidates": cands,
                    "url": ka.facility_url(str(s["mt10id"]))})
    return out


def strip_kopis(cfg: dict, cap: dict) -> Tuple[dict, dict]:
    """이 스크립트가 넣은 것만 뺀 새 사본 (규칙을 바꾼 뒤 --redo): added_by kopis 항목·kopis_ids·KOPIS 체급 항목.
    빈 칸에 채운 객석·좌표는 그대로 둔다 (다시 돌려도 같은 값)."""
    cfg, cap = copy.deepcopy(cfg), copy.deepcopy(cap)
    cfg["venues"] = [{k: v for k, v in e.items() if k != "kopis_ids"} for e in cfg.get("venues", [])
                     if e.get("added_by") != "kopis"]
    cap["venues"] = {k: v for k, v in (cap.get("venues") or {}).items() if (v or {}).get("added_by") != "kopis"}
    return cfg, cap


# ---------- 상세 모음 → 공연장 ----------

def sites_from_cache(perfs: Dict[str, dict], facs: Dict[str, dict]) -> List[Site]:
    """팀을 잡은(행이 생긴) KOPIS 공연 → 공연장별 {site…, nights, last}."""
    acc: Dict[str, Site] = {}
    days: Dict[str, set] = {}
    for d in perfs.values():
        f = facs.get(d.get("mt10id", "")) or {}
        if not d.get("fetched") or not d.get("performers") or not f.get("fcltynm"):
            continue
        s = site(f, split_hall(d.get("fcltynm", ""))[1])
        acc.setdefault(str(s["id"]), s)
        days.setdefault(str(s["id"]), set()).add(d.get("prfpdfrom", ""))
    return [{**s, "nights": len(days[k]), "last": max(days[k])} for k, s in acc.items()]


def _write_json(path: Path, data: dict, original_text: str) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + ("\n" if original_text.endswith("\n") else ""),
                    encoding="utf-8")


def main(argv: Sequence[str]) -> int:
    import collect_kopis as ck
    ap = argparse.ArgumentParser(description="KOPIS 공연시설 ↔ venues_kr.json 짝·추가, venue_capacity.json 체급 채우기")
    ap.add_argument("--apply", action="store_true", help="두 설정 파일을 고침 (그다음 collect_kopis --rebuild)")
    ap.add_argument("--redo", action="store_true", help="이 스크립트가 넣은 것을 빼고 처음부터 다시 짝짓기 (규칙 바꾼 뒤)")
    args = ap.parse_args(argv)
    today = datetime.now(KST).date().isoformat()
    sites = sites_from_cache(ck.load_cache(ck.PERF_CACHE), ck.load_cache(ck.FAC_CACHE))
    cfg_text, cap_text = CONFIG.read_text(encoding="utf-8"), CAPACITY.read_text(encoding="utf-8")
    rules = (json.loads(ALIASES.read_text(encoding="utf-8")).get("aliases") or []) if ALIASES.exists() else []
    cfg0, cap0 = json.loads(cfg_text), json.loads(cap_text)
    if args.redo:
        cfg0, cap0 = strip_kopis(cfg0, cap0)
    cfg, cap, names, report = apply(sites, cfg0, cap0, today, rules)
    problems = vk.validate(cfg)
    linked = {k for e in cfg.get("venues", []) for k in e.get("kopis_ids", [])}
    items = review_items(sites, [e for e in cfg.get("venues", []) if e.get("added_by") != "kopis"], rules, linked)
    REVIEW_OUT.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_OUT.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"  사람 확인 {len(items)}곳 → {REVIEW_OUT.relative_to(ROOT)} (review_queue 이유 venue)")
    print(f"KOPIS 공연장 {len(sites)}곳 → 우리 목록과 짝 {report['linked']} · 새로 추가 {report['added']} · "
          f"체급 새로 {report['capacity_added']} (근거별 {report['reasons']})")
    if problems:
        print("  ⚠️ venues_kr 검사 문제:", "; ".join(problems[:10]))
        return 1
    if args.apply:
        _write_json(CONFIG, cfg, cfg_text)
        _write_json(CAPACITY, cap, cap_text)
        print(f"  → {CONFIG.relative_to(ROOT)} ({len(cfg['venues'])}곳), {CAPACITY.relative_to(ROOT)} — 다음: collect_kopis --rebuild")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
