"""표본 검사 미리 보기 (scripts/sample_precheck.py) — 사람이 누르기 전에 다른 출처와 견줘 일치·불일치를 붙인다."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sample_precheck as sp  # noqa: E402


def row(item, team="a", detail="", url=""):
    return {"reason": f"sample_{item}@2026-11", "team_key": team, "detail": detail, "evidence_url": url, "item": item}


class DebutTest(unittest.TestCase):
    def ctx(self, years):
        return sp.Context(teams={"a": {"first_release": "2021-03-05"}}, other_years={"a": years})

    def test_same_year_elsewhere_agrees(self):
        v, note = sp.precheck(row("debut"), self.ctx({"iTunes": "2021", "벅스": "2021"}))
        self.assertEqual(v, "agree")
        self.assertIn("iTunes 2021", note)

    def test_other_year_disagrees_and_says_which(self):
        v, note = sp.precheck(row("debut"), self.ctx({"iTunes": "2021", "벅스": "2018"}))
        self.assertEqual(v, "disagree")
        self.assertIn("벅스 2018", note)

    def test_no_other_source_is_unknown(self):
        self.assertEqual(sp.precheck(row("debut"), self.ctx({}))[0], "")


class GenreTest(unittest.TestCase):
    def ctx(self, votes, genre="록·밴드"):
        return sp.Context(teams={"a": {"primary_genre": genre}}, genre_votes={"a": votes})

    def test_two_sources_saying_the_same_agree(self):
        self.assertEqual(sp.precheck(row("genre"), self.ctx({"멜론": "록·밴드", "벅스": "록·밴드"}))[0], "agree")

    def test_one_source_alone_is_not_a_second_opinion(self):
        self.assertEqual(sp.precheck(row("genre"), self.ctx({"멜론": "록·밴드"}))[0], "")

    def test_a_different_genre_elsewhere_disagrees(self):
        v, note = sp.precheck(row("genre"), self.ctx({"멜론": "록·밴드", "벅스": "포크·싱어송라이터"}))
        self.assertEqual(v, "disagree")
        self.assertIn("벅스 포크·싱어송라이터", note)


class LinkTest(unittest.TestCase):
    def test_instagram_same_handle_on_another_site_agrees_other_handle_disagrees(self):
        ctx = sp.Context(other_instagram={"a": {"a_band"}, "b": {"other"}})
        ok = row("link", "a", "인스타그램 연결이 이 팀 것이 맞나요? — https://www.instagram.com/A_Band/", "https://www.instagram.com/A_Band/")
        bad = row("link", "b", "인스타그램 연결이 이 팀 것이 맞나요? — https://www.instagram.com/b_band/", "https://www.instagram.com/b_band/")
        none = row("link", "c", "인스타그램 연결이 이 팀 것이 맞나요? — https://www.instagram.com/c/", "https://www.instagram.com/c/")
        self.assertEqual(sp.precheck(ok, ctx)[0], "agree")
        v, note = sp.precheck(bad, ctx)
        self.assertEqual(v, "disagree")
        self.assertIn("@other", note)
        self.assertEqual(sp.precheck(none, ctx)[0], "")

    def test_platform_links_follow_recorded_confidence(self):
        ctx = sp.Context(link_confidence={("a", "melon"): "high", ("b", "melon"): "mid"})
        hi = row("link", "a", "멜론 연결이 이 팀 것이 맞나요? — https://www.melon.com/artist/detail.htm?artistId=1", "https://www.melon.com/artist/detail.htm?artistId=1")
        mid = row("link", "b", "멜론 연결이 이 팀 것이 맞나요? — https://www.melon.com/artist/detail.htm?artistId=2", "https://www.melon.com/artist/detail.htm?artistId=2")
        self.assertEqual(sp.precheck(hi, ctx)[0], "agree")
        v, note = sp.precheck(mid, ctx)
        self.assertEqual(v, "")                                   # 동명이 여럿 — 기계는 판단하지 않는다
        self.assertIn("같은 이름", note)


class GigOutcomeTest(unittest.TestCase):
    def test_gig_seen_in_a_second_source_agrees(self):
        ctx = sp.Context(gig_sources={("a", "2024-02-25"): {"indistreet", "indiego"}, ("b", "2024-02-25"): {"indistreet"}})
        d = "2024-02-25 'Club Victim' 공연에 출연했나요? (출처 indistreet)"
        v, note = sp.precheck(row("lineup", "a", d), ctx)
        self.assertEqual(v, "agree")
        self.assertIn("indiego", note)
        self.assertEqual(sp.precheck(row("lineup", "b", d), ctx)[0], "")

    def test_outcome_with_two_evidence_links_agrees(self):
        ctx = sp.Context(outcome_evidence={("a", "2024-06-03"): 2, ("b", "2024-06-03"): 1})
        d = "2024-06-03 뮤즈온 최종 — '선정'이 맞나요?"
        self.assertEqual(sp.precheck(row("outcome", "a", d), ctx)[0], "agree")
        self.assertEqual(sp.precheck(row("outcome", "b", d), ctx)[0], "")


class AnnotateTest(unittest.TestCase):
    def test_adds_optional_columns_and_counts(self):
        ctx = sp.Context(teams={"a": {"first_release": "2021-03-05"}}, other_years={"a": {"iTunes": "2021"}})
        rows = [row("debut"), row("debut", "z")]
        out = sp.annotate(rows, ctx)
        self.assertEqual([r["machine"] for r in out], ["agree", ""])
        self.assertTrue(out[0]["machine_note"])
        self.assertNotIn("machine", rows[0])
        self.assertEqual(sp.summary(out), {"debut": {"agree": 1, "disagree": 0, "unknown": 1}})


if __name__ == "__main__":
    unittest.main()
