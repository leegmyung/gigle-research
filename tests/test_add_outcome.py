"""수동 정답 넣기 도우미(add_outcome) 테스트."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import add_outcome as ao  # noqa: E402

TEAMS = [{"team_key": "칩포스트갱", "display_name": "칩 포스트 갱"}, {"team_key": "아더", "display_name": "아더 (0ther)"},
         {"team_key": "천둥오리", "display_name": "천둥오리"}]
ALIASES = {"0ther": "아더"}


class RowTest(unittest.TestCase):
    def test_rows(self):
        rows = ao.build_rows("kma_rookie", "2027", "nominee", "2027-02-03", "https://www.koreanmusicawards.com", ["천둥오리", "새 팀"],
                             "x", note="한대음 2027 후보")
        self.assertEqual([r["artist_text"] for r in rows], ["천둥오리", "새 팀"])
        r = rows[0]
        self.assertEqual((r["source"], r["collector"], r["program"], r["round"], r["result"], r["announced_at"]),
                         ("manual", "manual", "kma_rookie", "2027", "nominee", "2027-02-03"))
        self.assertEqual(r["note"], "한대음 2027 후보")
        self.assertEqual(set(r), set(ao.COLUMNS))

    def test_bad_codes_rejected(self):
        with self.assertRaises(ValueError):
            ao.build_rows("no_such", "2027", "winner", "2027-02-03", "https://x.kr", ["a"], "x")
        with self.assertRaises(ValueError):
            ao.build_rows("kma_rookie", "2027", "first", "2027-02-03", "https://x.kr", ["a"], "x")


class MatchTest(unittest.TestCase):
    def test_known_and_suggestions(self):
        idx = ao.team_index(TEAMS, ALIASES)
        self.assertEqual(ao.match_name("칩 포스트 갱", idx), ("칩포스트갱", []))
        self.assertEqual(ao.match_name("0ther", idx), ("아더", []))
        key, sugg = ao.match_name("칩포스트겡", idx)
        self.assertIsNone(key)
        self.assertIn("칩포스트갱", sugg)


class WriteTest(unittest.TestCase):
    def test_write_new_file_and_skip_known(self):
        rows = ao.build_rows("kma_rookie", "2027", "nominee", "2027-02-03", "https://www.koreanmusicawards.com", ["천둥오리", "아더"], "x")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "raw_outcome_2027-01-01_manual_old.csv").write_text(
                ",".join(ao.COLUMNS) + "\nx,manual,manual,kma_rookie,2027,2027-02-03,nominee,아더 (0ther),https://a.kr,\n", encoding="utf-8")
            path, fresh = ao.write_rows(rows, d, "2027-02-03")
            with open(path, encoding="utf-8") as f:
                got = list(csv.DictReader(f))
            path2, _ = ao.write_rows(rows[:1], d, "2027-02-03")
        self.assertEqual([r["artist_text"] for r in got], ["천둥오리"])   # 아더는 이미 넣음
        self.assertEqual(path.name, "raw_outcome_2027-02-03_manual_kma_rookie.csv")
        self.assertIsNone(path2)                                       # 다시 넣으면 새 행 없음 → 파일 안 씀


if __name__ == "__main__":
    unittest.main()
