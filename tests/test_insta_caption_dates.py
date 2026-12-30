"""날짜 없는 공연장 인스타 라인업 글 보강(insta_caption_dates) 테스트 — 대상 고르기, 캡션 날짜, 상태, 빈칸 채우기."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import insta_caption_dates as icd  # noqa: E402

TODAY = "2026-12-30"


def row(url, published="2026-11-20", event_date="", label="venue_lineup"):
    return {"url": url, "published_at": published, "event_date": event_date, "pick_label": label, "artist_text": "x"}


OG = ('120 likes, 3 comments - club_ff on November 20, 2026: "🎸 12월 5일(토) 7PM\n'
      'LIVE: @band_a @band_b\n티켓 20,000원"')


class TargetsTest(unittest.TestCase):
    def test_newest_unique_undated_unchecked(self):
        rows = [row("u1", "2026-11-01"), row("u1", "2026-11-01"), row("u2", "2026-12-01"),
                row("u3", event_date="2026-12-05"), row("u4", label="review"), row("u5", "2026-10-01")]
        state = {"u5": {"event_date": "", "checked": "2026-12-29"}}
        self.assertEqual(icd.targets(rows, state, limit=10), [("u2", "2026-12-01"), ("u1", "2026-11-01")])

    def test_limit_and_retry_missing_until_max_tries(self):
        rows = [row("u1"), row("u2"), row("u3")]
        state = {"u1": {"missing": icd.MAX_TRIES}, "u2": {"missing": 1}}
        self.assertEqual([u for u, _ in icd.targets(rows, state, limit=5)], ["u2", "u3"])
        self.assertEqual(len(icd.targets(rows, {}, limit=2)), 2)


class ResultTest(unittest.TestCase):
    def test_caption_date_found(self):
        state = icd.apply_result({}, "u1", "2026-11-20", OG, TODAY)
        self.assertEqual(state["u1"], {"event_date": "2026-12-05", "checked": TODAY})

    def test_caption_without_date_recorded_empty(self):
        og = 'club_ff on November 20, 2026: "이번 주도 고마웠어요"'
        self.assertEqual(icd.apply_result({}, "u1", "2026-11-20", og, TODAY)["u1"]["event_date"], "")

    def test_empty_og_counts_missing(self):
        s = icd.apply_result({}, "u1", "2026-11-20", "", TODAY)
        s = icd.apply_result(s, "u1", "2026-11-20", "", TODAY)
        self.assertEqual(s["u1"]["missing"], 2)
        self.assertNotIn("event_date", s["u1"])

    def test_input_state_not_mutated(self):
        before = {"u0": {"event_date": "", "checked": "x"}}
        icd.apply_result(before, "u1", "2026-11-20", OG, TODAY)
        self.assertEqual(list(before), ["u0"])


class FillTest(unittest.TestCase):
    def test_fills_only_blank_venue_lineup(self):
        rows = [row("u1"), row("u2", event_date="2026-12-24"), row("u1", label="review")]
        out = icd.fill_dates(rows, {"u1": {"event_date": "2026-12-05"}, "u2": {"event_date": "2027-01-01"}})
        self.assertEqual([r["event_date"] for r in out], ["2026-12-05", "2026-12-24", ""])
        self.assertEqual(rows[0]["event_date"], "")                  # 원래 행은 그대로


class ScriptTest(unittest.TestCase):
    def test_js_reads_og_for_each_url(self):
        js = icd.batch_js(["https://www.instagram.com/club_ff/p/AAA/"])
        self.assertIn("og:description", js)
        self.assertIn('"https://www.instagram.com/club_ff/p/AAA/"', js)
        self.assertIn("RESULT ", js)

    def test_only_instagram_urls(self):
        with self.assertRaises(ValueError):
            icd.batch_js(["https://evil.example/x"])


if __name__ == "__main__":
    unittest.main()
