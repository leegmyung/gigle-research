"""주간 품질 점수판 (scripts/quality_scorecard.py) — 채움률·일치율·최신성·정확도, 지난주와 비교."""
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import quality_scorecard as sc  # noqa: E402


def by_id(rows):
    return {r["id"]: r for r in rows}


def tag(entity, key, field, checked, source="s"):
    return {"entity": entity, "key": key, "field": field, "source": source, "checked_at": checked, "confidence": ""}


class ScopeTest(unittest.TestCase):
    def test_three_scopes(self):
        ranks = {f"t{i}": i for i in range(1, 401)}
        outcomes = [{"team_key": "t1", "counted": "true"}, {"team_key": "old", "counted": "true"}, {"team_key": "x", "counted": "false"}]
        s = sc.scope_sets(ranks, outcomes)
        self.assertEqual((len(s["top50"]), len(s["top300"])), (50, 300))
        self.assertEqual(sorted(s["outcome"]), ["old", "t1"])


class FillTest(unittest.TestCase):
    def test_fill_rates_per_scope(self):
        scopes = {"top50": ["a", "b"], "top300": ["a", "b", "c", "d"], "outcome": ["d"]}
        teams = {"a": {"first_release": "2021-01-01", "primary_genre": "록", "genre_confidence": "profile"},
                 "b": {"first_release": "", "primary_genre": "록", "genre_confidence": "inferred"},
                 "c": {"first_release": "", "primary_genre": "", "genre_confidence": ""},
                 "d": {"first_release": "2015-01-01", "primary_genre": "재즈", "genre_confidence": "press"}}
        links = [{"team_key": "a", "platform": "melon"}, {"team_key": "a", "platform": "instagram"}, {"team_key": "d", "platform": "melon"}]
        rows = by_id(sc.fill_rows(scopes, teams, links, images=[{"team_key": "a"}], players=[{"team_key": "b"}],
                                  team_venues={"a": ["클럽A", "클럽B"], "d": ["클럽A"]},
                                  venue_ok={"클럽A": {"coords": True, "size": True}, "클럽B": {"coords": True, "size": False}}))
        self.assertEqual(rows["fill.debut"]["values"]["top50"], {"pct": 50.0, "n": 1, "d": 2, "sub": ""})
        self.assertEqual(rows["fill.debut"]["values"]["top300"]["pct"], 50.0)
        self.assertEqual(rows["fill.genre"]["values"]["top300"]["pct"], 75.0)
        self.assertEqual(rows["fill.genre_confirmed"]["values"]["top300"]["pct"], 50.0)   # 짐작(inferred)은 '확인'이 아님
        self.assertEqual(rows["fill.link_melon"]["values"]["outcome"]["pct"], 100.0)
        self.assertEqual(rows["fill.link_instagram"]["values"]["top50"]["pct"], 50.0)
        self.assertEqual(rows["fill.photo"]["values"]["top50"]["n"], 1)
        self.assertEqual(rows["fill.player"]["values"]["top50"]["n"], 1)
        self.assertEqual(rows["fill.venue_coords"]["values"]["top50"], {"pct": 100.0, "n": 2, "d": 2, "sub": ""})
        self.assertEqual(rows["fill.venue_size"]["values"]["top50"]["pct"], 50.0)        # 분모 = 그 팀들이 선 공연장 수

    def test_debut_with_hints_is_a_separate_row(self):
        scopes = {"top50": ["a", "b", "c"], "top300": ["a", "b", "c"], "outcome": []}
        teams = {"a": {"first_release": "2021-01-01"}, "b": {"first_release": ""}, "c": {"first_release": ""}}
        rows = by_id(sc.fill_rows(scopes, teams, [], [], [], {}, {}, debut_hints={"a", "b"}))
        self.assertEqual(rows["fill.debut"]["values"]["top50"]["n"], 1)               # 프로필 첫 발매만
        self.assertEqual(rows["fill.debut_hint"]["values"]["top50"]["n"], 2)          # 첫 발매 또는 힌트
        self.assertIn("힌트", rows["fill.debut_hint"]["label"])

    def test_empty_scope_has_no_percentage(self):
        rows = by_id(sc.fill_rows({"top50": [], "top300": [], "outcome": []}, {}, [], [], [], {}, {}))
        self.assertIsNone(rows["fill.debut"]["values"]["top50"]["pct"])


