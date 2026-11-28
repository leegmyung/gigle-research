import csv
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import collect_kopis as ck  # noqa: E402
from validate_csv import validate_file  # noqa: E402


def detail(**kw):
    base = {"mt20id": "PF1", "prfnm": "", "prfcast": "", "prfcrew": "", "fcltynm": "롤링홀 (롤링홀)",
            "mt10id": "FC1", "prfpdfrom": "2026-11-28", "prfpdto": "2026-11-28", "dtguidance": "토요일(19:00)",
            "area": "서울특별시", "festival": "N", "pcseguidance": "", "entrpsnmP": "", "genrenm": "대중음악"}
    base.update(kw)
    return base


class SplitCastTest(unittest.TestCase):
    def test_commas_and_trailing_deung(self):
        self.assertEqual(ck.split_cast("박현준, 신윤철, 장재원 등"), ["박현준", "신윤철", "장재원"])

    def test_oe_with_count(self):
        self.assertEqual(ck.split_cast("홍길동 외 3명"), ["홍길동"])
        self.assertEqual(ck.split_cast("A, B 외 다수"), ["A", "B"])
        self.assertEqual(ck.split_cast("잔나비 외"), ["잔나비"])

    def test_empty_and_blank(self):
        self.assertEqual(ck.split_cast(""), [])
        self.assertEqual(ck.split_cast("  "), [])
        self.assertEqual(ck.split_cast("미정"), [])

    def test_role_paren_dropped_but_alias_paren_kept(self):
        self.assertEqual(ck.split_cast("홍길동(보컬), 김철수(기타)"), ["홍길동", "김철수"])
        self.assertEqual(ck.split_cast("검정치마(The Black Skirts)"), ["검정치마(The Black Skirts)"])

    def test_comma_inside_parens_not_split(self):
        self.assertEqual(ck.split_cast("밴드A(김, 이), 밴드B"), ["밴드A(김, 이)", "밴드B"])

    def test_other_separators(self):
        self.assertEqual(ck.split_cast("A、B\nC，D"), ["A", "B", "C", "D"])

    def test_name_with_ampersand_kept(self):
        self.assertEqual(ck.split_cast("김병렬 & Friends"), ["김병렬 & Friends"])

    def test_deung_word_inside_name_kept(self):
        self.assertEqual(ck.split_cast("등대지기"), ["등대지기"])


class TitleNamesTest(unittest.TestCase):
    def test_solo_concert(self):
        self.assertEqual(ck.title_names("신인류 단독 콘서트, 지켜야 할 것들이 많아서"), ["신인류"])

    def test_solo_in_later_segment(self):
        self.assertEqual(ck.title_names("먼데이 프로젝트 IN 라이브 클럽, roon 단독 콘서트"), ["roon"])

    def test_solo_strips_season_words_before_dandok(self):
        self.assertEqual(ck.title_names("박소은 연말 단독 공연, 일기: 이런 게 나의 매일이기를"), ["박소은"])
        self.assertEqual(ck.title_names("잭킹콩 새해 단독 콘서트, JKC NEW YEAR: UNISON"), ["잭킹콩"])
        self.assertEqual(ck.title_names("다양성 크리스마스 단독 공연"), ["다양성"])
        self.assertEqual(ck.title_names("사기소멀 첫 번째 단독 공연: UNMUTE [부산]"), ["사기소멀"])
        self.assertEqual(ck.title_names("Tuesday Beach Club EP 발매 기념 단독 콘서트: Color"), ["Tuesday Beach Club"])

    def test_no_solo(self):
        self.assertEqual(ck.title_names("AZITO PLAY: 오피스 룩"), [])

    def test_skips_generic_words(self):
        self.assertEqual(ck.title_names("첫 단독 공연"), [])


