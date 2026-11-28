"""검증 대기 출처를 '발굴'로 바꿨을 때의 확대 검증 (score_options.py --promotion, 2026-11-29).

승격 후보(공연:regional·큐레이션:trackzero)와 KOPIS 소형 공연을 메모리에서만 발굴 신호로 바꿔 v2와 같은 표로 비교한다.
결과 문서는 docs/pending_promotion_2026-11-29.md (score_options 본 문서·4절 사람 해석은 건드리지 않음).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import score_options as so  # noqa: E402


def _res(d, lo):
    m = {"auc_diff": d, "auc_diff_ci": (lo, d + 0.02), "v2_auc": 0.8, "new_auc": 0.8 + d, "v2_pos": 100, "new_pos": 110,
         "v2_hits": 50, "new_hits": 52}
    return {"award": {"all_10": dict(m), "unseen_4": dict(m), "original_6": dict(m)},
            "festival": {"all_10": dict(m), "unseen_4": dict(m), "original_6": dict(m)}}


class PromotionSetupTest(unittest.TestCase):
    def test_promotions_and_sets(self):
        self.assertEqual(set(so.PROMOTIONS), {"r", "t", "k"})
        self.assertIn("program = 'small'", so.PROMOTIONS["k"][1])
        self.assertEqual(so.PROMO_SETS["r+t+k"], ["r", "t", "k"])
        self.assertIn("r", so.PROMO_SETS)

    def test_promotion_sql(self):
        sql = so.promotion_sql(["r", "k"])
        self.assertEqual(len(sql), 2)
        self.assertTrue(all(s.startswith("UPDATE signals SET role = 'discovery' WHERE ") for s in sql))
        self.assertIn("source = 'regional'", sql[0])
        self.assertIn("source = 'kopis' AND program = 'small'", sql[1])


class PromotionRenderTest(unittest.TestCase):
    def test_render_has_both_boards_unseen_and_no_human_section(self):
        out = {"data_end": "2026-11-29", "reps": 10, "positives": {"award": 213, "festival": 90},
               "results": {k: {"label": so.PROMO_LABELS[k], "risk": "r", "weights": {}, "verdict": "later", **_res(0.01, -0.01)}
                           for k in so.PROMO_SETS}}
        md = so.render_promotion(out)
        self.assertIn("수상·선정 판", md)
        self.assertIn("페스티벌", md)
        self.assertIn("안 본 기준일", md)
        self.assertIn("제안만", md)
        self.assertNotIn("## 4.", md)
        for k in so.PROMO_SETS:
            self.assertIn(so.PROMO_LABELS[k], md)


if __name__ == "__main__":
    unittest.main()
