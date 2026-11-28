# KOPIS 공연시설 ↔ 공연장 목록 짝 (2026-11-29)

`python3 scripts/kopis_venues.py` 가 만듦. KOPIS(공연예술통합전산망) 공연시설 정보의 객석 수·주소·좌표를 `config/venues_kr.json` 공연장과 이름·주소로 짝지은 목록. high 만 `--apply` 로 빈 칸(수용 인원·좌표)에 채운다.
출처: (재)예술경영지원센터 공연예술통합전산망(www.kopis.or.kr)

- 공연장 410곳 중 짝 high 130곳 · medium 104곳
- 적용(빈 칸 채움) 31곳: 수용 인원 29곳, 좌표 2곳

## high

| 공연장 | KOPIS 시설 | 객석 | KOPIS 주소 | 근거 |
|---|---|---|---|---|
| 315아트센터 | [3.15아트센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000877) |  | 경상남도 창원시 마산회원구 삼호로 135 (양덕동) | 이름·도로명 주소 같음 |
| A.O.R | [클럽 A.O.R(All Of Rock)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002303) | 70 | 서울특별시 마포구 와우산로 156 (서교동) | 이름·도로명 주소 같음 |
| BOLERO | [볼레로](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004400) |  | 서울특별시 용산구 이태원로 220 (한남동) | 이름·도로명 주소 같음 |
| Bender | [CLUB bender(클럽 벤더)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002090) |  | 서울특별시 마포구 와우산로14길 4 (상수동) 지하1층 | 이름·도로명 주소 같음 |
| CJ아지트 광흥창 | [CJ아지트 광흥창](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000082) | 250 | 서울특별시 마포구 창전로 14 (신정동) CJ아지트 | 이름·도로명 주소 같음 |
| Cafe PPnF | [Cafe PPnF](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002066) | 30 | 서울특별시 종로구 성균관로 87 (명륜1가) | 이름·도로명 주소 같음 |
| Cakeshop | [케이크샵(Cakeshop)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005078) |  | 서울특별시 용산구 이태원로 134 (이태원동) | 이름·도로명 주소 같음 |
| Club FF | [클럽 FF](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002175) | 130 | 서울특별시 마포구 와우산로17길 12 (서교동) | 이름·도로명 주소 같음 |
| Club Sharp | [클럽 샤프](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002721) | 100 | 서울특별시 마포구 동교로 63 (망원동) | 이름·도로명 주소 같음 |
| Club Victim | [CLUB VICTIM](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003903) |  | 서울특별시 마포구 와우산로 53 (상수동) | 이름·도로명 주소 같음 |
| Club 빵 | [라이브클럽 빵](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002946) |  | 서울특별시 마포구 와우산로29길 12(서교동) | 이름·도로명 주소 같음 |
| DGT아트센터 | [DGT 아트센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003882) | 60 | 서울특별시 마포구 독막로 308 (염리동) | 이름·도로명 주소 같음 |
| GB가빈아트홀 | [GB가빈아트홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001832) | 329 | 서울특별시 강남구 삼성로 534 (삼성동) | 이름·도로명 주소 같음 |
| HQ광안 | [HQ광안](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005213) |  | 부산광역시 수영구 광안해변로 237 (민락동) | 이름·도로명 주소 같음 |
| H스테이지 | [H-스테이지](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003003) | 100 | 서울특별시 마포구 와우산로 97(서교동) | 이름·도로명 주소 같음 |
| KBS아레나 | [KBS스포츠월드(아레나)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001589) | 3587 | 서울특별시 강서구 공항대로 376 (화곡동) kbs스포츠월드 | 이름·도로명 주소 같음 |
| MODECi | [클럽 MODECi(모데시)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002293) |  | 서울특별시 마포구 와우산로 64 (상수동) | 이름·도로명 주소 같음 |
| NOL 씨어터 합정 | [NOL 씨어터 합정(구, 신한카드 SOL페이 스퀘어)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000847) |  | 서울특별시 마포구 양화로 45 (서교동, 메세나폴리스) | 이름·도로명 주소 같음 |
| SPACE SODA2002 | [SPACE SODA2002](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003806) | 70 | 서울특별시 마포구 희우정로5길 29 (합정동) | 이름·도로명 주소 같음 |
| XSCALA(엑스칼라) | [XSCALA(엑스칼라)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004693) | 637 | 서울특별시 중구 남대문시장10길 2 (회현동1가) | 이름·도로명 주소 같음 |
| hertz | [Hertz (구.이태원 웨어하우스 베뉴)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004313) |  | 서울특별시 용산구 우사단로14길 21 (이태원동) | 이름·도로명 주소 같음 |
| 감마홀 | [감마홀 [홍대]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005063) |  | 서울특별시 마포구 와우산로21길 19-11 (서교동) | 이름·도로명 주소 같음 |
| 강릉스톤 | [강릉 스톤](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004279) |  | 강원특별자치도 강릉시 중앙시장2길 14 (성남동) | 이름·도로명 주소 같음 |
| 거암아트홀 | [거암아트홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003195) | 144 | 서울특별시 강남구 강남대로 652(신사동) | 이름·도로명 주소 같음 |
| 게토얼라이브 | [게토얼라이브](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002304) | 75 | 서울특별시 성동구 왕십리로 104 (성수동1가) 정일빌딩 | 이름·도로명 주소 같음 |
| 고라니특공대 | [고라니 특공대](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003228) |  | 서울특별시 마포구 토정로 136(상수동) | 이름·도로명 주소 같음 |
| 공상온도 | [공상온도](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002075) | 80 | 서울특별시 마포구 동교로23길 40 (동교동) | 이름·도로명 주소 같음 |
| 구름아래소극장 | [구름아래소극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002033) | 200 | 서울특별시 마포구 와우산로29가길 15 (서교동) | 이름·도로명 주소 같음 |
| 그림라이브하우스 | [그림라이브하우스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005192) | 300 | 서울특별시 서대문구 연희로 14 (창천동) | 이름·도로명 주소 같음 |
| 금사락 | [금사락](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001761) | 200 | 부산광역시 금정구 개좌로 162 (회동동) 예술지구 내 금사락 | 이름·도로명 주소 같음 |
| 긱 라이브 하우스 | [긱라이브하우스 [마포]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003052) | 50 | 서울특별시 마포구 신촌로10길 7(동교동) | 이름·도로명 주소 같음 |
| 꼬뮨 | [꼬뮨(Commune)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002921) |  | 대구광역시 중구 동성로5길 85(삼덕동1가) | 이름·도로명 주소 같음 |
| 남온 제주 | [남온](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005197) |  | 제주특별자치도 서귀포시 남원읍 한신로 515 | 이름·도로명 주소 같음 |
| 네스트나다 | [네스트나다](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001596) | 70 | 서울특별시 마포구 와우산로29길 15 (서교동) 2층 | 이름·도로명 주소 같음 |
| 대구음악창작소 | [대구음악창작소](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001816) | 90 | 대구광역시 남구 중앙대로45길 53 (대명동) | 이름·도로명 주소 같음 |
| 대전음악창작소 | [대전음악창작소](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003372) |  | 대전광역시 중구 대흥로175번길 25(대흥동) | 이름·도로명 주소 같음 |
| 더뮤지션 | [더뮤지션](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002916) |  | 전라북도 전주시 완산구 전주객사3길 35(고사동) | 이름·도로명 주소 같음 |
| 두더지 라이브 홀 | [두더지라이브홀 [전주]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005019) |  | 전북특별자치도 전주시 완산구 덕적골2길 18 (평화동1가) | 이름·도로명 주소 같음 |
| 둘 스튜디오 | [듈스튜디오](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004608) |  | 서울특별시 마포구 잔다리로 20 (서교동) | 이름·도로명 주소 같음 |
| 드림홀 | [드림홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001945) | 150 | 서울특별시 마포구 양화로 64 (서교동) | 이름·도로명 주소 같음 |
| 라이브소극장 락왕 | [락왕](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001926) | 140 | 대구광역시 중구 명덕로 111 (남산동) | 이름·도로명 주소 같음 |
| 라이브앤라우드 | [라이브앤라우드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003096) | 70 | 서울특별시 마포구 동교로 191(동교동) | 이름·도로명 주소 같음 |
| 레드포인트 | [레드포인트](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004748) | 180 | 서울특별시 중구 퇴계로88가길 8 (신당동) | 이름·도로명 주소 같음 |
| 롤링홀 | [롤링홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000073) | 200 | 서울특별시 마포구 어울마당로 35 (서교동) 지하 1층 | 이름·도로명 주소 같음 |
| 마포아트센터 | [마포아트센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000788) |  | 서울특별시 마포구 대흥로20길 28 (대흥동) | 이름·도로명 주소 같음 |
| 맞배집 | [구. 맞배집 (폐관)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002919) |  | 대전광역시 중구 보문로260번길 17(대흥동) | 이름·도로명 주소 같음 |
| 몬스터펍 | [몬스터펍(MonsterPub)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005092) |  | 서울특별시 마포구 와우산로29길 59 (서교동) | 이름·도로명 주소 같음 |
| 무대륙 | [무대륙](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002193) | 150 | 서울특별시 마포구 토정로5길 12 (합정동) | 이름·도로명 주소 같음 |
| 무신사 개러지 | [무신사 개러지 (구. 왓챠홀)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002949) | 144 | 서울특별시 마포구 잔다리로 32(서교동) | 이름·도로명 주소 같음 |
| 문씨어터 | [문기타, 문씨어터 [진주]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003908) |  | 경상남도 진주시 석갑로155번길 17-13 (신안동) | 이름·도로명 주소 같음 |
| 문화비축기지 | [문화비축기지](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002153) |  | 서울특별시 마포구 증산로 87 (성산동) | 이름·도로명 주소 같음 |
| 문화정원아트홀 | [문화정원 아트홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001557) | 194 | 서울특별시 금천구 가산로 61 (독산동) | 이름·도로명 주소 같음 |
| 뮤지트 (충주 음악창작소) | [충주음악창작소](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004176) | 200 | 충청북도 충주시 사직로 140 (문화동) | 이름·도로명 주소 같음 |
| 버찌라이브하우스 | [그린빈 버찌라이브하우스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002472) | 150 | 대전광역시 중구 중교로 40 (대흥동) | 이름·도로명 주소 같음 |
| 베리어스 재즈클럽 | [베리어스 재즈클럽](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002030) | 250 | 대구광역시 수성구 달구벌대로 2881 (연호동) | 이름·도로명 주소 같음 |
| 베짱이홀 | [베짱이홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001838) | 200 | 서울특별시 마포구 독막로15길 3-12 (상수동) | 이름·도로명 주소 같음 |
| 벨롱 | [벨롱](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002060) | 70 | 제주특별자치도 제주시 구좌읍 해맞이해안로 1652 (하도리) | 이름·도로명 주소 같음 |
| 보헤미안 소극장 | [보헤미안 소극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002045) | 100 | 전남광주통합특별시 동구 문화전당로 43 (광산동) | 이름·도로명 주소 같음 |
| 부드러운 직선 | [부드러운 직선](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002298) | 50 | 전남광주통합특별시 북구 호동로 22-1 (중흥동) | 이름·도로명 주소 같음 |
| 비호소 | [비호소](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004479) |  | 대전광역시 중구 충무로 40 (대사동) | 이름·도로명 주소 같음 |
| 사운드마인드 | [사운드마인드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004092) | 60 | 서울특별시 관악구 낙성대로 14 (봉천동) 지하1층 | 이름·도로명 주소 같음 |
| 생기스튜디오 | [생기 스튜디오](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002028) | 70 | 서울특별시 마포구 와우산로 137 (서교동) | 이름·도로명 주소 같음 |
| 서교스퀘어 | [서교스퀘어](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004086) |  | 서울특별시 마포구 양화로 72 (서교동, 서교동 효성 해링턴 타워) | 이름·도로명 주소 같음 |
| 서브라이엇 해방촌 | [서브라이엇 해방촌(SUBRIOT HBC)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004582) |  | 서울특별시 용산구 신흥로7길 1 (용산동2가) | 이름·도로명 주소 같음 |
| 서울 노들섬 라이브하우스 | [노들섬](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002122) |  | 서울특별시 용산구 양녕로 445 (이촌동) | 이름·도로명 주소 같음 |
| 서울스트리밍스테이션 | [서울스트리밍스테이션](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004627) | 20 | 서울특별시 강남구 강남대로110길 51 (역삼동) | 이름·도로명 주소 같음 |
| 세종 음악창작소 누리락 | [세종 음악창작소 누리락](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002784) | 182 | 세종특별자치시 갈매로 387 (어진동) | 이름·도로명 주소 같음 |
| 세종대학교 대양홀 | [세종대학교 대양홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000197) | 3149 | 서울특별시 광진구 능동로 209 (군자동) | 이름·도로명 주소 같음 |
| 세종예술의전당 | [세종예술의전당](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002877) |  | 세종특별자치시 국립박물관로 21(나성동) | 이름·도로명 주소 같음 |
| 세티 라이브홀 | [세티 라이브홀 (SETI LIVE HALL)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004237) |  | 서울특별시 마포구 와우산로21길 31 (서교동) | 이름·도로명 주소 같음 |
| 쇼킹 케이팝 센터 | [쇼킹 케이팝 센터 (ShowKing K-POP Center)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004069) |  | 서울특별시 마포구 월드컵북로54길 25 (상암동) | 이름·도로명 주소 같음 |
| 수상한창고 | [수상한창고](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003365) | 35 | 서울특별시 금천구 금하로24길 7(시흥동) | 이름·도로명 주소 같음 |
| 숲세권 라이브 카인드스퀘어점 | [숲세권 라이브 카인드스퀘어점](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005062) | 120 | 서울특별시 종로구 사직로 8 (교북동) | 이름·도로명 주소 같음 |
| 스테레오북스 | [스테레오북스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003114) |  | 부산광역시 동래구 온천천로453번길 14(안락동) | 이름·도로명 주소 같음 |
| 스튜디오산보 | [스튜디오 산보](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004424) |  | 서울특별시 용산구 서빙고로79가길 32 (동빙고동) | 이름·도로명 주소 같음 |
| 스트레인지 프룻 | [스트레인지 프룻](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002278) |  | 서울특별시 마포구 와우산로29길 64 (서교동) | 이름·도로명 주소 같음 |
| 스페이스 한강 | [스페이스한강](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003254) | 50 | 서울특별시 마포구 와우산로 128(창전동) | 이름·도로명 주소 같음 |
| 스페이스브릭 | [스페이스브릭 (SPACE BRICK)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002813) | 60 | 서울특별시 마포구 잔다리로 31(서교동) | 이름·도로명 주소 같음 |
| 스페이스홍 | [스페이스 홍(구.오아스페이스)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002793) | 100 | 서울특별시 마포구 동교로 144 (서교동) | 이름·도로명 주소 같음 |
| 신도시 | [신도시](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004124) |  | 서울특별시 중구 을지로11길 31 (수표동) | 이름·도로명 주소 같음 |
| 썬더그라운드 | [썬더그라운드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003431) | 49 | 전남광주통합특별시 순천시 연자로 10 (남내동) | 이름·도로명 주소 같음 |
| 씨스퀘어 | [씨스퀘어(C-SQUARE)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004134) | 156 | 서울특별시 강남구 영동대로 326 (대치동) | 이름·도로명 주소 같음 |
| 아양아트센터 | [아양아트센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001169) |  | 대구광역시 동구 효동로2길 24 (효목동) | 이름·도로명 주소 같음 |
| 아지토 라이브 홀 | [아지토 라이브 홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004583) |  | 서울특별시 서대문구 신촌역로 13 (대현동) | 이름·도로명 주소 같음 |
| 어울아트센터 | [어울아트센터(구. 대구북구문예회관)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001178) |  | 대구광역시 북구 구암로 47 (관음동) | 이름·도로명 주소 같음 |
| 언더시티 | [언더시티 (UNDER CITY)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004402) |  | 서울특별시 성동구 성수이로22길 61 (성수동2가) | 이름·도로명 주소 같음 |
| 언드 | [언드 (und)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004269) |  | 경상남도 거제시 거제대로 3734 (옥포동) | 이름·도로명 주소 같음 |
| 얼라이브홀 | [얼라이브홀(구. 크랙홀)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001724) | 200 | 서울특별시 마포구 독막로7길 20 (서교동) 지하1층 | 이름·도로명 주소 같음 |
| 에이치아츠 콘서트홀&스튜디오 | [에이치아츠 (H-Art)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003190) |  | 대구광역시 남구 현충로48길 19(대명동) | 이름·도로명 주소 같음 |
| 엠피엠지 | [엠피엠지](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002622) | 30 | 서울특별시 마포구 서강로 78 (창전동) | 이름·도로명 주소 같음 |
| 연남장 | [연남장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002037) |  | 서울특별시 서대문구 연희로5길 22 (연희동) | 이름·도로명 주소 같음 |
| 예림당아트홀 | [예림당아트홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000168) | 468 | 서울특별시 강남구 언주로 337 (역삼동) | 이름·도로명 주소 같음 |
| 예스24 라이브홀 | [예스24 라이브홀 (구. 악스코리아)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000205) | 1051 | 서울특별시 광진구 구천면로 20 (광장동) | 이름·도로명 주소 같음 |
| 예스24 원더로크홀 | [예스24 원더로크홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003954) | 376 | 서울특별시 서대문구 신촌로 129 (창천동) | 이름·도로명 주소 같음 |
| 오방가르드 | [오방가르드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002241) |  | 부산광역시 남구 용소로7번길 15-1 (대연동) | 이름·도로명 주소 같음 |
| 옥타바리움 라이브홀 | [옥타바리움 라이브홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003892) | 70 | 서울특별시 마포구 와우산로18길 16 (서교동) | 이름·도로명 주소 같음 |
| 올래공연장 | [올래공연장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003451) | 100 | 인천광역시 부평구 경인로1104번길 24 (부개동) | 이름·도로명 주소 같음 |
| 우무지 | [우무지](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004500) | 100 | 서울특별시 마포구 독막로8길 7 (합정동) | 이름·도로명 주소 같음 |
| 우주파 | [우주파 [제주]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005225) | 100 | 제주특별자치도 제주시 탑동로 81 (삼도이동) | 이름·도로명 주소 같음 |
| 울산문화예술회관 | [울산문화예술회관](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000081) |  | 울산광역시 남구 번영로 200 (달동) | 이름·도로명 주소 같음 |
| 웨스트브릿지 라이브홀 | [웨스트브릿지 라이브홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001608) | 160 | 서울특별시 마포구 와우산로25길 6 (서교동) | 이름·도로명 주소 같음 |
| 이들스 | [이들스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003913) | 150 | 서울특별시 종로구 삼일대로 428 (낙원동) | 이름·도로명 주소 같음 |
| 이화여자대학교 삼성홀 | [이화여자대학교 삼성홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001799) | 702 | 서울특별시 서대문구 이화여대길 52 (대현동) | 이름·도로명 주소 같음 |
| 인천아트플랫폼 | [인천아트플랫폼](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001310) |  | 인천광역시 중구 제물량로218번길 3 - 0 인천아트플랫폼 | 이름·도로명 주소 같음 |
| 인터플레이 | [인터플레이 [대전]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002318) | 80 | 대전광역시 서구 대덕대로162번길 11 (갈마동) | 이름·도로명 주소 같음 |
| 인피니티클럽 | [인피니티클럽 (1nfinity club)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004435) |  | 서울특별시 서대문구 연세로7안길 34-3 (창천동) | 이름·도로명 주소 같음 |
| 일지아트홀 | [일지아트홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000226) | 240 | 서울특별시 강남구 선릉로 806 (청담동) 킹콩빌딩 지하2층 | 이름·도로명 주소 같음 |
| 작은공연장 단 | [작은공연장 단](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001625) | 100 | 강원도 강릉시 경강로2046번길 5 (명주동) | 이름·도로명 주소 같음 |
| 재즈클럽 그루브 | [재즈클럽 그루브](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002228) | 70 | 서울특별시 서초구 신반포로47길 52 (잠원동) | 이름·도로명 주소 같음 |
| 제이에스아트홀&뮤직바 | [JS 아트홀 (JS ART HALL) [서울 양천]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004349) |  | 서울특별시 양천구 등촌로 36 (목동) | 이름·도로명 주소 같음 |
| 제주대학교 아라뮤즈홀 | [제주대학교 아라뮤즈홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000398) | 448 | 제주특별자치도 제주시 제주대학로 102 (아라일동) | 이름·도로명 주소 같음 |
| 주말극장 | [주말극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003053) |  | 서울특별시 영등포구 도림로126길 1(문래동3가) | 이름·도로명 주소 같음 |
| 채널1969 | [채널 1969](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002038) | 150 | 서울특별시 마포구 연희로 35 (연남동) | 이름·도로명 주소 같음 |
| 카페 언플러그드 홍대점 | [카페 언플러그드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002183) | 60 | 서울특별시 마포구 와우산로33길 26 (서교동) | 이름·도로명 주소 같음 |
| 코리아블루스씨어터 | [코리아블루스씨어터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002101) | 50 | 서울특별시 용산구 청파로45길 5 (청파동3가) | 이름·도로명 주소 같음 |
| 클럽 벨포스 | [클럽 벨포스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005187) |  | 부산광역시 부산진구 서전로10번길 61 (부전동) | 이름·도로명 주소 같음 |
| 클럽 온에어 | [클럽온에어](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002896) |  | 서울특별시 마포구 잔다리로 44(서교동) | 이름·도로명 주소 같음 |
| 클럽 프리버드 | [클럽 프리버드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003352) |  | 서울특별시 마포구 와우산로17길 19-22(서교동) | 이름·도로명 주소 같음 |
| 클럽 헤비 | [클럽헤비](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002239) | 100 | 대구광역시 남구 현충로 244 (대명동) | 이름·도로명 주소 같음 |
| 클럽일마레 | [클럽 일마레](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003844) |  | 서울특별시 마포구 포은로 75 (망원동) | 이름·도로명 주소 같음 |
| 톤스튜디오 서울 | [톤스튜디오 서울](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001975) | 39 | 서울특별시 마포구 성미산로 64-5 (성산동) | 이름·도로명 주소 같음 |
| 파라다이스시티 | [파라다이스시티](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001841) |  | 인천광역시 중구 영종해안남로321번길 186 (운서동) | 이름·도로명 주소 같음 |
| 폼텍 웍스홀 | [폼텍웍스홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002032) | 100 | 서울특별시 마포구 잔다리로3길 34 (서교동) | 이름·도로명 주소 같음 |
| 푸르지오아트홀 | [푸르지오아트홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002246) | 280 | 서울특별시 중구 을지로 170 (을지로4가) | 이름·도로명 주소 같음 |
| 프리즘홀 | [프리즘홀 (프리즘플러스)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002127) | 120 | 서울특별시 마포구 양화로12길 6 (서교동) | 이름·도로명 주소 같음 |
| 플랫폼창동61 | [플랫폼 창동 61 (폐관)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001583) | 150 | 서울특별시 도봉구 마들로11길 74 (창동) | 이름·도로명 주소 같음 |
| 현대카드 언더스테이지 | [현대카드 언더스테이지](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001826) |  | 서울특별시 용산구 이태원로 246 (한남동) | 이름·도로명 주소 같음 |
| 후로기오피스 | [후로기오피스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005212) |  | 전북특별자치도 전주시 완산구 전주객사3길 62 (고사동) | 이름·도로명 주소 같음 |
| 후즈하우스 | [누구의 집](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004312) |  | 인천광역시 남동구 인주대로591번길 32 (구월동) | 이름·도로명 주소 같음 |
| 흰물결아트센터 | [흰물결아트센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000810) |  | 서울특별시 서초구 반포대로 150 (서초동) | 이름·도로명 주소 같음 |

