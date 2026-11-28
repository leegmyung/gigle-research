import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import venue_types as vt  # noqa: E402
import venues_kr as vk  # noqa: E402


def v(name, **kw):
    return {"name": name, "aliases": [], "our_names": [], "our_venue": "", "capacity": None,
            "sources": [], "status_note": "", **kw}


CAP = {"venues": {"롤링홀": {"capacity": 450, "standing": 450, "tier": "L"},
                  "Club 빵": {"capacity": 120, "standing": 120, "tier": "S"},
                  "무신사개러지": {"capacity": 900, "standing": 900, "tier": "L"},
                  "어떤 공간": {"capacity": 80, "standing": None, "seats": 80, "tier": "S"}}}


class ClassifyTest(unittest.TestCase):
    def check(self, entry, want_type, basis_has):
        t, basis = vt.classify(entry, CAP)
        self.assertEqual(t, want_type, (entry["name"], basis))
        self.assertIn(basis_has, basis)

    def test_name_rules(self):
        self.check(v("부산음악창작소"), "creation_center", "이름")
        self.check(v("보헤미안 소극장"), "theater", "소극장")
        self.check(v("문씨어터"), "theater", "씨어터")
        self.check(v("아메노히커피점"), "cafe", "커피")
        self.check(v("살롱 문보우"), "cafe", "살롱")
        self.check(v("KINTEX"), "hall", "KINTEX")
        self.check(v("클럽 딥퍼플"), "live_club", "클럽")
        self.check(v("베리어스 재즈클럽"), "live_club", "클럽")
        self.check(v("KT&G 상상마당 춘천 야외공연장"), "festival", "야외")

    def test_main_name_beats_alias_and_live_hall_beats_theater(self):
        self.check(v("공공일클럽", aliases=["001 Live Hall"]), "live_club", "공공일클럽")
        self.check(v("드림씨어터 라이브홀"), "hall", "라이브홀")

    def test_capacity_rules_when_name_says_nothing(self):
        self.check(v("무신사 개러지", our_venue="무신사개러지"), "hall", "900")     # 401명 이상 = 홀
        self.check(v("빵", aliases=["Club 빵"]), "live_club", "클럽")               # 별칭 이름 규칙이 먼저
        self.check(v("마더스 오피스", capacity=150), "live_club", "스탠딩")          # 마스터의 수용 인원(스탠딩 기준)

    def test_seated_small_space_is_not_guessed_as_club(self):
        t, basis = vt.classify(v("어떤 공간"), CAP)
        self.assertEqual(t, "")                     # 좌석 80석만 알면 클럽·카페·소극장을 가를 수 없음
        self.assertEqual(basis, "")

    def test_note_text_counts_as_evidence(self):
        self.check(v("고요의 방", status_note="2026 라랄라온 소공연장"), "", "")  # '소공연장'은 종류를 말해 주지 않음
        e = v("THILA", sources=[{"url": "https://x", "note": "Korea Times — 홍대 라이브클럽 소개"}])
        self.check(e, "live_club", "근거 메모")

    def test_unknown_stays_blank(self):
        self.assertEqual(vt.classify(v("엠피엠지"), CAP), ("", ""))


class ApplyTest(unittest.TestCase):
    def test_researched_type_kept_when_no_new_evidence(self):
        # 이름 짐작(guess_type)으로는 나올 수 없는 값 = 앞선 조사에서 정한 값 → 새 근거가 없으면 지움 대신 유지
        cfg = {"venues": [v("남온 제주", type="cafe", city="서귀포"), v("엠피엠지", type="live_club", city="서울")]}
        new, _ = vt.apply(cfg, CAP)
        self.assertEqual(new["venues"][0]["type"], "cafe")
        self.assertIn("이전 조사", new["venues"][0]["type_basis"])
        self.assertEqual(new["venues"][1]["type"], "")          # live_club 은 이름 짐작의 기본값이라 근거가 아님

    def test_apply_sets_type_and_basis_without_touching_other_fields(self):
        cfg = {"types": dict(vk.TYPES), "venues": [v("부산음악창작소", type="live_club", city="부산"),
                                                     v("엠피엠지", type="live_club", city="서울")]}
        new, changes = vt.apply(cfg, CAP)
        self.assertEqual([e["type"] for e in new["venues"]], ["creation_center", ""])
        self.assertEqual(new["venues"][1]["type_basis"], "")
        self.assertEqual(new["venues"][0]["city"], "부산")
        self.assertEqual(cfg["venues"][0]["type"], "live_club")        # 원본은 그대로
        self.assertEqual(len(changes), 2)
        self.assertIn("theater", new["types"])

    def test_apply_twice_is_stable(self):
        cfg = {"venues": [v("남온 제주", type="cafe", city="서귀포"), v("부산음악창작소", type="live_club", city="부산"),
                          v("엠피엠지", type="live_club", city="서울")]}
        once, _ = vt.apply(cfg, CAP)
        twice, changes = vt.apply(once, CAP)
        self.assertEqual([e["type"] for e in twice["venues"]], ["cafe", "creation_center", ""])
        self.assertEqual(changes, [])

    def test_manual_type_kept(self):
        cfg = {"venues": [v("엠피엠지", type="cafe", type_basis="수동: 공연장 인스타 소개 '카페 겸 공연장'", city="서울")]}
        new, changes = vt.apply(cfg, CAP)
        self.assertEqual(new["venues"][0]["type"], "cafe")
        self.assertEqual(changes, [])


