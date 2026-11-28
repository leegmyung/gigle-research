"""venue_intros: 인디고 공연장 페이지의 소개 글(JSON-LD MusicVenue) 모으기 — 공연장 종류를 정할 공개 근거."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import venue_intros as vi  # noqa: E402

PAGE = """<html><head><meta name="description" content="x"/></head><body>
<script type="application/ld+json">{"@context":"https://schema.org","@type":"MusicVenue","name":"AOR",
"description":"AOR은 'All Of Rock'의 약자를 딴 마포구 서교동의 라이브 클럽이다.","url":"https://www.indiego.co.kr/venues/39-aor",
"address":{"@type":"PostalAddress","streetAddress":"서울 마포구 와우산로 156"},
"sameAs":["https://www.instagram.com/clubaor/","https://aor.kr/"]}</script></body></html>"""
SITEMAP = "<urlset><url><loc>https://www.indiego.co.kr/venues/39-aor</loc></url><url><loc>https://www.indiego.co.kr/venues/70-x</loc></url></urlset>"


class ParseTest(unittest.TestCase):
    def test_page(self):
        got = vi.parse_venue_page(PAGE)
        self.assertEqual(got["name"], "AOR")
        self.assertIn("라이브 클럽", got["description"])
        self.assertEqual(got["url"], "https://www.indiego.co.kr/venues/39-aor")
        self.assertEqual(got["address"], "서울 마포구 와우산로 156")
        self.assertEqual(got["same_as"], ["https://www.instagram.com/clubaor/", "https://aor.kr/"])   # 공식 계정·누리집
        self.assertIsNone(vi.parse_venue_page("<html></html>"))

    def test_sitemap(self):
        self.assertEqual(vi.parse_sitemap(SITEMAP), ["https://www.indiego.co.kr/venues/39-aor", "https://www.indiego.co.kr/venues/70-x"])


class IntroTypeTest(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(vi.intro_type("마포구 서교동의 라이브 클럽이다")[0], "live_club")
        self.assertEqual(vi.intro_type("홍대 앞 라이브하우스로")[0], "live_club")
        self.assertEqual(vi.intro_type("음악이 흐르는 라이브 카페다")[0], "cafe")
        self.assertEqual(vi.intro_type("80석 규모의 소극장이다")[0], "theater")
        self.assertEqual(vi.intro_type("지역 음악창작소로 녹음실과 공연장을 갖췄다")[0], "creation_center")
        self.assertEqual(vi.intro_type("술과 음악이 있는 바(bar)")[0], "cafe")
        self.assertEqual(vi.intro_type("오래된 건물"), ("", ""))
        self.assertEqual(vi.intro_type("지하 1층에 526석 객석을 갖춘 공공 공연시설")[0], "hall")     # 401석 이상 = 홀
        self.assertEqual(vi.intro_type("120석 객석")[0], "")
        self.assertEqual(vi.intro_type("홍대 서교동에 자리한 LP바 겸 라이브 공연장이다")[0], "cafe")
        self.assertEqual(vi.intro_type("마포구 와우산로 137 건물 5층에 있는 공연장이다. 엘리베이터로 올라간다")[0], "live_club")
        self.assertEqual(vi.intro_type("토정로 지하 1층에 있는 공연 공간이다")[0], "live_club")
        self.assertEqual(vi.intro_type("ASTRA Live 공연장"), ("", ""))   # 인디고 기본 문구(이름 + 공연장)는 근거 아님
        self.assertIn("라이브 클럽", vi.intro_type("마포구 서교동의 라이브 클럽이다")[1])


class CrawlTest(unittest.TestCase):
    def test_cache_skips_known(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return SITEMAP if url.endswith("sitemap.xml") else PAGE
        cache = {"https://www.indiego.co.kr/venues/70-x": {"name": "X", "description": "", "url": "https://www.indiego.co.kr/venues/70-x"}}
        out = vi.crawl(fetch, cache)
        self.assertEqual(sorted(out), ["https://www.indiego.co.kr/venues/39-aor", "https://www.indiego.co.kr/venues/70-x"])
        self.assertEqual(sum("/venues/" in c and not c.endswith(".xml") for c in calls), 1)   # 캐시에 없는 1곳만 읽음
