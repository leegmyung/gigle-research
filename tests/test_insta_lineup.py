"""인스타 라인업 공지 → 공연 날짜·공연장 (scripts/insta_lineup.py, 2026-11-29 공연장 출처 점검).

왜: 인스타 라인업 공지는 공연 날짜 대신 '글 올린 날'이 공연 날짜로 들어가 '다가오는 공연'에 하나도 안 잡혔고,
기획·행사·레이블 계정 글은 공연장 칸이 '@기획사'라 어느 공연장인지 몰랐다(본문에 태그된 공연장 계정은 팀으로 잘못 셌다).
"""
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import collect_insta as ci  # noqa: E402
import csv_schema  # noqa: E402
import insta_lineup as il  # noqa: E402
import venue_xref as vx  # noqa: E402

POSTED = date(2026, 11, 22)


class GigDateTest(unittest.TestCase):
    def test_full_dates(self):
        self.assertEqual(il.gig_date("일시: 2026년 11월 30일(월) 오후 8:00", date(2026, 11, 14)), date(2026, 11, 30))
        self.assertEqual(il.gig_date("Thursday Vibes 2026/11/26 (THU) 8pm", POSTED), date(2026, 11, 26))
        self.assertEqual(il.gig_date("2026.12.05 롤링홀", POSTED), date(2026, 12, 5))

    def test_month_day_korean(self):
        self.assertEqual(il.gig_date("• 일시: 12월 18일 금요일 오후 7시", date(2026, 11, 17)), date(2026, 12, 18))

    def test_month_day_dot_with_marker(self):
        self.assertEqual(il.gig_date("《와우성탄특급》 12.24 → 12.25 크리스마스", POSTED), date(2026, 12, 24))
        self.assertEqual(il.gig_date("12/6(토) 단독공연", POSTED), date(2026, 12, 6))

    def test_year_rolls_over(self):
        self.assertEqual(il.gig_date("1월 10일 신년 공연", date(2026, 12, 20)), date(2027, 1, 10))

    def test_no_date_or_out_of_window(self):
        self.assertIsNone(il.gig_date("오늘도 감사합니다 20:00 W24 21:00 타카피", POSTED))
        self.assertIsNone(il.gig_date("입장료 10.000원", POSTED))
        self.assertIsNone(il.gig_date("2019년 3월 2일 첫 공연을 돌아보며", POSTED))   # 너무 오래된 날짜는 공연 날짜로 안 씀
        self.assertIsNone(il.gig_date("", POSTED))

    def test_recent_past_recap_kept(self):
        self.assertEqual(il.gig_date("11월 15일 공연 와주셔서 감사", POSTED), date(2026, 11, 15))


class VenueMentionTest(unittest.TestCase):
    VENUES = frozenset({"clubff_hongdae", "rollinghall"})

    def test_single_venue_tag(self):
        self.assertEqual(il.venue_mention(["@band_a", "@clubff_hongdae"], self.VENUES), "@clubff_hongdae")

    def test_none_or_several(self):
        self.assertEqual(il.venue_mention(["@band_a"], self.VENUES), "")
        self.assertEqual(il.venue_mention(["@clubff_hongdae", "@rollinghall"], self.VENUES), "")   # 투어 글 — 어느 곳인지 모름

    def test_case_and_dot(self):
        self.assertEqual(il.venue_mention(["@RollingHall."], self.VENUES), "@rollinghall")


