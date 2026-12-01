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

    def test_cobill_review_pairs_queued_even_out_of_scope(self):
        """같은 날·같은 공연장 한영 표기 쌍(artist_aliases review_pairs)은 사람이 보라고 남긴 것 — 순위 밖이어도 '중복 의심'으로 뜬다.
        다른 검수 이유(장르 등)는 그 팀에 생기지 않는다."""
        teams = {"뮤직만트라": {"display_name": "뮤직 만트라"}, "musicmantra": {"display_name": "Music Mantra"}}
        dups = [("같은 날·같은 공연장 한영 표기", "musicmantra", "뮤직만트라", "2026-11-29 록집 등 1번 같은 무대")]
        rows = rq.build_queue({"a": 1}, teams, set(), {}, [], [], dups, {}, key_of=str)
        got = sorted((r["team_key"], r["reason"]) for r in rows if r["team_key"] != "a")
        self.assertEqual(got, [("musicmantra", "duplicate"), ("뮤직만트라", "duplicate")])
        row = next(r for r in rows if r["team_key"] == "뮤직만트라")
        self.assertIn("Music Mantra", row["detail"])
        self.assertEqual(row["rank"], "")

    def test_merged_spellings_are_listed_for_mid_confidence_teams(self):
        artists = [{"artist_key": "x", "display_name": "엑스", "confidence": "mid", "aliases": ["엑스", "X band", "EKS"], "instagram": []}]
        rows = rq.build_queue(self.scope, self.teams, set(), {}, artists, [], [], {}, key_of=str)
        self.assertIn("묶인 표기: 엑스 / X band / EKS", next(r for r in rows if r["team_key"] == "x")["detail"])

    def test_instagram_confirmed_by_second_source_is_not_queued(self):
        rows = rq.build_queue(self.scope, self.teams, self.outcomes, self.links, self.artists, self.review, [], {},
                              key_of=str, ig_confirmed={("a", "a_band")})
        self.assertEqual([r for r in rows if r["team_key"] == "a"], [])        # 두 번째 출처가 같은 계정을 적음 → 자동 확인
        self.assertEqual([r["reason"] for r in rows if r["team_key"] == "x"], ["link_mid"])

    def test_profileless_team_with_a_human_checked_debut_is_not_asked_again(self):
        teams = {"old": team("old", profile="unknown"), "new": team("new", profile="unknown")}
        rows = rq.build_queue({"old": 1, "new": 2}, teams, set(), {}, [], [], [], {}, key_of=str, debut_known={"old"})
        asked = {r["team_key"] for r in rows if r["reason"] == "newcomer_unverified"}
        self.assertEqual(asked, {"new"})                      # 데뷔일을 사람이 확인해 적은 팀(debut_overrides)은 다시 묻지 않는다

    def test_optional_evidence_columns_are_written(self):
        self.assertEqual(rq.COLUMNS[-8:], ["summary", "links", "key_hash", "sub_keys", "web_checked", "web_note", "web_links", "auto_rule"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "today.csv"
            rq.write_csv([{**self.rows[0], "summary": "첫 포착 2024", "links": "[]", "today_order": "1", "today_group": "상위 50 팀"}],
                         p, rq.TODAY_COLUMNS)
            with open(p, encoding="utf-8", newline="") as f:
                got = list(csv.DictReader(f))
        self.assertEqual(got[0]["today_group"], "상위 50 팀")
        self.assertEqual(got[0]["summary"], "첫 포착 2024")

    def test_key_hash_follows_core_values_not_wording(self):
        teams = {"n": {**team("n", profile="unknown"), "first_seen": "2024-03-21", "first_release": ""},
                 "g": {**team("g", conf="inferred"), "first_seen": "2024-01-01"}}
        scope = {"n": 1, "g": 2}
        base = {(r["team_key"], r["reason"]): r["key_hash"] for r in rq.build_queue(scope, teams, set(), {}, [], [], [], {}, key_of=str)}
        self.assertEqual(base[("n", "newcomer_unverified")], rq.key_hash("newcomer_unverified", "2024-03-21"))
        self.assertEqual(base[("g", "genre")], rq.key_hash("genre", "록·밴드"))
        moved = {**teams, "n": {**teams["n"], "first_release": "2019-05-01"}, "g": {**teams["g"], "primary_genre": "재즈"}}
        after = {(r["team_key"], r["reason"]): r["key_hash"] for r in rq.build_queue(scope, moved, set(), {}, [], [], [], {}, key_of=str)}
        self.assertNotEqual(after[("n", "newcomer_unverified")], base[("n", "newcomer_unverified")])   # 더 이른 첫 발매가 생김
        self.assertNotEqual(after[("g", "genre")], base[("g", "genre")])                               # 대표 장르가 바뀜

    def test_key_hash_for_links_duplicates_and_established(self):
        by = {(r["team_key"], r["reason"]): r["key_hash"] for r in self.rows}
        self.assertEqual(by[("a", "link_mid")], rq.key_hash("link_mid", "instagram:a_band"))
        self.assertEqual(by[("a", "duplicate")], rq.key_hash("duplicate", "a|zz"))
        self.assertEqual(by[("w", "namesake")], rq.key_hash("namesake", "melon:999"))
        old = {"w": {"detail": "가장 이른 기록 2015-03-01 — 멜론 2015-03-01 · 5년보다 이름", "core": "2015-03-01|멜론"}}
        rows = rq.build_queue(self.scope, self.teams, self.outcomes, self.links, [], [], [], old, key_of=str)
        est = next(r for r in rows if r["reason"] == "established")
        self.assertEqual(est["key_hash"], rq.key_hash("established", "2015-03-01|멜론"))
        self.assertIn("가장 이른 기록 2015-03-01", est["detail"])

    def test_confirmed_by_key_hash_survives_reworded_detail_and_legacy_detail_hash_still_counts(self):
        rows = [{"team_key": "a", "reason": "genre", "detail": "새로 쓴 문장", "key_hash": "k1"},
                {"team_key": "b", "reason": "genre", "detail": "옛 문장", "key_hash": "k2"},
                {"team_key": "c", "reason": "genre", "detail": "문장", "key_hash": "k3"},
                {"team_key": "d", "reason": "genre", "detail": "문장", "key_hash": "k4"}]
        confirmed = {"a|genre": {"checked": "2026-11-29", "key_hash": "k1", "detail_hash": rq.detail_hash("옛 문장")},   # 핵심 값 같음
                     "b|genre": {"checked": "2026-11-29", "detail_hash": rq.detail_hash("옛 문장")},                    # 옛 지문만 — 문장이 같음
                     "c|genre": {"checked": "2026-11-29", "key_hash": "zz", "detail_hash": rq.detail_hash("딴 문장")},   # 핵심 값이 바뀜
                     "d|genre": {"checked": "2026-11-29"}}                                                             # 지문 없이 확인만
        self.assertEqual([r["team_key"] for r in rq.drop_confirmed(rows, confirmed)], ["c"])

    def test_upgrade_gives_legacy_entries_a_key_hash_once(self):
        rows = [{"team_key": "a", "reason": "newcomer_unverified", "detail": "바뀐 문장", "key_hash": "kn"},
                {"team_key": "a", "reason": "genre", "detail": "장르 짐작", "key_hash": "kg"},
                {"team_key": "b", "reason": "genre", "detail": "x", "key_hash": "kb"}]
        confirmed = {"a|newcomer_unverified": {"checked": "2026-11-29", "detail_hash": "old1"},
                     "b|genre": {"checked": "2026-11-29", "key_hash": "kb", "detail_hash": "old2"},
                     "gone|genre": {"checked": "2026-11-29", "detail_hash": "old3"}}
        new, n = rq.upgrade_confirmed(confirmed, rows)
        self.assertEqual(new["a|newcomer_unverified"], {"checked": "2026-11-29", "detail_hash": "old1", "key_hash": "kn"})
        self.assertEqual(new["a|genre"], {"checked": "2026-11-29", "key_hash": "kg"})   # 합쳐 보이던 줄을 확인했던 것 → 장르도 같이
        self.assertEqual(new["gone|genre"], confirmed["gone|genre"])                    # 지금 줄이 없으면 그대로
        self.assertEqual(n, 2)
        self.assertEqual(rq.upgrade_confirmed(new, rows), (new, 0))                     # 두 번째는 바꿀 것이 없다
        self.assertNotIn("key_hash", confirmed["a|newcomer_unverified"])                # 원본은 그대로

    def test_learned_rules_resolve_rows_and_keep_audit_rows(self):
        rule = {"id": "genre:confidence=inferred", "reason": "genre", "features": {"confidence": "inferred"}, "verdict": "right",
                "n": 36, "rate": 1.0, "lower": 0.9, "status": "on", "label": "장르 추정·빈칸 · 장르 근거 짐작"}
        rows = [{"team_key": f"t{i}", "reason": "genre", "detail": "장르 '록·밴드'는 짐작(같은 무대 팀·리뷰로 추정)"} for i in range(12)]
        teams = {f"t{i}": {"genre_confidence": "inferred", "primary_genre": "록·밴드"} for i in range(12)}
        kept, auto = rq.apply_learned_rules(rows, teams, [], rules={"rules": [rule]})
        self.assertEqual((len(kept), len(auto["resolved"]), len(auto["audit"])), (2, 10, 2))
        self.assertTrue(all("사람 판정 36건" in r["auto_rule"] for r in kept))
        same, none = rq.apply_learned_rules(rows, teams, [], rules={})
        self.assertEqual(len(same), 12)

    def test_write_csv_columns(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "review_queue.csv"
            rq.write_csv(self.rows, p)
            got = list(csv.DictReader(open(p, encoding="utf-8")))
        self.assertEqual(list(got[0].keys()), rq.COLUMNS)
        self.assertEqual(len(got), len(self.rows))


class TodayDataTest(unittest.TestCase):
    """지금 저장소의 '오늘 먼저 볼' 목록이 검수 목록과 같은 판에서 나왔고, 이미 확인된 줄이 섞이지 않았는지."""

    def test_today_rows_come_from_the_current_queue_and_are_not_confirmed(self):
        import json
        lab = ROOT / "docs" / "lab" / "data"
        today_path, queue_path = lab / "review_today.csv", lab / "review_queue.csv"
        if not today_path.exists() or not queue_path.exists():
            self.skipTest("검수 목록 파일이 없음")

        def read(path):
            with open(path, encoding="utf-8", newline="") as f:
                return list(csv.DictReader(f))
        today, queue = read(today_path), read(queue_path)
        sample = read(lab / "quality_sample.csv") if (lab / "quality_sample.csv").exists() else []
        hashes = {(r["team_key"], r["reason"]): r.get("key_hash", "") for r in queue}
        samples = {(r["team_key"], r["reason"]) for r in sample}
        confirmed = json.loads(rq.CONFIRMED.read_text(encoding="utf-8")).get("confirmed", {}) if rq.CONFIRMED.exists() else {}
        self.assertEqual([r["today_order"] for r in today], [str(i) for i in range(1, len(today) + 1)])
        for r in today:
            k = (r["team_key"], r["reason"])
            self.assertTrue(k in hashes or k in samples, f"검수 목록에 없는 줄: {k}")
            if k in hashes:
                self.assertEqual(r.get("key_hash", ""), hashes[k], f"검수 목록과 지문이 다름(옛 판): {k}")
            self.assertFalse(rq._is_confirmed(r, confirmed.get(f"{k[0]}|{k[1]}")), f"이미 확인된 줄: {k}")


if __name__ == "__main__":
    unittest.main()


class VenueTypeRowsTest(unittest.TestCase):
    """공연장 종류·크기 '확인 필요' — 공연 밤 많은 인디 공연장 상위 20곳을 #/review 에 (사용자가 아는 곳이면 바로 고치게, 2026-11-29)."""

    PROFILES = {
        "클럽A": {"nights": 300, "scene": "indie", "type": None, "tier": None, "sources": [{"url": "https://www.instagram.com/a/"}]},
        "클럽B": {"nights": 200, "scene": "indie", "type": "live_club", "tier": None, "type_confidence": "mid"},
        "카페C": {"nights": 150, "scene": "indie", "type": "cafe", "tier": "S", "type_confidence": "low"},
        "큰홀": {"nights": 500, "scene": "mainstream", "type": None, "tier": None},
        "@account": {"nights": 400, "scene": "indie", "type": None, "tier": None},
        "다됨": {"nights": 900, "scene": "indie", "type": "live_club", "tier": "S", "type_confidence": "high"},
    }

    def test_rows(self):
        rows, counts = rq.venue_type_rows(self.PROFILES, limit=2)
        self.assertEqual([r["team_key"] for r in rows], ["venue_type:클럽A", "venue_type:클럽B"])   # 공연 밤 많은 순, 대형·계정·확인 끝난 곳 뺌
        self.assertEqual(rows[0]["reason"], "venue_type")
        self.assertIn("종류 미정", rows[0]["detail"])
        self.assertIn("크기 모름", rows[0]["detail"])
        self.assertEqual(rows[0]["evidence_url"], "https://www.instagram.com/a/")
        self.assertIn("크기 모름", rows[1]["detail"])
        self.assertEqual(counts, {"need": 3, "type_missing": 1, "size_missing": 2, "low_confidence": 1, "shown": 2})
        self.assertIn("venue_type", rq.REASONS)

    def test_map_only_profiles_not_counted(self):
        """지도용 가벼운 프로필(venue_profiles map_only — 앞으로 공연만 있는 곳)은 검수 대상·남은 수에 안 섞는다."""
        profiles = {**self.PROFILES, "새곳": {"nights": 0, "scene": "indie", "type": None, "tier": None, "map_only": "upcoming_only"}}
        rows, counts = rq.venue_type_rows(profiles, limit=10)
        self.assertNotIn("venue_type:새곳", [r["team_key"] for r in rows])
        self.assertEqual(counts["need"], 3)


class YtPendingTest(unittest.TestCase):
    def test_pending_search_channel_becomes_link_mid_row(self):
        teams = {"a": {"display_name": "에이", "primary_genre": "록·밴드", "genre_confidence": "profile"}}
        pending = {"a": {"channel_id": "UC" + "a" * 22, "title": "Ay Official", "pending": True, "why": "이름만 같음"},
                   "b": {"channel_id": "UC" + "b" * 22, "title": "B", "pending": True, "why": "이름만 같음"},   # 대상 밖
                   "c": {"channel_id": "UC" + "c" * 22, "title": "C", "evidence": "영상 제목"}}
        rows = rq.build_queue({"a": 1}, teams, set(), {}, [], [], [], {}, key_of=str, yt_pending=pending)
        mid = [r for r in rows if r["reason"] == "link_mid"]
        self.assertEqual(len(mid), 1)
        self.assertIn("유튜브 채널 'Ay Official'", mid[0]["detail"])
        self.assertEqual(mid[0]["evidence_url"], "https://www.youtube.com/channel/UC" + "a" * 22)
        self.assertEqual(mid[0]["key_hash"], rq.key_hash("link_mid", "youtube:uc" + "a" * 22))
