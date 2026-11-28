"""app_slim_data: 앱 첫 진입용 '날씬한' 신호·팀·링크 파일과 나머지(팀 페이지·검증·SQL을 열 때 늦게 읽음)로 나누기.
전체 파일(export_lab_data 결과)은 그대로 두고 docs/lab/data/app/ 에 core·rest 두 벌을 쓴다. core+rest = 전체(행 수 같음)."""
import csv
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import app_slim_data as sl  # noqa: E402

D = date(2026, 11, 29)


def sig(team, branch, d, role="pending", source="bugs"):
    return {"team_key": team, "branch": branch, "source": source, "program": source, "stage_rank": "",
            "signal_date": d, "venue": "", "role": role}


def team(key, first_seen="2025-01-01", first_release=""):
    return {"team_key": key, "display_name": key, "first_seen": first_seen, "first_release": first_release}


class SplitSignalsTest(unittest.TestCase):
    def split(self, signals, teams, outcomes=()):
        return sl.split_rows(signals, teams, [{"team_key": k} for k in outcomes], D)

    def test_old_release_only_team_moves_whole(self):
        """오래된(첫 등장 3년 넘음) 발매만 있는 팀 — 팀·신호 모두 나머지로."""
        r = self.split([sig("old", "발매", "2019-05-01"), sig("old", "발매", "2021-02-01")],
                       [team("old", first_seen="2019-05-01")])
        self.assertEqual(r.rest_teams, {"old"})
        self.assertEqual(len(r.rest_signals), 2)
        self.assertEqual(r.core_signals, [])

    def test_newcomer_release_only_team_stays(self):
        """신인(3년 안) 발매만 있는 팀은 발굴 '백지' 단계에 보이므로 그대로."""
        r = self.split([sig("blank", "발매", "2025-03-01")], [team("blank", first_seen="2025-03-01")])
        self.assertEqual(r.rest_teams, set())
        self.assertEqual(len(r.core_signals), 1)

    def test_first_release_beats_first_seen(self):
        """신인 판정은 첫 발매일 우선 (features.sql 과 같음)."""
        r = self.split([sig("a", "발매", "2019-01-01")], [team("a", first_seen="2019-01-01", first_release="2024-06-01")])
        self.assertEqual(r.rest_teams, set())

    def test_winner_never_moves(self):
        """정답 팀은 선례(첫 신호~정답 개월) 계산에 쓰이므로 통째로 남김."""
        r = self.split([sig("w", "발매", "2019-01-01"), sig("w", "공연", "2024-01-01", role="discovery")],
                       [team("w", first_seen="2019-01-01")], outcomes=["w"])
        self.assertEqual(r.rest_teams, set())
        self.assertEqual(r.rest_signals, [])

    def test_recent_rows_stay(self):
        """최근 60일 신호는 홈 '이번 주 새 신호' 수에 들어가므로 남김 — 그런 팀은 통째로 남김."""
        r = self.split([sig("old", "발매", "2019-01-01"), sig("old", "발매", "2026-11-01")], [team("old", first_seen="2019-01-01")])
        self.assertEqual(r.rest_teams, set())
        self.assertEqual(r.rest_signals, [])

    def test_mentioned_team_old_release_rows_move(self):
        """남의 언급이 있는 팀의 오래된 발매 줄(검증 대기 출처)만 나머지로 — 점수·단계엔 안 쓰임."""
        rows = [sig("m", "공연", "2025-05-01", role="discovery", source="indistreet"),
                sig("m", "발매", "2024-01-01"), sig("m", "발매", "2026-11-20")]
        r = self.split(rows, [team("m")])
        self.assertEqual([x["signal_date"] for x in r.rest_signals], ["2024-01-01"])
        self.assertEqual(len(r.core_signals), 2)

    def test_scored_release_rows_never_move(self):
        """발견·맥락 역할의 줄은 점수에 쓰이므로 갈래가 발매여도 남김."""
        rows = [sig("m", "공연", "2025-05-01", role="discovery"), sig("m", "발매", "2024-01-01", role="discovery")]
        r = self.split(rows, [team("m")])
        self.assertEqual(r.rest_signals, [])

    def test_excluded_mention_does_not_count(self):
        """제외 출처의 공연만 있으면 '언급'이 아님 — 발매 줄도 남김(단계 판정이 바뀔 수 있음)."""
        rows = [sig("x", "공연", "2025-05-01", role="excluded", source="kopis"), sig("x", "발매", "2024-01-01")]
        r = self.split(rows, [team("x")])
        self.assertEqual(r.rest_signals, [])

    def test_future_mention_does_not_count(self):
        """기준일 뒤(다가올 공연) 신호만 있으면 '기준일에 알려진 팀' 판정에 발매 줄이 필요 — 남김."""
        rows = [sig("f", "공연", "2026-12-20", role="pending", source="kopis"), sig("f", "발매", "2024-01-01")]
        r = self.split(rows, [team("f")])
        self.assertEqual(r.rest_signals, [])

    def test_rows_add_up(self):
        rows = [sig("old", "발매", "2019-01-01"), sig("m", "공연", "2025-05-01", role="discovery"), sig("m", "발매", "2024-01-01")]
        r = self.split(rows, [team("old", first_seen="2019-01-01"), team("m")])
        self.assertEqual(len(r.core_signals) + len(r.rest_signals), len(rows))
        self.assertEqual({t["team_key"] for t in r.core_teams}, {"m"})


