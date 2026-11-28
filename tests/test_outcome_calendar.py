"""정답 발표 일정표(outcome_calendar) — 창 계산·늦음 판정·곧 발표 줄·데이터 검사 테스트."""
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import outcome_calendar as oc  # noqa: E402

KMA = {"program": "kma_rookie", "label": "한대음 올해의 신인", "kind": "outcome", "months": [2, 3]}
MUSICY = {"program": "musicy_rookie", "label": "음악취향Y 올해의 신인", "kind": "outcome", "months": [12, 1]}
PENTA = {"program": "penta_main", "label": "펜타포트 라인업", "kind": "festival", "months": [3, 4, 5]}


class WindowTest(unittest.TestCase):
    def test_contiguous_months_one_window(self):
        self.assertEqual(oc.windows([2, 3], 2026), [(date(2026, 2, 1), date(2026, 3, 31))])

    def test_wrapping_months(self):
        self.assertEqual(oc.windows([12, 1], 2025), [(date(2025, 12, 1), date(2026, 1, 31))])

    def test_last_due_window_after_grace(self):
        self.assertEqual(oc.last_due_window(KMA, date(2026, 5, 15), grace_days=30), (date(2026, 2, 1), date(2026, 3, 31)))
        self.assertEqual(oc.last_due_window(KMA, date(2026, 4, 10), grace_days=30), (date(2025, 2, 1), date(2025, 3, 31)))


class OverdueTest(unittest.TestCase):
    def test_overdue_when_no_outcome_since_window_start(self):
        self.assertTrue(oc.is_overdue(KMA, ["2025-02-26"], date(2026, 5, 15)))
        self.assertFalse(oc.is_overdue(KMA, ["2026-02-26"], date(2026, 5, 15)))

    def test_festival_uses_edition_teams(self):
        fests = {"penta_main": {"editions": {"2026": {"teams": []}, "2025": {"teams": [{"team_key": "a"}]}}}}
        self.assertTrue(oc.is_overdue(PENTA, [], date(2026, 7, 15), festivals=fests))
        fests["penta_main"]["editions"]["2026"]["teams"] = [{"team_key": "b"}]
        self.assertFalse(oc.is_overdue(PENTA, [], date(2026, 7, 15), festivals=fests))


class UpcomingTest(unittest.TestCase):
    def test_upcoming_and_open_windows(self):
        items = oc.upcoming([KMA, MUSICY], date(2026, 11, 29), days=75)
        self.assertEqual([(i["program"], i["status"]) for i in items], [("musicy_rookie", "soon"), ("kma_rookie", "soon")])
        self.assertEqual(items[0]["line"], "곧 발표: 음악취향Y 올해의 신인 (예상 12~1월)")
        open_now = oc.upcoming([MUSICY], date(2026, 12, 10), days=30)
        self.assertEqual(open_now[0]["status"], "open")

    def test_home_json(self):
        out = oc.home_json([KMA, MUSICY], {"kma_rookie": ["2026-02-26"], "musicy_rookie": ["2025-12-29"]}, {}, date(2026, 11, 29))
        self.assertEqual(out["as_of"], "2026-11-29")
        self.assertEqual(out["lines"][0], "곧 발표: 음악취향Y 올해의 신인 (예상 12~1월)")
        self.assertEqual(out["overdue"], [])


class RawDatesTest(unittest.TestCase):
    def test_raw_outcome_dates_include_rows_filtered_from_lab(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "raw_outcome_2026-11-29_manual_izm.csv").write_text(
                "collected_at,source,collector,program,round,announced_at,result,artist_text,url,note\n"
                "x,manual,script,izm_rookie,2025,2025-12-21,winner,올데이 프로젝트,https://www.izm.co.kr,\n", encoding="utf-8")
            got = oc.raw_outcome_dates(Path(d))
        self.assertEqual(got, {"izm_rookie": ["2025-12-21"]})
        self.assertEqual(oc.merge_dates({"a": ["2026-01-01"]}, {"a": ["2025-01-01"], "b": ["2025-02-02"]}),
                         {"a": ["2026-01-01", "2025-01-01"], "b": ["2025-02-02"]})


class CheckTest(unittest.TestCase):
    def test_raw_dates_prevent_false_warning(self):
        import data_checks_extra as dx
        izm = {"program": "izm_rookie", "label": "IZM 올해의 신인", "kind": "outcome", "months": [12]}
        c = dx.check_outcome_calendar([izm], [], {}, "2026-11-29", extra_dates={"izm_rookie": ["2025-12-21"]})
        self.assertEqual(c.status, "pass")

    def test_data_check_warns_on_overdue(self):
        import data_checks_extra as dx
        c = dx.check_outcome_calendar([KMA], [{"program": "kma_rookie", "announced_date": "2025-02-26"}], {}, "2026-05-15")
        self.assertEqual(c.status, "warn")
        self.assertIn("한대음 올해의 신인", c.value)
        ok = dx.check_outcome_calendar([KMA], [{"program": "kma_rookie", "announced_date": "2026-02-26"}], {}, "2026-05-15")
        self.assertEqual(ok.status, "pass")


class ConfigTest(unittest.TestCase):
    def test_real_config_programs_known(self):
        from csv_schema import PROGRAMS
        entries = oc.load_config()
        for e in entries:
            self.assertTrue(e["months"] and all(1 <= m <= 12 for m in e["months"]), e["program"])
            self.assertIn(e["collect"], ("auto", "manual"))
            if e["kind"] == "outcome":
                self.assertIn(e["program"], PROGRAMS)


if __name__ == "__main__":
    unittest.main()
