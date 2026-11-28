"""validation_expand (정답 확대 검증 — 팀 묶음 부트스트랩·기준선 비교) 계산 테스트 — 가상 숫자로."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import validation_expand as ve  # noqa: E402


class WeightedAucTest(unittest.TestCase):
    def test_perfect_and_reversed_order(self):
        # 순위 순서(위 → 아래)로 정렬된 행: 정답이 모두 위면 1, 모두 아래면 0
        pos_w = np.array([2.0, 1.0, 0.0, 0.0])
        counts = np.ones(4)
        self.assertAlmostEqual(ve.weighted_auc(pos_w, counts), 1.0)
        self.assertAlmostEqual(ve.weighted_auc(pos_w[::-1].copy(), counts), 0.0)

    def test_grade_weight_and_counts(self):
        # 정답 A(가중 2)는 맨 위, 정답 B(가중 1)는 비정답 둘 사이 → (2·2 + 1·1) / (3·2) = 5/6
        pos_w = np.array([2.0, 0.0, 1.0, 0.0])
        self.assertAlmostEqual(ve.weighted_auc(pos_w, np.ones(4)), 5 / 6)
        # 두 번째 비정답을 두 번 뽑으면(부트스트랩 횟수 2) 쌍의 무게도 2배: (2·3 + 1·2) / (3·3) = 8/9
        self.assertAlmostEqual(ve.weighted_auc(pos_w, np.array([1, 1, 1, 2.0])), 8 / 9)

    def test_no_positive_or_negative_gives_nan(self):
        self.assertTrue(np.isnan(ve.weighted_auc(np.zeros(3), np.ones(3))))
        self.assertTrue(np.isnan(ve.weighted_auc(np.ones(3), np.ones(3))))


class TopKTest(unittest.TestCase):
    def test_counts_hits_in_first_k_copies(self):
        is_hit = np.array([1, 0, 1, 1])
        self.assertEqual(ve.top_k_hits(is_hit, np.ones(4), 2), 1)
        # 맨 위 정답이 세 번 뽑히면 상위 2자리를 다 차지
        self.assertEqual(ve.top_k_hits(is_hit, np.array([3, 1, 1, 1]), 2), 2)
        # 뽑히지 않은(0번) 행은 건너뜀
        self.assertEqual(ve.top_k_hits(is_hit, np.array([0, 1, 1, 0]), 2), 1)


class RandomBaselineTest(unittest.TestCase):
    def test_expected_hits_and_tail_probability(self):
        self.assertAlmostEqual(ve.random_top_k_expected(n=1000, pos=10, k=50), 0.5)
        # 1,000팀 중 정답 10팀일 때 상위 50에 5팀 이상 들 확률은 아주 작다
        self.assertLess(ve.random_top_k_pvalue(n=1000, pos=10, k=50, hits=5), 0.001)
        self.assertAlmostEqual(ve.random_top_k_pvalue(n=1000, pos=10, k=50, hits=0), 1.0)


class ClusterBootstrapTest(unittest.TestCase):
    def _data(self):
        # 기준일 2개, 같은 팀이 두 기준일에 다시 나옴
        return {
            "c1": {"teams": np.array([0, 1, 2, 3]), "pos_w": np.array([2.0, 0, 1.0, 0]),
                   "is_hit": np.array([1, 0, 1, 0])},
            "c2": {"teams": np.array([0, 2, 4]), "pos_w": np.array([0, 1.0, 0]), "is_hit": np.array([0, 1, 0])},
        }

    def test_same_seed_same_result_and_point_inside_interval(self):
        a = ve.cluster_bootstrap(self._data(), n_teams=5, reps=200, k=1, seed=7)
        b = ve.cluster_bootstrap(self._data(), n_teams=5, reps=200, k=1, seed=7)
        self.assertEqual(a["auc_ci"], b["auc_ci"])
        self.assertLessEqual(a["auc_ci"][0], a["auc"])
        self.assertGreaterEqual(a["auc_ci"][1], a["auc"])

    def test_mean_auc_is_average_over_cutoffs(self):
        res = ve.cluster_bootstrap(self._data(), n_teams=5, reps=10, k=1, seed=1)
        self.assertAlmostEqual(res["auc"], (5 / 6 + 0.5) / 2)
        self.assertEqual(res["hits"], 1)          # 상위 1: c1 맨 위 정답 1 + c2 맨 위 비정답 0
        self.assertEqual(set(res["by_cutoff"]), {"c1", "c2"})


class PairedDiffTest(unittest.TestCase):
    def test_identical_scorers_difference_zero(self):
        data = ClusterBootstrapTest()._data()
        res = ve.paired_difference(data, data, n_teams=5, reps=100, k=1, seed=3)
        self.assertEqual(res["auc_diff"], 0.0)
        self.assertEqual(res["auc_diff_ci"], (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
