"""venue_profiles: 앱 공연장 상세(Chartmetric 공연장 페이지처럼)에 쓸 공연장 프로필 만들기."""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import venue_profiles as vp  # noqa: E402

AS_OF = date(2026, 11, 27)
CFG = {"tiers": [{"tier": "S", "max": 150}, {"tier": "M", "max": 400}, {"tier": "L", "max": 1000},
                 {"tier": "XL", "max": None}],
       "venues": {"큰홀": {"capacity": 450, "tier": "L", "source": "u"},
                  "작은클럽": {"capacity": None, "tier": None},
                  "축제": {"capacity": None, "tier": None, "not_venue": True}}}
TEAMS = {"a": "에이", "b": "비", "c": "씨", "w": "우승팀", "x": "엑스"}


def _gigs():
    return [
        ("w", date(2024, 3, 1), "작은클럽"), ("w", date(2024, 9, 1), "큰홀"),     # 정답(2025-01-01) 전에 큰홀
        ("x", date(2025, 6, 1), "큰홀"),                                           # 정답(2025-01-01) 뒤에야 큰홀 → 아님
        ("a", date(2026, 3, 1), "큰홀"),                                           # a 의 첫 공연 = 큰홀 (첫 출연)
        ("b", date(2025, 1, 1), "작은클럽"), ("b", date(2026, 5, 1), "큰홀"),       # b 는 작은클럽이 첫 무대
        ("c", date(2026, 5, 1), "큰홀"),
        ("c", date(2027, 1, 2), "큰홀"),                                           # 예정 공연 → 날짜 수엔 안 셈
        ("a", date(2026, 6, 1), "축제"),                                           # 공연장 아님
    ]


OUTCOMES = [{"team_key": "w", "announced_date": date(2025, 1, 1), "counted": True, "program_label": "올해의 헬로루키",
             "grade": "S"},
            {"team_key": "x", "announced_date": date(2025, 1, 1), "counted": True, "program_label": "튠업", "grade": "S"},
            {"team_key": "b", "announced_date": date(2026, 1, 1), "counted": False, "program_label": "한대음 후보",
             "grade": "B"}]
SNAPSHOT = {"c": (1, 9.5), "a": (3, 7.0), "b": (40, 2.0)}


class ProfilesTest(unittest.TestCase):
    def setUp(self):
        self.p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {"큰홀": "서울"}, AS_OF)

    def test_capacity_tier_city(self):
        big = self.p["큰홀"]
        self.assertEqual((big["tier"], big["capacity"], big["city"]), ("L", 450, "서울"))
        self.assertEqual((self.p["작은클럽"]["tier"], self.p["작은클럽"]["city"]), (None, ""))
        self.assertNotIn("축제", self.p)

    def test_monthly_nights_exclude_future_and_upcoming_counted(self):
        big = self.p["큰홀"]
        self.assertEqual(big["monthly"]["2026-05"], 1)            # b·c 같은 날 = 공연 날짜 1
        self.assertNotIn("2027-01", big["monthly"])
        self.assertEqual(big["nights"], 4)                        # w·x·a·(b,c)
        self.assertEqual(big["upcoming_nights"], 1)

    def test_teams_last_year_and_first_timers(self):
        big = self.p["큰홀"]
        self.assertEqual(big["teams_1y"], 3)                      # a·b·c (2025-11-27 이후)
        self.assertEqual(big["first_timers_1y"], 2)               # a·c 는 우리 데이터 첫 공연이 여기
        self.assertAlmostEqual(big["first_timer_share_1y"], 2 / 3, places=3)

    def test_later_winners_only_if_played_before_outcome(self):
        winners = self.p["큰홀"]["later_winners"]
        self.assertEqual([w["team_key"] for w in winners], ["w"])
        self.assertEqual(winners[0]["first_here"], "2024-09-01")
        self.assertEqual(winners[0]["outcome"], "올해의 헬로루키")
        self.assertEqual(winners[0]["lead_months"], 4)
        self.assertEqual(self.p["큰홀"]["later_winners_total"], 1)
        self.assertEqual([w["team_key"] for w in self.p["작은클럽"]["later_winners"]], ["w"])   # 미집계 정답(b)은 안 셈

    def test_top_candidates_by_current_rank(self):
        top = self.p["큰홀"]["top_candidates"]
        self.assertEqual([t["team_key"] for t in top], ["c", "a", "b"])
        self.assertEqual(top[0], {"team_key": "c", "name": "씨", "rank": 1, "score": 9.5, "last_here": "2026-05-01"})

    def test_journey_before_after(self):
        big = self.p["큰홀"]
        self.assertEqual(big["before"], [["작은클럽", 1]])        # w 만 (b 는 1년 넘게 전)
        self.assertEqual(self.p["작은클럽"]["after"], [["큰홀", 1]])


