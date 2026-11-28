"""국내 큰 페스티벌 연도별 라인업(config/festival_lineups.json) — 형식, 공연 원본 행, 페스티벌 화면 반영."""
import json
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import collect_festival_lineups as cfl  # noqa: E402
import festival_profiles as fp  # noqa: E402
import validate_csv as vc  # noqa: E402
from csv_schema import TABLES  # noqa: E402

CFG = json.loads((ROOT / "config" / "festival_lineups.json").read_text(encoding="utf-8"))
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")

MINI = {"festivals": {
    "gmf": {"label": "그랜드 민트 페스티벌", "venue_text": "올림픽공원 (서울특별시 송파구 올림픽로 424)", "editions": {
        "2024": {"source_url": "https://namu.wiki/w/x#2024년", "days": ["2024-10-26", "2024-10-27"], "official_total": 3,
                 "acts": [{"name": "에이", "day": "2024-10-26", "stage": "Mint Breeze Stage", "korean": True},
                          {"name": "비", "day": "2024-10-27", "stage": "", "korean": True},
                          {"name": "Foreign Act", "day": "2024-10-27", "stage": "", "korean": False}]}}}}}


class ConfigShapeTest(unittest.TestCase):
    def test_editions(self):
        self.assertGreaterEqual(len(CFG["festivals"]), 5)
        for fest, f in CFG["festivals"].items():
            self.assertTrue(f.get("label") and f.get("venue_text"), fest)
            for year, e in f["editions"].items():
                with self.subTest(festival=fest, year=year):
                    self.assertTrue(e["source_url"].startswith("https://"))
                    self.assertTrue(e["acts"])
                    for a in e["acts"]:
                        self.assertRegex(a["day"], ISO)
                        self.assertTrue(a["day"].startswith(year), a)
                        self.assertIsInstance(a["korean"], bool)
                        self.assertTrue(a["name"].strip())
                    names = [a["name"] for a in e["acts"]]
                    self.assertEqual(len(names), len(set(names)), "같은 회차에 같은 이름 두 번")
                    if e.get("official_total") is not None:
                        self.assertEqual(e["official_total"], len(e["acts"]))

    def test_foreign_acts_marked(self):
        """해외 팀은 korean=false (공연 원본·화면 팀 목록에서 빠짐)."""
        acts = {(f, a["name"]): a["korean"] for f, x in CFG["festivals"].items()
                for e in x["editions"].values() for a in e["acts"]}
        self.assertFalse(acts[("penta", "TURNSTILE")])
        self.assertFalse(acts[("burock", "Suede")])
        self.assertTrue(acts[("penta", "실리카겔")])


class RawRowsTest(unittest.TestCase):
    def test_rows_only_korean_and_valid(self):
        rows = cfl.rows_from_config(MINI, "2026-11-28T12:00:00+09:00")
        self.assertEqual([r["artist_text"] for r in rows], ["에이", "비"])
        self.assertEqual(rows[0]["source"], "festival")
        self.assertEqual(rows[0]["gig_date"], "2024-10-26")
        self.assertIn("그랜드 민트 페스티벌", rows[0]["title"])
        spec = TABLES["raw_kr_gig"]
        header = [f.name for f in spec["fields"]]
        self.assertEqual(vc.check_rows(rows, header, spec), [])

    def test_skip_already_collected(self):
        """같은 날 같은 팀이 이미 다른 원본(인디스트릿 등)에 있으면 다시 쓰지 않음 — 신호 두 번 방지."""
        rows = cfl.rows_from_config(MINI, "2026-11-28T12:00:00+09:00", skip={("2024-10-26", cfl.name_key("에이"))})
        self.assertEqual([r["artist_text"] for r in rows], ["비"])


class FestivalPageTest(unittest.TestCase):
    def test_lineup_festivals_on_page(self):
        apps = fp.collect_appearances([], [], lineups=MINI, key_of=lambda n: {"에이": "a", "비": "b"}.get(n, n))
        got = sorted((a.festival, a.team, a.day) for a in apps)
        self.assertEqual(got, [("gmf", "a", date(2024, 10, 26)), ("gmf", "b", date(2024, 10, 27))])

    def test_known_festivals_have_lineup_key(self):
        keys = {f.key: f.lineup for f in fp.FESTIVALS}
        for k in ("penta_main", "gmf", "bml"):
            self.assertIn(k, keys)
        self.assertEqual(keys["dmz"], "dmz")
        self.assertEqual(keys["burock_main"], "burock")


if __name__ == "__main__":
    unittest.main()