class AgreementTest(unittest.TestCase):
    def test_year_agreement_counts_only_teams_with_both_sources(self):
        scopes = {"top50": ["a", "b", "c"], "top300": ["a", "b", "c"], "outcome": []}
        years = {"a": {"melon": "2021", "itunes": "2021"}, "b": {"melon": "2020", "itunes": "2022", "spotify": "2020"},
                 "c": {"melon": "2019"}}
        rows = by_id(sc.year_agreement_rows(scopes, years))
        self.assertEqual(rows["agree.debut_melon_itunes"]["values"]["top50"], {"pct": 50.0, "n": 1, "d": 2, "sub": ""})
        self.assertEqual(rows["agree.debut_melon_spotify"]["values"]["top50"]["pct"], 100.0)
        self.assertEqual(rows["agree.debut_all"]["values"]["top50"], {"pct": 50.0, "n": 1, "d": 2, "sub": ""})   # 2곳 이상 있는 팀 중 모두 같은 해
        self.assertIsNone(rows["agree.debut_melon_musicbrainz"]["values"]["top50"]["pct"])

    def test_source_years_takes_earliest_per_source_group(self):
        ev = {"a": {"melon_debut": ("2021-03-01", ""), "melon_first": ("2020-11-01", ""), "itunes": ("2020-01-01", ""),
                    "signal": ("2019-01-01", "")}}
        self.assertEqual(sc.source_years(ev), {"a": {"melon": "2020", "itunes": "2020"}})

    def test_handle_agreement_ignores_case(self):
        scopes = {"top50": ["a", "b"], "top300": ["a", "b"], "outcome": []}
        row = sc.handle_agreement_row("agree.ig", "인스타", scopes, {"a": "Band_A", "b": "b1"}, {"a": "band_a", "b": "b2", "c": "x"})
        self.assertEqual(row["values"]["top50"], {"pct": 50.0, "n": 1, "d": 2, "sub": ""})

    def test_festival_dates_compare_editions_present_in_both(self):
        lineups = {"festivals": {"penta": {"editions": {"2025": {"days": ["2025-08-01", "2025-08-02"]},
                                                         "2024": {"days": ["2024-08-02"]}, "2023": {"days": ["2023-08-04"]}}}}}
        catalog = {"festivals": {"인천 펜타포트": {"editions": {"2025": {"dates": ["2025-08-02", "2025-08-01"]},
                                                           "2024": {"dates": ["2024-08-03"]}}}}}
        row = sc.festival_date_row(lineups, catalog, lambda name: "penta" if "펜타포트" in name else None)
        self.assertEqual(row["values"]["all"]["n"], 1)
        self.assertEqual(row["values"]["all"]["d"], 2)


class FreshnessTest(unittest.TestCase):
    def test_over_30_days_share_median_and_undated(self):
        scopes = {"top50": ["a", "b", "c", "d"], "top300": ["a", "b", "c", "d"], "outcome": ["a"]}
        tags = [tag("team", "a", "debut", "2026-11-28"), tag("team", "b", "debut", "2026-10-01"),
                tag("team", "c", "debut", "2026-11-19"), tag("team", "d", "debut", ""),
                tag("team", "a", "link:melon", "2026-11-28"), tag("team", "a", "link:instagram", "2026-09-01"),
                tag("venue", "클럽A", "venue_coords", "2026-11-27"), tag("venue", "딴곳", "venue_coords", "2020-01-01"),
                tag("outcome", "a|p|2025-01-01", "outcome", "2026-11-26"), tag("outcome", "zz|p|2025-01-01", "outcome", "2020-01-01")]
        rows = by_id(sc.freshness_rows(scopes, tags, {"a": ["클럽A"]}, date(2026, 11, 29)))
        v = rows["fresh.debut"]["values"]["top50"]
        self.assertEqual((v["n"], v["d"]), (1, 3))                # 날짜 있는 3개 중 30일 넘은 것 1개
        self.assertEqual(v["pct"], 33.3)
        self.assertEqual(v["median_days"], 10)
        self.assertEqual(v["undated_pct"], 25.0)
        self.assertIn("중앙값 10일", v["sub"])
        self.assertEqual(rows["fresh.link"]["values"]["outcome"]["pct"], 50.0)          # link:* 는 한 줄
        self.assertEqual(rows["fresh.venue_coords"]["values"]["top50"]["d"], 1)         # 그 팀들이 선 공연장만
        self.assertEqual(rows["fresh.outcome"]["values"]["outcome"]["d"], 1)


