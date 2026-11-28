# 검수 큐 미리 확인 기록 (2026-11-29 새벽)

사용자 검수 전에 공개 페이지(인스타 소개·벅스 아티스트 페이지·KOPIS 공연시설·스포티파이·기사)로 먼저 확인한 줄.
설정 파일의 `reason`·`type_basis`에 근거 링크가 있고, 근거 칸이 없는 `config/review_confirmed.json` 7줄의 근거만 여기 적는다.

## '맞음'으로 적은 7줄 (config/review_confirmed.json)

| 팀 | 이유 | 근거 |
|---|---|---|
| 신인류 | 연결 애매 | 인스타 프로필 이름 '신인류 SHIN IN RYU', 팔로워 3.9만 — https://www.instagram.com/shin_in_ryu/ |
| 심아일랜드 | 연결 애매 | 인스타 프로필 이름 '심아일랜드 SIMILE LAND', 소개에 신곡·예매 링크 — https://www.instagram.com/simile_land/ |
| 이파란 | 연결 애매 | 인스타 프로필 이름 '이파란 Leeparan', 소개에 공연 일정(12/3 78Live) — https://www.instagram.com/band_leeparan/ |
| 노이 | 연결 애매 | 두 계정 모두 같은 사람 — '노이 ノイ(neu)' https://www.instagram.com/no2yeyo/ (개인), 'neu 노이 ノイ' https://www.instagram.com/neu_hause/ (앨범 「Dreamer」 안내) |
| Mogwaa | 장르 | 벅스 아티스트 장르 '일렉트로닉', 소속 8BallTown — https://music.bugs.co.kr/artist/20052921 |
| The Godot | 장르 | 벅스 아티스트 장르 '인디, 락/메탈', 그룹·데뷔 2024 — https://music.bugs.co.kr/artist/20217745 |
| OSUN | 장르 | 벅스 'OSUN (권오선)' 장르 '알앤비/소울, 랩/힙합' — https://music.bugs.co.kr/artist/20132414 |

## 사용자 결정이 필요한 것

- **대형 기획사 소속(같은 사람 맞음, 제외 여부만 결정)**: Young K(DAY6·JYP, 멜론 895389), 시온(SION·SM, 멜론 3574242), 하츠웨이브(hrtz.wav·카카오엔터, 멜론 4839714), AxMxP(FNC, 멜론 4276045) — 수집해 둔 멜론 프로필의 소속 칸 기준.
- **ROSIE(팀 키 허성현)**: 멜론 2190397 '허성현 (rosy)'(힙합, 2019 데뷔, 팬 2만)와 멜론 5213636 'ROSIE'(POP, 첫 발매 2026-08, 팬 0)가 'rosy → 로지 → Rosie' 표기로 한 팀에 묶였다. 다른 사람으로 보이지만 공연 목록의 'Rosie·로지'가 어느 쪽인지 확정하지 못해 그대로 둠.
- **재키**: 멜론 2963932 '재키 (JACKIE)'(첫 발매 2021-09-08)와 연결된 인스타 @jacqui5ft(벅스 'Jacqui(재키)', 알앤비/소울, 2019 데뷔)가 서로 다른 사람일 수 있음(벅스에는 아이칠린 멤버 '재키(JACKIE)'가 따로 있음). 장르는 비워 둠.
- **이름이 흔해 못 정한 장르**: AGNES, 김지혜, 서보경, 아랑, 이종후, 김활성, 콩코드, 퍼거토리, PM KENOBI — 벅스에 동명이 여럿이거나 장르 칸이 비어 있음.
- **연결 애매 남은 것**: 리프(← Leaph·LIF), 서동현(← BIG Naughty·빅나티), 미지(← Meezi·MIJI), 중복 의심 The Godot ↔ Godot.

## 상위 300 중 인스타 연결 없던 팀의 공식 계정 (24개 찾음)

찾은 방법: Bing 검색으로 후보 → 계정 소개를 브라우저(aside)로 직접 읽어 팀 이름·발매·공연 공지가 맞는 것만. 계정은 팀 연결 자료(`data/raw/state/ig_artist_links.json`, 커밋 안 함)에 넣었고, 프로필 이름이 팀 이름과 다른 5팀은 `config/artist_aliases.json`에 별칭으로 묶었다. 실제 링크는 다음 적재 뒤에 붙는다.

