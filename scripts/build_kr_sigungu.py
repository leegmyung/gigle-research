"""시·군·구 경계 지도 자료 만들기 → docs/app/data/kr_sigungu_<시·도 코드>.json (시·도마다 한 파일 — 앱이 그 시·도를 누를 때만 받는다).

원본: admdongkor(https://github.com/vuski/admdongkor) 의 시군구 경계 단순화본 parquet/simplified/sgg_<날짜>_light.parquet
  — 통계청 통계지리정보서비스(SGIS) 행정동 경계(공공누리 제1유형, 출처표시)를 가공한 CC BY 4.0 자료.
  받아서(커밋 안 함) 경로를 넘긴다. parquet 를 읽느라 duckdb 가 필요하다(.venv/bin/python):
  .venv/bin/python scripts/build_kr_sigungu.py <sgg_light.parquet> [출력 폴더]
좌표: parquet 의 좌표계를 보고 경위도면 그대로, UTM-K(EPSG:5179)면 경위도로 바꾼다(가로 메르카토르 역변환, GRS80). 지금 단순화본은 경위도.
나누기·합치기:
  - 시·도는 앱의 kr_sido.json(Natural Earth) 코드(KR-11 …)에 맞춘다. 원본의 '전남광주통합특별시'는 광주(옛 광주광역시 5구)와 전남으로 다시 나눈다.
  - 도(경기·충북 …)의 일반구(수원시장안구 …)는 시 하나로 합치고(맞닿은 변을 지우는 방식), 원래 구는 그 시의 subs 로 남긴다
    (앱 3단계 확대: 경남 → 창원시 → 의창구). 광역시·서울의 자치구는 그대로.
  - near = 경계가 맞닿은 구역 [코드, 이름] 목록(가까운 순, 다른 시·도 포함) — 앱 목록의 '가까운 지역'.
줄이는 방법: 맞닿은 경계선을 한 번만 줄여 두 구역이 같이 쓰기(틈 없음, 더글러스-포이커 — 도 300m · 광역시 120m · 서울 30m)
  · 좌표 소수점 셋째 자리(약 100m, 광역시·서울은 넷째) 반올림 · 이어진 같은 점 빼기 · 4㎢ 미만 작은 섬 빼기(그 구역의 가장 큰 땅은 남김).
"""
import json
import math
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = ROOT / "docs" / "app" / "data"
DECIMALS = 3
FINE_DECIMALS = 4                    # 구가 작은 광역시·서울은 더 촘촘히
MIN_ISLAND_AREA = 0.0004             # 제곱 도(°²) — 약 4㎢ (구역의 가장 큰 땅은 크기와 상관없이 남김)
MATCH_DECIMALS = 6                   # 이웃 구역의 같은 점을 맞춰 보는 자리(약 10cm)
TOLERANCE = 0.003                    # 선 줄이기 허용 거리(도) — 약 300m (도)
METRO_TOLERANCE = 0.0012             # 광역시 — 약 120m
SEOUL_TOLERANCE = 0.0003             # 서울 — 약 30m (구가 작고 사람들이 가장 자주 보는 곳)
KX = math.cos(math.radians(36))
SOURCE = ("통계청 SGIS 행정구역 경계(공공누리 제1유형) · admdongkor 가공(CC BY 4.0, "
          "github.com/vuski/admdongkor)")

# UTM-K (EPSG:5179) — GRS80, 원점 38°N 127.5°E, 축척 0.9996, 가산 (1,000,000, 2,000,000)
_A = 6378137.0
_F = 1 / 298.257222101
_K0 = 0.9996
_LAT0 = math.radians(38.0)
_LON0 = math.radians(127.5)
_FE = 1_000_000.0
_FN = 2_000_000.0

