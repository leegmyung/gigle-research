"""같은 날·같은 공연장 한영 두 이름 찾기(cobill_name_pairs)와 검수 목록 '중복 의심' 연결 테스트."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import cobill_name_pairs as cp  # noqa: E402
import data_checks as dc  # noqa: E402


class SkeletonTest(unittest.TestCase):
    def test_latin_and_hangul_skeletons_meet(self):
        self.assertEqual(cp.skel_latin("musicmantra"), cp.skel_hangul("뮤직만트라"))
        self.assertTrue(cp.sound_alike("겟베러", "getbetter"))      # 뼈대 한 갈래 차이(better 의 t) — 다섯 갈래 이상이면 같게 봄
        self.assertNotEqual(cp.skel_latin("acidsnot"), cp.skel_hangul("더사운드"))   # 같지는 않음(한 갈래 차이)

    def test_sound_alike(self):
        self.assertTrue(cp.sound_alike("뮤직만트라", "Music Mantra"))
        self.assertFalse(cp.sound_alike("브라이튼", "musicmantra"))   # 뼈대가 두 갈래 넘게 다름
        # 에이틴에이프릴·turnforour, 브라이튼·velotines, 더사운드·acidsnot 은 뼈대가 같거나 한 갈래 차이라 뽑히지만 인스타 확인에서 걸러지고,
        # 다른 팀으로 확인되면 --skip 으로 뺀다
        self.assertFalse(cp.sound_alike("노", "no"))            # 너무 짧은 이름은 안 봄


class FindTest(unittest.TestCase):
    SIGNALS = [
        {"team_key": "musicmantra", "branch": "공연", "signal_date": "2026-11-29", "venue": "록집"},
        {"team_key": "뮤직만트라", "branch": "공연", "signal_date": "2026-11-29", "venue": "록집"},
        {"team_key": "뮤직만트라", "branch": "공연", "signal_date": "2026-11-30", "venue": "다른곳"},
        {"team_key": "brighten", "branch": "공연", "signal_date": "2026-11-29", "venue": "록집"},
        {"team_key": "x", "branch": "발매", "signal_date": "2026-11-29", "venue": ""},
    ]
    NAMES = {"musicmantra": "Music Mantra", "뮤직만트라": "뮤직만트라", "brighten": "Brighten"}

    def test_pairs_on_same_day_and_venue_only(self):
        got = cp.find_pairs(self.SIGNALS, self.NAMES)
        self.assertEqual([(p["a"], p["b"], p["n"]) for p in got], [("musicmantra", "뮤직만트라", 1)])
        self.assertEqual(got[0]["hangul"], "뮤직만트라")
        self.assertEqual(got[0]["latin"], "musicmantra")

    def test_cross_source_flag(self):
        """같은 공연을 한 출처는 한글, 다른 출처는 영문으로만 적었으면 cross_source=True — 한 출처가 둘 다 적었으면 False."""
        sig = [{"team_key": "츄파스", "branch": "공연", "signal_date": "d", "venue": "v", "source": "indiego"},
               {"team_key": "chupas", "branch": "공연", "signal_date": "d", "venue": "v", "source": "indistreet"}]
        names = {"츄파스": "츄파스", "chupas": "chupas"}
        self.assertTrue(cp.find_pairs(sig, names)[0]["cross_source"])
        both = sig + [{"team_key": "츄파스", "branch": "공연", "signal_date": "d", "venue": "v", "source": "indistreet"}]
        self.assertFalse(cp.find_pairs(both, names)[0]["cross_source"])

    def test_instagram_confirms(self):
        links = {"뮤직만트라": {"instagram": {"https://www.instagram.com/musicmantra_band"}}}
        self.assertEqual(cp.confirm({"hangul": "뮤직만트라", "latin": "musicmantra"}, links), "https://www.instagram.com/musicmantra_band")
        self.assertIsNone(cp.confirm({"hangul": "뮤직만트라", "latin": "musicmantra"}, {}))

    def test_vowelless_handle_confirms(self):
        """계정 주소가 영문 이름에서 모음을 뺀 꼴이어도 같은 팀 (@pchslmmr = PeachSlammer)."""
        links = {"피치슬래머": {"instagram": {"https://www.instagram.com/pchslmmr/"}}}
        self.assertEqual(cp.confirm({"hangul": "피치슬래머", "latin": "peachslammer"}, links), "https://www.instagram.com/pchslmmr/")

    def test_shared_platform_link_confirms(self):
        """두 팀이 같은 멜론(·벅스·스포티파이·인스타) 주소를 가지면 같은 팀."""
        melon = "https://www.melon.com/artist/detail.htm?artistId=995169"
        links = {"도경수": {"melon": {melon}}, "dohkyungsoo": {"melon": {melon}}}
        self.assertEqual(cp.confirm({"hangul": "도경수", "latin": "dohkyungsoo"}, links), melon)

    def test_different_accounts_mean_different_team(self):
        links = {"플러터": {"instagram": {"https://www.instagram.com/band_flutter/"}},
                 "fleet": {"instagram": {"https://www.instagram.com/fleet_official_/"}}}
        pair = {"hangul": "플러터", "latin": "fleet"}
        self.assertIsNone(cp.confirm(pair, links))
        self.assertTrue(cp.different(pair, links))
        self.assertFalse(cp.different({"hangul": "뮤직만트라", "latin": "musicmantra"}, {}))

    def test_already_curated_pair_is_not_sent_back_to_review(self):
        pair = {"a": "jangbeomjune", "b": "장범준", "hangul": "장범준", "latin": "jangbeomjune",
                "hangul_name": "장범준", "latin_name": "JANG BEOM JUNE"}
        ok, dropped, review = cp.classify([pair], {}, set(), {}, {("장범준", "JANG BEOM JUNE")})
        self.assertEqual((len(ok), len(dropped), len(review)), (1, 0, 0))
        self.assertEqual(ok[0]["instagram"], cp.ALREADY)
        ok, dropped, review = cp.classify([pair], {}, set(), {}, set())
        self.assertEqual(len(review), 1)

    def test_known_different_pairs_are_recorded(self):
        """사람이 다른 팀으로 확인한 쌍은 다시 돌려도 빠지게 스크립트에 이유와 함께 남아 있다."""
        for key in (("acidsnot", "더사운드"), ("norenn", "행로난"), ("porcelain", "브리니클레인"), ("velotines", "브라이튼")):
            self.assertIn(key, cp.KNOWN_DIFFERENT)
            self.assertTrue(cp.KNOWN_DIFFERENT[key])


class DuplicateReviewTest(unittest.TestCase):
    def test_review_pairs_surface_as_duplicate_candidates(self):
        curated = {"review_pairs": [{"names": ["뮤직만트라", "musicmantra"], "note": "2026-11-29 록집 같은 무대"}]}
        got = dc.duplicate_candidates(["뮤직만트라", "musicmantra"], curated=curated)
        self.assertIn(("같은 날·같은 공연장 한영 표기", "musicmantra", "뮤직만트라", "2026-11-29 록집 같은 무대"), got)

    def test_review_pair_skipped_when_already_aliased_or_missing(self):
        curated = {"review_pairs": [{"names": ["뮤직만트라", "musicmantra"]}],
                   "aliases": [{"main": "뮤직만트라", "aliases": ["musicmantra"]}]}
        self.assertEqual([x for x in dc.duplicate_candidates(["뮤직만트라", "musicmantra"], curated=curated)
                          if x[0].startswith("같은 날")], [])
        self.assertEqual(dc.duplicate_candidates(["뮤직만트라"], curated={"review_pairs": [{"names": ["뮤직만트라", "musicmantra"]}]}), [])


class InsertTest(unittest.TestCase):
    TEXT = '{\n  "_설명": "x",\n  "aliases": [\n    {\n      "main": "가", "aliases": ["a"]\n    }\n  ],\n  "distinct": []\n}\n'

    def test_keeps_existing_text_and_adds_entries(self):
        out = cp.insert_entries(self.TEXT, [{"main": "뮤직만트라", "aliases": ["Music Mantra"]}],
                                [{"names": ["겟베러", "getbetter"], "note": "n"}])
        self.assertIn('"main": "가", "aliases": ["a"]', out)          # 기존 줄 모양 그대로
        data = json.loads(out)
        self.assertEqual([e["main"] for e in data["aliases"]], ["가", "뮤직만트라"])
        self.assertEqual(data["review_pairs"][0]["names"], ["겟베러", "getbetter"])
        again = cp.insert_entries(out, [], [{"names": ["b", "c"]}])   # 다시 돌리면 review_pairs 만 새로
        self.assertEqual(json.loads(again)["review_pairs"], [{"names": ["b", "c"]}])
        self.assertEqual(len(json.loads(again)["aliases"]), 2)

    def test_rerun_keeps_sections_after_review_pairs(self):
        """review_pairs 뒤에 다른 구역(record_splits)이 와도 다시 돌리면 review_pairs 가 하나만 남고 뒤 구역은 그대로."""
        text = ('{\n  "aliases": [\n    {"main": "가", "aliases": ["a"]}\n  ],\n  "distinct": [],\n'
                '  "review_pairs": [\n    {"names": ["x", "y"]}\n  ],\n  "record_splits": [\n    {"url": "u"}\n  ]\n}\n')
        again = cp.insert_entries(text, [], [{"names": ["b", "c"]}])
        self.assertEqual(again.count('"review_pairs"'), 1)
        data = json.loads(again)
        self.assertEqual(data["review_pairs"], [{"names": ["b", "c"]}])
        self.assertEqual(data["record_splits"], [{"url": "u"}])


if __name__ == "__main__":
    unittest.main()
