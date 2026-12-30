"""예매 링크 보강기(ticket_links) 테스트 — 인터넷 없이 가상 페이지·가상 KOPIS 응답으로."""
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ticket_links as tl  # noqa: E402

TODAY = "2026-12-30"
GIG = "https://indistreet.com/gigs/2026-12-31-a-xyz"


def indistreet_page(description="공연 안내", booking='"$undefined"'):
    """인디스트릿 공연 페이지처럼 self.__next_f.push 조각에 gigDescription·bookingLink 를 넣는다."""
    body = ('2b:["$","$Lc2",null,{"gigDocumentId":"x","gigTitle":"t","gigDescription":'
            + json.dumps(description, ensure_ascii=False) + ',"bookingLink":' + booking + "}]\n")
    half = len(body) // 2
    pushes = "".join(f"<script>self.__next_f.push([1,{json.dumps(p, ensure_ascii=False)}])</script>"
                     for p in (body[:half], body[half:]))
    return f"<html><body>{pushes}</body></html>"


def kopis_detail(relates=(), price="전석 30,000원"):
    rel = "".join(f"<relate><relatenm>{n}</relatenm><relateurl>{u}</relateurl></relate>" for n, u in relates)
    xml = (f"<dbs><db><mt20id>PF1</mt20id><pcseguidance>{price}</pcseguidance>"
           f"<relates>{rel}</relates></db></dbs>")
    return ET.fromstring(xml)


def gig_row(source, url, day, sid="s1"):
    return {"source": source, "gig_url": url, "gig_date": day, "source_id": sid}


class TextTest(unittest.TestCase):
    def test_ticket_host_wins_over_other_links(self):
        text = "인스타 https://www.instagram.com/abc\n예스24 https://ticket.yes24.com/Perf/61334"
        self.assertEqual(tl.ticket_from_text(text), "https://ticket.yes24.com/Perf/61334")

    def test_booking_line_link_when_no_known_host(self):
        text = "안내\n예매 : https://forms.example.com/abc)\n문의 https://x.com/y"
        self.assertEqual(tl.ticket_from_text(text), "https://forms.example.com/abc")

    def test_instagram_on_booking_line_is_not_ticket(self):
        self.assertIsNone(tl.ticket_from_text("예매는 https://www.instagram.com/club_x 프로필 링크"))

    def test_no_link(self):
        self.assertIsNone(tl.ticket_from_text("별도의 예매는 진행하지 않습니다"))

    def test_price_only_from_price_lines(self):
        text = "일시 2026년 12월 31일\n티켓 : 사전 예매 27,000원 / 현장 32,000원\n수용 300명"
        self.assertEqual(tl.price_from_text(text), "27,000원 / 32,000원")

    def test_price_free(self):
        self.assertEqual(tl.price_from_text("예매료 : 무료 입장"), "무료")

    def test_price_none(self):
        self.assertIsNone(tl.price_from_text("출연: A, B"))


class IndistreetTest(unittest.TestCase):
    def test_external_booking_link_object(self):
        html = indistreet_page(booking='{"url":"https://www.ticketlink.co.kr/product/66779","external":true}')
        self.assertEqual(tl.parse_indistreet(html, GIG)["ticket_url"], "https://www.ticketlink.co.kr/product/66779")

    def test_relative_booking_link_is_made_absolute(self):
        html = indistreet_page(booking='{"url":"/gigs/2026-12-31-a-xyz/book","external":false}')
        self.assertEqual(tl.parse_indistreet(html, GIG)["ticket_url"], "https://indistreet.com/gigs/2026-12-31-a-xyz/book")

    def test_falls_back_to_description_link(self):
        html = indistreet_page("예매: https://tickets.interpark.com/goods/123\n입장료 20,000원")
        got = tl.parse_indistreet(html, GIG)
        self.assertEqual(got["ticket_url"], "https://tickets.interpark.com/goods/123")
        self.assertEqual(got["price"], "20,000원")

    def test_sns_booking_link_ignored(self):
        html = indistreet_page(booking='{"url":"https://www.instagram.com/club_x","external":true}')
        self.assertIsNone(tl.parse_indistreet(html, GIG)["ticket_url"])

    def test_nothing(self):
        self.assertEqual(tl.parse_indistreet(indistreet_page(), GIG), {"ticket_url": None, "price": None})

    def test_page_without_stream(self):
        self.assertEqual(tl.parse_indistreet("<html></html>", GIG), {"ticket_url": None, "price": None})


class KopisTest(unittest.TestCase):
    def test_first_relate_and_price(self):
        root = kopis_detail([("놀유니버스", "http://ticket.interpark.com/Ticket/Goods/GoodsInfo.asp?GoodsCode=1"),
                             ("예스24", "https://ticket.yes24.com/Perf/2")])
        self.assertEqual(tl.parse_kopis(root), {"ticket_url": "http://ticket.interpark.com/Ticket/Goods/GoodsInfo.asp?GoodsCode=1",
                                                "price": "30,000원"})

    def test_missing_performance(self):
        self.assertEqual(tl.parse_kopis(None), {"ticket_url": None, "price": None})   # NODATA(지워진 공연)

    def test_no_relates(self):
        self.assertEqual(tl.parse_kopis(kopis_detail(price="")), {"ticket_url": None, "price": None})


