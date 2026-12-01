"""점수 v3 발매 수 변형 시험(score_v3_variants)의 순수 계산 — 가상 날짜로."""
import math
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import score_v3_variants as sv  # noqa: E402

START, CUT = date(2024, 1, 1), date(2025, 1, 1)
DATES = [date(2024, 3, 1), date(2024, 3, 1),          # 같은 날 두 출처 → 중복
         date(2024, 5, 1), date(2024, 6, 1), date(2024, 7, 1), date(2024, 8, 1),
         date(2025, 1, 1), date(2023, 12, 31)]          # 기준일 당일·1년 앞 → 안 셈


class VariantValueTest(unittest.TestCase):
    def test_now_counts_rows_with_duplicates(self):
        self.assertEqual(sv.variant_value(DATES, START, CUT, "now"), 6.0)

    def test_dedup_log_cap(self):
        self.assertEqual(sv.variant_value(DATES, START, CUT, "A"), 5.0)
        self.assertAlmostEqual(sv.variant_value(DATES, START, CUT, "B"), math.log1p(5))
        self.assertEqual(sv.variant_value(DATES, START, CUT, "C"), 4.0)

    def test_no_release_is_zero(self):
        for v in sv.VARIANTS:
            self.assertEqual(sv.variant_value([], START, CUT, v), 0.0)


class PickAndTopTest(unittest.TestCase):
    def test_pick_highest_mean_auc_ties_go_small(self):
        self.assertEqual(sv.pick({0.3: 0.80, 0.5: 0.82, 1.0: 0.81}), 0.5)
        self.assertEqual(sv.pick({0.3: 0.82, 0.5: 0.82, 1.0: 0.81}), 0.3)

    def test_top_stats(self):
        v2 = [f"t{i}" for i in range(400)]
        new = ["t350", "t0", "t1", "t310", "t5"] + [f"t{i}" for i in range(20, 40)]
        got = sv.top_stats(v2, new, top=5, far=300)
        self.assertEqual(got, {"overlap": 2, "from_far": 2})   # t0·t1 겹침, t350·t310 은 300위 밖


if __name__ == "__main__":
    unittest.main()
