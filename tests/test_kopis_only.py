"""KOPIS(검증 대기)에만 나오는 팀은 신인 후보로 치지 않는다 (2026-11-29 결정 — 틀린 후보보다 빈칸).

- export_lab_data: KOPIS 공연만 있는 팀 → newcomer_check = kopis_only (팀 표엔 남아 공연장·도시 출연 팀으론 보임),
  다른 출처가 있는 팀의 first_seen 은 KOPIS 날짜로 당겨지지 않음 (KOPIS 만 있으면 빈칸).
- 랩 SQL: 후보 풀(lab_scored)·떠오르는 팀(rising_preset)·발굴 단계(discovery_stage)·갓 데뷔(debut_candidates)에서 kopis_only 를 뺀다.
SQL 부분은 duckdb 가 없으면 건너뛴다 (.venv/bin/python -m unittest tests.test_kopis_only).
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import export_lab_data as ex  # noqa: E402

try:
    import duckdb  # noqa: F401
    from test_peer_rising import base_db, gig, run, team  # noqa: E402
except ImportError:  # 시스템 파이썬에는 없을 수 있음
    duckdb = None


def sig(key, day, source, branch="공연", role="discovery"):
    return {"team_key": key, "signal_date": day, "source": source, "branch": branch, "role": role}


SIGNALS = [
    sig("ko", "2025-03-01", "kopis", role="pending"), sig("ko", "2025-06-01", "kopis", role="pending"),
    sig("mix", "2025-01-10", "kopis", role="pending"), sig("mix", "2026-05-01", "indistreet"),
    sig("mix", "2027-01-01", "indistreet"),                                   # 기준 날짜 뒤(예정) — first_seen 아님
    sig("plain", "2026-02-01", "indiego"),
]


class KopisOnlyPythonTest(unittest.TestCase):
    def test_kopis_only_teams(self):
        self.assertEqual(ex.kopis_only_teams(SIGNALS), {"ko"})

    def test_newcomer_check_marks_kopis_only_even_with_first_release(self):
        teams = [{"team_key": "ko", "first_release": "2025-01-01"}, {"team_key": "mix", "first_release": ""},
                 {"team_key": "plain", "first_release": "2026-01-01"}]
        out = {t["team_key"]: t["newcomer_check"] for t in ex.with_newcomer_check(teams, SIGNALS)}
        self.assertEqual(out["ko"], "kopis_only")
        self.assertNotEqual(out["mix"], "kopis_only")
        self.assertEqual(out["plain"], "verified")

    def test_first_seen_not_pulled_by_kopis(self):
        teams = [{"team_key": "ko", "first_seen": "2025-03-01"}, {"team_key": "mix", "first_seen": "2025-01-10"},
                 {"team_key": "plain", "first_seen": "2026-02-01"}, {"team_key": "none", "first_seen": "2024-01-01"}]
        before = [dict(t) for t in teams]
        out = {t["team_key"]: t["first_seen"] for t in ex.first_seen_without_pending(teams, SIGNALS, "2026-11-29")}
        self.assertEqual(teams, before)                                       # 입력은 바꾸지 않음
        self.assertEqual(out, {"ko": "", "mix": "2026-05-01", "plain": "2026-02-01", "none": "2024-01-01"})


@unittest.skipIf(duckdb is None, "duckdb 없음")
class KopisOnlySqlTest(unittest.TestCase):
    AS_OF = "'2026-12-01'"

    def build(self):
        ko = team("ko", first_seen=None, first_release="2026-06-01")
        ko = ko[:8] + ("kopis_only",) + ko[9:]
        teams = [ko, team("up", first_seen="2026-08-01")]
        sig_rows = []
        for k in ("ko", "up"):     # 최근 30일 3건 → 떠오르는 팀 조건 충족
            sig_rows += [gig(k, "2026-11-05", "클럽S"), gig(k, "2026-11-10", "클럽S"), gig(k, "2026-11-15", "클럽S")]
        con = base_db(teams, sig_rows)
        con.execute("INSERT INTO venue_tiers VALUES ('클럽S','S')")
        return con

    def keys(self, name, **params):
        return {r["team_key"] for r in run(self.build(), name, **{"as_of": self.AS_OF, **params})}

    def test_rising_preset_skips_kopis_only(self):
        got = self.keys("rising_preset.sql")
        self.assertIn("up", got)
        self.assertNotIn("ko", got)

    def test_discovery_stage_skips_kopis_only(self):
        got = self.keys("discovery_stage.sql")
        self.assertIn("up", got)
        self.assertNotIn("ko", got)

    def test_debut_candidates_skip_kopis_only(self):
        self.assertNotIn("ko", self.keys("debut_candidates.sql"))

    def test_candidate_pool_skips_kopis_only(self):
        got = self.keys("candidates.sql")
        self.assertIn("up", got)
        self.assertNotIn("ko", got)


if __name__ == "__main__":
    unittest.main()
