"""config/venue_capacity.json 항목 형식 — 수용 인원을 적은 곳은 근거·확인 날짜·확실도·좌석/스탠딩 중 하나를 갖춰야 한다."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class VenueCapacityDataTest(unittest.TestCase):
    def setUp(self):
        self.venues = json.loads((ROOT / "config" / "venue_capacity.json").read_text(encoding="utf-8"))["venues"]

    def test_capacity_entries_have_evidence(self):
        for name, d in self.venues.items():
            if not d.get("capacity"):
                continue
            with self.subTest(venue=name):
                self.assertTrue(str(d.get("source", "")).startswith("http"), "근거 링크(source)")
                self.assertRegex(str(d.get("checked", "")), DATE, "확인 날짜(checked)")
                self.assertIn(d.get("confidence"), ("high", "mid", "low"))
                self.assertTrue(d.get("seats") or d.get("standing"), "좌석(seats) 또는 스탠딩(standing) 숫자")
                self.assertTrue(d.get("source_note"), "근거 메모(source_note)")

    def test_capacity_is_standing_first(self):
        """capacity = 스탠딩 최대, 없으면 좌석 (venue_capacity.json _설명)."""
        for name, d in self.venues.items():
            if not d.get("capacity"):
                continue
            with self.subTest(venue=name):
                self.assertEqual(d["capacity"], d.get("standing") or d.get("seats"))

    def test_top_venues_researched(self):
        """2026-11-28 조사분: 공연 밤 많은 공연장 중 KOPIS·공식 자료로 확인한 곳은 체급이 채워져 있다."""
        for name in ("네스트나다", "언플러그드 신촌점", "공상온도", "벨르", "리얼라이즈", "서울 노들섬 라이브하우스",
                     "이들스", "폼텍 웍스홀", "문화정원아트홀"):
            with self.subTest(venue=name):
                self.assertIn(name, self.venues)
                self.assertTrue(self.venues[name].get("tier"))


    def test_top200_researched(self):
        """2026-11-28 2차 조사분(상위 200): KOPIS 공연장별 객석·공식 자료로 확인한 곳."""
        expected = {"올림픽공원 올림픽홀": "XL", "달서아트센터 청룡홀": "L", "서강대학교 메리홀 대극장": "L",
                    "그림라이브하우스": "M", "베리어스 재즈클럽": "M", "정동극장": "M", "재미공작소": "S",
                    "숲세권": "S", "인천맥주호랑이": "S", "노들섬라이브하우스": "L"}
        for name, tier in expected.items():
            with self.subTest(venue=name):
                self.assertEqual(self.venues.get(name, {}).get("tier"), tier)


class VenueStatusDataTest(unittest.TestCase):
    """행정안전부 공연장 인허가(폐업)·KOPIS(폐관)로 확인한 폐업 — 마지막 공연이 폐업 시점보다 앞선 곳만."""

    CLOSED = ("네스트나다", "코리아블루스씨어터", "폼텍 웍스홀", "플랫폼창동61", "소리들")   # 소리들 = 옛 맞배집 (2026-11-29 사용자 확인: 이어서 한 곳)

    def test_closed_with_evidence(self):
        venues = {e["name"]: e for e in json.loads((ROOT / "config" / "venues_kr.json").read_text(encoding="utf-8"))["venues"]}
        for name in self.CLOSED:
            with self.subTest(venue=name):
                e = venues[name]
                self.assertEqual(e["status"], "closed")
                self.assertRegex(e.get("status_note", ""), r"폐업|폐관")
                urls = " ".join(s["url"] for s in e.get("sources", []))
                self.assertRegex(urls, r"data\.go\.kr|kopis\.or\.kr")


class UserVenueReview20261129Test(unittest.TestCase):
    """2026-11-29 사용자 검수: 대전 소리들 = 맞배집을 이어 한 같은 공연장, 나머지 세 쌍은 다른 공연장."""

    def setUp(self):
        self.venues = json.loads((ROOT / "config" / "venues_kr.json").read_text(encoding="utf-8"))["venues"]
        self.rules = json.loads((ROOT / "config" / "venue_aliases.json").read_text(encoding="utf-8"))

    def test_sorideul_is_the_current_name_and_matbaejip_the_old_one(self):
        names = [e["name"] for e in self.venues]
        self.assertNotIn("맞배집", names)                             # 따로 있던 항목은 합침
        e = next(x for x in self.venues if x["name"] == "소리들")
        self.assertIn("맞배집", e["aliases"])                         # 옛 이름
        self.assertIn("맞배집", e["our_names"])                       # 우리 공연 데이터의 옛 표기도 이곳으로
        self.assertIn("대전 소리들", e["our_names"])
        self.assertIn("옛 이름 맞배집", e["status_note"])
        self.assertNotEqual(e.get("added_by"), "kopis")               # kopis_venue_link --redo 가 지우지 않게
        rule = next(r for r in self.rules["aliases"] if r["venue"] == "소리들")
        self.assertEqual(set(rule["variants"]), {"맞배집", "대전 소리들"})
        self.assertNotIn({"소리들", "맞배집"}, [set(x["names"]) for x in self.rules["_묶지_않음"]])

    def test_three_same_address_pairs_stay_separate_with_a_human_check(self):
        apart = {frozenset(x["names"]): x["reason"] for x in self.rules["_묶지_않음"]}
        for a, b in (("광야아트센터", "일지아트홀"), ("오닉스 홍대", "재즈클럽 에반스"), ("더헨즈", "MODECi")):
            self.assertIn("사용자 확인 2026-11-29", apart[frozenset((a, b))])
            e = next(x for x in self.venues if x["name"] == a)
            self.assertNotEqual(e.get("added_by"), "kopis")           # 사람이 확정한 항목 — --redo 가 지우지 않게
            self.assertTrue(e.get("kopis_ids"))


if __name__ == "__main__":
    unittest.main()