class DiscoveryTest(unittest.TestCase):
    """발굴 주목도: 최근 12개월 공연일 × 첫 출연 신인 비율 × 정답 전 출연 비율 → 0~100 (정렬용)."""

    def setUp(self):
        self.p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {"큰홀": "서울"}, AS_OF)

    def test_raw_counts(self):
        d = self.p["큰홀"]["discovery"]
        self.assertEqual(d["nights_12m"], 2)                      # 2026-03-01 · 2026-05-01 (예정 공연 뺌)
        self.assertEqual(d["winner_base"], 2)                     # 1년 넘게 전에 처음 선 팀: w · x
        self.assertEqual(d["winner_hits"], 1)                     # 그중 정답 전에 선 팀: w
        self.assertAlmostEqual(d["winner_share"], 0.5)
        self.assertAlmostEqual(d["newcomer_share"], 2 / 3, places=3)

    def test_no_recent_nights_means_no_score(self):
        d = self.p["작은클럽"]["discovery"]
        self.assertEqual(d["nights_12m"], 0)
        self.assertIsNone(d["score"])
        self.assertEqual((d["winner_base"], d["winner_hits"]), (2, 1))   # w(정답 전) · b(미집계 정답 → 아님)

    def test_score_in_range(self):
        s = self.p["큰홀"]["discovery"]["score"]
        self.assertTrue(0 < s <= 100, s)

    def test_block_formula_with_shrinkage(self):
        raw = {"nights_12m": 365, "teams_1y": 10, "first_timers_1y": 10, "winner_base": 10, "winner_hits": 10}
        d = vp.discovery_block(raw, prior_new=0.5, prior_win=0.05)
        self.assertAlmostEqual(d["activity"], 1.0)
        self.assertAlmostEqual(d["newcomer_adj"], 0.75)           # (10 + 10×0.5) / (10 + 10)
        self.assertAlmostEqual(d["winner_adj"], 0.525)            # (10 + 10×0.05) / (10 + 10)
        self.assertAlmostEqual(d["winner_norm"], 1.0)             # 10% 이상이면 만점
        self.assertAlmostEqual(d["score"], round(100 * 0.75 ** (1 / 3), 1))

    def test_small_venue_pulled_toward_average(self):
        small = vp.discovery_block({"nights_12m": 12, "teams_1y": 1, "first_timers_1y": 1, "winner_base": 1,
                                    "winner_hits": 1}, prior_new=0.3, prior_win=0.02)
        self.assertLess(small["newcomer_adj"], 0.5)               # 1팀 중 1팀(100%)이어도 평균 쪽으로
        self.assertLess(small["winner_adj"], 0.2)

    def test_more_newcomers_scores_higher(self):
        base = {"nights_12m": 50, "teams_1y": 40, "winner_base": 40, "winner_hits": 2}
        lo = vp.discovery_block({**base, "first_timers_1y": 5}, prior_new=0.3, prior_win=0.02)
        hi = vp.discovery_block({**base, "first_timers_1y": 30}, prior_new=0.3, prior_win=0.02)
        self.assertGreater(hi["score"], lo["score"])

    def test_priors_are_pooled(self):
        profs = {"A": {"teams_1y": 10, "first_timers_1y": 5, "discovery": {"winner_base": 20, "winner_hits": 1}},
                 "B": {"teams_1y": 30, "first_timers_1y": 5, "discovery": {"winner_base": 80, "winner_hits": 4}}}
        self.assertEqual(vp.discovery_priors(profs), (10 / 40, 5 / 100))


