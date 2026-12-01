"""점수 v3 — '최근 12개월 발매 수'(score_options 의 (b))를 본 점수에 넣은 것 (2026-12-01 사용자 결정 "발매 수만 넣기").

정의(score_options.feature_tables 의 (b)와 같음):
  - 발매 신호(branch = '발매') 중 출처 bugs·poclanos·muzeplatform, 기준일 전 1년(기준일 − 1년 ≤ 날짜 < 기준일) 행 수
    (신호 역할과 상관없이 — 이 출처들은 '검증 대기'라 후보군·다른 특징에는 안 쓰임)
  - 기준일마다 '기본 후보군'(신인 3년·유명 제외 규칙·kopis_only 제외·기준일 전 정답 없음, 장르 거르기 전)에서
    평균 0·표준편차 1로 맞춘 값(release_z). 표준편차 0(모두 같음)이면 0.
  - 점수 += w_release × release_z (기본 1점/표준편차, 매크로 인자 기본은 0 — 안 넘기면 v2 그대로)
duckdb 가 없으면 SQL 시험은 건너뛴다.
"""
import statistics
import sys
import unittest
from pathlib import Path

try:
    import duckdb
except ImportError:
    duckdb = None

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import lab_sql  # noqa: E402
import score_tune as st  # noqa: E402

CUTOFF = "2025-01-01"
POOL_ARGS = "3, 3, true, 'any', 24, '{genre}', ['공연','선정·지원','발매','큐레이션'], 1, 1, 0, 0, 0, 1, 3, 0, 1, 2, 0.5"


def release_db():
    from test_lab_sql import fixture_db
    con = fixture_db()
    con.execute("""INSERT INTO signals (team_key, branch, source, program, stage_rank, signal_date, venue, role) VALUES
        ('a','발매','bugs','',NULL,'2024-03-01','','pending'),
        ('a','발매','poclanos','',NULL,'2024-09-01','','pending'),
        ('a','발매','muzeplatform','',NULL,'2024-12-31','','pending'),
        ('a','발매','bugs','',NULL,'2025-01-01','','pending'),        -- 기준일 당일 → 안 셈(미래)
        ('a','발매','bugs','',NULL,'2025-06-01','','pending'),        -- 기준일 뒤 → 안 셈(미래)
        ('a','발매','bugs','',NULL,'2023-12-31','','pending'),        -- 1년보다 앞 → 안 셈
        ('a','발매','melon','',NULL,'2024-05-01','','pending'),       -- 다른 출처 → 안 셈
        ('b','발매','bugs','',NULL,'2024-02-01','','pending'),
        ('f','발매','poclanos','',NULL,'2024-04-01','','pending')""")
    return con


def scored(con, cutoff=CUTOFF, extra="", genre="", newcomer=3, famous="true"):
    args = POOL_ARGS.format(genre=genre).replace("3, 3, true", f"3, {newcomer}, {famous}", 1)
    q = f"SELECT * FROM lab_scored(DATE '{cutoff}', {args}{', ' + extra if extra else ''})"
    cur = con.execute(q)
    cols = [d[0] for d in cur.description]
    return {r[0]: dict(zip(cols, r)) for r in cur.fetchall()}


