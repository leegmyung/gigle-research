"""공통 이벤트 형식(event_schema) 테스트 — 종류 나누기·가격·시간·공연장 짝짓기·번호."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import event_schema as es  # noqa: E402


class KindTest(unittest.TestCase):
    def test_party_words_make_party(self):
        self.assertEqual(es.classify_kind("땅따먹기 : 901 Night Dj set"), "파티")
        self.assertEqual(es.classify_kind("연말 PARTY", ""), "파티")
        self.assertEqual(es.classify_kind("Paju Rave"), "파티")

    def test_live_gig_stays_gig(self):
        self.assertEqual(es.classify_kind("12월 5주차 어썸나이트"), "공연")
        self.assertEqual(es.classify_kind("다다다 단독 공연"), "공연")

    def test_default_kind_used_when_no_words(self):
        self.assertEqual(es.classify_kind("새해복삼바!", default="파티"), "파티")

    def test_word_inside_other_word_is_not_party(self):
        self.assertEqual(es.classify_kind("Djent 밴드 공연"), "공연")   # 'dj'가 단어 안에 있으면 아님


class NonMusicTest(unittest.TestCase):
    def test_exhibition_is_not_music(self):
        self.assertTrue(es.is_non_music("박노완 개인전 <패배의 즐거움>"))
        self.assertTrue(es.is_non_music("붕어빵 만들기"))
        self.assertTrue(es.is_non_music("우리 주변 최악의 디자인", "디자이너의 시선으로 살펴보는 토크 세션입니다."))
        self.assertTrue(es.is_non_music("브랜드 세미나"))
        self.assertFalse(es.is_non_music("토크 콘서트"))
        self.assertFalse(es.is_non_music("초차원급 컴팩트디스크 2 발매공연"))

    def test_exhibition_with_dj_party_is_music(self):
        self.assertFalse(es.is_non_music("전시 오프닝 파티 DJ set"))


class PriceTest(unittest.TestCase):
    def test_won_amounts(self):
        self.assertEqual(es.parse_price("일반 예매 39,000원(~12월 25일) / 현장 55,000원"), "39,000원 / 55,000원")

    def test_free(self):
        self.assertEqual(es.parse_price("입장 무료, 선착순"), "무료")
        self.assertEqual(es.parse_price("FREE ENTRY"), "무료")

    def test_none(self):
        self.assertIsNone(es.parse_price("2026년 12월 26일 21:00"))

    def test_won_sign_and_man_won(self):
        self.assertEqual(es.parse_price("₩20,000 / door ₩25,000"), "20,000원 / 25,000원")
        self.assertEqual(es.parse_price("티켓 2만원"), "20,000원")


class TimeTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(es.norm_time("20:00:00"), "20:00")
        self.assertEqual(es.norm_time("9:30"), "09:30")
        self.assertEqual(es.norm_time("21:00-05:00"), "21:00")
        self.assertIsNone(es.norm_time(""))
        self.assertIsNone(es.norm_time(None))
        self.assertIsNone(es.norm_time("25:00"))


class VenueMatcherTest(unittest.TestCase):
    def test_master_aliases_and_address(self):
        master = [{"name": "인피니티클럽", "aliases": ["INFINITY CLUB – SEOUL"], "address": "서울 서대문구 연세로7안길 34-3 지하"},
                  {"name": "베지스", "aliases": [], "address": "서울 서대문구 홍연길 87 1층"},
                  {"name": "예스24 라이브홀", "aliases": ["YES24 LIVE HALL"], "address": ""}]
        m = es.VenueMatcher({"인피니티클럽": "인피니티클럽", "예스24라이브홀": "예스24 라이브홀"}, master=master)
        self.assertEqual(m.match("INFINITY CLUB – SEOUL"), ("인피니티클럽", True))
        self.assertEqual(m.match("베지스"), ("베지스", True))
        self.assertEqual(m.match("서대문구 홍연길 87, 1층 베지스"), ("베지스", True))
        self.assertEqual(m.match("YES24 LIVE HALL"), ("예스24 라이브홀", True))

    def test_xref_wins_over_master(self):
        m = es.VenueMatcher({"클럽 빵": "클럽빵"}, master=[{"name": "클럽 빵", "aliases": ["Club Bbang"]}])
        self.assertEqual(m.match("Club Bbang"), ("클럽빵", True))

    def setUp(self):
        self.m = es.VenueMatcher({"클럽FF": "Club FF", "Club FF": "Club FF", "@1nfntclb": "인피니티클럽",
                                  "인피니티클럽": "인피니티클럽", "언플러그드 라운지": "카페 언플러그드 홍대점"})

    def test_exact_variant(self):
        self.assertEqual(self.m.match("언플러그드 라운지 (서울 마포구 와우산로29길 15 2층)"), ("카페 언플러그드 홍대점", True))

    def test_normalized_key(self):
        self.assertEqual(self.m.match("club ff"), ("Club FF", True))
        self.assertEqual(self.m.match("FF"), ("Club FF", True))       # 'club' 접두를 떼면 같은 키

    def test_handle(self):
        self.assertEqual(self.m.match("@1nfntclb"), ("인피니티클럽", True))

    def test_unknown_keeps_name(self):
        self.assertEqual(self.m.match("베지스"), ("베지스", False))

    def test_empty(self):
        self.assertEqual(self.m.match(""), ("", False))


class VenueFallbackTest(unittest.TestCase):
    def setUp(self):
        self.m = es.VenueMatcher({"인피니티클럽": "인피니티클럽", "벨르": "벨르", "베지스": "베지스"},
                                 {"베지스": "서울 서대문구 홍연길 87 1층"})

    def test_area_prefix_and_city_suffix(self):
        self.assertEqual(self.m.match("합정 벨르"), ("벨르", True))
        self.assertEqual(self.m.match("신촌 클럽 인피니티"), ("인피니티클럽", True))
        self.assertEqual(self.m.match("벨르 – SEOUL"), ("벨르", True))

    def test_address_key(self):
        self.assertEqual(self.m.match("서대문구 홍연길 87, 1층"), ("베지스", True))

    def test_unknown_address_stays_unknown(self):
        self.assertEqual(self.m.match("서울특별시 마포구 동교로 233, 이트리움 4층")[1], False)


class EventIdTest(unittest.TestCase):
    def test_stable_and_prefixed(self):
        a = es.make_event_id("2026-12-31", "베지스", "moss:abc")
        self.assertEqual(a, es.make_event_id("2026-12-31", "베지스", "moss:abc"))
        self.assertTrue(a.startswith("ev_"))
        self.assertNotEqual(a, es.make_event_id("2026-12-31", "베지스", "moss:abd"))


class RawFileTest(unittest.TestCase):
    def test_write_and_read_jsonl(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "raw_kr_event_2026-12-30_moss.jsonl"
            rows = [{"source": "moss", "source_id": "x", "title": "파티", "date": "2026-12-31"}]
            es.write_raw_events(p, rows)
            self.assertEqual(es.read_raw_events(Path(d)), rows)
            self.assertEqual(json.loads(p.read_text(encoding="utf-8").splitlines()[0])["title"], "파티")

    def test_bad_line_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "raw_kr_event_2026-12-30_visla.jsonl"
            p.write_text('{"source": "visla"}\nnot json\n', encoding="utf-8")
            self.assertEqual(es.read_raw_events(Path(d)), [{"source": "visla"}])


if __name__ == "__main__":
    unittest.main()
