"""데뷔 힌트 (scripts/debut_hints.py) — 프로필 첫 발매가 없는 팀에 다른 출처의 가장 이른 기록을 확신도와 함께."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import debut_hints as dh  # noqa: E402


class PickHintTest(unittest.TestCase):
    def test_musicbrainz_beats_itunes_beats_release_records(self):
        h = dh.pick_hint({"musicbrainz": "2021-03-01", "itunes_titles": "2020-01-01", "release:bugs": "2023-05-01"})
        self.assertEqual((h["debut_hint"], h["confidence"], h["source"]), ("2021-03-01", "press", "musicbrainz"))
        self.assertIn("itunes_titles 2020", h["sources"])
        self.assertIn("다른 출처는 2020", h["note"])                      # 출처끼리 해가 다르면 적어 둔다

    def test_itunes_with_matching_titles_is_press_year_only_is_inferred(self):
        self.assertEqual(dh.pick_hint({"itunes_titles": "2022-01-01"})["confidence"], "press")
        self.assertEqual(dh.pick_hint({"itunes_year": "2022-01-01"})["confidence"], "inferred")

    def test_release_records_use_the_earliest_and_are_inferred(self):
        h = dh.pick_hint({"release:bugs": "2024-05-01", "release:poclanos": "2023-02-01"})
        self.assertEqual((h["debut_hint"], h["confidence"], h["source"]), ("2023-02-01", "inferred", "release:poclanos"))

    def test_bugs_only_in_first_history_year_is_low(self):
        h = dh.pick_hint({"release:bugs": "2022-08-01"})
        self.assertEqual(h["confidence"], "inferred_low")
        self.assertIn("더 이를 수", h["note"])

    def test_bugs_album_list_is_press_and_counts_agreeing_press_sources(self):
        h = dh.pick_hint({"bugs_album": "2021-12-28", "bugs_profile": "2021-01-01", "itunes_titles": "2021-01-01", "release:bugs": "2022-08-01"})
        self.assertEqual((h["debut_hint"], h["confidence"], h["source"]), ("2021-12-28", "press", "bugs_album"))
        self.assertEqual(h["press_sources"], 2)                       # 벅스(앨범·프로필은 한 곳) + iTunes 제목 일치, 같은 해
        one = dh.pick_hint({"bugs_album": "2021-12-28", "bugs_profile": "2021-01-01"})
        self.assertEqual(one["press_sources"], 1)
        off = dh.pick_hint({"bugs_album": "2021-12-28", "musicbrainz": "2019-03-01"})
        self.assertEqual(off["press_sources"], 1)                     # 해가 다르면 같은 근거로 세지 않는다
        self.assertEqual(dh.pick_hint({"release:bugs": "2024-05-01"})["press_sources"], 0)

    def test_nothing_known(self):
        self.assertIsNone(dh.pick_hint({}))


class BuildTest(unittest.TestCase):
    def test_only_teams_without_first_release_get_a_hint(self):
        teams = {"a": {"first_release": "2021-01-01"}, "b": {"first_release": ""}, "c": {"first_release": ""}}
        dates = {"a": {"musicbrainz": "2020-01-01"}, "b": {"release:bugs": "2024-05-01"}}
        rows = dh.build_hints(["a", "b", "c"], teams, dates)
        self.assertEqual([r["team_key"] for r in rows], ["b"])
        self.assertEqual(list(rows[0]), dh.COLUMNS)

    def test_source_dates_group_raw_sources(self):
        ev = {"a": {"mb_begin": ("2021-03-01", ""), "mb_first": ("2021-06-01", ""), "itunes": ("2020-01-01", ""),
                    "melon_first": ("2019-01-01", ""), "signal": ("2018-01-01", "")}}
        releases = [{"team_key": "a", "branch": "발매", "source": "bugs", "signal_date": "2023-05-01"},
                    {"team_key": "a", "branch": "발매", "source": "bugs", "signal_date": "2024-05-01"},
                    {"team_key": "a", "branch": "공연", "source": "indistreet", "signal_date": "2017-05-01"}]
        dates = dh.source_dates(ev, releases, {"a": {"confidence": "titles"}})
        self.assertEqual(dates["a"], {"musicbrainz": "2021-03-01", "itunes_titles": "2020-01-01", "release:bugs": "2023-05-01"})

    def test_bugs_artist_pages_add_album_and_profile_dates_unless_suspect(self):
        bugs = {"a": {"match": "search", "debut": "2021", "first_album": "2021-12-28"},
                "b": {"match": "suspect", "debut": "1998", "first_album": "1998-01-01"},
                "c": {"match": "linked", "debut": "", "first_album": ""}}
        dates = dh.source_dates({}, [], {}, bugs)
        self.assertEqual(dates, {"a": {"bugs_album": "2021-12-28", "bugs_profile": "2021-01-01"}})


if __name__ == "__main__":
    unittest.main()