class CatalogTest(unittest.TestCase):
    """페스티벌라이프 목록(config/festival_catalog.json) → 화면 '날짜·장소만' 목록 + 라인업 페스티벌 연결."""

    CAT = {"festivals": {
        "그랜드민트페스티벌": {"name": "그랜드민트페스티벌", "editions": {
            "2022": {"dates": ["2022-10-22"], "venue": "올림픽공원", "posts": [{"title": "t", "kind": "최종 라인업", "url": "https://www.festivallife.kr/festival/?bmode=view&idx=1"}], "lineup_text": False}}},
        "잔다리페스티벌": {"name": "잔다리페스타", "editions": {
            "2024": {"dates": ["2024-10-03", "2024-10-04"], "venue": "홍대 일대", "posts": [{"title": "t2", "kind": "개최 일정", "url": "https://www.festivallife.kr/festival/?bmode=view&idx=2"}], "lineup_text": False}}}}}

    def test_catalog_entries(self):
        rows = {r["name"]: r for r in fp.catalog_entries(self.CAT)}
        self.assertEqual(rows["그랜드민트페스티벌"]["festival"], "gmf")        # 라인업 페스티벌과 연결
        self.assertEqual(rows["잔다리페스타"]["festival"], "zandari")            # 포스터로 라인업을 채운 페스티벌과 연결
        e = rows["잔다리페스타"]["editions"]["2024"]
        self.assertEqual(e, {"dates": ["2024-10-03", "2024-10-04"], "venue": "홍대 일대",
                             "url": "https://www.festivallife.kr/festival/?bmode=view&idx=2"})


class PosterEditionsTest(unittest.TestCase):
    """2026-11-28 공식 포스터(페스티벌라이프 글의 그림)를 읽어 채운 회차 — 국내 팀만, 근거 URL, 동명 위험 표시."""

    EXPECT = {("gmf", "2022"), ("burock", "2022"), ("penta", "2021"), ("letsrock", "2026"), ("letsrock", "2025"),
              ("soundplanet", "2026"), ("soundplanet", "2025"), ("gyeonggi_indie", "2026"), ("gyeonggi_indie", "2024"),
              ("zandari", "2025")}

    def test_poster_editions_present(self):
        for fest, year in self.EXPECT:
            with self.subTest(festival=fest, year=year):
                e = CFG["festivals"][fest]["editions"][year]
                self.assertIn("festivallife.kr", e["source_url"])
                self.assertGreaterEqual(sum(a["korean"] for a in e["acts"]), 5)

    def test_name_risk_flag_shape(self):
        for fest, f in CFG["festivals"].items():
            for year, e in f["editions"].items():
                for a in e["acts"]:
                    if "name_risk" in a:
                        self.assertIsInstance(a["name_risk"], str)
                        self.assertTrue(a["name_risk"].strip())

    def test_new_festivals_on_page(self):
        lineup_keys = {f.lineup for f in fp.FESTIVALS if f.lineup}
        for k in ("letsrock", "soundplanet", "gyeonggi_indie", "zandari"):
            self.assertIn(k, lineup_keys)


class UnlinkedTest(unittest.TestCase):
    """동명 위험이 커서 우리 팀 키에 붙이면 안 되는 이름(unlinked) — 공연 원본·페스티벌 화면 팀 목록에 안 넣음(공식 수엔 셈)."""

    CFG2 = {"festivals": {"gmf": {"label": "그랜드 민트 페스티벌", "venue_text": "올림픽공원 (서울)", "editions": {
        "2024": {"source_url": "https://www.festivallife.kr/festival/?bmode=view&idx=1", "days": ["2024-10-26"], "official_total": 2,
                 "acts": [{"name": "에이", "day": "2024-10-26", "stage": "", "korean": True},
                          {"name": "헌", "day": "2024-10-26", "stage": "", "korean": True, "unlinked": True,
                           "name_risk": "한 글자 이름 — 우리 데이터의 같은 이름 팀과 같은 사람인지 근거 없음"}]}}}}}

    def test_unlinked_not_written_or_shown(self):
        rows = cfl.rows_from_config(self.CFG2, "2026-11-28T12:00:00+09:00")
        self.assertEqual([r["artist_text"] for r in rows], ["에이"])
        apps = fp.collect_appearances([], [], lineups=self.CFG2, key_of=lambda n: n)
        self.assertEqual([a.team for a in apps], ["에이"])

    def test_repo_unlinked_have_reason(self):
        n = 0
        for f in CFG["festivals"].values():
            for e in f["editions"].values():
                for a in e["acts"]:
                    if a.get("unlinked"):
                        n += 1
                        self.assertTrue(a.get("name_risk"), a)
        self.assertGreater(n, 0)

    def test_hwanho_is_hwano(self):
        names = [a["name"] for a in CFG["festivals"]["gyeonggi_indie"]["editions"]["2023"]["acts"]]
        self.assertIn("화노", names)
        self.assertNotIn("Hwanho", names)