SIDO_CODES = {
    "서울특별시": "KR-11", "부산광역시": "KR-26", "대구광역시": "KR-27", "인천광역시": "KR-28",
    "광주광역시": "KR-29", "대전광역시": "KR-30", "울산광역시": "KR-31", "경기도": "KR-41",
    "강원도": "KR-42", "강원특별자치도": "KR-42", "충청북도": "KR-43", "충청남도": "KR-44",
    "전라북도": "KR-45", "전북특별자치도": "KR-45", "전라남도": "KR-46", "경상북도": "KR-47",
    "경상남도": "KR-48", "제주특별자치도": "KR-49", "세종특별자치시": "KR-50",
}
SIDO_NAMES = {
    "KR-11": ("서울", "서울특별시"), "KR-26": ("부산", "부산광역시"), "KR-27": ("대구", "대구광역시"),
    "KR-28": ("인천", "인천광역시"), "KR-29": ("광주", "광주광역시"), "KR-30": ("대전", "대전광역시"),
    "KR-31": ("울산", "울산광역시"), "KR-41": ("경기", "경기도"), "KR-42": ("강원", "강원특별자치도"),
    "KR-43": ("충북", "충청북도"), "KR-44": ("충남", "충청남도"), "KR-45": ("전북", "전북특별자치도"),
    "KR-46": ("전남", "전라남도"), "KR-47": ("경북", "경상북도"), "KR-48": ("경남", "경상남도"),
    "KR-49": ("제주", "제주특별자치도"), "KR-50": ("세종", "세종특별자치시"),
}
MERGED_JEONNAM = "전남광주통합특별시"
GWANGJU_GU_CODES = frozenset({"12210", "12240", "12270", "12300", "12330"})   # 동구·서구·남구·북구·광산구
METRO = frozenset({"KR-11", "KR-26", "KR-27", "KR-28", "KR-29", "KR-30", "KR-31", "KR-50"})
GENERAL_GU = re.compile(r"^(.+시)(.+구)$")
KEEP_FULL = frozenset({"광주시"})    # 짧게 줄이면 시·도 이름과 같아지는 곳


def tolerance_of(code: str) -> float:
    if code == "KR-11":
        return SEOUL_TOLERANCE
    return METRO_TOLERANCE if code in METRO else TOLERANCE


def decimals_of(code: str) -> int:
    return FINE_DECIMALS if code in METRO else DECIMALS


def parse_wkb(blob: bytes) -> list:
    """WKB Polygon·MultiPolygon → [폴리곤[고리[[x, y] …] …] …]."""
    polys, _ = _read_geom(memoryview(bytes(blob)), 0)
    return polys


def _read_geom(buf: memoryview, pos: int) -> tuple:
    order = "<" if buf[pos] == 1 else ">"
    (kind,) = struct.unpack_from(order + "I", buf, pos + 1)
    kind %= 1000
    pos += 5
    if kind == 3:
        rings, pos = _read_polygon(buf, pos, order)
        return [rings], pos
    if kind == 6:
        (n,) = struct.unpack_from(order + "I", buf, pos)
        pos += 4
        polys = []
        for _ in range(n):
            sub, pos = _read_geom(buf, pos)
            polys.extend(sub)
        return polys, pos
    raise ValueError(f"폴리곤이 아닌 도형(WKB 종류 {kind})")


def _read_polygon(buf: memoryview, pos: int, order: str) -> tuple:
    (n_rings,) = struct.unpack_from(order + "I", buf, pos)
    pos += 4
    rings = []
    for _ in range(n_rings):
        (n,) = struct.unpack_from(order + "I", buf, pos)
        pos += 4
        flat = struct.unpack_from(order + "d" * (2 * n), buf, pos)
        pos += 16 * n
        rings.append([[flat[i], flat[i + 1]] for i in range(0, 2 * n, 2)])
    return rings, pos


def _meridian_arc(phi: float, e2: float) -> float:
    e4, e6 = e2 * e2, e2 * e2 * e2
    return _A * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
                 - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
                 + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi)
                 - (35 * e6 / 3072) * math.sin(6 * phi))


