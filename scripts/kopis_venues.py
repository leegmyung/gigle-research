"""KOPIS 공연시설 ↔ 공연장 마스터 목록(config/venues_kr.json) 짝짓기 → 빈 수용 인원·좌표 채우기 제안

    python3 scripts/kopis_venues.py            # 짝 목록만 (docs/kopis_venues.md) — 파일은 안 바꿈
    python3 scripts/kopis_venues.py --apply    # 확신도 high 인 짝만, 비어 있는 칸(capacity·lat/lon)만 채움

공연시설 정보: collect_kopis.py 가 모은 data/raw/state/kopis_facilities.json(대중음악 공연이 열린 시설)
             + 그걸로 못 찾은 공연장은 KOPIS 공연시설 목록을 이름으로 찾아(prfplc?shprfnmfct=) 상세를 더 받는다.
확신도: high = 이름(대표·별칭·our_names) 같음 + 도로명 주소(도로명+건물번호) 같음, 후보가 하나뿐
        medium = 이름 같고 구·군 또는 시·도만 같음(같은 구의 다른 지점 — 예: 벨로주 홍대/망원) / 주소만 같고 이름 다름 /
                 high 후보가 여럿
        (이름 같아도 시·도가 다르면 다른 지점이라 짝짓지 않음)
수용 인원: KOPIS 는 '객석 수'(좌석) — venues_kr 규칙(스탠딩 최대, 없으면 좌석)상 비어 있을 때만 채우고 capacity_note 에 적는다.
           공연장이 여러 개인 시설은 이름이 같은 공연장(홀)이 있을 때만 그 홀 객석을 쓴다.
           config/venue_capacity.json 에 스탠딩 수용 인원이 이미 있는 곳(예: 롤링홀 450)은 좌석 수로 채우지 않는다.
다른 작업자도 venues_kr.json 을 고치므로 --apply 는 쓰기 직전에 파일을 새로 읽고 바뀐 칸만 고친다.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import collect_kopis as ck
import kopis_api as ka
import venue_xref as vx
import venues_kr as vk

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "venues_kr.json"
DOC = ROOT / "docs" / "kopis_venues.md"
CAPACITY_FILE = ROOT / "config" / "venue_capacity.json"
KST = timezone(timedelta(hours=9))
SEARCH_ROWS = 10
MAX_SEARCH = 450          # 이름 찾기 호출 상한 (마스터 목록 크기 정도)


def entry_keys(e: dict) -> set:
    names = [e.get("name", ""), *e.get("aliases", []), *e.get("our_names", [])]
    return {vx.venue_key(n) for n in names if n and not vx.is_generic(n) and vx.venue_key(n)}


def _fac_keys(f: dict) -> set:
    names = [f.get("fcltynm", ""), *(h.get("name", "") for h in f.get("halls", []) if len(f.get("halls", [])) == 1)]
    return {vx.venue_key(n) for n in names if n and not vx.is_generic(n) and vx.venue_key(n)}


def seats_for(e: dict, f: dict) -> Optional[int]:
    halls = f.get("halls") or []
    if len(halls) <= 1 and (f.get("mt13cnt") or 1) <= 1:
        seats = f.get("seatscale") or (halls[0].get("seats") if halls else None)
        return seats or None
    keys = entry_keys(e)
    hits = [h for h in halls if h.get("name") and vx.venue_key(h["name"]) in keys]
    return (hits[0].get("seats") or None) if len(hits) == 1 else None


def _grade(e: dict, f: dict) -> Tuple[str, str]:
    region = vk.parse_region(f.get("adres", ""))
    same_prov = bool(region["province"]) and region["province"] == e.get("province")
    same_dist = same_prov and bool(region["district"]) and region["district"] == e.get("district")
    a1, a2 = vx.address_key(e.get("address", "")), vx.address_key(f.get("adres", ""))
    same_addr = bool(a1) and a1 == a2
    name = bool(entry_keys(e) & _fac_keys(f))
    if name and region["province"] and e.get("province") and not same_prov:
        return "", ""
    if name and same_addr:
        return "high", "이름·도로명 주소 같음"
    if name and same_dist:
        return "medium", "이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음)"
    if name and same_prov:
        return "medium", "이름·시·도만 같음"
    if same_addr and (same_prov or not region["province"]):
        return "medium", "주소만 같음(이름 다름)"
    return "", ""


def _proposal(e: dict, f: dict, conf: str, reason: str) -> dict:
    return {"venue": e["name"], "mt10id": f["mt10id"], "kopis_name": f.get("fcltynm", ""),
            "kopis_address": f.get("adres", ""), "seats": seats_for(e, f), "la": f.get("la"), "lo": f.get("lo"),
            "confidence": conf, "reason": reason}


def match_entry(e: dict, facilities: Sequence[dict]) -> Optional[dict]:
    graded = [(c, r, f) for f in facilities for c, r in [_grade(e, f)] if c]
    if not graded:
        return None
    highs = [g for g in graded if g[0] == "high"]
    if len(highs) == 1:
        return _proposal(e, highs[0][2], "high", highs[0][1])
    if len(highs) > 1:
        same_addr = [g for g in highs if "도로명" in g[1]]
        if len(same_addr) == 1:
            return _proposal(e, same_addr[0][2], "high", same_addr[0][1])
        ids = ", ".join(g[2]["mt10id"] for g in highs)
        return _proposal(e, highs[0][2], "medium", f"high 후보 여러 곳({ids})")
    c, r, f = graded[0]
    return _proposal(e, f, c, r if len(graded) == 1 else f"{r} · 후보 {len(graded)}곳")


def capacity_file_names(path: Path = CAPACITY_FILE) -> set:
    """config/venue_capacity.json 에 수용 인원(스탠딩 우선)이 이미 있는 공연장 이름."""
    venues = (vk.load_json(path, {}) or {}).get("venues", {})
    return {n for n, v in venues.items() if isinstance(v, dict) and v.get("capacity")}


def _names(v: dict) -> set:
    return {v.get("name", ""), v.get("our_venue", ""), *v.get("aliases", []), *v.get("our_names", [])} - {""}


def apply_high(cfg: dict, proposals: Sequence[Optional[dict]], today: str,
               skip_capacity: Iterable[str] = ()) -> Tuple[dict, List[dict]]:
    """high 짝만, 빈 칸만 채운 새 cfg 와 바뀐 목록. 원래 cfg 는 바꾸지 않는다.
    skip_capacity = 수용 인원 파일(venue_capacity.json, 스탠딩 기준)에 값이 있는 이름 — 좌석 수로 덮지 않는다."""
    skip = set(skip_capacity)
    new = copy.deepcopy(cfg)
    by_name = {p["venue"]: p for p in proposals if p and p["confidence"] == "high"}
    changes = []
    for v in new.get("venues", []):
        p = by_name.get(v.get("name"))
        if not p:
            continue
        changed = []
        if v.get("capacity") is None and p.get("seats") and not (_names(v) & skip):
            v["capacity"] = int(p["seats"])
            v["capacity_note"] = f"KOPIS 등록 객석 수 {p['seats']}석 (좌석 기준 — 스탠딩은 더 많을 수 있음, {today} 확인)"
            changed.append("capacity")
        if v.get("lat") is None and p.get("la") and p.get("lo"):
            v.update({"lat": round(p["la"], 6), "lon": round(p["lo"], 6), "geo_confidence": "high",
                      "geo_method": "kopis", "geo_checked": today})
            changed.append("lat/lon")
        if changed:
            url = ka.facility_url(p["mt10id"])
            if not any(s.get("url") == url for s in v.get("sources", [])):
                v.setdefault("sources", []).append({"url": url, "note": f"KOPIS 공연시설 정보 '{p['kopis_name']}' "
                                                    f"— 객석 {p.get('seats') or '?'}석, 주소·좌표"})
            changes.append({"venue": v["name"], "fields": changed, "mt10id": p["mt10id"]})
    return new, changes


# ---------- 받기·쓰기 ----------

def needs_fill(e: dict) -> bool:
    return e.get("capacity") is None or e.get("lat") is None


def search_facilities(client: ka.Client, entries: Sequence[dict], fac: dict, report: List[str],
                      save: Callable[[dict], None] = lambda f: ck.save_cache(ck.FAC_CACHE, f)) -> None:
    """마스터 목록 공연장 이름으로 KOPIS 공연시설 목록을 찾아 상세를 fac 에 더한다."""
    found, calls = set(), 0
    try:
        for e in entries[:MAX_SEARCH]:
            calls += 1
            for row in ka.parse_facility_list(client.get("prfplc", cpage=1, rows=SEARCH_ROWS, shprfnmfct=e["name"])):
                found.add(row["mt10id"])
        for fid in sorted(found - set(fac)):
            fac[fid] = ka.parse_facility(client.get(f"prfplc/{fid}")) or {"mt10id": fid}
    except ka.KopisError as e:
        report.append(f"  ⚠️ 이름 찾기 멈춤: {e}")
    save(fac)
    report.append(f"  이름 찾기 {calls}곳 → 후보 시설 {len(found)}곳")


def render(proposals: List[dict], changes: List[dict], total: int, today: str) -> str:
    by_conf = {c: [p for p in proposals if p["confidence"] == c] for c in ("high", "medium")}
    lines = [f"# KOPIS 공연시설 ↔ 공연장 목록 짝 ({today})", "",
             "`python3 scripts/kopis_venues.py` 가 만듦. KOPIS(공연예술통합전산망) 공연시설 정보의 객석 수·주소·좌표를 "
             "`config/venues_kr.json` 공연장과 이름·주소로 짝지은 목록. high 만 `--apply` 로 빈 칸(수용 인원·좌표)에 채운다.",
             f"출처: {ka.ATTRIBUTION[4:]}", "",
             f"- 공연장 {total}곳 중 짝 high {len(by_conf['high'])}곳 · medium {len(by_conf['medium'])}곳",
             f"- 적용(빈 칸 채움) {len(changes)}곳: 수용 인원 {sum('capacity' in c['fields'] for c in changes)}곳, "
             f"좌표 {sum('lat/lon' in c['fields'] for c in changes)}곳", ""]
    for conf in ("high", "medium"):
        lines += [f"## {conf}", "", "| 공연장 | KOPIS 시설 | 객석 | KOPIS 주소 | 근거 |", "|---|---|---|---|---|"]
        for p in sorted(by_conf[conf], key=lambda x: x["venue"]):
            lines.append(f"| {p['venue']} | [{p['kopis_name']}]({ka.facility_url(p['mt10id'])}) | {p['seats'] or ''} "
                         f"| {p['kopis_address']} | {p['reason']} |")
        lines.append("")
    return "\n".join(lines)


def write_config(proposals: List[dict], today: str) -> List[dict]:
    """쓰기 직전에 파일을 새로 읽어 high 짝의 빈 칸만 채운다 (다른 작업자 변경 보존)."""
    text = CONFIG.read_text(encoding="utf-8")
    fresh = json.loads(text)
    new, changes = apply_high(fresh, proposals, today, capacity_file_names())
    if changes:
        CONFIG.write_text(json.dumps(new, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""),
                          encoding="utf-8")
    return changes


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description="KOPIS 공연시설 ↔ venues_kr.json 짝짓기 (빈 수용 인원·좌표 채우기 제안)")
    ap.add_argument("--apply", action="store_true", help="high 짝의 빈 칸만 config/venues_kr.json 에 채움")
    ap.add_argument("--no-search", action="store_true", help="KOPIS 이름 찾기 없이 모아 둔 시설만으로")
    args = ap.parse_args(argv)
    today = datetime.now(KST).date().isoformat()
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    venues = cfg.get("venues", [])
    fac = ck.load_cache(ck.FAC_CACHE)
    report = ["KOPIS 공연시설 짝짓기"]
    facilities = [f for f in fac.values() if f.get("fcltynm")]
    first = {e["name"]: match_entry(e, facilities) for e in venues}
    if not args.no_search:
        missing = [e for e in venues if needs_fill(e) and not (first[e["name"]] or {}).get("confidence") == "high"]
        try:
            search_facilities(ka.Client(ka.load_key()), missing, fac, report)
        except ka.KopisError as e:
            report.append(f"  ⚠️ {e}")
        facilities = [f for f in fac.values() if f.get("fcltynm")]
    proposals = [p for p in (match_entry(e, facilities) for e in venues) if p]
    changes = write_config(proposals, today) if args.apply else apply_high(cfg, proposals, today, capacity_file_names())[1]
    DOC.write_text(render(proposals, changes if args.apply else [], len(venues), today) + "\n", encoding="utf-8")
    report.append(f"  공연장 {len(venues)}곳 · 시설 {len(facilities)}곳 · 짝 high "
                  f"{sum(p['confidence'] == 'high' for p in proposals)} / medium "
                  f"{sum(p['confidence'] == 'medium' for p in proposals)}")
    report.append(f"  {'적용' if args.apply else '적용하면 바뀔'} 공연장 {len(changes)}곳: 수용 인원 "
                  f"{sum('capacity' in c['fields'] for c in changes)}, 좌표 {sum('lat/lon' in c['fields'] for c in changes)}")
    report.append(f"  → {DOC.relative_to(ROOT)}")
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
