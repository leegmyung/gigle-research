"""항목별 정확도 표본 검사 (scripts/quality_sample.py) — 매달 고정 씨앗으로 항목마다 30개."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import quality_sample as qs  # noqa: E402


def team(key, debut="2021-03-01", genre="록·밴드", conf="profile"):
    return {"team_key": key, "display_name": key.upper(), "first_release": debut, "primary_genre": genre,
            "genre_confidence": conf}


class DrawTest(unittest.TestCase):
    def test_same_seed_same_sample_regardless_of_input_order(self):
        pop = [f"t{i}" for i in range(100)]
        a = qs.draw(pop, 30, "2026-11:debut")
        b = qs.draw(list(reversed(pop)), 30, "2026-11:debut")
        self.assertEqual(a, b)
        self.assertEqual(len(set(a)), 30)

    def test_other_month_gives_other_sample_and_small_population_is_taken_whole(self):
        pop = [f"t{i}" for i in range(100)]
        self.assertNotEqual(qs.draw(pop, 30, "2026-11:debut"), qs.draw(pop, 30, "2026-12:debut"))
        self.assertEqual(sorted(qs.draw(["a", "b"], 30, "x")), ["a", "b"])


class BuildSampleTest(unittest.TestCase):
    def setUp(self):
        self.teams = {f"t{i}": team(f"t{i}") for i in range(40)}
        self.teams["empty"] = team("empty", debut="", genre="")
        self.scope = {k: (i + 1 if i < 30 else None) for i, k in enumerate(self.teams)}
        self.links = [{"team_key": "t1", "platform": "instagram", "url": "https://www.instagram.com/t1/"},
                      {"team_key": "t1", "platform": "melon", "url": "https://www.melon.com/artist/detail.htm?artistId=1"},
                      {"team_key": "t2", "platform": "bugs", "url": "https://music.bugs.co.kr/artist/2"}]
        self.signals = [{"team_key": "t3", "branch": "공연", "source": "indistreet", "signal_date": "2026-05-08", "venue": "클럽A"},
                        {"team_key": "t3", "branch": "발매", "source": "bugs", "signal_date": "2026-05-01", "venue": ""},
                        {"team_key": "t4", "branch": "공연", "source": "indiego", "signal_date": "2026-06-01", "venue": ""}]
        self.outcomes = [{"team_key": "t5", "program_label": "CJ 튠업", "result": "selected", "announced_date": "2025-06-26",
                          "counted": "true"}]

    def build(self, month="2026-11", n=30):
        return qs.build_sample(month, self.scope, self.teams, self.links, self.signals, self.outcomes, n=n)

    def test_each_item_has_at_most_n_rows_one_per_team(self):
        rows = self.build(n=10)
        by = {}
        for r in rows:
            by.setdefault(r["item"], []).append(r["team_key"])
        self.assertEqual(len(by["debut"]), 10)
        self.assertEqual(len(by["genre"]), 10)
        for item, keys in by.items():
            self.assertEqual(len(keys), len(set(keys)), item)

    def test_rows_fit_the_review_screen(self):
        rows = self.build()
        r = next(x for x in rows if x["item"] == "debut")
        self.assertEqual(r["reason"], "sample_debut@2026-11")          # 달이 바뀌면 새 검수 키
        self.assertEqual(r["reason_label"], "표본 · 데뷔일")
        self.assertEqual(r["month"], "2026-11")
        self.assertIn("2021-03-01", r["detail"])
        for col in qs.COLUMNS:
            self.assertIn(col, r)

    def test_only_existing_values_are_sampled(self):
        rows = self.build()
        self.assertNotIn("empty", {r["team_key"] for r in rows if r["item"] in ("debut", "genre")})
        link = [r for r in rows if r["item"] == "link"]
        self.assertEqual({r["team_key"] for r in link}, {"t1"})          # 주요 4개 플랫폼만, 팀마다 한 줄
        self.assertTrue(link[0]["evidence_url"].startswith("https://"))
        lineup = [r for r in rows if r["item"] == "lineup"]
        self.assertEqual([r["team_key"] for r in lineup], ["t3"])        # 공연장 이름이 있는 공연만
        self.assertIn("클럽A", lineup[0]["detail"])
        outcome = [r for r in rows if r["item"] == "outcome"]
        self.assertIn("CJ 튠업", outcome[0]["detail"])

    def test_deterministic(self):
        self.assertEqual(self.build(), self.build())


class CurrentTest(unittest.TestCase):
    def test_same_month_file_is_kept(self):
        self.assertTrue(qs.is_current([{"month": "2026-11"}], "2026-11"))
        self.assertFalse(qs.is_current([{"month": "2026-10"}], "2026-11"))
        self.assertFalse(qs.is_current([], "2026-11"))


if __name__ == "__main__":
    unittest.main()


class LabelTest(unittest.TestCase):
    def test_item_labels_use_easy_words(self):
        # 검수 화면 '표본 · …' 묶음 이름 — 안쪽 말 '정답' 대신 '수상·선정' (2026-11-29 한 바퀴 점검)
        self.assertEqual(qs.ITEMS["outcome"], "수상·선정")
        self.assertFalse(any("정답" in v for v in qs.ITEMS.values()))