class PerformersTest(unittest.TestCase):
    def test_keeps_cast_in_title_or_known_drops_members(self):
        d = detail(prfnm="임정희 X 김보경 합동 콘서트: 우리의 BGM", prfcast="임정희, 김보경, 세션맨")
        got = ck.performers(d, known=lambda name: False)
        self.assertEqual([n for n, _ in got], ["임정희", "김보경"])
        self.assertEqual({b for _, b in got}, {"cast_in_title"})

    def test_known_team_kept_even_if_not_in_title(self):
        d = detail(prfnm="WITH STAGE 시즌6", prfcast="김창완, 무명씨")
        got = ck.performers(d, known=lambda name: name == "김창완")
        self.assertEqual(got, [("김창완", "cast_known")])

    def test_long_cast_known_only_at_festivals(self):
        cast = "이정식, 이주미, 배가영, 최세열, 이길종, 정지현, 박혜지 등"
        d = detail(prfnm="아츠홀릭 판 Stage, 이정식 재즈 퀄텟 with 이주미", prfcast=cast)
        got = ck.performers(d, known=lambda name: True)
        self.assertEqual([n for n, _ in got], ["이정식", "이주미"])
        self.assertEqual({b for _, b in got}, {"cast_in_title"})
        fest = detail(prfnm="파주포크페스티벌", prfcast="김창완, 남궁옥분, 이지연, 주범진, 김지신 등")
        self.assertEqual(len(ck.performers(fest, known=lambda name: name in {"김창완", "이지연"})), 2)
        fest_flag = detail(prfnm="여름 음악회", festival="Y", prfcast="A1, B1, C1, D1")
        self.assertEqual([n for n, _ in ck.performers(fest_flag, known=lambda name: name == "A1")], ["A1"])

    def test_title_solo_added_without_duplicates(self):
        d = detail(prfnm="신인류 단독 콘서트, 밤", prfcast="신온유, 문정환, 하형언")
        self.assertEqual(ck.performers(d, known=lambda name: False), [("신인류", "title_solo")])
        d2 = detail(prfnm="신인류 단독 콘서트", prfcast="신인류")
        self.assertEqual(ck.performers(d2, known=lambda name: False), [("신인류", "cast_in_title")])

    def test_title_pairs_used_when_cast_empty(self):
        d = detail(prfnm="친구가 되자 VOL.7: 전기뱀장어 X 팔칠댄스", prfcast="")
        self.assertEqual(ck.performers(d, known=lambda name: False),
                         [("전기뱀장어", "title_pair"), ("팔칠댄스", "title_pair")])

    def test_title_names_skip_own_venue_and_duplicates(self):
        d = detail(prfnm="가리온 x 롤링홀: 모두의 마이크", prfcast="가리온", fcltynm="롤링홀 (롤링홀)")
        self.assertEqual(ck.performers(d, known=lambda name: False), [("가리온", "cast_in_title")])

    def test_short_name_needs_word_match_in_title(self):
        d = detail(prfnm="이소라의 프러포즈", prfcast="이소")
        self.assertEqual(ck.performers(d, known=lambda name: False), [])


class FlagsTest(unittest.TestCase):
    def test_empty_cast_flagged(self):
        self.assertIn("출연진 없음", ck.big_flags(detail(prfnm="AZITO PLAY"), seats=None))

    def test_trot_popera_musical_tour_flags(self):
        self.assertIn("트로트", ck.big_flags(detail(prfnm="미스터트롯3 전국투어", prfcast="A"), seats=None))
        self.assertIn("팝페라", ck.big_flags(detail(prfnm="팝페라콘서트", prfcast="A"), seats=None))
        self.assertIn("뮤지컬", ck.big_flags(detail(prfnm="뮤지컬 갈라 콘서트", prfcast="A"), seats=None))
        self.assertIn("투어·팬미팅", ck.big_flags(detail(prfnm="WayV CONCERT TOUR", prfcast="A"), seats=None))

    def test_big_venue_flag(self):
        self.assertIn("대형 공연장", ck.big_flags(detail(prfcast="A"), seats=5000))
        self.assertEqual(ck.big_flags(detail(prfcast="A", prfnm="소규모 라이브"), seats=60), [])


class RowsTest(unittest.TestCase):
    def test_rows_from_detail(self):
        d = detail(prfnm="신인류 단독 콘서트", prfcast="신온유", dtguidance="토요일(18:00)")
        rows = ck.rows_from_detail(d, [("신인류", "title_solo")], "2026-11-28T10:00:00+09:00")
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r["source"], "kopis")
        self.assertEqual(r["collector"], "script")
        self.assertEqual(r["source_id"], "PF1")
        self.assertEqual(r["gig_date"], "2026-11-28")
        self.assertEqual(r["gig_time"], "18:00")
        self.assertEqual(r["venue_text"], "롤링홀")
        self.assertEqual(r["artist_text"], "신인류")
        self.assertEqual(r["lineup_size"], "1")
        self.assertIn("mt20Id=PF1", r["gig_url"])

    def test_many_times_leave_time_empty(self):
        d = detail(dtguidance="토요일(18:00), 일요일(16:00)")
        self.assertEqual(ck.rows_from_detail(d, [("A", "cast_known")], "x")[0]["gig_time"], "")

    def test_written_csv_passes_validation(self):
        d = detail(prfnm="A 단독 공연", prfcast="A")
        rows = ck.rows_from_detail(d, [("A", "cast_in_title")], "2026-11-28T10:00:00+09:00")
        with tempfile.TemporaryDirectory() as tmp:
            path = ck.write_csv(rows, Path(tmp), "2026-11-28")
            self.assertEqual(path.name, "raw_kr_gig_2026-11-28_kopis.csv")
            errors = [i for i in validate_file(path) if i.level == "error"]
            self.assertEqual(errors, [])
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(len(list(csv.DictReader(fh))), 1)