class VenuesKrRulesTest(unittest.TestCase):
    def test_theater_type_known_and_blank_type_allowed(self):
        self.assertIn("theater", vk.TYPES)
        ok = {"name": "A", "city": "서울", "province": "서울", "type": "", "status": "open", "checked": "2026-11-27",
              "sources": [{"url": "https://example.com"}]}
        self.assertEqual(vk.validate({"venues": [ok]}), [])
        self.assertTrue(vk.validate({"venues": [{**ok, "type": "stadium"}]}))

    def test_guess_type_knows_theater(self):
        self.assertEqual(vk.guess_type("보헤미안 소극장"), "theater")


if __name__ == "__main__":
    unittest.main()


class FillUndecidedTest(unittest.TestCase):
    """'미정'만 채우기(2026-11-29): 종류가 빈 곳에만 새 근거(인디고 소개 글·KOPIS 공연시설 특성·기존 규칙)를 적용하고,
    이미 종류가 있는 곳·수동으로 정한 곳은 건드리지 않는다(전체 다시 정하기는 다른 도구 근거와 어긋나 783곳이 바뀜)."""

    INTROS = {"https://www.indiego.co.kr/venues/9-nest": {"name": "네스트나다", "description": "홍대의 라이브 클럽이다",
                                                           "url": "https://www.indiego.co.kr/venues/9-nest"}}
    FAC = {"FC1": {"fcltychartr": "공공(문예회관)", "fcltynm": "어느 시설", "halls": [{"id": "FC1-01", "name": "대공연장", "seats": 900}]},
           "FC2": {"fcltychartr": "민간(대학로)", "fcltynm": "어느 극장", "halls": [{"id": "FC2-01", "name": "1관", "seats": 120}]},
           "FC3": {"fcltychartr": "민간(대학로 외)", "fcltynm": "어느 곳", "halls": [{"id": "FC3-01", "name": "홀", "seats": 650}]},
           "FC4": {"fcltychartr": "기타(비공연장)", "fcltynm": "어느 가게", "halls": [{"id": "FC4-01", "name": "x", "seats": 0}]}}

    def test_fill(self):
        cfg = {"venues": [
            v("네스트나다", type=""),
            v("어느 시설", type="", kopis_ids=["FC1"]),
            v("어느 극장", type="", kopis_ids=["FC2-01"]),
            v("어느 곳", type="", kopis_ids=["FC3"]),
            v("어느 가게", type="", kopis_ids=["FC4"]),
            v("이미 클럽", type="live_club", type_basis="이전 조사"),
            v("수동 곳", type="", type_basis="수동: 사람이 미정으로 둠"),
        ]}
        new, changes = vt.fill_undecided(cfg, CAP, intros=self.INTROS, facilities=self.FAC)
        got = {e["name"]: e["type"] for e in new["venues"]}
        self.assertEqual(got["네스트나다"], "live_club")
        self.assertEqual(got["어느 시설"], "hall")
        self.assertEqual(got["어느 극장"], "theater")
        self.assertEqual(got["어느 곳"], "hall")              # KOPIS 객석 650석 → 401석 이상 홀
        self.assertEqual(got["어느 가게"], "")                 # 비공연장은 근거 부족 — 미정 그대로
        self.assertEqual(got["이미 클럽"], "live_club")
        self.assertEqual(got["수동 곳"], "")
        basis = {e["name"]: e.get("type_basis", "") for e in new["venues"]}
        self.assertIn("인디고", basis["네스트나다"])
        self.assertIn("https://www.indiego.co.kr/venues/9-nest", basis["네스트나다"])
        self.assertIn("KOPIS", basis["어느 시설"])
        self.assertEqual(sorted(c[0] for c in changes), ["네스트나다", "어느 곳", "어느 극장", "어느 시설"])
        self.assertEqual(new["venues"][5], cfg["venues"][5])   # 이미 종류 있는 곳은 그대로
        filled = {e["name"]: e for e in new["venues"]}["네스트나다"]
        self.assertEqual(filled["type_confidence"], "mid")      # 품질 기준 꼬리표: 확인 날짜·확신도
        self.assertRegex(filled["type_checked"], r"^\d{4}-\d{2}-\d{2}$")


