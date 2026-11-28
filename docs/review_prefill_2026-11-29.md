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

## 공연장

- 종류 20줄: `config/venues_kr.json`의 `type_basis`('수동: …')에 근거. 고인물은 공개 근거를 못 찾아 빈칸 그대로.
- 수용 인원을 채운 곳: Hukez 100(KOPIS 좌석), 서브라이엇 해방촌 80(Korea Times), 꼬뮨 70(Korea Times), KT&G 상상마당 춘천 200(KOPIS 사운드홀, 확신 낮음). 나머지는 공개 숫자를 못 찾음.
- 공연장 짝 5건: 모두 같은 주소의 다른 공간 → 새 공연장 5곳(비유아트홀·광야아트센터·오닉스 홍대·소리들·더헨즈) 추가, `config/venue_aliases.json`의 `_묶지_않음`에 이유.