class GeoTest(unittest.TestCase):
    def test_geo_copied_from_master_via_matching(self):
        master = {"venues": [{"name": "큰 홀 서교", "our_names": ["큰홀"], "city": "서울", "lat": 37.55, "lon": 126.92,
                              "geo_confidence": "high"},
                             {"name": "작은클럽", "city": "부산"}]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "v.json"
            p.write_text(json.dumps(master, ensure_ascii=False), encoding="utf-8")
            geo = vp.load_geo(["큰홀", "작은클럽", "없는곳"], p)
        self.assertEqual(geo["큰홀"], {"lat": 37.55, "lon": 126.92, "geo_confidence": "high", "city": "서울"})
        self.assertEqual(geo["작은클럽"], {"lat": None, "lon": None, "geo_confidence": None, "city": "부산"})
        self.assertNotIn("없는곳", geo)

    def test_profile_carries_geo_and_city_fallback(self):
        geo = {"큰홀": {"lat": 37.55, "lon": 126.92, "geo_confidence": "high", "city": "서울"},
               "작은클럽": {"lat": None, "lon": None, "geo_confidence": None, "city": "부산"}}
        p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF, geo=geo)
        self.assertEqual((p["큰홀"]["lat"], p["큰홀"]["lon"], p["큰홀"]["geo_confidence"]), (37.55, 126.92, "high"))
        self.assertEqual(p["작은클럽"]["city"], "부산")              # 도시 표에 없으면 마스터 목록 도시로
        self.assertIsNone(p["작은클럽"]["lat"])

    def test_missing_master_file(self):
        self.assertEqual(vp.load_geo(["큰홀"], Path("/nonexistent/v.json")), {})


class CitiesTest(unittest.TestCase):
    def test_missing_file_is_empty(self):
        self.assertEqual(vp.load_cities(Path("/nonexistent/venues_kr.json")), {})

    def test_accepts_common_shapes(self):
        shapes = [{"venues": {"A": {"city": "부산"}}}, {"A": {"city": "부산"}}, {"A": "부산"},
                  {"venues": [{"venue": "A", "city": "부산"}]}, {"A": {"region": "부산"}}]
        for shape in shapes:
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "v.json"
                p.write_text(json.dumps(shape, ensure_ascii=False), encoding="utf-8")
                self.assertEqual(vp.load_cities(p), {"A": "부산"}, shape)


class PayloadTest(unittest.TestCase):
    def test_payload_shape(self):
        prof = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF)
        out = vp.payload(prof, AS_OF)
        self.assertEqual(out["as_of"], "2026-11-27")
        self.assertEqual(list(out["venues"])[0], "큰홀")          # 공연 날짜 많은 순
        json.dumps(out, ensure_ascii=False)                        # JSON 으로 쓸 수 있어야 함


if __name__ == "__main__":
    unittest.main()