| 순위 | 팀 | 계정 | 맞다고 본 근거(계정 소개) |
|---|---|---|---|
| 22 | neverandno | @neverandno | 프로필 이름 'neverandno (네버앤노)', 소개 '2018~2025' (활동 종료로 보임) |
| 26 | 달과 밤 그리고 별들 | @moonightnstars | '2022년 결성된 대한민국의 락밴드', 멤버 계정 |
| 35 | DIMO REX | @dimo_rex | 프로필 이름 'DIMO', 유튜브 @DIMOREX_official 링크, 팔로워 11만 |
| 37 | OU:RE | @oure.band | '밴드 아우리 · 2025 유재하 음악경연대회 대상' |
| 40 | 서로다른 | @band_srdr | '2024.07 1st EP · 2026.01 2nd EP 무형의것들' |
| 41 | 차차웅 | @chachawoong_official | 프로필 이름 '차차웅', '우린 무대에서 대답한다' |
| 52 | BABO | @bandbabo | 프로필 이름 'BABO', 팔로워 7.8천 |
| 53 | Bandits | @bandits_busan | 하이라이트에 유기체·오방·OL'55 공연 (부산 팀) |
| 69 | palecistus | @palecistus_letsgo | '1st EP "something happens and remains"' |
| 70 | Riff Fool | @https.jester.co.kr | 프로필 이름 'Riff fool', 'Industrial Noise', 인디고 아티스트 페이지와 같은 계정 — 시험 연결에서는 팀에 안 붙음(계정 이름이 주소 꼴), 확인 필요 |
| 84 | Bendersea | @mr.bendersea | 프로필 이름 'Bendersea', 멤버 3명 계정 |
| 87 | YIPPEE | @bandyippee | '이피 YIPPEE', 하이라이트 '헬로루키·1st EP:꿈' |
| 97 | 우린이치 | @woorin_each | 프로필 이름 '우린이치' |
| 107 | The Godot | @thegodotband | 'First EP <Divers> released' |
| 113 | Balancequeen69 | @balancequeen69 | 'Balancequeen69 / aka Samantha Gang · Spice Seoul' |
| 114 | Bright House | @brighthouse428 | 'Bright House (브하) · Electronic music / Dream pop · Single "Trace"' |
| 116 | FREEWILL | @live_freewill | '프리윌 freewill', Club Freebird·Club FF 공연 일정 |
| 122 | On The Rug | @onthe_rug | 프로필 이름 'On The Rug', 'RUG TRIP 10/24~11/21' |
| 127 | 단감자밴드 | @dangamjah | '안녕하세요 밴드 단감자입니다' |
| 135 | 실키웜스 | @silkywarms_official | 'SILKYWARMS PSYCHEDELICA', 게시물 '실키웜스 공연일정' |
| 137 | 오하이오블루팁 | @ohiobluetip_official | '오하이오블루팁 OHIO BLUE TIP', 공연 예매 링크 |
| 148 | 칠번국도 | @bandcbgd | '칠번국도 CBGD', 1st EP |
| 155 | Nest blurim | @nest_blurim | 'Nest blurim 1집' |
| 158 | 선명 | @sunmyeong_official | 'First EP [선명] 4/22' (우리 첫 발매 2026-04-22와 같음) |

못 찾았거나 넣지 않은 것: Phase Shifter(검색에 나온 계정은 미국 필라델피아 팀), 손다연·eosa·성현(동명 계정이 여럿), 복밴드·차이니스 풋볼·JAEGHANG·NO BULL(맞는 계정 없음). 159위 아래 약 100팀은 검색이 막혀(약 45번 뒤 빈 결과) 못 봄.

## 공연장

- 종류 20줄: `config/venues_kr.json`의 `type_basis`('수동: …')에 근거. 고인물은 공개 근거를 못 찾아 빈칸 그대로.
- 수용 인원을 채운 곳: Hukez 100(KOPIS 좌석), 서브라이엇 해방촌 80(Korea Times), 꼬뮨 70(Korea Times), KT&G 상상마당 춘천 200(KOPIS 사운드홀, 확신 낮음). 나머지는 공개 숫자를 못 찾음.
- 공연장 짝 5건: 모두 같은 주소의 다른 공간 → 새 공연장 5곳(비유아트홀·광야아트센터·오닉스 홍대·소리들·더헨즈) 추가, `config/venue_aliases.json`의 `_묶지_않음`에 이유.
