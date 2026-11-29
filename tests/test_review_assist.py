"""검수 도우미 (scripts/review_assist.py) — 데이터로 먼저 풀기 · 줄마다 근거 붙이기 · 오늘 먼저 볼 20개."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import review_assist as ra  # noqa: E402


def qrow(team, reason, priority, rank="", outcome="0", detail="확인할 것", url=""):
    return {"priority": str(priority), "reason": reason, "reason_label": reason, "team_key": team, "display_name": team.upper(),
            "rank": str(rank), "is_outcome": outcome, "detail": detail, "evidence_url": url}


class EstablishedTest(unittest.TestCase):
    def test_two_independent_sources_make_it_sure(self):
        ev = {"a": {"melon_debut": ("2015-03-01", ""), "melon_first": ("2015-04-01", ""), "signal": ("2024-01-01", "")},
              "b": {"melon_first": ("2015-04-01", ""), "itunes": ("2016-01-01", "")},
              "c": {"signal": ("2024-01-01", "")}}
        notes = ra.established_notes(ev, ["a", "b", "c"], "2026-11-28")
        self.assertFalse(notes["a"]["sure"])                 # 멜론 데뷔일·멜론 첫 발매는 같은 출처 한 곳
        self.assertTrue(notes["b"]["sure"])
        self.assertEqual(notes["b"]["earliest"], "2015-04-01")
        self.assertIn("확실", notes["b"]["detail"])
        self.assertIn("멜론", notes["b"]["detail"])
        self.assertNotIn("c", notes)

    def test_our_own_signal_says_which_one(self):
        ev = {"a": {"signal": ("2018-07-31", "공연 indistreet"), "itunes": ("2019-01-01", "A")}}
        n = ra.established_notes(ev, ["a"], "2026-11-28")["a"]
        self.assertIn("우리 신호(공연 indistreet) 2018-07-31", n["detail"])
        self.assertEqual(n["sources"], ["우리 신호(공연·발매)", "iTunes"])

    def test_debut_candidates_only_sure_ones(self):
        notes = {"b": {"sure": True, "earliest": "2015-04-01", "sources": ["멜론", "iTunes"], "detail": "d"},
                 "a": {"sure": False, "earliest": "2015-03-01", "sources": ["멜론"], "detail": "d"}}
        cands = ra.debut_candidates(notes, {"b": {"display_name": "B"}}, {"b": 12})
        self.assertEqual(cands, [{"team_key": "b", "display_name": "B", "rank": 12, "debut": "2015-04-01", "sources": ["멜론", "iTunes"]}])


class HintCandidateTest(unittest.TestCase):
    def test_two_agreeing_press_sources_become_override_candidates(self):
        hints = [{"team_key": "a", "debut_hint": "2021-12-28", "confidence": "press", "press_sources": "2", "sources": "bugs_album 2021 · itunes_titles 2021"},
                 {"team_key": "b", "debut_hint": "2024-01-01", "confidence": "press", "press_sources": "1", "sources": "bugs_album 2024"},
                 {"team_key": "c", "debut_hint": "2023-01-01", "confidence": "inferred", "press_sources": "", "sources": "release:bugs 2023"}]
        out = ra.debut_hint_candidates(hints, {"a": {"display_name": "A"}}, {"a": 30})
        self.assertEqual(out, [{"team_key": "a", "display_name": "A", "rank": 30, "debut": "2021-12-28", "sources": "bugs_album 2021 · itunes_titles 2021"}])


class InstagramTest(unittest.TestCase):
    def test_second_source_confirms_same_handle(self):
        sns = {"indiego": {"가": {"instagram": "Ga_Band"}, "나": {"instagram": "other"}}, "indistreet": {}}
        mb = {"다": {"urls": {"instagram": ["da_band"]}}}
        ok = ra.confirmed_instagram(sns, mb)
        self.assertIn(("가", "ga_band"), ok)
        self.assertIn(("다", "da_band"), ok)
        self.assertNotIn(("나", "na_band"), ok)


class FoldTest(unittest.TestCase):
    def test_profileless_team_gets_one_row(self):
        rows = [qrow("a", "newcomer_unverified", 3, detail="멜론·스포티파이 프로필 없음 — 신인인지 확인 못 함"),
                qrow("a", "genre", 4, detail="장르 '록·밴드'는 짐작(같은 무대 팀·리뷰로 추정)"),
                qrow("b", "genre", 4, detail="대표 장르 빈칸"),
                qrow("c", "newcomer_unverified", 3, detail="신인 확인 안 됨 — 첫 발매·데뷔 날짜 근거가 부족"),
                qrow("c", "genre", 4, detail="대표 장르 빈칸")]
        out, folded = ra.fold_profileless(rows)
        self.assertEqual(folded, 1)
        self.assertEqual([(r["team_key"], r["reason"]) for r in out],
                         [("a", "newcomer_unverified"), ("b", "genre"), ("c", "newcomer_unverified"), ("c", "genre")])
        self.assertIn("장르 '록·밴드'는 짐작", out[0]["detail"])
        self.assertEqual(rows[0]["detail"], "멜론·스포티파이 프로필 없음 — 신인인지 확인 못 함")   # 원본은 그대로

    def test_folded_row_carries_each_reason_key_so_they_are_confirmed_separately(self):
        rows = [{**qrow("a", "newcomer_unverified", 3, detail="멜론·스포티파이 프로필 없음 — 신인인지 확인 못 함"), "key_hash": "kn"},
                {**qrow("a", "genre", 4, detail="장르 '록·밴드'는 짐작"), "key_hash": "kg"},
                {**qrow("b", "genre", 4, detail="대표 장르 빈칸"), "key_hash": "kb"}]
        out, _ = ra.fold_profileless(rows)
        self.assertEqual(out[0]["key_hash"], "kn")
        self.assertEqual(json.loads(out[0]["sub_keys"]), [{"reason": "genre", "key_hash": "kg"}])
        self.assertEqual(out[1].get("sub_keys", ""), "")


class BugsTest(unittest.TestCase):
    def test_first_release_per_team(self):
        rel = [{"artist_key": "a", "released_at": "2024-05-01", "artist_source_id": "9", "release_url": "u2"},
               {"artist_key": "a", "released_at": "2023-03-01", "artist_source_id": "9", "release_url": "u1"},
               {"artist_key": "b", "released_at": "2022-03-01", "artist_source_id": "1", "release_url": "u"},
               {"artist_key": "b", "released_at": "2025-03-01", "artist_source_id": "2", "release_url": "u"}]
        first = ra.bugs_first_releases(rel)
        self.assertEqual(first["a"], {"first": "2023-03-01", "count": 2, "artist_ids": ["9"]})
        self.assertEqual(first["b"]["artist_ids"], ["1", "2"])

    def test_hint_warns_about_history_floor_and_mixed_artists(self):
        self.assertIn("2023-03-01", ra.newcomer_hint({"first": "2023-03-01", "count": 2, "artist_ids": ["9"]}))
        self.assertIn("더 이를 수", ra.newcomer_hint({"first": "2022-03-01", "count": 5, "artist_ids": ["9"]}))   # 벅스 기록은 2022년부터
        self.assertIn("동명", ra.newcomer_hint({"first": "2024-03-01", "count": 5, "artist_ids": ["1", "2"]}))
        self.assertEqual(ra.newcomer_hint(None), "")


class ContextTest(unittest.TestCase):
    def setUp(self):
        self.teams = {"a": {"display_name": "A", "first_seen": "2024-02-11", "first_release": "2021-03-05", "primary_genre": "록·밴드",
                            "genre_confidence": "profile", "fan_count": "557"},
                      "a2": {"display_name": "에이", "first_seen": "2025-01-01", "first_release": "", "primary_genre": "",
                             "genre_confidence": "", "fan_count": ""}}
        self.links = {"a": {"melon": "https://m/a", "instagram": "https://i/a", "bugs": "https://b/a"}, "a2": {"spotify": "https://s/a2"}}
        self.counts = {"a": {"공연": 14, "발매": 3}, "a2": {"공연": 1}}

    def test_summary_is_one_line_of_known_facts(self):
        s = ra.team_summary("a", self.teams, self.counts, {"a": 2})
        self.assertEqual(s, "첫 포착 2024-02-11 · 첫 발매 2021-03-05 · 장르 록·밴드(프로필 확인) · 공연 14 · 발매 3 · 수상·선정 2 · 멜론 팬 557")
        self.assertEqual(ra.team_summary("a2", self.teams, self.counts, {}), "첫 포착 2025-01-01 · 첫 발매 모름 · 장르 모름 · 공연 1")

    def test_links_put_row_evidence_first_and_add_the_other_team_for_duplicates(self):
        row = qrow("a", "duplicate", 2, detail="'에이'(a2)와 같은 팀일 수 있음 — 로마자 표기", url="https://m/a")
        links = ra.team_links(row, self.links)
        self.assertEqual(links[0], ["멜론", "https://m/a"])
        self.assertIn(["인스타그램", "https://i/a"], links)
        self.assertIn(["상대 팀 스포티파이", "https://s/a2"], links)
        self.assertEqual(len({u for _, u in links}), len(links))          # 같은 주소는 한 번만

    def test_evidence_not_among_team_links_is_labelled_plainly(self):
        row = qrow("a", "namesake", 1, url="https://www.melon.com/artist/detail.htm?artistId=9")
        self.assertEqual(ra.team_links(row, self.links)[0], ["근거", "https://www.melon.com/artist/detail.htm?artistId=9"])

    def test_annotate_adds_optional_columns(self):
        row = qrow("a", "genre", 4)
        out = ra.annotate([row], self.teams, self.links, self.counts, {})
        self.assertIn("첫 포착", out[0]["summary"])
        self.assertEqual(json.loads(out[0]["links"])[0][0], "멜론")
        self.assertNotIn("summary", row)


def wrow(*a, **k):
    """웹 검색으로 먼저 확인했지만 못 푼 줄."""
    return {**qrow(*a, **k), "web_checked": "2026-11-29", "web_note": "검색했지만 근거 없음", "web_links": "[]"}


class WebCheckTest(unittest.TestCase):
    CHECKS = {"a|genre": {"checked": "2026-11-29", "note": "검색했지만 근거 없음", "links": ["https://search.test/a"]},
              "b|genre": {"checked": "2026-11-29", "note": "옛 값 기준 확인", "key_hash": "old"},
              "c|genre": {"note": "날짜 없음"}}

    def test_attaches_date_note_and_links(self):
        row = qrow("a", "genre", 4)
        out = ra.add_web_checks([row], self.CHECKS)
        self.assertEqual((out[0]["web_checked"], out[0]["web_note"]), ("2026-11-29", "검색했지만 근거 없음"))
        self.assertEqual(json.loads(out[0]["web_links"]), ["https://search.test/a"])
        self.assertNotIn("web_checked", row)

    def test_unchecked_row_gets_blank_columns(self):
        out = ra.add_web_checks([qrow("z", "genre", 4)], self.CHECKS)
        self.assertEqual((out[0]["web_checked"], out[0]["web_note"], out[0]["web_links"]), ("", "", ""))

    def test_check_made_for_another_core_value_is_not_attached(self):
        out = ra.add_web_checks([{**qrow("b", "genre", 4), "key_hash": "new"}], self.CHECKS)
        self.assertEqual(out[0]["web_checked"], "")                       # 핵심 값이 바뀌면 다시 검색해야 한다
        same = ra.add_web_checks([{**qrow("b", "genre", 4), "key_hash": "old"}], self.CHECKS)
        self.assertEqual(same[0]["web_checked"], "2026-11-29")

    def test_check_without_date_or_bad_links_is_ignored_safely(self):
        self.assertEqual(ra.add_web_checks([qrow("c", "genre", 4)], self.CHECKS)[0]["web_checked"], "")
        bad = {"a|genre": {"checked": "2026-11-29", "note": "n", "links": ["javascript:alert(1)", "https://ok.test/"]}}
        self.assertEqual(json.loads(ra.add_web_checks([qrow("a", "genre", 4)], bad)[0]["web_links"]), ["https://ok.test/"])


class TodayTest(unittest.TestCase):
    def test_only_rows_already_searched_on_the_web_are_picked(self):
        queue = [qrow("t1", "genre", 4, rank=1), wrow("t2", "genre", 4, rank=2), qrow("o1", "namesake", 1, outcome="1")]
        self.assertEqual([r["team_key"] for r in ra.pick_today(queue, [])], ["t2"])

    def test_top50_then_outcome_then_one_sample_per_item(self):
        queue = [wrow(f"t{i}", "genre", 4, rank=i) for i in range(1, 13)]
        queue += [wrow("big", "established", 1, rank=40), wrow("far", "established", 1, rank=120)]
        queue += [wrow(f"o{i}", "namesake", 1, outcome="1") for i in range(7)]
        sample = [{**qrow(f"s{i}", f"sample_{item}@2026-11", 5), "item": item} for item in ("debut", "genre", "link", "lineup", "outcome")
                  for i in range(3)]
        today = ra.pick_today(queue, sample)
        self.assertEqual(len(today), 20)
        self.assertEqual([r["today_order"] for r in today], [str(i) for i in range(1, 21)])
        self.assertEqual(today[0]["team_key"], "big")                      # 상위 50 안에서는 우선순위 → 순위
        self.assertEqual([r["today_group"] for r in today].count("상위 50 팀"), 10)
        self.assertEqual([r["today_group"] for r in today].count("수상·선정 팀"), 5)
        self.assertEqual([r["reason"].split("@")[0] for r in today[15:]],
                         ["sample_debut", "sample_genre", "sample_link", "sample_lineup", "sample_outcome"])
        self.assertNotIn("far", [r["team_key"] for r in today])

    def test_short_groups_are_filled_from_the_next_one(self):
        queue = [wrow("t1", "genre", 4, rank=3)] + [wrow(f"o{i}", "namesake", 1, outcome="1") for i in range(20)]
        today = ra.pick_today(queue, [])
        self.assertEqual(len(today), 15)                                   # 표본이 없으면 그만큼 짧다
        self.assertEqual([r["today_group"] for r in today].count("수상·선정 팀"), 14)

    def test_one_team_does_not_fill_the_list(self):
        queue = [wrow("t1", r, p, rank=1) for r, p in (("established", 1), ("link_mid", 2), ("newcomer_unverified", 3), ("genre", 4))]
        queue += [wrow(f"t{i}", "genre", 4, rank=i) for i in range(2, 30)]
        today = ra.pick_today(queue, [])
        self.assertEqual([r["team_key"] for r in today].count("t1"), 2)    # 한 팀은 두 줄까지


if __name__ == "__main__":
    unittest.main()