class MasterMetaTest(unittest.TestCase):
    """공연장 종류(type·type_basis)·한/영 별칭·'묶지 않음' 근거·수용 인원 출처 칸 (앱 공연장 상세·목록 '유형' 필터)."""

    MASTER = {"types": {"live_club": "라이브클럽", "hall": "홀·공연장"},
              "venues": [{"name": "큰 홀 서교", "aliases": ["Big Hall"], "our_names": ["큰홀"], "type": "hall",
                          "type_basis": "수동: 공식 소개"},
                         {"name": "작은클럽", "aliases": [], "type": "", "instagram": "smallclub"},
                         {"name": "닫은클럽", "aliases": [], "type": "live_club", "status": "closed",
                          "status_note": "2021 영업 종료", "moved_to": None},
                         {"name": "옮긴곳", "aliases": [], "type": "cafe", "status": "unknown",
                          "status_note": "둔산점으로 옮긴 듯", "moved_to": "대전 서구 대덕대로 244"}],
              "statuses": {"open": "운영", "unknown": "확인 필요", "closed": "폐업", "paused": "휴업"}}
    ALIASES = {"aliases": [{"venue": "큰홀", "variants": ["큰 홀(BIG HALL)", "@bighall"], "reason": "같은 곳"}],
               "_묶지_않음": [{"names": ["큰홀", "큰홀 2관"], "reason": "주소가 다름"}]}

    def _write(self, d, name, obj):
        p = Path(d) / name
        p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return p

    def test_master_meta_type_label_and_aliases(self):
        with tempfile.TemporaryDirectory() as d:
            meta = vp.load_master_meta(["큰홀", "작은클럽", "없는곳"], self._write(d, "v.json", self.MASTER))
        self.assertEqual(meta["큰홀"]["type"], "hall")
        self.assertEqual(meta["큰홀"]["type_label"], "홀·공연장")
        self.assertEqual(meta["큰홀"]["type_basis"], "수동: 공식 소개")
        self.assertEqual(meta["큰홀"]["aliases"], ["Big Hall", "큰 홀 서교"])     # 마스터 대표 이름도 별칭(우리 이름과 다르면)
        self.assertIsNone(meta["작은클럽"]["type"])                                # 빈 type 은 None(유형 미정)
        self.assertIsNone(meta["작은클럽"]["type_label"])
        self.assertNotIn("없는곳", meta)

    def test_master_meta_carries_operating_status(self):
        # 앱 공연장 목록·상세에 '폐업'·'이전' 표시를 하려면 운영 상태가 앱 데이터까지 와야 한다
        with tempfile.TemporaryDirectory() as d:
            meta = vp.load_master_meta(["닫은클럽", "옮긴곳", "작은클럽"], self._write(d, "v.json", self.MASTER))
        self.assertEqual((meta["닫은클럽"]["status"], meta["닫은클럽"]["status_label"]), ("closed", "폐업"))
        self.assertEqual(meta["닫은클럽"]["status_note"], "2021 영업 종료")
        self.assertEqual(meta["옮긴곳"]["moved_to"], "대전 서구 대덕대로 244")
        self.assertIsNone(meta["작은클럽"]["status"])                              # 상태 칸이 없으면 None
        p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF,
                              meta={"작은클럽": meta["닫은클럽"]}, alias_notes={})
        self.assertEqual((p["작은클럽"]["status"], p["작은클럽"]["status_label"]), ("closed", "폐업"))
        self.assertEqual(p["작은클럽"]["status_note"], "2021 영업 종료")

    def test_alias_notes_skip_insta_handles_and_keep_not_merged(self):
        with tempfile.TemporaryDirectory() as d:
            notes = vp.load_alias_notes(self._write(d, "a.json", self.ALIASES))
        self.assertEqual(notes["큰홀"]["variants"], ["큰 홀(BIG HALL)"])          # '@계정'은 별칭 칸에 안 씀
        self.assertEqual(notes["큰홀"]["not_merged"], [{"names": ["큰홀", "큰홀 2관"], "reason": "주소가 다름"}])
        self.assertEqual(notes["큰홀 2관"]["not_merged"][0]["reason"], "주소가 다름")

    def test_missing_files_are_empty(self):
        self.assertEqual(vp.load_master_meta(["큰홀"], Path("/nonexistent/v.json")), {})
        self.assertEqual(vp.load_alias_notes(Path("/nonexistent/a.json")), {})

    def test_profile_carries_type_aliases_and_capacity_source(self):
        cfg = {**CFG, "venues": {**CFG["venues"], "큰홀": {"capacity": 450, "tier": "L", "source": "https://x/cap",
                                                           "source_note": "공식 안내", "confidence": "high",
                                                           "checked": "2026-11-27"}}}
        meta = {"큰홀": {"type": "hall", "type_label": "홀·공연장", "type_basis": "수동", "aliases": ["Big Hall"]}}
        notes = {"큰홀": {"variants": ["큰 홀(BIG HALL)"], "not_merged": [{"names": ["큰홀", "큰홀 2관"], "reason": "r"}]}}
        p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, cfg, {}, AS_OF, meta=meta, alias_notes=notes)
        big = p["큰홀"]
        self.assertEqual((big["type"], big["type_label"], big["type_basis"]), ("hall", "홀·공연장", "수동"))
        self.assertEqual(big["aliases"], ["Big Hall", "큰 홀(BIG HALL)"])
        self.assertEqual(big["not_merged"], [{"names": ["큰홀", "큰홀 2관"], "reason": "r"}])
        self.assertEqual(big["capacity_source"], "https://x/cap")
        self.assertEqual(big["capacity_note"], "공식 안내")
        self.assertEqual(big["capacity_confidence"], "high")
        self.assertEqual(big["capacity_checked"], "2026-11-27")
        small = p["작은클럽"]                                                       # 마스터·별칭·출처가 없으면 빈 값
        self.assertEqual((small["type"], small["aliases"], small["not_merged"]), (None, [], []))
        self.assertIsNone(small["capacity_source"])


