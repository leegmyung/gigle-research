"""신인 경연 공개 명단 수집기(collect_contest_lists) 테스트."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import collect_contest_lists as cl  # noqa: E402
from csv_schema import NO_LINKED_OUTCOME, SAME_PROGRAM, SELECTION_PROGRAMS  # noqa: E402

ENTRY = {"program": "univ_song_festival", "round": "2025", "stage": "final", "announced_at": "2025-10-26",
         "url": "https://enews.imbc.com/News/RetrieveNewsInfo/481725", "note": "MBC 대학가요제 수상",
         "teams": [{"name": "카덴차", "note": "대상"}, {"name": "H.i.M", "note": "금상"}]}


class RowTest(unittest.TestCase):
    def test_entry_becomes_selection_rows(self):
        rows = cl.to_rows([ENTRY], "2026-11-29T03:00:00+09:00")
        self.assertEqual(len(rows), 2)
        r = rows[0]
        self.assertEqual((r["source"], r["collector"], r["program"], r["stage"]), ("contest", "manual", "univ_song_festival", "final"))
        self.assertEqual((r["round"], r["announced_at"], r["artist_text"]), ("2025", "2025-10-26", "카덴차"))
        self.assertEqual(r["note"], "MBC 대학가요제 수상; 대상")
        self.assertEqual(set(r), set(cl.COLUMNS))

    def test_already_written_rows_skipped(self):
        rows = cl.to_rows([ENTRY], "x")
        fresh = cl.drop_written(rows, {cl.row_key(rows[0])})
        self.assertEqual([r["artist_text"] for r in fresh], ["H.i.M"])


class VerifyTest(unittest.TestCase):
    def test_names_checked_against_article_text(self):
        page = "<p>최종 심사 결과 대상은 카덴차, 금상은 H.i.M과 Y507</p>"
        self.assertEqual(cl.missing_names(ENTRY, page), [])
        self.assertEqual(cl.missing_names({**ENTRY, "teams": [{"name": "없는팀"}]}, page), ["없는팀"])

    def test_spacing_and_case_ignored(self):
        self.assertEqual(cl.missing_names({**ENTRY, "teams": [{"name": "Rock Ship"}]}, "결선: Rock ship, Ueoo band"), [])


class ConfigTest(unittest.TestCase):
    def test_real_config_programs_are_candidate_programs_with_checked_links(self):
        entries = cl.load_config(cl.CONFIG)
        self.assertGreaterEqual(len({e["program"] for e in entries}), 3)
        for e in entries:
            self.assertIn(e["program"], SELECTION_PROGRAMS)
            self.assertTrue(e["program"] in NO_LINKED_OUTCOME or e["program"] in SAME_PROGRAM)
            self.assertTrue(e["teams"])

    def test_bad_config_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            p.write_text(json.dumps({"lists": [{**ENTRY, "program": "nope"}]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                cl.load_config(p)


if __name__ == "__main__":
    unittest.main()
