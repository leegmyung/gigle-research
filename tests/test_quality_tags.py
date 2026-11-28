"""확인 날짜 꼬리표 (scripts/quality_tags.py) — 값마다 출처·확인 날짜·확신도를 한 표로."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import quality_tags as qt  # noqa: E402


def team(key, debut="", genre="", conf="", check="first_seen"):
    return {"team_key": key, "first_release": debut, "primary_genre": genre, "genre_confidence": conf,
            "newcomer_check": check}


def find(tags, key, field):
    hit = [t for t in tags if t["key"] == key and t["field"] == field]
    return hit[0] if hit else None


class LatestProfileTest(unittest.TestCase):
    def test_keeps_latest_collection_per_team_and_source(self):
        rows = [
            {"collected_at": "2026-11-26T22:00:00+09:00", "source": "melon", "artist_key": "가", "debut_date": "2021.03",
             "first_release_date": "", "genre": ""},
            {"collected_at": "2026-11-28T01:00:00+09:00", "source": "melon", "artist_key": "가", "debut_date": "",
             "first_release_date": "", "genre": "록/메탈"},
            {"collected_at": "2026-11-27T01:00:00+09:00", "source": "instagram", "artist_key": "x",
             "artist_source_id": "ga_band", "genre": ""},
        ]
        prof = qt.latest_profiles(rows)
        self.assertEqual(prof[("가", "melon")]["checked"], "2026-11-28")
        self.assertTrue(prof[("가", "melon")]["has_debut"])      # 어느 날이든 날짜를 준 적이 있으면
        self.assertTrue(prof[("가", "melon")]["has_genre"])
        self.assertEqual(prof[("@ga_band", "instagram")]["checked"], "2026-11-27")   # 인스타는 계정 이름으로도 찾게


class TeamTagsTest(unittest.TestCase):
    def setUp(self):
        self.src = qt.Sources(
            as_of="2026-11-28",
            debut_overrides={"나": {"debut": "2016-07-02", "checked": "2026-11-27"}},
            genre_overrides={"나": {"genre": "metal", "checked": "2026-11-27"}},
            profiles={("가", "melon"): {"checked": "2026-11-28", "has_debut": True, "has_genre": True},
                      ("@ga_band", "instagram"): {"checked": "2026-11-20", "has_debut": False, "has_genre": False}},
            itunes={"가": {"checked": "2026-11-25", "first_year": "2021", "confidence": "year"}},
            musicbrainz={}, yt_teams={"가": {"checked": "2026-11-26", "source": "indistreet"}},
            image_state={"가": {"url": "u", "source": "spotify", "checked": "2026-11-21"}},
            ig_confidence={("가", "ga_band"): "mid"},
            sns_ig={("라", "ra_band"): ("indiego", "2026-11-22")},
        )

    def test_instagram_link_falls_back_to_listing_site_check(self):
        links = [{"team_key": "라", "platform": "instagram", "url": "https://www.instagram.com/Ra_Band/"}]
        t = find(qt.team_tags(["라"], {"라": team("라")}, links, [], [], self.src), "라", "link:instagram")
        self.assertEqual((t["source"], t["checked_at"]), ("indiego", "2026-11-22"))

    def test_debut_from_profile_uses_latest_source_date(self):
        tags = qt.team_tags(["가"], {"가": team("가", debut="2021-03-01", check="verified")}, [], [], [], self.src)
        t = find(tags, "가", "debut")
        self.assertEqual((t["checked_at"], t["confidence"]), ("2026-11-28", "verified"))
        self.assertEqual(t["source"], "melon+itunes")

    def test_manual_override_wins_and_is_high_confidence(self):
        tags = qt.team_tags(["나"], {"나": team("나", debut="2016-07-02", genre="메탈", conf="profile")}, [], [], [], self.src)
        self.assertEqual(find(tags, "나", "debut")["source"], "manual:debut_overrides")
        self.assertEqual(find(tags, "나", "debut")["confidence"], "high")
        self.assertEqual(find(tags, "나", "genre")["checked_at"], "2026-11-27")

    def test_empty_value_gets_no_tag_and_unknown_source_gets_blank_date(self):
        tags = qt.team_tags(["다"], {"다": team("다", debut="2020-01-01")}, [], [], [], self.src)
        self.assertEqual(find(tags, "다", "debut")["checked_at"], "")     # 값은 있는데 어디서 확인했는지 모름 → 빈칸
        self.assertIsNone(find(tags, "다", "genre"))                       # 값이 없으면 꼬리표도 없음

    def test_guessed_genre_is_dated_as_of_with_its_confidence(self):
        tags = qt.team_tags(["다"], {"다": team("다", genre="록", conf="inferred")}, [], [], [], self.src)
        t = find(tags, "다", "genre")
        self.assertEqual((t["source"], t["checked_at"], t["confidence"]), ("derived", "2026-11-28", "inferred"))

    def test_links_photo_player(self):
        links = [{"team_key": "가", "platform": "melon", "url": "https://www.melon.com/artist/detail.htm?artistId=1"},
                 {"team_key": "가", "platform": "youtube", "url": "https://www.youtube.com/channel/UC1"},
                 {"team_key": "가", "platform": "instagram", "url": "https://www.instagram.com/ga_band/"}]
        images = [{"team_key": "가", "source": "spotify"}]
        players = [{"team_key": "가", "kind": "itunes", "source": "itunes"}]
        tags = qt.team_tags(["가"], {"가": team("가")}, links, images, players, self.src)
        self.assertEqual(find(tags, "가", "link:melon")["checked_at"], "2026-11-28")
        self.assertEqual(find(tags, "가", "link:youtube")["source"], "indistreet")
        ig = find(tags, "가", "link:instagram")
        self.assertEqual((ig["checked_at"], ig["confidence"]), ("2026-11-20", "mid"))
        self.assertEqual(find(tags, "가", "photo")["checked_at"], "2026-11-21")
        self.assertEqual(find(tags, "가", "player")["checked_at"], "2026-11-25")


class VenueOutcomeTagsTest(unittest.TestCase):
    def test_venue_tags(self):
        master = [{"name": "클럽A", "lat": 37.5, "lon": 126.9, "geo_checked": "2026-11-27", "geo_confidence": "high",
                   "geo_method": "address", "capacity": None, "checked": "2026-11-27"}]
        cap = {"클럽A": {"capacity": 120, "checked": "2026-11-26", "confidence": "low"}, "클럽B": {"capacity": None}}
        tags = qt.venue_tags(["클럽A", "클럽B"], {"클럽A": 0}, master, cap)
        c = find(tags, "클럽A", "venue_coords")
        self.assertEqual((c["source"], c["checked_at"], c["confidence"]), ("address", "2026-11-27", "high"))
        self.assertEqual(find(tags, "클럽A", "venue_size")["checked_at"], "2026-11-26")
        self.assertIsNone(find(tags, "클럽B", "venue_size"))

    def test_venue_type_tag(self):
        """공연장 종류도 출처·확인 날짜·확신도 (2026-11-29, venue_profiles.type_tags 와 같은 규칙)."""
        master = [{"name": "클럽A", "type": "live_club", "type_checked": "2026-11-29", "type_confidence": "high",
                   "type_basis": "수동: 공식 인스타 소개 'X LIVEHOUSE' (https://www.instagram.com/x/, 2026-11-29 확인)"},
                  {"name": "클럽C", "type": "", "type_basis": ""}]
        tags = qt.venue_tags(["클럽A", "클럽C"], {"클럽A": 0, "클럽C": 1}, master, {})
        t = find(tags, "클럽A", "venue_type")
        self.assertEqual((t["source"], t["checked_at"], t["confidence"]), ("manual", "2026-11-29", "high"))
        self.assertIsNone(find(tags, "클럽C", "venue_type"))    # 종류 미정이면 꼬리표 없음

    def test_outcome_tags_match_raw_rows_by_team_and_date(self):
        outcomes = [{"team_key": "가", "program": "cj_tuneup", "announced_date": "2025-06-26", "grade": "A"},
                    {"team_key": "나", "program": "gmf", "announced_date": "2025-10-18", "grade": "B"}]
        raw = {("가", "2025-06-26"): {"checked": "2026-11-26", "source": "manual"}}
        tags = qt.outcome_tags(outcomes, raw)
        a = find(tags, "가|cj_tuneup|2025-06-26", "outcome")
        self.assertEqual((a["source"], a["checked_at"], a["confidence"]), ("raw_outcome:manual", "2026-11-26", "A"))
        self.assertEqual(find(tags, "나|gmf|2025-10-18", "outcome")["checked_at"], "")   # 원본 줄을 못 찾으면 빈칸


class CoverageTest(unittest.TestCase):
    def test_coverage_counts_dated_share_per_field(self):
        tags = [{"entity": "team", "key": "가", "field": "debut", "source": "melon", "checked_at": "2026-11-28", "confidence": ""},
                {"entity": "team", "key": "나", "field": "debut", "source": "", "checked_at": "", "confidence": ""},
                {"entity": "team", "key": "가", "field": "link:melon", "source": "melon", "checked_at": "2026-11-28", "confidence": "x"}]
        cov = {r["field"]: r for r in qt.coverage(tags)}
        self.assertEqual((cov["debut"]["total"], cov["debut"]["dated"], cov["debut"]["sourced"]), (2, 1, 1))
        self.assertEqual(cov["link"]["with_confidence"], 1)     # link:* 는 한 줄로 묶음


if __name__ == "__main__":
    unittest.main()
