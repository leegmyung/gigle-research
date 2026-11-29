# 공연장별 공연 기록 출처 · 인스타 공지 점검 (2026-11-29)

사용자 피드백 'KOPIS에 너무 의존하지 마, 인스타 공연장 데이터도 충분히 활용' 점검. 만든 스크립트: `scripts/venue_sources.py` (숫자는 랩 데이터 기준 — 전체 적재 전이면 아래 '고친 것'은 아직 안 반영).

## 1. 출처 표

- 공연 기록이 있는 공연장 1049곳. 출처별 공연장 수: 인디스트릿 276 · 인디고 127 · 인스타 72 · KOPIS 774 · 지역 63 · 상상마당 10
- KOPIS 에만 기록이 있는 공연장 638곳 · 인스타 기록이 있는 공연장 72곳(인스타에만 29곳)
- 공연장 칸이 '@계정'으로 남아 어느 공연장인지 모르는 공연 줄: 인스타 857

공연 밤이 많은 40곳 (같은 날 여러 팀 = 1밤):

| 공연장 | 인디스트릿 | 인디고 | 인스타 | KOPIS | 지역 | 상상마당 |
|---|---:|---:|---:|---:|---:|---:|
| Club 빵 | 1188 | 64 | · | 3 | · | · |
| Club FF | 811 | 139 | 4 | · | · | · |
| 롤링홀 | 328 | 48 | 3 | 221 | 1 | · |
| 카페 언플러그드 홍대점 | 493 | 85 | 2 | 18 | · | · |
| KT&G 상상마당 홍대 라이브홀 | 89 | 17 | 3 | 90 | 1 | 347 |
| 오방가르드 | 388 | 15 | 7 | 5 | 15 | · |
| A.O.R | 350 | 43 | · | 1 | · | · |
| 무신사개러지 | 268 | 13 | 7 | 76 | · | · |
| 언플러그드 라운지 | 304 | 46 | 5 | 5 | · | · |
| 네스트나다 | 360 | · | · | · | · | · |
| 펫사운즈 | 336 | 3 | 2 | · | · | · |
| Club Victim | 212 | 99 | · | 3 | · | · |
| 프리즘홀 | 248 | 2 | · | 21 | 1 | · |
| Bender | 255 | · | 8 | 7 | · | · |
| 우주정거장 | 242 | 21 | · | 1 | · | · |
| 구름아래소극장 | 115 | 2 | · | 117 | · | · |
| 클럽 온에어 | 56 | 3 | 1 | 171 | · | · |
| KT&G 상상마당 부산 3층 라이브홀 | 34 | 12 | · | 57 | 25 | 96 |
| 우무지 | 45 | 75 | · | 99 | · | · |
| 스페이스 한강 | 163 | 36 | · | 12 | · | · |
| 벨르 | 39 | 26 | · | 129 | · | · |
| 카페 아이다호 | 189 | · | · | · | · | · |
| 살롱문보우 | 138 | 2 | · | 42 | · | · |
| 스트레인지 프룻 | 112 | 52 | · | 4 | 1 | · |
| 생기스튜디오 | 78 | 64 | 11 | 15 | · | · |
| Hukez | 129 | 28 | · | 9 | · | · |
| 채널1969 | 94 | 64 | · | 4 | · | · |
| 클럽 프리버드 | 23 | 109 | · | 5 | 1 | · |
| 공상온도 | 66 | 24 | · | 42 | · | · |
| 고인물 | 125 | · | · | · | · | · |
| 클럽헤비 | 109 | 3 | 4 | 4 | 1 | · |
| CJ아지트 광흥창 | 24 | 5 | · | 92 | · | · |
| 클럽샤프 | 72 | 36 | 8 | · | · | · |
| 언플러그드 신촌점 | 108 | · | · | · | · | · |
| 언드 | 90 | 15 | · | 1 | · | · |
| 수상한 창고 | 68 | 2 | · | 28 | · | · |
| 숲세권 | · | 4 | · | 91 | · | · |
| 웨스트브릿지 라이브홀 | 34 | 2 | · | 50 | · | · |
| 서브라이엇 해방촌 | 77 | · | 7 | 1 | · | · |
| 예스24 원더로크홀 | 31 | · | · | 53 | · | · |

## 2. 인스타 라인업 공지가 빠지는 경로

라인업 공지 글 868개 (원본 data/raw, 글 1개에 팀 여러 줄):

