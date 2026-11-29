"""공연장 대표 장르 (scripts/venue_genres.py, 2026-11-29 사용자 피드백 '공연장마다 장르도 설정').

규칙: 그 공연장에 최근 2년(기준일까지) 선 팀 중 장르가 확인된 팀(멜론 프로필·기사 = profile·press)만 세어
가장 많은 장르 1개 + 25% 넘는 두 번째 장르. 확인된 팀이 5팀 안 되면 정하지 않는다.
사람이 config/venues_kr.json genre_manual 에 적으면 그것이 이긴다.
"""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import venue_genres as vg  # noqa: E402
import venue_profiles as vp  # noqa: E402

AS_OF = date(2026, 11, 29)


def gigs(venue, team_genres, d=date(2026, 6, 1)):
    return [(t, d, venue) for t in team_genres]


class ConfirmedGenreTest(unittest.TestCase):
    def test_only_profile_and_press(self):
        rows = [{"team_key": "a", "primary_genre": "록·밴드", "genre_confidence": "profile"},
                {"team_key": "b", "primary_genre": "힙합", "genre_confidence": "press"},
                {"team_key": "c", "primary_genre": "재즈", "genre_confidence": "inferred"},
                {"team_key": "d", "primary_genre": "", "genre_confidence": "profile"}]
        self.assertEqual(vg.confirmed_genres(rows), {"a": "록·밴드", "b": "힙합"})


class VenueGenreTest(unittest.TestCase):
    def test_top_and_second_genre(self):
        tg = {f"r{i}": "록·밴드" for i in range(6)} | {f"f{i}": "포크·싱어송라이터" for i in range(3)} | {"h": "힙합"}
        out = vg.venue_genres(gigs("롤링홀", tg), tg, AS_OF)
        self.assertEqual(out["롤링홀"]["genres"], ["록·밴드", "포크·싱어송라이터"])
        self.assertIn("10팀", out["롤링홀"]["genre_basis"])
        self.assertIn("록·밴드 60%", out["롤링홀"]["genre_basis"])

    def test_second_needs_25_percent(self):
        tg = {f"r{i}": "록·밴드" for i in range(8)} | {"f": "포크·싱어송라이터", "h": "힙합"}
        self.assertEqual(vg.venue_genres(gigs("A", tg), tg, AS_OF)["A"]["genres"], ["록·밴드"])

    def test_too_few_confirmed_teams(self):
        tg = {"a": "재즈", "b": "재즈"}
        out = vg.venue_genres(gigs("작은곳", list(tg) + ["x", "y", "z"]), tg, AS_OF)
        self.assertEqual(out["작은곳"]["genres"], [])
        self.assertIn("2팀", out["작은곳"]["genre_basis"])

    def test_window_two_years_and_no_future(self):
        tg = {f"j{i}": "재즈" for i in range(5)} | {f"r{i}": "록·밴드" for i in range(9)}
        rows = gigs("B", [f"j{i}" for i in range(5)]) + gigs("B", [f"r{i}" for i in range(6)], date(2023, 1, 1)) \
            + gigs("B", ["r6", "r7", "r8"], date(2027, 1, 1))
        self.assertEqual(vg.venue_genres(rows, tg, AS_OF)["B"]["genres"], ["재즈"])

    def test_same_team_counted_once(self):
        tg = {f"r{i}": "록·밴드" for i in range(4)} | {"j": "재즈"}
        rows = gigs("C", list(tg)) + [("j", date(2026, 7, d), "C") for d in range(1, 20)]
        self.assertEqual(vg.venue_genres(rows, tg, AS_OF)["C"]["genres"], ["록·밴드"])

    def test_manual_override(self):
        tg = {f"r{i}": "록·밴드" for i in range(6)}
        out = vg.venue_genres(gigs("D", tg), tg, AS_OF, manual={"D": {"genres": ["재즈"], "note": "재즈 클럽"}})
        self.assertEqual(out["D"]["genres"], ["재즈"])
        self.assertTrue(out["D"]["genre_basis"].startswith("사람이 정함"))
        self.assertIn("재즈 클럽", out["D"]["genre_basis"])

    def test_manual_for_venue_without_gigs(self):
        out = vg.venue_genres([], {}, AS_OF, manual={"E": {"genres": ["클래식·국악"], "note": ""}})
        self.assertEqual(out["E"]["genres"], ["클래식·국악"])


class NameHintTest(unittest.TestCase):
    def test_name_hint_only_when_not_enough_teams(self):
        tg = {"a": "록·밴드"}
        out = vg.venue_genres(gigs("재즈클럽 야누스", ["a"]) + gigs("Jazz Bar X", ["a"]), tg, AS_OF)
        self.assertEqual(out["재즈클럽 야누스"]["genres"], ["재즈"])
        self.assertIn("이름", out["재즈클럽 야누스"]["genre_basis"])
        self.assertEqual(out["Jazz Bar X"]["genres"], ["재즈"])

    def test_enough_teams_beats_name(self):
        tg = {f"r{i}": "록·밴드" for i in range(6)}
        self.assertEqual(vg.venue_genres(gigs("재즈펍 록", tg), tg, AS_OF)["재즈펍 록"]["genres"], ["록·밴드"])

    def test_hints(self):
        self.assertEqual(vg.name_hint("힙합 라운지"), "힙합")
        self.assertEqual(vg.name_hint("Metal Zone"), "메탈·하드코어")
        self.assertEqual(vg.name_hint("롤링홀"), "")


class ManualParseTest(unittest.TestCase):
    def test_string_or_list(self):
        self.assertEqual(vg.parse_manual("재즈"), ["재즈"])
        self.assertEqual(vg.parse_manual(["록·밴드", "재즈", "힙합"]), ["록·밴드", "재즈"])
        self.assertEqual(vg.parse_manual(""), [])
        self.assertEqual(vg.parse_manual(None), [])


class ProfileIntegrationTest(unittest.TestCase):
    def test_master_meta_reads_genre_manual(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "venues_kr.json"
            p.write_text(json.dumps({"venues": [{"name": "재즈클럽", "genre_manual": "재즈",
                                                 "genre_manual_note": "공식 소개 '재즈 라이브 클럽'"}]},
                                    ensure_ascii=False), encoding="utf-8")
            meta = vp.load_master_meta(["재즈클럽"], p)
        self.assertEqual(meta["재즈클럽"]["genre_manual"], ["재즈"])
        self.assertIn("재즈 라이브", meta["재즈클럽"]["genre_manual_note"])

    def test_build_profiles_has_genres(self):
        tg = {f"r{i}": "록·밴드" for i in range(6)}
        cfg = {"venues": {}, "not_venues": []}
        prof = vp.build_profiles(gigs("롤링홀", tg), {t: t for t in tg}, [], {}, cfg, {}, AS_OF, team_genre=tg)
        self.assertEqual(prof["롤링홀"]["genres"], ["록·밴드"])
        self.assertTrue(prof["롤링홀"]["genre_basis"])

    def test_unresolved_handles_are_not_venues(self):
        tg = {f"r{i}": "록·밴드" for i in range(6)}
        cfg = {"venues": {}, "not_venues": []}
        rows = gigs("롤링홀", tg) + gigs("@some_crew", tg)
        prof = vp.build_profiles(rows, {t: t for t in tg}, [], {}, cfg, {}, AS_OF, team_genre=tg)
        self.assertEqual(set(prof), {"롤링홀"})

    def test_payload_notes_genres(self):
        self.assertIn("genres", vp.payload({}, AS_OF)["notes"])


if __name__ == "__main__":
    unittest.main()
