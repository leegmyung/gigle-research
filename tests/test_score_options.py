"""점수 후보 종합 비교(score_options) — 순수 계산 부분 테스트."""
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import score_options as so  # noqa: E402


class RookieStageTest(unittest.TestCase):
    def test_title_pattern(self):
        for t in ("오픈마이크 열린회로", "홍대우주정거장 OPEN MIC 공연", "루키 스테이지", "BUSAN ROCKING ROOKIE SHOW",
                  "신인 발굴 공연", "Open Mic."):
            self.assertTrue(so.is_rookie_title(t), t)
        for t in ("정기 공연", "Mic Check 라이브", "브루키 단독"):
            self.assertFalse(so.is_rookie_title(t), t)

    def test_raw_rows_to_team_dates_with_alias(self):
        rows = [{"title": "오픈마이크", "artist_text": "아더 (0ther)", "gig_date": "2023-05-01"},
                {"title": "오픈마이크", "artist_text": "0ther", "gig_date": "2023-06-01"},
                {"title": "단독 공연", "artist_text": "칩 포스트 갱", "gig_date": "2023-05-01"}]
        got = so.rookie_team_dates(rows, {"0ther": "아더"})
        self.assertEqual(got, {("아더", "2023-05-01"), ("아더", "2023-06-01")})

    def test_counts_only_before_cutoff_within_years(self):
        gigs = [("a", date(2022, 1, 1), "v"), ("a", date(2023, 12, 1), "v"), ("a", date(2024, 2, 1), "v"),
                ("b", date(2023, 1, 1), "v"), ("a", date(2019, 1, 1), "v")]
        rookie = {("a", "2022-01-01"), ("a", "2023-12-01"), ("a", "2024-02-01"), ("a", "2019-01-01")}
        self.assertEqual(so.rookie_counts(gigs, rookie, date(2024, 1, 1), years=3), {"a": 2})


class WeightTest(unittest.TestCase):
    def test_recommended_merged_over_v2(self):
        v2 = {"w_branch": 1.0, "w_winner": 2.0, "w_peer": 0.0}
        self.assertEqual(so.merged_weights(v2, {"w_winner": 0, "w_peer": 1, "w_unknown": 5}),
                         {"w_branch": 1.0, "w_winner": 0.0, "w_peer": 1.0})

    def test_pick_weight_needs_strict_gain(self):
        self.assertEqual(so.pick_weight({0.0: 0.80, 0.3: 0.81, 1.0: 0.805}), 0.3)
        self.assertEqual(so.pick_weight({0.0: 0.80, 0.3: 0.80}), 0.0)


def _res(all_d, all_lo, un_d, un_lo, fest_d, fest_lo, hits=0):
    return {"award": {"all_10": {"auc_diff": all_d, "auc_diff_ci": (all_lo, all_d + 0.02), "hits_diff": hits},
                      "unseen_4": {"auc_diff": un_d, "auc_diff_ci": (un_lo, un_d + 0.03), "hits_diff": 0}},
            "festival": {"all_10": {"auc_diff": fest_d, "auc_diff_ci": (fest_lo, fest_d + 0.02), "hits_diff": 0}}}


class ComboTest(unittest.TestCase):
    def test_combos_unique_and_only_from_kept(self):
        self.assertEqual(so.combos_for(["b", "d"]), {"b+d": ["b", "d"]})
        self.assertEqual(so.combos_for(["a", "b", "d"]), {"a+b+d": ["a", "b", "d"], "a+b": ["a", "b"], "b+d": ["b", "d"]})
        self.assertEqual(so.combos_for(["b"]), {})


class VerdictTest(unittest.TestCase):
    def test_buckets(self):
        self.assertEqual(so.verdict(_res(0.03, 0.01, 0.02, 0.005, 0.01, -0.01)), "now")          # 둘 다 구간 0 위, 페스티벌 안 나빠짐
        self.assertEqual(so.verdict(_res(0.03, 0.01, 0.02, -0.01, 0.0, -0.02)), "later")         # 안 본 기준일 구간이 0을 지남
        self.assertEqual(so.verdict(_res(-0.01, -0.03, 0.01, -0.02, 0.0, -0.01)), "drop")        # 전체가 나빠짐
        self.assertEqual(so.verdict(_res(0.03, 0.01, 0.02, 0.005, -0.03, -0.05)), "later")       # 페스티벌 판이 분명히 나빠짐
        self.assertEqual(so.verdict(_res(0.01, -0.01, -0.03, -0.06, 0.0, -0.01)), "drop")        # 안 본 기준일에서 분명히 나빠짐


class RenderTest(unittest.TestCase):
    def test_table_row(self):
        res = {"label": "트랙제로 발굴", "risk": "많이 실어 구분력 흐림", "weights": {},
               **_res(0.012, -0.004, 0.02, 0.001, 0.005, -0.01, hits=3)}
        res["award"]["all_10"].update({"new_hits": 59, "v2_hits": 56})
        line = so.table_row("a", res)
        self.assertIn("트랙제로 발굴", line)
        self.assertIn("+0.012 [−0.004, +0.032]", line)
        self.assertIn("56 → 59", line)
        self.assertIn("많이 실어", line)


if __name__ == "__main__":
    unittest.main()


class NotesTest(unittest.TestCase):
    """사람 해석은 docs/score_options_notes.md 에 따로 두고, 자동 문서는 그 내용을 붙이기만 한다(덮어쓰지 않음)."""

    def test_notes_section_embeds_file_text(self):
        sec = so.notes_section("## 4. 사람이 읽은 해석\n\n한 줄: 테스트")
        self.assertIn("한 줄: 테스트", sec)
        self.assertIn("score_options_notes.md", sec)

    def test_missing_notes(self):
        self.assertIn("아직 없음", so.notes_section(""))

    def test_notes_path_separate_from_doc(self):
        self.assertNotEqual(so.NOTES, so.DOC)
        self.assertEqual(so.PROMO_SUMMARY.name, "pending_promotion.json")