| 경로 | 글 | 비율 | 결과 |
|---|---:|---:|---|
| 공연장 계정 + 마스터 연결됨 | 439 | 51% | 공연장 프로필·도시 숫자에 들어감 |
| 공연장 계정인데 마스터 연결 없음 | 1 | 0% | '@계정'으로 남음 (계정↔공연장 연결 없음) |
| 기획·행사·레이블 글 + 공연장 계정 태그 | 135 | 16% | 이번에 고침 — 태그된 공연장으로 |
| 기획·행사·레이블 글, 공연장 모름 | 293 | 34% | 공연장 칸 '@기획사' — 공연장 계산에서 빠짐 |

- 본문에서 공연 날짜를 읽은 글: 249 (29%) — 나머지는 '글 올린 날'이 공연 날짜(예전엔 전부 이랬음 → 다가오는 공연 0건). 옛 원본은 본문 앞 80자만 남아 이 정도이고, 새로 모으는 글은 본문 전체에서 읽는다.
- 팀 이름 연결: 인스타 공연 줄 2243개 중 1728개(77%, 993팀)가 인스타에서만 보이는 팀 — 대부분 인스타 계정 이름(@)만 있고 다른 출처의 팀 이름과 안 이어진 것 (연결 실패 의심).

### 고친 것 (2026-11-29)

- `scripts/insta_lineup.py`: 본문에서 공연 날짜(event_date)·태그된 공연장 계정(venue_text)을 읽어 원본에 새 칸으로 남김. 옛 원본 29개 파일 다시 씀: 라인업 줄 4437 중 날짜 1315 · 공연장 972 채움, 공연장 계정을 팀으로 잘못 센 줄 347개 뺌.
- `core.v_signal_base`: 라인업 공지는 coalesce(event_date, 글 올린 날)·coalesce(venue_text, 올린 계정).
- 마스터 instagram 칸 8곳 연결(블루아워 재즈클럽·EBS 스페이스 공감·천년동안도·올댓재즈·심심·Organ Bar·마포 뮤지스탕스·뮤지트), Club FF 두 번째 계정 @clubff_hongdae 묶기.

적재 뒤 예상(원본 기준 계산): 인스타 라인업 줄이 이어지는 공연장 78곳 (지금 랩 데이터 72곳) · 공연장이 정해진 줄 2682 · 다가오는 공연 줄 158 (17곳, 지금 0).

## 3. 인스타 계정이 있는데 공연 0건인 공연장

51곳. '수집 중' = 인스타 계정 목록(config/insta_accounts.json)에 들어 있어 매일 보는 계정.

