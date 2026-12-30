"""VISLA 파티·클럽 이벤트 글 수집기 변환 로직 테스트 — 인터넷 없이 가상 글로."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_visla_parties as vp  # noqa: E402
import event_schema as es  # noqa: E402

AT = "2026-12-30T21:00:00+09:00"
CONTENT = """<p>VISLA가 압구정 빌딩을 점거한다. 연말 파티로, DJ 셋을 선보인다.</p>
<p>공연 정보<br>일시 │<br> 2026년 12월 26일(토) 21:00-05:00<br>장소 │<br> VERTAK DOSAN 베르탁 도산 (서울 강남구 언주로170길 12)<br>
입장료 │<br> 일반 예매 39,000원 / 현장 55,000원</p><p><a href="https://moss.events/e/abc">예매하기</a>
<a href="https://www.instagram.com/visla">인스타</a></p>"""


def post(**kw):
    base = {"id": 357710, "date": "2026-12-18T10:00:00", "link": "https://visla.kr/article/music/357710/",
            "title": {"rendered": "2026년을 마무리하는 연말 파티, VISLA BUILDING"}, "content": {"rendered": CONTENT}}
    base.update(kw)
    return base


class InfoTest(unittest.TestCase):
    def test_labels(self):
        info = vp.parse_info(vp.plain_text(CONTENT), 2026)
        self.assertEqual(info["date"], "2026-12-26")
        self.assertEqual(info["start_time"], "21:00")
        self.assertEqual(info["venue"], "VERTAK DOSAN 베르탁 도산 (서울 강남구 언주로170길 12)")
        self.assertIn("39,000원", info["price_text"])

    def test_same_line_labels_and_dot_date(self):
        info = vp.parse_info("Date: 2027.01.09 (금) 22:00\nVenue: 서울 이태원 Cakeshop\nTicket: ₩30,000", 2026)
        self.assertEqual((info["date"], info["start_time"], info["venue"]), ("2027-01-09", "22:00", "서울 이태원 Cakeshop"))

    def test_month_day_without_year_uses_post_year(self):
        self.assertEqual(vp.parse_info("일시: 1월 3일 20시\n장소: 클럽 A", 2027)["date"], "2027-01-03")

    def test_missing_venue(self):
        self.assertIsNone(vp.parse_info("일시: 2026년 1월 3일", 2026)["venue"])


class ToEventTest(unittest.TestCase):
    def setUp(self):
        self.m = es.VenueMatcher({})

    def test_party_post(self):
        e = vp.to_event(post(), self.m, AT)
        self.assertEqual(e["source"], "visla")
        self.assertEqual(e["source_id"], "357710")
        self.assertEqual(e["kind"], "파티")
        self.assertEqual(e["title"], "VISLA BUILDING")                     # 제목 쉼표 뒤가 이벤트 이름
        self.assertEqual(e["date"], "2026-12-26")
        self.assertEqual(e["venue_name"], "VERTAK DOSAN 베르탁 도산")      # 괄호 주소는 뗌
        self.assertEqual(e["price"], "39,000원 / 55,000원")
        self.assertEqual(e["ticket_url"], "https://moss.events/e/abc")
        self.assertEqual(e["source_urls"], ["https://visla.kr/article/music/357710/"])
        self.assertEqual(e["lineup"], [])

    def test_post_without_date_or_venue_skipped(self):
        self.assertIsNone(vp.to_event(post(content={"rendered": "<p>DJ 인터뷰. 파티 이야기</p>"}), self.m, AT))

    def test_review_of_past_event_long_before_post_skipped(self):
        c = CONTENT.replace("2026년 12월 26일", "2024년 3월 1일")
        self.assertIsNone(vp.to_event(post(content={"rendered": c}), self.m, AT))

    def test_exhibition_skipped(self):
        c = "<p>일시 │ 2026년 12월 20일<br>장소 │ 국립아시아문화전당</p>"
        self.assertIsNone(vp.to_event(post(title={"rendered": "한국 최초의 전시"}, content={"rendered": c}), self.m, AT))

    def test_html_entities_unescaped_in_title(self):
        e = vp.to_event(post(title={"rendered": "Cakeshop &#038; Friends"}), self.m, AT)
        self.assertEqual(e["title"], "Cakeshop & Friends")


if __name__ == "__main__":
    unittest.main()
