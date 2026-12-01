"""예측 명단 고정·채점(prediction_log) 테스트 — 가상 데이터로."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import prediction_log as pl  # noqa: E402


def _row(key, score, **pts):
    base = {"team_key": key, "display_name": key.upper(), "score": score, "gigs_1y": 3, "outlets": 1, "had_outcome": False}
    base.update({f"pts_{k}": 0.0 for k in ("branch", "stage", "peer", "outlets", "recent", "venues", "winner", "context", "gigs", "dmz")})
    base.update({f"pts_{k}": v for k, v in pts.items()})
    return base


ROWS = [_row("a", 5.0, venues=2.0, winner=2.0), _row("b", 4.0, outlets=1.0), _row("c", 3.0, stage=1.0)]
META = {"commit": "abc1234", "data_end": "2026-11-29", "score_version": "v2", "weights": {"w_winner": 2.0}}


class ReasonTest(unittest.TestCase):
    def test_top_two_components_named(self):
        self.assertEqual(pl.reason_line(ROWS[0]), "공연장 다양성 2.0 · 수상 팀과 같은 무대 2.0")
        self.assertEqual(pl.reason_line(_row("z", 0.0)), "점수 구성 없음")

    def test_release_component_named_with_count(self):
        """점수 v3: 발매 수 점수가 크면 '최근 1년 발매 N건'으로 (음수 점수는 이유가 아님)."""
        row = {**_row("r", 4.0, venues=1.4, release=2.3), "rel12": 7}
        self.assertEqual(pl.reason_line(row), "최근 1년 발매 7건 2.3 · 공연장 다양성 1.4")
        self.assertEqual(pl.reason_line({**_row("s", 1.0, release=-0.4), "rel12": 0}), "점수 구성 없음")

    def test_freeze_records_score_version_v3_by_default(self):
        with tempfile.TemporaryDirectory() as d:
            meta = {k: v for k, v in META.items() if k != "score_version"}
            pl.freeze(ROWS, ["a", "b", "c"], "2026-12-07", meta, Path(d))
            data = json.loads((Path(d) / "2026-12-07.json").read_text(encoding="utf-8"))
        self.assertEqual(data["score_version"], "v3")


class FreezeTest(unittest.TestCase):
    def test_writes_once_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.assertTrue(pl.freeze(ROWS, ["a", "b", "c", "x"], "2026-11-29", META, d, top=2))
            data = json.loads((d / "2026-11-29.json").read_text(encoding="utf-8"))
            md = (d / "2026-11-29.md").read_text(encoding="utf-8")
            self.assertFalse(pl.freeze([_row("q", 9.0)], ["q"], "2026-11-29", META, d, top=2))   # 다시 쓰지 않음
            again = json.loads((d / "2026-11-29.json").read_text(encoding="utf-8"))
        self.assertEqual([t["team_key"] for t in data["top"]], ["a", "b"])
        self.assertEqual(data["top"][0]["rank"], 1)
        self.assertEqual((data["commit"], data["data_end"], data["score_version"], data["pool_size"]),
                         ("abc1234", "2026-11-29", "v2", 4))
        self.assertIn("| 1 | A |", md)
        self.assertEqual(again, data)

    def test_rows_with_outcome_already_are_left_out(self):
        rows = [dict(ROWS[0], had_outcome=True)] + ROWS[1:]
        with tempfile.TemporaryDirectory() as d:
            pl.freeze(rows, ["a", "b", "c"], "2026-11-29", META, Path(d), top=5)
            data = json.loads((Path(d) / "2026-11-29.json").read_text(encoding="utf-8"))
        self.assertEqual([t["team_key"] for t in data["top"]], ["b", "c"])


class ScoreTest(unittest.TestCase):
    PRED = {"date": "2026-11-29", "pool": ["a", "b", "c", "d", "e"], "pool_size": 5,
            "top": [{"rank": 1, "team_key": "a"}, {"rank": 2, "team_key": "b"}]}

    def test_hits_after_freeze_only_and_random_expectation(self):
        outcomes = [{"team_key": "a", "program": "kma_rookie", "announced_date": "2027-02-26", "counted": "true", "grade": "S"},
                    {"team_key": "b", "program": "mucon", "announced_date": "2026-07-01", "counted": "true", "grade": "B"},   # 고정 전
                    {"team_key": "c", "program": "cj_tuneup", "announced_date": "2027-04-01", "counted": "true", "grade": "S"},
                    {"team_key": "d", "program": "mucon", "announced_date": "2027-07-01", "counted": "false", "grade": "B"}]   # 안 셈
        festivals = {"penta_main": {"editions": {"2026": {"date": "2026-08-01", "teams": [{"team_key": "b"}]},
                                                 "2027": {"date": "2027-08-01", "teams": [{"team_key": "b"}, {"team_key": "e"}]}}}}
        res = pl.score_prediction(self.PRED, outcomes, festivals, "2027-09-01", ks=(1, 2))
        self.assertEqual(res["answers"]["2"]["hits"], ["a"])            # b 는 고정 전 정답이라 제외
        self.assertEqual(res["answers"]["2"]["pool_hits"], 2)           # 후보 전체에서 고정 뒤 정답: a·c
        self.assertAlmostEqual(res["answers"]["2"]["expected"], 2 * 2 / 5)
        self.assertEqual(res["festival_first"]["2"]["hits"], [])         # b 는 2026에 이미 출연 → 첫 출연 아님
        self.assertEqual(res["festival_first"]["2"]["pool_hits"], 1)     # e 의 첫 출연
        self.assertEqual(res["days"], 276)

    def test_festival_edition_dated_before_freeze_is_ignored(self):
        festivals = {"gmf": {"editions": {"2026": {"date": "2026-10-01", "teams": [{"team_key": "a"}]}}}}
        res = pl.score_prediction(self.PRED, [], festivals, "2026-12-01", ks=(2,))
        self.assertEqual(res["festival_first"]["2"]["pool_hits"], 0)


class ReadmeTest(unittest.TestCase):
    def test_table_lists_each_freeze(self):
        scores = [{"date": "2026-11-29", "days": 10, "pool_size": 5, "answers": {"50": {"hits": ["a"], "expected": 0.4, "pool_hits": 1},
                                                                             "100": {"hits": ["a"], "expected": 0.8, "pool_hits": 1}},
                   "festival_first": {"50": {"hits": [], "expected": 0.0, "pool_hits": 0},
                                      "100": {"hits": [], "expected": 0.0, "pool_hits": 0}}}]
        text = pl.render_readme(scores, "2026-12-09")
        self.assertIn("| 2026-11-29 | 10일 |", text)
        self.assertIn("1 (무작위 0.4)", text)


if __name__ == "__main__":
    unittest.main()