class AccuracyTest(unittest.TestCase):
    def test_accuracy_uses_latest_month_and_excludes_unsure(self):
        results = {"months": {"2026-10": {"debut": {"right": 1, "wrong": 1, "unsure": 0}},
                              "2026-11": {"debut": {"right": 27, "wrong": 3, "unsure": 2}}}}
        rows = by_id(sc.accuracy_rows(results, {"debut": 30, "genre": 30}, "2026-11"))
        v = rows["acc.debut"]["values"]["all"]
        self.assertEqual((v["pct"], v["n"], v["d"]), (90.0, 27, 30))
        self.assertIn("모름 2", v["sub"])
        g = rows["acc.genre"]["values"]["all"]
        self.assertIsNone(g["pct"])
        self.assertIn("검수 전", g["sub"])


class MachineAgreementTest(unittest.TestCase):
    def test_sample_precheck_is_its_own_row_not_accuracy(self):
        sample = [{"item": "debut", "machine": "agree"}, {"item": "debut", "machine": "agree"}, {"item": "genre", "machine": "disagree"},
                  {"item": "genre", "machine": ""}, {"item": "link"}]
        row = sc.machine_agreement_row(sample)
        self.assertEqual((row["group"], row["id"]), ("agree", "agree.sample_machine"))     # 일치율 묶음 — 사람이 본 정확도와 섞지 않는다
        v = row["values"]["all"]
        self.assertEqual((v["pct"], v["n"], v["d"]), (66.7, 2, 3))
        self.assertIn("판단 없음 2", v["sub"])
        self.assertIsNone(sc.machine_agreement_row([])["values"]["all"]["pct"])


class HistoryTest(unittest.TestCase):
    def rows(self, pct):
        return [{"group": "fill", "id": "fill.debut", "label": "데뷔일", "better": "high",
                 "values": {"top50": {"pct": pct, "n": 1, "d": 2, "sub": ""}, "top300": {"pct": None, "n": 0, "d": 0, "sub": ""}}}]

    def test_week_label(self):
        self.assertEqual(sc.week_label(date(2026, 11, 29)), "2026-W48")
        self.assertEqual(sc.week_label(date(2026, 11, 30)), "2026-W49")

    def test_delta_against_previous_week_only(self):
        history = [{"week": "2026-W47", "date": "2026-11-22", "values": {"fill.debut": {"top50": 40.0}}},
                   {"week": "2026-W48", "date": "2026-11-28", "values": {"fill.debut": {"top50": 49.0}}}]
        out = sc.with_deltas(self.rows(50.0), history, "2026-W48")
        v = out[0]["values"]["top50"]
        self.assertEqual((v["prev"], v["delta"]), (40.0, 10.0))       # 같은 주에 다시 돌린 값과는 비교하지 않음
        self.assertNotIn("delta", out[0]["values"]["top300"])
        self.assertEqual(sc.prev_week(history, "2026-W48"), "2026-W47")

    def test_update_history_replaces_same_week_and_keeps_order(self):
        history = [{"week": "2026-W47", "date": "2026-11-22", "values": {}},
                   {"week": "2026-W48", "date": "2026-11-28", "values": {"fill.debut": {"top50": 49.0}}}]
        out = sc.update_history(history, "2026-W48", "2026-11-29", self.rows(50.0))
        self.assertEqual([h["week"] for h in out], ["2026-W47", "2026-W48"])
        self.assertEqual(out[-1]["values"], {"fill.debut": {"top50": 50.0}})
        self.assertEqual(out[-1]["date"], "2026-11-29")
        self.assertEqual(len(history[1]["values"]["fill.debut"]), 1)     # 원본은 그대로


