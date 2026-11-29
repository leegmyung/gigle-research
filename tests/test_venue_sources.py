"""공연장별 공연 기록 출처 표 + 인스타 라인업 공지가 빠지는 경로 (scripts/venue_sources.py, 2026-11-29).

사용자 피드백 'KOPIS에 너무 의존하지 마, 우리가 수집한 인스타에도 공연장 데이터 많잖아' — 공연장마다 어느 출처에서
공연 기록이 오는지, 인스타 공지가 어디서 빠지는지(계정↔공연장 연결 없음·날짜 못 읽음·팀 이름 연결 실패)를 숫자로 본다.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import venue_sources as vs  # noqa: E402


def sig(team, source, venue, d="2026-10-01", role="discovery"):
    return {"team_key": team, "branch": "공연", "source": source, "venue": venue, "signal_date": d, "role": role}


class SourceTableTest(unittest.TestCase):
    def test_counts_nights_per_source(self):
        rows = [sig("a", "indistreet", "롤링홀"), sig("b", "indistreet", "롤링홀"),          # 같은 날 두 팀 = 1밤
                sig("a", "instagram", "롤링홀", "2026-10-02"), sig("c", "kopis", "롤링홀", "2026-10-03"),
                sig("a", "kopis", "KSPO DOME", "2026-10-05"), {**sig("x", "melon", "-"), "branch": "발매"}]
        table = vs.source_table(rows)
        self.assertEqual(table["롤링홀"], {"indistreet": 1, "instagram": 1, "kopis": 1})
        self.assertEqual(table["KSPO DOME"], {"kopis": 1})
        self.assertNotIn("-", table)

    def test_unresolved_handles_and_blanks_are_separate(self):
        rows = [sig("a", "instagram", "@some_crew"), sig("b", "indiego", "공연장 미정"), sig("c", "indiego", "")]
        table = vs.source_table(rows)
        self.assertEqual(table, {})
        self.assertEqual(vs.unresolved_counts(rows), {"instagram": 1})

    def test_source_mix_summary(self):
        table = {"A": {"kopis": 3}, "B": {"kopis": 1, "instagram": 2}, "C": {"indistreet": 5}}
        mix = vs.source_mix(table)
        self.assertEqual(mix["only_kopis"], 1)
        self.assertEqual(mix["with_instagram"], 1)
        self.assertEqual(mix["venues"], 3)
        self.assertEqual(mix["by_source"]["kopis"], 2)


class InstaLossTest(unittest.TestCase):
    MASTER_HANDLES = frozenset({"rollinghall"})

    def _row(self, outlet, url, handle="@band", event="", venue_text=""):
        return {"outlet": outlet, "url": url, "artist_handle": handle, "pick_label": "venue_lineup",
                "event_date": event, "venue_text": venue_text}

    def test_post_level_paths(self):
        rows = [self._row("@rollinghall", "p1", event="2026-12-01"),
                self._row("@unlinked_club", "p2"),                                   # 공연장 계정인데 마스터에 없음
                self._row("@crew", "p3", venue_text="@rollinghall"),
                self._row("@crew", "p4"),                                            # 공연장 모름
                {**self._row("@mag", "p5"), "pick_label": ""}]
        roles = {"rollinghall": "venue_showcase", "unlinked_club": "venue_showcase", "crew": "promoter_showcase"}
        loss = vs.insta_loss(rows, self.MASTER_HANDLES, roles)
        self.assertEqual(loss["posts"], 4)
        self.assertEqual(loss["venue_linked"], 1)
        self.assertEqual(loss["venue_account_unlinked"], 1)
        self.assertEqual(loss["other_with_venue_tag"], 1)
        self.assertEqual(loss["other_no_venue"], 1)
        self.assertEqual(loss["with_event_date"], 1)

    def test_team_link_failure_share(self):
        rows = [sig("a", "instagram", "롤링홀"), sig("a", "indistreet", "롤링홀"), sig("h1", "instagram", "롤링홀"),
                sig("h1", "instagram", "롤링홀", "2026-10-09"), sig("h2", "instagram", "@crew")]
        got = vs.insta_only_teams(rows)
        self.assertEqual(got["rows"], 4)
        self.assertEqual(got["only_insta_rows"], 3)
        self.assertEqual(got["only_insta_teams"], 2)


class ZeroGigTest(unittest.TestCase):
    def test_venues_with_account_but_no_nights(self):
        master = [{"name": "롤링홀", "instagram": "rollinghall", "city": "서울"},
                  {"name": "조용한 곳", "instagram": "@quiet", "city": "대구"},
                  {"name": "계정 없음", "city": "서울"}]
        profiles = {"롤링홀": {"nights": "120"}}
        collected = {"rollinghall"}
        out = vs.zero_gig_venues(master, profiles, collected)
        self.assertEqual([(r["name"], r["collected"]) for r in out], [("조용한 곳", False)])

    def test_reason_for_zero(self):
        master = [{"name": "새 곳", "instagram": "new_one"}, {"name": "빈 곳", "instagram": "empty"},
                  {"name": "태그 없음", "instagram": "notag"}]
        out = vs.zero_gig_venues(master, {}, {"new_one", "empty", "notag"},
                                 last_checked={"empty": "2026-11-26", "notag": "2026-11-28"}, unparsed={"notag": 5})
        reasons = {r["name"]: r["reason"] for r in out}
        self.assertEqual(reasons["새 곳"], "아직 한 번도 안 봄")
        self.assertEqual(reasons["빈 곳"], "봤지만 읽은 글 없음")
        self.assertEqual(reasons["태그 없음"], "글에 팀 태그 없음 5개")


class ExpectedAfterTest(unittest.TestCase):
    def test_maps_handles_and_counts_upcoming(self):
        raw = [{"outlet": "@rollinghall", "venue_text": "", "event_date": "2026-12-05", "published_at": "2026-11-20",
                "pick_label": "venue_lineup", "url": "p1"},
               {"outlet": "@crew", "venue_text": "@ff", "event_date": "", "published_at": "2026-11-20",
                "pick_label": "venue_lineup", "url": "p2"},
               {"outlet": "@crew", "venue_text": "", "event_date": "2026-12-01", "published_at": "2026-11-20",
                "pick_label": "venue_lineup", "url": "p3"}]
        got = vs.expected_after(raw, {"rollinghall": "롤링홀", "ff": "Club FF"}, "2026-11-29")
        self.assertEqual(got["venues"], 2)
        self.assertEqual(got["rows_with_venue"], 2)
        self.assertEqual(got["upcoming_rows"], 1)
        self.assertEqual(got["upcoming_venues"], 1)


class UnlinkedAccountsTest(unittest.TestCase):
    def test_split_suspected_non_venues(self):
        accounts = [{"handle": "chess154", "name": "Chess154(체스154)", "role": "venue_showcase"},
                    {"handle": "poclanos", "name": "포크라노스 I poclanos", "role": "venue_showcase"},
                    {"handle": "pentaportrf", "name": "Incheon Pentaport Rock Festival", "role": "venue_showcase"},
                    {"handle": "rollinghall", "name": "롤링홀", "role": "venue_showcase"},
                    {"handle": "crew", "name": "crew", "role": "promoter_showcase"}]
        out = vs.unlinked_venue_accounts(accounts, frozenset({"rollinghall"}))
        # 이름에 단서가 없으면(포크라노스 = 배급사) '공연장일 수도'로 남는다 — 사람이 보는 목록
        self.assertEqual([a["handle"] for a in out["maybe_venue"]], ["chess154", "poclanos"])
        self.assertEqual({a["handle"] for a in out["not_venue"]}, {"pentaportrf"})


class RenderTest(unittest.TestCase):
    def test_render_has_sections_and_no_local_paths(self):
        md = vs.render({"as_of": "2026-11-29", "mix": vs.source_mix({"A": {"kopis": 1}}), "top": [("A", {"kopis": 1})],
                        "unresolved": {"instagram": 3}, "loss": {"posts": 1}, "team": {"rows": 1, "only_insta_rows": 0,
                                                                                         "only_insta_teams": 0},
                        "zero": [], "unlinked": {"maybe_venue": [], "not_venue": []}, "backfill": {}})
        for h in ("출처 표", "빠지는 경로", "공연 0건"):
            self.assertIn(h, md)
        self.assertNotIn("/Users/", md)


if __name__ == "__main__":
    unittest.main()
