"""시·군·구 경계 지도 자료 만들기(scripts/build_kr_sigungu.py) 검사 — WKB 읽기·좌표 변환·시·도 나누기·일반구 합치기."""
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_kr_sigungu as bks  # noqa: E402

DATA = ROOT / "docs" / "app" / "data"


def wkb_polygon(rings, little=True):
    fmt = "<" if little else ">"
    out = struct.pack(fmt + "BII", 1 if little else 0, 3, len(rings))
    for ring in rings:
        out += struct.pack(fmt + "I", len(ring))
        for x, y in ring:
            out += struct.pack(fmt + "dd", x, y)
    return out


def wkb_multipolygon(polys):
    out = struct.pack("<BII", 1, 6, len(polys))
    for p in polys:
        out += wkb_polygon(p)
    return out


def square(x, y, s):
    return [[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]]


class ParseTest(unittest.TestCase):
    def test_parse_polygon_and_multipolygon(self):
        self.assertEqual(bks.parse_wkb(wkb_polygon([square(0, 0, 1)])), [[square(0, 0, 1)]])
        self.assertEqual(bks.parse_wkb(wkb_polygon([square(0, 0, 1)], little=False)), [[square(0, 0, 1)]])
        multi = bks.parse_wkb(wkb_multipolygon([[square(0, 0, 1)], [square(5, 5, 1), square(5.2, 5.2, 0.2)]]))
        self.assertEqual(len(multi), 2)
        self.assertEqual(len(multi[1]), 2)

    def test_parse_rejects_other_types(self):
        with self.assertRaises(ValueError):
            bks.parse_wkb(struct.pack("<BIdd", 1, 1, 0.0, 0.0))

    def test_utmk_inverse_matches_known_points(self):
        # 원점(127.5°E, 38°N) = (1,000,000, 2,000,000)
        lon, lat = bks.utmk_to_lonlat(1_000_000, 2_000_000)
        self.assertAlmostEqual(lon, 127.5, places=6)
        self.assertAlmostEqual(lat, 38.0, places=6)
        # 서울시청 부근 — UTM-K (953,900, 1,952,000) ≈ 126.978°E, 37.566°N (오차 0.002° 안)
        lon, lat = bks.utmk_to_lonlat(953_900, 1_952_000)
        self.assertAlmostEqual(lon, 126.978, delta=0.002)
        self.assertAlmostEqual(lat, 37.566, delta=0.002)


class CrsTest(unittest.TestCase):
    def test_is_geographic(self):
        geo = {"primary_column": "geometry", "columns": {"geometry": {"crs": {"type": "GeographicCRS", "name": "WGS 84"}}}}
        self.assertTrue(bks.is_geographic(json.dumps(geo)))
        utmk = {"primary_column": "geometry", "columns": {"geometry": {"crs": {"type": "ProjectedCRS", "id": {"authority": "EPSG", "code": 5179}}}}}
        self.assertFalse(bks.is_geographic(json.dumps(utmk)))
        self.assertTrue(bks.is_geographic(json.dumps({"columns": {"geometry": {"encoding": "WKB"}}})))   # crs 없음 = 경위도
        self.assertFalse(bks.is_geographic(b"not json"))


class NamesTest(unittest.TestCase):
    def test_sido_code_splits_merged_gwangju(self):
        self.assertEqual(bks.sido_code("서울특별시", "11440"), "KR-11")
        self.assertEqual(bks.sido_code("강원특별자치도", "51110"), "KR-42")
        self.assertEqual(bks.sido_code("전북특별자치도", "52111"), "KR-45")
        self.assertEqual(bks.sido_code("전남광주통합특별시", "12330"), "KR-29")   # 광산구
        self.assertEqual(bks.sido_code("전남광주통합특별시", "12210"), "KR-29")   # 동구
        self.assertEqual(bks.sido_code("전남광주통합특별시", "12110"), "KR-46")   # 목포시
        self.assertIsNone(bks.sido_code("없는도", "99999"))

    def test_district_name_merges_general_gu_in_provinces(self):
        self.assertEqual(bks.district_name("KR-41", "수원시장안구"), "수원시")
        self.assertEqual(bks.district_name("KR-41", "고양시일산동구"), "고양시")
        self.assertEqual(bks.district_name("KR-48", "창원시마산합포구"), "창원시")
        self.assertEqual(bks.district_name("KR-41", "광주시"), "광주시")
        self.assertEqual(bks.district_name("KR-11", "마포구"), "마포구")   # 서울 자치구는 그대로
        self.assertEqual(bks.district_name("KR-26", "부산진구"), "부산진구")

    def test_short_district(self):
        self.assertEqual(bks.short_district("마포구"), "마포")
        self.assertEqual(bks.short_district("중구"), "중구")   # 두 글자면 그대로
        self.assertEqual(bks.short_district("수원시"), "수원")
        self.assertEqual(bks.short_district("광주시"), "광주시")   # 시·도 이름(광주)과 헷갈리니 그대로
        self.assertEqual(bks.short_district("고성군"), "고성")


class DissolveTest(unittest.TestCase):
    def test_two_touching_squares_become_one_ring(self):
        a = [square(0, 0, 1)]
        b = [[[1, 0], [2, 0], [2, 1], [1, 1], [1, 0]]]
        rings = bks.dissolve([a, b])
        self.assertEqual(len(rings), 1)
        self.assertAlmostEqual(bks.ring_area(rings[0]), 2.0)

    def test_apart_squares_stay_two_rings(self):
        rings = bks.dissolve([[square(0, 0, 1)], [square(3, 0, 1)]])
        self.assertEqual(len(rings), 2)

    def test_single_polygon_with_hole_kept(self):
        rings = bks.dissolve([[square(0, 0, 4), square(1, 1, 1)]])
        self.assertEqual(len(rings), 2)