@unittest.skipIf(duckdb is None, "duckdb 없음")
class ReleaseFeatureSqlTest(unittest.TestCase):
    def setUp(self):
        self.con = release_db()

    def test_counts_only_release_sources_in_year_before_cutoff(self):
        pool = scored(self.con)
        self.assertEqual(pool["a"]["rel12"], 3)       # bugs·poclanos·muzeplatform 1년 안 3건 (당일·뒤·1년 앞·melon 제외)
        self.assertEqual(pool["b"]["rel12"], 1)

    def test_same_team_same_day_from_two_sources_counts_once(self):
        """벅스·포크라노스가 같은 발매를 같은 날 둘 다 실으면 1건 (2026-12-01 데이터 고침)."""
        self.con.execute("""INSERT INTO signals (team_key, branch, source, program, stage_rank, signal_date, venue, role) VALUES
            ('a','발매','poclanos','',NULL,'2024-03-01','','pending'),
            ('b','발매','poclanos','',NULL,'2024-02-01','','pending'),
            ('b','발매','muzeplatform','',NULL,'2024-02-01','','pending')""")
        pool = scored(self.con)
        self.assertEqual(pool["a"]["rel12"], 3)
        self.assertEqual(pool["b"]["rel12"], 1)

    def test_rel_transform_log_and_cap4_standardize_transformed_count(self):
        self.con.execute("""INSERT INTO signals (team_key, branch, source, program, stage_rank, signal_date, venue, role) VALUES
            ('a','발매','bugs','',NULL,'2024-05-01','','pending'),
            ('a','발매','bugs','',NULL,'2024-06-01','','pending'),
            ('a','발매','bugs','',NULL,'2024-07-01','','pending')""")   # a = 6건
        import math
        for tf, fn in (("raw", float), ("log", lambda n: math.log1p(n)), ("cap4", lambda n: float(min(n, 4)))):
            pool = scored(self.con, extra=f"rel_transform := '{tf}'")
            self.assertEqual(pool["a"]["rel12"], 6, tf)                       # 화면에 보이는 건수는 그대로
            ref = [r for r in pool.values() if not r["had_outcome"]]
            vals = [fn(r["rel12"]) for r in ref]
            mean, sd = statistics.fmean(vals), statistics.pstdev(vals)
            for r in ref:
                self.assertAlmostEqual(r["release_z"], (fn(r["rel12"]) - mean) / sd, places=9, msg=tf)

    def test_team_without_release_is_zero_and_gets_below_average_points(self):
        pool = scored(self.con, extra="w_release := 1")
        self.assertEqual(pool["e"]["rel12"], 0)
        self.assertLess(pool["e"]["release_z"], 0)
        self.assertAlmostEqual(pool["e"]["pts_release"], pool["e"]["release_z"])

    def test_z_is_standardized_over_default_pool_without_prior_outcome(self):
        pool = scored(self.con)
        ref = [r for r in pool.values() if not r["had_outcome"]]   # f 는 기준일 전 정답 → 기준에서 빠짐
        self.assertIn(True, [r["had_outcome"] for r in pool.values()])
        vals = [float(r["rel12"]) for r in ref]
        mean, sd = statistics.fmean(vals), statistics.pstdev(vals)
        for r in ref:
            self.assertAlmostEqual(r["release_z"], (r["rel12"] - mean) / sd, places=9)
        self.assertAlmostEqual(pool["f"]["release_z"], (1 - mean) / sd, places=9)   # 기준 밖 팀도 같은 평균·표준편차로

    def test_z_does_not_change_with_genre_filter_or_wide_newcomer_call(self):
        base = scored(self.con)
        rock = scored(self.con, genre="록·밴드")
        self.assertEqual(list(rock), ["a"])
        self.assertAlmostEqual(rock["a"]["release_z"], base["a"]["release_z"])
        wide = scored(self.con, newcomer=50, famous="false")   # 팀 상세·관심 팀 화면이 쓰는 넓은 호출
        self.assertAlmostEqual(wide["a"]["release_z"], base["a"]["release_z"])

    def test_no_release_source_rows_gives_zero(self):
        from test_lab_sql import fixture_db
        pool = scored(fixture_db(), extra="w_release := 1")   # 발매 출처 신호가 하나도 없는 기준일
        self.assertTrue(pool)
        self.assertTrue(all(r["rel12"] == 0 and r["release_z"] == 0 and r["pts_release"] == 0 for r in pool.values()))

    def test_weight_defaults_to_zero_and_adds_to_score(self):
        off, on = scored(self.con), scored(self.con, extra="w_release := 1")
        for k in off:
            self.assertEqual(off[k]["pts_release"], 0)
            self.assertAlmostEqual(on[k]["score"] - off[k]["score"], on[k]["release_z"])

    def test_release_signals_do_not_change_pool_or_other_features(self):
        from test_lab_sql import fixture_db
        before, after = scored(fixture_db()), scored(self.con)
        self.assertEqual(sorted(before), sorted(after))
        for k in before:
            self.assertEqual(before[k]["n_branch"], after[k]["n_branch"])
            self.assertEqual(before[k]["score"], after[k]["score"])

    def test_candidates_sql_uses_default_release_weight(self):
        self.assertEqual(lab_sql.DEFAULTS["w_release"], "1")
        self.assertEqual(lab_sql.DEFAULTS["rel_transform"], "'cap4'")   # 사용자 결정 2026-12-01: 4건까지만 세기
        sql = lab_sql.fill((lab_sql.SQL_DIR / "candidates.sql").read_text(encoding="utf-8"),
                           as_of=f"'{CUTOFF}'", only_no_outcome="false")
        cur = self.con.execute(sql)
        cols = [d[0] for d in cur.description]
        got = {r[0]: dict(zip(cols, r)) for r in cur.fetchall()}
        self.assertIn("pts_release", cols)
        self.assertIn("rel12", cols)
        self.assertLess(got["e"]["pts_release"], 0)
        self.assertGreater(got["a"]["pts_release"], 0)


class ReleaseScorePythonTest(unittest.TestCase):
    ROW = {"n_branch": 2, "best_stage": 1, "peer_selected": 0, "dmz": 0, "gigs_1y": 0, "outlets": 1,
           "recent180": 0, "venues": 1, "peer_winner": 0, "context_outlets": 0, "collab_est": 0}

    def test_score_adds_release_z_times_weight(self):
        w = st.default_weights()
        self.assertEqual(w["w_release"], 1.0)
        base = st.score(self.ROW, {**w, "w_release": 0})
        self.assertAlmostEqual(st.score({**self.ROW, "release_z": 1.5}, w) - base, 1.5)

    def test_rows_without_release_column_score_as_before(self):
        w = st.default_weights()
        self.assertAlmostEqual(st.score(self.ROW, w), st.score(self.ROW, {**w, "w_release": 0}))

    def test_v2_has_no_release_weight_and_v3_is_current_default(self):
        import validation_expand as ve
        self.assertEqual(ve.V2.get("w_release", 0), 0)
        self.assertEqual(ve.V3, st.default_weights())
        self.assertEqual({k: v for k, v in ve.V3.items() if k != "w_release"}, ve.V2)

    def test_score_version_is_v3(self):
        import prediction_log as pl
        self.assertEqual(lab_sql.SCORE_VERSION, "v3")
        self.assertEqual(pl.SCORE_VERSION, "v3")


if __name__ == "__main__":
    unittest.main()
