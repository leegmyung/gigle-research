"""공연장 화면 이름·표기 정돈 (scripts/venue_display.py, 2026-11-29 사용자 피드백 '데이터 정형이 아직 지저분함').

화면에 보이는 값 기준으로 뽑은 지저분한 유형:
- KOPIS식 이름: '[폐관]로운아뜨리움', '(재) 영화의전당 …', '블루스퀘어 우리WON뱅킹홀(구. SOL트래블홀)'
- 한영 병기 중복: '코엑스아티움(Coex Artium)', 'XSCALA(엑스칼라)'
- 같은 곳 다른 이름: 정돈한 이름이 겹치는 쌍은 사람 확인 목록으로
- 도시 표기: '시' 는 떼고 '군' 은 붙인다(마스터 규칙), 같은 곳이 'X'·'X군' 두 가지로 적히면 안 됨
공연장 키(주소·연결에 쓰는 이름)는 그대로 두고 display_name 만 바꾼다. 떼어 낸 옛 이름·다른 글자 이름은 별칭으로 남긴다.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import venue_display as vd  # noqa: E402


class DisplayNameTest(unittest.TestCase):
    def check(self, name, display, aliases=()):
        got = vd.display_name(name)
        self.assertEqual(got, (display, list(aliases)), name)

    def test_old_name_in_brackets(self):
        self.check("블루스퀘어 우리WON뱅킹홀(구. SOL트래블홀)", "블루스퀘어 우리WON뱅킹홀", ["SOL트래블홀"])
        self.check("티켓링크 1975 씨어터(구.무지개극장)", "티켓링크 1975 씨어터", ["무지개극장"])
        self.check("HD아트센터(구 현대예술관) 대공연장", "HD아트센터 대공연장", ["현대예술관"])

    def test_closed_and_legal_prefix(self):
        self.check("[폐관]로운아뜨리움", "로운아뜨리움")
        self.check("(재) 영화의전당 하늘연극장", "영화의전당 하늘연극장")

    def test_dual_script_suffix(self):
        self.check("코엑스아티움(Coex Artium)", "코엑스아티움", ["Coex Artium"])
        self.check("라이언슈퍼클럽(LION SUPER CLUB)", "라이언슈퍼클럽", ["LION SUPER CLUB"])
        self.check("XSCALA(엑스칼라)", "XSCALA", ["엑스칼라"])

    def test_keeps_meaningful_brackets(self):
        self.check("심심(XIMXIM)", "심심(XIMXIM)")                       # 한글 이름이 너무 짧아 떼면 흔한 말
        self.check("하남문화예술회관 검단홀(대극장)", "하남문화예술회관 검단홀(대극장)")   # 같은 글자끼리 = 홀 설명
        self.check("큐브컨벤션센터(CCC) CCC 스테이지", "큐브컨벤션센터(CCC) CCC 스테이지")   # 끝이 아닌 괄호
        self.check("TCC Seoul (TechnoCoffeeClub)", "TCC Seoul (TechnoCoffeeClub)")
        self.check("롤링홀", "롤링홀")

    def test_floor_note_dropped_without_alias(self):
        self.check("영등포 아트스퀘어(B2)", "영등포 아트스퀘어")
        self.check("호텔스카이파크 킹스타운 동대문점 아트룸(15F)", "호텔스카이파크 킹스타운 동대문점 아트룸")
        self.check("어느 클럽(지하 1층)", "어느 클럽")

    def test_spaces(self):
        self.check("  벨로주   망원 ", "벨로주 망원")


class CollisionTest(unittest.TestCase):
    def test_same_display_names_listed(self):
        pairs = vd.display_collisions(["코엑스아티움(Coex Artium)", "코엑스아티움", "롤링홀", "HD아트센터(구 현대예술관)",
                                       "HD아트센터"])
        self.assertEqual(pairs, [("HD아트센터", ["HD아트센터", "HD아트센터(구 현대예술관)"]),
                                 ("코엑스아티움", ["코엑스아티움", "코엑스아티움(Coex Artium)"])])


class CityRuleTest(unittest.TestCase):
    def test_city_issue(self):
        self.assertEqual(vd.city_issue("수원"), "")
        self.assertEqual(vd.city_issue("철원군"), "")
        self.assertEqual(vd.city_issue("수원시"), "'시' 붙음")
        self.assertEqual(vd.city_issue("서울특별시"), "긴 이름")
        self.assertEqual(vd.city_issue(""), "빈칸")

    def test_master_cities_follow_rule(self):
        venues = json.loads((ROOT / "config" / "venues_kr.json").read_text(encoding="utf-8"))["venues"]
        cities = {v.get("city") or "" for v in venues}
        bad = sorted(c for c in cities if c and vd.city_issue(c))
        self.assertEqual(bad, [], f"도시 표기 규칙(시 떼기·군 붙이기·짧은 이름) 어긋남: {bad}")
        both = sorted(c for c in cities if c.endswith("군") and c[:-1] in cities)
        self.assertEqual(both, [], f"같은 곳이 'X'·'X군' 두 가지로: {both}")


class ProfileAndAppTest(unittest.TestCase):
    def test_profiles_have_display_name(self):
        import venue_profiles as vp
        from datetime import date
        rows = [(f"t{i}", date(2026, 6, 1), "코엑스아티움(Coex Artium)") for i in range(3)]
        prof = vp.build_profiles(rows, {}, [], {}, {"venues": {}, "not_venues": []}, {}, date(2026, 11, 29))
        p = prof["코엑스아티움(Coex Artium)"]
        self.assertEqual(p["display_name"], "코엑스아티움")
        self.assertIn("Coex Artium", p["aliases"])

    def test_app_uses_display_name_and_same_unknown_words(self):
        app = ROOT / "docs" / "app"
        for f in ("views/venues_list.js", "views/venue.js"):
            self.assertIn("display_name", (app / f).read_text(encoding="utf-8"), f)
        info = (app / "components" / "venue_info.js").read_text(encoding="utf-8")
        self.assertIn("'종류 모름'", info)
        self.assertNotIn("'유형 미정'", info)
        listing = (app / "views" / "venues_list.js").read_text(encoding="utf-8")
        self.assertNotRegex(listing, re.compile(r"\|\| '모름'"))      # 빈 도시도 '도시 모름' 한 가지로


if __name__ == "__main__":
    unittest.main()