class SimplifyTest(unittest.TestCase):
    def test_douglas_peucker_drops_near_straight_points(self):
        line = [[0, 0], [1, 0.001], [2, -0.001], [3, 0]]
        self.assertEqual(bks.douglas_peucker(line, 0.01), [[0, 0], [3, 0]])
        self.assertEqual(len(bks.douglas_peucker([[0, 0], [1, 1], [2, 0]], 0.01)), 3)

    def test_shared_border_simplified_identically(self):
        # 왼쪽·오른쪽 구역이 지그재그 경계(x≈1)를 함께 쓴다 → 줄인 뒤에도 두 구역의 경계 점이 같아야 틈이 없다
        zig = [[1, 0]] + [[1 + (0.0004 if i % 2 else -0.0004), i * 0.1] for i in range(1, 10)] + [[1, 1]]
        left = [[0, 0]] + zig + [[0, 1], [0, 0]]
        right = [[2, 0], [2, 1]] + zig[::-1] + [[2, 0]]
        out = bks.simplify_shared([[left], [right]], [0.01, 0.01])
        lpts = {tuple(p) for p in out[0][0]}
        rpts = {tuple(p) for p in out[1][0]}
        shared = lpts & rpts
        self.assertEqual(shared, {(1, 0), (1, 1)})   # 지그재그는 사라지고 양 끝(갈림점)만 남는다
        self.assertLess(len(out[0][0]), len(left))

    def test_island_ring_keeps_shape(self):
        sq = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
        out = bks.simplify_shared([[sq]], [0.01])
        self.assertAlmostEqual(bks.ring_area(out[0][0]), 1.0)


class BuildTest(unittest.TestCase):
    def test_build_groups_by_sido_and_merges(self):
        rows = [
            ("41111", "수원시장안구", "경기도", [[square(127.0, 37.3, 0.01)]]),
            ("41113", "수원시권선구", "경기도", [[[[127.01, 37.3], [127.02, 37.3], [127.02, 37.31], [127.01, 37.31], [127.01, 37.3]]]]),
            ("11440", "마포구", "서울특별시", [[square(126.9, 37.55, 0.02)]]),
        ]
        out = bks.build(rows)
        self.assertEqual(set(out), {"KR-41", "KR-11"})
        gg = out["KR-41"]["districts"]
        self.assertEqual([d["name"] for d in gg], ["수원"])
        self.assertEqual(gg[0]["full"], "수원시")
        self.assertEqual(len(gg[0]["rings"]), 1)
        self.assertEqual(out["KR-11"]["districts"][0]["code"], "11440")
        self.assertEqual(len(out["KR-11"]["districts"][0]["bbox"]), 4)
        subs = gg[0]["subs"]                       # 수원시 안의 일반구 — 3단계 확대용
        self.assertEqual([x["name"] for x in subs], ["장안구", "권선구"])
        self.assertEqual(subs[0]["code"], "41111")
        self.assertNotIn("subs", out["KR-11"]["districts"][0])

    def test_neighbors_share_border_sorted_by_distance(self):
        rows = [
            ("11440", "마포구", "서울특별시", [[square(126.9, 37.5, 0.1)]]),
            ("11110", "종로구", "서울특별시", [[[[127.0, 37.5], [127.1, 37.5], [127.1, 37.6], [127.0, 37.6], [127.0, 37.5]]]]),
            ("41281", "고양시덕양구", "경기도", [[[[126.9, 37.6], [127.0, 37.6], [127.0, 37.7], [126.9, 37.7], [126.9, 37.6]]]]),
            ("11500", "강서구", "서울특별시", [[square(126.5, 37.5, 0.1)]]),   # 떨어져 있음
        ]
        out = bks.build(rows)
        mapo = next(d for d in out["KR-11"]["districts"] if d["full"] == "마포구")
        self.assertEqual({n[0] for n in mapo["near"]}, {"11110", "41281"})
        self.assertIn(["41281", "고양시"], mapo["near"])          # 다른 시·도 이웃도 [코드, 이름]
        gangseo = next(d for d in out["KR-11"]["districts"] if d["full"] == "강서구")
        self.assertEqual(gangseo["near"], [])


class OutputFilesTest(unittest.TestCase):
    """만들어 둔 파일 검사 — 시·도별로 나눠 받고, 합계 500KB 이하, 서울 25구."""

    def test_files_exist_and_small(self):
        files = sorted(DATA.glob("kr_sigungu_KR-*.json"))
        self.assertEqual(len(files), 17)
        self.assertLessEqual(sum(f.stat().st_size for f in files), 500_000)

    def test_seoul_has_25_gu_and_source(self):
        d = json.loads((DATA / "kr_sigungu_KR-11.json").read_text(encoding="utf-8"))
        self.assertEqual(d["code"], "KR-11")
        self.assertEqual(len(d["districts"]), 25)
        self.assertIn("공공누리", d["source"])
        self.assertIn("마포", [x["name"] for x in d["districts"]])
        for x in d["districts"]:
            self.assertTrue(x["rings"])

    def test_gyeonggi_merges_general_gu(self):
        d = json.loads((DATA / "kr_sigungu_KR-41.json").read_text(encoding="utf-8"))
        names = [x["full"] for x in d["districts"]]
        self.assertIn("수원시", names)
        self.assertNotIn("수원시장안구", names)
        self.assertEqual(len(names), len(set(names)))


if __name__ == "__main__":
    unittest.main()
