"""새 공연 찾기 앱(site/, Evidence)의 데이터 입구 SQL을 가짜 파일로 돌려 본다.

site/sources/gigs/initialize.sql([A] docs/data/events.parquet)이 만드는 뷰(src_event_rows·src_teams·src_venues) 위에서
events·event_teams·teams·venues·areas 쿼리가 기대한 모양으로 나오는지 확인한다.
경로는 Evidence처럼 site/ 폴더 기준('../docs/lab/data/...')이라, 임시 폴더에 같은 배치를 만든다.
duckdb가 없으면 건너뛴다.
"""
import csv
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

try:
    import duckdb
except ImportError:  # 시스템 파이썬에는 없을 수 있음
    duckdb = None

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "site" / "sources" / "gigs"
TODAY = date.today()


def _d(days):
    return (TODAY + timedelta(days=days)).isoformat()


def _write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _write_events_parquet(path):
    """scripts/build_events.py 가 만드는 공연 한 줄 표 모양(필요한 칸만)."""
    con = duckdb.connect()
    con.execute("""
        CREATE TABLE ev(event_id VARCHAR, kind VARCHAR, title VARCHAR, "date" DATE, start_time VARCHAR,
                        venue_key VARCHAR, venue_name VARCHAR, lineup VARCHAR[], ticket_url VARCHAR,
                        sources VARCHAR[])
    """)
    rows = [
        ("e1", "공연", "클럽 밤", _d(2), "19:30", "클럽1", "클럽 하나", ["a", "b"], "https://t.example/1",
         ["indiego", "instagram"]),
        ("e2", "공연", "홀 공연", _d(-30), None, "홀2", "", ["c"], None, ["kopis"]),
        ("e3", "공연", "옛 공연", _d(-800), None, "홀2", "", ["c"], None, ["kopis"]),  # 1년 넘음 → 빠짐
        ("e4", "파티", "파티 밤", _d(4), "23:00", "클럽1", "클럽 하나", [], None, ["moss"]),  # 출연 팀 없음
        ("e5", "공연", "장소 모름", _d(5), None, "", "", ["a"], None, ["indiego"]),  # 공연장 없음 → 빠짐
        # 인디 판정용: 프로필 없는 공공 회관(이름 규칙으로 숨김) · 프로필 없는 작은 곳(포함) · 주류 공연장 · XL 인디
        ("e6", "공연", "송년 음악회", _d(3), None, "구리문화예술회관 대공연장", "", [], None, ["kopis"]),
        ("e7", "공연", "새 클럽 공연", _d(3), None, "새클럽", "", [], None, ["instagram"]),
        ("e8", "공연", "주류 공연", _d(3), None, "큰홀", "", [], None, ["kopis"]),
        ("e9", "공연", "큰 인디", _d(3), None, "인디돔", "", [], None, ["kopis"]),
    ]
    con.executemany("INSERT INTO ev VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.execute(f"COPY ev TO '{path}' (FORMAT parquet)")
    con.close()


def make_fixture(base):
    data = base / "docs" / "lab" / "data"
    data.mkdir(parents=True)
    (base / "site").mkdir()
    (base / "docs" / "data").mkdir()
    _write_events_parquet(base / "docs" / "data" / "events.parquet")
    _write_csv(data / "teams.csv",
               ["team_key", "display_name", "primary_genre"],
               [["a", "에이", "록·밴드"], ["b", "", ""], ["c", "씨", "포크"]])
    (data / "venue_index.json").write_text(json.dumps({
        "as_of": TODAY.isoformat(),
        "venues": {"클럽1": {"city": "서울", "tier": "S", "ll": [37.55, 126.92]},
                   "홀2": {"city": "부산", "tier": "L", "ll": [35.1, 129.0]}},
    }, ensure_ascii=False), encoding="utf-8")
    _write_csv(data / "venue_districts.csv",
               ["venue", "sido", "district_code", "district"],
               [["클럽1", "서울", "11440", "마포구"], ["홀2", "부산", "26290", "남구"]])
    # 공연장이 인디인가로만 판정: 홀2 는 KOPIS에만 올라왔어도 인디 공연장이라 포함, 큰홀(주류)·인디돔(XL)은 숨김
    (data / "venue_profiles.json").write_text(json.dumps({
        "venues": {"클럽1": {"scene": "indie", "tier": "S", "map_only": None, "type": "live_club", "extra": [1]},
                   "홀2": {"scene": "indie", "tier": "M", "map_only": None, "type": "hall"},
                   "큰홀": {"scene": "mainstream", "tier": "L", "map_only": None, "type": "hall"},
                   "인디돔": {"scene": "indie", "tier": "XL", "map_only": None, "type": "hall"},
                   "아레나": {"scene": "mainstream", "tier": "XL", "map_only": "kopis_major", "type": "arena"}},
    }, ensure_ascii=False), encoding="utf-8")


@unittest.skipIf(duckdb is None, "duckdb 없음")
class GigsSiteSqlTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        make_fixture(base)
        cls.cwd = os.getcwd()
        os.chdir(base / "site")
        cls.con = duckdb.connect()
        cls.con.execute((SRC / "initialize.sql").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.cwd)
        cls.con.close()
        cls.tmp.cleanup()

    def run_source(self, name):
        cur = self.con.execute((SRC / f"{name}.sql").read_text(encoding="utf-8"))
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def test_events_one_row_per_event(self):
        rows = {r["event_id"]: r for r in self.run_source("events")}
        self.assertEqual(set(rows), {"e1", "e2", "e4", "e6", "e7", "e8", "e9"})  # 1년 넘은 것·공연장 없는 것 빠짐
        club = rows["e1"]
        self.assertEqual(club["team_count"], 2)
        self.assertEqual(club["lineup"], "b · 에이")
        self.assertEqual(club["sources"], "indiego, instagram")
        self.assertEqual((club["venue_name"], club["start_time"], club["title"]), ("클럽 하나", "19:30", "클럽 밤"))
        self.assertEqual((club["sido"], club["district"]), ("서울", "마포구"))
        self.assertAlmostEqual(club["lat"], 37.55)
        self.assertEqual(rows["e2"]["venue_name"], "홀2")  # 이름이 비면 키

    def test_party_without_lineup_kept(self):
        party = next(r for r in self.run_source("events") if r["event_id"] == "e4")
        self.assertEqual((party["kind"], party["team_count"], party["lineup"]), ("파티", 0, None))

    def test_events_columns_contract(self):
        rows = self.run_source("events")
        self.assertEqual(set(rows[0]), {
            "event_id", "event_date", "start_time", "kind", "title", "venue_key", "venue_name",
            "sido", "district", "lat", "lon", "lineup", "team_count", "sources", "ticket_url", "is_indie"})

    def test_event_teams_match_events(self):
        ev = {r["event_id"] for r in self.run_source("events")}
        et = self.run_source("event_teams")
        self.assertEqual(ev - {r["event_id"] for r in et}, {"e4", "e6", "e7", "e8", "e9"})  # 출연 팀 없는 공연은 팀 줄이 없음
        self.assertEqual(sorted(r["team_key"] for r in et), ["a", "b", "c"])

    def test_teams_only_recent_with_next_and_last(self):
        teams = {r["team_key"]: r for r in self.run_source("teams")}
        self.assertEqual(set(teams), {"a", "b", "c"})
        self.assertEqual(teams["b"]["team_name"], "b")  # 화면 이름이 없으면 키
        self.assertIsNotNone(teams["a"]["next_date"])
        self.assertIsNone(teams["c"]["next_date"])
        self.assertIsNotNone(teams["c"]["last_date"])

    def test_venues_and_areas(self):
        venues = {r["venue_key"]: r for r in self.run_source("venues")}
        self.assertEqual(venues["클럽1"]["upcoming_nights"], 2)
        self.assertEqual(venues["클럽1"]["venue_name"], "클럽 하나")
        self.assertEqual(venues["홀2"]["nights_1y"], 1)
        areas = self.run_source("areas")
        self.assertEqual({a["area"] for a in areas}, {"서울 마포구", "부산 남구"})

    def test_indie_flag_is_about_the_venue_not_the_source(self):
        ev = {r["event_id"]: r["is_indie"] for r in self.run_source("events")}
        self.assertEqual(ev, {"e1": True, "e4": True, "e2": True,  # KOPIS에만 올라온 인디 공연장 공연도 포함
                              "e6": False, "e7": True, "e8": False, "e9": False})
        venues = {r["venue_key"]: r["is_indie"] for r in self.run_source("venues")}
        self.assertEqual(venues["홀2"], True)
        self.assertEqual(venues["구리문화예술회관 대공연장"], False)
        et = {r["event_id"]: r["is_indie"] for r in self.run_source("event_teams")}
        self.assertEqual(et, {"e1": True, "e2": True})


if __name__ == "__main__":
    unittest.main()
