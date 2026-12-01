# 아티스트 연결표 요약 (artist_xref)

_자동 생성: `python3 scripts/artist_xref.py` · 2026-12-01 09:26_

플랫폼·소스마다 다르게 적힌 팀 이름을 **대표 이름 1개 + 표기 목록**으로 묶고, 인스타 계정·멜론/스포티파이 번호를 붙인 표예요 (업계 말로 '아티스트 매칭·메타데이터 검수'). 문제 찾기는 검증 SQL(`docs/sql/README.md` c02·c06·c08), 고친 표 만들기는 이 스크립트, 결과는 다시 PostgreSQL `ref.artist_xref`(표기 키 → 대표 키)로 넣어 SQL에서 씁니다.
원본 연결표는 실제 수집 데이터라 저장소에 올리지 않고 여기엔 숫자와 예시만 둡니다.

## 숫자

| 항목 | 값 |
|---|---|
| 대표 팀 수 | 30,547 |
| 표기 2개 이상으로 적힌 팀 | 8,318팀 (표기 18,723개) |
| 이름 키가 달라 갈라져 있던 팀 → 새로 묶음 (한영 병기·인스타 이름 근거) | 7,053팀 |
| 선정 명단에서 한 칸에 여러 명 → 팀 단위로 나눈 칸 | 28칸 |
| 인스타 계정 (아티스트로 분류된 것) | 3,121개 |
| └ 다른 소스의 팀과 연결 (high + mid) | 327개 (10.5%) — high 205, mid 122 |
| └ 인스타에만 있는 이름 (low) | 452개 |
| 멜론 번호 / 스포티파이 번호 붙은 팀 | 7,273 / 399 |
| **정답 팀 중 신호(공연·선정·발매·기사)와 이어진 팀** | 745 / 820팀 (90.9%) |
| └ 그중 연결표로 다른 표기를 묶어서 새로 이어진 팀 | 38팀 |
| 사람이 확인한 별칭 (`config/artist_aliases.json`) | 291팀 · 별칭 331개 |
| 사람이 확인한 다른 팀 / 플랫폼 번호 고정 / 팀 아닌 인스타 계정 (같은 파일) | 36쌍 / 8팀 / 41개 |
| 별칭 충돌 자동 해결 (긴 이름이 짧은 이름을 품는 합동 표기 → 별칭은 짧은 쪽) | 42건 |
| 사람 확인 필요 | 685건 (ig_unmatched 452, alias_conflict 98, major_agency_indie 70, cell_split 43, multiple_platform_ids 12, ig_multiple_handles 8, ig_multiple_teams 2) |

정답↔신호 연결률은 날짜를 따지지 않은 '이름이 이어지는가'만 본 숫자예요. 점수 백테스트의 정답 수는 여기에 '신호가 정답보다 먼저'·'정답 기간 2025년 이후'·'같은 프로그램 계열 제외' 조건이 더해져 줄어듭니다.

확신도: **high** = 다른 소스의 팀 이름과 맞고 계정명도 닮았거나 근거가 2가지 이상 · **mid** = 근거 1가지 · **low** = 인스타에만 있음.

자동 규칙으로 못 묶는 같은 팀의 다른 표기(철자·외래어 표기·숫자 읽기 차이)는 사람이 근거를 확인한 뒤 `config/artist_aliases.json`에 적는다. 이유·근거 링크·확인 날짜가 있어야 하고, high 연결로 들어가되 자동 연결과 같이 충돌 검사(같은 별칭이 다른 팀에 붙으면 버림)를 받는다.

## 묶인 예시 (표기가 많은 순 10개)

