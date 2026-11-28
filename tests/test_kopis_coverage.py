import sys
import unittest
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kopis_coverage as kc  # noqa: E402

START, END = date(2024, 11, 28), date(2026, 11, 28)


def perf(pid, area, day, venue="롤링홀 (롤링홀)", performers=(), fetched="2026-11-28"):
    return {"mt20id": pid, "area": area, "prfpdfrom": day, "fcltynm": venue, "fetched": fetched,
            "performers": [list(p) for p in performers]}


class AreaTest(unittest.TestCase):
    def test_area_to_province(self):
        self.assertEqual(kc.area_province("서울특별시"), "서울")
        self.assertEqual(kc.area_province("전북특별자치도"), "전북")
        self.assertEqual(kc.area_province("경상남도"), "경남")
        self.assertEqual(kc.area_province(""), kc.UNKNOWN)


class OurEventsTest(unittest.TestCase):
    def test_counts_distinct_venue_dates_in_range_gig_branch_only(self):
        rows = [
            {"team_key": "a", "branch": "공연", "source": "indistreet", "signal_date": "2025-01-01", "venue": "롤링홀"},
            {"team_key": "b", "branch": "공연", "source": "indistreet", "signal_date": "2025-01-01", "venue": "롤링홀"},
            {"team_key": "c", "branch": "공연", "source": "indiego", "signal_date": "2023-01-01", "venue": "롤링홀"},
            {"team_key": "d", "branch": "큐레이션", "source": "izm", "signal_date": "2025-01-01", "venue": ""},
            {"team_key": "e", "branch": "공연", "source": "kopis", "signal_date": "2025-02-01", "venue": "오방가르드"},
            {"team_key": "f", "branch": "공연", "source": "regional", "signal_date": "2025-03-01", "venue": "오방가르드"},
        ]
        prov = {"롤링홀": "서울", "오방가르드": "부산"}
        events = kc.our_events(rows, prov, START, END)
        self.assertEqual(kc.province_counts(events.values()), Counter({"서울": 1, "부산": 1}))
        team_dates = kc.our_team_dates(rows, START, END)
        self.assertEqual(team_dates["a"], {"2025-01-01"})
        self.assertNotIn("e", team_dates)


class KopisEventsTest(unittest.TestCase):
    def test_events_and_overlap(self):
        cache = {
            "P1": perf("P1", "부산광역시", "2025-03-01", "오방가르드 (오방가르드)", [("A", "cast_known")]),
            "P2": perf("P2", "부산광역시", "2025-04-01", "오방가르드 (오방가르드)"),
            "P3": perf("P3", "서울특별시", "2023-01-01"),
            "P4": perf("P4", "대구광역시", "2025-05-05", fetched=""),
        }
        ev = kc.kopis_events(cache, START, END, team_key=lambda n: n.lower())
        self.assertEqual({e["mt20id"] for e in ev}, {"P1", "P2", "P4"})
        p1 = next(e for e in ev if e["mt20id"] == "P1")
        self.assertEqual(p1["teams"], ["a"])
        ours = {kc.overlap_key("오방가르드", "2025-03-01"): "부산"}
        new = [e for e in ev if not kc.is_overlap(e, ours)]
        self.assertEqual({e["mt20id"] for e in new}, {"P2", "P4"})


class FacilityProvinceTest(unittest.TestCase):
    def test_facility_address_beats_merged_area_name(self):
        cache = {"P1": {**perf("P1", "전남광주통합특별시", "2025-03-01"), "mt10id": "FC1"},
                 "P2": {**perf("P2", "전남광주통합특별시", "2025-03-02"), "mt10id": "FC2"}}
        fac = {"FC1": {"adres": "전남광주통합특별시 동구 금남로 1"}, "FC2": {"adres": "전남광주통합특별시 나주시 x로 1"}}
        ev = kc.kopis_events(cache, START, END, team_key=str, facilities=fac)
        self.assertEqual({e["mt20id"]: e["province"] for e in ev}, {"P1": "광주", "P2": "전남"})


class TableTest(unittest.TestCase):
    def test_rows_sorted_with_totals(self):
        rows = kc.province_table(Counter({"서울": 10, "부산": 2}), Counter({"서울": 5, "부산": 4, "제주": 1}),
                                 Counter({"서울": 1, "부산": 2, "제주": 1}), Counter({"서울": 1, "부산": 2, "제주": 1}))
        self.assertEqual(rows[0]["province"], "서울")
        self.assertEqual(rows[-1]["province"], "합계")
        busan = next(r for r in rows if r["province"] == "부산")
        self.assertEqual(busan["after"], 4)
        self.assertEqual(busan["growth"], "+100%")
        jeju = next(r for r in rows if r["province"] == "제주")
        self.assertEqual(jeju["growth"], "새로")
        self.assertEqual(busan["kopis_new_small"], 0)

    def test_small_new_column(self):
        rows = kc.province_table(Counter({"부산": 2}), Counter({"부산": 4}), Counter({"부산": 3}),
                                 Counter({"부산": 3}), Counter({"부산": 1}))
        self.assertEqual(rows[0]["kopis_new_small"], 1)
        self.assertEqual(rows[-1]["kopis_new_small"], 1)


class TopTeamsTest(unittest.TestCase):
    def test_new_gigs_for_top_teams(self):
        top = ["a", "b", "c", "d"]
        kopis = {"a": {"2025-01-01"}, "b": {"2025-02-02", "2025-03-03"}, "c": {"2025-04-04"}, "z": {"2025-01-01"}}
        ours = {"a": {"2025-01-01"}, "b": {"2025-02-02"}}
        got = kc.top_team_gain(top, kopis, ours)
        self.assertEqual(got["with_kopis"], 3)
        self.assertEqual(got["new_gig"], 2)          # b(새 날짜)·c
        self.assertEqual(got["no_prior_gig"], 1)     # c
        self.assertEqual(got["new_gig_teams"], ["b", "c"])


if __name__ == "__main__":
    unittest.main()
