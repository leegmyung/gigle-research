"""run_timed.sh: 매일 실행 단계 하나를 감싸 이름·시작·끝·걸린 초·종료 코드를 records/daily_run_steps.tsv 에 쌓는다.
--limit 초(넘으면 묶음째 끄고 124), --skip-after HH:MM(그 시각이 지났으면 건너뜀 — 자정 넘김 막기)."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "run_timed.sh"
HEADER = "day\tname\tstart\tend\tseconds\tcode\tnote"


def run(args, tsv: Path, **env):
    return subprocess.run([os.environ.get("RUN_TIMED_BASH", "bash"), str(SCRIPT), *args], capture_output=True, text=True, timeout=60,
                          env={**os.environ, "RUN_TIMED_TSV": str(tsv), "RUN_TIMED_DAY": "2026-11-29", **env})


def rows(tsv: Path):
    return [line.split("\t") for line in tsv.read_text(encoding="utf-8").splitlines()]


class RunTimedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tsv = Path(self.tmp.name) / "steps.tsv"

    def tearDown(self):
        self.tmp.cleanup()

    def test_records_and_passes_through(self):
        p = run(["kopis", "sh", "-c", "echo 출력; echo 오류 >&2; exit 3"], self.tsv)
        self.assertEqual(p.returncode, 3, "명령의 종료 코드를 그대로 돌려줌 (daily_run 의 || echo 가 그대로 동작)")
        self.assertIn("출력", p.stdout)
        self.assertIn("오류", p.stderr)
        r = rows(self.tsv)
        self.assertEqual("\t".join(r[0]), HEADER)
        day, name, start, end, secs, code, note = r[1]
        self.assertEqual((day, name, code, note), ("2026-11-29", "kopis", "3", ""))
        self.assertRegex(start, r"^\d\d:\d\d:\d\d$")
        self.assertRegex(end, r"^\d\d:\d\d:\d\d$")
        self.assertTrue(secs.isdigit())

    def test_header_once(self):
        run(["a", "true"], self.tsv)
        run(["b", "true"], self.tsv)
        r = rows(self.tsv)
        self.assertEqual([x[1] for x in r], ["name", "a", "b"])

    def test_limit_kills_whole_group(self):
        marker = "31.73"   # 이 시간만큼 자는 손자 프로세스가 남지 않아야 함
        t0 = time.monotonic()
        p = run(["--limit", "1", "slow", "sh", "-c", f"sleep {marker} & sleep {marker}; wait"], self.tsv)
        self.assertEqual(p.returncode, 124)
        self.assertLess(time.monotonic() - t0, 15)
        r = rows(self.tsv)[-1]
        self.assertEqual((r[1], r[5]), ("slow", "124"))
        self.assertIn("limit 1s", r[6])
        time.sleep(0.5)
        left = subprocess.run(["pgrep", "-f", f"sleep {marker}"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(left, "", "시간 초과 뒤 손자 프로세스까지 꺼짐")

    def test_limit_not_hit(self):
        p = run(["--limit", "30", "fast", "sh", "-c", "exit 0"], self.tsv)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(rows(self.tsv)[-1][5], "0")

    def test_skip_after(self):
        flag = Path(self.tmp.name) / "ran"
        p = run(["--skip-after", "22:45", "itunes", "touch", str(flag)], self.tsv, RUN_TIMED_NOW="22:50")
        self.assertEqual(p.returncode, 0)
        self.assertFalse(flag.exists(), "건너뛰면 명령을 안 돌림")
        self.assertIn("건너뜀", p.stdout)
        r = rows(self.tsv)[-1]
        self.assertEqual((r[1], r[5]), ("itunes", "skip"))
        self.assertIn("skip-after 22:45", r[6])

    def test_skip_after_midnight_counts_as_late(self):
        flag = Path(self.tmp.name) / "ran"
        run(["--skip-after", "22:45", "x", "touch", str(flag)], self.tsv, RUN_TIMED_NOW="00:10")
        self.assertFalse(flag.exists(), "자정 넘은 새벽은 '늦음'")
        run(["--skip-after", "22:45", "x", "touch", str(flag)], self.tsv, RUN_TIMED_NOW="21:30")
        self.assertTrue(flag.exists(), "아직 이르면 돌림")

    def test_usage(self):
        self.assertEqual(run([], self.tsv).returncode, 2)
        self.assertEqual(run(["--limit", "x", "n", "true"], self.tsv).returncode, 2)


if __name__ == "__main__":
    unittest.main()