def utmk_to_lonlat(x: float, y: float) -> tuple:
    """UTM-K(EPSG:5179) 미터 좌표 → (경도, 위도). 가로 메르카토르 역변환(Snyder 1987 식 8-18~8-25)."""
    e2 = _F * (2 - _F)
    ep2 = e2 / (1 - e2)
    m = _meridian_arc(_LAT0, e2) + (y - _FN) / _K0
    mu = m / (_A * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu)
            + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * math.sin(6 * mu) + (1097 * e1 ** 4 / 512) * math.sin(8 * mu))
    s, c, t = math.sin(phi1), math.cos(phi1), math.tan(phi1)
    c1 = ep2 * c * c
    t1 = t * t
    n1 = _A / math.sqrt(1 - e2 * s * s)
    r1 = _A * (1 - e2) / (1 - e2 * s * s) ** 1.5
    d = (x - _FE) / (n1 * _K0)
    lat = phi1 - (n1 * t / r1) * (d ** 2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * ep2) * d ** 4 / 24
                                  + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * ep2 - 3 * c1 ** 2) * d ** 6 / 720)
    lon = _LON0 + (d - (1 + 2 * t1 + c1) * d ** 3 / 6
                   + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * ep2 + 24 * t1 ** 2) * d ** 5 / 120) / c
    return math.degrees(lon), math.degrees(lat)


def sido_code(sidonm: str, sggcd: str) -> "str | None":
    """원본 시·도 이름 → 앱 시·도 코드. 통합특별시는 시군구 코드로 광주·전남을 나눈다."""
    if sidonm == MERGED_JEONNAM:
        return "KR-29" if str(sggcd) in GWANGJU_GU_CODES else "KR-46"
    return SIDO_CODES.get(sidonm)


def district_name(code: str, sggnm: str) -> str:
    """도의 일반구(수원시장안구)는 시(수원시)로. 광역시·서울·세종은 그대로."""
    if code in METRO:
        return sggnm
    m = GENERAL_GU.match(sggnm)
    return m.group(1) if m else sggnm


def short_district(full: str) -> str:
    """지도 라벨용 짧은 이름: 마포구 → 마포, 수원시 → 수원. 두 글자 이하·헷갈리는 이름은 그대로."""
    if full in KEEP_FULL or len(full) <= 2:
        return full
    return full[:-1] if full[-1] in "시군구" else full


def ring_area(ring: list) -> float:
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        s += x1 * y2 - x2 * y1
    return abs(s) / 2


def round_ring(ring: list, decimals: int) -> list:
    out: list = []
    for x, y in ring:
        pt = [round(x, decimals), round(y, decimals)]
        if not out or out[-1] != pt:
            out.append(pt)
    if out and out[0] != out[-1]:
        out.append(list(out[0]))
    return out


def dissolve(polygons: list) -> list:
    """여러 폴리곤을 한 덩어리 고리 목록으로 — 두 번 나온 변(맞닿은 경계)을 지우고 남은 변을 이어 붙인다.
    고리 방향은 따지지 않는다(앱은 fill-rule: evenodd 로 그린다)."""
    rings = [r for poly in polygons for r in poly]
    if len(polygons) <= 1:
        return [r for r in rings if len(r) >= 4]
    count: dict = defaultdict(int)
    for ring in rings:
        for p, q in zip(ring, ring[1:]):
            a, b = tuple(p), tuple(q)
            if a != b:
                count[(min(a, b), max(a, b))] += 1
    adj: dict = defaultdict(list)
    for (a, b), n in count.items():
        if n % 2:
            adj[a].append(b)
            adj[b].append(a)
    used: set = set()
    out = []
    for start in list(adj):
        for nxt in adj[start]:
            if (min(start, nxt), max(start, nxt)) in used:
                continue
            ring = _walk(start, nxt, adj, used)
            if len(ring) >= 4:
                out.append(ring)
    return out


def _walk(start: tuple, nxt: tuple, adj: dict, used: set) -> list:
    ring = [list(start)]
    prev, cur = start, nxt
    used.add((min(prev, cur), max(prev, cur)))
    while True:
        ring.append(list(cur))
        if cur == start:
            return ring
        step = next((n for n in adj[cur] if (min(cur, n), max(cur, n)) not in used), None)
        if step is None:
            return ring
        used.add((min(cur, step), max(cur, step)))
        prev, cur = cur, step


