"""모스(moss.events) 수집기 변환 로직 테스트 — 인터넷 없이 가상 페이지로."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_moss as cm  # noqa: E402
import event_schema as es  # noqa: E402

AT = "2026-12-30T21:00:00+09:00"


def moss_event(**kw):
    base = {"id": "11111111-2222-3333-4444-555555555555", "created_by_user_id": "u", "title": "땅따먹기 : 901 Night Dj set",
            "description": "$30", "event_url": "https://www.instagram.com/p/AAA/", "schedule_type": "single_day",
            "date_mode": "single", "start_on": "2026-12-31", "end_on": None, "start_time": "19:30:00",
            "event_lineup_entries": [{"position": 2, "name": "Sadnipplesyndrome"}, {"position": 1, "name": "Easybusybreezy"}],
            "event_venue_entries": [{"position": 1, "name": "베지스"}]}
    base.update(kw)
    return base


def page(event, desc="입장 15,000원\n예매 https://moss.events/e/11111111-2222-3333-4444-555555555555/tickets"):
    """Next.js 화면처럼 self.__next_f.push 조각에 나눠 넣는다 (설명은 '30:T<길이>,' 줄)."""
    body = f'13:["$","$L16",null,{{"event":{json.dumps(event, ensure_ascii=False, separators=(",", ":"))}}}]\n'
    n = len(desc.encode("utf-8"))
    text = body + f"30:T{n:x}," + desc + '31:["x"]\n'
    half = len(text) // 2
    pushes = "".join(f"<script>self.__next_f.push([1,{json.dumps(p, ensure_ascii=False)}])</script>"
                     for p in (text[:half], text[half:]))
    return f'<html><head></head><body><a href="/e/{event["id"]}">x</a>{pushes}</body></html>'


class ParseTest(unittest.TestCase):
    def test_stream_events_and_description(self):
        html = page(moss_event())
        stream = cm.rsc_stream(html)
        events = cm.stream_events(stream)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["title"], "땅따먹기 : 901 Night Dj set")
        self.assertIn("15,000원", cm.resolve_text(stream, events[0]["description"]))

    def test_event_links(self):
        self.assertEqual(cm.event_links(page(moss_event())), ["11111111-2222-3333-4444-555555555555"])

    def test_plain_description_kept(self):
        self.assertEqual(cm.resolve_text("", "그냥 설명"), "그냥 설명")
        self.assertEqual(cm.resolve_text("", None), "")


class ToEventTest(unittest.TestCase):
    def setUp(self):
        self.m = es.VenueMatcher({"인피니티클럽": "인피니티클럽"})

    def test_party_event(self):
        e = cm.to_event(moss_event(), "입장 15,000원 예매 https://tixx.example/abc", self.m, lambda n: n.lower(), AT)
        self.assertEqual(e["source"], "moss")
        self.assertEqual(e["kind"], "파티")
        self.assertEqual(e["date"], "2026-12-31")
        self.assertEqual(e["start_time"], "19:30")
        self.assertEqual(e["venue_name"], "베지스")
        self.assertFalse(e["venue_known"])
        self.assertEqual(e["lineup"], ["easybusybreezy", "sadnipplesyndrome"])     # position 순서
        self.assertEqual(e["price"], "15,000원")
        self.assertEqual(e["ticket_url"], "https://tixx.example/abc")
        self.assertEqual(e["source_urls"][0], "https://moss.events/e/11111111-2222-3333-4444-555555555555")
        self.assertIn("https://www.instagram.com/p/AAA/", e["source_urls"])
        self.assertEqual(e["first_seen"], AT)

    def test_known_venue_and_live_gig(self):
        e = cm.to_event(moss_event(title="초차원급 컴팩트디스크 2 발매공연", event_venue_entries=[{"position": 1, "name": "인피니티 클럽"}]),
                        "", self.m, str, AT)
        self.assertEqual(e["kind"], "공연")
        self.assertEqual(e["venue_key"], "인피니티클럽")
        self.assertTrue(e["venue_known"])
        self.assertIsNone(e["price"])
        self.assertIsNone(e["ticket_url"])

    def test_korean_venue_name_from_moss_used_for_matching(self):
        m = es.VenueMatcher({"KT&G 상상마당 홍대 라이브홀": "KT&G 상상마당 홍대 라이브홀"})
        entry = {"position": 1, "name": "KT&G상상마당 라이브홀", "venueNameEn": "KT&G Sangsangmadang Hongdae Live Hall",
                 "venueNameKo": "KT&G 상상마당 홍대 라이브홀"}
        e = cm.to_event(moss_event(event_venue_entries=[entry]), "", m, str, AT)
        self.assertEqual((e["venue_key"], e["venue_known"]), ("KT&G 상상마당 홍대 라이브홀", True))
        self.assertEqual(e["venue_name"], "KT&G상상마당 라이브홀")

    def test_exhibition_dropped(self):
        self.assertIsNone(cm.to_event(moss_event(title="박노완 개인전", event_lineup_entries=[]), "", self.m, str, AT))

    def test_long_range_without_lineup_dropped(self):
        ev = moss_event(title="겨울 시즌", date_mode="range", start_on="2026-12-11", end_on="2027-03-28", event_lineup_entries=[])
        self.assertIsNone(cm.to_event(ev, "", self.m, str, AT))

    def test_no_date_dropped(self):
        self.assertIsNone(cm.to_event(moss_event(start_on=None), "", self.m, str, AT))

    def test_ticket_link_ignores_instagram(self):
        self.assertIsNone(cm.ticket_link("인스타 https://www.instagram.com/p/x 참고"))
        self.assertEqual(cm.ticket_link("예매: https://forms.gle/abc)"), "https://forms.gle/abc")


class NewVenueTest(unittest.TestCase):
    def test_unknown_venues_counted(self):
        events = [{"venue_name": "베지스", "venue_known": False, "source_urls": ["u1"]},
                  {"venue_name": "베지스", "venue_known": False, "source_urls": ["u2"]},
                  {"venue_name": "인피니티클럽", "venue_known": True, "source_urls": ["u3"]}]
        out = cm.new_venue_candidates(events, {"베지스": {"count": 1, "first_seen": "2026-12-01", "examples": ["u0"]}}, "2026-12-30")
        self.assertEqual(out["베지스"]["count"], 3)
        self.assertEqual(out["베지스"]["first_seen"], "2026-12-01")
        self.assertNotIn("인피니티클럽", out)


if __name__ == "__main__":
    unittest.main()
