"""벅스에서 팀을 이름으로 찾아 장르·데뷔 받기 (scripts/collect_bugs_artists.py)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import collect_bugs_artists as ba  # noqa: E402

INFO = """<table class="info"><caption>아티스트 정보</caption><tbody>
<tr><th scope="row">유형</th><td>그룹 (혼성)</td></tr>
<tr><th scope="row">데뷔</th><td>2025</td></tr>
<tr><th scope="row">국적</th><td>대한민국</td></tr>
<tr><th scope="row">장르</th><td>
<a href="https://music.bugs.co.kr/genre/chart/kpop/indie/total/day">인디</a>,
<a href="https://music.bugs.co.kr/genre/chart/kpop/rock/total/day">락/메탈</a></td></tr>
</tbody></table>"""


def item(aid, text):
    return {"href": f"https://music.bugs.co.kr/artist/{aid}?wl_ref=list_ar_01_search", "text": text}


class SearchTest(unittest.TestCase):
    def test_name_variants_split_parentheses(self):
        self.assertEqual(ba.name_variants("언더독(Underdog)"), ["언더독(Underdog)", "언더독", "Underdog"])
        self.assertEqual(ba.name_variants("천둥오리"), ["천둥오리"])

    def test_parse_search_item(self):
        hit = ba.parse_search_item(item("20247378", "천둥오리 아티스트 좋아 그룹 (혼성) 인디, 락/메탈 기타 기능"))
        self.assertEqual(hit, {"artist_id": "20247378", "name": "천둥오리", "type": "그룹 (혼성)", "genre": "인디|락/메탈"})
        bare = ba.parse_search_item(item("12013048", "Chinese Football Band 아티스트 좋아 기타 기능"))
        self.assertEqual((bare["name"], bare["type"], bare["genre"]), ("Chinese Football Band", "", ""))
        self.assertIsNone(ba.parse_search_item({"href": "https://music.bugs.co.kr/album/1", "text": "x"}))

    def test_pick_hit_needs_exactly_one_exact_name(self):
        key = lambda s: "".join(s.lower().split())      # noqa: E731 — 시험용 이름 키
        results = [ba.parse_search_item(item("1", "천둥오리 아티스트 좋아 그룹 (혼성) 인디, 락/메탈 기타 기능")),
                   ba.parse_search_item(item("2", "박규호 아티스트 좋아 솔로 (남성) 기타 기능"))]
        hit, status = ba.pick_hit({"천둥오리"}, results, key)
        self.assertEqual((hit["artist_id"], status), ("1", "search"))
        many = [ba.parse_search_item(item("3", "언더독(Underdog) 아티스트 좋아 그룹 (남성) 댄스/팝 기타 기능")),
                ba.parse_search_item(item("4", "UNDERDOG 아티스트 좋아 그룹 (남성) 기타 기능"))]
        self.assertEqual(ba.pick_hit({"언더독", "underdog"}, many, key), (None, "ambiguous"))   # 같은 이름이 둘 → 고르지 않는다
        self.assertEqual(ba.pick_hit({"차이니스풋볼"}, [ba.parse_search_item(item("5", "차이니즈 풋볼(Chinese Football) 아티스트 좋아 그룹 (혼성) 락 기타 기능"))], key),
                         (None, "none"))                                                        # 비슷한 이름은 같은 이름이 아니다
        alias_hit, _ = ba.pick_hit({"차이니스풋볼", "chinesefootball"},
                                   [ba.parse_search_item(item("5", "차이니즈 풋볼(Chinese Football) 아티스트 좋아 그룹 (혼성) 락 기타 기능"))], key)
        self.assertEqual(alias_hit["artist_id"], "5")                                            # 우리가 아는 다른 표기와 같으면 채택


class ArtistPageTest(unittest.TestCase):
    def test_parse_artist_info(self):
        self.assertEqual(ba.parse_artist_info(INFO), {"type": "그룹 (혼성)", "debut": "2025", "nationality": "대한민국", "genre": "인디|락/메탈"})
        self.assertEqual(ba.parse_artist_info(""), {"type": "", "debut": "", "nationality": "", "genre": ""})

    def test_first_album_is_the_earliest_date_on_the_list(self):
        items = ["듣기 4 Steps 유령서점 2026.06.22 정규 기타 기능", "듣기 별의 피가 흐르는 아이들 유령서점 2024.04.24 싱글 기타 기능", "날짜 없는 줄"]
        self.assertEqual(ba.first_album(items), ("2024-04-24", 2))
        self.assertEqual(ba.first_album([]), ("", 0))

    def test_suspect_when_platform_debut_is_far_before_we_first_saw_the_team(self):
        self.assertTrue(ba.is_suspect("1998", "2024-03-01"))        # 동명 다른 팀일 가능성 — 값을 쓰지 않는다
        self.assertFalse(ba.is_suspect("2019", "2024-03-01"))
        self.assertFalse(ba.is_suspect("", "2024-03-01"))


    def test_reclassify_uses_first_album_when_debut_is_blank(self):
        state = {"a": {"match": "search", "debut": "", "first_album": "2012-09-20", "genre": "팝"},
                 "b": {"match": "linked", "debut": "2021", "first_album": "2021-12-28", "genre": "락"},
                 "c": {"match": "none"}}
        teams = {"a": {"first_seen": "2024-03-01"}, "b": {"first_seen": "2024-03-01"}}
        out = ba.reclassify(state, teams)
        self.assertEqual([out[k]["match"] for k in "abc"], ["suspect", "linked", "none"])
        self.assertEqual(state["a"]["match"], "search")               # 원본은 그대로


class RowsTest(unittest.TestCase):
    def test_profile_rows_carry_genre_only(self):
        state = {"a": {"checked": "2026-11-29", "match": "search", "artist_id": "9", "name": "에이(A)", "type": "그룹 (혼성)", "debut": "2025",
                       "nationality": "대한민국", "genre": "인디|락/메탈", "first_album": "2025-11-07", "albums": 1},
                 "b": {"checked": "2026-11-29", "match": "suspect", "artist_id": "8", "genre": "발라드"},
                 "c": {"checked": "2026-11-29", "match": "search", "artist_id": "7", "genre": ""},
                 "d": {"checked": "2026-11-29", "match": "none"}}
        rows = ba.profile_rows(state, {"a": {"display_name": "에이"}}, "2026-11-29T04:00:00+09:00")
        self.assertEqual(len(rows), 1)                                # 동명 의심·장르 없음·못 찾음은 줄을 만들지 않는다
        r = rows[0]
        self.assertEqual((r["source"], r["artist_source_id"], r["artist_text"], r["artist_key"], r["genre"]),
                         ("bugs", "9", "에이", "a", "인디|락/메탈"))   # 이름은 우리 표기 그대로(새 별칭을 만들지 않게)
        self.assertEqual((r["debut_date"], r["first_release_date"], r["album_count"]), ("", "", ""))   # 신인 판정 칸은 비움
        self.assertEqual(r["url"], "https://music.bugs.co.kr/artist/9")
        self.assertEqual(list(r), ba.COLUMNS)

    def test_targets_skip_checked_teams(self):
        teams = {"a": {"genre_confidence": "inferred", "first_release": ""}, "b": {"genre_confidence": "profile", "first_release": "2021-01-01"},
                 "c": {"genre_confidence": "profile", "first_release": ""}, "d": {"genre_confidence": "", "first_release": ""}}
        self.assertEqual(ba.targets(["a", "b", "c", "d"], teams, state={"d": {"checked": "2026-11-29"}}), ["a", "c"])


if __name__ == "__main__":
    unittest.main()
