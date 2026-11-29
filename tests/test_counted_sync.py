"""정답 '셈' 판정 일관성 — 데뷔일 덮어쓰기를 DB(ref.debut_overrides)와 같은 판으로 쓰는지, 검사 문구가 분명한지 (2026-11-29 13:38 적재 실패 원인)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import data_checks as dc  # noqa: E402
import export_lab_data as ex  # noqa: E402

EV = {"reason": "r", "evidence": ["https://e"], "checked": "2026-11-29"}


def _run_with(rows):
    def run(sql):
        assert "ref.debut_overrides" in sql
        return "team_key,debut\n" + "".join(f"{k},{d}\n" for k, d in rows)
    return run


class DebutSyncTest(unittest.TestCase):
    def test_only_overrides_loaded_into_db_are_used(self):
        config = {"a": {"debut": "2020-01-01", **EV}, "b": {"debut": "2019-01-01", **EV}, "c": {"debut": "2018-05-05", **EV}}
        used, pending = ex.loaded_debut_overrides(config, _run_with([("a", "2020-01-01"), ("c", "2017-01-01")]))
        self.assertEqual(used["a"]["debut"], "2020-01-01")
        self.assertEqual(used["c"]["debut"], "2017-01-01")     # DB(=v_outcome 이 쓴 값)를 따른다
        self.assertNotIn("b", used)                           # load_pg 뒤에 config 에 들어온 줄 → 다음 적재까지 보류
        self.assertEqual(pending, ["b", "c"])

    def test_db_only_entry_still_used(self):
        used, pending = ex.loaded_debut_overrides({}, _run_with([("z", "2016-07-02")]))
        self.assertEqual(used["z"]["debut"], "2016-07-02")
        self.assertEqual(pending, [])

    def test_db_unreadable_falls_back_to_config(self):
        def broken(sql):
            raise RuntimeError("no db")
        config = {"a": {"debut": "2020-01-01", **EV}}
        self.assertEqual(ex.loaded_debut_overrides(config, broken), (config, []))


class CountedCheckTest(unittest.TestCase):
    TEAMS = {"t1": {"first_release": "2020-01-01"}}

    def test_unknown_split_into_excluded_and_no_signal(self):
        outcomes = [{"team_key": "t1", "program": "kma_genre", "announced_date": "2022-02-01", "counted": "true"},
                    {"team_key": "ex1", "program": "kma_genre", "announced_date": "2022-02-01", "counted": "false"},
                    {"team_key": "ns1", "program": "mucon", "announced_date": "2022-02-01", "counted": "false"},
                    {"team_key": "ns2", "program": "mucon", "announced_date": "2022-02-01", "counted": "false"}]
        c = dc.check_counted(outcomes, self.TEAMS, {"kma_genre", "mucon"}, 5, excluded={"ex1"})
        self.assertEqual(c.status, "pass")
        self.assertIn("불일치 0건", c.value)
        self.assertIn("팀 표에서 뺀 팀 1", c.value)
        self.assertIn("신호 없는 정답 팀 2", c.value)

    def test_mismatch_still_fails_with_hint(self):
        outcomes = [{"team_key": "t1", "program": "kma_genre", "announced_date": "2022-02-01", "counted": "false"}]
        c = dc.check_counted(outcomes, self.TEAMS, {"kma_genre"}, 5)
        self.assertEqual(c.status, "fail")
        self.assertIn("load_pg", c.fix)        # 데뷔일 덮어쓰기를 바꾼 뒤 load_pg 를 다시 안 돌린 경우가 흔한 원인



class DebutDbSyncCheckTest(unittest.TestCase):
    """data_checks DB 검사: config/debut_overrides.json 과 DB ref.debut_overrides 가 다르면 경고(load_pg 다시)."""

    def test_warns_when_config_ahead_of_db(self):
        import data_checks_extra as dx
        config = {"a": {"debut": "2020-01-01"}, "b": {"debut": "2019-01-01"}}
        c = dx.debut_sync_check("team_key,debut\na,2020-01-01\n", config)
        self.assertEqual(c.status, "warn")
        self.assertIn("b", c.value)
        self.assertIn("load_pg", c.fix)

    def test_pass_when_same(self):
        import data_checks_extra as dx
        c = dx.debut_sync_check("team_key,debut\na,2020-01-01\n", {"a": {"debut": "2020-01-01"}})
        self.assertEqual(c.status, "pass")


if __name__ == "__main__":
    unittest.main()
