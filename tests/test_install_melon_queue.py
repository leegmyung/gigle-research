"""멜론 고른 큐 예약 설치 스크립트(scripts/install_melon_queue.sh) — --print 는 설치하지 않고 plist 만 보여준다."""
import plistlib
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "install_melon_queue.sh"


class PrintTest(unittest.TestCase):
    def plist(self, *args):
        out = subprocess.run(["bash", str(SCRIPT), "--print", *args], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return plistlib.loads(out.stdout.encode("utf-8"))

    def test_default_two_starts_and_runner(self):
        p = self.plist()
        self.assertEqual(p["Label"], "com.crate-digger.melon-queue")
        # 도는 동안만 맥이 잠들지 않게 caffeinate -i 로 감쌈 (잠들면 수집이 멈춤)
        self.assertEqual(p["ProgramArguments"][:3], ["/usr/bin/caffeinate", "-i", "/bin/bash"])
        self.assertTrue(p["ProgramArguments"][3].endswith("scripts/melon_queue_runner.sh"))
        self.assertEqual(p["ProgramArguments"][4:], ["11", "300"])          # 한 번에 11시간 · 회차당 검색 300
        self.assertEqual([(d["Hour"], d["Minute"]) for d in p["StartCalendarInterval"]], [(1, 0), (13, 0)])
        self.assertTrue(p["StandardOutPath"].endswith("records/melon_runner.log"))

    def test_custom_hours(self):
        p = self.plist("2", "14")
        self.assertEqual([d["Hour"] for d in p["StartCalendarInterval"]], [2, 14])

    def test_print_does_not_touch_launch_agents(self):
        out = subprocess.run(["bash", str(SCRIPT), "--print"], capture_output=True, text=True, timeout=30)
        self.assertNotIn("launchctl", out.stderr)
        self.assertNotIn("✅", out.stdout)


if __name__ == "__main__":
    unittest.main()
