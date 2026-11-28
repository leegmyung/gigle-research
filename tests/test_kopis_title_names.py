"""KOPIS 공연 제목 → 팀 이름 정답지 (2026-11-29, 실제 KOPIS 제목에서 뽑음).
팀을 못 찾은 공연 중 소형 공연장(객석 300 이하)·대형 표시 없는 것에서 고른 예. 멤버 개인 이름은 쓰지 않는다."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kopis_title_names as tn  # noqa: E402

# (제목, 공연장, 기대 이름) — 순서도 맞춘다
ANSWER_KEY = [
    # 'A X B' 짝
    ("친구가 되자 VOL.7: 전기뱀장어 X 팔칠댄스", "", ["전기뱀장어", "팔칠댄스"]),
    ("世代共感 세대공감3, 해리빅버튼 X 오아! X 소소욘", "", ["해리빅버튼", "오아!", "소소욘"]),
    ("S,LO,W SERIES. 02: 최서정 X ddbb X 유령서점", "", ["최서정", "ddbb", "유령서점"]),
    ("경이로운 금요일: HEADBANGER’S WEEK, 최춘목 밴드 X 고스턴 X THE HIDDEN ELEPHANT", "",
     ["최춘목 밴드", "고스턴", "THE HIDDEN ELEPHANT"]),
    ("To More Raw X 헤이맨 X 코토바: ADAMANT", "", ["To More Raw", "헤이맨", "코토바"]),
    ("경이로운 금요일: Melody Rush Week, PEEPPEEP X OPIA", "", ["PEEPPEEP", "OPIA"]),
    ("문화정원아트홀 10주년 기념 공연 시리즈, CULTURE STAGE: #5 까데호 x 백현진", "문화정원 아트홀", ["까데호", "백현진"]),
    ("D.N.T (DISH CRIMSON X NIFFAR X The Blokes)", "", ["DISH CRIMSON", "NIFFAR", "The Blokes"]),
    ("TUNE UP STAGE, 블루파프리카 X RED C 합동 콘서트: Synergy", "", ["블루파프리카", "RED C"]),
    ("SUMMER SPECTRUM: OYRB X O.A.Be", "", ["OYRB", "O.A.Be"]),
    ("원더윅스 X 부산대 미케닉스 [부산]", "", ["원더윅스", "부산대 미케닉스"]),
    ("DRINK DANCE AND LOVE ALL Vol.5: 맥거핀 X 화노", "", ["맥거핀", "화노"]),
    ("경이로운 금요일: Melancholy’s Week 디아틱 X 플릿", "", ["디아틱", "플릿"]),
    ("TUNE UP STAGE, 튠업 26기 선정기념 공연 #01. Milena (밀레나) X 오월오일", "", ["Milena (밀레나)", "오월오일"]),
    ("82 NIGHT LIVE vol.2 (D82 X HeMeets)", "", ["D82", "HeMeets"]),
    ("dosii x 공공카펫: 공공도시 프로젝트", "", ["dosii", "공공카펫"]),
    ("Over The Shoulder vol.1 NATASHA x HWANHO", "", ["NATASHA", "HWANHO"]),
    ("Over The Shoulder Vol.5: The Mows X Post Inner Circle", "", ["The Mows", "Post Inner Circle"]),
    ("Dinosaur Running Club (DRC) X O.O.O 합동공연: SUB TWO", "", ["Dinosaur Running Club (DRC)", "O.O.O"]),
    ("문없는 집의 합동 공연 시리즈, 문없는 집 X 병아리 블루: 블루로 가는 문", "", ["문없는 집", "병아리 블루"]),
    ("윤종신 Curated 20, 정인 X 라디: 1980, 화요일", "", ["정인", "라디"]),
    ("경이로운 금요일, Amazing Friday: 시나 쓰는 앨리스 X 밴드 물결", "", ["시나 쓰는 앨리스", "물결"]),
    ("가리온 x 롤링홀: 모두의 마이크", "롤링홀", ["가리온"]),                     # 공연장 이름은 뺌
    # 'X 콘서트·쇼케이스·내한공연'
    ("네미시스 라이브 콘서트: hello march", "", ["네미시스"]),
    ("초승 6주년 콘서트: 여섯 번째 안부 [부산]", "", ["초승"]),
    ("크랙샷 콘서트: We Are Crackshot vol.4", "", ["크랙샷"]),
    ("팔칠댄스 쇼케이스: I LOVE YOUR COMPLEX [부산]", "", ["팔칠댄스"]),
    ("김뭉먕 1st 콘서트: Volume up [서울]", "", ["김뭉먕"]),
    ("웬즈데이 내한 공연, Wednesday Live in Seoul", "", ["웬즈데이"]),
    ("SIRUP 내한공연 (SIRUP Live in Seoul)", "", ["SIRUP"]),
    ("PhenoMellow 1st SHOWCASE IN SEOUL", "", ["PhenoMellow"]),
    ("MIKOME 1ST RELEASE EVENT", "", ["MIKOME"]),
    ("카리나 네뷸라 크리스마스 와인 콘서트, 메리 카리나 네뷸라", "", ["카리나 네뷸라"]),
    ("신촌블루스 40+1 콘서트: Blues for Blues", "", ["신촌블루스"]),
    ("아묻따밴드 쇼케이스 콘서트 [대학로]", "", ["아묻따밴드"]),
    ("이유엔밴드 크리스마스 기념공연: Joy to the world", "", ["이유엔밴드"]),
    ("현진영 감금콘서트 광복절특사 맛보기: 현진영 콘서트 [김해]", "", ["현진영"]),
    ("밴드 히미츠 연말 콘서트: 끝나지 않는 세트리스트", "", ["히미츠"]),                # '밴드 A 콘서트'
    ("롤링 30주년 기념 공연, 톡식 (TOXIC) & 더 픽스 (THE FIX) 콘서트", "롤링홀", ["톡식 (TOXIC)", "더 픽스 (THE FIX)"]),
    ("ANOHRTS & ANTARES MINI CONCERT", "", ["ANOHRTS", "ANTARES"]),
    # 콜론 뒤 목록 'A, B 콘서트' · 'A, B 합동 공연'
    ("월요일요일: 칵투스, Divin 콘서트", "", ["칵투스", "Divin"]),
    ("2026 송년: 해서웨이, 소음발광 합동 공연", "", ["해서웨이", "소음발광"]),
    # 이름이 아닌 것 — 아무것도 뽑지 않음
    ("만원재즈, 그루브 잼세션", "", []),
    ("Atelier FES vol.8", "", []),
    ("AZITO PLAY: 가을 데이트 룩", "", []),
    ("IDOL PALETTE Vol.65 설날", "", []),
    ("제70회 라이브 클럽 데이", "", []),
    ("Jazzy Chirstmas [성수]", "", []),
    ("제23회 자라섬재즈페스티벌", "", []),
    ("Darklight X DNB SEOUL presents, DILLINJA at Cakeshop", "", []),
    ("NGL x Undercity presents, WHO RUNS THE WORLD?", "", []),
    ("KOREA x JAPAN EXCHANGE CONCERT: 플레이리스트 와와 vol.2", "", []),
    ("제11회 본스타 잠실송파 음악학부 정기공연: BORN TO BE BEST CONCERT", "", []),
    ("비원뮤직홀 로맨틱 시리즈, 마티네 콘서트: 재즈가 있는 로비", "", []),
    ("그루브 재즈데이, 편안하게 즐기는 캐주얼 재즈콘서트 (5월)", "", []),
    ("롤링 31주년 기념공연, STUDIO WE: LIVE #7 everyONE’s WEsh", "롤링홀", []),
    ("브라운티거 밴드 EP앨범: 혼종 발매 콘서트", "", []),
    ("월요일요일, 현서, 올잉쉽, 아스라이 콘서트", "", ["아스라이"]),            # 콜론 없는 쉼표 목록은 마지막만
    ("TONE STUDIO LIVE, blah", "", []),
    # 2차 표본(실제 결과 40개 확인)에서 나온 틀림
    ("크랙샷 팬 콘서트: MERRY CRACKSHOW", "", ["크랙샷"]),
    ("6th MUROUND LIVE CONCERT", "", ["MUROUND"]),
    ("ILLUVAN NEW ALBUM RELEASE LIVE: ASCENDING (일루반 1st EP 발매기념 쇼", "", ["ILLUVAN"]),
    ("경기팝스앙상블, 팝스 콘서트 [파주]", "", []),
    ("극아타의 극단적인 실험실 Vol.2, 雷虎: 번개같은 공연", "", []),
    ("본스타일산캠퍼스 정기공연: 본스타 본보기 MUSIC CONCERT", "", []),
    # 3차 표본
    ("신해철 트리뷰트 콘서트, 해에게서 그대에게", "", []),                      # 헌정 공연 = 그 팀이 서는 공연 아님
    ("솔지 소극장 콘서트: Our Memory", "", ["솔지"]),
    ("이덕구 하계 콘서트: 야인 이덕구", "", ["이덕구"]),
    ("경이로운 금요일: Headbanger Week with 더크래커 X 라펠코프", "", ["더크래커", "라펠코프"]),
    ("패밀리 재즈 콘서트: 재즈로 듣는 지브리 & 디즈니 OST [대구]", "", []),
    ("지하아이돌 정기 공연, 주간 아이돌점프 vol.4", "", []),
    ("BGM 콘서트", "", []),
    ("New Wave K-pop Showcase", "", []),
    ("클래시카 서울 기획공연, 제4회 루 피아노 콘서트: 너에게 루 가는 길", "", []),
    ("브로콜리너마저 장기 공연: 이른 열대야 [부산]", "", ["브로콜리너마저"]),
    ("NOISE x R.ef 콜라보레이션 콘서트: 노꽝쇼", "", ["NOISE", "R.ef"]),
    ("NAAKYEUM's Live Concert, New Begnning from the memories", "", ["NAAKYEUM"]),
    # 4차 표본(2026-11-29, 대형 공연 포함 30개 중 틀림 13)
    ("V.O.S 전국투어 콘서트: 동창회 [부산]", "", ["V.O.S"]),
    ("데뷔 60주년 기념공연, 남진 전국투어 콘서트 [청주]", "", ["남진"]),
    ("이무진 전국투어 콘서트, 겨울 인사: From Winter [고양]", "", ["이무진"]),
    ("부활 장성 콘서트 [장성]", "", ["부활"]),                                   # 끝 [지역]과 같은 낱말은 이름이 아님
    ("윤태경, 윤희찬의 티키타카 콘서트", "", ["윤희찬"]),                           # 'A의 B 콘서트' → A
    ("김현수 x 이벼리 수채화 콘서트: 여름 스케치", "", ["김현수", "이벼리"]),
    ("NEKIRU X LuciDreaM 2MAN LIVE", "", ["NEKIRU", "LuciDreaM"]),
    ("전자음악가 김도언 공연: LIGHT MUSIC NIGHT", "", ["김도언"]),
    ("안산중앙신협 맞춤형 공연 [안산]", "", []),
    # 5차 표본 — 시리즈·방송·기획사 이름
    ("가을 안치환 콘서트: 가을을 노래하다", "", ["안치환"]),
    ("19시 야민락 콘서트 [세종]", "", []),
    ("쎄시봉: The Last Concert [부산]", "", []),
    ("먼데이프로젝트 X 숲세권 MONDAY: SOOP, 택우 단독 콘서트", "", ["택우"]),
    ("홍경민 매달리스트 콘서트 SEASON 2 (4월)", "", ["홍경민"]),
    ("어슬렁 어슬렁 콘서트, #여름: 유다빈밴드", "", []),
    ("미스트롯4 전국투어 콘서트: 트롯으로 세상을 홀려라 [대전]", "", []),
    ("SN Talent Showcase Concert [성남]", "", []),
    ("잭킹콩 새해 단독 콘서트, JKC NEW YEAR: UNISON", "", ["잭킹콩"]),
    ("Tuesday Beach Club EP 발매 기념 단독 콘서트: Color", "", []),   # 'club' 은 콘서트 이름 일반 낱말 — '단독' 규칙(collect_kopis)이 잡음
    ("Live in SETi Vol.12 & 13 (종일권)", "", []),
]


class AnswerKeyTest(unittest.TestCase):
    def test_answer_key(self):
        wrong = []
        for title, venue, want in ANSWER_KEY:
            got = [n for n, _ in tn.title_team_names(title, venue)]
            if got != want:
                wrong.append(f"{title!r}: 기대 {want} · 결과 {got}")
        self.assertEqual(wrong, [])

    def test_basis_labels(self):
        self.assertEqual(tn.title_team_names("A팀 X B팀")[0][1], "title_pair")
        self.assertEqual(tn.title_team_names("네미시스 라이브 콘서트")[0][1], "title_concert")
        self.assertEqual(tn.title_team_names("송년: 해서웨이, 소음발광 합동 공연")[0][1], "title_list")


class NameShapeTest(unittest.TestCase):
    def test_rejects_generic_and_long(self):
        for bad in ("연말 재즈", "Vol.3", "123", "a", "편안하게 즐기는 캐주얼", "본스타 잠실송파 음악학부", "presents"):
            self.assertFalse(tn.name_like(bad), bad)
        for good in ("해리빅버튼", "오아!", "The Hidden Elephant", "O.A.Be", "시나 쓰는 앨리스"):
            self.assertTrue(tn.name_like(good, pair=True), good)

    def test_venue_prefix_dropped(self):
        self.assertTrue(tn.is_venue_name("롤링", "롤링홀"))
        self.assertTrue(tn.is_venue_name("문화정원아트홀", "문화정원 아트홀"))
        self.assertFalse(tn.is_venue_name("가리온", "롤링홀"))


if __name__ == "__main__":
    unittest.main()
