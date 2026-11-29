"""웹 확인 기록 설정(config/review_web_checks.json) 형식 — 날짜·한 줄 결과·링크."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "review_web_checks.json"
REASONS = {"established", "namesake", "duplicate", "link_mid", "newcomer_unverified", "display_name", "genre", "venue", "venue_type"}
SECRET = re.compile(r"/Users/|@gmail|api[_-]?key", re.I)


class ReviewWebChecksConfigTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(CONFIG.read_text(encoding="utf-8"))

    def test_every_check_has_date_note_and_http_links(self):
        for key, c in self.data["checks"].items():
            with self.subTest(key=key):
                self.assertIn(key.rsplit("|", 1)[-1], REASONS)
                self.assertRegex(c["checked"], r"^\d{4}-\d{2}-\d{2}$")
                self.assertTrue(c["note"].strip())
                self.assertLessEqual(len(c["note"]), 200)
                self.assertNotIn("\n", c["note"])
                for u in c.get("links", []):
                    self.assertRegex(u, r"^https?://")

    def test_no_private_paths_or_secrets(self):
        self.assertIsNone(SECRET.search(CONFIG.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