| 공연장 | 도시 | 계정 | 수집 중 | 0건인 까닭 |
|---|---|---|---|---|
| KINTEX | 고양 | @kintex_korea | 아니오 | 수집 목록에 없음 |
| 사운드독 재즈 | 서울 | @sounddog_jazz | 아니오 | 수집 목록에 없음 |
| 강릉스톤 | 강릉 | @gnstone22 | 예 | 글에 팀 태그 없음 11개 |
| 경북음악창작소 | 경주 | @054soundville | 예 | 봤지만 읽은 글 없음 |
| 달빛소리 | 공주 | @hyijeong4142 | 예 | 아직 한 번도 안 봄 |
| 몽크 | 광양 | @monk_gwangyang | 예 | 아직 한 번도 안 봄 |
| 심해랩 | 광주 | @deepoceanlab_gwangju | 예 | 봤지만 읽은 글 없음 |
| 제4지대 | 광주 | @the4zonelive | 예 | 봤지만 읽은 글 없음 |
| 필라이크 | 광주 | @feellike_jazzbar | 예 | 아직 한 번도 안 봄 |
| 베비스펍 | 군포 | @bevviespub | 예 | 아직 한 번도 안 봄 |
| 맨하탄 | 대구 | @live_pub_manhattan | 예 | 봤지만 읽은 글 없음 |
| 썬데이교동 | 대구 | @sunday_gyodong | 예 | 아직 한 번도 안 봄 |
| 라디오스타 라이브 | 대전 | @radiostar_live | 예 | 아직 한 번도 안 봄 |
| 럭스라운지 | 대전 | @lux_lounge_daejeon | 예 | 아직 한 번도 안 봄 |
| 토마토음악카페 | 대전 | @tomatomusiccafe | 예 | 아직 한 번도 안 봄 |
| 페리토 라운지 | 대전 | @perito_lounge | 예 | 아직 한 번도 안 봄 |
| 플랜에이 B홀 | 대전 | @plana20210301 | 예 | 아직 한 번도 안 봄 |
| 목포 공감카페 | 목포 | @mokpolive | 예 | 아직 한 번도 안 봄 |
| 광안리남매 | 부산 | @gwangalli_namme | 예 | 아직 한 번도 안 봄 |
| 라이브쿠바 | 부산 | @cubalive26 | 예 | 아직 한 번도 안 봄 |
| 모로가도 | 부산 | @bar_morogado | 예 | 아직 한 번도 안 봄 |
| Deeper (이태원) | 서울 | @deeper_itaewon | 예 | 봤지만 읽은 글 없음 |
| 공중캠프 | 서울 | @kuchucamp_ | 예 | 봤지만 읽은 글 없음 |
| 드림씨어터 라이브홀 | 서울 | @dreamtheater_livehall | 예 | 글에 팀 태그 없음 6개 |
| 베드럼 라운지 | 서울 | @bedlamlounge | 예 | 봤지만 읽은 글 없음 |
| 톰루이 | 성남 | @thomrui | 예 | 아직 한 번도 안 봄 |
| 믹스라이브 | 세종 | @mixkms | 예 | 아직 한 번도 안 봄 |
| 소극장&음악창작소 초속 | 속초 | @art_venue_chosok | 예 | 봤지만 읽은 글 없음 |
| 스페이스N | 여수 | @space.n.yeosu | 예 | 아직 한 번도 안 봄 |
| 울산음악창작소 | 울산 | @ulsanmusics | 예 | 봤지만 읽은 글 없음 |
| 커먼 뮤직 펍 | 울산 | @comonmusicpub | 예 | 봤지만 읽은 글 없음 |
| 플러그인 | 울산 | @plugin_stage | 예 | 아직 한 번도 안 봄 |
| 버스킹라운지 | 의정부 | @buskinglounge | 예 | 아직 한 번도 안 봄 |
| Chord Space | 인천 | @chord_space | 예 | 봤지만 읽은 글 없음 |
| 재즈257 | 인천 | @songdo.jazz257 | 예 | 아직 한 번도 안 봄 |
| 재즈클럽 버텀라인 | 인천 | @jazzclubbottomline | 예 | 아직 한 번도 안 봄 |
| 클럽 낙 | 인천 | @club_knock1 | 예 | 글에 팀 태그 없음 4개 |
| 문화공간이룸 | 전주 | @erum2235323 | 예 | 아직 한 번도 안 봄 |
| 마담나탈리소셜클럽 | 제주 | @madamenatalie_socialclub | 예 | 아직 한 번도 안 봄 |
| 마일스 | 제주 | @miles_lounge | 예 | 아직 한 번도 안 봄 |
| 마일스 탑동점 | 제주 | @miles_tapdong | 예 | 아직 한 번도 안 봄 |
| 비인 | 제주 | @stage_be_in | 예 | 아직 한 번도 안 봄 |
| 예술공간오이 | 제주 | @artspace_5_2 | 예 | 아직 한 번도 안 봄 |
| 오디토리움 제주 | 제주 | @auditorium_jeju | 예 | 아직 한 번도 안 봄 |
| 클럽 인디 제주 | 제주 | @indie_jeju_zero | 예 | 봤지만 읽은 글 없음 |
| 돌체바 | 천안 | @dolcebar14 | 예 | 아직 한 번도 안 봄 |
| 충남음악창작소 | 천안 | @cn_music_factory | 예 | 글에 팀 태그 없음 5개 |
| 골목다방 | 청주 | @live_cafe_golvang_kendama | 예 | 봤지만 읽은 글 없음 |
| 오아시스유니온 | 청주 | @oasisunion2026 | 예 | 아직 한 번도 안 봄 |
| 14Grams | 충주 | @14_grams_ | 예 | 아직 한 번도 안 봄 |
| 죽도피아노살롱 | 포항 | @jukdo_salons | 예 | 아직 한 번도 안 봄 |

까닭별: 아직 한 번도 안 봄 32곳 · 봤지만 읽은 글 없음 13곳 · 글에 팀 태그 없음 4곳 · 수집 목록에 없음 2곳

## 4. 공연장 계정(venue_showcase)인데 마스터에 없는 계정

