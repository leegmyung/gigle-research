"""festival_outcome_retest: 페스티벌 라인업(config/festival_lineups.json)으로 '큰 페스티벌 본무대 첫 출연'을
시험용 정답으로 만들어 (A 지금 정답 / B 정답 B 추가 / C 같은 행을 낮은 등급으로) 비교하는 도구의 순수 함수."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import festival_outcome_retest as fr  # noqa: E402

CFG = {"festivals": {
    "penta": {"label": "펜타포트", "venue_text": "x", "editions": {
        "2023": {"source_url": "https://x", "days": ["2023-08-04"], "acts": [
            {"name": "가", "day": "2023-08-04", "stage": "", "korean": True},
            {"name": "해외팀", "day": "2023-08-04", "stage": "", "korean": False},
            {"name": "동명", "day": "2023-08-04", "stage": "", "korean": True, "unlinked": True, "name_risk": "x"},
            {"name": "루키", "day": "2023-08-04", "stage": "", "korean": True, "rookie_stage": True},
            {"name": "슈퍼", "day": "2023-08-04", "stage": "", "korean": True}]},
        "2025": {"source_url": "https://x", "days": ["2025-08-01"], "acts": [
            {"name": "가", "day": "2025-08-01", "stage": "", "korean": True},
            {"name": "나", "day": "2025-08-01", "stage": "", "korean": True}]}}},
    "gmf": {"label": "그민페", "venue_text": "x", "editions": {
        "2024": {"source_url": "https://x", "days": ["2024-10-26"], "acts": [
            {"name": "나", "day": "2024-10-26", "stage": "", "korean": True},
            {"name": "아이돌", "day": "2024-10-26", "stage": "", "korean": True},
            {"name": "기성", "day": "2024-10-26", "stage": "", "korean": True},
            {"name": "모름", "day": "2024-10-26", "stage": "", "korean": True}]}}},
    "zandari": {"label": "잔다리", "venue_text": "x", "editions": {
        "2022": {"source_url": "https://x", "days": ["2022-09-02"], "acts": [
            {"name": "다", "day": "2022-09-02", "stage": "", "korean": True}]}}},
}}
TEAMS = {"가": {"first_release": "2021-01-01"}, "나": {"first_release": "2022-05-01"},
         "아이돌": {"first_release": "2023-01-01"}, "기성": {"first_release": "2010-01-01"}, "모름": {"first_release": ""},
         "슈퍼": {"first_release": "2022-01-01"}, "다": {"first_release": "2021-01-01"}}
KEY = {"가": "가", "나": "나", "아이돌": "아이돌", "기성": "기성", "모름": "모름", "슈퍼": "슈퍼", "다": "다",
       "해외팀": "해외팀", "동명": "동명", "루키": "루키"}.get


class AppearancesTest(unittest.TestCase):
    def test_only_big_festivals_korean_linked_main_stage(self):
        apps = fr.appearances(CFG, ("penta", "gmf"), KEY)
        names = sorted({a["team"] for a in apps})
        self.assertEqual(names, ["가", "기성", "나", "모름", "슈퍼", "아이돌"])   # 해외·unlinked·루키 무대·잔다리 없음

    def test_announce_date_review_or_60_days_before(self):
        a = {"team": "가", "festival": "penta", "year": "2023", "day": date(2023, 8, 4)}
        self.assertEqual(fr.announce_date(a, {}), date(2023, 6, 5))
        self.assertEqual(fr.announce_date(a, {("penta", "2023", "가"): date(2023, 5, 1)}), date(2023, 5, 1))


class FirstRowsTest(unittest.TestCase):
    def rows(self, **kw):
        apps = fr.appearances(CFG, ("penta", "gmf"), KEY)
        return fr.first_rows(apps, review_dates={}, teams=TEAMS, excluded={"아이돌"},
                             superrookie={("슈퍼", "2023")}, **kw)

    def test_one_row_per_team_at_first_appearance(self):
        rows, stats = self.rows()
        got = {r["team_key"]: r["announced_date"] for r in rows}
        self.assertEqual(got, {"가": date(2023, 6, 5), "나": date(2024, 8, 27)})
        self.assertEqual(stats["excluded"], 1)          # 아이돌
        self.assertEqual(stats["established"], 1)       # 첫 발매 5년 넘음
        self.assertEqual(stats["unknown_release"], 1)   # 첫 발매 모름 → 세지 않음 (지금 정답 규칙과 같음)
        self.assertEqual(stats["superrookie_same_year"], 1)

    def test_grade_weight(self):
        rows, _ = self.rows()
        b = [fr.outcome_record(r, "B") for r in rows]
        c = [fr.outcome_record(r, "C") for r in rows]
        self.assertEqual({o["weight"] for o in b}, {1})
        self.assertEqual({o["weight"] for o in c}, {0.5})
        self.assertTrue(all(o["counted"] for o in b))
        self.assertEqual(b[0]["program"], fr.PROGRAM)


class BootstrapTest(unittest.TestCase):
    PER = {"2024-01-01": {"a": (3.0, 1.0), "b": (2.0, 0.0), "c": (1.0, 0.0), "d": (0.5, 1.0), "e": (0.1, 0.0)}}

    def test_identical_variants_zero_diff(self):
        res = fr.paired_bootstrap({"A": self.PER, "B": self.PER}, base="A", reps=50, seed=1)
        self.assertEqual(res["B"]["diff"], (0.0, 0.0, 0.0))
        lo, hi = res["A"]["ci"]
        self.assertLessEqual(lo, res["A"]["mean"])
        self.assertGreaterEqual(hi, res["A"]["mean"])

    def test_point_auc(self):
        # 정답 a(3.0)는 아닌 팀 3개 모두보다 위, 정답 d(0.5)는 e(0.1)만 이김 → (1 + 1/3) / 2
        self.assertAlmostEqual(fr.mean_auc(self.PER), (1 + 1 / 3) / 2)


if __name__ == "__main__":
    unittest.main()


try:
    import numpy  # noqa: F401
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


@unittest.skipUnless(HAS_NUMPY, "numpy 필요 (.venv)")
class GridEvalTest(unittest.TestCase):
    """행렬 채점(grid_eval)이 score_tune.evaluate 와 같은 앱 순서 AUC·상위 50 적중을 내는지."""

    def test_matches_score_tune(self):
        import random
        import score_tune as st
        rng = random.Random(0)
        data = {}
        for c in ("2024-01-01", "2024-07-01"):
            rows = []
            for i in range(120):
                hit = rng.random() < 0.15
                rows.append({"team_key": f"t{i}", "n_branch": rng.randint(1, 3), "best_stage": rng.randint(0, 3),
                             "peer_selected": rng.randint(0, 1), "dmz": 0, "gigs_1y": rng.randint(0, 20),
                             "outlets": rng.randint(0, 5), "recent180": rng.randint(0, 9), "venues": rng.randint(0, 6),
                             "peer_winner": rng.randint(0, 1), "context_outlets": rng.randint(0, 2), "collab_est": 0,
                             "is_hit": int(hit), "hit_weight": rng.choice((1, 2, 3)) if hit else 0,
                             "last_seen": f"2023-{rng.randint(1, 12):02d}-01"})
            data[c] = rows
        grid = [{k: rng.choice(v) for k, v in st.GRID.items()} for _ in range(6)]
        auc, hits = fr.grid_eval(data, grid, chunk=4)
        ties = st.data_ties(data)
        for i, w in enumerate(grid):
            e = st.evaluate(data, w, ties)
            for c in data:
                self.assertAlmostEqual(auc[c][i], e[c]["auc"], places=12)
                self.assertEqual(int(hits[c][i]), e[c]["hits50"])


class SummaryJsonTest(unittest.TestCase):
    """두 번째 검증 지표(페스티벌 판) 공개 결과 docs/data/festival_validation.json — 숫자만, 두 판 나란히."""

    RUN = {"mean_v2": 0.868, "mean_pick": 0.884, "mean_gigs": 0.836, "hits50_v2": 32, "hits20_v2": 21, "pos": 111, "n": 24752}
    RUN_F = {"mean_v2": 0.860, "mean_pick": 0.888, "mean_gigs": 0.856, "hits50_v2": 21, "hits20_v2": 16, "pos": 99, "n": 24919}
    BOOT = {"A": {"mean": 0.856, "ci": (0.82, 0.889)}, "B": {"mean": 0.84, "ci": (0.81, 0.87), "diff": (-0.016, -0.032, -0.0)},
            "C": {"mean": 0.85, "ci": (0.81, 0.88), "diff": (-0.005, -0.011, -0.001)}}
    BOOT_F = {"v2": {"mean": 0.84, "ci": (0.798, 0.877), "diff": (0.036, -0.008, 0.084)}, "gigs": {"mean": 0.80, "ci": (0.75, 0.85)}}

    def test_two_boards_side_by_side(self):
        runs = {"A": self.RUN, "B": {**self.RUN, "mean_v2": 0.854}, "C": {**self.RUN, "mean_v2": 0.863}, "F": self.RUN_F}
        stats = {"counted": 91, "appearances": 1006, "teams_first": 424, "excluded": 22, "established": 100,
                 "unknown_release": 211, "superrookie_same_year": 33, "brand_new": ["a"] * 35, "earlier": ["b"] * 17,
                 "already_answered": ["c"] * 39, "by_festival": {"penta": 26}}
        out = fr.summary_json(runs, self.BOOT, self.BOOT_F, stats, data_end="2026-11-29", reps=1000)
        self.assertEqual(out["awards"]["auc_v2"], 0.868)
        self.assertEqual(out["awards"]["auc_cv"], 0.884)
        self.assertEqual(out["festival"]["auc_v2"], 0.860)
        self.assertEqual(out["festival"]["auc_gigs"], 0.856)
        self.assertEqual(out["festival"]["v2_minus_gigs"], [0.036, -0.008, 0.084])
        self.assertEqual(out["festival"]["ci"], [0.798, 0.877])
        self.assertEqual(out["answers"]["teams"], 91)
        self.assertEqual(out["answers"]["brand_new"], 35)
        self.assertEqual(out["mixed"]["C"]["diff"], [-0.005, -0.011, -0.001])
        self.assertEqual(out["data_end"], "2026-11-29")
        self.assertNotIn("brand_new_examples", out["answers"])          # 팀 이름 목록은 공개 파일에 안 넣음
        self.assertIn("festival_outcome_test_2026-11-29.md", out["doc"])
