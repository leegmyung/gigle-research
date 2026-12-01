"""실제 연결표(config/artist_aliases.json) 데이터 검사 — 형식이 맞고, 2026-11-28에 확인한 중복 의심 쌍이 모두 정리돼 있는지."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import artist_xref  # noqa: E402
import data_checks as dc  # noqa: E402

PATH = ROOT / "config" / "artist_aliases.json"

# (키1, 키2): 같은 팀(같은 인스타·스포티파이 주소, 같은 날 같은 공연장, 철자 흔들림)
SAME = [
    ("sallyeverywhere샐리에브리웨어", "샐리에브리웨어"), ("fleet플릿", "플릿"), ("pnr", "피스앤로맨스"),
    ("menandthem", "맨앤뎀"), ("underflow언더플로우", "언더플로우"), ("sosoyon", "소소욘"), ("izoko", "이조코"),
    ("frnk", "프랭크"), ("revesenrebirth", "리버스앤리버스"), ("reversenrebirth", "revesenrebirth"),
    ("sabbaha", "사바하"), ("thejoyfools", "조이풀스"), ("mischiefers", "미스치퍼스"), ("baan", "반"),
    ("eddieandthebricks", "에디앤더브릭스"), ("redc", "레드씨"), ("송남현", "준비왕송남현"),
    ("줄라이원스모어", "줄라이원츠모어"), ("라이프라디", "라이프라디오"), ("amyiee", "amyiie"),
    ("디비아디", "디비아이디"), ("수련", "suryeon"), ("mountxir", "mountxlr"), ("더블랭크샵", "더블랭크숍"),
    ("러브x스테레오", "러브엑스테레오"), ("머쉬베놈", "머쉬베놈과"), ("cifika", "cifikas"),
    ("shallowleve", "shallowlevee"),
    # 2차 (높음·중간 쌍): 같은 인스타·같은 날 같은 공연장·같은 글의 표기 흔들림
    ("더리셋터즈", "리셋터즈"), ("리추얼리티", "리츄얼리티"), ("매디엑스피", "메디엑스피"), ("넉살x까데호", "넉살까데호"),
    ("릴체리x골드부다", "릴체리골드부다"), ("워크맨쉽maalib", "워크맨십maalib"), ("플랫폼스테레오", "플렛폼스테레오"),
    ("킬카이저", "킬카이져"), ("포보틀스", "포보틀즈"), ("플레이버대쉬", "플레이버대시"), ("모사이코", "모싸이코"),
    ("마인드애틱", "마인드에틱"), ("스태리웨이브", "스테리웨이브"), ("henzclub", "thehenzclub"),
    ("13children", "서틴칠드런"), ("deny", "디나이"), ("giok", "지옥"), ("himinn", "히민"), ("howcani", "하우캔아이"),
    ("lucyvalentine", "루시발렌타인"), ("myveryend", "마이베리엔드"), ("omilgop", "오미일곱"), ("roon", "룬"),
    ("scarletkimband", "스칼렛킴밴드"), ("wakingsuns", "웨이킹선스"), ("나르샤", "나르샤browneyedgirls"),
    ("나미카이", "namikai"), ("모하니", "mohani"), ("사케비", "sakebi"), ("로얄44", "royal44"), ("디디한", "didihan"),
    ("해로이키", "haeroiki"), ("송요다", "songyoda"), ("욘욘", "yonyon"),
    # 3차 (적재 후 2026-11-29): 같은 공연·같은 링크·같은 글, 철자 흔들림
    ("드림시어터", "드림씨어터"), ("루즌도어스", "루즌도어즈"), ("무드살롱", "무드쌀롱"), ("업댓브라운", "업뎃브라운"),
    ("엉클서던", "엉클써던"), ("워터프레쉬샤워", "워터프레시샤워"), ("웨이킹선스", "웨이킹선즈"),
    ("치유와낭만의보싸노바밴드나비잠", "치유와낭만의보싸노바뺀드나비잠"), ("풀개러지", "풀게러지"), ("해서웨이", "헤서웨이"),
    ("daybreakofficial", "데이브레이크"), ("khaki", "카키"), ("milena", "밀레나"), ("나르샤", "나르샤browneyedgirls"),
    ("신준용", "알랜"), ("너울시", "neoulsi"), ("달담", "daldam"), ("미코메", "mikome"), ("수지x유나", "sujixyuna"),
    ("주니엘", "juniel"), ("카네코아야노", "kanekoayano"), ("한요한", "hanyohan"), ("융단", "yungdan"),
]
# (정답 키, 신호 팀 키): 정답 표기만 달라 우리 신호와 못 이어졌던 팀
OUTCOME_LINKS = [("포쳐군단", "포져군단"), ("스윔레빗", "swimrabbit"), ("스윔레빗", "스윔래빗"), ("나인티오원", "9001"),
                 ("투톤쉐이프", "twotoneshape"),
                 # 한대음 19·20회 영어 위키 로마자 이름 → 한대음 누리집 한글 이름 (2026-11-28)
                 ("leavesblack", "검은잎들"), ("joyul", "조율"), ("doildoshi", "도일도시"), ("namyoosun", "남유선"),
                 ("yongseoklee", "이용석"), ("buyounglee", "이부영"), ("jipark", "지박"), ("송이전", "전송이"),
                 ("kimyujin", "김유진"), ("hookimbigband", "김영후빅밴드"),
                 ("yutaesung", "유태성")]
# (정답 키, 우리 신호 키): 이름은 같지만 다른 사람으로 판단 — 정답 전용 키로 따로 둔다
NAMESAKES = [("leejiyeunjazzorchestra", "이지연")]
# (키1, 키2): 다른 팀(다른 인스타·멜론 번호, 또는 뜻이 다른 이름)
DIFFERENT = [
    ("윤석철", "윤석철트리오"), ("오이스터", "오이스터즈"), ("롱아일랜드", "심아일랜드"), ("루시드림", "루시드폴"),
    ("바비돌스", "바비핀스"), ("반디시티", "윈디시티"), ("밴드그린", "밴드기린"), ("비웨이브", "영웨이브"),
    ("에이티즈", "에이퍼즈"), ("크리스탈", "크리스피"), ("트라이비", "트레이비"), ("트레이비", "트레이터"),
    ("오렌지맨", "오렌지섬"), ("나르디스", "나르키스"), ("네모난구", "네모지구"), ("다운", "따운"), ("라이스", "라이즈"),
    ("변하은", "변하은과하이에나"),
    ("nardis", "thetardis"), ("비더보이스", "비치보이스"), ("빛과소금", "빛과소음"), ("스프링벅", "스프링스"),
    ("언사이드", "언페이드"), ("에이치즈", "에이퍼즈"), ("크리스영", "크리스피"), ("지우", "재하음악경연대회총동문회"),
    # 정답 쪽 이름은 맞지만 우리 신호의 같은 이름 행이 다른 사람 (동명이인 — 가짜 적중 막기)
    ("leejiyeunjazzorchestra", "이지연"),
]


class ArtistAliasesDataTest(unittest.TestCase):
    def test_file_loads_without_format_errors(self):
        cur = artist_xref.load_curation(PATH)
        self.assertGreater(len(cur["aliases"]), 0)

    def test_checked_pairs_leave_duplicate_list(self):
        cur = artist_xref.load_curation(PATH)
        keys = sorted({k for pair in SAME + DIFFERENT for k in pair})
        left = {tuple(sorted((a, b))) for _, a, b, _ in dc.duplicate_candidates(keys, (), cur)}
        for a, b in SAME + DIFFERENT:
            self.assertNotIn(tuple(sorted((a, b))), left, f"{a} ↔ {b} 가 아직 중복 의심에 남음")

    def test_outcome_names_join_signal_teams(self):
        """정답에만 있던 표기 → 우리 신호 팀 키 (2026-11-28 정답·신호 0 팀 점검)."""
        cur = artist_xref.load_curation(PATH)
        groups = [{artist_xref.artist_key(n) for n in [e["main"], *e["aliases"]]} for e in cur["aliases"]]
        for outcome_key, signal_key in OUTCOME_LINKS:
            self.assertTrue(any(outcome_key in g and signal_key in g for g in groups), f"{outcome_key} → {signal_key} 연결 없음")

    def test_namesake_outcome_keys_stay_separate(self):
        """동명이인으로 판단한 정답 키는 우리 신호 키와 같은 별칭 묶음에 있으면 안 되고, '다른 팀'에 적혀 있어야 한다."""
        cur = artist_xref.load_curation(PATH)
        distinct = [{artist_xref.artist_key(n) for n in e["names"]} for e in cur["distinct"]]
        for outcome_key, signal_key in NAMESAKES:
            self.assertTrue(any(outcome_key in g and signal_key in g for g in distinct), f"{outcome_key} ≠ {signal_key} 표시 없음")

    def test_same_and_different_do_not_overlap(self):
        cur = artist_xref.load_curation(PATH)
        same_groups = [{artist_xref.artist_key(n) for n in [e["main"], *e["aliases"]]} for e in cur["aliases"]]
        for a, b in DIFFERENT:
            self.assertFalse(any(a in g and b in g for g in same_groups), f"{a} ↔ {b} 가 같은 팀으로도 묶여 있음")


class UserReview20261129Test(unittest.TestCase):
    """2026-11-29 사용자 검수 결과(앱 #/review '결과 복사')로 옮긴 항목이 설정에 들어 있는지."""

    def setUp(self):
        import json
        self.cfg = json.loads(PATH.read_text(encoding="utf-8"))
        self.roles = json.loads((ROOT / "config" / "source_roles.json").read_text(encoding="utf-8"))

    def distinct_pairs(self):
        return {tuple(e["names"]) for e in self.cfg["distinct"]}

    def test_riff_and_miji_are_kept_apart_from_same_sounding_other_artists(self):
        # 첫 이름 = 따로 둘 쪽(겹치는 별칭 '리프'·'미지'는 뒤 이름 쪽에 남는다 — artist_xref._apply_distinct)
        self.assertIn(("Leaph", "리프"), self.distinct_pairs())
        self.assertIn(("Meezi", "미지"), self.distinct_pairs())
        for e in self.cfg["distinct"]:
            if tuple(e["names"]) in (("Leaph", "리프"), ("Meezi", "미지")):
                self.assertEqual(e["checked"], "2026-11-29")
                self.assertTrue(e["evidence"])
                self.assertIn("사용자 확인", e["reason"])

    def test_the_godot_is_one_team_shown_with_the(self):
        e = next(x for x in self.cfg["aliases"] if x["main"] == "The Godot")
        self.assertIn("Godot", e["aliases"])
        self.assertTrue(e.get("display"))
        self.assertEqual(e["checked"], "2026-11-29")

    def test_big_naughty_is_out_of_candidates_but_the_outcome_record_stays(self):
        excluded = self.roles["candidate_rules"]["excluded_teams"]
        for key in ("빅나티", "bignaughty"):
            self.assertIn("메이저 아티스트 — 사용자 확인", excluded[key])
        for key in ("빅나티", "bignaughty", "서동현"):
            self.assertNotIn(key, self.roles["outcome_rules"]["excluded_teams"])   # 정답(한국힙합어워즈 2022 신인 후보)은 그대로


if __name__ == "__main__":
    unittest.main()


class WebCheck20261201Test(unittest.TestCase):
    """2026-12-01 웹 확인(검수 목록 4차)으로 옮긴 같은 팀·다른 팀·원본 줄 분리가 설정에 들어 있는지."""

    # 같은 인스타 계정의 프로필 이름이 따로 팀으로 잡힌 쌍 · 같은 날 같은 공연장 한영 표기 쌍 (인스타·벅스·멜론으로 확인)
    SAME = [
        ("기쿠하시", "기쿠하시gikuhasi517"), ("언더독", "underdog"), ("루즌도어즈", "loosendoorsㅣ루즌도어즈"),
        ("세로", "그룹사운드세로"), ("에브리데이먼데이", "밴드에브리데이먼데이everydaymonday"), ("스모킹리", "smokinlee"),
        ("데이쿠든", "밴드데이쿠든"), ("리브포레버", "liveforevercrew"), ("에조와난쟁이들", "ejothemidgets"),
        ("테스토스테론", "rockbandtestosterone"), ("annaerise", "안나엘리스"), ("teamexpress", "팀익스프레스"),
        ("summersnow", "썸머스노우"), ("valentine", "발렌타인"),
        ("phaseshifter", "페이즈쉬프터"), ("phaseshifter", "페이즈시프터"),
    ]
    # 다른 사람·다른 팀 (첫 이름을 따로 둔다)
    DIFFERENT = [("vinxen", "빈세진"), ("조규현", "에이치얼랏"), ("kursor", "커서")]

    def setUp(self):
        import json
        self.cfg = json.loads(PATH.read_text(encoding="utf-8"))
        self.cur = artist_xref.load_curation(PATH)

    def test_checked_pairs_leave_duplicate_list(self):
        keys = sorted({k for pair in self.SAME + self.DIFFERENT for k in pair})
        left = {tuple(sorted((a, b))) for _, a, b, _ in dc.duplicate_candidates(keys, (), self.cur)}
        for a, b in self.SAME + self.DIFFERENT:
            self.assertNotIn(tuple(sorted((a, b))), left, f"{a} ↔ {b} 가 아직 중복 의심에 남음")

    def test_same_pairs_are_one_team_and_different_pairs_are_not(self):
        same = [{artist_xref.artist_key(n) for n in [e["main"], *e["aliases"]]} for e in self.cur["aliases"]]
        for a, b in self.SAME:
            self.assertTrue(any(a in g and b in g for g in same), f"{a} ↔ {b} 같은 팀 묶음 없음")
        distinct = [[artist_xref.artist_key(n) for n in e["names"]] for e in self.cur["distinct"]]
        for a, b in self.DIFFERENT:
            self.assertIn([a, b], distinct, f"{a} ≠ {b} 표시 없음(첫 이름이 따로 둘 쪽)")
            self.assertFalse(any(a in g and b in g for g in same), f"{a} ↔ {b} 가 같은 팀으로도 묶여 있음")

    def test_kursor_records_are_split_from_band_cursor(self):
        # R&B 솔로 Kursor(림정호)의 글이 이름 키 '커서'로 밴드 CURSOR(커서)에 붙던 줄
        splits = {(e["url"], e["artist_text"]): e["as"] for e in self.cfg["record_splits"]}
        self.assertEqual(splits.get(("http://musicy.kr/?c=review&s=1&gbn=view&ix=8720", "커서 (Kursor)")), "Kursor")
        for n in ("22950325", "23514742", "24411832", "25284819"):
            self.assertEqual(splits.get((f"https://hiphople.com/news_kr/{n}", "커서")), "Kursor")

    def test_valentine_melon_namesake_is_blocked(self):
        e = next(x for x in self.cfg["platform_ids"] if x["team"] == "Valentine")
        self.assertEqual((e["platform"], e["id"]), ("melon", "3176597"))
        self.assertIn("831343", e["not"])