class IndieFestivalPostersTest(unittest.TestCase):
    """2026-11-28 '날짜·장소만' 목록에서 고른 인디·록 비중 큰 페스티벌 10곳 — 포스터를 읽어 라인업을 채움."""

    NEW = {"thebridge": "2026", "thesub": "2026", "gongpyeong": "2026", "jumf": "2026", "herorock": "2026",
           "blockparty": "2025", "tongyeong_fringe": "2025", "punklodge": "2025", "siot": "2023",
           "dongducheon_rock": "2022"}

    def test_editions_from_posters(self):
        for fest, year in self.NEW.items():
            with self.subTest(festival=fest):
                f = CFG["festivals"][fest]
                e = f["editions"][year]
                self.assertIn("festivallife.kr", e["source_url"])
                self.assertGreaterEqual(sum(a["korean"] for a in e["acts"]), 4)

    def test_registered_on_page(self):
        lineup_keys = {f.lineup for f in fp.FESTIVALS if f.lineup}
        for k in self.NEW:
            self.assertIn(k, lineup_keys)

    def test_catalog_rows_link(self):
        cat = json.loads((ROOT / "config" / "festival_catalog.json").read_text(encoding="utf-8"))
        linked = {r["festival"] for r in fp.catalog_entries(cat)}
        for k in self.NEW:
            self.assertIn(k, linked)

    def test_contest_finalists_not_main_stage(self):
        """동두천 락 첫날 '전국락밴드챔피언쉽 본선' 팀은 본무대가 아니라 rookie_stage."""
        acts = {a["name"]: a for a in CFG["festivals"]["dongducheon_rock"]["editions"]["2022"]["acts"]}
        self.assertTrue(acts["와우러밴드"].get("rookie_stage"))
        self.assertFalse(acts["로맨틱펀치"].get("rookie_stage"))


class RemainingEditionsTest(unittest.TestCase):
    """2026-11-28 남은 회차: 서울인디뮤직페스타(기사), 잔다리 다른 해(나무위키 포스터). 렛츠락 2024·사운드플래닛 2021~2024 는 열리지 않은 해."""

    def test_simf_from_articles(self):
        f = CFG["festivals"]["simf"]
        for year, n in (("2025", 14), ("2026", 15)):   # 2026 은 14팀 중 합동 표기 1팀을 둘로 나눔
            e = f["editions"][year]
            self.assertEqual(len(e["acts"]), n)
            self.assertNotIn("festivallife", e["source_url"])
        self.assertIn("simf", {x.lineup for x in fp.FESTIVALS if x.lineup})

    def test_zandari_years(self):
        eds = CFG["festivals"]["zandari"]["editions"]
        for year in ("2022", "2023", "2024", "2025", "2026"):
            self.assertIn(year, eds)
            self.assertGreaterEqual(sum(a["korean"] for a in eds[year]["acts"]), 10)
        names = {a["name"] for a in eds["2024"]["acts"]}
        self.assertIn("팻햄스터", names)            # 합동 표기 '팻햄스터 & 캉뉴'는 팀별로 나눔
        self.assertNotIn("팻햄스터 & 캉뉴", names)

    def test_years_not_held_recorded(self):
        self.assertIn("취소", CFG["festivals"]["letsrock"]["no_edition"]["2024"])
        for y in ("2021", "2022", "2023", "2024"):
            self.assertIn("첫 회", CFG["festivals"]["soundplanet"]["no_edition"][y])
            self.assertNotIn(y, CFG["festivals"]["soundplanet"]["editions"])


