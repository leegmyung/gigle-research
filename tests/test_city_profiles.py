"""city_profiles: 도시 층 — 도시별 프로필, 팀별 활동 도시, 지방 → 서울 흐름, 교차 검증용 특징."""
import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import city_profiles as cp  # noqa: E402

AS_OF = date(2026, 11, 27)
CITY = {"홍대A": "서울", "홍대B": "서울", "부산C": "부산", "대구D": "대구"}
MASTER = [{"name": "홍대A", "city": "서울", "in_our_data": True}, {"name": "홍대B", "city": "서울", "in_our_data": True},
          {"name": "서울없음", "city": "서울", "in_our_data": False}, {"name": "부산C", "city": "부산", "in_our_data": True},
          {"name": "대구D", "city": "대구", "in_our_data": True}]
TEAMS = {"p": "부산팀", "s": "서울팀", "d": "대구팀", "w": "우승팀"}


def _gigs():
    return [
        ("p", date(2024, 1, 10), "부산C"), ("p", date(2024, 2, 1), "부산C"), ("p", date(2024, 7, 10), "홍대A"),
        ("s", date(2026, 3, 1), "홍대A"), ("s", date(2026, 3, 1), "홍대B"),
        ("d", date(2026, 6, 1), "대구D"),
        ("w", date(2023, 5, 1), "부산C"), ("w", date(2023, 9, 1), "홍대B"),          # 정답(2024-01-01) 전에 부산·서울
        ("s", date(2027, 1, 5), "홍대A"),                                            # 예정 공연
        ("x", date(2026, 1, 1), "모르는곳"),                                         # 도시 모름
    ]


OUTCOMES = [{"team_key": "w", "announced_date": date(2024, 1, 1), "counted": True, "program_label": "헬로루키", "grade": "S"}]
SNAP = {"s": (2, 8.0), "p": (5, 6.0), "d": (9, 3.0)}


class CityOfTest(unittest.TestCase):
    def test_unknown_venue_gets_unknown_city(self):
        self.assertEqual(cp.city_for("모르는곳", CITY), cp.UNKNOWN_CITY)
        self.assertEqual(cp.city_for("부산C", CITY), "부산")


