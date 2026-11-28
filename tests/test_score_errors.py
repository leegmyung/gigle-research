"""score_errors: 놓친 정답(점수 낮았는데 나중에 상)·헛짚은 팀(상위였는데 아무것도 없음)을 과거 기준일별로 뽑아 원인을 나눈다.
점수 정의는 바꾸지 않는다 — 여기서는 원인 고르기·추정 계산(순수 함수)만 검사한다."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import score_errors as se  # noqa: E402

CUT = date(2024, 1, 1)


def missed(**kw):
    base = {"in_pool": False, "rank": None, "partner_rank": None, "rule_excluded": False,
            "signals_window": 0, "late_sources_start": None, "unscored_only": False}
    return {**base, **kw}


class ClassifyMissedTest(unittest.TestCase):
    def test_caught_is_not_an_error(self):
        self.assertEqual(se.classify_missed(missed(in_pool=True, rank=40), CUT), "caught")

    def test_name_link_first(self):
        """같은 팀이 다른 이름(키)으로 신호를 갖고 있었으면 — 다른 원인보다 먼저."""
        self.assertEqual(se.classify_missed(missed(partner_rank=12, rule_excluded=True), CUT), "name_link")
        self.assertEqual(se.classify_missed(missed(in_pool=True, rank=500, partner_rank=80), CUT), "name_link")

    def test_rule_excluded(self):
        self.assertEqual(se.classify_missed(missed(rule_excluded=True, signals_window=5), CUT), "rule_established")

    def test_before_collection_vs_no_signal(self):
        """기준일 전 신호가 없을 때: 나중에 잡은 출처가 기준일 뒤에야 생겼으면 '수집 시작 전', 아니면 '신호 0'."""
        self.assertEqual(se.classify_missed(missed(late_sources_start=date(2025, 12, 9)), CUT), "before_collection")
        self.assertEqual(se.classify_missed(missed(late_sources_start=date(2018, 3, 1)), CUT), "no_signal")
        self.assertEqual(se.classify_missed(missed(), CUT), "no_signal", "끝내 어디에도 없음")

    def test_unscored_and_low_rank(self):
        self.assertEqual(se.classify_missed(missed(signals_window=3, unscored_only=True), CUT), "unscored_only")
        self.assertEqual(se.classify_missed(missed(in_pool=True, rank=250, signals_window=4), CUT), "low_rank")


def fp(**kw):
    base = {"partner_hit": False, "established": [], "gig_share": 0.3, "best_stage": 0, "outlets": 0, "peer_winner": 0}
    return {**base, **kw}


class ClassifyFalsePosTest(unittest.TestCase):
    def test_order(self):
        self.assertEqual(se.classify_false_pos(fp(partner_hit=True, established=["음반 10장+"])), "name_link")
        self.assertEqual(se.classify_false_pos(fp(established=["음반 10장+"], peer_winner=1)), "established")
        self.assertEqual(se.classify_false_pos(fp(gig_share=0.9)), "gig_volume")
        self.assertEqual(se.classify_false_pos(fp(gig_share=0.9, outlets=1)), "unknown", "매거진 소개가 있으면 공연만으로 오른 게 아님")
        self.assertEqual(se.classify_false_pos(fp()), "unknown")

    def test_peer_glow(self):
        """수상 팀과 같은 무대(가중치 2)로 올랐지만 선정 이력이 없음 — 점수·가중치 쪽 원인."""
        self.assertEqual(se.classify_false_pos(fp(peer_winner=1)), "peer_glow")
        self.assertEqual(se.classify_false_pos(fp(peer_winner=1, best_stage=2)), "unknown", "선정 이력이 있으면 아님")
        self.assertEqual(se.classify_false_pos(fp(peer_winner=1, gig_share=0.95)), "peer_glow", "공연 몫보다 먼저")


class EstablishedEvidenceTest(unittest.TestCase):
    def test_flags(self):
        flags = se.established_evidence({"profile_status": "famous", "album_count": 12, "first_release": date(2015, 3, 1),
                                         "first_seen": date(2022, 1, 1)}, CUT)
        self.assertIn("지금 유명 판정", flags)
        self.assertIn("음반 10장+", flags)
        self.assertIn("첫 발매 3년 넘음", flags)
        self.assertEqual(se.established_evidence({"profile_status": "unknown", "album_count": 2, "first_release": None,
                                                  "first_seen": date(2023, 5, 1)}, CUT), [])


class GigShareTest(unittest.TestCase):
    W = {"w_branch": 1, "w_stage": 1, "w_peer": 0, "w_dmz": 0, "w_gigs": 1, "w_outlets": 1, "w_recent": 1,
         "w_venues": 1, "w_winner": 0, "w_context": 0, "w_collab": 0}

    def test_gig_only_team(self):
        f = {"n_branch": 1, "best_stage": 0, "peer_selected": 0, "dmz": 0, "gigs_1y": 30, "outlets": 0, "recent180": 10,
             "venues": 8, "peer_winner": 0, "context_outlets": 0, "collab_est": 0}
        self.assertAlmostEqual(se.gig_share(f, self.W), 1.0)

    def test_mixed_team(self):
        f = {"n_branch": 3, "best_stage": 2, "peer_selected": 0, "dmz": 0, "gigs_1y": 3, "outlets": 2, "recent180": 1,
             "venues": 2, "peer_winner": 0, "context_outlets": 0, "collab_est": 0}
        self.assertLess(se.gig_share(f, self.W), 0.6)

    def test_zero_score(self):
        f = dict.fromkeys(["n_branch", "best_stage", "peer_selected", "dmz", "gigs_1y", "outlets", "recent180", "venues",
                           "peer_winner", "context_outlets", "collab_est"], 0)
        f["n_branch"] = 1
        self.assertEqual(se.gig_share(f, self.W), 0.0)


class RemovalGainTest(unittest.TestCase):
    def test_pull_up_next_hits(self):
        """상위 k 에서 헛짚은 팀을 빼면 그 아래 팀이 올라온다 — 올라온 팀 중 정답 수만큼 늘어남."""
        hits = [1, 0, 0, 1, 0, 1, 1, 0]          # 순위 순서의 정답 여부
        # 4위 안: 1,0,0,1 (2팀) → 2·3번째를 빼면 1,1,0,1 (3팀) → +1
        self.assertEqual(se.removal_gain(hits, {1, 2}, k=4), 1)
        self.assertEqual(se.removal_gain(hits, set(), k=4), 0)
        # 정답 팀(맨 앞)을 빼면 0,0,1,0 (1팀) → −1
        self.assertEqual(se.removal_gain(hits, {0}, k=4), -1)


class SmallHelpersTest(unittest.TestCase):
    def test_window_complete(self):
        self.assertTrue(se.window_complete(date(2024, 7, 1), date(2026, 11, 28), 24))
        self.assertFalse(se.window_complete(date(2025, 1, 1), date(2026, 11, 28), 24))

    def test_region(self):
        self.assertEqual(se.region("서울"), "서울")
        self.assertEqual(se.region("부산"), "지방")
        self.assertEqual(se.region(""), "모름")
        self.assertEqual(se.region(None), "모름")

    def test_weak_genre(self):
        for g in ("힙합", "R&B·소울", "재즈"):
            self.assertTrue(se.is_weak_genre(g))
        for g in ("록·밴드", "미분류", ""):
            self.assertFalse(se.is_weak_genre(g))

    def test_examples(self):
        rows = [{"name": "a", "weight": 1}, {"name": "b", "weight": 3}, {"name": "c", "weight": 2}, {"name": "d", "weight": 3}]
        self.assertEqual([r["name"] for r in se.pick_examples(rows, n=3)], ["b", "d", "c"])

    def test_examples_distinct_teams_and_programs(self):
        """같은 팀은 한 번만, 같은 정답(프로그램)만 셋이 되지 않게 — 다른 프로그램을 먼저."""
        rows = [{"name": "x", "weight": 3, "program": "튠업"}, {"name": "x", "weight": 3, "program": "튠업"},
                {"name": "y", "weight": 3, "program": "튠업"}, {"name": "z", "weight": 2, "program": "힙합어워즈"},
                {"name": "w", "weight": 1, "program": "루키"}]
        self.assertEqual([r["name"] for r in se.pick_examples(rows, n=3)], ["x", "z", "w"])

    def test_rule_split(self):
        """신인 규칙에 걸린 팀: 첫 발매일을 알았나(멜론) / 몰라서 우리 첫 기록일로 판정했나."""
        self.assertEqual(se.rule_basis({"first_release": date(2015, 1, 1)}), "첫 발매일")
        self.assertEqual(se.rule_basis({"first_release": None}), "우리 첫 기록일")


if __name__ == "__main__":
    unittest.main()