class GigScaleTest(unittest.TestCase):
    def test_scale_from_flags_and_seats(self):
        self.assertEqual(ck.gig_scale(["투어·팬미팅"], 120), "big")
        self.assertEqual(ck.gig_scale(["대형 공연장"], 5000), "big")
        self.assertEqual(ck.gig_scale([], 120), "small")
        self.assertEqual(ck.gig_scale(["출연진 없음", "페스티벌"], 300), "small")
        self.assertEqual(ck.gig_scale([], 800), "")
        self.assertEqual(ck.gig_scale([], None), "")

    def test_schema_has_optional_gig_scale(self):
        from csv_schema import TABLES
        f = {x.name: x for x in TABLES["raw_kr_gig"]["fields"]}["gig_scale"]
        self.assertFalse(f.required)
        self.assertEqual(set(f.choices), {"big", "small"})

    def test_row_carries_scale_and_validates(self):
        d = detail(prfnm="A 단독 공연", prfcast="A")
        rows = ck.rows_from_detail(d, [("A", "cast_in_title")], "2026-11-29T10:00:00+09:00", scale="big")
        self.assertEqual(rows[0]["gig_scale"], "big")
        with tempfile.TemporaryDirectory() as tmp:
            path = ck.write_csv(rows, Path(tmp), "2026-11-29")
            self.assertEqual([i for i in validate_file(path) if i.level == "error"], [])

    def test_old_file_without_column_still_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "raw_kr_gig_2026-11-29_x.csv"
            p.write_text("collected_at,source,collector,gig_date,artist_text,gig_url\n"
                         "2026-11-29T10:00:00+09:00,kopis,script,2026-11-29,A,https://kopis.or.kr/x\n", encoding="utf-8")
            self.assertEqual([i for i in validate_file(p) if i.level == "error"], [])


class RebuildTest(unittest.TestCase):
    def test_rebuild_moves_old_kopis_files_and_writes_one(self):
        d = detail(prfnm="A 단독 공연", prfcast="A")
        rows = ck.rows_from_detail(d, [("A", "cast_in_title")], "t")
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            old = ck.write_csv(rows, raw, "2026-11-28")
            (raw / "raw_kr_gig_2026-11-28_indiego.csv").write_text("x", encoding="utf-8")
            new = ck.rebuild_file(rows, raw, "2026-11-29")
            self.assertTrue(new.exists())
            self.assertFalse(old.exists())
            self.assertTrue((raw / "_replaced" / old.name).exists())
            self.assertTrue((raw / "raw_kr_gig_2026-11-28_indiego.csv").exists())
            self.assertEqual(sorted(p.name for p in raw.glob("raw_kr_gig_*_kopis*.csv")), [new.name])


class VenueTextTest(unittest.TestCase):
    def test_drops_hall_paren(self):
        self.assertEqual(ck.venue_text("문래재즈IN (문래재즈IN)"), "문래재즈IN")
        self.assertEqual(ck.venue_text("아지토 라이브 홀 (라이브 홀 )"), "아지토 라이브 홀")
        self.assertEqual(ck.venue_text("프리즘홀 (프리즘플러스) (프리즘홀 (프리즘플러스) )"), "프리즘홀 (프리즘플러스)")
        self.assertEqual(ck.venue_text("롤링홀"), "롤링홀")


