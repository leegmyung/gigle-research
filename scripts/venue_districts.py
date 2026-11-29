"""공연장 → 시·군·구 배정 → docs/lab/data/venue_districts.csv

    python3 scripts/venue_districts.py [--data-dir 폴더] [--out 경로]   (venue_profiles 다음에 돌리면 된다)

좌표(venue_profiles.json 의 lat·lon — config/venues_kr.json 에서 옴)가 어느 시·군·구 다각형 안인지 본다.
경계는 docs/app/data/kr_sigungu_KR-*.json (scripts/build_kr_sigungu.py — 통계청 SGIS, 공공누리 1유형).
경계를 줄이며 해안선이 조금 안쪽으로 들어왔으니, 다각형 밖이어도 2km 안에 구역이 있으면 가장 가까운 곳(method=nearest).
주소에서 읽은 구(config/venues_kr.json 의 district)와 다르면 agree=no — 좌표나 주소 중 하나를 다시 볼 거리.
앱(도시 지도)은 같은 경계 파일로 브라우저에서 바로 판정하므로 이 표를 읽지 않아도 된다. 이 표는 확인·SQL 용.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from pathlib import Path
from typing import Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
BOUNDARY_DIR = ROOT / "docs" / "app" / "data"
DATA_DIR = ROOT / "docs" / "lab" / "data"
VENUES_MASTER = ROOT / "config" / "venues_kr.json"
SNAP_KM = 2.0
KM_PER_DEG = 111.32
FIELDS = ["venue", "sido", "district_code", "district", "district_short", "sub", "method", "address_district", "agree"]
GENERAL_GU = re.compile(r"^(\S+시)\s*\S+구$")


def _in_rings(lon: float, lat: float, rings: list) -> bool:
    inside = False
    for ring in rings:
        j = len(ring) - 1
        for i in range(len(ring)):
            xi, yi = ring[i]
            xj, yj = ring[j]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
    return inside


def _seg_km(lon: float, lat: float, a: list, b: list) -> float:
    k = math.cos(math.radians(lat))
    px, py = lon * k, lat
    ax, ay, bx, by = a[0] * k, a[1], b[0] * k, b[1]
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy) * KM_PER_DEG


def _edge_km(lon: float, lat: float, rings: list) -> float:
    return min(_seg_km(lon, lat, p, q) for ring in rings for p, q in zip(ring, ring[1:]))


class DistrictIndex:
    """시·도 경계 파일들 → 좌표 하나의 시·군·구 찾기."""

    def __init__(self, sidos: list) -> None:
        self.items = [(s["name"], d) for s in sidos for d in s.get("districts", [])]

    def locate(self, lon: float, lat: float) -> Optional[dict]:
        for sido, d in self.items:
            b = d["bbox"]
            if b[0] <= lon <= b[2] and b[1] <= lat <= b[3] and _in_rings(lon, lat, d["rings"]):
                return self._hit(sido, d, "polygon", lon, lat)
        pad = SNAP_KM / KM_PER_DEG * 1.5
        near = [(sido, d) for sido, d in self.items
                if d["bbox"][0] - pad <= lon <= d["bbox"][2] + pad and d["bbox"][1] - pad <= lat <= d["bbox"][3] + pad]
        if not near:
            return None
        km, sido, d = min(((_edge_km(lon, lat, d["rings"]), sido, d) for sido, d in near), key=lambda t: t[0])
        return self._hit(sido, d, "nearest", lon, lat) if km <= SNAP_KM else None

    def _hit(self, sido: str, d: dict, method: str, lon: float = 0.0, lat: float = 0.0) -> dict:
        sub = next((x["full"] for x in d.get("subs", []) if _in_rings(lon, lat, x["rings"])), "")
        return {"sido": sido, "district_code": d["code"], "district": d["full"], "district_short": d["name"],
                "sub": sub, "method": method}


def load_index(boundary_dir: Path = BOUNDARY_DIR) -> DistrictIndex:
    files = sorted(boundary_dir.glob("kr_sigungu_KR-*.json"))
    return DistrictIndex([json.loads(f.read_text(encoding="utf-8")) for f in files])


def _norm_district(text: str) -> str:
    t = str(text or "").strip()
    m = GENERAL_GU.match(t)
    return m.group(1) if m else t.replace(" ", "")


def _address_city(address: str, district: str) -> str:
    """주소에 'OO시 △△구'(일반구)가 있으면 'OO시' — district 칸에는 구만 적힌 경우가 있다(마산회원구)."""
    m = re.search(r"(\S+시)\s+" + re.escape(district), str(address or "")) if district else None
    return m.group(1) if m and not m.group(1).endswith("특별시") and not m.group(1).endswith("광역시") else ""


def address_districts(venues: list) -> dict:
    """config/venues_kr.json venues → {공연장 이름(our_venue 도): 주소의 구}. 일반구는 시로 맞춘다."""
    out: dict = {}
    for v in venues:
        raw = str(v.get("district") or "").strip()
        dist = _address_city(v.get("address"), raw) or _norm_district(raw)
        if not dist:
            continue
        for key in (v.get("name"), v.get("our_venue")):
            if key:
                out[str(key)] = dist
    return out


def _num(v: object) -> Optional[float]:
    try:
        f = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def address_places(venues: list) -> dict:
    """config/venues_kr.json venues → {공연장 이름(our_venue 도): (시·도 짧은 이름, 주소의 구)} — 좌표 없는 공연장 보완용."""
    out: dict = {}
    for v in venues:
        sido = str(v.get("province") or "").strip()
        raw = str(v.get("district") or "").strip()
        dist = _address_city(v.get("address"), raw) or _norm_district(raw)
        if not sido or not dist:
            continue
        for key in (v.get("name"), v.get("our_venue")):
            if key:
                out[str(key)] = (sido, dist)
    return out


def _address_row(name: str, place: Optional[tuple], index: DistrictIndex) -> Optional[dict]:
    """좌표가 없을 때 주소의 시·도·구로 경계 자료의 구역을 찾는다(없는 이름이면 None). 지도 점은 못 그리고 목록에만 쓴다."""
    if not place:
        return None
    sido, dist = place
    d = next((d for s, d in index.items if s == sido and d["full"] == dist), None)
    if not d:
        return None
    return {"venue": name, "sido": sido, "district_code": d["code"], "district": d["full"], "district_short": d["name"],
            "sub": "", "method": "address", "address_district": dist, "agree": ""}


def build_rows(profiles: dict, index: DistrictIndex, address: dict, places: Optional[dict] = None) -> list:
    """좌표가 있으면 다각형으로(polygon·nearest), 없으면 주소의 구로(address — places 를 줄 때만)."""
    rows = []
    for name, info in sorted((profiles.get("venues") or {}).items()):
        if str(name).startswith("@") or not isinstance(info, dict):
            continue
        lat, lon = _num(info.get("lat")), _num(info.get("lon"))
        if lat is None or lon is None:
            row = _address_row(name, (places or {}).get(name), index)
            if row:
                rows.append(row)
            continue
        hit = index.locate(lon, lat)
        if not hit:
            continue
        addr = address.get(name, "")
        agree = "" if not addr else ("yes" if addr == hit["district"] else "no")
        rows.append({"venue": name, **hit, "address_district": addr, "agree": agree})
    return rows


def to_csv(rows: list) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="공연장 → 시·군·구 (venue_districts.csv)")
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    src = args.data_dir / "venue_profiles.json"
    if not src.is_file():
        print(f"❌ {src} 가 없어요 — venue_profiles.py 를 먼저 돌리세요", file=sys.stderr)
        return 1
    index = load_index()
    if not index.items:
        print("❌ 시·군·구 경계(docs/app/data/kr_sigungu_KR-*.json)가 없어요 — build_kr_sigungu.py", file=sys.stderr)
        return 1
    master = json.loads(VENUES_MASTER.read_text(encoding="utf-8")).get("venues", []) if VENUES_MASTER.is_file() else []
    rows = build_rows(json.loads(src.read_text(encoding="utf-8")), index, address_districts(master), address_places(master))
    out = args.out or (args.data_dir / "venue_districts.csv")
    out.write_text(to_csv(rows), encoding="utf-8")
    near = sum(1 for r in rows if r["method"] == "nearest")
    by_addr = sum(1 for r in rows if r["method"] == "address")
    bad = [r for r in rows if r["agree"] == "no"]
    print(f"{out.name}: {len(rows)}곳 (가까운 구역으로 붙임 {near}곳 · 좌표 없어 주소의 구로 {by_addr}곳) · 주소의 구와 다름 {len(bad)}곳")
    for r in bad[:15]:
        print(f"  - {r['venue']}: 좌표 {r['district']} / 주소 {r['address_district']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
