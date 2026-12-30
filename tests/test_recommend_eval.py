"""취향 추천 평가(recommend_eval) 테스트 — 새로 같이 선 팀 쌍, Recall@K, MAP@K, 페스티벌 반쪽, 기준선 점수."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import recommend_eval as re_  # noqa: E402


def ev(i, date, teams, venue="V"):
    return {"id": f"ev:{i}", "kind": "event", "date": date, "teams": teams, "venue": venue}


class PairsTest(unittest.TestCase):
    def test_co_stage(self):
        partners = re_.co_stage([ev(1, "2026-01-01", ["a", "b", "c"])])
        self.assertEqual(partners["a"], {"b", "c"})

    def test_new_pairs_only_first_time_after_cutoff_and_known_teams(self):
        train = [ev(1, "2026-01-01", ["a", "b"])]
        test = [ev(2, "2026-08-01", ["a", "b", "c"]), ev(3, "2026-08-02", ["a", "z"])]
        targets = re_.new_pair_targets(train, test, known={"a", "b", "c"})
        self.assertEqual(targets, {"a": {"c"}, "b": {"c"}, "c": {"a", "b"}})     # a-b 는 이미 같이 섰고, z 는 학습에 없음


class MetricTest(unittest.TestCase):
    def test_recall(self):
        self.assertEqual(re_.recall_at_k([1, 2, 3], {2, 9}, 3), 0.5)
        self.assertEqual(re_.recall_at_k([1, 2], {1, 2, 3, 4}, 2), 1.0)        # 분모는 min(정답 수, K)

    def test_average_precision(self):
        self.assertAlmostEqual(re_.ap_at_k([1, 5, 2], {1, 2}, 3), (1 / 1 + 2 / 3) / 2)
        self.assertEqual(re_.ap_at_k([5, 6], {1}, 2), 0.0)

    def test_rank_excludes(self):
        self.assertEqual(re_.rank(np.array([0.1, 0.9, 0.5, 0.8]), {1}, 2), [3, 2])


class FestivalTest(unittest.TestCase):
    def test_halves_deterministic_and_known_only(self):
        fest = [{"id": "fest:x:2026", "kind": "festival", "date": "2026-08-01", "teams": list("abcdefgz")}]
        h1 = re_.festival_halves(fest, known=set("abcdefg"), seed=1)
        h2 = re_.festival_halves(fest, known=set("abcdefg"), seed=1)
        self.assertEqual(h1, h2)
        q, hidden = h1[0]
        self.assertEqual(set(q) | set(hidden), set("abcdefg"))
        self.assertFalse(set(q) & set(hidden))

    def test_small_lineup_skipped(self):
        fest = [{"id": "f", "kind": "festival", "date": "2026-08-01", "teams": list("abc")}]
        self.assertEqual(re_.festival_halves(fest, known=set("abc"), seed=1), [])


class ScorerTest(unittest.TestCase):
    def setUp(self):
        self.index = {"a": 0, "b": 1, "c": 2, "d": 3}

    def test_vector_scorer_cosine_mean(self):
        vec = np.array([[1, 0], [0.9, 0.1], [0, 1], [-1, 0]], dtype=float)
        s = re_.VectorScorer(vec).scores([0])
        self.assertEqual(int(np.argmax(np.where(np.arange(4) == 0, -9, s))), 1)

    def test_popularity(self):
        s = re_.PopularityScorer(np.array([1, 5, 3, 0])).scores([0])
        self.assertEqual(re_.rank(s, {0}, 2), [1, 2])

    def test_genre_prefers_same_genre_then_popular(self):
        s = re_.GenreScorer(["록", "힙합", "록", "록"], np.array([1, 9, 2, 5])).scores([0])
        self.assertEqual(re_.rank(s, {0}, 3), [3, 2, 1])

    def test_venue_overlap(self):
        venues = [{"FF", "빵"}, {"롤링홀"}, {"FF"}, {"FF", "빵"}]
        s = re_.VenueScorer(venues, np.array([1, 9, 1, 1])).scores([0])
        self.assertEqual(re_.rank(s, {0}, 2), [3, 2])


class HybridTest(unittest.TestCase):
    def test_adds_scaled_second_score(self):
        class Fixed:
            def __init__(self, v): self.v = np.array(v, dtype=float)
            def scores(self, q): return self.v
        s = re_.HybridScorer(Fixed([0.5, 0.1, 0.0]), Fixed([0, 4, 2]), weight=1.0).scores([0])
        self.assertTrue(np.allclose(s, [0.5, 1.1, 0.5]))


class EvaluateTest(unittest.TestCase):
    def test_pairs_segmented_by_record_count(self):
        index = {"a": 0, "b": 1, "c": 2}
        targets = {"a": {"b"}, "c": {"b"}}
        scorer = re_.VectorScorer(np.array([[1, 0], [1, 0], [0, 1]], dtype=float))
        out = re_.evaluate_pairs(scorer, targets, index, known_partners={}, counts=np.array([5, 1, 1]), k=1)
        self.assertEqual(out["all"]["n"], 2)
        self.assertEqual(out["many"]["recall"], 1.0)     # a(기록 5건): b 를 맞힘
        self.assertEqual(out["few"]["n"], 1)             # c(기록 1건)

    def test_festival_map(self):
        index = {"a": 0, "b": 1, "c": 2, "d": 3}
        scorer = re_.VectorScorer(np.array([[1, 0], [1, 0.1], [0, 1], [0.1, 1]], dtype=float))
        m = re_.evaluate_festival(scorer, [(["a"], ["b"])], index, k=2)
        self.assertEqual(m, {"map": 1.0, "n": 1})


if __name__ == "__main__":
    unittest.main()