class ValidGenresTest(unittest.TestCase):
    def test_full_team_order(self):
        """장르 필터 순서는 전체 팀 수로 (많은 순, 같으면 이름 순) — 앱이 core 만 받아도 같은 순서 (db.js parseTeamsCsvIndex)."""
        teams = [{"team_key": str(i), "primary_genre": g} for i, g in enumerate(["록", "힙합", "힙합", "", "재즈", "록", "록"])]
        self.assertEqual(sl.valid_genres(teams), ["록", "힙합", "재즈"])


class SplitLinksTest(unittest.TestCase):
    def test_only_play_links_in_core(self):
        """첫 화면은 스포티파이·유튜브 링크(바로 듣기)만 씀 — 나머지 플랫폼은 팀 페이지에서."""
        links = [{"team_key": "a", "platform": p, "url": f"u/{p}"} for p in ("spotify", "youtube", "bugs", "melon", "instagram")]
        core, rest = sl.split_links(links)
        self.assertEqual([x["platform"] for x in core], ["spotify", "youtube"])
        self.assertEqual(len(rest), 3)


def write_csv(path, rows, header):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)


class MainTest(unittest.TestCase):
    def test_writes_files_and_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            sig_header = ["team_key", "branch", "source", "program", "stage_rank", "signal_date", "venue", "role"]
            write_csv(data / "signals.csv", [sig("old", "발매", "2019-01-01"), sig("m", "공연", "2025-05-01", role="discovery"),
                                             sig("m", "발매", "2024-01-01")], sig_header)
            write_csv(data / "teams.csv", [team("old", first_seen="2019-01-01"), team("m")],
                      ["team_key", "display_name", "first_seen", "first_release"])
            write_csv(data / "outcomes.csv", [], ["team_key", "program"])
            write_csv(data / "links.csv", [{"team_key": "m", "platform": "spotify", "url": "s"},
                                           {"team_key": "old", "platform": "bugs", "url": "b"}], ["team_key", "platform", "url"])
            (data / "meta.json").write_text(json.dumps({"generated_at": "G1", "data_end": "2026-11-29",
                                                         "rows": {"signals": 3, "teams": 2, "links": 2}}), encoding="utf-8")
            meta = sl.main(data, data / "app")
            out = data / "app"
            self.assertEqual(meta["source_generated_at"], "G1")
            self.assertEqual(meta["rows"], {"signals_core": 1, "signals_rest": 2, "teams_core": 1, "teams_rest": 1,
                                            "links_core": 1, "links_rest": 1})
            self.assertEqual(json.loads((out / "slim_meta.json").read_text(encoding="utf-8")), meta)
            self.assertIn("valid_genres", meta)
            with (out / "signals_core.csv").open(encoding="utf-8") as f:
                self.assertEqual(f.readline().strip(), ",".join(sig_header), "머리줄·열 순서 그대로")
            for name in ("signals_rest.csv", "teams_core.csv", "teams_rest.csv", "links_core.csv", "links_rest.csv"):
                self.assertTrue((out / name).exists(), name)

    def test_missing_meta_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                sl.main(Path(tmp), Path(tmp) / "app")


if __name__ == "__main__":
    unittest.main()