- 공연장일 수도 90개 — 마스터에 새로 넣거나(주소·좌표 필요) 역할을 기획·레이블로 고칠 후보:
  @livehouse.seoul(라이브하우스 LiveHouse), @clubff_hongdae(Club FF), @club_never(손충재), @music_crew.planb(Music Crew PlanB), @indiejeonju(인디전주 Indie Jeo), @paran_skku(파란), @chilimusickorea(칠리뮤직코리아), @poclanos(포크라노스 I poclano), @gimbabrecords(김밥레코즈), @metavox_records(조남걸), @chess154(Chess154(체스154)), @boogiewoogieseoul(부기우기 Boogie Woogie 녹), @jymiesbar.seoul(Jymie’s Barㅣ지미스바ㅣ이태원), @cottonclub_seoul(코튼클럽 | Cotton Club), @seoulindiemusicfesta(서울 인디 뮤직 페), @mosaicseoul(MOSAIC 모자이크), @novvave_records(노웨이브), @bebop_a_lula_(삐빳빠룰라), @jazzclub_janus(재즈클럽 야누스 JAZZ CLUB J), @newmusic_jeju(NEW MUSIC IN 제주), @mosaicwest(MOSAIC WEST 모자이크웨스트), @walden_samgeori(월든삼거리), @ctrsound(씨티알싸운드), @huks_music(헉스 뮤직 Huks Music Off), @musicguide.kr(music guide), @pastelmusic_(PASTEL MUSIC 파스텔뮤직), @pocheonmusicfactory(포천음악창작소), @for_rest_stage(숲세권 라이브 | For:Rest L), @faustseoul(FAUST), @vurt_seoul(vurt), @carouselseoul(Carousel Seoul (CRSL), @deepocean_official_(심해 Deepocean), @it.side_music(It.Side Music), @bridge.seoul(BRIDGE), @moimprov_seoul(MoIM (Meeting of Imp), @dime.mov(DimeMov (Dimensional), @housession.seoul(Housession 하우스세션), @sacrificing_everything(The Sacrifice), @soapseoul(Soap), @shelterseoul_(Shelter), @nyapi_seoul(NYAPI), @ring.seoul(RING), @volnostseoul(Volnost), @permit_invites(PERMIT), @grainhaus.seoul(grain haus), @theedgeseoul(THE EDGE), @wav_kr(WAV), @hardtechnokorea(HARD TECHNO SEOUL / ), @luka.seoul(LUKA), @argaseoul(ARGA), @atdge_seoul(atg), @180bpm180(180BPM), @planet_turbo_seoul(Planet Turbo), @posture_club(Posture Club), @_www.pider.nxt((X)PIDER / OPEN UR M), @gwangheungchang_seoul(광흥창 狂興娼), @subculture.society_ssumic(SS:umic 쑤믹), @wethrowabash(BASH), @asiangoiibberfestival(괴버 GOiiBBER), @soleilcollective_(SOLEIL), @tamago_cor(卵 tamago), @rawheartss(Raw Hearts), @_s_e_a_c_(세악_서울실험예술인모임), @most.seoul(MOST), @girls__gone__wild__(Girls Gone Wild!), @timefortolerance(관용의 시간 Time for Tole), @clubaniso(club aniso), @concretejungle_archive(Concrete Jungle), @moim_channels(모임채널즈 MoIM CHANNELS), @_bbureka_(BBUREKA), @clubhorn_official(HORN), @t_h_i_r_d_r_a_i_l(thirdrail), @stoneship_(STONESHIP), @krucialize(KRUCIALIZE), @povmusic.kr(POV), @at____area(AT AREA), @gps_official_kr(GPS 🇰🇷), @a1krecords(A1K), @silkmothhouse(실크모스 하우스 SILKMOTH HO), @blessfor.official(BLESSFOR), @smbd.official(SMBD), @nevertheless_seoul(NEVER THE LESS seoul), @standardfriends(STANDARD FRIENDS), @dj_chanxer(챈서), @djpy0(PYO 표), @skiida(skiida), @depot_basement(Depot & The BASEMENT), @wethesangsu(위더상수), @yeonnam5701(연남5701 (재즈 라이브클럽)), @entry55_official(엔트리55 (재즈바))
- 공연장 아님 의심 24개 (이름에 레코드·페스티벌·에이전시 등) — 역할을 기획·레이블·행사로 바꾸면 글이 '공연장 모름'으로 바로 분류된다:
  @gingerrecords, @zandarifesta, @dmzpeacetrain, @seouljazzfestival, @manhattan_records_seoul, @seoulrecord, @hculturecoop, @msbsound, @ruby_records, @pentaportrf, @letsrockfe, @inmufe.official, @seoulmusicweek_official, @snailrecordings, @foreignbody.recs, @neurotrain_records, @noisenoseoul_, @foreignbody.club, @dirtyplayrecords, @midnight_records_official, @allcapsent, @wpdrecords, @prismfilter_official, @hist_dj