class ToRowsTest(unittest.TestCase):
    OG = ("12 likes, 0 comments - acct on November 22, 2026: \"Thursday Vibes @clubff_hongdae "
          "2026/11/26 (THU) 8pm 공연 이세계 @isekai_band 노이즈 @noise_band\"")
    VENUES = frozenset({"clubff_hongdae"})

    def test_promoter_post_gets_venue_and_date_and_drops_venue_as_team(self):
        rows, review = ci.to_rows("some_crew", {"og": self.OG, "url": "https://www.instagram.com/p/x/"},
                                  "2026-11-23", role="promoter_showcase", venue_handles=self.VENUES)
        self.assertIsNone(review)
        self.assertEqual({r["artist_handle"] for r in rows}, {"@isekai_band", "@noise_band"})
        self.assertTrue(all(r["venue_text"] == "@clubff_hongdae" for r in rows))
        self.assertTrue(all(r["event_date"] == "2026-11-26" for r in rows))
        self.assertTrue(all(r["published_at"] == "2026-11-22" for r in rows))

    def test_venue_account_keeps_outlet(self):
        rows, _ = ci.to_rows("rollinghall", {"og": self.OG, "url": "u"}, "2026-11-23",
                             role="venue_showcase", venue_handles=self.VENUES | {"rollinghall"})
        self.assertTrue(rows)
        self.assertTrue(all(r["venue_text"] == "" for r in rows))
        self.assertTrue(all(r["outlet"] == "@rollinghall" for r in rows))
        self.assertTrue(all(r["event_date"] == "2026-11-26" for r in rows))

    def test_magazine_pick_has_no_gig_fields(self):
        rows, _ = ci.to_rows("pushplay_mag", {"og": self.OG, "url": "u"}, "2026-11-23", role="magazine",
                             venue_handles=self.VENUES)
        self.assertTrue(rows)
        self.assertTrue(all(r["event_date"] == "" and r["venue_text"] == "" for r in rows))

    def test_only_venue_tag_is_review_item(self):
        og = "1 likes, 0 comments - acct on November 22, 2026: \"오늘 @clubff_hongdae 에서 만나요\""
        rows, review = ci.to_rows("some_crew", {"og": og, "url": "u"}, "2026-11-23", role="promoter_showcase",
                                  venue_handles=self.VENUES)
        self.assertEqual(rows, [])
        self.assertIsNotNone(review)

    def test_default_without_venue_handles_still_works(self):
        rows, _ = ci.to_rows("some_crew", {"og": self.OG, "url": "u"}, "2026-11-23", role="promoter_showcase")
        self.assertEqual(len(rows), 3)


class BackfillTest(unittest.TestCase):
    def _row(self, handle, title="2026/11/26 (THU) @clubff_hongdae", outlet="@some_crew", url="u1"):
        return {"outlet": outlet, "published_at": "2026-11-22", "title": title, "url": url,
                "artist_text": handle.lstrip("@"), "artist_handle": handle, "pick_label": "venue_lineup"}

    def test_backfill_fills_and_drops(self):
        rows = [self._row("@band_a"), self._row("@clubff_hongdae"),
                {**self._row("@band_b", url="u2"), "pick_label": ""}]          # 평론 픽 줄은 그대로
        out = il.backfill_rows(rows, frozenset({"clubff_hongdae"}))
        self.assertEqual([r["artist_handle"] for r in out], ["@band_a", "@band_b"])
        self.assertEqual(out[0]["venue_text"], "@clubff_hongdae")
        self.assertEqual(out[0]["event_date"], "2026-11-26")
        self.assertEqual((out[1]["venue_text"], out[1]["event_date"]), ("", ""))

    def test_backfill_does_not_mutate_input(self):
        rows = [self._row("@band_a")]
        il.backfill_rows(rows, frozenset({"clubff_hongdae"}))
        self.assertNotIn("venue_text", rows[0])

    def test_backfill_is_idempotent(self):
        rows = [self._row("@band_a")]
        once = il.backfill_rows(rows, frozenset({"clubff_hongdae"}))
        self.assertEqual(il.backfill_rows(once, frozenset({"clubff_hongdae"})), once)


class SchemaAndViewTest(unittest.TestCase):
    def test_schema_has_optional_columns(self):
        fields = {f.name: f for f in csv_schema.TABLES["raw_press"]["fields"]}
        self.assertIn("event_date", fields)
        self.assertIn("venue_text", fields)
        self.assertFalse(fields["event_date"].required)

    def test_view_prefers_event_date_and_venue_text(self):
        sql = (Path(__file__).resolve().parent.parent / "sql" / "kr" / "00_core_views.sql").read_text(encoding="utf-8")
        self.assertIn("p.event_date", sql)
        self.assertIn("p.venue_text", sql)

    def test_venue_xref_counts_venue_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "raw_press_2026-11-29_instagram.csv"
            with open(p, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["outlet", "pick_label", "venue_text"])
                w.writeheader()
                w.writerow({"outlet": "@crew", "pick_label": "venue_lineup", "venue_text": "@clubff_hongdae"})
                w.writerow({"outlet": "@rollinghall", "pick_label": "venue_lineup", "venue_text": ""})
            counts = vx.collect_counts(Path(tmp))
        self.assertEqual(counts["@clubff_hongdae"], 1)
        self.assertEqual(counts["@rollinghall"], 1)
        self.assertNotIn("@crew", counts)


if __name__ == "__main__":
    unittest.main()
