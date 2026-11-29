"""서울 주요 공연장 50곳 점검 (scripts/major_venues.py, 2026-11-29 사용자 '메이저 공연장도 다 들어가 있나').

마스터(config/venues_kr.json)에 있는지 · 크기(체급)가 맞는지 · 좌표가 있는지 · 인디/대형(scene) 표시가 종류와 어긋나지 않는지.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import major_venues as mv  # noqa: E402


class CheckTest(unittest.TestCase):
    MASTER = [{"name": "KSPO DOME", "aliases": ["체조경기장"], "lat": 37.5, "lon": 127.1},
              {"name": "롤링홀", "lat": 37.5, "lon": 126.9},
              {"name": "작은 홀", "lat": None, "lon": None}]
    CAP = {"KSPO DOME": {"capacity": 15000, "tier": "XL"}, "롤링홀": {"capacity": 450, "tier": "L"},
           "작은 홀": {"capacity": 120, "tier": "S"}}
    PROF = {"KSPO DOME": {"scene": "mainstream"}, "롤링홀": {"scene": "mainstream"}}

    def run_check(self, item):
        return mv.check(item, self.MASTER, self.CAP, self.PROF)

    def test_ok_arena(self):
        r = self.run_check({"name": "KSPO DOME", "kind": "arena", "expect": ["XL"]})
        self.assertTrue(r["in_master"])
        self.assertEqual(r["issues"], [])

    def test_alias_match(self):
        self.assertEqual(self.run_check({"name": "체조경기장", "kind": "arena", "expect": ["XL"]})["master_name"], "KSPO DOME")

    def test_missing(self):
        r = self.run_check({"name": "없는 홀", "kind": "hall", "expect": ["XL"]})
        self.assertFalse(r["in_master"])
        self.assertEqual(r["issues"], ["마스터에 없음"])

    def test_tier_coords_scene_issues(self):
        r = self.run_check({"name": "작은 홀", "kind": "hall", "expect": ["XL"]})
        self.assertIn("체급 S (기대 XL)", r["issues"])
        self.assertIn("좌표 없음", r["issues"])
        r = self.run_check({"name": "롤링홀", "kind": "club", "expect": ["M", "L"]})
        self.assertEqual(r["issues"], ["중소형 라이브홀인데 대형·대중 표시"])

    def test_render(self):
        rows = [self.run_check({"name": "KSPO DOME", "kind": "arena", "expect": ["XL"]}),
                self.run_check({"name": "없는 홀", "kind": "hall", "expect": ["XL"]})]
        md = mv.render(rows, "2026-11-29")
        self.assertIn("50곳" if len(rows) == 50 else f"{len(rows)}곳", md)
        self.assertIn("마스터에 없음", md)


class RealListTest(unittest.TestCase):
    def test_list_has_50_unique(self):
        items = json.loads((ROOT / "config" / "major_venues_seoul.json").read_text(encoding="utf-8"))["venues"]
        self.assertEqual(len(items), 50)
        self.assertEqual(len({i["name"] for i in items}), 50)
        self.assertTrue(all(i["kind"] in mv.KINDS for i in items))

    def test_all_in_master_with_coords(self):
        rows = mv.build()
        missing = [r["name"] for r in rows if not r["in_master"] or "좌표 없음" in r["issues"]]
        self.assertEqual(missing, [], f"마스터에 없거나 좌표 없는 주요 공연장: {missing}")


if __name__ == "__main__":
    unittest.main()
