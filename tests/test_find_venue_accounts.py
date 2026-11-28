"""find_venue_accounts.py — 지방 공연장 인스타 계정 발굴 도우미의 판단 규칙 테스트. 네트워크 없이."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import find_venue_accounts as fv  # noqa: E402


class ProfileHandlesTest(unittest.TestCase):
    def test_profiles_only_and_dedupe(self):
        results = [{"h": "https://www.instagram.com/lux_lounge_daejeon/", "t": "럭스라운지 대전 공연"},
                   {"h": "https://www.instagram.com/lux_lounge_daejeon/p/DgRq/", "t": "게시물"},
                   {"h": "https://www.instagram.com/tomatomusiccafe/?hl=ko", "t": "토마토음악카페"},
                   {"h": "https://www.instagram.com/explore/tags/대전공연/", "t": "태그"},
                   {"h": "https://www.instagram.com/reel/abc/", "t": "릴스"},
                   {"h": "https://www.instagram.com/lux_lounge_daejeon/", "t": "중복"},
                   {"h": "https://example.com/lux", "t": "다른 사이트"}]
        self.assertEqual(fv.profile_handles(results),
                         [("lux_lounge_daejeon", "럭스라운지 대전 공연"), ("tomatomusiccafe", "토마토음악카페")])

    def test_post_link_gives_owner_handle(self):
        got = fv.profile_handles([{"h": "https://www.instagram.com/gnstone22/p/DgAbc/", "t": "강릉스톤 공연"}])
        self.assertEqual(got, [("gnstone22", "강릉스톤 공연")])


class PostLinksTest(unittest.TestCase):
    def test_post_and_reel_links_without_owner(self):
        results = [{"h": "https://www.instagram.com/p/DbZaseWAUHb/", "t": "세종음악창작소 누리락"},
                   {"h": "https://www.instagram.com/reel/DejM_psB7ED/", "t": "릴스"},
                   {"h": "https://www.instagram.com/p/DbZaseWAUHb/", "t": "중복"},
                   {"h": "https://www.instagram.com/gnstone22/p/DgAbc/", "t": "주인 있는 주소"},
                   {"h": "https://www.instagram.com/lux_lounge_daejeon/", "t": "프로필"}]
        self.assertEqual(fv.post_links(results), ["https://www.instagram.com/p/DbZaseWAUHb/",
                                                   "https://www.instagram.com/reel/DejM_psB7ED/"])

    def test_owner_from_og(self):
        og = '12 likes, 0 comments - nurirock_sejong - July 30, 2026: "2026 하반기 디깅라이브세종 공연 예매"'
        self.assertEqual(fv.owner_from_og(og), "nurirock_sejong")
        self.assertEqual(fv.owner_from_og("이상한 값"), "")


class KakaoTest(unittest.TestCase):
    def test_province_from_kakao_address(self):
        self.assertEqual(fv.province_of("충북 청주시 상당구 사직대로361번길 8-14 1층"), ("충북", "청주"))
        self.assertEqual(fv.province_of("전북특별자치도 전주시 완산구 OO로 1"), ("전북", "전주"))
        self.assertEqual(fv.province_of("세종특별자치시 나성동 1"), ("세종", "세종"))
        self.assertEqual(fv.province_of("부산 수영구 광안해변로 1"), ("부산", "부산"))
        self.assertEqual(fv.province_of("경기 성남시 분당구 OO"), ("경기", "성남"))
        self.assertEqual(fv.province_of(""), ("", ""))

    def test_merged_gwangju_jeonnam_address(self):
        # 카카오맵이 쓰는 새 표기 '전남광주통합특별시' — 구(동구·서구…)면 광주, 시·군이면 전남
        self.assertEqual(fv.province_of("전남광주통합특별시 동구 서석로 34-6 2층"), ("광주", "광주"))
        self.assertEqual(fv.province_of("전남광주통합특별시 목포시 수강로4번길 19 2층"), ("전남", "목포"))
        self.assertEqual(fv.province_of("전남광주통합특별시 담양군 담양읍"), ("전남", "담양"))

    def test_instagram_from_place_links(self):
        links = ["https://www.instagram.com/live_cafe_golvang_kendama/", "https://blog.naver.com/x"]
        self.assertEqual(fv.place_instagram(links), "live_cafe_golvang_kendama")
        self.assertEqual(fv.place_instagram(["https://www.instagram.com/p/abc/"]), "")
        self.assertEqual(fv.place_instagram([]), "")


class ShowPostTest(unittest.TestCase):
    def test_show_words(self):
        self.assertTrue(fv.is_show_post("11월 21일 스페셜 게스트 공연 🎤 예매는 DM"))
        self.assertTrue(fv.is_show_post("LIVE : 밴드 OO / 입장료 15,000"))
        self.assertTrue(fv.is_show_post("이번 주 오픈마이크 라인업"))
        self.assertFalse(fv.is_show_post("신메뉴 딸기 라떼 출시!"))
        self.assertFalse(fv.is_show_post(""))

    def test_latest_show_within_window(self):
        posts = [{"date": "2026-11-11", "caption": "4주년 스페셜 게스트 공연"},
                 {"date": "2026-11-20", "caption": "신메뉴"},
                 {"date": "2026-03-01", "caption": "버스킹 공연"}]
        self.assertEqual(fv.latest_show(posts, date(2026, 11, 29)), "2026-11-11")
        self.assertIsNone(fv.latest_show([{"date": "2026-04-01", "caption": "공연"}], date(2026, 11, 29)))   # 6개월 넘음
        self.assertIsNone(fv.latest_show([], date(2026, 11, 29)))


class VenueLikeTest(unittest.TestCase):
    def test_venue_words_in_name_or_bio(self):
        self.assertTrue(fv.venue_like("럭스라운지 | 대전공연 | 라이브바", "매주 새로운 공연이 펼쳐지는 라이브 공연"))
        self.assertTrue(fv.venue_like("동네책방 OO", "책방 · 작은 공연"))
        self.assertTrue(fv.venue_like("소극장 초속", ""))

    def test_band_or_person_is_not_venue(self):
        self.assertFalse(fv.venue_like("밴드 OO", "인디 밴드 OO 공식 계정 | 공연 문의 DM"))
        self.assertFalse(fv.venue_like("김OO", "싱어송라이터"))


class OgDateTest(unittest.TestCase):
    def test_reads_korean_and_english_og(self):
        og = '19 likes, 1 comments - lux_lounge_daejeon - November 11, 2026: "럭스라운지 4주년 스페셜 게스트 공연"'
        self.assertEqual(fv.post_from_og(og), {"date": "2026-11-11", "caption": "럭스라운지 4주년 스페셜 게스트 공연"})
        self.assertEqual(fv.post_from_og("이상한 값"), {"date": "", "caption": ""})


if __name__ == "__main__":
    unittest.main()
