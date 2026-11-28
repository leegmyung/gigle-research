import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kopis_venues as kv  # noqa: E402


def entry(**kw):
    base = {"name": "문래재즈IN", "aliases": [], "our_names": [], "province": "서울", "city": "서울",
            "district": "영등포구", "address": "서울 영등포구 도림로 475 2층", "capacity": None,
            "lat": None, "lon": None, "sources": [{"url": "https://example.com", "note": "x"}]}
    base.update(kw)
    return base


def fac(**kw):
    base = {"mt10id": "FC1", "fcltynm": "문래재즈IN", "seatscale": 60, "mt13cnt": 1,
            "adres": "서울특별시 영등포구 도림로 475 (문래동4가)", "la": 37.5161339, "lo": 126.8906595,
            "halls": [{"name": "문래재즈IN", "id": "FC1-01", "seats": 60}]}
    base.update(kw)
    return base


class MatchTest(unittest.TestCase):
    def test_name_and_address_is_high(self):
        p = kv.match_entry(entry(), [fac()])
        self.assertEqual(p["confidence"], "high")
        self.assertEqual(p["mt10id"], "FC1")
        self.assertEqual(p["seats"], 60)

    def test_name_and_district_without_road_is_medium(self):
        p = kv.match_entry(entry(address=""), [fac()])
        self.assertEqual(p["confidence"], "medium")
        self.assertIn("구·군", p["reason"])

    def test_other_branch_same_district_not_high(self):
        e = entry(name="벨로주 홍대", address="서울 마포구 잔다리로 1", district="마포구", province="서울")
        p = kv.match_entry(e, [fac(fcltynm="벨로주 [망원]", adres="서울특별시 마포구 포은로 117 (망원동)")])
        self.assertNotEqual((p or {}).get("confidence"), "high")

    def test_name_same_province_other_district_is_medium(self):
        p = kv.match_entry(entry(address="", district="마포구"), [fac()])
        self.assertEqual(p["confidence"], "medium")

    def test_name_other_province_is_skipped(self):
        self.assertIsNone(kv.match_entry(entry(province="부산", city="부산", district="", address=""), [fac()]))

    def test_address_only_is_medium(self):
        p = kv.match_entry(entry(name="재즈클럽 문래"), [fac()])
        self.assertEqual(p["confidence"], "medium")

    def test_alias_counts_as_name(self):
        p = kv.match_entry(entry(name="Mullae Jazz", aliases=["문래재즈IN"]), [fac()])
        self.assertEqual(p["confidence"], "high")

    def test_generic_names_do_not_match(self):
        e = entry(name="라이브홀", address="", district="")
        self.assertIsNone(kv.match_entry(e, [fac(fcltynm="라이브홀", adres="서울특별시")]))

    def test_two_high_candidates_become_medium(self):
        p = kv.match_entry(entry(), [fac(), fac(mt10id="FC2")])
        self.assertEqual(p["confidence"], "medium")
        self.assertIn("여러", p["reason"])

    def test_no_match(self):
        self.assertIsNone(kv.match_entry(entry(name="롤링홀", address="서울 마포구 어울마당로 35"), [fac()]))


class SeatsTest(unittest.TestCase):
    def test_single_hall_uses_facility_seats(self):
        self.assertEqual(kv.seats_for(entry(), fac()), 60)

    def test_multi_hall_picks_matching_hall(self):
        f = fac(fcltynm="KT&G 상상마당", mt13cnt=2, seatscale=600,
                halls=[{"name": "라이브홀", "id": "a", "seats": 400}, {"name": "시네마", "id": "b", "seats": 200}])
        self.assertIsNone(kv.seats_for(entry(name="상상마당 홍대"), f))
        self.assertEqual(kv.seats_for(entry(name="롤링홀", aliases=["시네마"]), f), 200)

    def test_zero_seats_is_none(self):
        self.assertIsNone(kv.seats_for(entry(), fac(seatscale=0, halls=[{"name": "문래재즈IN", "id": "x", "seats": 0}])))


class SearchTest(unittest.TestCase):
    def test_searches_by_facility_name_param(self):
        import xml.etree.ElementTree as ET
        seen = []

        class Fake:
            def get(self, path, **params):
                seen.append((path, params))
                if path == "prfplc":
                    return ET.fromstring("<dbs><db><mt10id>FC9</mt10id><fcltynm>문래재즈IN</fcltynm></db></dbs>")
                return ET.fromstring("<dbs><db><mt10id>FC9</mt10id><fcltynm>문래재즈IN</fcltynm>"
                                     "<seatscale>60</seatscale></db></dbs>")

        fac, report = {}, []
        kv.search_facilities(Fake(), [entry()], fac, report, save=lambda f: None)
        self.assertEqual(seen[0][1]["shprfnmfct"], "문래재즈IN")
        self.assertNotIn("shprfnm", seen[0][1])
        self.assertEqual(fac["FC9"]["seatscale"], 60)


class ApplyTest(unittest.TestCase):
    def test_fills_only_empty_fields_for_high_and_does_not_mutate(self):
        cfg = {"venues": [entry(), entry(name="B", capacity=100, lat=1.0, lon=2.0)]}
        before = copy.deepcopy(cfg)
        props = [kv.match_entry(cfg["venues"][0], [fac()]),
                 {**kv.match_entry(entry(), [fac()]), "venue": "B"}]
        new, changes = kv.apply_high(cfg, props, "2026-11-28")
        self.assertEqual(cfg, before)
        v = new["venues"][0]
        self.assertEqual(v["capacity"], 60)
        self.assertAlmostEqual(v["lat"], 37.516134)
        self.assertEqual(v["geo_method"], "kopis")
        self.assertEqual(v["geo_confidence"], "high")
        self.assertIn("KOPIS", v["capacity_note"])
        self.assertTrue(any("kopis.or.kr" in s["url"] for s in v["sources"]))
        self.assertEqual(new["venues"][1]["capacity"], 100)
        self.assertEqual(new["venues"][1]["lat"], 1.0)
        self.assertEqual({c["venue"] for c in changes}, {"문래재즈IN"})

    def test_capacity_skipped_when_capacity_file_has_value(self):
        cfg = {"venues": [entry(name="롤링홀", aliases=["문래재즈IN"])]}
        p = kv.match_entry(cfg["venues"][0], [fac()])
        new, changes = kv.apply_high(cfg, [p], "2026-11-28", skip_capacity={"롤링홀"})
        self.assertIsNone(new["venues"][0]["capacity"])
        self.assertIsNotNone(new["venues"][0]["lat"])
        self.assertEqual(changes[0]["fields"], ["lat/lon"])

    def test_capacity_file_names(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.json"
            path.write_text(json.dumps({"venues": {"롤링홀": {"capacity": 450}, "X": {"capacity": None}}}), "utf-8")
            self.assertEqual(kv.capacity_file_names(path), {"롤링홀"})

    def test_medium_is_not_applied(self):
        cfg = {"venues": [entry(address="", district="마포구")]}
        p = kv.match_entry(cfg["venues"][0], [fac()])
        new, changes = kv.apply_high(cfg, [p], "2026-11-28")
        self.assertIsNone(new["venues"][0]["capacity"])
        self.assertEqual(changes, [])


if __name__ == "__main__":
    unittest.main()
