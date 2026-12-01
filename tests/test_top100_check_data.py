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
EXCLUDED_FOREIGN = ("haklo", "allica",          # 일본 밴드 — 내한 공연만 잡힘
                    # 101~300위 점검: 소개·공연 제목으로 확인한 해외 팀
                    "coatl", "hardons", "davidgrubbs", "akuruyosheep", "tamuraryo", "badnasty", "상심욕절",
                    "thedododos", "wanmini", "morbidmonke", "monchmonch", "ガガガsp")
EXCLUDED_NOT_TEAM = ("도심과약과", "란비", "유자기")   # 공연 목록에 섞인 가게·판매자 (Asian Summerise)
DEBUT_FIXED = {"신주협": "2020-08-22", "김의엽": "2017-02-15", "제임스키스": "2019-04-05", "cherryboy17": "2021-01-01",
               # 신인 미확인에 섞여 있던 기성 정답 팀 (위키 근거)
               "볼빨간사춘기": "2016-01-01", "딘": "2016-03-25", "유키카": "2019-01-01"}
BLOCKED = [("bandits", "melon", "3752676")]     # 다른 'Bandits'(Eurosong 2014 옴니버스)
CONFIRMED_REASONS = {"newcomer_unverified", "link_mid", "genre", "venue", "duplicate"}   # '맞음' = 지금 데이터가 맞다는 뜻인 이유만


def load(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


class Top100CheckDataTest(unittest.TestCase):
    def test_foreign_bands_excluded_with_reason(self):
        excluded = load("source_roles.json")["candidate_rules"]["excluded_teams"]
        for key in EXCLUDED_FOREIGN:
            self.assertIn(key, excluded)
            self.assertIn("해외 팀", excluded[key])
            self.assertRegex(excluded[key], r"https?://")

    def test_not_teams_excluded(self):
        excluded = load("source_roles.json")["candidate_rules"]["excluded_teams"]
        for key in EXCLUDED_NOT_TEAM:
            self.assertIn(key, excluded)
            self.assertIn("팀 아님", excluded[key])

    def test_established_debut_overrides(self):
        teams = load("debut_overrides.json")["teams"]
        for key, debut in DEBUT_FIXED.items():
            self.assertIn(key, teams)
            e = teams[key]
            self.assertEqual(e["debut"], debut)
            self.assertTrue(e["reason"] and e["evidence"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", e["checked"]))

    def test_wrong_melon_id_blocked(self):
        blocked = load("link_blocklist.json")["blocked"]
        for team, platform, ref in BLOCKED:
            hits = [b for b in blocked if b["team_key"] == team and b["platform"] == platform and ref in str(b["ref"])]
            self.assertTrue(hits, f"{team} {platform} {ref} 차단 없음")
            self.assertTrue(hits[0]["reason"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", hits[0]["checked"]))

    def test_confirmed_entries_are_well_formed(self):
        conf = load("review_confirmed.json")["confirmed"]
        self.assertGreaterEqual(len(conf), 80)
        for key, v in conf.items():
            team, _, reason = key.rpartition("|")
            self.assertTrue(team, key)
            self.assertIn(reason, rq.REASONS, key)
            self.assertRegex(v["checked"], r"^\d{4}-\d{2}-\d{2}$")
            hashes = [v[h] for h in ("key_hash", "detail_hash") if v.get(h)]   # 2026-11-29: 핵심 값 지문(key_hash) 또는 옛 문장 지문
            self.assertTrue(hashes, key)
            for h in hashes:
                self.assertRegex(h, r"^[0-9a-f]{8}$")

    def test_confirmations_match_current_queue_text(self):
        """확인 지문이 지금 검수 목록 근거 문장과 맞아야 실제로 목록에서 빠진다 (근거 문장이 바뀌면 다시 확인)."""
        import csv
        conf = load("review_confirmed.json")["confirmed"]
        queue = ROOT / "docs" / "lab" / "data" / "review_queue.csv"
        rows = {f"{r['team_key']}|{r['reason']}": r for r in csv.DictReader(open(queue, encoding="utf-8"))}
        # 짐작 장르·첫 포착일은 적재마다 바뀔 수 있다 → 바뀌면 다시 보여 주는 게 맞는 동작(2026-12-01). 나머지 이유는 핵심 값이 고정이어야 함.
        volatile = {"genre", "newcomer_unverified"}
        stale = [k for k, v in conf.items() if k in rows and not rq._is_confirmed(rows[k], v)
                 and k.rpartition("|")[2] not in volatile]
        self.assertEqual(stale, [], f"근거 문장이 바뀐 확인 {len(stale)}줄")

    def test_top100_confirmations_use_data_is_right_reasons(self):
        conf = load("review_confirmed.json")["confirmed"]
        mine = [k for k, v in conf.items() if v["checked"] == "2026-11-29"]
        self.assertTrue(mine)
        for key in mine:
            self.assertIn(key.rpartition("|")[2], CONFIRMED_REASONS, key)


if __name__ == "__main__":
    unittest.main()
