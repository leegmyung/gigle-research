"""사람 판정에서 검수 규칙 배우기 (scripts/review_learn.py) — 특징 뽑기·일치율·Wilson 하한·켜짐/꺼짐·자동 판정·점검용."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import review_learn as rl  # noqa: E402

PROFILELESS = "멜론·스포티파이 프로필 없음 — 신인인지 확인 못 함"
TEAM = {"first_release": "", "profile_status": "unknown", "genre_confidence": "", "primary_genre": "록·밴드", "display_name": "하나"}


def qrow(team, reason="newcomer_unverified", detail=PROFILELESS, kh="aaaa0000"):
    return {"team_key": team, "reason": reason, "reason_label": reason, "display_name": team, "detail": detail, "key_hash": kh}


def human(team, verdict, reason="newcomer_unverified", detail=PROFILELESS, memo=""):
    return {**qrow(team, reason, detail), "verdict": verdict, "memo": memo, "checked_at": "2026-11-29"}


class FeatureTest(unittest.TestCase):
    def test_newcomer_features_from_detail_and_team(self):
        f = rl.row_features(qrow("a"), TEAM, {"branches": ("공연",), "first_source": "kopis", "kopis_only": True})
        self.assertEqual(f["kind"], "profileless")
        self.assertEqual(f["release"], "none")
        self.assertEqual(f["gig_only"], "yes")
        self.assertEqual(f["kopis_only"], "yes")
        self.assertEqual(f["first_source"], "kopis")

    def test_link_mid_instagram_name_match(self):
        team = {**TEAM, "display_name": "Gghidora"}
        f = rl.row_features(qrow("gghidora", "link_mid", "인스타 @gghidora_official 연결 확신 보통(mid)"), team, {})
        self.assertEqual(f, {"kind": "instagram", "ig_name_match": "yes"})
        f2 = rl.row_features(qrow("x", "link_mid", "인스타 @someoneelse 연결 확신 보통(mid)"), team, {})
        self.assertEqual(f2["ig_name_match"], "no")

    def test_genre_and_venue_and_duplicate(self):
        g = rl.row_features(qrow("a", "genre", "장르 '록·밴드'는 짐작(같은 무대 팀·리뷰로 추정)"), {**TEAM, "genre_confidence": "inferred"}, {})
        self.assertEqual(g, {"confidence": "inferred", "genre": "록·밴드"})
        self.assertEqual(rl.row_features(qrow("a", "genre", "대표 장르 빈칸"), TEAM, {})["confidence"], "blank")
        v = rl.row_features({**qrow("venue:F1", "venue", "KOPIS 공연시설 '롤링홀'(…) — …"), "display_name": "롤링홀 ↔ 롤링홀 홍대"}, {}, {})
        self.assertEqual(v, {"name_overlap": "yes"})
        d = rl.row_features(qrow("a", "duplicate", "'Godot'(godot)와 같은 팀일 수 있음 — 띄어쓰기·대소문자·the"), TEAM, {})
        self.assertEqual(d, {"kind": "띄어쓰기·대소문자·the"})

    def test_sample_rows_have_no_features(self):
        self.assertEqual(rl.row_features(qrow("a", "sample_debut@2026-11"), TEAM, {}), {})


class StatsTest(unittest.TestCase):
    def test_wilson_lower(self):
        self.assertEqual(rl.wilson_lower(0, 0), 0.0)
        self.assertGreater(rl.wilson_lower(20, 20), 0.83)
        self.assertLess(rl.wilson_lower(5, 5), 0.85)          # 5건 다 맞아도 하한은 0.57 — 아직 안 켜짐
        self.assertGreaterEqual(rl.wilson_lower(23, 23), 0.85)

    def test_rule_on_needs_enough_agreeing_human_verdicts(self):
        teams = {f"t{i}": TEAM for i in range(30)}
        recs = rl.human_records([human(f"t{i}", "right") for i in range(30)], {}, {}, teams, {})
        rules = rl.build_rules(recs, [], previous={}, today="2026-11-29")
        on = [r for r in rules["rules"] if r["status"] == "on"]
        self.assertTrue(on)
        self.assertTrue(all(r["verdict"] == "right" and r["n"] == 30 and r["enabled_on"] == "2026-11-29" for r in on))
        few = rl.build_rules(recs[:4], [], previous={}, today="2026-11-29")
        self.assertFalse([r for r in few["rules"] if r["status"] == "on"])

    def test_mixed_verdicts_stay_off_and_unsure_is_not_counted(self):
        teams = {f"t{i}": TEAM for i in range(30)}
        rows = [human(f"t{i}", "right") for i in range(20)] + [human(f"t{i}", "wrong") for i in range(20, 26)] + \
               [human(f"t{i}", "unsure") for i in range(26, 30)]
        rules = rl.build_rules(rl.human_records(rows, {}, {}, teams, {}), [], previous={}, today="2026-11-29")
        r = next(x for x in rules["rules"] if x["id"] == "newcomer_unverified:kind=profileless")
        self.assertEqual((r["human"]["right"], r["human"]["wrong"], r["human"]["unsure"]), (20, 6, 4))
        self.assertEqual(r["status"], "off")

    def test_worker_verdicts_counted_apart_and_can_hold_a_rule(self):
        teams = {f"t{i}": TEAM for i in range(40)}
        recs = rl.human_records([human(f"t{i}", "right") for i in range(30)], {}, {}, teams, {})
        work = [{**r, "verdict": "wrong"} for r in rl.human_records([human(f"t{i}", "right") for i in range(30, 40)], {}, {}, teams, {})]
        rules = rl.build_rules(recs, work, previous={}, today="2026-11-29")
        r = next(x for x in rules["rules"] if x["id"] == "newcomer_unverified:kind=profileless")
        self.assertEqual(r["n"], 30)                          # 사람 판정만
        self.assertEqual(r["worker"]["wrong"], 10)
        self.assertEqual(r["status"], "hold")

    def test_confirmed_entries_count_as_human_right_with_history_detail(self):
        conf = {"t1|newcomer_unverified": {"checked": "2026-11-28", "key_hash": "k"}}
        recs = rl.human_records([], conf, {"t1|newcomer_unverified": qrow("t1")}, {"t1": TEAM}, {})
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["verdict"], "right")
        self.assertEqual(recs[0]["features"]["kind"], "profileless")

    def test_worker_verdict_from_note(self):
        self.assertEqual(rl.worker_verdict("newcomer_unverified", "기성 확인 — 데뷔 2012년", "2026-11-29"), "wrong")
        self.assertEqual(rl.worker_verdict("newcomer_unverified", "풀림 — 데뷔 2025-09-10 → config", "2026-11-29"), "right")
        self.assertEqual(rl.worker_verdict("newcomer_unverified", "풀림 — 데뷔 2016-03-01 → config", "2026-11-29"), "wrong")
        self.assertEqual(rl.worker_verdict("link_mid", "맞는 연결 — 멜론 프로필", "2026-11-29"), "right")
        self.assertEqual(rl.worker_verdict("genre", "네이버 검색 결과 없음", "2026-11-29"), "")
        self.assertEqual(rl.worker_verdict("genre", "풀림 — 장르 rock → config", "2026-11-29", guessed="록·밴드"), "right")
        self.assertEqual(rl.worker_verdict("genre", "풀림 — 장르 hiphop → config", "2026-11-29", guessed="록·밴드"), "wrong")

    def test_audit_flip_disables_rule_and_keeps_it_off(self):
        teams = {f"t{i}": TEAM for i in range(31)}
        recs = rl.human_records([human(f"t{i}", "right") for i in range(30)] + [human("t30", "wrong")], {}, {}, teams, {})
        audits = [{"key": "t30|newcomer_unverified", "rule": "newcomer_unverified:kind=profileless", "verdict": "right"}]
        rules = rl.build_rules(recs, [], previous={}, today="2026-11-30", audits=audits)
        r = next(x for x in rules["rules"] if x["id"] == "newcomer_unverified:kind=profileless")
        self.assertEqual(r["status"], "disabled")
        self.assertIn("newcomer_unverified:kind=profileless", rules["disabled"])
        again = rl.build_rules(recs, [], previous=rules, today="2026-12-01")
        self.assertEqual(next(x for x in again["rules"] if x["id"] == r["id"])["status"], "disabled")


class ApplyTest(unittest.TestCase):
    RULES = {"rules": [{"id": "newcomer_unverified:kind=profileless", "reason": "newcomer_unverified", "features": {"kind": "profileless"},
                        "verdict": "right", "n": 30, "rate": 1.0, "lower": 0.89, "status": "on"}]}

    def test_auto_resolve_drops_matching_rows_but_keeps_ten_percent_for_audit(self):
        rows = [qrow(f"t{i}") for i in range(25)] + [qrow("g", "genre", "대표 장르 빈칸")]
        teams = {f"t{i}": TEAM for i in range(25)} | {"g": TEAM}
        kept, auto = rl.auto_resolve(rows, self.RULES, teams, {})
        self.assertEqual(len(auto["resolved"]), 22)
        self.assertEqual(len(auto["audit"]), 3)              # 25줄의 10% → 3줄 (올림)
        audit_rows = [r for r in kept if r.get("auto_rule")]
        self.assertEqual(len(audit_rows), 3)
        self.assertIn("사람 판정 30건", audit_rows[0]["auto_rule"])
        self.assertIn("g", [r["team_key"] for r in kept])
        self.assertTrue(all(a["rule"] == "newcomer_unverified:kind=profileless" for a in auto["resolved"]))

    def test_at_least_one_audit_row_and_stable_choice(self):
        rows = [qrow("t1"), qrow("t2")]
        k1, a1 = rl.auto_resolve(rows, self.RULES, {"t1": TEAM, "t2": TEAM}, {})
        k2, a2 = rl.auto_resolve(list(reversed(rows)), self.RULES, {"t1": TEAM, "t2": TEAM}, {})
        self.assertEqual(len(a1["audit"]), 1)
        self.assertEqual(a1["audit"], a2["audit"])

    def test_rules_needing_a_config_fix_are_not_auto_resolved(self):
        rules = {"rules": [{**self.RULES["rules"][0], "verdict": "wrong"}]}   # 신인 미확인 '틀림' = 데뷔일을 적어야 함
        kept, auto = rl.auto_resolve([qrow("t1")], rules, {"t1": TEAM}, {})
        self.assertEqual(len(kept), 1)
        self.assertFalse(auto["resolved"])

    def test_row_whose_own_web_check_disagrees_is_not_auto_resolved(self):
        rows = [{**qrow("t1"), "web_note": "기성 확인 — 데뷔 2012년"}, qrow("t2")]
        kept, auto = rl.auto_resolve(rows, self.RULES, {"t1": TEAM, "t2": TEAM}, {}, today="2026-11-29")
        self.assertEqual([a["key"] for a in auto["audit"] + auto["resolved"]], ["t2|newcomer_unverified"])
        self.assertIn("t1", [r["team_key"] for r in kept])

    def test_no_rules_no_change(self):
        rows = [qrow("t1")]
        kept, auto = rl.auto_resolve(rows, {}, {"t1": TEAM}, {})
        self.assertEqual(kept, rows)
        self.assertEqual(auto, {"resolved": [], "audit": []})


class DocTest(unittest.TestCase):
    def test_public_files_hold_no_memo_text(self):
        teams = {f"t{i}": TEAM for i in range(30)}
        rows = [human(f"t{i}", "right", memo="비밀 메모 010-1234-5678") for i in range(30)]
        rules = rl.build_rules(rl.human_records(rows, {}, {}, teams, {}), [], previous={}, today="2026-11-29")
        self.assertNotIn("비밀 메모", str(rules))
        md = rl.render_md(rules, criteria=[])
        self.assertNotIn("비밀 메모", md)
        self.assertIn("켜진 규칙", md)

    def test_criteria_questions_are_collected_and_scrubbed(self):
        notes = [{"team_key": "아토", "display_name": "아토", "reason": "established", "verdict": "",
                  "memo": "데뷔는 좀 된 거 같은데 아직 안 뜬 팀은 신인인가? 연락 a@b.com"},
                 {"team_key": "b", "display_name": "B", "reason": "genre", "verdict": "right", "memo": "록 맞음"}]
        crit = rl.criteria_from(notes)
        self.assertEqual(len(crit), 1)
        self.assertNotIn("a@b.com", crit[0]["question"])
        md = rl.render_md({"rules": [], "disabled": {}, "counts": {}}, criteria=crit)
        self.assertIn("사람이 정할 기준", md)
        self.assertIn("아토", md)


if __name__ == "__main__":
    unittest.main()
