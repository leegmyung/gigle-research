"""공연장 → 시·군·구 배정(scripts/venue_districts.py) 검사 — 좌표가 어느 구역 다각형 안인지, 바다에 살짝 빠지면 가까운 구역."""
import csv
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import venue_districts as vd  # noqa: E402


def square(x, y, s):
    return [[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]]


SIDO = [
    {"code": "KR-11", "name": "서울", "districts": [
        {"code": "11440", "name": "마포", "full": "마포구", "bbox": [126.9, 37.5, 127.0, 37.6], "rings": [square(126.9, 37.5, 0.1)]},
        {"code": "11110", "name": "종로", "full": "종로구", "bbox": [127.0, 37.5, 127.1, 37.6], "rings": [square(127.0, 37.5, 0.1)]},
    ]},
    {"code": "KR-41", "name": "경기", "districts": [
        {"code": "41110", "name": "수원", "full": "수원시", "bbox": [127.0, 37.2, 127.1, 37.3],
         "rings": [square(127.0, 37.2, 0.1), square(127.04, 37.24, 0.02)],   # 가운데 구멍
         "subs": [{"code": "41111", "name": "장안구", "full": "장안구", "rings": [[[127.0, 37.2], [127.03, 37.2], [127.03, 37.3], [127.0, 37.3], [127.0, 37.2]]]}]},
    ]},
]


class AssignTest(unittest.TestCase):
    def test_point_inside_polygon(self):
        idx = vd.DistrictIndex(SIDO)
        hit = idx.locate(126.95, 37.55)
        self.assertEqual((hit["sido"], hit["district"], hit["method"]), ("서울", "마포구", "polygon"))
        self.assertEqual(idx.locate(127.05, 37.55)["district"], "종로구")

    def test_hole_is_outside_then_nearest(self):
        idx = vd.DistrictIndex(SIDO)
        hit = idx.locate(127.05, 37.25)   # 구멍 안 — 다각형 밖이지만 가장 가까운 구역(수원)으로
        self.assertEqual(hit["district"], "수원시")
        self.assertEqual(hit["method"], "nearest")

    def test_sub_district_of_city(self):
        idx = vd.DistrictIndex(SIDO)
        self.assertEqual(idx.locate(127.01, 37.25)["sub"], "장안구")
        self.assertEqual(idx.locate(127.08, 37.25)["sub"], "")
        self.assertEqual(idx.locate(126.95, 37.55)["sub"], "")

    def test_far_point_is_unassigned(self):
        idx = vd.DistrictIndex(SIDO)
        self.assertIsNone(idx.locate(130.0, 33.0))

    def test_point_just_off_coast_snaps_to_nearest(self):
        idx = vd.DistrictIndex(SIDO)
        hit = idx.locate(126.895, 37.55)   # 마포 서쪽 약 450m 밖
        self.assertEqual(hit["district"], "마포구")
        self.assertEqual(hit["method"], "nearest")


class RowsTest(unittest.TestCase):
    def test_rows_compare_with_address_district(self):
        idx = vd.DistrictIndex(SIDO)
        profiles = {"venues": {
            "A": {"lat": 37.55, "lon": 126.95},
            "B": {"lat": 37.55, "lon": 127.05},
            "C": {"lat": None, "lon": None},
            "@계정": {"lat": 37.55, "lon": 126.95},
        }}
        address = {"A": "마포구", "B": "마포구"}
        rows = vd.build_rows(profiles, idx, address)
        by = {r["venue"]: r for r in rows}
        self.assertEqual(set(by), {"A", "B"})            # 좌표 없는 곳·'@계정'은 뺀다
        self.assertEqual(by["A"]["agree"], "yes")
        self.assertEqual(by["B"]["agree"], "no")         # 주소는 마포구인데 좌표는 종로구 → 확인 거리
        self.assertEqual(by["A"]["district_code"], "11440")
        self.assertEqual(by["A"]["district_short"], "마포")

    def test_address_district_map_normalizes_names(self):
        venues = [
            {"name": "A", "our_venue": "A2", "district": "마포구"},
            {"name": "B", "district": ""},
            {"name": "C", "district": "수원시 장안구"},
            {"name": "D", "district": "마산회원구", "address": "경남 창원시 마산회원구 3·15대로 1"},
            {"name": "E", "district": "중구", "address": "서울특별시 중구 세종대로 1"},
        ]
        got = vd.address_districts(venues)
        self.assertEqual(got["A"], "마포구")
        self.assertEqual(got["A2"], "마포구")
        self.assertNotIn("B", got)
        self.assertEqual(got["C"], "수원시")              # 일반구는 시로 맞춘다 (경계 자료와 같게)
        self.assertEqual(got["D"], "창원시")              # 구만 적혀 있으면 주소에서 시를 찾는다
        self.assertEqual(got["E"], "중구")

    def test_no_coord_venue_falls_back_to_address_district(self):
        idx = vd.DistrictIndex(SIDO)
        profiles = {"venues": {"A": {"lat": 37.55, "lon": 126.95}, "N": {"lat": None, "lon": None},
                               "M": {"lat": None}, "Old": {"lat": None}}}
        places = {"N": ("서울", "종로구"), "M": ("서울", "없는구"), "Old": ("경기", "수원시")}
        rows = vd.build_rows(profiles, idx, {"A": "마포구"}, places)
        by = {r["venue"]: r for r in rows}
        self.assertEqual(by["N"]["method"], "address")          # 좌표가 없으면 주소의 구로 (지도 점은 못 그림, 목록에만)
        self.assertEqual(by["N"]["district_code"], "11110")
        self.assertEqual(by["N"]["sido"], "서울")
        self.assertEqual(by["Old"]["district"], "수원시")
        self.assertNotIn("M", by)                               # 경계 자료에 없는 구 이름이면 뺀다
        self.assertEqual(by["A"]["method"], "polygon")

    def test_address_places_keep_province(self):
        venues = [{"name": "N", "province": "서울", "district": "종로구"},
                  {"name": "C", "province": "경남", "district": "마산회원구", "address": "경남 창원시 마산회원구 1"},
                  {"name": "X", "province": "", "district": "종로구"}]
        got = vd.address_places(venues)
        self.assertEqual(got["N"], ("서울", "종로구"))
        self.assertEqual(got["C"], ("경남", "창원시"))
        self.assertNotIn("X", got)

    def test_csv_text_has_header(self):
        text = vd.to_csv([{"venue": "A", "sido": "서울", "district_code": "11440", "district": "마포구",
                           "district_short": "마포", "sub": "", "method": "polygon", "address_district": "", "agree": ""}])
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(rows[0]["district"], "마포구")
        self.assertEqual(list(rows[0]), vd.FIELDS)


if __name__ == "__main__":
    unittest.main()
