"""발매·응모 별도 특징 실험(feature_lab_release) 계산 테스트 — 가상 숫자로."""
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import feature_lab_release as fl  # noqa: E402

C = date(2024, 1, 1)


class FeatureTest(unittest.TestCase):
    def test_releases_last_12_months_before_cutoff_only(self):
        dates = [date(2022, 12, 31), date(2023, 1, 5), date(2023, 6, 1), date(2024, 1, 1), date(2024, 3, 1)]
        self.assertEqual(fl.count_between(dates, date(2023, 1, 1), C), 2)   # 2023-01-05·2023-06-01 (기준일 당일·뒤는 뺌)

    def test_early_stage_points_from_first_release(self):
        self.assertAlmostEqual(fl.early_stage([date(2023, 7, 1)], C), 1 - 6 / 36, places=2)   # 6개월 전 첫 발매
        self.assertEqual(fl.early_stage([date(2019, 1, 1)], C), 0.0)      # 3년 넘음 → 0
        self.assertEqual(fl.early_stage([date(2024, 2, 1)], C), 0.0)      # 기준일 뒤 발매는 모름 → 0
        self.assertEqual(fl.early_stage([], C), 0.0)

    def test_applications_counted_by_month_end(self):
        # 응모 달 마지막 날이 기준일보다 앞서야 기준일에 알 수 있다
        apps = [date(2023, 11, 30), date(2023, 12, 31), date(2023, 5, 31)]
        self.assertEqual(fl.count_before(apps, C), 3)
        self.assertEqual(fl.count_before([date(2024, 1, 31)], C), 0)

    def test_release_and_gig_flag(self):
        self.assertEqual(fl.both_flag([date(2023, 1, 1)], [date(2022, 5, 1)], C, years=3), 1)
        self.assertEqual(fl.both_flag([date(2023, 1, 1)], [], C, years=3), 0)
        self.assertEqual(fl.both_flag([date(2020, 1, 1)], [date(2023, 1, 1)], C, years=3), 0)   # 발매가 3년 창 밖


class LabelTest(unittest.TestCase):
    def test_same_program_hit_removed_only_for_applicants(self):
        rows = [{"team_key": "a", "is_hit": 1, "hit_weight": 1}, {"team_key": "b", "is_hit": 1, "hit_weight": 3},
                {"team_key": "c", "is_hit": 1, "hit_weight": 2}]
        window = {"a": ["hello_rookie"], "b": ["hello_rookie_year", "cj_tuneup"], "c": ["hello_rookie"]}
        out = fl.drop_same_program_hits(rows, applied={"a", "b"}, window_programs=window)
        self.assertEqual([r["is_hit"] for r in out], [0, 1, 1])      # a: 헬로루키뿐 → 뺌 · b: 다른 정답도 있음 · c: 응모 안 함
        self.assertEqual(rows[0]["is_hit"], 1)                        # 원본은 그대로(새 목록을 돌려줌)


class WeightTest(unittest.TestCase):
    def test_standardize_and_add_points(self):
        z = fl.standardize([0.0, 2.0, 4.0])
        self.assertAlmostEqual(sum(z), 0.0)
        self.assertEqual(fl.add_points([1.0, 1.0, 1.0], z, 0.0), [1.0, 1.0, 1.0])
        self.assertGreater(fl.add_points([1.0, 1.0, 1.0], z, 0.5)[2], 1.0)

    def test_constant_feature_gives_zero(self):
        self.assertEqual(fl.standardize([3.0, 3.0]), [0.0, 0.0])


if __name__ == "__main__":
    unittest.main()