def _seg_dist(p: list, a: list, b: list) -> float:
    """점 p 와 선분 a-b 사이 거리(경도는 위도 36도 기준으로 줄여 잰다 — 앱 지도 투영과 같게)."""
    k = KX
    px, py, ax, ay, bx, by = p[0] * k, p[1], a[0] * k, a[1], b[0] * k, b[1]
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def douglas_peucker(line: list, tol: float) -> list:
    """선 줄이기 — 양 끝은 남기고, 허용 거리 tol(도) 안에서 곧게 펴지는 점을 뺀다."""
    if len(line) < 3:
        return [list(p) for p in line]
    keep = [False] * len(line)
    keep[0] = keep[-1] = True
    stack = [(0, len(line) - 1)]
    while stack:
        i, j = stack.pop()
        best, idx = 0.0, -1
        for m in range(i + 1, j):
            d = _seg_dist(line[m], line[i], line[j])
            if d > best:
                best, idx = d, m
        if idx >= 0 and best > tol:
            keep[idx] = True
            stack.extend([(i, idx), (idx, j)])
    return [list(p) for p, k in zip(line, keep) if k]


def _owners(districts: list) -> dict:
    owners: dict = defaultdict(set)
    for i, rings in enumerate(districts):
        for ring in rings:
            for p in ring[:-1]:
                owners[tuple(p)].add(i)
    return owners


def _split_arcs(pts: list, owners: dict) -> list:
    """닫힌 고리의 점(마지막 중복 점 뺀 것) → 갈림점에서 자른 선 목록. 갈림점 = 주인(구역) 묶음이 바뀌는 점."""
    n = len(pts)
    own = [owners[tuple(p)] for p in pts]
    cuts = [i for i in range(n) if len(own[i]) >= 3 or own[i] != own[i - 1] or own[i] != own[(i + 1) % n]]
    if not cuts:   # 갈림점 없는 고리(섬·통째로 둘러싸인 구역) — 두 이웃이 같은 곳을 고르도록 '가장 작은 점'과 그 맞은편에서 자른다
        first = min(range(n), key=lambda i: tuple(pts[i]))
        far = max(range(n), key=lambda i: math.hypot(pts[i][0] - pts[first][0], pts[i][1] - pts[first][1]))
        cuts = sorted({first, far})
    arcs = []
    for c, start in enumerate(cuts):
        end = cuts[(c + 1) % len(cuts)]
        idx = list(range(start, end + 1)) if end > start else list(range(start, n)) + list(range(0, end + 1))
        arcs.append([pts[i] for i in idx])
    return arcs


def simplify_shared(districts: list, tols: list) -> list:
    """구역들[고리 목록]을 함께 줄인다 — 맞닿은 경계선은 한 번만 줄여 두 구역에 같이 쓰니 틈·겹침이 생기지 않는다."""
    owners = _owners(districts)
    cache: dict = {}
    out = []
    for rings in districts:
        new_rings = []
        for ring in rings:
            pts = ring[:-1] if ring[0] == ring[-1] else ring
            if len(pts) < 3:
                continue
            merged: list = []
            for arc in _split_arcs(pts, owners):
                key = tuple(map(tuple, arc))
                rev = key[::-1] < key
                canon = key[::-1] if rev else key
                if canon not in cache:
                    tol = min(tols[o] for p in canon for o in owners[p])
                    cache[canon] = douglas_peucker([list(p) for p in canon], tol)
                line = cache[canon][::-1] if rev else cache[canon]
                merged.extend(line if not merged else line[1:])
            if merged and merged[0] != merged[-1]:
                merged.append(list(merged[0]))
            if len(merged) >= 4:
                new_rings.append(merged)
        out.append(new_rings)
    return out


def _centroid(ring: list) -> list:
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        f = x1 * y2 - x2 * y1
        a += f
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    if not a:
        return ring[0]
    return [cx / (3 * a), cy / (3 * a)]