class ManualCheck20261129Test(unittest.TestCase):
    """2026-11-29 공연 밤 많은 '미정' 인디 공연장을 공식 인스타 소개로 사람이 확인 — '수동:' 근거·확인 날짜·확신도(자동 규칙이 못 덮음)."""

    @classmethod
    def setUpClass(cls):
        import json
        root = Path(__file__).resolve().parent.parent
        cls.master = {e["name"]: e for e in json.loads((root / "config" / "venues_kr.json").read_text(encoding="utf-8"))["venues"]}
        cls.cap = json.loads((root / "config" / "venue_capacity.json").read_text(encoding="utf-8"))["venues"]

    def test_types_with_tags(self):
        for name, kind in (("Bender", "live_club"), ("인터플레이", "live_club"), ("고요의 방", "cafe"), ("옐로우택시", "live_club"),
                           ("아트스페이스 흥학관", "theater"), ("사상인디스테이션 소란동", "creation_center")):
            with self.subTest(venue=name):
                e = self.master[name]
                self.assertEqual(e["type"], kind)
                self.assertTrue(e["type_basis"].startswith(vt.MANUAL_PREFIX))
                self.assertIn("instagram.com", e["type_basis"])
                self.assertEqual(e["type_checked"], "2026-11-29")
                self.assertIn(e["type_confidence"], ("high", "mid"))

    def test_capacity_from_official_bio(self):
        self.assertEqual((self.cap["스페이스홍"]["capacity"], self.cap["스페이스홍"]["tier"]), (150, "S"))
        self.assertEqual(self.cap["아트스페이스 흥학관"]["seats"], 135)
        self.assertEqual(self.cap["스페이스홍"]["checked"], "2026-11-29")

    def test_closed_confirmed(self):
        e = self.master["유기체"]
        self.assertEqual(e["status"], "closed")
        self.assertIn("운영 종료", e["status_note"])
        self.assertEqual(e["status_checked"], "2026-11-29")


class ManualCheckOwnLinksTest(unittest.TestCase):
    """검색이 막혀 못 찾은 곳 — 우리 원본의 링크(인디고 sameAs·인디스트릿 공연장 페이지·KOPIS 누리집)로 공식 계정을 찾아 확인(2026-11-29)."""

    @classmethod
    def setUpClass(cls):
        import json
        root = Path(__file__).resolve().parent.parent
        cls.master = {e["name"]: e for e in json.loads((root / "config" / "venues_kr.json").read_text(encoding="utf-8"))["venues"]}
        cls.cap = json.loads((root / "config" / "venue_capacity.json").read_text(encoding="utf-8"))["venues"]

    def test_types(self):
        for name, kind in (("롤러코스터", "live_club"), ("스튜디오 엔텐바흐(Studio ENTENBACH)", "live_club"),
                           ("후즈하우스", "live_club"), ("ASTRA Live", "live_club"), ("정동극장", "theater")):
            with self.subTest(venue=name):
                e = self.master[name]
                self.assertEqual(e["type"], kind)
                self.assertTrue(e["type_basis"].startswith(vt.MANUAL_PREFIX))
                self.assertEqual(e["type_checked"], "2026-11-29")

    def test_astra_capacity_from_official_site(self):
        c = self.cap["ASTRA Live"]
        self.assertEqual((c["capacity"], c["standing"], c["seats"], c["tier"]), (350, 350, 150, "M"))
        self.assertIn("astralive.kr", c["source"])

    def test_official_handles_recorded_even_without_type(self):
        self.assertEqual(self.master["작은물"]["instagram"], "zak_eun_mul")
        self.assertEqual(self.master["재미공작소"]["instagram"], "studio_zemi")
