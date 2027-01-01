"""이벤트 한 줄 표(build_events) 테스트 — 원본 행 → 후보, 같은 공연 합치기, 숫자, 다가오는 공연 파일."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_events as be  # noqa: E402
import event_schema as es  # noqa: E402

GIG_COLS = ["collected_at", "source", "collector", "source_id", "gig_date", "gig_time", "title", "venue_text",
            "artist_text", "artist_source_id", "gig_url", "artist_url", "lineup_order", "lineup_time", "lineup_size",
            "gig_scale"]
MATCHER = es.VenueMatcher({"언플러그드 라운지": "카페 언플러그드 홍대점", "카페 언플러그드 홍대점": "카페 언플러그드 홍대점",
                           "@unplugged_hd": "카페 언플러그드 홍대점"})


def gig(**kw):
    base = dict.fromkeys(GIG_COLS, "")
    base.update({"collected_at": "2026-12-29T22:00:00+09:00", "source": "indiego", "source_id": "2082",
                 "gig_date": "2027-01-05", "gig_time": "19:30", "title": "어썸나이트",
                 "venue_text": "언플러그드 라운지 (서울 마포구 와우산로29길 15 2층)", "artist_text": "노바나 프로젝트",
                 "gig_url": "https://www.indiego.co.kr/events/2082"})
    base.update(kw)
    return base


def key_of(name):
    return es.team_key(name, {})


class GigCandidatesTest(unittest.TestCase):
    def test_rows_of_one_gig_become_one_candidate_with_lineup(self):
        rows = [gig(), gig(artist_text="261"), gig(collected_at="2026-12-30T22:00:00+09:00", artist_text="261")]
        cands = be.gig_candidates(rows, MATCHER, key_of)
        self.assertEqual(len(cands), 1)
        c = cands[0]
        self.assertEqual(c["lineup"], [key_of("노바나 프로젝트"), key_of("261")])
        self.assertEqual(c["venue_key"], "카페 언플러그드 홍대점")
        self.assertEqual(c["venue_name"], "언플러그드 라운지")
        self.assertEqual(c["start_time"], "19:30")
        self.assertEqual(c["first_seen"], "2026-12-29T22:00:00+09:00")
        self.assertEqual(c["updated"], "2026-12-30T22:00:00+09:00")
        self.assertEqual(c["ticket_url"], "https://www.indiego.co.kr/events/2082")   # 인디고는 예매 사이트

    def test_info_site_is_not_ticket(self):
        c = be.gig_candidates([gig(source="kopis", source_id="PF1", gig_url="https://kopis.or.kr/x")], MATCHER, key_of)[0]
        self.assertIsNone(c["ticket_url"])
        self.assertEqual(c["source_urls"], ["https://kopis.or.kr/x"])

    def test_row_without_date_is_skipped(self):
        self.assertEqual(be.gig_candidates([gig(gig_date="")], MATCHER, key_of), [])


class InstaCandidatesTest(unittest.TestCase):
    def test_venue_lineup_posts_grouped_by_post_and_date(self):
        rows = [{"collected_at": "2026-12-28T21:00:00+09:00", "source": "instagram", "outlet": "@unplugged_hd",
                 "title": "LIVE | 연말 공연 안내", "url": "https://www.instagram.com/p/AAA/", "artist_text": "novana",
                 "artist_handle": "@novana", "pick_label": "venue_lineup", "event_date": "2027-01-05", "venue_text": ""},
                {"collected_at": "2026-12-28T21:00:00+09:00", "source": "instagram", "outlet": "@unplugged_hd",
                 "title": "LIVE | 연말 공연 안내", "url": "https://www.instagram.com/p/AAA/", "artist_text": "x",
                 "artist_handle": "@x", "pick_label": "venue_lineup", "event_date": "2027-01-05", "venue_text": ""},
                {"pick_label": "magazine", "event_date": "2027-01-05", "url": "u2"}]
        cands = be.insta_candidates(rows, MATCHER, {"novana": "노바나프로젝트"}, key_of)
        self.assertEqual(len(cands), 1)
        self.assertEqual(cands[0]["venue_key"], "카페 언플러그드 홍대점")
        self.assertEqual(cands[0]["lineup"], ["노바나프로젝트", "@x"])
        self.assertIsNone(cands[0]["start_time"])

    def test_name_used_when_handle_unknown(self):
        row = {"collected_at": "2026-12-28T21:00:00+09:00", "outlet": "@unplugged_hd", "title": "Marshall Live",
               "url": "https://www.instagram.com/p/BBB/", "artist_text": "주도면밀", "artist_handle": "@judomenmil_udon",
               "pick_label": "venue_lineup", "event_date": "2026-12-11", "venue_text": ""}
        self.assertEqual(be.insta_candidates([row], MATCHER, {}, key_of)[0]["lineup"], [key_of("주도면밀")])

    def _promo_row(self, title):
        return {"collected_at": "2026-12-28T21:00:00+09:00", "outlet": "@delay_relay", "title": title,
                "url": "https://www.instagram.com/p/CCC/", "artist_text": "", "artist_handle": "@dawnonyoo",
                "pick_label": "venue_lineup", "event_date": "2027-01-08", "venue_text": ""}

    def test_promoter_account_is_not_a_venue(self):
        """기획사·레이블·페스티벌 계정('@delay_relay')은 공연장으로 묶지 않는다 — 글에서 공연장을 못 찾으면 공연장 칸을 비움."""
        c = be.insta_candidates([self._promo_row("LINEUP Delay Relay 2027.01.08 (금)")], MATCHER, {}, key_of)[0]
        self.assertEqual((c["venue_key"], c["venue_name"], c["venue_known"]), ("", "", False))

    def test_promoter_post_uses_single_venue_named_in_text(self):
        """글에 우리 표의 공연장(계정 또는 이름)이 하나만 나오면 그곳으로."""
        c = be.insta_candidates([self._promo_row("타임테이블 D1: 2027.01.08금 @unplugged_hd 7:00~7:30")], MATCHER, {}, key_of)[0]
        self.assertEqual((c["venue_key"], c["venue_known"]), ("카페 언플러그드 홍대점", True))

    def test_account_mapped_to_itself_is_still_not_a_venue(self):
        """연결표가 모르는 계정을 자기 자신으로 적어 둔 경우('@delay_relay' → '@delay_relay')도 공연장이 아님."""
        m = es.VenueMatcher({"@delay_relay": "@delay_relay", "@unplugged_hd": "카페 언플러그드 홍대점"})
        c = be.insta_candidates([self._promo_row("LINEUP 2027.01.08")], m, {}, key_of)[0]
        self.assertEqual(c["venue_key"], "")
        c = be.insta_candidates([self._promo_row("D1 @unplugged_hd @delay_relay")], m, {}, key_of)[0]
        self.assertEqual(c["venue_key"], "카페 언플러그드 홍대점")

    def test_promoter_post_with_two_venues_left_blank(self):
        c = be.insta_candidates([self._promo_row("01.08 @unplugged_hd / 01.09 @another_hall")],
                                es.VenueMatcher({"@unplugged_hd": "카페 언플러그드 홍대점", "@another_hall": "다른 홀"}), {}, key_of)[0]
        self.assertEqual(c["venue_key"], "")


def cand(source, sid, lineup, venue="카페 언플러그드 홍대점", date="2027-01-05", title=None, **kw):
    base = {"source": source, "source_id": sid, "kind": "공연", "title": title or f"공연 {source} {sid}", "date": date, "start_time": None,
            "venue_key": venue, "venue_name": venue, "venue_known": True, "lineup": lineup, "ticket_url": None,
            "price": None, "source_urls": [f"https://{source}/{sid}"], "first_seen": "2026-12-01T00:00:00+09:00",
            "updated": "2026-12-02T00:00:00+09:00"}
    base.update(kw)
    return base


class MergeTest(unittest.TestCase):
    def test_same_day_venue_and_shared_team_merge(self):
        a = cand("indiego", "1", ["a", "b"], start_time="19:30", ticket_url="https://indiego/1")
        b = cand("instagram", "p", ["b", "c"], title="LIVE 안내", first_seen="2026-11-20T00:00:00+09:00")
        events = be.merge_candidates([a, b])
        self.assertEqual(len(events), 1)
        e = events[0]
        self.assertEqual(e["sources"], ["indiego", "instagram"])
        self.assertEqual(e["lineup"], ["a", "b", "c"])
        self.assertEqual(e["title"], "공연 indiego 1")      # 인디고 제목이 인스타 글 제목보다 앞
        self.assertEqual(e["start_time"], "19:30")
        self.assertEqual(e["ticket_url"], "https://indiego/1")
        self.assertEqual(e["first_seen"], "2026-11-20T00:00:00+09:00")
        self.assertEqual(len(e["merge_reasons"]), 1)
        self.assertIn("b", e["merge_reasons"][0])
        self.assertTrue(e["event_id"].startswith("ev_"))

    def test_no_shared_team_stays_apart(self):
        self.assertEqual(len(be.merge_candidates([cand("indiego", "1", ["a"]), cand("indistreet", "2", ["z"])])), 2)

    def test_other_day_or_venue_stays_apart(self):
        self.assertEqual(len(be.merge_candidates([cand("indiego", "1", ["a"]), cand("indistreet", "2", ["a"], date="2027-01-06")])), 2)
        self.assertEqual(len(be.merge_candidates([cand("indiego", "1", ["a"]), cand("indistreet", "2", ["a"], venue="Club FF")])), 2)

    def test_same_title_merges_without_lineup(self):
        events = be.merge_candidates([cand("moss", "m", [], title="송구영신도시 2026"), cand("visla", "v", ["a"], title="송구영신도시  2026")])
        self.assertEqual(len(events), 1)
        self.assertIn("제목", events[0]["merge_reasons"][0])

    def test_title_contained_in_post_merges(self):
        a = cand("indiego", "1", ["유영현"], title="Marshall Live from 월하정인")
        b = cand("instagram", "p", ["@judomenmil"], title="🌒 Marshall Live from 월하정인 🌒 모래내 극락 연말 시리즈")
        events = be.merge_candidates([a, b])
        self.assertEqual(len(events), 1)
        self.assertIn("제목 포함", events[0]["merge_reasons"][0])

    def test_team_name_in_post_merges(self):
        a = cand("kopis", "1", ["베니싱스"], title="내한공연")
        b = cand("instagram", "p", ["@x"], title="베니싱스 Live in Seoul 12월 12일")
        self.assertEqual(len(be.merge_candidates([a, b])), 1)

    def test_short_title_or_name_does_not_merge(self):
        a = cand("indiego", "1", ["슬"], title="공연")
        b = cand("indistreet", "2", ["z"], title="연말 공연 슬기로운 밤")
        self.assertEqual(len(be.merge_candidates([a, b])), 2)

    def test_unknown_venue_name_inside_address_merges(self):
        a = cand("moss", "1", ["easybusybreezy"], venue="베지스", venue_known=False)
        b = cand("moss", "2", ["easybusybreezy", "x"], venue="서대문구 홍연길 87, 1층 베지스", venue_known=False)
        events = be.merge_candidates([a, b])
        self.assertEqual(len(events), 1)
        self.assertIn("표기", events[0]["merge_reasons"][0])

    def test_known_venues_containing_each_other_stay_apart(self):
        a = cand("indiego", "1", ["a"], venue="롤링홀")
        b = cand("indistreet", "2", ["a"], venue="롤링홀 루프탑")
        self.assertEqual(len(be.merge_candidates([a, b])), 2)

    def test_chain_merges_three(self):
        events = be.merge_candidates([cand("indiego", "1", ["a"]), cand("indistreet", "2", ["a", "b"]), cand("instagram", "3", ["b"])])
        self.assertEqual(len(events), 1)
        self.assertEqual(len(events[0]["merge_reasons"]), 2)

    def test_any_party_member_makes_party(self):
        events = be.merge_candidates([cand("indiego", "1", ["a"]), cand("moss", "2", ["a"], kind="파티")])
        self.assertEqual(events[0]["kind"], "파티")


class StatsTest(unittest.TestCase):
    def test_numbers(self):
        cands = [cand("indiego", "1", ["a"], start_time="19:00", ticket_url="u"), cand("instagram", "2", ["a"]),
                 cand("kopis", "3", ["z"])]
        events = be.merge_candidates(cands)
        s = be.stats(cands, events)
        self.assertEqual(s["before_merge"], 3)
        self.assertEqual(s["after_merge"], 2)
        self.assertEqual(s["by_source"]["instagram"], {"candidates": 1, "events": 1, "only_here": 0})
        self.assertEqual(s["by_source"]["kopis"]["only_here"], 1)
        self.assertEqual(s["start_time_fill"], 0.5)
        self.assertEqual(s["ticket_url_fill"], 0.5)


class UpcomingTest(unittest.TestCase):
    def test_window_today_to_90_days(self):
        events = be.merge_candidates([cand("indiego", "1", ["a"], date="2026-12-29"), cand("indiego", "2", ["b"], date="2026-12-30"),
                                      cand("indiego", "3", ["c"], date="2027-03-30"), cand("indiego", "4", ["d"], date="2027-03-31")])
        up = be.upcoming(events, "2026-12-30", 90)
        self.assertEqual([e["date"] for e in up], ["2026-12-30", "2027-03-30"])


class SignalCoverageTest(unittest.TestCase):
    def test_share_of_recent_gig_signals_found_in_events(self):
        events = be.merge_candidates([cand("indiego", "1", ["a", "b"], date="2026-12-20")])
        signals = [{"team_key": "a", "branch": "공연", "signal_date": "2026-12-20"},
                   {"team_key": "q", "branch": "공연", "signal_date": "2026-12-21"},
                   {"team_key": "a", "branch": "발매", "signal_date": "2026-12-20"},
                   {"team_key": "a", "branch": "공연", "signal_date": "2025-01-01"}]
        cov = be.signal_coverage(signals, events, "2026-12-30", 90)
        self.assertEqual(cov, {"signals": 2, "found": 1, "share": 0.5})


class WriteOutputsTest(unittest.TestCase):
    def test_parquet_and_json_written(self):
        events = be.merge_candidates([cand("indiego", "1", ["a"], date="2027-01-05")])
        with tempfile.TemporaryDirectory() as d:
            pq, js = Path(d) / "events.parquet", Path(d) / "events_upcoming.json"
            be.write_outputs(events, {"after_merge": 1}, pq, js, "2026-12-30", 90)
            self.assertTrue(pq.exists() and pq.stat().st_size > 0)
            data = json.loads(js.read_text(encoding="utf-8"))
            self.assertEqual(data["as_of"], "2026-12-30")
            self.assertEqual(len(data["events"]), 1)
            self.assertEqual(data["stats"]["after_merge"], 1)
            import duckdb
            n = duckdb.connect().execute(f"SELECT count(*), max(len(lineup)) FROM '{pq}'").fetchone()
            self.assertEqual(n, (1, 1))


class InstaCaptionDatesTest(unittest.TestCase):
    def test_read_insta_rows_fills_blank_dates_from_state(self):
        cols = ["collected_at", "source", "outlet", "published_at", "title", "url", "artist_text", "pick_label",
                "artist_handle", "event_date", "venue_text"]
        with tempfile.TemporaryDirectory() as d:
            with open(Path(d) / "raw_press_2026-11-27_instagram.csv", "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, cols)
                w.writeheader()
                w.writerow({"url": "u1", "pick_label": "venue_lineup", "event_date": "", "artist_text": "a"})
                w.writerow({"url": "u2", "pick_label": "venue_lineup", "event_date": "", "artist_text": "b"})
            rows = be.read_insta_rows(Path(d), {"u1": {"event_date": "2026-12-05", "checked": "2026-12-30"}})
            self.assertEqual([r["event_date"] for r in rows], ["2026-12-05", ""])


class ReadRawTest(unittest.TestCase):
    def test_reads_gig_csv_and_event_jsonl(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "raw_kr_gig_2026-12-29_indiego.csv"
            with open(p, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, GIG_COLS)
                w.writeheader()
                w.writerow(gig())
            es.write_raw_events(Path(d) / "raw_kr_event_2026-12-30_moss.jsonl", [cand("moss", "m", [])])
            self.assertEqual(len(be.read_gig_rows(Path(d))), 1)
            self.assertEqual(len(es.read_raw_events(Path(d))), 1)


class PartyCandidatesTest(unittest.TestCase):
    def test_collector_match_kept_when_rematch_fails(self):
        raw = [{"source": "moss", "source_id": "m1", "date": "2027-01-09", "title": "AOSAKA", "venue_name": "KT&G상상마당 라이브홀",
                "venue_key": "KT&G 상상마당 홍대 라이브홀", "venue_known": True, "lineup": []}]
        c = be.party_candidates(raw, es.VenueMatcher({}))[0]
        self.assertEqual((c["venue_key"], c["venue_known"]), ("KT&G 상상마당 홍대 라이브홀", True))

    def test_rematch_wins(self):
        raw = [{"source": "moss", "source_id": "m1", "date": "2027-01-09", "title": "x", "venue_name": "언플러그드 라운지",
                "venue_key": "옛 이름", "venue_known": True, "lineup": []}]
        self.assertEqual(be.party_candidates(raw, MATCHER)[0]["venue_key"], "카페 언플러그드 홍대점")


class TicketLinksTest(unittest.TestCase):
    def test_kopis_candidate_gets_ticket_and_price_from_state(self):
        url = "https://kopis.or.kr/por/db/pblprfr/pblprfrView.do?menuId=MNU_00020&mt20Id=PF1"
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "state").mkdir()
            (Path(d) / "state" / "ticket_links.json").write_text(json.dumps(
                {url: {"ticket_url": "https://ticket.yes24.com/Perf/1", "price": "30,000원", "checked": "2026-12-30"}}))
            cands = be.gig_candidates([gig(source="kopis", source_id="PF1", gig_url=url)], MATCHER, key_of)
            got = be.with_ticket_links(cands, Path(d))
        self.assertEqual((got[0]["ticket_url"], got[0]["price"]), ("https://ticket.yes24.com/Perf/1", "30,000원"))
        self.assertIsNone(cands[0]["ticket_url"])

    def test_no_state_file_keeps_candidates(self):
        cands = be.gig_candidates([gig(source="kopis", gig_url="u")], MATCHER, key_of)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(be.with_ticket_links(cands, Path(d)), cands)


if __name__ == "__main__":
    unittest.main()


class BadTeamKeyTest(unittest.TestCase):
    """잘못 뽑힌 출연 팀 이름(제목 조각·날짜·소개 글·기관 이름)은 이벤트 표를 만들 때 걸러낸다 (teams.csv 원본은 그대로)."""

    def test_bad_keys(self):
        for key in ["박창근장르", "같은장르", "공연이벤트", "함안문화예술회관송년기획", "20260220gapintherulelbtkrew",
                    "12월5일토요일클럽나수브는oenn", "2026년12월20일일요일6시하윤", "28novembersessionat",
                    "dydgml0208navercom", "튀르키예출신으로현재베를린에서활동하는strawberry", "정새벽연말단독공연",
                    "이소라일곱번째", "체인리액션10주년기념"]:
            self.assertTrue(be.is_bad_team_key(key), key)

    def test_real_names_kept(self):
        for key in ["박창근", "윤석철트리오", "김창완밴드", "나상현씨밴드", "sunsetrollercoaster", "015b", "10cm",
                    "@some_account", "새소년", "2am", "4men"]:
            self.assertFalse(be.is_bad_team_key(key), key)

    def test_drop_bad_teams_counts_and_keeps_other_fields(self):
        cands = [{"title": "박창근 장르 연말 콘서트", "lineup": ["박창근", "박창근장르"]},
                 {"title": "클럽 밤", "lineup": ["a", "공연이벤트", "b"]}]
        cleaned, dropped = be.drop_bad_teams(cands)
        self.assertEqual([c["lineup"] for c in cleaned], [["박창근"], ["a", "b"]])
        self.assertEqual(cleaned[0]["title"], "박창근 장르 연말 콘서트")
        self.assertEqual(dropped, {"박창근장르": 1, "공연이벤트": 1})
        self.assertEqual(cands[0]["lineup"], ["박창근", "박창근장르"])  # 원래 후보는 바꾸지 않음
