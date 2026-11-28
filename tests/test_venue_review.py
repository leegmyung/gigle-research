"""공연장 짝 사람 확인 → 검수 큐 이유 venue (2026-11-29).

kopis_venue_link 가 '주소만 같음·후보 여러 곳'을 data/raw/state/kopis_venue_review.json 에 쓰고,
review_queue 가 그것을 이유 venue(공연장 짝 확인) 줄로, apply_review 는 '맞음'을 venue_aliases 제안으로 바꾼다.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import apply_review as ar  # noqa: E402
import kopis_venue_link as kl  # noqa: E402
import review_queue as rq  # noqa: E402


def fac(**kw):
    base = {"mt10id": "FC1", "fcltynm": "마포 긱라이브하우스", "seatscale": 50, "mt13cnt": 1,
            "adres": "서울특별시 마포구 신촌로10길 7(동교동)", "la": 37.556, "lo": 126.925, "fcltychartr": "",
            "halls": [{"name": "마포 긱라이브하우스", "id": "FC1-01", "seats": 50}]}
    base.update(kw)
    return base


def entry(**kw):
    base = {"name": "긱 라이브 하우스", "aliases": [], "our_names": [], "province": "서울", "city": "서울",
            "district": "마포구", "address": "서울 마포구 신촌로10길 7", "lat": None, "lon": None,
            "our_venue": "긱 라이브 하우스", "status": "open", "checked": "2026-11-28", "sources": [{"url": "https://x"}]}
    base.update(kw)
    return base


class ReviewItemsTest(unittest.TestCase):
    def test_address_only_site_becomes_review_item(self):
        s = {**kl.site(fac(), ""), "nights": 1, "last": "2026-11-01"}
        items = kl.review_items([s], [entry()], [])
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual((it["id"], it["kopis_name"], it["candidates"], it["nights"]),
                         ("FC1", "마포 긱라이브하우스", ["긱 라이브 하우스"], 1))
        self.assertIn("kopis.or.kr", it["url"])
        self.assertEqual(it["why"], kl.ADDRESS_ONLY)

    def test_linked_or_unmatched_sites_are_not_review_items(self):
        s = {**kl.site(fac(fcltynm="긱 라이브 하우스"), ""), "nights": 1, "last": "2026-11-01"}
        self.assertEqual(kl.review_items([s], [entry()], []), [])            # 이름·주소 같음 → 짝
        far = {**kl.site(fac(adres="서울특별시 마포구 다른길 1"), ""), "nights": 1, "last": "2026-11-01"}
        self.assertEqual(kl.review_items([far], [entry()], []), [])          # 짝 없음 → 새 공연장(검수 아님)


class QueueRowsTest(unittest.TestCase):
    ITEM = {"id": "FC1", "kopis_name": "마포 긱라이브하우스", "address": "서울특별시 마포구 신촌로10길 7",
            "nights": 1, "why": kl.ADDRESS_ONLY, "candidates": ["긱 라이브 하우스"], "url": "https://kopis.or.kr/x"}

    def test_venue_rows(self):
        rows = rq.venue_rows([self.ITEM])
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual((r["reason"], r["reason_label"], r["priority"]), ("venue", "공연장 짝 확인", "2"))
        self.assertEqual(r["team_key"], "venue:FC1")
        self.assertEqual(r["display_name"], "마포 긱라이브하우스 ↔ 긱 라이브 하우스")
        self.assertEqual(r["evidence_url"], "https://kopis.or.kr/x")
        self.assertIn("같은 공연장이면 맞음", r["detail"])
        self.assertTrue(set(rq.COLUMNS) <= set(r))

    def test_no_candidate_no_row(self):
        self.assertEqual(rq.venue_rows([{**self.ITEM, "candidates": []}]), [])

    def test_reason_registered(self):
        self.assertEqual(rq.REASONS["venue"], ("공연장 짝 확인", 2))


class ApplySuggestionTest(unittest.TestCase):
    def row(self, verdict):
        return {"team_key": "venue:FC1", "display_name": "마포 긱라이브하우스 ↔ 긱 라이브 하우스", "reason": "venue",
                "reason_label": "공연장 짝 확인", "verdict": verdict, "verdict_label": ar.VERDICTS[verdict], "memo": "",
                "detail": "x", "checked_at": "2026-11-29"}

    def test_right_suggests_venue_alias(self):
        s = ar.suggestions([self.row("right")])
        self.assertEqual(len(s), 1)
        self.assertEqual(s[0]["target"], "config/venue_aliases.json")
        self.assertEqual(s[0]["draft"]["venue"], "긱 라이브 하우스")
        self.assertEqual(s[0]["draft"]["variants"], ["마포 긱라이브하우스"])

    def test_wrong_suggests_new_venue(self):
        s = ar.suggestions([self.row("wrong")])
        self.assertEqual(len(s), 1)
        self.assertIn("kopis_venue_link", s[0]["target"])


if __name__ == "__main__":
    unittest.main()


class KspoDomeAddressTest(unittest.TestCase):
    """KSPO DOME 항목에 고척스카이돔 주소(구로구 경인로 430)가 잘못 들어가 있던 것 바로잡음 (근거: KOPIS 공연시설 FC001247 올림픽공원)."""

    def test_kspo_dome_is_in_olympic_park(self):
        import json
        venues = json.loads((Path(__file__).resolve().parent.parent / "config" / "venues_kr.json").read_text("utf-8"))["venues"]
        e = next(v for v in venues if v["name"] == "KSPO DOME")
        self.assertEqual(e["district"], "송파구")
        self.assertIn("올림픽로 424", e["address"])
        self.assertAlmostEqual(e["lat"], 37.52, places=1)
        self.assertAlmostEqual(e["lon"], 127.13, places=1)
        self.assertTrue(any("FC001247" in s["url"] for s in e["sources"]))
        self.assertFalse(any("경인로 430" in v.get("address", "") and v["name"] == "KSPO DOME" for v in venues))
