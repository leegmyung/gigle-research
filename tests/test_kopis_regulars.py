"""KOPIS 소형 공연에만 3곳 넘게 나오는 이름 (scripts/kopis_regulars.py, 2026-11-29) — 다른 출처엔 없는 인디 팀 찾기."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kopis_regulars as kr  # noqa: E402


def row(name, venue, day, scale="small", title="t", basis=""):
    return {"artist_text": name, "venue_text": venue, "gig_date": day, "gig_scale": scale, "title": title,
            "source_id": f"{name}{venue}{day}"}


class RegularsTest(unittest.TestCase):
    ROWS = [row("유령밴드", "A", "2025-01-01"), row("유령밴드", "B", "2025-02-01"), row("유령밴드", "C", "2025-03-01"),
            row("두곳팀", "A", "2025-01-01"), row("두곳팀", "B", "2025-02-01"), row("두곳팀", "B", "2025-03-01"),
            row("큰팀", "A", "2025-01-01", "big"), row("큰팀", "B", "2025-02-01"), row("큰팀", "C", "2025-03-01"),
            row("아는팀", "A", "2025-01-01"), row("아는팀", "B", "2025-02-01"), row("아는팀", "C", "2025-03-01")]

    def test_small_only_three_venues_not_elsewhere(self):
        got = kr.regulars(self.ROWS, other_keys={"아는팀"}, key_of=str)
        self.assertEqual([g["name"] for g in got], ["유령밴드"])
        g = got[0]
        self.assertEqual((g["shows"], g["venues"]), (3, 3))
        self.assertEqual(g["first"], "2025-01-01")
        self.assertEqual(g["last"], "2025-03-01")

    def test_big_show_anywhere_drops_name(self):
        self.assertNotIn("큰팀", [g["name"] for g in kr.regulars(self.ROWS, set(), str)])

    def test_min_venues_parameter(self):
        names = [g["name"] for g in kr.regulars(self.ROWS, {"아는팀"}, str, min_venues=2)]
        self.assertEqual(names, ["유령밴드", "두곳팀"])


if __name__ == "__main__":
    unittest.main()
