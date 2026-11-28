"""벅스 앨범 상세에서 장르 받기 (scripts/collect_bugs_genre.py) — 과거 발매 목록에는 장르가 없어서."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import collect_bugs_genre as bg  # noqa: E402


def rel(team, album, day, genre=""):
    return {"collected_at": "2026-11-29T02:00:00+09:00", "source": "bugs", "collector": "aside", "source_id": album,
            "released_at": day, "artist_text": team.upper(), "artist_source_id": "9", "title": f"앨범{album}", "release_type": "single",
            "genre": genre, "label_text": "", "track_count": "", "release_url": f"https://music.bugs.co.kr/album/{album}",
            "distributor_text": "", "artist_key": team, "title_key": f"앨범{album}"}


class PickAlbumsTest(unittest.TestCase):
    def setUp(self):
        self.teams = {"a": {"genre_confidence": "inferred"}, "b": {"genre_confidence": ""}, "c": {"genre_confidence": "profile"},
                      "d": {"genre_confidence": "review"}}
        self.releases = [rel("a", "1", "2024-01-01"), rel("a", "2", "2025-06-01"), rel("a", "3", "2023-01-01"),
                         rel("b", "4", "2025-01-01"), rel("c", "5", "2025-01-01"), rel("d", "6", "2025-01-01"),
                         rel("z", "7", "2025-01-01")]

    def test_guessed_or_blank_teams_newest_albums_first(self):
        picked = bg.pick_albums(["a", "b", "c", "d"], self.teams, self.releases, state={}, per_team=2)
        self.assertEqual(sorted(picked), ["1", "2", "4", "6"])            # a 는 최근 2장, c 는 프로필 장르가 있어 제외, z 는 대상 밖
        self.assertEqual(picked["2"][0]["artist_key"], "a")

    def test_already_read_albums_are_skipped_and_do_not_count(self):
        picked = bg.pick_albums(["a"], self.teams, self.releases, state={"2": {"checked": "2026-11-29", "genre": "인디"}}, per_team=1)
        self.assertEqual(list(picked), ["1"])                               # 읽었는데 쓸 장르가 없던 앨범 → 그다음 앨범
        done = bg.pick_albums(["a"], self.teams, self.releases, state={"2": {"checked": "2026-11-29", "genre": "락/메탈|인디"}}, per_team=1)
        self.assertEqual(done, {})                                          # 갈래가 나온 팀은 더 읽지 않음

    def test_team_with_release_genre_already_is_skipped(self):
        releases = self.releases + [rel("b", "8", "2024-01-01", genre="락/메탈")]
        self.assertNotIn("4", bg.pick_albums(["b"], self.teams, releases, state={}, per_team=1))

    def test_limit(self):
        self.assertEqual(len(bg.pick_albums(["a", "b", "d"], self.teams, self.releases, state={}, per_team=1, limit=2)), 2)


class GenreRowsTest(unittest.TestCase):
    def test_rows_copy_the_original_with_genre_filled(self):
        rows_by_album = {"2": [rel("a", "2", "2025-06-01")], "4": [rel("b", "4", "2025-01-01")]}
        out = bg.genre_rows(rows_by_album, {"2": "락/메탈|인디", "4": ""}, "2026-11-29T05:00:00+09:00")
        self.assertEqual(len(out), 1)
        self.assertEqual((out[0]["source_id"], out[0]["genre"], out[0]["collected_at"]), ("2", "락/메탈|인디", "2026-11-29T05:00:00+09:00"))
        self.assertEqual(out[0]["title"], "앨범2")
        self.assertEqual(rows_by_album["2"][0]["genre"], "")                # 원본 줄은 그대로

    def test_state_records_every_album_read_even_without_genre(self):
        state = bg.update_state({"1": {"checked": "2026-11-28", "genre": "인디"}}, {"2": "락/메탈", "4": ""}, "2026-11-29")
        self.assertEqual(state["4"], {"checked": "2026-11-29", "genre": ""})
        self.assertEqual(state["1"]["checked"], "2026-11-28")

    def test_useful_means_maps_to_a_bucket(self):
        self.assertTrue(bg.useful("락/메탈|인디"))
        self.assertFalse(bg.useful("인디|가요"))
        self.assertFalse(bg.useful(""))


if __name__ == "__main__":
    unittest.main()
