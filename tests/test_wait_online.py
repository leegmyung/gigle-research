"""scripts/wait_online.sh — 매일 실행 시작 전 인터넷 확인 (2026-11-28 21시 실행이 인터넷 끊김으로 통째로 헛돈 뒤).

규칙: 바로 3번 확인 → 안 되면 10분마다 다시, 최대 1시간 → 그래도 안 되면 '인터넷 없음'으로 종료 코드 1.
테스트는 확인 명령(WAIT_ONLINE_CHECK)·잠자기(WAIT_ONLINE_SLEEP)를 바꿔 기다리지 않고 돈다.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "wait_online.sh"


def run(check: str, **env):
    full = {**os.environ, "WAIT_ONLINE_CHECK": check, "WAIT_ONLINE_SLEEP": "true", **env}
    return subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=full, timeout=30)


class WaitOnlineTest(unittest.TestCase):
    def test_online_right_away(self):
        r = run("true")
        self.assertEqual(r.returncode, 0)
        self.assertIn("인터넷 연결됨", r.stdout)

    def test_offline_gives_up_after_quick_tries_and_waits(self):
        with tempfile.TemporaryDirectory() as tmp:
            n = Path(tmp) / "n"
            r = run(f"echo x >> {n}; false")
            self.assertEqual(r.returncode, 1)
            self.assertIn("인터넷 없음", r.stdout)
            self.assertEqual(len(n.read_text().splitlines()), 3 + 6)   # 바로 3번 + 10분마다 6번(1시간)

    def test_comes_back_while_waiting(self):
        with tempfile.TemporaryDirectory() as tmp:
            n = Path(tmp) / "n"
            r = run(f'echo x >> {n}; [ "$(wc -l < {n})" -ge 5 ]')
            self.assertEqual(r.returncode, 0)
            self.assertIn("기다린 끝에", r.stdout)

    def test_settings_from_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            n = Path(tmp) / "n"
            r = run(f"echo x >> {n}; false", WAIT_ONLINE_TRIES="1", WAIT_ONLINE_INTERVAL_SEC="60",
                    WAIT_ONLINE_MAX_WAIT_SEC="120")
            self.assertEqual(r.returncode, 1)
            self.assertEqual(len(n.read_text().splitlines()), 1 + 2)

    def test_default_check_uses_curl_on_known_sites(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("curl", text)
        self.assertIn("--max-time", text)


if __name__ == "__main__":
    unittest.main()