def _merged_rings(polygons: list) -> list:
    """같은 시로 묶인 폴리곤들 → 맞닿은 변을 지운 고리 목록 (점은 MATCH_DECIMALS 자리로 맞춘다)."""
    rounded = [[round_ring(r, MATCH_DECIMALS) for r in poly] for poly in polygons]
    rounded = [[r for r in poly if len(r) >= 4] for poly in rounded]
    return dissolve([p for p in rounded if p])


def _district(code: str, full: str, rings: list, decimals: int) -> "dict | None":
    rings = [r for r in (round_ring(r, decimals) for r in rings) if len(r) >= 4]
    if not rings:
        return None
    largest = max(ring_area(r) for r in rings)
    kept = [r for r in rings if ring_area(r) >= MIN_ISLAND_AREA or ring_area(r) == largest]
    xs = [x for r in kept for x, _ in r]
    ys = [y for r in kept for _, y in r]
    biggest = max(kept, key=ring_area)
    return {
        "code": code, "name": short_district(full), "full": full,
        "bbox": [min(xs), min(ys), max(xs), max(ys)],
        "at": [round(v, decimals) for v in _centroid(biggest)],
        "rings": kept,
    }


def _unit_neighbors(unit_rings: list) -> list:
    """원본 구역(일반구 포함)마다 경계가 맞닿은(같은 점 2개 이상) 구역 번호 집합."""
    owners = _owners(unit_rings)
    shared: dict = defaultdict(int)
    for own in owners.values():
        if len(own) < 2:
            continue
        ids = sorted(own)
        for a in range(len(ids)):
            for b in range(a + 1, len(ids)):
                shared[(ids[a], ids[b])] += 1
    near: list = [set() for _ in unit_rings]
    for (a, b), n in shared.items():
        if n >= 2:
            near[a].add(b)
            near[b].add(a)
    return near


def _center(rings: list) -> list:
    return _centroid(max(rings, key=ring_area)) if rings else [0.0, 0.0]


def _by_distance(origin: list, items: list) -> list:
    """[(기준점, 값)] 을 origin 에서 가까운 순으로 — 값만 돌려준다(같은 값은 한 번)."""
    seen: set = set()
    out = []
    for _, val in sorted(items, key=lambda t: (math.hypot((t[0][0] - origin[0]) * KX, t[0][1] - origin[1]), t[1])):
        if tuple(val) not in seen:
            seen.add(tuple(val))
            out.append(list(val))
    return out


def build(rows: list) -> dict:
    """[(시군구 코드, 이름, 시·도 이름, 경위도 폴리곤 목록)] → {시·도 코드: {code, name, full, districts}}.
    districts 칸: code·name·full·bbox·at·rings·near([[코드, 이름] 맞닿은 구역, 가까운 순]) · 일반구가 있는 시는 subs(같은 모양)."""
    units = []
    for sggcd, sggnm, sidonm, polys in rows:
        code = sido_code(sidonm, sggcd)
        if code:
            units.append({"sggcd": str(sggcd), "sggnm": sggnm, "sido": code,
                          "city": district_name(code, sggnm), "rings": _merged_rings(polys)})
    units.sort(key=lambda u: u["sggcd"])
    simplified = simplify_shared([u["rings"] for u in units], [tolerance_of(u["sido"]) for u in units])
    unit_near = _unit_neighbors(simplified)
    groups: dict = defaultdict(list)
    for idx, u in enumerate(units):
        groups[(u["sido"], u["city"])].append(idx)
    key_of = {idx: (u["sido"], u["city"]) for idx, u in enumerate(units)}
    code_of = {key: min(units[i]["sggcd"] for i in idxs) for key, idxs in groups.items()}
    rings_of = {key: (simplified[idxs[0]] if len(idxs) == 1 else dissolve([simplified[i] for i in idxs]))
                for key, idxs in groups.items()}
    center_of = {key: _center(r) for key, r in rings_of.items()}
    out: dict = {}
    for key in sorted(groups, key=lambda k: code_of[k]):
        sido, full = key
        idxs = groups[key]
        d = _district(code_of[key], full, rings_of[key], decimals_of(sido))
        if not d:
            continue
        others = {key_of[n] for i in idxs for n in unit_near[i]} - {key}
        d["near"] = _by_distance(center_of[key], [(center_of[k], [code_of[k], k[1]]) for k in others])
        if len(idxs) > 1:
            d["subs"] = [s for s in (_sub(units, simplified, unit_near, key_of, code_of, center_of, i, full) for i in idxs) if s]
        short, long_name = SIDO_NAMES[sido]
        out.setdefault(sido, {"code": sido, "name": short, "full": long_name, "districts": []})["districts"].append(d)
    return out


