"""KOPIS 공연시설 → 우리 공연장 목록(venues_kr) 짝짓기·추가 (scripts/kopis_venue_link.py)."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kopis_venue_link as kl  # noqa: E402

TIERS = [{"tier": "S", "max": 150}, {"tier": "M", "max": 400}, {"tier": "L", "max": 1000}, {"tier": "XL", "max": None}]


def fac(**kw):
    base = {"mt10id": "FC1", "fcltynm": "롤링홀", "seatscale": 200, "mt13cnt": 1,
            "adres": "서울특별시 마포구 어울마당로 35 (서교동)", "la": 37.5501, "lo": 126.9220,
            "fcltychartr": "민간(대학로 외)", "halls": [{"name": "롤링홀", "id": "FC1-01", "seats": 200}]}
    base.update(kw)
    return base


OLYMPIC = fac(mt10id="FC9", fcltynm="올림픽공원", seatscale=30000, mt13cnt=3, adres="서울특별시 송파구 올림픽로 424",
              la=37.5207, lo=127.1215,
              halls=[{"name": "올림픽홀", "id": "FC9-01", "seats": 2452},
                     {"name": "KSPO DOME(체조경기장)", "id": "FC9-02", "seats": 15000},
                     {"name": "티켓링크 라이브 아레나 (핸드볼경기장)", "id": "FC9-03", "seats": 5003}])


def entry(**kw):
    base = {"name": "롤링홀", "aliases": [], "our_names": [], "province": "서울", "city": "서울", "district": "마포구",
            "address": "서울 마포구 어울마당로 35", "lat": 37.5502, "lon": 126.9221, "capacity": None,
            "status": "open", "checked": "2026-11-27", "sources": [{"url": "https://x.example", "note": "x"}],
            "our_venue": "롤링홀"}
    base.update(kw)
    return base


class NameTest(unittest.TestCase):
    def test_split_facility_and_hall(self):
        self.assertEqual(kl.split_hall("올림픽공원 (올림픽홀)"), ("올림픽공원", "올림픽홀"))
        self.assertEqual(kl.split_hall("롤링홀 (롤링홀)"), ("롤링홀", "롤링홀"))
        self.assertEqual(kl.split_hall("올림픽공원 (티켓링크 라이브 아레나 (핸드볼경기장))"),
                         ("올림픽공원", "티켓링크 라이브 아레나 (핸드볼경기장)"))
        self.assertEqual(kl.split_hall("롤링홀"), ("롤링홀", ""))

    def test_region_tag_moves_to_front(self):
        self.assertEqual(kl.region_front("KBS홀 [부산]"), "부산 KBS홀")
        self.assertEqual(kl.region_front("KT&G 상상마당 라이브홀 [마포]"), "마포 KT&G 상상마당 라이브홀")
        self.assertEqual(kl.region_front("롤링홀"), "롤링홀")
        self.assertEqual(kl.region_front("부산 KBS홀 [부산]"), "부산 KBS홀")

    def test_site_of_multi_hall_facility_uses_hall(self):
        s = kl.site(OLYMPIC, "올림픽홀")
        self.assertEqual((s["id"], s["name"], s["seats"]), ("FC9-01", "올림픽공원 올림픽홀", 2452))
        self.assertEqual(kl.site(OLYMPIC, "")["seats"], None)          # 어느 홀인지 모르면 객석 모름
        self.assertEqual(kl.site(OLYMPIC, "")["id"], "FC9")

    def test_site_of_single_hall_facility(self):
        s = kl.site(fac(), "롤링홀")
        self.assertEqual((s["id"], s["name"], s["seats"]), ("FC1", "롤링홀", 200))

    def test_hall_inside_facility_name_is_main(self):
        f = fac(fcltynm="KT&G 상상마당 라이브홀 [부산]", mt13cnt=2,
                halls=[{"name": "라이브홀", "id": "FC1-01", "seats": 217}, {"name": "갤러리", "id": "FC1-02", "seats": 50}])
        s = kl.site(f, "라이브홀")
        self.assertEqual((s["name"], s["main"], s["seats"]), ("부산 KT&G 상상마당 라이브홀", True, 217))

    def test_tier(self):
        self.assertEqual([kl.tier_of(c, TIERS) for c in (60, 150, 151, 400, 1000, 1001)], ["S", "S", "M", "M", "L", "XL"])


class LinkTest(unittest.TestCase):
    def test_name_and_address_links(self):
        i, why = kl.link(kl.site(fac(), "롤링홀"), [entry()])
        self.assertEqual(i, 0)
        self.assertIn("이름", why)

    def test_address_only_links_main_hall_when_single_candidate(self):
        f = fac(fcltynm="KT&G 상상마당 라이브홀 [마포]", adres="서울특별시 마포구 어울마당로 65 (서교동)",
                la=37.5512, lo=126.9213, halls=[{"name": "KT&G 상상마당 라이브홀 [마포]", "id": "FC1-01", "seats": 400}])
        e = entry(name="KT&G 상상마당 홍대 라이브홀", address="서울 마포구 어울마당로 65", lat=37.5511, lon=126.9214,
                  our_venue="상상마당 라이브홀")
        i, why = kl.link(kl.site(f, "KT&G 상상마당 라이브홀 [마포]"), [entry(), e])
        self.assertEqual(i, 1)
        self.assertIn("주소", why)

    def test_name_with_near_coordinates_links_without_road_address(self):
        e = entry(address="", lat=37.5503, lon=126.9219)
        self.assertEqual(kl.link(kl.site(fac(), "롤링홀"), [e])[0], 0)

    def test_same_name_same_district_links_even_if_coords_disagree(self):
        e = entry(address="서울 마포구 다른길 1", lat=37.60, lon=127.00)
        i, why = kl.link(kl.site(fac(), "롤링홀"), [e])
        self.assertEqual(i, 0)
        self.assertIn("구", why)

    def test_side_hall_falls_back_to_facility_entry_for_small_facility(self):
        f = fac(fcltynm="현대카드 언더스테이지", adres="서울특별시 용산구 이태원로 246 (한남동)", mt13cnt=2, la=37.53, lo=127.0,
                halls=[{"name": "언더스테이지", "id": "FC1-01", "seats": 400}, {"name": "스튜디오", "id": "FC1-02", "seats": 180}])
        e = entry(name="현대카드 언더스테이지", address="서울 용산구 이태원로 246", district="용산구", lat=None, lon=None)
        i, why = kl.link(kl.site(f, "스튜디오"), [e])
        self.assertEqual(i, 0)
        self.assertIn("시설", why)

    def test_side_hall_links_to_master_entry_of_that_hall(self):
        f = fac(fcltynm="서강대 메리홀", adres="서울특별시 마포구 백범로 35", mt13cnt=2, la=37.55, lo=126.94,
                halls=[{"name": "대극장", "id": "FC1-01", "seats": 692}, {"name": "소극장", "id": "FC1-02", "seats": 120}])
        e = entry(name="서강대학교 메리홀 대극장", address="서울 마포구 백범로 35", lat=None, lon=None)
        i, why = kl.link(kl.site(f, "대극장"), [e])
        self.assertEqual(i, 0)
        self.assertIn("홀", why)

    def test_generic_hall_word_is_not_evidence(self):
        """'티켓링크 라이브 아레나 (핸드볼경기장)' 의 '라이브' 가 '뮤즈라이브' 안에 있다고 핸드볼경기장 공연이 뮤즈라이브(237석)로
        붙던 일 (2026-11-29 메이저 공연장 점검 — 뮤즈라이브 객석이 5003석으로 잘못 들어감)."""
        f = fac(fcltynm="올림픽공원", adres="서울특별시 송파구 올림픽로 424 올림픽공원 (방이동)", mt13cnt=3, la=37.52, lo=127.12,
                halls=[{"name": "티켓링크 라이브 아레나 (핸드볼경기장)", "id": "FC1-02", "seats": 5003},
                       {"name": "올림픽홀", "id": "FC1-03", "seats": 2452}, {"name": "뮤즈라이브", "id": "FC1-04", "seats": 237}])
        e = entry(name="뮤즈라이브", address="서울 송파구 올림픽로 424 (올림픽공원 올림픽홀)", district="송파구", lat=None, lon=None)
        i, _ = kl.link(kl.site(f, "티켓링크 라이브 아레나 (핸드볼경기장)"), [e])
        self.assertIsNone(i)
        i, _ = kl.link(kl.site(f, "뮤즈라이브"), [e])
        self.assertEqual(i, 0)

    def test_side_hall_does_not_link_to_other_hall_at_same_address(self):
        f = fac(fcltynm="부평아트센터", adres="인천광역시 부평구 부평대로 166", mt13cnt=4, la=37.5, lo=126.7, province="인천",
                halls=[{"name": "해누리극장", "id": "FC1-01", "seats": 900}, {"name": "달누리극장", "id": "FC1-02", "seats": 300},
                       {"name": "꽃누리홀", "id": "FC1-03", "seats": 100}, {"name": "야외", "id": "FC1-04", "seats": 0}])
        e = entry(name="부평아트센터 달누리극장", province="인천", city="인천", district="부평구",
                  address="인천 부평구 부평대로 166", lat=None, lon=None)
        self.assertIsNone(kl.link(kl.site(f, "해누리극장"), [e])[0])
        g = fac(fcltynm="KT&G 상상마당 라이브홀 [마포]", adres="서울특별시 마포구 어울마당로 65", mt13cnt=2, la=37.55, lo=126.92,
                halls=[{"name": "KT&G 상상마당 라이브홀 [마포]", "id": "FC2-01", "seats": 400},
                       {"name": "KT&G 상상마당 홍대갤러리", "id": "FC2-02", "seats": 50}])
        live = entry(name="KT&G 상상마당 홍대 라이브홀", address="서울 마포구 어울마당로 65", lat=None, lon=None)
        self.assertIsNone(kl.link(kl.site(g, "KT&G 상상마당 홍대갤러리"), [live])[0])

    def test_side_hall_of_big_complex_stays_separate(self):
        e = entry(name="올림픽공원", address="서울 송파구 올림픽로 424", district="송파구", lat=37.5207, lon=127.1215)
        big = {**OLYMPIC, "halls": OLYMPIC["halls"] + [{"name": "SK핸드볼", "id": "FC9-04", "seats": 5000}], "mt13cnt": 4}
        self.assertIsNone(kl.link(kl.site(big, "KSPO DOME(체조경기장)"), [e])[0])

    def test_name_but_far_away_does_not_link(self):
        e = entry(address="", lat=35.1, lon=129.0, province="서울")
        self.assertIsNone(kl.link(kl.site(fac(), "롤링홀"), [e])[0])

    def test_other_province_never_links(self):
        e = entry(province="부산", city="부산", district="", address="부산 중구 어울마당로 35")
        self.assertIsNone(kl.link(kl.site(fac(), "롤링홀"), [e])[0])

    def test_address_only_needs_some_shared_name(self):
        f = fac(fcltynm="KBS스포츠월드(아레나)", adres="서울특별시 강서구 공항대로 376 (화곡동)", la=37.55, lo=126.85)
        e = entry(name="KBS아레나", address="서울 강서구 공항대로 376", district="강서구", lat=None, lon=None, our_venue=None)
        self.assertEqual(kl.link(kl.site(f, ""), [e])[0], 0)
        other = entry(name="Cafe PPnF", address="서울 강서구 공항대로 376", district="강서구", lat=None, lon=None)
        i, why = kl.link(kl.site(f, ""), [other])
        self.assertIsNone(i)
        self.assertEqual(why, kl.ADDRESS_ONLY)

    def test_campus_halls_with_different_names_do_not_link(self):
        f = fac(fcltynm="이화여자대학교 영산극장", adres="서울특별시 서대문구 이화여대길 52 (대현동)", la=37.56, lo=126.94)
        e = entry(name="이화여자대학교 삼성홀", address="서울 서대문구 이화여대길 52", district="서대문구", lat=None, lon=None)
        self.assertIsNone(kl.link(kl.site(f, ""), [e])[0])
        f2 = fac(fcltynm="EBS 스페이스홀", adres="경기도 고양시 일산동구 한류월드로 281", la=37.66, lo=126.75)
        e2 = entry(name="EBS 스페이스 공감", province="경기", city="고양", district="일산동구",
                   address="경기 고양시 일산동구 한류월드로 281", lat=None, lon=None)
        self.assertEqual(kl.link(kl.site(f2, ""), [e2])[0], 0)

    def test_campus_other_hall_becomes_new_venue(self):
        f = fac(fcltynm="이화여자대학교 영산극장", adres="서울특별시 서대문구 이화여대길 52 (대현동)", la=37.56, lo=126.94)
        e = entry(name="이화여자대학교 삼성홀", address="서울 서대문구 이화여대길 52", district="서대문구", lat=None, lon=None)
        self.assertEqual(kl.link(kl.site(f, ""), [e]), (None, kl.NO_MATCH))

    def test_generic_only_leftovers_are_neutral(self):
        f = fac(fcltynm="복합문화공간 몽향", adres="서울특별시 서대문구 연세로5다길 10 (창천동)", la=37.55, lo=126.93)
        e = entry(name="몽향 라이브홀", address="서울 서대문구 연세로5다길 10", district="서대문구", lat=None, lon=None)
        self.assertEqual(kl.link(kl.site(f, ""), [e])[0], 0)

    def test_old_name_paren_breaks_tie(self):
        f = fac(fcltynm="Vel.R 벨르 (구. 벨로주 [홍대])", adres="서울특별시 마포구 잔다리로 46 (서교동)", la=37.55, lo=126.92)
        a = entry(name="벨로주 홍대", aliases=["Veloso", "벨로주"], address="서울 마포구 잔다리로 46", lat=None, lon=None,
                  our_venue="벨로주 홍대")
        b = entry(name="벨르", address="서울 마포구 잔다리로 46", lat=None, lon=None, our_venue="벨르")
        self.assertEqual(kl.link(kl.site(f, ""), [a, b])[0], 1)

    def test_hall_name_breaks_tie_between_floors(self):
        f = fac(fcltynm="KT&G 상상마당 라이브홀 [부산]", adres="부산광역시 부산진구 서면로 39 (부전동)", la=35.15, lo=129.06,
                mt13cnt=2, halls=[{"name": "라이브홀", "id": "FC1-01", "seats": 217}, {"name": "갤러리", "id": "FC1-02", "seats": 50}])
        top = entry(name="KT&G 상상마당 부산", aliases=["13층 루프탑"], province="부산", city="부산", district="부산진구",
                    address="부산광역시 부산진구 서면로 39", lat=None, lon=None)
        hall = entry(name="KT&G 상상마당 부산 3층 라이브홀", aliases=["3층 라이브홀"], province="부산", city="부산",
                     district="부산진구", address="부산 부산진구 서면로 39", lat=None, lon=None)
        self.assertEqual(kl.link(kl.site(f, "라이브홀"), [top, hall])[0], 1)

    def test_latin_overlap_needs_three_letters(self):
        self.assertEqual(kl._similar("Ve Bar", "Veloso", {}), kl.UNKNOWN)
        self.assertEqual(kl._similar("홍대BENDER", "Bender", {}), kl.SAME)

    def test_neighbour_within_50m_but_other_address_does_not_link(self):
        f = fac(fcltynm="Baby Doll (베이비돌)", adres="서울특별시 서대문구 연세로7안길 26", la=37.5580, lo=126.9370)
        e = entry(name="인피니티클럽", address="서울 서대문구 연세로7안길 34-3", district="서대문구", lat=37.5582, lon=126.9371)
        self.assertIsNone(kl.link(kl.site(f, ""), [e])[0])

    def test_alias_rules_count_as_names(self):
        f = fac(fcltynm="후케즈", adres="서울특별시 영등포구 경인로 715(문래동2가)", la=37.51, lo=126.89)
        e = entry(name="Hukez", address="서울 영등포구 경인로 715", district="영등포구", lat=None, lon=None, our_venue="Hukez")
        self.assertIsNone(kl.link(kl.site(f, ""), [e])[0])
        rules = [{"venue": "Hukez", "variants": ["후케즈"]}]
        self.assertEqual(kl.link(kl.site(f, ""), [e], rules)[0], 0)

    def test_address_only_needs_single_master_at_that_address(self):
        a = entry(name="가게A", our_venue="가게A")
        b = entry(name="가게B", our_venue="가게B")
        f = fac(fcltynm="전혀 다른 이름")
        self.assertIsNone(kl.link(kl.site(f, ""), [a, b])[0])

    def test_side_hall_of_multi_hall_facility_needs_name(self):
        e = entry(name="올림픽공원 올림픽홀", address="서울 송파구 올림픽로 424", lat=37.5207, lon=127.1215)
        self.assertEqual(kl.link(kl.site(OLYMPIC, "올림픽홀"), [e])[0], 0)
        self.assertIsNone(kl.link(kl.site(OLYMPIC, "KSPO DOME(체조경기장)"), [e])[0])


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.cfg = {"venues": [entry()]}
        self.cap = {"tiers": TIERS, "venues": {}}

    def test_new_entry_from_kopis_facility(self):
        f = fac(mt10id="FC7", fcltynm="KBS홀 [부산]", adres="부산광역시 수영구 수영로 429 (남천동)", la=35.14, lo=129.11,
                seatscale=1500, halls=[{"name": "KBS홀 [부산]", "id": "FC7-01", "seats": 1500}])
        s = {**kl.site(f, "KBS홀 [부산]"), "nights": 53, "last": "2026-11-20"}
        e = kl.new_entry(s, "2026-11-29")
        self.assertEqual(e["name"], "부산 KBS홀")
        self.assertEqual((e["province"], e["city"], e["district"]), ("부산", "부산", "수영구"))
        self.assertEqual(e["added_by"], "kopis")
        self.assertEqual(e["kopis_ids"], ["FC7"])
        self.assertEqual(e["capacity"], 1500)
        self.assertEqual((e["lat"], e["lon"], e["geo_method"]), (35.14, 129.11, "kopis"))
        self.assertTrue(any("kopis.or.kr" in x["url"] for x in e["sources"]))
        self.assertEqual(e["status"], "open")

    def test_big_new_venue_is_mainstream(self):
        s = {**kl.site(OLYMPIC, "KSPO DOME(체조경기장)"), "nights": 80, "last": "2026-11-20"}
        self.assertTrue(kl.new_entry(s, "2026-11-29")["mainstream"])

    def test_capacity_entry(self):
        s = kl.site(fac(), "롤링홀")
        c = kl.capacity_entry(s, TIERS, "2026-11-29")
        self.assertEqual((c["capacity"], c["seats"], c["standing"], c["tier"], c["confidence"]), (200, 200, None, "M", "mid"))
        self.assertTrue(c["source"].startswith("https://kopis.or.kr"))
        self.assertIn("객석", c["source_note"])

    def test_apply_links_adds_and_fills_without_mutating(self):
        before_cfg, before_cap = copy.deepcopy(self.cfg), copy.deepcopy(self.cap)
        linked = {**kl.site(fac(), "롤링홀"), "nights": 10, "last": "2026-11-20"}
        f2 = fac(mt10id="FC8", fcltynm="새 공연장", adres="대구광역시 중구 동성로 1", la=35.87, lo=128.6, seatscale=80,
                 halls=[{"name": "새 공연장", "id": "FC8-01", "seats": 80}])
        new = {**kl.site(f2, "새 공연장"), "nights": 3, "last": "2026-11-01"}
        cfg, cap, names, report = kl.apply([linked, new], self.cfg, self.cap, "2026-11-29")
        self.assertEqual(self.cfg, before_cfg)
        self.assertEqual(self.cap, before_cap)
        self.assertEqual(cfg["venues"][0]["kopis_ids"], ["FC1"])
        self.assertEqual(cfg["venues"][1]["name"], "새 공연장")
        self.assertEqual(names, {"FC1": "롤링홀", "FC8": "새 공연장"})          # 원본 공연장 칸에 쓸 이름 (our_venue 우선)
        self.assertEqual(cap["venues"]["롤링홀"]["tier"], "M")
        self.assertEqual(cap["venues"]["새 공연장"]["tier"], "S")
        self.assertEqual(report["linked"], 1)
        self.assertEqual(report["added"], 1)

    def test_apply_keeps_existing_capacity_entry(self):
        self.cap["venues"]["롤링홀"] = {"capacity": 450, "tier": "L", "standing": 450, "seats": 200}
        linked = {**kl.site(fac(), "롤링홀"), "nights": 10, "last": "2026-11-20"}
        _, cap, _, _ = kl.apply([linked], self.cfg, self.cap, "2026-11-29")
        self.assertEqual(cap["venues"]["롤링홀"]["capacity"], 450)

    def test_apply_is_idempotent(self):
        linked = {**kl.site(fac(), "롤링홀"), "nights": 10, "last": "2026-11-20"}
        cfg, cap, _, _ = kl.apply([linked], self.cfg, self.cap, "2026-11-29")
        cfg2, cap2, names2, rep2 = kl.apply([linked], cfg, cap, "2026-11-29")
        self.assertEqual(cfg2, cfg)
        self.assertEqual(names2, {"FC1": "롤링홀"})
        self.assertEqual(rep2["added"], 0)

    def test_province_from_region_tag_when_address_missing(self):
        f = fac(mt10id="FC6", fcltynm="클럽 리얼라이즈 [부산]", adres="", la=None, lo=None)
        e = kl.new_entry({**kl.site(f, ""), "nights": 1, "last": "2026-11-01"}, "2026-11-29")
        self.assertEqual((e["province"], e["city"]), ("부산", "부산"))

    def test_overseas_venue_is_not_added(self):
        f = fac(mt10id="FC5", fcltynm="Zepp Haneda", adres="Tokyo, Japan", la=35.5, lo=139.7)
        self.assertIsNone(kl.new_entry({**kl.site(f, ""), "nights": 1, "last": "2026-11-01"}, "2026-11-29"))
        cfg, _, names, rep = kl.apply([{**kl.site(f, ""), "nights": 1, "last": "2026-11-01"}], self.cfg, self.cap,
                                      "2026-11-29")
        self.assertEqual(len(cfg["venues"]), 1)
        self.assertEqual(names, {})
        self.assertEqual(rep["skipped"], 1)

    def test_ambiguous_link_is_not_added_as_new(self):
        a = entry(name="가게A", our_venue="가게A")
        b = entry(name="가게B", our_venue="가게B")
        cfg0 = {"venues": [a, b]}
        s = {**kl.site(fac(fcltynm="전혀 다른 이름"), ""), "nights": 2, "last": "2026-11-01"}
        cfg, _, names, rep = kl.apply([s], cfg0, self.cap, "2026-11-29")
        self.assertEqual(len(cfg["venues"]), 2)
        self.assertEqual(names, {})
        self.assertEqual(rep["skipped"], 1)

    def test_venue_names_from_master(self):
        cfg = {"venues": [entry(kopis_ids=["FC1"]), entry(name="새곳", our_venue=None, kopis_ids=["FC9-01"])]}
        self.assertEqual(kl.venue_names(cfg), {"FC1": "롤링홀", "FC9-01": "새곳"})


if __name__ == "__main__":
    unittest.main()


class StripTest(unittest.TestCase):
    def test_strip_removes_only_kopis_additions(self):
        cfg = {"venues": [entry(kopis_ids=["FC1"]), {**entry(name="새곳"), "added_by": "kopis", "kopis_ids": ["FC2"]},
                          entry(name="사람이 넣은 곳")]}
        cap = {"tiers": TIERS, "venues": {"새곳": {"added_by": "kopis", "tier": "S"}, "롤링홀": {"tier": "L"}}}
        before = copy.deepcopy((cfg, cap))
        c2, k2 = kl.strip_kopis(cfg, cap)
        self.assertEqual((cfg, cap), before)
        self.assertEqual([e["name"] for e in c2["venues"]], ["롤링홀", "사람이 넣은 곳"])
        self.assertNotIn("kopis_ids", c2["venues"][0])
        self.assertEqual(list(k2["venues"]), ["롤링홀"])


class NewEntryTypeTest(unittest.TestCase):
    """새 KOPIS 공연장 종류: 이름에 근거가 없으면 '라이브클럽'으로 짐작하지 않음 (대강당·체육관·도서관이 라이브클럽이 되던 문제)."""

    def site_of(self, name, chartr=""):
        return {**kl.site(fac(mt10id="FC5", fcltynm=name, fcltychartr=chartr, adres="경상북도 김천시 율곡동 1"), ""),
                "nights": 1, "last": "2026-11-01"}

    def test_no_evidence_means_unknown_type(self):
        self.assertEqual(kl.new_entry(self.site_of("김천시립율곡도서관", "공공(기타)"), "2026-11-29")["type"], "")
        self.assertEqual(kl.new_entry(self.site_of("계룡시민체육관", "기타(비공연장)"), "2026-11-29")["type"], "")

    def test_public_arts_center_is_hall(self):
        self.assertEqual(kl.new_entry(self.site_of("영천시민회관 대공연장", "공공(문예회관)"), "2026-11-29")["type"], "hall")
        self.assertEqual(kl.new_entry(self.site_of("어떤곳", "공공(문예회관)"), "2026-11-29")["type"], "hall")

    def test_live_words_keep_live_club(self):
        self.assertEqual(kl.new_entry(self.site_of("클럽 리얼라이즈", "민간(대학로 외)"), "2026-11-29")["type"], "live_club")