class SceneTest(unittest.TestCase):
    """scene = indie(인디 공연이 있었던 곳) / mainstream(대형·대중 공연장) — 앱 공연장 목록 기본 보기는 indie 만 (2026-11-29)."""

    def prof(self, **kw):
        base = {"tier": None, "later_winners_total": 0, "top_candidates": [], "mainstream": False}
        base.update(kw)
        return base

    def test_indie_evidence_beats_size(self):
        s, why = vp.venue_scene(self.prof(tier="XL", later_winners_total=2))
        self.assertEqual(s, "indie")
        self.assertIn("수상·선정 전", why)
        s, why = vp.venue_scene(self.prof(tier="L", mainstream=True, top_candidates=[{"team_key": "a"}]))
        self.assertEqual(s, "indie")
        self.assertIn("후보", why)

    def test_big_or_mainstream_without_indie_evidence(self):
        self.assertEqual(vp.venue_scene(self.prof(tier="XL"))[0], "mainstream")
        self.assertEqual(vp.venue_scene(self.prof(tier="L"))[0], "mainstream")
        self.assertEqual(vp.venue_scene(self.prof(tier="M", mainstream=True))[0], "mainstream")

    def test_small_or_unknown_size_is_indie(self):
        self.assertEqual(vp.venue_scene(self.prof(tier="S"))[0], "indie")
        self.assertEqual(vp.venue_scene(self.prof(tier="M"))[0], "indie")
        self.assertEqual(vp.venue_scene(self.prof())[0], "indie")

    def test_master_meta_carries_mainstream_flag_and_profile_has_scene(self):
        master = {"venues": [{"name": "큰홀", "aliases": [], "type": "hall", "mainstream": True}]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "v.json"
            p.write_text(json.dumps(master, ensure_ascii=False), encoding="utf-8")
            meta = vp.load_master_meta(["큰홀"], p)
        self.assertTrue(meta["큰홀"]["mainstream"])
        prof = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF, meta=meta, alias_notes={})
        self.assertIn(prof["큰홀"]["scene"], ("indie", "mainstream"))
        self.assertTrue(prof["큰홀"]["scene_basis"])