class BaselineTest(unittest.TestCase):
    def rows(self):
        def r(rid, label, pct):
            return {"group": "fill", "id": rid, "label": label, "better": "high", "values": {"top300": {"pct": pct, "n": 1, "d": 2, "sub": ""}}}
        return [r("fill.debut", "데뷔일(첫 발매)", 48.0), r("fill.genre_confirmed", "장르 (확인)", 56.0), r("fill.photo", "사진", 19.7),
                r("fill.player", "바로 듣기", 41.0), r("fill.link_instagram", "링크 · 인스타그램", 66.0)]

    def test_summary_compares_named_items_with_a_fixed_morning(self):
        baseline = {"label": "11-28 아침", "values": {"fill.debut": {"top300": 31.0}, "fill.genre_confirmed": {"top300": 30.0},
                                                  "fill.photo": {"top300": 0.0}, "fill.link_instagram": {"top300": 66.0}}}
        s = sc.baseline_summary(self.rows(), baseline)
        self.assertEqual(s["label"], "11-28 아침")
        self.assertEqual(s["items"][0], {"id": "fill.debut", "label": "데뷔일", "before": 31.0, "after": 48.0, "delta": 17.0})
        self.assertEqual([i["label"] for i in s["items"]], ["데뷔일", "장르 확인", "사진", "바로 듣기", "인스타"])
        self.assertIsNone(s["items"][3]["before"])                    # 그때는 표가 없던 항목
        self.assertEqual(s["text"], "11-28 아침 대비 (상위 300): 데뷔일 31.0 → 48.0% (▲17.0) · 장르 확인 30.0 → 56.0% (▲26.0) · "
                                    "사진 0.0 → 19.7% (▲19.7) · 바로 듣기 없음 → 41.0% · 인스타 66.0 → 66.0% (→)")

    def test_baseline_from_an_old_commit_marks_missing_tables(self):
        files = {"docs/lab/data/teams.csv": [{"team_key": "a", "first_release": "2021-01-01", "primary_genre": "록", "genre_confidence": "profile"},
                                             {"team_key": "b", "first_release": "", "primary_genre": "", "genre_confidence": ""}],
                 "docs/lab/data/links.csv": [{"team_key": "a", "platform": "instagram"}], "docs/lab/data/images.csv": [],
                 "docs/lab/data/outcomes.csv": [], "docs/lab/data/snapshots/2026-11-28.csv": [{"team_key": "a", "rank": "1"}, {"team_key": "b", "rank": "2"}]}
        old = (sc._git_csv, sc.subprocess.run)

        class Done:
            returncode, stdout = 0, "docs/lab/data/snapshots/2026-11-28.csv\ndocs/lab/data/snapshots/index.json\n"
        sc._git_csv = lambda rev, path: files.get(path)
        sc.subprocess.run = lambda *a, **k: Done()
        try:
            base = sc.make_baseline("abc1234", "11-28 아침")
        finally:
            sc._git_csv, sc.subprocess.run = old
        self.assertEqual(base["values"]["fill.debut"]["top300"], 50.0)
        self.assertEqual(base["values"]["fill.link_instagram"]["top50"], 50.0)
        self.assertEqual(base["values"]["fill.photo"]["top300"], 0.0)        # 표는 있었고 비어 있었음
        self.assertIsNone(base["values"]["fill.player"]["top300"])           # 그때는 표가 없었음
        self.assertEqual(base["snapshot"], "2026-11-28")

    def test_no_baseline_no_summary(self):
        self.assertIsNone(sc.baseline_summary(self.rows(), {}))


class RenderTest(unittest.TestCase):
    def test_markdown_shows_values_and_arrows(self):
        rows = [{"group": "fill", "id": "fill.debut", "label": "데뷔일", "better": "high",
                 "values": {"top50": {"pct": 50.0, "n": 1, "d": 2, "sub": "", "prev": 40.0, "delta": 10.0},
                            "top300": {"pct": 30.0, "n": 3, "d": 10, "sub": "", "prev": 35.0, "delta": -5.0},
                            "outcome": {"pct": None, "n": 0, "d": 0, "sub": ""}}}]
        card = {"generated": "2026-11-29T10:00+09:00", "as_of": "2026-11-28", "week": "2026-W48", "prev_week": "2026-W47",
                "scopes": [{"id": "top50", "label": "상위 50", "teams": 50}], "rows": rows, "tag_coverage": [], "history": []}
        md = sc.render_md(card)
        self.assertIn("50.0% ▲10.0 (1/2)", md)
        self.assertIn("30.0% ▼5.0 (3/10)", md)
        self.assertIn("| 데뷔일 |", md)
        self.assertNotIn("/Users/", md)


if __name__ == "__main__":
    unittest.main()
