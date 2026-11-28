"""상위 100 사람 점검(2026-11-29)이 설정에 남긴 값 — 형식이 맞고 근거가 붙어 있는지."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import review_queue as rq  # noqa: E402

CONFIG = ROOT / "config"
EXCLUDED_FOREIGN = ("haklo", "allica")          # 일본 밴드 — 내한 공연만 잡힘
BLOCKED = [("bandits", "melon", "3752676")]     # 다른 'Bandits'(Eurosong 2014 옴니버스)
CONFIRMED_REASONS = {"newcomer_unverified", "link_mid", "genre"}   # '맞음' = 지금 데이터가 맞다는 뜻인 이유만


def load(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


class Top100CheckDataTest(unittest.TestCase):
    def test_foreign_bands_excluded_with_reason(self):
        excluded = load("source_roles.json")["candidate_rules"]["excluded_teams"]
        for key in EXCLUDED_FOREIGN:
            self.assertIn(key, excluded)
            self.assertIn("해외 팀", excluded[key])
            self.assertRegex(excluded[key], r"https?://")

    def test_wrong_melon_id_blocked(self):
        blocked = load("link_blocklist.json")["blocked"]
        for team, platform, ref in BLOCKED:
            hits = [b for b in blocked if b["team_key"] == team and b["platform"] == platform and ref in str(b["ref"])]
            self.assertTrue(hits, f"{team} {platform} {ref} 차단 없음")
            self.assertTrue(hits[0]["reason"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", hits[0]["checked"]))

    def test_confirmed_entries_are_well_formed(self):
        conf = load("review_confirmed.json")["confirmed"]
        self.assertGreaterEqual(len(conf), 20)
        for key, v in conf.items():
            team, _, reason = key.rpartition("|")
            self.assertTrue(team, key)
            self.assertIn(reason, rq.REASONS, key)
            self.assertRegex(v["checked"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertRegex(v["detail_hash"], r"^[0-9a-f]{8}$")

    def test_top100_confirmations_use_data_is_right_reasons(self):
        conf = load("review_confirmed.json")["confirmed"]
        mine = [k for k, v in conf.items() if v["checked"] == "2026-11-29"]
        self.assertTrue(mine)
        for key in mine:
            self.assertIn(key.rpartition("|")[2], CONFIRMED_REASONS, key)


if __name__ == "__main__":
    unittest.main()
