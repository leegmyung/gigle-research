"""scripts/full_load.sh — 전체 적재 한 번에 (순서·--from·--dry-run·실패 시 멈춤·매일 실행 기다리기).
실제 DB·스크립트는 안 건드린다: FULL_LOAD_PY·FULL_LOAD_SH 를 받은 인자만 적는 가짜 명령으로 바꿔 돌린다."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "full_load.sh"

ORDER = ["scripts/artist_xref.py --load-pg", "scripts/load_pg.py", "scripts/venue_xref.py --load-pg",
         "scripts/export_lab_data.py", "scripts/key_aliases.py", "scripts/genre_seen.py", "scripts/lab_snapshot.py",
         "scripts/build_app_extras.sh", "scripts/quality_scorecard.py", "scripts/prediction_log.py",
         "scripts/outcome_calendar.py", "scripts/data_checks.py"]

FAKE = """#!/bin/bash
echo "$*" >> "$FAKE_LOG"
case "$*" in *"${FAKE_FAIL:-@@never@@}"*) exit 7 ;; esac
exit 0
"""


class FullLoadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.fake = self.tmp / "fake.sh"
        self.fake.write_text(FAKE, encoding="utf-8")
        self.fake.chmod(0o755)
        self.log = self.tmp / "calls.log"
        self.tsv = self.tmp / "steps.tsv"

    def run_load(self, *args, fail="", extra_env=None, timeout=30):
        env = {**os.environ, "FULL_LOAD_PY": str(self.fake), "FULL_LOAD_SH": str(self.fake),
               "FULL_LOAD_TSV": str(self.tsv), "FULL_LOAD_LOCK": str(self.tmp / "lock.d"),
               "FULL_LOAD_DAILY_PATTERN": "no-such-process-full-load-test", "FULL_LOAD_NOW": "15:00",
               "FAKE_LOG": str(self.log), "FAKE_FAIL": fail, **(extra_env or {})}
        return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=timeout)

    def calls(self):
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def tsv_rows(self):
        lines = self.tsv.read_text(encoding="utf-8").splitlines() if self.tsv.exists() else []
        return [ln.split("\t") for ln in lines[1:]]

    def test_runs_all_steps_in_order_and_records_each(self):
        r = self.run_load()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.calls(), ORDER)
        rows = self.tsv_rows()
        self.assertEqual([row[1] for row in rows],
                         ["artist_xref", "load_pg", "venue_xref", "export_lab_data", "key_aliases", "genre_seen",
                          "lab_snapshot", "build_app_extras", "quality_scorecard", "prediction_log",
                          "outcome_calendar", "data_checks"])
        self.assertTrue(all(row[5] == "ok" for row in rows))
        self.assertTrue(self.tsv.read_text(encoding="utf-8").startswith("run\tstep\tstart\tend\tseconds\tstatus\tcode"))

    def test_dry_run_prints_commands_with_nice_and_runs_nothing(self):
        r = self.run_load("--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls(), [])
        printed = [ln for ln in r.stdout.splitlines() if "nice -n 10" in ln]
        self.assertEqual(len(printed), len(ORDER))
        for line, cmd in zip(printed, ORDER):
            self.assertIn(cmd, line)
        self.assertFalse(self.tsv.exists())

    def test_from_starts_in_the_middle(self):
        r = self.run_load("--from", "export_lab_data")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls(), ORDER[3:])

    def test_stops_at_failing_step_and_says_where(self):
        r = self.run_load(fail="scripts/genre_seen.py")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.calls(), ORDER[:6])                     # 실패한 단계까지만
        out = r.stdout + r.stderr
        self.assertIn("genre_seen", out)
        self.assertIn("--from genre_seen", out)                       # 이어서 돌리는 방법
        last = self.tsv_rows()[-1]
        self.assertEqual((last[1], last[5], last[6]), ("genre_seen", "fail", "7"))

    def test_e2e_is_optional_last_step(self):
        self.run_load("--e2e")
        self.assertEqual(self.calls(), ORDER + ["scripts/e2e_check.sh"])

    def test_unknown_from_step_is_an_error(self):
        r = self.run_load("--from", "nope")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.calls(), [])

    def test_list_shows_step_names(self):
        r = self.run_load("--list")
        self.assertEqual(r.returncode, 0)
        self.assertIn("venue_xref", r.stdout)
        self.assertIn("e2e_check", r.stdout)

    def test_waits_while_daily_run_is_running(self):
        marker = "fulltestdailymarker"
        busy = subprocess.Popen(["bash", "-c", f"sleep 2; : {marker}"])
        try:
            t0 = time.time()
            r = self.run_load("--from", "data_checks",
                              extra_env={"FULL_LOAD_DAILY_PATTERN": marker, "FULL_LOAD_WAIT_SEC": "1"})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertGreaterEqual(time.time() - t0, 1.0)
            self.assertIn("기다림", r.stdout)
            self.assertEqual(self.calls(), ["scripts/data_checks.py"])
        finally:
            busy.wait(timeout=10)

    def test_waits_in_daily_start_window(self):
        r = self.run_load("--from", "data_checks", extra_env={"FULL_LOAD_NOW": "21:01", "FULL_LOAD_WAIT_SEC": "1",
                                                              "FULL_LOAD_MAX_WAIT": "1"})
        self.assertEqual(r.returncode, 3)                             # 기다릴 시간을 넘기면 시작하지 않고 끝
        self.assertEqual(self.calls(), [])

    def test_second_run_waits_for_lock(self):
        lock = self.tmp / "lock.d"
        lock.mkdir()
        (lock / "pid").write_text(str(os.getpid()), encoding="utf-8")   # 살아 있는 프로세스가 잡은 잠금
        r = self.run_load("--from", "data_checks", extra_env={"FULL_LOAD_WAIT_SEC": "1", "FULL_LOAD_MAX_WAIT": "1"})
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