## medium

| 공연장 | KOPIS 시설 | 객석 | KOPIS 주소 | 근거 |
|---|---|---|---|---|
| 2.28기념중앙공원 | [2.28기념중앙공원](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003153) |  | 대구광역시 중구 동성로2길 80(공평동) | 이름·시·도만 같음 |
| ASTRA Live | [아스트라홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004646) | 150 | 서울특별시 마포구 동교로22길 14 (서교동) | 주소만 같음(이름 다름) |
| Dive Records | [파브릭 서울(Fabrik Seoul)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004727) | 20 | 서울특별시 중구 을지로14길 16-3 (을지로3가) | 주소만 같음(이름 다름) |
| EBS 스페이스 공감 | [EBS 스페이스홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004680) |  | 경기도 고양시 일산동구 한류월드로 281 (장항동) | 주소만 같음(이름 다름) |
| H.O.Ë | [클럽 FF](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002175) | 130 | 서울특별시 마포구 와우산로17길 12 (서교동) | 주소만 같음(이름 다름) |
| Hukez | [후케즈](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003016) | 100 | 서울특별시 영등포구 경인로 715(문래동2가) | 주소만 같음(이름 다름) |
| KBS 부산홀 | [KBS홀 [부산]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001074) | 2847 | 부산광역시 수영구 수영로 429 (남천동 63) KBS부산방송총국 | 주소만 같음(이름 다름) |
| KINTEX | [킨텍스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001910) |  | 경기도 고양시 일산서구 킨텍스로 217-60 (대화동) | 주소만 같음(이름 다름) |
| KSPO DOME | [고척스카이돔](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001901) | 16744 | 서울특별시 구로구 경인로 430 (고척동) | 주소만 같음(이름 다름) |
| KT&G 상상마당 대치 아트홀 | [KT&G 상상마당 대치아트홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000052) | 422 | 서울특별시 강남구 영동대로 416 (대치동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| KT&G 상상마당 부산 | [KT&G 상상마당 라이브홀 [부산]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002785) |  | 부산광역시 부산진구 서면로 39 (부전동) | 주소만 같음(이름 다름) |
| KT&G 상상마당 부산 3층 라이브홀 | [KT&G 상상마당 라이브홀 [부산]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002785) |  | 부산광역시 부산진구 서면로 39 (부전동) | 주소만 같음(이름 다름) |
| KT&G 상상마당 춘천 | [KT&G 상상마당 [춘천]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001409) |  | 강원도 춘천시 스포츠타운길399번길 25 (삼천동) | 주소만 같음(이름 다름) |
| KT&G 상상마당 홍대 라이브홀 | [KT&G 상상마당 라이브홀 [마포]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000328) |  | 서울특별시 마포구 어울마당로 65 (서교동) | 주소만 같음(이름 다름) |
| LG아트센터 | [구. LG아트센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000002) | 1211 | 서울특별시 강남구 논현로 508 (역삼동) | 주소만 같음(이름 다름) · 후보 2곳 |
| SMALL FRY | [스몰프라이(SMALL FRY)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005180) |  | 서울특별시 중구 장충단로 179 (장충동1가) | 주소만 같음(이름 다름) |
| THILA | [틸라 그라운드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003760) |  | 서울특별시 마포구 토정로9길 2 (상수동) | 주소만 같음(이름 다름) |
| TILT | [틸트(TILT)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004588) |  | 서울특별시 마포구 연희로1길 10 (동교동) | 주소만 같음(이름 다름) |
| 경남음악창작소 뮤지시스 | [김해문화의전당](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001170) |  | 경상남도 김해시 김해대로 2060 (내동) | 주소만 같음(이름 다름) |
| 고고스2 | [클럽 고고스2 (폐관)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002614) |  | 서울특별시 마포구 와우산로 63 (서교동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 고양시 별모래극장 | [고양어울림누리](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000819) |  | 경기도 고양시 덕양구 어울림로 33 (성사동) | 주소만 같음(이름 다름) |
| 공간 겟츠 | [공간 겟츠](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003755) | 200 | 부산광역시 부산진구 서면로 4 (부전동) | 이름·시·도만 같음 |
| 공공일클럽 | [001라이브홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005157) |  | 서울특별시 마포구 월드컵로 140 (성산동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 광주북구문화센터 | [북구문화센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002769) |  | 전남광주통합특별시 북구 하서로 299 (양산동) | 주소만 같음(이름 다름) |
| 광주음악창작소 | [광주음악산업진흥센터(광주음악창작소)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002110) | 200 | 전남광주통합특별시 남구 사직길 17 (사동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 구례자연드림파크 | [구례자연드림파크](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003597) |  | 전남광주통합특별시 구례군 용방면 용산로 107-66 | 이름·시·도만 같음 |
| 구름속에커피집 | [구름아래소극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002033) | 200 | 서울특별시 마포구 와우산로29가길 15 (서교동) | 주소만 같음(이름 다름) |
| 김대중컨벤션센터 | [김대중컨벤션센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001918) |  | 전남광주통합특별시 서구 상무누리로 30 (치평동) | 이름·시·도만 같음 |
| 꿈빛극장 | [성북미디어문화마루 꿈빛극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002770) | 323 | 서울특별시 성북구 길음로7길 20 (길음동) | 주소만 같음(이름 다름) |
| 난지한강공원 | [난지한강공원](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001592) |  | 서울특별시 마포구 한강난지로 162 (상암동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 달서아트센터 청룡홀 | [달서아트센터 (구. 웃는얼굴아트센터)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000183) |  | 대구광역시 달서구 문화회관길 160 (장기동) | 주소만 같음(이름 다름) |
| 더 마스카니 | [더 마스카니](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005080) |  | 서울특별시 마포구 와우산로15길 29 (서교동) | 이름·시·도만 같음 |
| 더클리프 | [더클리프](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003494) | 50 | 제주특별자치도 서귀포시 중문관광로 154-27 (색달동) | 이름·시·도만 같음 |
| 도킹어라운드 | [듈스튜디오](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004608) |  | 서울특별시 마포구 잔다리로 20 (서교동) | 주소만 같음(이름 다름) |
| 드림씨어터 라이브홀 | [드림씨어터 라이브홀 [서울 노원]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004753) |  | 서울특별시 노원구 동일로239길 53 (상계동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 딥슬립커피 | [딥슬립커피](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003528) | 100 | 부산광역시 수영구 수영로 663 (광안동) | 이름·시·도만 같음 |
| 라디오가가 | [라디오가가홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002128) | 130 | 서울특별시 마포구 양화로11길 54 (서교동) | 주소만 같음(이름 다름) |
| 라움프라다바코 | [라움프라다바코](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002703) | 100 | 부산광역시 수영구 광안해변로370번길 9-8 (민락동) | 이름·시·도만 같음 |
| 락캠프 | [라이브클럽 락캠프](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002662) | 150 | 인천광역시 부평구 길주로 547 (갈산동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 락클럽 Bar 레드제플린 | [클럽 레드제플린 [대구]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004298) |  | 대구광역시 남구 명덕로 102 (대명동) | 주소만 같음(이름 다름) |
| 러스틱재즈 | [러스틱재즈](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003869) |  | 서울특별시 마포구 망원로 74 (망원동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 로얄앵커 | [로얄앵커 [울산]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005134) |  | 울산광역시 중구 문화의거리 9 (성남동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 롤러코스터 | [라이브홀 롤러코스터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005082) |  | 서울특별시 마포구 동교로 147 (서교동) | 주소만 같음(이름 다름) |
| 마포 뮤지스탕스 (마포 음악창작소) | [서울마포음악창작소(구.뮤지스땅스)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001628) | 50 | 서울특별시 마포구 마포대로 238 (아현동) 지하 | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 명화 라이브홀 | [명화라이브홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003645) | 962 | 서울특별시 영등포구 버드나루로 30 (영등포동2가) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 모래내 극락 | [극락](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004430) |  | 서울특별시 서대문구 수색로4길 7 (남가좌동) | 주소만 같음(이름 다름) |
| 몽향 라이브홀 | [복합문화공간 몽향](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002379) | 100 | 서울특별시 서대문구 연세로5다길 10 (창천동) | 주소만 같음(이름 다름) |
| 무대륙B | [무대륙](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002193) | 150 | 서울특별시 마포구 토정로5길 12 (합정동) | 주소만 같음(이름 다름) |
| 무사이 극장 | [무사이 극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004258) |  | 부산광역시 북구 금곡대로324번길 43 (화명동, 우신아파트) | 이름·시·도만 같음 |
| 뮤즈라이브 | [올림픽공원](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001247) | 237 | 서울특별시 송파구 올림픽로 424 올림픽공원 (방이동) | 주소만 같음(이름 다름) |
| 미예랑소극장 | [미예랑소극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001891) | 80 | 제주특별자치도 제주시 중앙로 72 (이도일동) | 이름·시·도만 같음 |
| 바이널 언더그라운드 소극장 | [더 바이널 언더그라운드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002273) | 50 | 부산광역시 남구 수영로322번길 32 (대연동) | 주소만 같음(이름 다름) |
| 벨로주 망원 | [벨로주 [망원]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002027) | 65 | 서울특별시 마포구 포은로 117 (망원동) | 주소만 같음(이름 다름) |
| 벨로주 홍대 | [벨로주 [망원]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002027) | 65 | 서울특별시 마포구 포은로 117 (망원동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) · 후보 2곳 |
| 벨르 | [Vel.R 벨르 (구. 벨로주 [홍대])](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002035) | 123 | 서울특별시 마포구 잔다리로 46 (서교동) | 주소만 같음(이름 다름) |
| 복합문화공간 에무 | [복합문화공간에무](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001645) |  | 서울특별시 종로구 경희궁1가길 7 (신문로2가) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 부평아트센터 달누리극장 | [부평아트센터](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000216) |  | 인천광역시 부평구 아트센터로 166 (십정동) | 주소만 같음(이름 다름) |
| 블루스퀘어 | [블루스퀘어](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000031) |  | 서울특별시 용산구 이태원로 294 (한남동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 살롱 문보우 | [살롱 문보우](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002040) | 80 | 서울특별시 마포구 잔다리로 113 (서교동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 서강대학교 메리홀 대극장 | [서강대 메리홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001216) |  | 서울특별시 마포구 백범로 35 서강대학교 | 주소만 같음(이름 다름) |
| 세종중앙공원 도시축제마당 | [세종중앙공원](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003527) |  | 세종특별자치시 중앙공원로 60 (세종동) | 주소만 같음(이름 다름) |
| 숏서킷 | [숏서킷](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002913) |  | 서울특별시 용산구 원효로 187(원효로2가) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 수원SK아트리움 대공연장 | [수원SK아트리움](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001438) |  | 경기도 수원시 장안구 이목로 24-25 (정자동) | 주소만 같음(이름 다름) |
| 숲세권 | [주말극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003053) |  | 서울특별시 영등포구 도림로126길 1(문래동3가) | 주소만 같음(이름 다름) · 후보 2곳 |
| 스튜디오로그 | [스튜디오로그](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002267) | 50 | 서울특별시 서대문구 증가로 43-1 (연희동) 101호 | 이름·시·도만 같음 |
| 스팀펑크락 | [스팀펑크락 라이브펍](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005052) |  | 서울특별시 서대문구 연세로9길 13 (창천동) | 주소만 같음(이름 다름) |
| 신한pLay 스퀘어 라이브홀 | [NOL 씨어터 합정(구, 신한카드 SOL페이 스퀘어)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000847) |  | 서울특별시 마포구 양화로 45 (서교동, 메세나폴리스) | 주소만 같음(이름 다름) |
| 아로아로홀 | [아로아로홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003857) |  | 서울특별시 마포구 월드컵로 41-1 (합정동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 아차산로5길 24-14 | [동원아이피](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005086) |  | 서울특별시 성동구 아차산로5길 24-14 (성수동2가) | 주소만 같음(이름 다름) |
| 안동문화관광단지 | [안동 문화관광단지](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002842) |  | 경상북도 안동시 관광단지로 327(성곡동) | 이름·시·도만 같음 |
| 언플러그드 라운지 | [네스트나다](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001596) | 70 | 서울특별시 마포구 와우산로29길 15 (서교동) 2층 | 주소만 같음(이름 다름) · 후보 2곳 |
| 에반스라운지 | [에반스라운지(폐관)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002131) | 120 | 서울특별시 마포구 독막로 9 (합정동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 연남스페이스 | [연남스페이스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003185) | 280 | 서울특별시 마포구 성미산로22길 16(연남동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 올림픽공원 올림픽홀 | [올림픽공원](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001247) |  | 서울특별시 송파구 올림픽로 424 올림픽공원 (방이동) | 주소만 같음(이름 다름) |
| 용산아트홀 대극장미르 | [용산아트홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000793) |  | 서울특별시 용산구 녹사평대로 150(이태원동 34-87) | 주소만 같음(이름 다름) |
| 우주정거장 | [홍대우주정거장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002849) |  | 서울특별시 마포구 와우산로29길 16(서교동) | 주소만 같음(이름 다름) |
| 유기체 | [유기체](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004042) |  | 부산광역시 부산진구 서전로46번길 10-7 (전포동) | 이름·시·도만 같음 |
| 인천노크 | [노크 클럽(KNOCK CLUB)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003146) |  | 인천광역시 미추홀구 숙골로95번길 25(도화동) | 주소만 같음(이름 다름) |
| 인천맥주호랑이 | [인천아트플랫폼](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001310) | 40 | 인천광역시 중구 제물량로218번길 3 - 0 인천아트플랫폼 | 주소만 같음(이름 다름) |
| 인천여관X루비살롱 | [인천여관1965](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004324) |  | 인천광역시 중구 신포로31번길 20 (관동3가) | 주소만 같음(이름 다름) · 후보 3곳 |
| 인터플레이 부산 | [인터플레이 [부산]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002317) | 100 | 부산광역시 금정구 금정로 89 (장전동) | 주소만 같음(이름 다름) |
| 재미공작소 | [재미공작소](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002058) | 25 | 서울특별시 영등포구 도림로 428-1 (문래동3가) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 재즈클럽 에반스 | [클럽 고고스2 (폐관)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002614) |  | 서울특별시 마포구 와우산로 63 (서교동) | 주소만 같음(이름 다름) · 후보 4곳 |
| 전람회의 그림 | [전람회의그림](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002287) |  | 부산광역시 금정구 금강로 280 (장전동) | 이름·시·도만 같음 |
| 정동극장 | [국립정동극장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000006) |  | 서울특별시 중구 정동길 43 (정동) | 주소만 같음(이름 다름) |
| 제임스레코드 사운드가든 | [제임스레코드](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004506) |  | 대구광역시 중구 동성로3길 104-14 (공평동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 중구 문화의전당 함월홀 | [울산중구문화의전당](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001328) |  | 울산광역시 중구 종가로 405 (성안동) | 주소만 같음(이름 다름) |
| 지직 | [지직공연장](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC003871) |  | 충청북도 청주시 상당구 사직대로 338 (서문동) | 주소만 같음(이름 다름) |
| 처치 앤 댄스홀 | [처치앤댄스홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004378) |  | 대전광역시 중구 대흥로139번길 38 (대흥동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 카세트 스튜디오 | [카세트 스튜디오](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004211) | 8 | 서울특별시 마포구 성미산로 52 (성산동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 카페 몰입 | [금사락](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001761) | 200 | 부산광역시 금정구 개좌로 162 (회동동) 예술지구 내 금사락 | 주소만 같음(이름 다름) |
| 컨벤트 | [컨벤트펍 (The convent Live Pub)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001907) |  | 서울특별시 마포구 와우산로17길 19-22 (서교동) | 주소만 같음(이름 다름) · 후보 2곳 |
| 클럽 딥퍼플 | [딥퍼플](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004911) |  | 서울특별시 서대문구 연세로7안길 34-6 (창천동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 클럽 스틸페이스 | [클럽 스틸페이스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002048) | 1500 | 서울특별시 마포구 잔다리로 10 (서교동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 클럽 에반스 | [클럽 에반스](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004476) | 20 | 서울특별시 마포구 와우산로 63 (서교동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 클럽 인디 제주 | [인디 [제주]](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004967) |  | 제주특별자치도 제주시 광양11길 10 (이도이동) | 주소만 같음(이름 다름) |
| 톤스튜디오 | [톤스튜디오 서울](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001975) | 39 | 서울특별시 마포구 성미산로 64-5 (성산동) | 주소만 같음(이름 다름) |
| 트라이보울 | [트라이보울](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001696) |  | 인천광역시 연수구 인천타워대로 250 (송도동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 퍼플노이즈 라이브홀 | [퍼플노이즈 라이브홀](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC004916) | 160 | 서울특별시 서초구 효령로31길 28 (방배동) | 이름·시·도·구·군 같음(도로명 주소는 다르거나 모름 — 다른 지점일 수 있음) |
| 포항문화예술회관 소공연장 | [포항문화예술회관](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001191) |  | 경상북도 포항시 남구 희망대로 850 (대도동) | 주소만 같음(이름 다름) |
| 프리즘플러스 | [프리즘홀 (프리즘플러스)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC002127) | 120 | 서울특별시 마포구 양화로12길 6 (서교동) | 주소만 같음(이름 다름) |
| 한국소리문화의전당 연지홀 | [한국소리문화의전당](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC000477) |  | 전라북도 전주시 덕진구 소리로 31 (덕진동1가) 소리문화전당 | 주소만 같음(이름 다름) |
| 허밋 | [허밋](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC005122) |  | 서울특별시 마포구 양화로6길 27 (서교동) | 이름·시·도만 같음 |
| 홍대 플렉스라운지 | [플렉스라운지 (구. 스테이라운지, 구. 인디팍)](https://kopis.or.kr/por/db/prfplc/prfplcView.do?menuId=MNU_00021&mt10Id=FC001224) | 150 | 서울특별시 마포구 양화로 100-10 (서교동) | 주소만 같음(이름 다름) |