def _sub(units: list, simplified: list, unit_near: list, key_of: dict, code_of: dict, center_of: dict,
         i: int, city: str) -> "dict | None":
    """시 안의 일반구 하나 — 이웃은 같은 시의 다른 구는 구 이름, 시 밖은 그 시·군·구 이름."""
    u = units[i]
    name = u["sggnm"][len(city):] if u["sggnm"].startswith(city) else u["sggnm"]
    s = _district(u["sggcd"], name, simplified[i], decimals_of(u["sido"]))
    if not s:
        return None
    s["name"] = name
    me = _center(simplified[i])
    items = []
    for n in unit_near[i]:
        k = key_of[n]
        if k == key_of[i]:
            nn = units[n]["sggnm"]
            items.append((_center(simplified[n]), [units[n]["sggcd"], nn[len(city):] if nn.startswith(city) else nn]))
        else:
            items.append((center_of[k], [code_of[k], k[1]]))
    s["near"] = _by_distance(me, items)
    return s


def is_geographic(geo_meta: "bytes | str") -> bool:
    """GeoParquet 'geo' 메타데이터의 좌표계가 경위도(WGS 84 등)면 True, 아니면(UTM-K 미터) False."""
    try:
        meta = json.loads(geo_meta)
        col = meta["columns"][meta.get("primary_column", "geometry")]
    except (ValueError, KeyError, TypeError):
        return False
    crs = col.get("crs")
    if crs is None:            # GeoParquet 규약: crs 가 없으면 OGC:CRS84(경위도)
        return "crs" not in col
    return crs.get("type") == "GeographicCRS" or crs.get("id", {}).get("code") in (4326, "CRS84")


def _read_rows(src: Path) -> list:
    import duckdb  # 원본 parquet 읽기에만 필요 (.venv)

    con = duckdb.connect()
    meta = dict(con.execute("select key, value from parquet_kv_metadata(?)", [str(src)]).fetchall())
    geographic = is_geographic(meta.get(b"geo", b"{}"))
    raw = con.execute("select sggcd, sggnm, sidonm, geometry from read_parquet(?) order by sggcd", [str(src)]).fetchall()
    rows = []
    to_lonlat = (lambda x, y: [x, y]) if geographic else (lambda x, y: list(utmk_to_lonlat(x, y)))
    for sggcd, sggnm, sidonm, geom in raw:
        polys = [[[to_lonlat(x, y) for x, y in ring] for ring in poly] for poly in parse_wkb(geom)]
        rows.append((sggcd, sggnm, sidonm, polys))
    return rows


def main(argv: list) -> None:
    if not argv:
        sys.exit("사용법: .venv/bin/python scripts/build_kr_sigungu.py <sgg_<날짜>_light.parquet> [출력 폴더]")
    src = Path(argv[0])
    out_dir = Path(argv[1]) if len(argv) > 1 else DEFAULT_OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    total = 0
    for code, sido in build(_read_rows(src)).items():
        data = {**sido, "source": SOURCE, "decimals": decimals_of(code)}
        path = out_dir / f"kr_sigungu_{code}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        pts = sum(len(r) for d in sido["districts"] for r in d["rings"])
        total += path.stat().st_size
        print(f"{path.name}: {sido['name']} {len(sido['districts'])}곳 · 점 {pts:,}개 · {path.stat().st_size:,}바이트")
    print(f"합계 {total:,}바이트")


if __name__ == "__main__":
    main(sys.argv[1:])