class IndieFestivalPosters3Test(unittest.TestCase):
    """2026-11-29 '날짜·장소만' 목록 2025~2026 회차 포스터 15곳 + 다가오는 페스티벌(90일 안: 카운트다운 판타지·히어로 락 인천)."""

    NEW = {"countdown": "2026", "herorock_incheon": "2026", "loudbridge": "2026", "sejong_bohemian": "2026",
           "musicflow": "2026", "peak": "2026", "gratefulcamp": "2026", "younghee": "2026", "sejong_stage": "2026",
           "lovechips": "2025", "openportsound": "2025", "kma_fest": "2025", "sangsang": "2025", "sangsang_busan": "2025",
           "soundberry": "2026"}

    def test_editions(self):
        for fest, year in self.NEW.items():
            with self.subTest(festival=fest):
                e = CFG["festivals"][fest]["editions"][year]
                self.assertIn("festivallife.kr", e["source_url"])
                self.assertGreaterEqual(sum(a["korean"] for a in e["acts"]), 4)

    def test_registered_and_catalog_linked(self):
        lineup_keys = {f.lineup for f in fp.FESTIVALS if f.lineup}
        cat = json.loads((ROOT / "config" / "festival_catalog.json").read_text(encoding="utf-8"))
        linked = {r["festival"] for r in fp.catalog_entries(cat)}
        for k in self.NEW:
            self.assertIn(k, lineup_keys)
            self.assertIn(k, linked)

    def test_catalog_match_specific_first(self):
        rows = {r["name"]: r["festival"] for r in fp.catalog_entries(json.loads(
            (ROOT / "config" / "festival_catalog.json").read_text(encoding="utf-8")))}
        self.assertEqual(rows["히어로 락 페스티벌 인천"], "herorock_incheon")
        self.assertEqual(rows["히어로 락 페스티벌"], "herorock")
        self.assertEqual(rows["세종 보헤미안 스테이지"], "sejong_stage")
        self.assertEqual(rows["세종보헤미안뮤직페스티벌"], "sejong_bohemian")
        self.assertEqual(rows["KT&G 상상실현 페스티벌"], "sangsang")
        self.assertEqual(rows["상상실현 페스티벌"], "sangsang_busan")

    def test_band_name_with_space_kept(self):
        """'단편선 순간들'은 한 팀 — 공평사운즈 2026 에서 두 팀으로 잘못 나눈 것을 고침."""
        names = [a["name"] for a in CFG["festivals"]["gongpyeong"]["editions"]["2026"]["acts"]]
        self.assertIn("단편선 순간들", names)
        self.assertNotIn("순간들", names)


class EditionMetaTest(unittest.TestCase):
    """페스티벌 페이지 회차표의 날짜·장소·근거 글 — 라인업 표의 회차마다."""

    def test_meta(self):
        meta = fp.edition_meta(MINI)
        self.assertEqual(meta[("gmf", "2024")], {"days": ["2024-10-26", "2024-10-27"], "venue": "올림픽공원 (서울특별시 송파구 올림픽로 424)",
                                                 "source_url": "https://namu.wiki/w/x#2024년"})


class NewcomerPathTest(unittest.TestCase):
    """페스티벌 질문 '여기 선 신인이 어디까지 갔나' — 여기서 첫 페스티벌을 연 팀 중 그 뒤 큰 페스티벌에 선 팀."""

    def test_paths(self):
        A = fp.Appearance
        apps = [A("zandari", "a", date(2023, 10, 5), "lineup"), A("penta_main", "a", date(2024, 8, 2), "lineup"),
                A("zandari", "b", date(2023, 10, 5), "lineup"),
                A("gmf", "c", date(2022, 10, 22), "lineup"), A("zandari", "c", date(2023, 10, 5), "lineup"),
                A("zandari", "d", date(2026, 9, 4), "lineup"), A("gmf", "d", date(2027, 10, 1), "lineup")]
        apps.append(A("zandari", "old", date(2023, 10, 5), "lineup"))
        apps.append(A("penta_main", "old", date(2024, 8, 2), "lineup"))
        got = fp.newcomer_paths(apps, as_of=date(2026, 11, 29), names={"a": "에이"},
                                debut={"old": date(2005, 1, 1), "a": date(2022, 1, 1)})
        z = got["zandari"]
        self.assertEqual(z["first_here"], 3)            # a·b·d (c 는 그민페가 먼저, old 는 첫 발매 5년 넘은 기성 팀)
        self.assertEqual(z["later_big"], 1)             # a → 펜타 (d 의 그민페는 기준일 뒤)
        self.assertEqual(z["examples"], [{"team_key": "a", "name": "에이", "festival": "penta_main", "date": "2024-08-02"}])
        self.assertNotIn("penta_main", got)              # 큰 페스티벌 자신은 '큰 페스티벌로 간 수'를 세지 않음


class LineupNameFallbackTest(unittest.TestCase):
    """팀 표에 없는(라인업에만 있는) 팀은 화면에 팀 키(소문자) 대신 라인업에 적힌 이름."""

    def test_names_from_lineups(self):
        names = fp.lineup_names(MINI, key_of=lambda n: {"에이": "a", "비": "b"}.get(n, n))
        self.assertEqual(names["a"], "에이")
        self.assertNotIn("foreignact", names)            # 해외 팀은 안 씀