class TeamMetaTest(unittest.TestCase):
    """KOPIS 반영 뒤 공연장 숫자(2026-11-29): KOPIS 에만 나오는 이름(공연 제목일 수 있음)은 팀 수에서 빼고(공연 날짜 수는 그대로),
    첫 무대 신인에서 기성 팀(첫 발매가 그 첫 공연보다 5년 넘게 앞섬)을 뺀다. '여기서 첫 무대를 연 신인이 어디까지'는 첫 발매를 아는 신인과
    모르는 팀을 따로 센다."""

    def test_kopis_only_names_not_counted_as_teams(self):
        p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF, team_meta={"c": {"kopis_only": True}})
        self.assertEqual(p["큰홀"]["teams_1y"], 2)                 # a·b (c 는 KOPIS 에만 나오는 이름)
        self.assertEqual(p["큰홀"]["nights"], 4)                   # 공연 날짜 수는 그대로

    def test_established_not_first_timer(self):
        base = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF)
        p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF,
                              team_meta={"a": {"first_release": date(2010, 1, 1)}})
        self.assertEqual(p["큰홀"]["first_timers_1y"], base["큰홀"]["first_timers_1y"] - 1)

    def test_debut_path_splits_known_and_unknown_debut(self):
        meta = {"w": {"first_release": date(2023, 5, 1)}}          # w = 첫 발매 아는 신인, b = 첫 발매 모름
        d = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF, team_meta=meta)["작은클럽"]["debut_path"]
        self.assertEqual((d["newcomers"], d["newcomers_big"], d["newcomers_won"]), (1, 1, 1))   # w → 큰홀(L), 정답
        self.assertEqual((d["unknown"], d["unknown_big"]), (1, 1))                               # b → 큰홀
        self.assertEqual(d["established"], 0)
        self.assertEqual(d["examples"][0]["team_key"], "w")

    def test_sources_passed_through(self):
        meta = {"작은클럽": {"type": "live_club", "sources": [{"url": "https://www.indiego.co.kr/venues/1-x", "note": "인디고 공연장 페이지"}]}}
        p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF, meta=meta)
        self.assertEqual(p["작은클럽"]["sources"][0]["url"], "https://www.indiego.co.kr/venues/1-x")

    def test_load_team_meta(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "teams.csv").write_text("team_key,display_name,first_release,newcomer_check\n"
                                               "a,에이,2021-03-01,verified\nk,케이,,kopis_only\n", encoding="utf-8")
            meta = vp.load_team_meta(Path(d))
        self.assertEqual(meta["a"]["first_release"], date(2021, 3, 1))
        self.assertTrue(meta["k"]["kopis_only"])
        self.assertFalse(meta["a"]["kopis_only"])


class TypeTagsTest(unittest.TestCase):
    """품질 기준(docs/metadata_quality.md 4번 — 값마다 출처·확인 날짜·확신도): 공연장 종류에도 확인 날짜·확신도 꼬리표."""

    def test_explicit_fields_win(self):
        t = vp.type_tags({"type": "live_club", "type_basis": "수동: 공식 인스타 소개 'BENDER LIVEHOUSE' (https://www.instagram.com/bender_hongdae/, 2026-11-29 확인)",
                          "type_checked": "2026-11-29", "type_confidence": "high", "checked": "2026-11-27"})
        self.assertEqual(t, {"type_checked": "2026-11-29", "type_confidence": "high"})

    def test_derived_from_basis(self):
        self.assertEqual(vp.type_tags({"type": "hall", "type_basis": "수용 인원 637명(venue_capacity 확인값) — 401명 이상은 홀", "checked": "2026-11-28"}),
                         {"type_checked": "2026-11-28", "type_confidence": "mid"})
        self.assertEqual(vp.type_tags({"type": "live_club", "type_basis": "수동: 인디고 공연장 소개 '마포구 서교동의 라이브 클럽' (https://x) (2026-11-27 확인)"}),
                         {"type_checked": "2026-11-27", "type_confidence": "mid"})
        self.assertEqual(vp.type_tags({"type": "cafe", "type_basis": "이전 조사에서 정한 값(이름 짐작과 다름) — 근거 링크(sources) 참고", "checked": "2026-11-26"})["type_confidence"], "low")
        self.assertEqual(vp.type_tags({"type": "", "type_basis": ""}), {"type_checked": None, "type_confidence": None})

    def test_profile_carries_tags_and_status_checked(self):
        meta = {"작은클럽": {"type": "live_club", "type_basis": "x", "type_checked": "2026-11-29", "type_confidence": "high",
                          "status": "closed", "status_checked": "2026-11-29"}}
        p = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF, meta=meta)["작은클럽"]
        self.assertEqual((p["type_checked"], p["type_confidence"], p["status_checked"]), ("2026-11-29", "high", "2026-11-29"))


