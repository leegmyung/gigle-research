"""멜론 고른 큐 회차 스크립트(scripts/melon_queue_runner.sh): 큐가 빌 때까지 회차 반복, 검색이 막히면(종료 코드 3)
풀릴 때까지 확인(--probe)만 하다가 이어서, 시간이 다 되면 멈춤, 연속 실패 3번이면 멈춤.
진짜 수집 대신 가짜 파이썬(정해 둔 종료 코드를 차례로 돌려줌)으로 셸 스크립트를 그대로 돌린다."""
import json
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "scripts" / "melon_queue_runner.sh"

FAKE = textwrap.dedent('''\
    #!/usr/bin/env python3
    import json, os, sys
    st_path = os.environ["FAKE_STATE"]
    st = json.load(open(st_path))
    script = os.path.basename(sys.argv[1])
    args = sys.argv[2:]
    with open(os.environ["FAKE_LOG"], "a") as fh:
        fh.write(" ".join([script] + args) + "\\n")
    rc = 0
    if script == "profile_queue.py":
        n = st["queue_sizes"].pop(0) if st["queue_sizes"] else 0
        open(os.environ["MELON_QUEUE"], "w").write("".join(f"팀{i}\\n" for i in range(n)))
    elif "--probe" in args:
        rc = st["probe_rc"].pop(0) if st["probe_rc"] else 0
    else:
        rc = st["collect_rc"].pop(0) if st["collect_rc"] else 0
    json.dump(st, open(st_path, "w"))
    sys.exit(rc)
''')


class RunnerTest(unittest.TestCase):
    def run_runner(self, scenario, hours="1", chunk="300", lock_pid=None):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            lock = d / "runner.lock.d"
            if lock_pid is not None:
                lock.mkdir()
                (lock / "pid").write_text(str(lock_pid), encoding="utf-8")
            fake = d / "fake_py"
            fake.write_text(FAKE, encoding="utf-8")
            fake.chmod(0o755)
            (d / "state.json").write_text(json.dumps(scenario), encoding="utf-8")
            env = dict(os.environ, MELON_RUNNER_PY=str(fake), MELON_QUEUE=str(d / "queue.txt"),
                       MELON_PROBE_EVERY="0", MELON_RUNNER_LOCK=str(lock), FAKE_STATE=str(d / "state.json"), FAKE_LOG=str(d / "calls.log"))
            proc = subprocess.run(["bash", str(RUNNER), hours, chunk], env=env, capture_output=True, text=True,
                                  timeout=60)
            calls = (d / "calls.log").read_text(encoding="utf-8").splitlines() if (d / "calls.log").exists() else []
            self.lock_left = lock.exists()
            return proc, calls

    def kinds(self, calls):
        out = []
        for c in calls:
            if c.startswith("profile_queue.py"):
                out.append("queue")
            elif "--probe" in c:
                out.append("probe")
            else:
                out.append("collect")
        return out

    def test_runs_rounds_until_queue_empty(self):
        proc, calls = self.run_runner({"queue_sizes": [5, 3, 0], "collect_rc": [0, 0], "probe_rc": []})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.kinds(calls), ["queue", "collect", "queue", "collect", "queue"])
        self.assertIn("--limit 300", calls[1])
        self.assertIn("큐가 비었", proc.stdout)

    def test_blocked_waits_with_probe_then_continues(self):
        proc, calls = self.run_runner({"queue_sizes": [5, 4, 0], "collect_rc": [3, 0], "probe_rc": [3, 3, 0]})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.kinds(calls), ["queue", "collect", "probe", "probe", "probe", "queue", "collect", "queue"])
        self.assertIn("막힘", proc.stdout)
        self.assertIn("풀림", proc.stdout)

    def test_stops_when_no_progress(self):
        # 회차를 돌아도 큐 길이가 그대로면(모두 실패) 같은 일을 되풀이하지 않고 멈춤
        proc, calls = self.run_runner({"queue_sizes": [5, 5, 5, 5], "collect_rc": [0, 0, 0], "probe_rc": []})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.kinds(calls), ["queue", "collect", "queue"])
        self.assertIn("줄지 않", proc.stdout)

    def test_three_failures_in_a_row_stop_with_error(self):
        proc, calls = self.run_runner({"queue_sizes": [5, 4, 3, 2], "collect_rc": [1, 1, 1], "probe_rc": []})
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertEqual(self.kinds(calls).count("collect"), 3)

    def test_second_runner_exits_when_one_is_alive(self):
        # 하루 두 번 예약해도 앞 회차 스크립트가 아직 돌면 뒤 것은 바로 끝 (살아 있는 번호 = 이 테스트 프로세스)
        proc, calls = self.run_runner({"queue_sizes": [5, 0], "collect_rc": [0]}, lock_pid=os.getpid())
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(calls, [])
        self.assertIn("이미", proc.stdout)

    def test_stale_lock_is_taken_over_and_released(self):
        proc, calls = self.run_runner({"queue_sizes": [5, 0], "collect_rc": [0], "probe_rc": []}, lock_pid=999999)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.kinds(calls), ["queue", "collect", "queue"])
        self.assertFalse(self.lock_left)                  # 끝나면 잠금 폴더를 지움

    def test_zero_hours_does_nothing(self):
        proc, calls = self.run_runner({"queue_sizes": [5], "collect_rc": [], "probe_rc": []}, hours="0")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(calls, [])

    def test_blocked_until_deadline_exits_cleanly(self):
        # 확인하는 동안 시간이 다 되면 멈춤 (HOURS 를 분 단위로 잘게 주는 대신 확인 횟수 상한으로 흉내)
        proc, calls = self.run_runner({"queue_sizes": [5], "collect_rc": [3], "probe_rc": [3] * 500}, hours="0.0003")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("시간", proc.stdout)


if __name__ == "__main__":
    unittest.main()
