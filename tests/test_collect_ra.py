"""RA(ra.co) 서울 파티 수집기 변환 로직 테스트 — 인터넷·aside 없이 가상 화면 자료로."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_ra as cr  # noqa: E402
import event_schema as es  # noqa: E402

AT = "2026-12-30T21:00:00+09:00"


def apollo():
    return {
        "Event:2473125": {"__typename": "Event", "id": "2473125", "title": "Anticipation",
                          "date": "2027-01-10T00:00:00.000", "startTime": "2027-01-10T22:00:00.000",
                          "endTime": "2027-01-11T06:00:00.000", "contentUrl": "/events/2473125", "cost": "15,000",
                          "isTicketed": True, "venue": {"__ref": "Venue:1"},
                          "artists": [{"__ref": "Artist:9"}, {"__ref": "Artist:8"}]},
        "Event:2": {"__typename": "Event", "id": "2", "title": "No Venue Night", "date": "2027-01-11T00:00:00.000",
                    "startTime": None, "contentUrl": "/events/2", "cost": "", "isTicketed": False, "venue": None,
                    "artists": []},
        "Venue:1": {"__typename": "Venue", "id": "1", "name": "Volero", "address": "서울 용산구 이태원로 1"},
        "Artist:9": {"__typename": "Artist", "name": "DJ Alpha"},
        "Artist:8": {"__typename": "Artist", "name": "Beta"},
        "ROOT_QUERY": {"__typename": "Query"},
    }


class ApolloTest(unittest.TestCase):
    def test_events_resolved(self):
        got = {e["id"]: e for e in cr.apollo_events(apollo())}
        e = got["2473125"]
        self.assertEqual(e["title"], "Anticipation")
        self.assertEqual(e["date"], "2027-01-10")
        self.assertEqual(e["start_time"], "22:00")
        self.assertEqual(e["venue"], "Volero")
        self.assertEqual(e["artists"], ["DJ Alpha", "Beta"])
        self.assertEqual(e["url"], "https://ra.co/events/2473125")
        self.assertTrue(e["ticketed"])
        self.assertEqual(got["2"]["venue"], "")

    def test_broken_state(self):
        self.assertEqual(cr.apollo_events(None), [])
        self.assertEqual(cr.apollo_events({"Event:1": "x"}), [])


class DomTest(unittest.TestCase):
    def test_parse_date_text(self):
        self.assertEqual(cr.parse_ra_date("Fri, 9 Jan 2027"), "2027-01-09")
        self.assertEqual(cr.parse_ra_date("Sat, 31 Dec 2026 22:00 - 06:00"), "2026-12-31")
        self.assertEqual(cr.parse_ra_date("2027년 1월 9일"), "2027-01-09")
        self.assertIsNone(cr.parse_ra_date("soon"))

    def test_dom_event(self):
        d = {"url": "https://ra.co/events/77", "title": " Night ", "dateText": "Sat, 9 Jan 2027", "time": "22:00 - 06:00",
             "venue": "Faust", "artists": ["A", "A", "B"], "cost": "20,000"}
        e = cr.dom_event(d)
        self.assertEqual((e["id"], e["title"], e["date"], e["start_time"]), ("77", "Night", "2027-01-09", "22:00"))
        self.assertEqual(e["artists"], ["A", "B"])

    def test_event_ids_from_links(self):
        links = ["https://ra.co/events/123", "https://ra.co/events/123?x=1", "https://ra.co/events/kr/seoul",
                 "/events/456", "https://ra.co/clubs/1"]
        self.assertEqual(cr.event_ids(links), ["123", "456"])


class ToEventTest(unittest.TestCase):
    def setUp(self):
        self.m = es.VenueMatcher({"볼레로": "볼레로"}, master=[{"name": "볼레로", "aliases": ["Volero"]}])

    def test_party_row(self):
        n = {e["id"]: e for e in cr.apollo_events(apollo())}["2473125"]
        row = cr.to_event(n, self.m, lambda s: s.lower(), AT)
        self.assertEqual(row["source"], "ra")
        self.assertEqual(row["kind"], "파티")
        self.assertEqual((row["venue_key"], row["venue_known"]), ("볼레로", True))
        self.assertEqual(row["lineup"], ["dj alpha", "beta"])
        self.assertEqual(row["price"], "15,000원")
        self.assertEqual(row["ticket_url"], "https://ra.co/events/2473125")
        self.assertEqual(row["source_urls"], ["https://ra.co/events/2473125"])
        self.assertIsNone(row["end_date"])        # 밤샘 파티(다음 날 아침 끝)는 하루 행사

    def test_not_ticketed_has_no_ticket_url(self):
        n = {e["id"]: e for e in cr.apollo_events(apollo())}["2"]
        self.assertIsNone(cr.to_event(n, self.m, str, AT)["ticket_url"])

    def test_no_date_or_non_music_dropped(self):
        self.assertIsNone(cr.to_event({"id": "1", "title": "x", "date": None}, self.m, str, AT))
        self.assertIsNone(cr.to_event({"id": "1", "title": "사진 전시 오프닝", "date": "2027-01-01"}, self.m, str, AT))

    def test_price_variants(self):
        self.assertEqual(cr.ra_price("₩20,000"), "20,000원")
        self.assertEqual(cr.ra_price("30000 KRW"), "30,000원")
        self.assertEqual(cr.ra_price("Free"), "무료")
        self.assertIsNone(cr.ra_price(""))


class MergeListAndDetailTest(unittest.TestCase):
    def test_detail_fills_missing_fields(self):
        base = [{"id": "5", "title": "Night", "date": "2027-01-09", "start_time": None, "venue": "", "artists": [],
                 "cost": "", "ticketed": None, "url": "https://ra.co/events/5"}]
        detail = [{"id": "5", "title": "Night", "date": "2027-01-09", "start_time": "23:00", "venue": "Faust",
                   "artists": ["A"], "cost": "10,000", "ticketed": None, "url": "https://ra.co/events/5"},
                  {"id": "6", "title": "Other", "date": "2027-01-10", "start_time": None, "venue": "Cakeshop",
                   "artists": [], "cost": "", "ticketed": None, "url": "https://ra.co/events/6"}]
        got = {e["id"]: e for e in cr.merge_details(base, detail)}
        self.assertEqual((got["5"]["venue"], got["5"]["start_time"], got["5"]["artists"]), ("Faust", "23:00", ["A"]))
        self.assertIn("6", got)
        self.assertEqual(base[0]["venue"], "")   # 입력은 그대로

    def test_needs_detail(self):
        self.assertTrue(cr.needs_detail({"venue": "", "artists": ["A"], "date": "2027-01-01"}))
        self.assertTrue(cr.needs_detail({"venue": "V", "artists": [], "date": "2027-01-01"}))
        self.assertFalse(cr.needs_detail({"venue": "V", "artists": ["A"], "date": "2027-01-01"}))


class ReplOutputTest(unittest.TestCase):
    def test_list_result_shapes(self):
        events, ids = cr.list_result({"apollo": apollo(), "links": ["https://ra.co/events/2473125", "https://ra.co/events/9"]})
        self.assertEqual(len(events), 2)
        self.assertEqual(ids, ["2473125", "9"])
        self.assertEqual(cr.list_result(None), ([], []))

class CollectTest(unittest.TestCase):
    def test_list_then_detail_for_missing(self):
        calls = []

        def repl(code):
            calls.append(code)
            if len(calls) == 1:
                return {"apollo": apollo(), "links": ["https://ra.co/events/2473125", "https://ra.co/events/2",
                                                       "https://ra.co/events/9"]}
            return [{"url": "https://ra.co/events/2", "apollo": None,
                     "dom": {"url": "https://ra.co/events/2", "title": "No Venue Night", "dateText": "Mon, 11 Jan 2027",
                             "venue": "Faust", "artists": ["C"], "time": "", "cost": ""}},
                    {"url": "https://ra.co/events/9", "error": "timeout"}]

        events, counts = cr.collect("2027-01-01", 40, repl=repl)
        got = {e["id"]: e for e in events}
        self.assertEqual(got["2"]["venue"], "Faust")
        self.assertEqual(counts["detail_pages"], 2)            # 목록에 없는 9 + 장소 빠진 2
        self.assertNotIn("/api", calls[1])

    def test_empty_list_raises(self):
        with self.assertRaises(RuntimeError):
            cr.collect("2027-01-01", 40, repl=lambda code: {"apollo": None, "links": []})


if __name__ == "__main__":
    unittest.main()
