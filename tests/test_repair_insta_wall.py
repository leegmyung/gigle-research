"""2026-11-30 인스타 로그인 벽 몫 되돌리기 테스트 — 가상 상태·가상 로그로."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import repair_insta_wall as rw  # noqa: E402

LOG = """===== 2026-11-27 21:00:04 시작
✅ @mag_a: 새 게시물 3개 → 2행
✅ @mag_b: 새 게시물 1개 → 1행
===== 2026-11-28 21:00:04 시작
✅ @mag_a: 새 게시물 2개 → 0행
===== 2026-11-30 21:00:04 시작
✅ @mag_a: 새 게시물 0개 → 0행
✅ @mag_b: 새 게시물 0개 → 0행
✅ @mag_new: 새 게시물 0개 → 0행
✅ 인스타: 0행
===== 2026-12-01 21:00:04 시작
✅ @mag_c: 새 게시물 0개 → 0행
"""


def state():
    return {"last_checked": {"mag_a": "2026-11-30", "mag_b": "2026-11-30", "mag_new": "2026-11-30",
                             "mag_c": "2026-12-01", "mag_d": "2026-11-29"},
            "seen": {"mag_a": ["p1"]},
            "zero_streak": {"mag_a": 3, "mag_b": 1, "mag_new": 1, "mag_c": 1, "mag_d": 2}}


class RepairTest(unittest.TestCase):
    def test_blocked_day_accounts(self):
        self.assertEqual(rw.blocked_accounts(LOG, "2026-11-30"), ["mag_a", "mag_b", "mag_new"])

    def test_previous_checks_from_earlier_runs(self):
        self.assertEqual(rw.previous_checks(LOG, "2026-11-30"), {"mag_a": "2026-11-28", "mag_b": "2026-11-27"})

    def test_repair_undoes_only_that_day_and_returns_count(self):
        start = state()
        new, n = rw.repair(start, LOG, "2026-11-30")
        self.assertEqual(n, 3)
        self.assertEqual(new["zero_streak"], {"mag_a": 2, "mag_b": 0, "mag_new": 0, "mag_c": 1, "mag_d": 2})
        self.assertEqual(new["last_checked"]["mag_a"], "2026-11-28")      # 그 전 확인일로
        self.assertEqual(new["last_checked"]["mag_b"], "2026-11-27")
        self.assertNotIn("mag_new", new["last_checked"])                # 그 전 기록 없음 → 처음 보는 계정처럼 (stagger 가 다시 배정)
        self.assertEqual(new["last_checked"]["mag_c"], "2026-12-01")      # 다른 날 확인은 그대로
        self.assertEqual(new["seen"], {"mag_a": ["p1"]})
        self.assertIn("login_wall_2026-11-30", new["repairs"])
        self.assertEqual(start["zero_streak"]["mag_a"], 3, "원래 dict 그대로")

    def test_runs_only_once(self):
        once, _ = rw.repair(state(), LOG, "2026-11-30")
        twice, n = rw.repair(once, LOG, "2026-11-30")
        self.assertEqual(n, 0)
        self.assertEqual(twice, once)

    def test_account_checked_again_later_is_left_alone(self):
        s = state()
        s["last_checked"]["mag_b"] = "2026-12-01"                       # 그 뒤에 다시 봤으면 그날 결과가 맞음
        new, n = rw.repair(s, LOG, "2026-11-30")
        self.assertEqual(n, 2)
        self.assertEqual(new["zero_streak"]["mag_b"], 1)
        self.assertEqual(new["last_checked"]["mag_b"], "2026-12-01")

    def test_main_backs_up_then_writes(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            st, log = d / "insta_state.json", d / "daily_run.log"
            st.write_text(json.dumps(state()), encoding="utf-8")
            log.write_text(LOG, encoding="utf-8")
            n = rw.main(["--state", str(st), "--log", str(log), "--day", "2026-11-30"])
            self.assertEqual(n, 0)
            backups = list(d.glob("insta_state.before_wallfix_2026-11-30*.json.bak"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(json.loads(backups[0].read_text(encoding="utf-8")), state())
            self.assertEqual(json.loads(st.read_text(encoding="utf-8"))["zero_streak"]["mag_a"], 2)
            rw.main(["--state", str(st), "--log", str(log), "--day", "2026-11-30"])   # 두 번째: 바꾸지 않음
            self.assertEqual(json.loads(st.read_text(encoding="utf-8"))["zero_streak"]["mag_a"], 2)
            self.assertEqual(len(list(d.glob("insta_state.before_wallfix_*.bak"))), 1)


if __name__ == "__main__":
    unittest.main()