| 대표 이름 | 표기 | 인스타 | 소스 |
|---|---|---|---|
| 고요 | 고요 / 코요 / kohyo / goyo / KOYO | - | gig, melon, profile, release, selection, spotify |
| 진 | 진 / Jxxn / JIN / Jin / 박진 | - | gig, melon, press, profile, release |
| 캔트비블루 | 캔트비블루 / can't be blue / can’t be blue / CAN'T BE BLUE / Can't be blue | - | gig, melon, outcome, press, profile, release, selection, spotify |
| ROSIE | 허성현 / Rosie / 로지 / Huh / Huh! | - | gig, melon, outcome, press, profile, release |
| IRO | IRO / 아이로 / 밴드 이로 / 이로 / eero | - | gig, melon, profile, release, selection |
| MUa | 무아 / MUa / MUA / MUA: / Mu:A | - | gig, melon, profile, release |
| 오드 | 오드 / ode / OD / OUD / Od | - | gig, press, release, selection |
| 오아! | 오아! / OAH! / 오아 / OHAH / Oah! | - | gig, melon, outcome, press, profile, release, selection |
| 99' 네스티 키즈 | 99' 네스티 키즈 / 99’ Nasty Kidz / 99네스티키즈 / 99 네스티 키즈 / 99' Nasty Kidz | - | outcome, press |
| Dante | Dante / DaNTe' / 단테 / DANTE / 김승준 | - | gig, melon, profile, release, selection, spotify |

## 사람 확인이 필요한 애매한 목록 (상위 20)

| 종류 | 내용 | 이유 |
|---|---|---|
| alias_conflict | ive ← 가을, 레이, 리즈, 아이브, 이서, 장원영 | 같은 별칭이 여러 팀에 붙음 (동명 팀일 수 있음) |
| alias_conflict | itzy ← 리아, 예지, 유나, 있지, 채령 | 같은 별칭이 여러 팀에 붙음 (동명 팀일 수 있음) |
| cell_split | Eddie and the Bricks → Eddie and the Bricks | '&'·'+'·'and'는 팀 이름 안에도 나와 그대로 둠 |
| alias_conflict | twice ← 나연, 지효, 쯔위, 트와이스 | 같은 별칭이 여러 팀에 붙음 (동명 팀일 수 있음) |
| alias_conflict | alivefunk ← 어라이브펑크, 얼라이브펑크, 얼라이브훵크 | 같은 별칭이 여러 팀에 붙음 (동명 팀일 수 있음) |
| alias_conflict | epex ← 백승, 이펙스, 제프 | 같은 별칭이 여러 팀에 붙음 (동명 팀일 수 있음) |
| alias_conflict | leo ← 래오, 레오, 리오 | 같은 별칭이 여러 팀에 붙음 (동명 팀일 수 있음) |
| alias_conflict | 노브 ← knob, nov, nove | 같은 별칭이 여러 팀에 붙음 (동명 팀일 수 있음) |
| alias_conflict | 비니 ← bini, bni, soulbyselbni | 같은 별칭이 여러 팀에 붙음 (동명 팀일 수 있음) |
| multiple_platform_ids | ROSIE melon 2190397, 5213636 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | The Godot melon 2963249, 3882665 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | YIPPEE melon 3747644, 4023983 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | roon melon 2912136, 3113870 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | 고요 melon 2061662, 2753897 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | 머스탱 melon 438961, 4822798 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | 성진 melon 3495758, 895386 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | 아월 melon 2243371, 2243552 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | 양 melon 756507, 947072 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | 오아! melon 2890196, 3135344 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |
| multiple_platform_ids | 이한울 melon 3196001, 828501 | 한 팀에 플랫폼 번호가 여러 개 — 동명 팀이 섞였을 수 있음 |

종류: cell_split = 한 칸 여러 명 중 나누지 않고 둔 것 · alias_conflict = 같은 별칭이 여러 팀에 붙음 · multiple_platform_ids = 한 팀에 플랫폼 번호 여러 개 · ig_multiple_teams = 한 계정이 여러 팀과 맞음 · ig_unmatched = 인스타에만 있는 이름 · platform_namesake = 검색 동명이인 · major_agency_indie = 대형 기획사 소속 프로필인데 인디 공연 신호(동명이인 연결 의심). 자동 해결(alias_auto)은 확인 목록 파일에만 기록하고 이 표·건수에서는 뺀다.