class PhotoTest(unittest.TestCase):
    """공연장 사진 = 위키미디어 공용 파일만, 저작자·라이선스·원본 링크가 다 있을 때 (docs/venue_photo_sources_2026-11-29.md)."""

    GOOD = {"file": "File:A.jpg", "thumb": "https://upload.wikimedia.org/wikipedia/commons/a/ab/A.jpg",
            "artist": "찍은이", "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0",
            "url": "https://commons.wikimedia.org/wiki/File:A.jpg", "checked": "2026-11-29", "kind": "stage"}

    def _write(self, data):
        d = tempfile.mkdtemp()
        p = Path(d) / "venue_photos.json"
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return p

    def test_load_photos_keeps_only_complete_commons_entries(self):
        p = self._write({"_설명": "x", "photos": {
            "작은클럽": self.GOOD,
            "저작자없음": {**self.GOOD, "artist": ""},
            "다른곳사진": {**self.GOOD, "thumb": "https://example.com/a.jpg"},
            "비자유": {**self.GOOD, "license": "Fair use"},
        }})
        photos = vp.load_photos(p)
        self.assertEqual(set(photos), {"작은클럽"})
        self.assertEqual(photos["작은클럽"]["license"], "CC BY 4.0")

    def test_missing_or_broken_file_is_empty(self):
        self.assertEqual(vp.load_photos(Path("/nonexistent/venue_photos.json")), {})
        self.assertEqual(vp.load_photos(self._write(["not", "a", "dict"])), {})

    def test_profile_carries_photo_or_none(self):
        prof = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {}, AS_OF, photos={"작은클럽": self.GOOD})
        self.assertEqual(prof["작은클럽"]["photo"]["url"], self.GOOD["url"])
        self.assertTrue(all(p.get("photo") is None for v, p in prof.items() if v != "작은클럽"))

    def test_repo_config_is_valid(self):
        path = Path(__file__).resolve().parent.parent / "config" / "venue_photos.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(vp.load_photos(path)), len(raw["photos"]), "config 의 사진은 모두 조건(공용·저작자·자유 라이선스)을 지켜야 함")


