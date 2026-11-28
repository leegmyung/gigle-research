"""검증 대기(pending) 출처 성적표 한 장 (scripts/pending_scorecard.py, 2026-11-29)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import pending_scorecard as ps  # noqa: E402


def row(src, teams=100, hits=3, lift=2.0, seen=5, first=3, only=1, lead=12.0, role="pending"):
    return {"src": src, "role": role, "since_date": "2024-11-28", "signal_rows": 500, "teams": teams, "hits": hits,
            "rate": round(100 * hits / teams, 2) if teams else None, "lift": lift, "base_rate": 1.0,
            "winners_seen": seen, "first_to_see": first, "only_source": only, "median_lead_months": lead}


class SplitSqlTest(unittest.TestCase):
    def test_kopis_split_by_gig_scale(self):
        sql = ps.split_kopis_sql(ps.read_scorecard_sql())
        self.assertIn("'공연:kopis(' || CASE program WHEN 'small' THEN '소형' WHEN 'big' THEN '대형' ELSE '크기 모름' END", sql)
        self.assertNotIn(ps.SRC_EXPR + " AS src", sql)

    def test_missing_anchor_raises(self):
        with self.assertRaises(ValueError):
            ps.split_kopis_sql("SELECT 1")


class PickTest(unittest.TestCase):
    def test_keeps_listed_pending_sources_in_order_and_kopis_parts(self):
        rows = [row("공연:indistreet", role="discovery"), row("공연:kopis"), row("발매:bugs"), row("큐레이션:trackzero")]
        split = [row("공연:kopis(소형)"), row("공연:kopis(대형)"), row("공연:indistreet", role="discovery")]
        got = [r["src"] for r in ps.pick(rows, split)]
        self.assertEqual(got[:3], ["공연:kopis", "공연:kopis(소형)", "공연:kopis(대형)"])
        self.assertNotIn("공연:kopis(크기 모름)", got)                     # KOPIS 나눈 줄은 있을 때만
        self.assertLess(got.index("공연:kopis(대형)"), got.index("발매:bugs"))
        self.assertIn("큐레이션:trackzero", got)
        self.assertNotIn("공연:indistreet", got)

    def test_sources_without_rows_are_listed_as_no_data(self):
        got = {r["src"]: r for r in ps.pick([row("공연:kopis")], [])}
        self.assertEqual(got["발매:muzeplatform"]["teams"], 0)


class VerdictTest(unittest.TestCase):
    def test_promote_hold_and_small_sample(self):
        self.assertEqual(ps.verdict(row("a", lift=2.0, first=3))[0], "promote")
        self.assertEqual(ps.verdict(row("a", lift=0.6, first=0, only=0))[0], "context")
        self.assertEqual(ps.verdict(row("a", teams=10))[0], "small")
        self.assertEqual(ps.verdict(row("a", lift=1.2, first=1))[0], "hold")


class RenderTest(unittest.TestCase):
    def test_render_has_table_and_suggestions(self):
        rows = ps.pick([row("공연:kopis"), row("발매:bugs", lift=0.5, first=0, only=0)], [row("공연:kopis(소형)")])
        md = ps.render(rows, ["2025-01-01", "2025-07-01", "2026-01-01"], "2024-07-01", "2026-11-29")
        self.assertIn("| 공연:kopis(소형) |", md)
        self.assertIn("승격", md)
        self.assertIn("제안만", md)


if __name__ == "__main__":
    unittest.main()