class RefreshRuleTest(unittest.TestCase):
    def test_needs_detail(self):
        today = date(2026, 11, 28)
        self.assertTrue(ck.needs_detail(None, today))
        old_future = {"prfpdto": "2026-12-20", "fetched": "2026-11-10"}
        self.assertTrue(ck.needs_detail(old_future, today))
        fresh_future = {"prfpdto": "2026-12-20", "fetched": "2026-11-26"}
        self.assertFalse(ck.needs_detail(fresh_future, today))
        past = {"prfpdto": "2026-10-01", "fetched": "2026-10-02"}
        self.assertFalse(ck.needs_detail(past, today))

    def test_daily_range(self):
        self.assertEqual(ck.daily_range(date(2026, 11, 28)), (date(2026, 11, 21), date(2027, 1, 27)))

    def test_backfill_range(self):
        a, b = ck.backfill_range(date(2026, 11, 28))
        self.assertEqual(b, date(2026, 11, 28))
        self.assertEqual((b - a).days, 730)


class FakeClient:
    """첫 기간은 1건 돌려주고, 두 번째 기간에서 네트워크 오류."""

    def __init__(self):
        self.calls = 0

    def get(self, path, **params):
        import xml.etree.ElementTree as ET
        self.calls += 1
        if params.get("stdate") != "20260101":
            raise ck.ka.KopisError("pblprfr: 읽기 실패 (URLError)")
        return ET.fromstring("<dbs><db><mt20id>PF9</mt20id><prfnm>A</prfnm><prfpdfrom>2026.01.02</prfpdfrom>"
                             "<prfpdto>2026.01.02</prfpdto><area>부산광역시</area></db></dbs>")


class ListRangeTest(unittest.TestCase):
    def test_keeps_windows_before_failure_and_saves(self):
        cache, saved, report = {}, [], []
        items = ck.list_range(FakeClient(), date(2026, 1, 1), date(2026, 3, 1), report,
                              cache=cache, save=lambda c: saved.append(len(c)))
        self.assertEqual(list(items), ["PF9"])
        self.assertEqual(cache["PF9"]["area"], "부산광역시")
        self.assertTrue(saved)
        self.assertTrue(any("멈춤" in line for line in report))


class ExistingKeysTest(unittest.TestCase):
    def test_only_new_rows(self):
        d = detail(prfnm="A 단독 공연", prfcast="A")
        rows = ck.rows_from_detail(d, [("A", "cast_in_title")], "t")
        with tempfile.TemporaryDirectory() as tmp:
            ck.write_csv(rows, Path(tmp), "2026-11-27")
            seen = ck.existing_keys(Path(tmp))
            self.assertEqual(ck.only_new(rows, seen), [])


if __name__ == "__main__":
    unittest.main()


class VenueNameLinkTest(unittest.TestCase):
    """공연장 칸 = 우리 목록 이름(kopis_venue_link 짝) · 짝이 없으면 [지역]을 앞으로 옮긴 KOPIS 이름 · 규모는 홀 객석으로."""

    FAC = {"FC9": {"mt10id": "FC9", "fcltynm": "아트센터 인천", "seatscale": 2069, "mt13cnt": 2, "adres": "인천광역시 연수구",
                   "halls": [{"name": "콘서트홀", "id": "FC9-01", "seats": 1727},
                             {"name": "다목적홀", "id": "FC9-02", "seats": 342}]},
           "FC7": {"mt10id": "FC7", "fcltynm": "KBS홀 [부산]", "seatscale": 1500, "mt13cnt": 1, "adres": "부산광역시",
                   "halls": [{"name": "KBS홀 [부산]", "id": "FC7-01", "seats": 1500}]}}

    def rows(self, d, names):
        cache = {d["mt20id"]: {**d, "fetched": "2026-11-29"}}
        return ck.build_rows([d["mt20id"]], cache, self.FAC, lambda n: False, "t", [], venue_names=names)

    def test_mapped_hall_uses_master_name_and_hall_seats(self):
        d = detail(mt20id="P1", mt10id="FC9", fcltynm="아트센터 인천 (다목적홀)", prfnm="해서웨이 단독 공연", prfcast="해서웨이")
        r = self.rows(d, {"FC9-02": "아트센터 인천 다목적홀"})[0]
        self.assertEqual(r["venue_text"], "아트센터 인천 다목적홀")
        self.assertEqual(r["gig_scale"], "")            # 342석: 대형 아님 (시설 전체 2,069석으로 보면 대형으로 잘못 표시)

    def test_unmapped_moves_region_tag_to_front(self):
        d = detail(mt20id="P2", mt10id="FC7", fcltynm="KBS홀 [부산] (KBS홀 [부산])", prfnm="해서웨이 단독 공연", prfcast="해서웨이")
        self.assertEqual(self.rows(d, {})[0]["venue_text"], "부산 KBS홀")
