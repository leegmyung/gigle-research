"""수집기 '성공 실행' 기록 (scripts/run_log.py) — 새 줄이 0개여도 실행 흔적을 남겨 '출처별 마지막 수집' 검사가 본다.

왜: 선정 명단(yjh·sejong·gb)·상상마당 수집기는 새 줄이 없으면 파일을 안 써서, 잘 돈 날도 '마지막 수집 3일 전'으로 보였다
(records/daily_run.log 11-27 '새 행 0개' — 11-28 은 인터넷 끊김으로 진짜 실패).
"""
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build_site_data as bsd  # noqa: E402
import collect_selection as cs  # noqa: E402
import collect_ssm_shows as ssm  # noqa: E402
import data_checks as dc  # noqa: E402
import run_log  # noqa: E402


class RunLogTest(unittest.TestCase):
    def test_record_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "runs.json"
            run_log.record_run("yjh", "raw_kr_selection", 0, day="2026-11-27", path=p)
            run_log.record_run("sejong", "raw_kr_selection", 3, day="2026-11-27", path=p)
            run_log.record_run("yjh", "raw_kr_selection", 0, day="2026-11-29", path=p)
            runs = {r["source"]: r for r in run_log.load_runs(p)}
            self.assertEqual(runs["yjh"], {"date": "2026-11-29", "source": "yjh", "table": "raw_kr_selection",
                                           "rows": 0, "file_ok": True, "ran": True})
            self.assertEqual(runs["sejong"]["date"], "2026-11-27")
            self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["sejong(raw_kr_selection)"]["last_rows"], 3)

    def test_missing_or_broken_file_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "runs.json"
            self.assertEqual(run_log.load_runs(p), [])
            p.write_text("{oops", encoding="utf-8")
            self.assertEqual(run_log.load_runs(p), [])


class SiteDataMergeTest(unittest.TestCase):
    def test_ran_entries_merge_with_file_runs(self):
        runs = [{"date": "2026-11-27", "source": "yjh", "table": "raw_kr_selection", "rows": 0, "file_ok": True,
                 "ran": True},
                {"date": "2026-11-26", "source": "yjh", "table": "raw_kr_selection", "rows": 10, "file_ok": True}]
        merged = {r["date"]: r for r in bsd._merge_runs(runs)}
        self.assertTrue(merged["2026-11-27"]["ran"])
        self.assertEqual(merged["2026-11-27"]["rows"], 0)
        self.assertFalse(merged["2026-11-26"].get("ran", False))

    def test_build_includes_run_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "runs.json"
            run_log.record_run("yjh", "raw_kr_selection", 0, day="2026-11-29", path=log)
            data = bsd.build(Path(tmp), run_log_path=log)
            self.assertIn({"date": "2026-11-29", "source": "yjh", "table": "raw_kr_selection", "rows": 0,
                           "file_ok": True, "ran": True, "prev_rows": None}, data["runs"])


class FreshnessRuleTest(unittest.TestCase):
    TODAY = "2026-11-29"

    def test_successful_zero_row_run_counts(self):
        runs = [{"date": "2026-11-26", "source": "yjh", "table": "raw_kr_selection", "rows": 5},
                {"date": "2026-11-29", "source": "yjh", "table": "raw_kr_selection", "rows": 0, "ran": True}]
        self.assertEqual(dc.check_collect_freshness(runs, self.TODAY).status, "pass")

    def test_empty_file_without_ran_still_stale(self):
        runs = [{"date": "2026-11-20", "source": "b", "table": "raw_press", "rows": 5},
                {"date": "2026-11-29", "source": "b", "table": "raw_press", "rows": 0}]
        self.assertEqual(dc.check_collect_freshness(runs, self.TODAY).status, "fail")

    def test_one_time_sources_are_listed_not_warned(self):
        runs = [{"date": "2026-11-26", "source": "dmz", "table": "raw_kr_selection", "rows": 152},
                {"date": "2026-11-29", "source": "a", "table": "raw_press", "rows": 5}]
        c = dc.check_collect_freshness(runs, self.TODAY)
        self.assertEqual(c.status, "pass")
        self.assertIn("한 번만", c.value)


class CollectorsRecordRunsTest(unittest.TestCase):
    def test_selection_records_zero_row_success_and_not_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            log, state = Path(tmp) / "runs.json", Path(tmp) / "seen.json"
            fail = mock.Mock(side_effect=urllib.error.URLError("no network"))
            with mock.patch.object(cs, "STATE", state), mock.patch.object(cs, "RAW_DIR", Path(tmp)), \
                    mock.patch.object(run_log, "RUN_LOG", log), \
                    mock.patch.object(cs, "collect_yjh", return_value=[]), mock.patch.object(cs, "collect_gb", fail):
                cs.collect("yjh")
                cs.collect("gb")
            got = {r["source"] for r in run_log.load_runs(log)}
            self.assertEqual(got, {"yjh"})

    def test_ssm_network_failure_is_a_warning_not_a_traceback(self):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(ssm, "fetch_all_items", side_effect=urllib.error.URLError("no network")), \
                redirect_stdout(out), redirect_stderr(err):
            code = ssm.main([])
        self.assertEqual(code, 1)
        self.assertIn("⚠️", out.getvalue())

    def test_ssm_records_success_even_with_zero_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "runs.json"
            with mock.patch.object(ssm, "fetch_all_items", return_value=[]), \
                    mock.patch.object(ssm, "STATE", Path(tmp) / "ssm.json"), \
                    mock.patch.object(run_log, "RUN_LOG", log), redirect_stdout(io.StringIO()):
                self.assertEqual(ssm.main([]), 0)
            self.assertEqual([r["source"] for r in run_log.load_runs(log)], ["sangsangmadang"])


if __name__ == "__main__":
    unittest.main()


class RegionalCollectorsRecordRunsTest(unittest.TestCase):
    """지방 공연 수집기도 새 줄 0개인 날 '잘 돈 날'을 남김 (2026-11-29 지방 수집 점검)."""

    def test_regional_gigs_records_success_and_not_failure(self):
        import collect_regional_gigs as crg
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "runs.json"
            ok = lambda at, rep: (rep.append("  누리락 …"), [])[1]                       # noqa: E731
            bad = lambda at, rep: (rep.append("  누리락 1쪽 읽기 실패: x"), [])[1]        # noqa: E731
            with mock.patch.object(run_log, "RUN_LOG", log), mock.patch.object(crg, "RAW_DIR", Path(tmp)), \
                    mock.patch.object(crg, "collect_nurirock", ok), mock.patch.object(crg, "collect_busan", ok), \
                    redirect_stdout(io.StringIO()):
                crg.main([])
            self.assertEqual([r["source"] for r in run_log.load_runs(log)], ["regional"])
            log.unlink()
            with mock.patch.object(run_log, "RUN_LOG", log), mock.patch.object(crg, "RAW_DIR", Path(tmp)), \
                    mock.patch.object(crg, "collect_nurirock", bad), mock.patch.object(crg, "collect_busan", ok), \
                    redirect_stdout(io.StringIO()):
                crg.main([])
            self.assertEqual(run_log.load_runs(log), [])

    def test_kopis_records_success(self):
        import collect_kopis as ck
        self.assertTrue(hasattr(ck, "run_log"))
        src = Path(ck.__file__).read_text(encoding="utf-8")
        self.assertIn('run_log.record_run(SOURCE, "raw_kr_gig"', src)
