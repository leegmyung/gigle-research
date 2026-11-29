"""지방 작은 공연장(카페·라이브바·책방·복합문화공간·소극장) 인스타 계정 — 2026-11-29 조사분.
수집 목록(config/insta_accounts.json)과 공연장 마스터(config/venues_kr.json)가 서로 맞는지, 시·도별 최소 수를 지키는지."""
import json
import unittest
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCOUNTS = json.loads((ROOT / "config" / "insta_accounts.json").read_text(encoding="utf-8"))["accounts"]
VENUES_CFG = json.loads((ROOT / "config" / "venues_kr.json").read_text(encoding="utf-8"))
VENUES = VENUES_CFG["venues"]
TAG = "지방 공연장 계정 조사 2026-11-29"
PROVINCES = ["부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"]
MIN_PER_PROVINCE = 5
# 2026-11-29 조사에서 최근 6개월 공연 공지가 확인된 곳을 다 찾지 못한 시·도 — 지금 수 아래로 줄면 실패, 늘면 숫자를 올린다
KNOWN_SHORT = {"세종": 2, "전남": 4, "경북": 3}   # 충북: 2026-11-29 뮤지트(충주 음악창작소) @muzit_cj 연결로 5곳
RECENT_DAYS = 183


def _new_accounts():
    return [a for a in ACCOUNTS if TAG in (a.get("note") or "")]


def _new_venues():
    return [v for v in VENUES if TAG in (v.get("added_by") or "") or TAG in (v.get("instagram_added_by") or "")]


class NewAccountsFormatTest(unittest.TestCase):
    def test_some_accounts_were_added(self):
        self.assertGreater(len(_new_accounts()), 0)

    def test_tier_role_and_cycle(self):
        for a in _new_accounts():
            with self.subTest(handle=a["handle"]):
                self.assertEqual((a["tier"], a["role"]), ("venue", "venue_showcase"))
                self.assertIn(a["every_days"], (4, 7))
                self.assertTrue(a["name"])

    def test_no_duplicate_handles(self):
        dup = [h for h, n in Counter(a["handle"].lower() for a in ACCOUNTS).items() if n > 1]
        self.assertEqual(dup, [])


class NewVenuesTest(unittest.TestCase):
    def test_every_new_account_has_a_venue(self):
        by_insta = {(v.get("instagram") or "").lower(): v for v in VENUES}
        for a in _new_accounts():
            with self.subTest(handle=a["handle"]):
                self.assertIn(a["handle"].lower(), by_insta)

    def test_new_venue_fields_and_recent_show(self):
        since = (date(2026, 11, 29) - timedelta(days=RECENT_DAYS)).isoformat()
        for v in _new_venues():
            with self.subTest(venue=v["name"]):
                self.assertIn(v["province"], PROVINCES)
                self.assertTrue(v["city"])
                self.assertIn(v["type"], VENUES_CFG["types"])
                self.assertEqual(v["status"], "open")
                self.assertTrue(v.get("instagram"))
                self.assertTrue(any("instagram.com" in s["url"] for s in v["sources"]))
                self.assertGreaterEqual(v.get("last_show_post") or "", since)     # 최근 6개월 안 공연 공지

    def test_new_instagram_not_shared_with_other_venues(self):
        counts = Counter((v.get("instagram") or "").lower() for v in VENUES if v.get("instagram"))
        dup = [v["instagram"] for v in _new_venues() if counts[v["instagram"].lower()] > 1]
        self.assertEqual(dup, [])


class ProvinceCoverageTest(unittest.TestCase):
    def test_each_province_outside_seoul_has_five_collected_venue_accounts(self):
        collected = {a["handle"].lower() for a in ACCOUNTS if a.get("role") == "venue_showcase"}
        per = Counter(v["province"] for v in VENUES if (v.get("instagram") or "").lower() in collected)
        short = {p: per.get(p, 0) for p in PROVINCES if per.get(p, 0) < KNOWN_SHORT.get(p, MIN_PER_PROVINCE)}
        self.assertEqual(short, {})

    def test_known_short_list_is_still_short(self):
        # 부족분이 채워지면 KNOWN_SHORT 에서 지워 5곳 기준으로 되돌린다
        collected = {a["handle"].lower() for a in ACCOUNTS if a.get("role") == "venue_showcase"}
        per = Counter(v["province"] for v in VENUES if (v.get("instagram") or "").lower() in collected)
        self.assertEqual([p for p in KNOWN_SHORT if per.get(p, 0) >= MIN_PER_PROVINCE], [])


if __name__ == "__main__":
    unittest.main()