class MapOnlyTest(unittest.TestCase):
    """지도·목록용 가벼운 프로필(map_only) — KOPIS 제외 출처만 있는 대형 공연장 · 앞으로 공연만 있는 곳.
    인디 계산(발굴 주목도·후보·첫 출연·흐름)에는 끼지 않는다 (2026-11-29 '메이저 공연장도 다 들어가 있나')."""
    ROWS = [  # (공연장, 날짜, 출처 분류 role) — signals.csv 의 모든 공연 줄
        ("체육관", date(2026, 5, 1), "excluded"), ("체육관", date(2026, 9, 1), "excluded"),
        ("체육관", date(2026, 12, 20), "excluded"),
        ("새클럽", date(2026, 12, 5), "pending"), ("새클럽", date(2026, 12, 6), "discovery"),
        ("큰홀", date(2026, 5, 1), "excluded"),                      # 이미 프로필이 있는 곳 — 그대로
        ("@기획크루", date(2026, 12, 1), "pending"), ("공연장 미정", date(2026, 12, 1), "pending"),
        ("축제", date(2026, 12, 1), "pending"),
    ]
    META = {"체육관": {"mainstream": True, "type": "hall"}}
    GEO = {"체육관": {"lat": 37.5, "lon": 127.0, "geo_confidence": "high", "city": "서울"},
           "새클럽": {"lat": 37.55, "lon": 126.92, "geo_confidence": "high", "city": "서울"}}

    def setUp(self):
        self.base = vp.build_profiles(_gigs(), TEAMS, OUTCOMES, SNAPSHOT, CFG, {"큰홀": "서울"}, AS_OF)
        self.base_copy = json.loads(json.dumps(self.base, default=str))
        self.p = vp.add_map_only(self.base, self.ROWS, CFG, {}, AS_OF, geo=self.GEO, meta=self.META)

    def test_only_missing_real_venues_added(self):
        self.assertEqual(set(self.p) - set(self.base), {"체육관", "새클럽"})   # '@계정'·미정·공연장 아님은 빼고
        self.assertTrue(all(not self.p[v].get("map_only") for v in self.base))

    def test_existing_profiles_and_input_untouched(self):
        self.assertEqual(json.loads(json.dumps({v: self.p[v] for v in self.base}, default=str)), self.base_copy)
        self.assertEqual(json.loads(json.dumps(self.base, default=str)), self.base_copy)   # 입력을 바꾸지 않음

    def test_major_only_venue_is_mainstream_with_coords_and_no_indie_numbers(self):
        g = self.p["체육관"]
        self.assertEqual((g["map_only"], g["scene"], g["city"], g["lat"]), ("kopis_major", "mainstream", "서울", 37.5))
        self.assertEqual((g["nights"], g["teams_1y"], g["first_timers_1y"], g["later_winners_total"]), (0, 0, 0, 0))
        self.assertEqual((g["top_candidates"], g["before"], g["after"], g["monthly"]), ([], [], [], {}))
        self.assertIsNone(g["discovery"]["score"])
        self.assertEqual(g["upcoming_nights"], 0)                       # 인디 '예정 공연' 수에는 안 섞임
        self.assertEqual((g["major_nights"], g["major_upcoming_nights"]), (2, 1))   # KOPIS 대형 공연은 따로
        self.assertEqual((g["first_night"], g["last_night"]), ("2026-05-01", "2026-09-01"))

    def test_upcoming_only_venue_counts_upcoming_and_uses_size_rule(self):
        n = self.p["새클럽"]
        self.assertEqual((n["map_only"], n["upcoming_nights"], n["nights"]), ("upcoming_only", 2, 0))
        self.assertEqual(n["scene"], "indie")                           # 크기 모름 → 기존 규칙대로 인디 쪽
        self.assertIsNone(n["discovery"]["score"])
        self.assertIsNone(n["first_night"])

    def test_discovery_priors_and_scores_unchanged(self):
        self.assertEqual(vp.discovery_priors(self.p), vp.discovery_priors(self.base))
        scored = lambda ps: {v: p["discovery"]["score"] for v, p in ps.items() if p["discovery"]["score"] is not None}  # noqa: E731
        self.assertEqual(scored(self.p), scored(self.base))

    def test_payload_and_summary_accept_map_only(self):
        out = vp.payload(self.p, AS_OF)
        self.assertEqual(set(out["venues"]), set(self.p))
        self.assertIn("map_only", out["notes"])
        self.assertIn("지도용", vp.summary(self.p))

    def test_load_map_rows_reads_all_roles(self):
        d = Path(tempfile.mkdtemp())
        (d / "signals.csv").write_text(
            "team_key,branch,source,program,stage_rank,signal_date,venue,role\n"
            "a,공연,kopis,,,2026-05-01,체육관,excluded\n"
            "b,공연,indiego,,,2026-12-05,새클럽,pending\n"
            "c,발매,melon,,,2026-05-01,,discovery\n", encoding="utf-8")
        self.assertEqual(vp.load_map_rows(d), [("새클럽", date(2026, 12, 5), "pending"),
                                               ("체육관", date(2026, 5, 1), "excluded")])