class TargetsTest(unittest.TestCase):
    def test_upcoming_first_then_recent_past_and_skips(self):
        rows = [gig_row("indistreet", "u_past_old", "2025-01-01"), gig_row("indistreet", "u_past_new", "2026-12-01"),
                gig_row("indistreet", "u_soon", "2027-01-02"), gig_row("indistreet", "u_today", "2026-12-30"),
                gig_row("indistreet", "u_today", "2026-12-30"), gig_row("kopis", "k1", "2027-01-01"),
                gig_row("indistreet", "u_done", "2027-01-05"), gig_row("indistreet", "u_checked_past", "2026-11-01")]
        state = {"u_done": {"ticket_url": "https://t", "checked": "2026-12-01"},
                 "u_checked_past": {"ticket_url": None, "checked": "2026-12-01"}}
        got = tl.targets(rows, state, "indistreet", TODAY, limit=10)
        self.assertEqual([t["url"] for t in got], ["u_today", "u_soon", "u_past_new", "u_past_old"])

    def test_upcoming_without_link_rechecked_after_a_week(self):
        rows = [gig_row("indistreet", "a", "2027-01-10"), gig_row("indistreet", "b", "2027-01-10")]
        state = {"a": {"ticket_url": None, "checked": "2026-12-29"}, "b": {"ticket_url": None, "checked": "2026-12-20"}}
        self.assertEqual([t["url"] for t in tl.targets(rows, state, "indistreet", TODAY, limit=10)], ["b"])

    def test_limit(self):
        rows = [gig_row("kopis", f"k{i}", "2027-01-01", sid=f"PF{i}") for i in range(5)]
        got = tl.targets(rows, {}, "kopis", TODAY, limit=2)
        self.assertEqual(len(got), 2)
        self.assertEqual(got[0]["source_id"], "PF0")


class RunTest(unittest.TestCase):
    def test_run_records_results_and_failures(self):
        rows = [gig_row("indistreet", "ok", "2027-01-01"), gig_row("indistreet", "bad", "2027-01-02"),
                gig_row("kopis", "kp", "2027-01-01", sid="PF9")]
        pages = {"ok": indistreet_page("예매 https://ticket.melon.com/p/1")}

        def fetch_page(url):
            if url not in pages:
                raise OSError("timeout")
            return pages[url]

        state, report = tl.run(rows, {}, TODAY, fetch_page=fetch_page,
                               fetch_kopis=lambda pid: kopis_detail([("멜론", "https://ticket.melon.com/k/9")]),
                               limits={"indistreet": 10, "kopis": 10})
        self.assertEqual(state["ok"], {"ticket_url": "https://ticket.melon.com/p/1", "price": None, "checked": TODAY})
        self.assertNotIn("bad", state)   # 실패한 곳은 기록하지 않아 다음에 다시 시도
        self.assertEqual(state["kp"]["ticket_url"], "https://ticket.melon.com/k/9")
        self.assertTrue(any("실패 1" in line for line in report))

    def test_run_does_not_mutate_input_state(self):
        before = {"x": {"ticket_url": "https://t", "checked": "2026-12-01"}}
        state, _ = tl.run([], before, TODAY, fetch_page=None, fetch_kopis=None, limits={"indistreet": 1, "kopis": 1})
        self.assertIsNot(state, before)
        self.assertEqual(before, {"x": {"ticket_url": "https://t", "checked": "2026-12-01"}})

    def test_kopis_skipped_without_fetcher(self):
        rows = [gig_row("kopis", "kp", "2027-01-01", sid="PF9")]
        state, report = tl.run(rows, {}, TODAY, fetch_page=lambda u: "", fetch_kopis=None,
                               limits={"indistreet": 1, "kopis": 1})
        self.assertNotIn("kp", state)


class ApplyTest(unittest.TestCase):
    def test_fills_missing_only_and_keeps_input(self):
        cands = [{"source_urls": ["u1"], "ticket_url": None, "price": None},
                 {"source_urls": ["u2"], "ticket_url": "https://own", "price": None},
                 {"source_urls": ["u3"], "ticket_url": None, "price": None}]
        links = {"u1": {"ticket_url": "https://t1", "price": "10,000원"}, "u2": {"ticket_url": "https://t2", "price": "무료"}}
        got = tl.apply_links(cands, links)
        self.assertEqual([(c["ticket_url"], c["price"]) for c in got],
                         [("https://t1", "10,000원"), ("https://own", "무료"), (None, None)])
        self.assertIsNone(cands[0]["ticket_url"])


if __name__ == "__main__":
    unittest.main()
