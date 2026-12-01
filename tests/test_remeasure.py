"""성적 재측정 한 번에(remeasure) · 문서 숫자 자동 정렬(sync_score_lines) 테스트."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import remeasure as rm  # noqa: E402
import sync_score_lines as ss  # noqa: E402


class StepsTest(unittest.TestCase):
    def test_order(self):
        names = [s.name for s in rm.STEPS]
        self.assertEqual(names, ["validation_expand", "festival_outcome_retest", "score_review", "score_leak_audit",
                                 "score_model", "score_options", "score_options_promotion", "prediction_log", "sync_score_lines"])
        self.assertTrue(rm.STEPS[names.index("score_leak_audit")].slow)
        self.assertNotIn("--freeze", " ".join(rm.STEPS[names.index("prediction_log")].args))   # 채점만

    def test_continue_after_failure_and_skip_slow(self):
        calls = []

        def runner(step):
            calls.append(step.name)
            return 1 if step.name == "score_review" else 0

        res = rm.run_steps(rm.STEPS, runner, skip_slow=True)
        self.assertNotIn("score_leak_audit", calls)                 # 느린 단계 건너뜀
        self.assertIn("prediction_log", calls)                      # 실패 뒤에도 계속
        by = {r["name"]: r["status"] for r in res}
        self.assertEqual((by["score_review"], by["score_leak_audit"], by["score_model"]), ("fail", "skip", "ok"))
        line = rm.summary_line(res)
        self.assertIn("실패 1", line)
        self.assertIn("score_review", line)
        self.assertIn("건너뜀 1", line)


def _write(d: Path, name: str, obj) -> None:
    (d / name).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def _fixture(d: Path, award=0.841, now=("a+b",)):
    data, lab = d / "docs" / "data", d / "docs" / "lab" / "data"
    data.mkdir(parents=True)
    lab.mkdir(parents=True)
    _write(lab, "meta.json", {"rows": {"signals": 117872, "teams": 31163, "outcomes": 1381}})
    _write(data, "festival_validation.json", {"awards": {"auc_v2": award, "auc_cv": 0.8526},
                                              "festival": {"auc_v2": 0.8622, "auc_cv": 0.8786, "v2_minus_gigs": [0.048, 0.006, 0.09]}})
    _write(data, "validation_expand.json", {
        "all_10": {"positives": 281, "scorers": {"v2": {"auc": 0.830, "hits": 61}},
                   "pairs": {"v2_vs_gigs_only": {"auc_diff": 0.075}}},
        "early_4_unseen": {"positives": 126, "scorers": {"v2": {"auc": 0.813, "hits": 28}}, "pairs": {}},
        "original_6": {"positives": 155, "scorers": {"v2": {"auc": 0.841, "hits": 33}}, "pairs": {}}})
    _write(data, "score_review.json", {"mean_default": 0.8413, "mean_pick": 0.8526, "wins": 4})
    _write(data, "score_leak_audit.json", {"base": {"auc_v2": 0.8413}, "D_untargeted_debut": {"auc_v2": 0.8172, "auc_cv": 0.8313}})
    _write(data, "score_options.json", {"results": {k: {"label": k, "verdict": "now" if k in now else "later"} for k in ("a", "b", "a+b")}})


class SnapshotTest(unittest.TestCase):
    def test_snapshot_reads_jsons(self):
        with tempfile.TemporaryDirectory() as d:
            _fixture(Path(d))
            snap = rm.snapshot(Path(d))
        self.assertEqual(snap["metrics"]["award_v2"], 0.841)
        self.assertEqual(snap["metrics"]["expand_unseen4"], 0.813)
        self.assertEqual(snap["metrics"]["same_basis_cv"], 0.8313)
        self.assertEqual(snap["metrics"]["outcomes"], 1381)
        self.assertEqual(snap["verdicts"]["options:a+b"], "now")

    def test_expand_reads_base_scorer_v3_and_new_metrics(self):
        """validation_expand.json 에 base(v3)가 있으면 그 점수를 읽고, v3 − v2 차이도 뜬다 (2026-12-01)."""
        with tempfile.TemporaryDirectory() as d:
            _fixture(Path(d))
            path = Path(d) / "docs" / "data" / "validation_expand.json"
            ve = json.loads(path.read_text(encoding="utf-8"))
            ve["all_10"].update({"base": "v3", "scorers": {"v3": {"auc": 0.84, "hits": 66}, "v2": {"auc": 0.803, "hits": 61}},
                                 "pairs": {"v3_vs_gigs_only": {"auc_diff": 0.09}, "v3_vs_v2": {"auc_diff": 0.037}}})
            ve["early_4_unseen"].update({"base": "v3", "scorers": {"v3": {"auc": 0.81}, "v2": {"auc": 0.785}},
                                         "pairs": {"v3_vs_v2": {"auc_diff": 0.025}}})
            path.write_text(json.dumps(ve), encoding="utf-8")
            m = rm.snapshot(Path(d))["metrics"]
        self.assertEqual((m["expand_all10"], m["expand_hits"], m["expand_minus_gigs"]), (0.84, 66, 0.09))
        self.assertEqual((m["expand_v3_minus_v2"], m["expand_unseen4_v3_minus_v2"]), (0.037, 0.025))
        self.assertEqual(m["expand_orig6"], 0.841)   # base 표시가 없는 옛 판은 v2 그대로 읽음

    def test_missing_files_are_blank(self):
        with tempfile.TemporaryDirectory() as d:
            snap = rm.snapshot(Path(d))
        self.assertIsNone(snap["metrics"]["award_v2"])

    def test_diff_doc(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            _fixture(d / "before", award=0.859, now=("a+b",))
            _fixture(d / "after", award=0.841, now=())
            text = rm.render_diff(rm.snapshot(d / "before"), rm.snapshot(d / "after"),
                                  [{"name": "score_review", "status": "ok", "seconds": 3.0}], "2026-11-29")
        self.assertIn("| 수상·선정 판 v3 | 0.859 | 0.841 | −0.018 |", text)   # 2026-12-01부터 기본 점수 = v3
        self.assertIn("a+b", text)
        self.assertIn("바뀜", text)            # '지금 바꿀 것' 판정이 유지되지 않음
        self.assertIn("score_review", text)


class SyncTest(unittest.TestCase):
    def test_fill_markers(self):
        text = "성적 <!--score:award_v2-->0.859<!--/score--> · 확대 <!--score:expand_all10-->0.852<!--/score--> · <!--score:nope-->x<!--/score-->"
        out, changed, missing = ss.fill(text, {"award_v2": 0.8413, "expand_all10": 0.8302})
        self.assertEqual(out, "성적 <!--score:award_v2-->0.841<!--/score--> · 확대 <!--score:expand_all10-->0.830<!--/score--> · <!--score:nope-->x<!--/score-->")
        self.assertEqual((changed, missing), (2, ["nope"]))

    def test_integers_with_commas(self):
        out, _, _ = ss.fill("<!--score:signals-->1<!--/score-->", {"signals": 117872})
        self.assertEqual(out, "<!--score:signals-->117,872<!--/score-->")


class ShellTest(unittest.TestCase):
    def test_wrapper_calls_python(self):
        sh = (ROOT / "scripts" / "remeasure_all.sh").read_text(encoding="utf-8")
        self.assertIn("scripts/remeasure.py", sh)
        self.assertIn('"$@"', sh)


if __name__ == "__main__":
    unittest.main()


class FestivalMetricsTest(unittest.TestCase):
    def test_festival_interval_and_baseline(self):
        with tempfile.TemporaryDirectory() as d:
            _fixture(Path(d))
            m = rm.snapshot(Path(d))["metrics"]
        self.assertEqual((m["festival_minus_gigs_lo"], m["festival_minus_gigs_hi"]), (0.006, 0.09))
        self.assertIsNone(m["festival_gigs"])     # 고정 자료에 없음 → 빈칸
