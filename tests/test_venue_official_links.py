"""venue_official_links: 검색 엔진 대신 우리가 가진 원본의 링크(마스터 instagram·sources, KOPIS 시설 누리집 주소, 인디고 sameAs)에서
공연장 공식 계정·누리집 후보를 모은다 — 종류·크기 수동 확인용."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import venue_official_links as vol  # noqa: E402


class ClassifyTest(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(vol.classify_link("https://www.instagram.com/noogoo_jeeb"), ("instagram", "https://www.instagram.com/noogoo_jeeb/"))
        self.assertEqual(vol.classify_link("http://www.veloso.co.kr/")[0], "homepage")
        self.assertEqual(vol.classify_link("https://blog.naver.com/musicspacegf")[0], "blog")
        self.assertEqual(vol.classify_link("https://www.facebook.com/conventseoul/")[0], "facebook")
        self.assertIsNone(vol.classify_link("서울 종로구 돈화문로5가길 1 3층 304호"))       # 주소가 누리집 칸에 들어간 KOPIS 자료
        self.assertIsNone(vol.classify_link("https://indistreet.com/gigs/abc"))            # 공연 페이지는 공식 계정이 아님
        self.assertIsNone(vol.classify_link("https://www.instagram.com/p/Cx1/"))           # 게시물 링크
        self.assertIsNone(vol.classify_link("https://kopis.or.kr/por/db/prfplc/prfplcView.do?mt10Id=FC1"))


class OfficialLinksTest(unittest.TestCase):
    def test_collect_in_order_without_duplicates(self):
        entry = {"name": "후즈하우스", "instagram": "", "kopis_ids": ["FC9-01"], "indiego_url": "https://www.indiego.co.kr/venues/178-x",
                 "sources": [{"url": "https://indistreet.com/gigs/r", "note": "공연"}, {"url": "https://www.instagram.com/noogoo_jeeb/", "note": "인스타"}]}
        fac = {"FC9": {"relateurl": "https://www.instagram.com/noogoo_jeeb"}}
        intros = {"https://www.indiego.co.kr/venues/178-x": {"same_as": ["https://noogoo.kr/"]}}
        got = vol.official_links(entry, fac, intros)
        self.assertEqual(got, [{"kind": "instagram", "url": "https://www.instagram.com/noogoo_jeeb/", "from": "마스터 sources"},
                               {"kind": "homepage", "url": "https://noogoo.kr/", "from": "인디고 sameAs"}])

    def test_master_handle_first(self):
        got = vol.official_links({"name": "x", "instagram": "clubaor", "sources": []}, {}, {})
        self.assertEqual(got[0], {"kind": "instagram", "url": "https://www.instagram.com/clubaor/", "from": "마스터 instagram"})