class TeamCitiesTest(unittest.TestCase):
    def setUp(self):
        self.rows = {r["team_key"]: r for r in cp.team_cities(_gigs(), CITY, AS_OF)}

    def test_home_city_is_most_nights_and_counts_cities(self):
        p = self.rows["p"]
        self.assertEqual((p["home_city"], p["cities"], p["nights"]), ("부산", 2, 3))
        self.assertEqual(self.rows["s"]["cities"], 1)
        self.assertEqual(self.rows["s"]["nights"], 2)                 # 예정 공연 제외, 같은 날 두 곳 = 2

    def test_local_to_seoul_months(self):
        p = self.rows["p"]
        self.assertEqual((p["first_city"], p["first_date"], p["seoul_first_date"]), ("부산", "2024-01-10", "2024-07-10"))
        self.assertEqual(p["months_to_seoul"], 6)
        self.assertEqual(self.rows["s"]["months_to_seoul"], "")      # 서울에서 시작한 팀
        self.assertEqual(self.rows["d"]["seoul_first_date"], "")     # 아직 서울 공연 없음

    def test_unknown_city_only_team_has_blank_home(self):
        self.assertEqual(self.rows["x"]["home_city"], "")
        self.assertEqual(self.rows["x"]["cities"], 0)

    def test_csv_columns(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "team_cities.csv"
            cp.write_team_cities(list(self.rows.values()), path)
            with open(path, encoding="utf-8") as f:
                header = next(csv.reader(f))
        self.assertEqual(header, list(cp.TEAM_CITY_FIELDS))


CITY2 = {**CITY, "대전E": "대전", "광주F": "광주"}


def _base_rows(gigs):
    return {r["team_key"]: r for r in cp.team_cities(gigs, CITY2, AS_OF)}


class TeamBaseTest(unittest.TestCase):
    """주 활동 도시 = 최근 2년 공연 도시 분포 (없으면 전체), base = local·seoul·mixed·''(근거 부족)."""

    def test_recent_two_years_decide_home(self):
        old_busan = [("m", date(2022, m, 1), "부산C") for m in range(1, 7)]          # 옛날엔 부산 6번
        recent_seoul = [("m", date(2026, 3, 1), "홍대A"), ("m", date(2026, 5, 1), "홍대B")]
        r = _base_rows(old_busan + recent_seoul)["m"]
        self.assertEqual((r["home_city"], r["base"], r["nights_2y"]), ("서울", "seoul", 2))
        self.assertEqual(r["first_city"], "부산")                                      # 첫 무대 도시는 그대로

    def test_local_base_needs_two_nights_and_share(self):
        gigs = [("l", date(2025, 6, 1), "부산C"), ("l", date(2026, 2, 1), "부산C"), ("l", date(2026, 4, 1), "홍대A")]
        r = _base_rows(gigs)["l"]
        self.assertEqual((r["home_city"], r["base"], r["home_share_2y"], r["seoul_nights_2y"]), ("부산", "local", 0.67, 1))

    def test_tie_is_mixed_and_home_is_latest_city(self):
        gigs = [("t", date(2026, 9, 18), "부산C"), ("t", date(2026, 9, 19), "홍대A")]   # 해외 팀 투어 같은 모양
        r = _base_rows(gigs)["t"]
        self.assertEqual((r["home_city"], r["base"]), ("서울", "mixed"))

    def test_spread_out_team_is_mixed(self):
        gigs = [("w2", date(2026, 1, 1), "부산C"), ("w2", date(2026, 2, 1), "부산C"), ("w2", date(2026, 3, 1), "홍대A"),
                ("w2", date(2026, 4, 1), "대구D"), ("w2", date(2026, 5, 1), "대전E"), ("w2", date(2026, 6, 1), "광주F")]
        r = _base_rows(gigs)["w2"]
        self.assertEqual((r["home_city"], r["base"], r["away_cities_2y"]), ("부산", "mixed", 4))

    def test_touring_local_band_with_clear_top_city_is_local(self):
        # 비제로 같은 모양: 부산이 가장 많고(3번 이상·서울보다 많음) 동점 없음 — 투어가 많아 비율이 40% 밑이어도 지방 기반
        gigs = [("tour", date(2026, m, 1), "부산C") for m in (1, 2, 3)] + \
               [("tour", date(2026, m, 1), "대구D") for m in (4, 5)] + \
               [("tour", date(2026, m, 1), "홍대A") for m in (6, 7)] + \
               [("tour", date(2026, 8, 1), "대전E"), ("tour", date(2026, 9, 1), "광주F")]
        r = _base_rows(gigs)["tour"]
        self.assertEqual((r["home_city"], r["base"], r["home_share_2y"]), ("부산", "local", 0.33))

    def test_foreign_team_is_not_local(self):
        # 내한 공연을 한 지방 도시에서 2번 — 예전엔 '지방 기반'으로 잡혔다 (config/foreign_teams.json)
        gigs = [("f", date(2025, 6, 25), "부산C"), ("f", date(2026, 4, 5), "부산C")]
        rows = {r["team_key"]: r for r in cp.team_cities(gigs, CITY2, AS_OF, foreign={"f"})}
        self.assertEqual((rows["f"]["home_city"], rows["f"]["base"]), ("부산", "foreign"))

    def test_single_night_is_not_enough(self):
        r = _base_rows([("one", date(2026, 8, 8), "부산C")])["one"]
        self.assertEqual((r["home_city"], r["base"]), ("부산", ""))

    def test_old_columns_stay_first(self):
        self.assertEqual(cp.TEAM_CITY_FIELDS[:8], ("team_key", "home_city", "cities", "first_city", "first_date",
                                                   "seoul_first_date", "months_to_seoul", "nights"))
        for col in ("nights_2y", "home_share_2y", "seoul_nights_2y", "away_cities_2y", "base"):
            self.assertIn(col, cp.TEAM_CITY_FIELDS)


try:
    import duckdb  # noqa: E402
except ImportError:  # 시스템 python 에는 없을 수 있다 (.venv/bin/python 으로 돌림)
    duckdb = None


@unittest.skipUnless(duckdb, "duckdb 가 없음")
class TeamCitiesSqlTableTest(unittest.TestCase):
    def test_wider_csv_still_loads_first_eight_columns(self):
        import lab_sql
        rows = cp.team_cities(_gigs(), CITY, AS_OF)
        with tempfile.TemporaryDirectory() as d:
            cp.write_team_cities(rows, Path(d) / "team_cities.csv")
            con = duckdb.connect()
            lab_sql.load_extras(con, Path(d), capacity_path=None)
            got = con.execute("SELECT home_city, nights FROM team_cities WHERE team_key = 'p'").fetchone()
        self.assertEqual(got, ("부산", 3))


class CityTrendVisitorsTest(unittest.TestCase):
    def setUp(self):
        gigs = [
            ("s1", date(2026, 3, 1), "홍대A"), ("s1", date(2026, 4, 1), "홍대B"), ("s1", date(2026, 6, 1), "부산C"),  # 서울 팀 원정
            ("s1", date(2026, 7, 1), "홍대A"),
            ("b1", date(2026, 2, 1), "부산C"), ("b1", date(2026, 5, 1), "부산C"),                                      # 부산 팀
            ("old", date(2025, 3, 1), "부산C"),                                                                         # 지난해 1년
        ]
        rows = cp.team_cities(gigs, CITY2, AS_OF)
        self.p = cp.build_city_profiles(gigs, {"s1": "서울원정팀", "b1": "부산팀"}, [], {}, CITY2, MASTER, AS_OF,
                                        team_rows=rows)

    def test_seoul_teams_visiting_this_city(self):
        v = self.p["부산"]["seoul_visitors"]
        self.assertEqual(v["teams"], 1)
        self.assertEqual(v["list"], [{"team_key": "s1", "name": "서울원정팀", "nights": 1, "last": "2026-06-01"}])
        self.assertNotIn("seoul_visitors", self.p["서울"])                             # 서울 자신은 없음

    def test_base_candidates_count_per_city(self):
        gigs = [("b1", date(2026, 2, 1), "부산C"), ("b1", date(2026, 5, 1), "부산C"),     # 부산 기반 후보
                ("b2", date(2026, 2, 1), "부산C"), ("b2", date(2026, 5, 1), "부산C"),     # 부산 기반이지만 후보 아님
                ("s1", date(2026, 3, 1), "홍대A"), ("s1", date(2026, 4, 1), "홍대B")]     # 서울 기반 후보
        rows = cp.team_cities(gigs, CITY2, AS_OF)
        p = cp.build_city_profiles(gigs, {}, [], {"b1": (3, 5.0), "s1": (1, 7.0)}, CITY2, MASTER, AS_OF, team_rows=rows)
        self.assertEqual((p["부산"]["base_candidates"], p["서울"]["base_candidates"]), (1, 1))

    def test_teams_previous_year_for_trend(self):
        self.assertEqual((self.p["부산"]["teams_1y"], self.p["부산"]["teams_prev_1y"]), (2, 1))


class CityProfilesTest(unittest.TestCase):
    def setUp(self):
        self.p = cp.build_city_profiles(_gigs(), TEAMS, OUTCOMES, SNAP, CITY, MASTER, AS_OF)

    def test_venue_counts_master_vs_ours(self):
        seoul = self.p["서울"]
        self.assertEqual((seoul["venues_master"], seoul["venues_master_in_data"], seoul["venues_with_gigs"]), (3, 2, 2))

    def test_nights_monthly_and_upcoming(self):
        seoul = self.p["서울"]
        self.assertEqual(seoul["nights"], 4)                         # (2024-07-10 A) (2026-03-01 A) (2026-03-01 B) (2023-09-01 B)
        self.assertEqual(seoul["monthly"]["2026-03"], 2)
        self.assertEqual(seoul["upcoming_nights"], 1)

    def test_teams_last_year_and_first_stage_city(self):
        self.assertEqual(self.p["서울"]["teams_1y"], 1)              # s
        self.assertEqual(self.p["부산"]["first_stage_teams"], 2)     # p, w 의 첫 무대 도시
        self.assertEqual(self.p["서울"]["first_stage_teams"], 1)     # s
        self.assertEqual(self.p["대구"]["first_stage_teams_1y"], 1)

    def test_later_winners_played_city_before_outcome(self):
        self.assertEqual([w["team_key"] for w in self.p["부산"]["later_winners"]], ["w"])
        self.assertEqual(self.p["부산"]["later_winners"][0]["first_here"], "2023-05-01")
        self.assertEqual(self.p["서울"]["later_winners_total"], 1)

    def test_top_candidates_and_top_venues(self):
        self.assertEqual([t["team_key"] for t in self.p["서울"]["top_candidates"]], ["s", "p"])
        self.assertEqual(self.p["서울"]["top_venues"][0], ["홍대A", 2])
        self.assertNotIn(cp.UNKNOWN_CITY, self.p)                     # 도시 모름은 프로필로 만들지 않음


class FlowTest(unittest.TestCase):
    def test_local_to_seoul_summary(self):
        rows = cp.team_cities(_gigs(), CITY, AS_OF)
        flow = cp.seoul_flow(rows)
        self.assertEqual(flow["local_start"], 3)                      # p·w(부산), d(대구)
        self.assertEqual(flow["reached_seoul"], 2)                    # p, w
        self.assertEqual(flow["by_first_city"]["부산"], {"teams": 2, "reached": 2, "median_months": 5})


class ArgsTest(unittest.TestCase):
    def test_data_only_skips_doc_and_eval(self):
        args = cp.parse_args(["--data-only"])
        self.assertTrue(args.no_eval)
        self.assertIsNone(args.doc)

    def test_default_writes_doc(self):
        self.assertEqual(cp.parse_args([]).doc, cp.DOC)


class FeaturesTest(unittest.TestCase):
    def test_features_use_only_gigs_before_cutoff(self):
        f = cp.city_features(_gigs(), CITY, date(2024, 3, 1), lookback_years=3)
        self.assertEqual(f["p"]["came_to_seoul"], 0.0)               # 서울 공연(2024-07)은 기준일 뒤
        self.assertEqual(f["p"]["non_seoul_base"], 1.0)
        self.assertEqual(f["w"]["came_to_seoul"], 1.0)
        self.assertEqual(f["w"]["city_count"], 1.0)                   # 부산·서울 = 2곳 → 1
        self.assertEqual(f["w"]["recent_seoul_arrival"], 1.0)         # 서울 첫 공연 2023-09 (기준일 전 1년 안)
        self.assertNotIn("s", f)

    def test_local_base_feature_uses_new_rule_before_cutoff(self):
        # 새 정의(최근 2년 · 동점·근거 부족·해외 팀은 아님) — 점수 실험용 특징 (점수는 안 바꿈, 제안만)
        f = cp.city_features(_gigs(), CITY, date(2024, 3, 1), lookback_years=3)
        self.assertEqual(f["p"]["local_base_2y"], 1.0)                # 기준일 전 부산 2번 (2024-01·02)
        self.assertEqual(f["w"]["local_base_2y"], 0.0)                # 부산 1·서울 1 동점 → mixed
        g = cp.city_features(_gigs(), CITY, date(2024, 3, 1), lookback_years=3, foreign={"p"})
        self.assertEqual(g["p"]["local_base_2y"], 0.0)                # 해외 팀이면 지방 기반 아님
        self.assertIn("local_base_2y", cp.NAMES)

    def test_seoul_start_is_not_arrival(self):
        f = cp.city_features(_gigs(), CITY, AS_OF, lookback_years=3)
        self.assertEqual(f["s"], {"came_to_seoul": 0.0, "non_seoul_base": 0.0, "city_count": 0.0,
                                  "recent_seoul_arrival": 0.0, "local_base_2y": 0.0})


if __name__ == "__main__":
    unittest.main()


class CreditTest(unittest.TestCase):
    """KOPIS 이용 조건: KOPIS 공연이 도시 숫자에 들어가면 앱 도시 화면에 출처 줄 (payload credits)."""

    def test_credit_sources_only_counted_kopis_gigs(self):
        rows = [{"branch": "공연", "source": "kopis", "role": "pending"},
                {"branch": "공연", "source": "indistreet", "role": "discovery"},
                {"branch": "큐레이션", "source": "kopis", "role": "pending"}]
        self.assertEqual(cp.gig_credit_sources(rows), ["kopis"])
        self.assertEqual(cp.gig_credit_sources([{"branch": "공연", "source": "kopis", "role": "excluded"}]), [])
        self.assertEqual(cp.gig_credit_sources([]), [])

    def test_payload_carries_credits(self):
        out = cp.payload({}, {}, date(2026, 11, 29), credits=["kopis"])
        self.assertEqual(out["credits"], ["kopis"])
        self.assertEqual(cp.payload({}, {}, date(2026, 11, 29))["credits"], [])
