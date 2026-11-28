"""사람 검수 목록 (scripts/review_queue.py) — 상위 300 후보·정답 팀 중 사람이 봐야 할 것을 이유별로."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import review_queue as rq  # noqa: E402


def team(key, name=None, profile="newcomer", check="verified", genre="록·밴드", conf="profile"):
    return {"team_key": key, "display_name": name or key, "profile_status": profile, "newcomer_check": check,
            "primary_genre": genre, "genre_confidence": conf}


class DisplayNameIssueTest(unittest.TestCase):
    def test_flags_unofficial_looking_names(self):
        self.assertTrue(rq.display_name_issue("heymeg10"))            # 소문자+숫자 계정 모양
        self.assertTrue(rq.display_name_issue("naiite.grind"))        # 점·밑줄 계정 모양
        self.assertTrue(rq.display_name_issue("워크맨쉽 (Maalib"))     # 괄호 짝 안 맞음
        self.assertTrue(rq.display_name_issue("프로듀서 버터스카치"))   # 역할 말이 붙음
        self.assertTrue(rq.display_name_issue("@someband"))

    def test_keeps_official_stylizations(self):
        for name in ("포져군단", "PCR", "D82", "W24", "neverandno", "xaoil (451)", "MurderMartyr", "51:49", "Mr.Hong"):
            self.assertEqual(rq.display_name_issue(name), "", name)


class ReviewSubjectTest(unittest.TestCase):
    def test_parses_identity_review_items(self):
        self.assertEqual(rq.review_subject({"kind": "major_agency_indie", "detail": "AxMxP melon:4276045 (FNC엔터테인먼트)"}),
                         ("AxMxP", "namesake", "4276045"))
        self.assertEqual(rq.review_subject({"kind": "multiple_platform_ids", "detail": "룬 melon 2912136, 3113870"}),
                         ("룬", "namesake", "2912136"))
        self.assertEqual(rq.review_subject({"kind": "alias_conflict", "detail": "alivefunk ← 어라이브펑크, 얼라이브펑크"}),
                         ("alivefunk", "link_mid", ""))
        self.assertEqual(rq.review_subject({"kind": "ig_multiple_handles", "detail": "00pm - late @h.o.e.seoul ← @02.020_live"}),
                         ("00pm - late", "link_mid", ""))
        self.assertIsNone(rq.review_subject({"kind": "alias_auto", "detail": "x ← y"}))     # 이미 풀린 것
        self.assertIsNone(rq.review_subject({"kind": "ig_unmatched", "detail": "@abc"}))    # 팀이 없는 계정


class BuildQueueTest(unittest.TestCase):
    def setUp(self):
        self.teams = {
            "a": team("a", "에이"),
            "b": team("b", "heymeg10", profile="unknown", check="unverified"),
            "c": team("c", "씨", genre="", conf=""),
            "d": team("d", "디", conf="inferred"),
            "w": team("w", "수상팀"),
            "x": team("x", "엑스"),
        }
        self.scope = {"a": 1, "b": 2, "c": 3, "d": 4, "x": 5, "w": None}   # 팀 키 → 순위(정답만이면 None)
        self.outcomes = {"w"}
        self.links = {"a": "https://www.melon.com/artist/detail.htm?artistId=1"}
        self.artists = [{"artist_key": "x", "display_name": "엑스", "confidence": "mid", "instagram": []},
                        {"artist_key": "a", "display_name": "에이", "confidence": "high",
                         "instagram": [{"handle": "a_band", "confidence": "mid"}]}]
        self.review = [{"kind": "major_agency_indie", "detail": "수상팀 melon:999 (대형기획사)", "reason": "동명이인 의심"}]
        self.dups = [("띄어쓰기·대소문자·the", "a", "zz", "")]
        self.old = {"w": "2015-03 첫 발매(멜론·iTunes)"}
        self.rows = rq.build_queue(self.scope, self.teams, self.outcomes, self.links, self.artists, self.review,
                                   self.dups, self.old, key_of=lambda name: {"수상팀": "w"}.get(name, name))

    def reasons(self, key):
        return sorted(r["reason"] for r in self.rows if r["team_key"] == key)

    def test_reasons_per_team(self):
        self.assertEqual(self.reasons("b"), ["display_name", "newcomer_unverified"])
        self.assertEqual(self.reasons("c"), ["genre"])
        self.assertEqual(self.reasons("d"), ["genre"])
        self.assertEqual(self.reasons("x"), ["link_mid"])
        self.assertEqual(self.reasons("a"), ["duplicate", "link_mid"])
        self.assertEqual(self.reasons("w"), ["established", "namesake"])

    def test_rows_have_label_detail_evidence_priority(self):
        r = next(r for r in self.rows if r["team_key"] == "w" and r["reason"] == "namesake")
        self.assertEqual(r["reason_label"], "동명 위험")
        self.assertEqual(r["evidence_url"], "https://www.melon.com/artist/detail.htm?artistId=999")
        self.assertEqual(r["is_outcome"], "1")
        self.assertEqual(r["rank"], "")
        dup = next(r for r in self.rows if r["reason"] == "duplicate")
        self.assertIn("zz", dup["detail"])
        self.assertEqual(next(r for r in self.rows if r["team_key"] == "a" and r["reason"] == "link_mid")["evidence_url"],
                         "https://www.instagram.com/a_band/")

    def test_sorted_by_priority_then_outcome_then_rank(self):
        pri = [int(r["priority"]) for r in self.rows]
        self.assertEqual(pri, sorted(pri))
        self.assertEqual(self.rows[0]["team_key"], "w")             # 기성 의심·동명 위험 = 1순위
        self.assertEqual(rq.REASONS["genre"][1], max(p for _, p in rq.REASONS.values()))

    def test_out_of_scope_teams_ignored(self):
        rows = rq.build_queue({"a": 1}, self.teams, set(), {}, [], [], [("x", "zz", "qq", "")], {"q": "old"}, key_of=str)
        self.assertEqual([r for r in rows if r["team_key"] not in ("a",)], [])

    def test_merged_spellings_are_listed_for_mid_confidence_teams(self):
        artists = [{"artist_key": "x", "display_name": "엑스", "confidence": "mid", "aliases": ["엑스", "X band", "EKS"], "instagram": []}]
        rows = rq.build_queue(self.scope, self.teams, set(), {}, artists, [], [], {}, key_of=str)
        self.assertIn("묶인 표기: 엑스 / X band / EKS", next(r for r in rows if r["team_key"] == "x")["detail"])

    def test_instagram_confirmed_by_second_source_is_not_queued(self):
        rows = rq.build_queue(self.scope, self.teams, self.outcomes, self.links, self.artists, self.review, [], {},
                              key_of=str, ig_confirmed={("a", "a_band")})
        self.assertEqual([r for r in rows if r["team_key"] == "a"], [])        # 두 번째 출처가 같은 계정을 적음 → 자동 확인
        self.assertEqual([r["reason"] for r in rows if r["team_key"] == "x"], ["link_mid"])

    def test_optional_evidence_columns_are_written(self):
        self.assertEqual(rq.COLUMNS[-2:], ["summary", "links"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "today.csv"
            rq.write_csv([{**self.rows[0], "summary": "첫 포착 2024", "links": "[]", "today_order": "1", "today_group": "상위 50 팀"}],
                         p, rq.TODAY_COLUMNS)
            with open(p, encoding="utf-8", newline="") as f:
                got = list(csv.DictReader(f))
        self.assertEqual(got[0]["today_group"], "상위 50 팀")
        self.assertEqual(got[0]["summary"], "첫 포착 2024")

    def test_write_csv_columns(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "review_queue.csv"
            rq.write_csv(self.rows, p)
            got = list(csv.DictReader(open(p, encoding="utf-8")))
        self.assertEqual(list(got[0].keys()), rq.COLUMNS)
        self.assertEqual(len(got), len(self.rows))


if __name__ == "__main__":
    unittest.main()
