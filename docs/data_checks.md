# 데이터 검사 (매일 자동)

_자동 생성: `.venv/bin/python scripts/data_checks.py` · 검사일 2026-11-29 · 랩 데이터 2026-11-29 02:16 기준 (데이터 끝 2026-11-29)_

**결과: 통과 19 · 경고 8 · 실패 0**

## 먼저 볼 것

- ⚠️ **전날 대비 행 수** — 급증: signals 62,195→109,105, teams 15,326→28,138, links 4,254→20,720  
  → 고치는 법: 줄었으면 그날 수집·적재 로그 확인(수집 실패·연결표 오류), 늘었으면 같은 행이 두 번 들어갔는지 확인
- ⚠️ **출처별 마지막 수집** — 출처 30개 중 오래된 것 6개: yjh(raw_kr_selection) 3일, sejong(raw_kr_selection) 3일, sangsangmadang(raw_kr_gig) 3일, sangsangmadang(raw_kr_selection) 3일, gb(raw_kr_selection) 3일, dmz(raw_kr_selection) 3일  
  → 고치는 법: records/daily_run.log에서 그 출처 줄의 ⚠️를 찾아 수집기를 직접 다시 돌려 본다
- ⚠️ **같은 팀 중복 의심** — 541쌍 (띄어쓰기·대소문자·the 11, 표기 흔들림 10, 같은 링크 주소 10, 로마자 표기 40, 한 글자 차이 414, 짧은 이름 표기 흔들림 56): godot = thegodot, harry = theharry, hills = thehills, january = thejanuary, jazz = thejazz, lee = thelee, loft = theloft, moss = themoss 외 63  
  → 고치는 법: 같은 팀이면 config/artist_aliases.json aliases에 근거와 함께 묶고, 다른 팀이면 distinct에 적는다 (목록은 아래 '자세히')
- ⚠️ **점수 상위 100팀 중 프로필 없음** — 31/100팀 (31.0%) — 상위부터: 천둥오리, 최춘목밴드, 직사광선, oure, 디지먼지 외 26  
  → 고치는 법: scripts/melon_names.py 보강 명단에 점수 상위 팀을 먼저 넣는다 (멜론 상세 페이지 차단이면 스포티파이로)
- ⚠️ **팀 표 신인 확인·장르 확신도 분포** — newcomer_check: first_seen 24,844 · kopis_only 1,597 · verified 1,235 · unverified 462 / genre_confidence: (빈칸) 18,847 · inferred 3,136 · profile 2,656 · review 1,778 · inferred_low 1,537 · press 184 — 모르는 값: review  
  → 고치는 법: export_lab_data.py의 newcomer_check·genre_confidence 값 목록과 data_checks.py NEWCOMER_CHECKS·GENRE_CONFIDENCES를 맞춘다
- ⚠️ **공연장 좌표·체급 보유율 (공연 밤 기준)** — 좌표 12,221/16,512 (74.0%) · 체급 10,099/16,512 (61.2%) — 체급 빠진 곳(밤 많은 순): 펫사운즈 339, 카페 아이다호 189, KT&G 상상마당 라이브홀 [마포] 136, Hukez 135, 고인물 125, Vel.R 벨르 122, 올림픽공원 114, 숲세권 라이브 91 외 1000  
  → 고치는 법: 공연 많은 공연장부터 config/venue_capacity.json(체급)·좌표 캐시를 채운다 — 아래 값의 '빠진 곳'부터
- ⚠️ **공연장 목록(venues_kr) 짝 못 찾은 곳** — 647곳 · 공연 밤 3,482/16,210 (21.5%) · 공연장 아님 302밤 뺌 — KT&G 상상마당 라이브홀 [마포] 136, Vel.R 벨르 122, 올림픽공원 114, 숲세권 라이브 91, 벡스코 57, KBS홀 [부산] 53, 엑스코(exco) 46, KBS스포츠월드(아레나) 42 외 639  
  → 고치는 법: config/venues_kr.json에 공연장(aliases 포함)을 추가하거나, 인스타 계정명(@…)이면 공연장 연결표에 대표 이름으로 묶는다
- ⚠️ **멜론 본인 음반 첫 발매(first_release_own)** — 본인 음반 첫 발매 529/1294 (40.9%) · 전체 첫 발매 1276 · 본인 음반이 3년 넘게 늦은 프로필 50개 · 본인이 더 이른 오류 0개  
  → 고치는 법: collect_artists.py --refresh가 7일마다 다시 받아 채움 — '늦은 프로필'은 참여·소속 음반 때문에 첫 발매가 앞당겨졌던 팀(뷰가 본인 음반 기준으로 바로잡음)

## 전체 검사

| 상태 | 검사 | 기준 | 오늘 값 | 고치는 법 |
|---|---|---|---|---|
| ✅ 통과 | 랩 데이터 갱신 시각 | 1일 넘게 안 바뀌면 실패 | 2026-11-29 02:16 (0일 전) | daily_run.sh의 export_lab_data.py 줄이 실패했는지 records/daily_run.log 확인 |
| ✅ 통과 | meta.json 행 수 = 실제 CSV 행 수 | 다르면 실패 (내보내기가 중간에 끊긴 것) | 표 8개 모두 일치 | .venv/bin/python scripts/export_lab_data.py 를 다시 돌린다 |
| ⚠️ 경고 | 전날 대비 행 수 | 어제 20행 이상인 표가 30% 넘게 줄면 실패, 50% 넘게 늘면 경고 | 급증: signals 62,195→109,105, teams 15,326→28,138, links 4,254→20,720 | 줄었으면 그날 수집·적재 로그 확인(수집 실패·연결표 오류), 늘었으면 같은 행이 두 번 들어갔는지 확인 |
| ⚠️ 경고 | 출처별 마지막 수집 | 성공 수집이 2일 넘으면 경고, 7일 넘으면 실패 | 출처 30개 중 오래된 것 6개: yjh(raw_kr_selection) 3일, sejong(raw_kr_selection) 3일, sangsangmadang(raw_kr_gig) 3일, sangsangmadang(raw_kr_selection) 3일, gb(raw_kr_selection) 3일, dmz(raw_kr_selection) 3일 | records/daily_run.log에서 그 출처 줄의 ⚠️를 찾아 수집기를 직접 다시 돌려 본다 |
| ✅ 통과 | 출처별 가장 최근 신호 | 공연·발매·큐레이션 출처의 오늘 이전 마지막 신호가 14일 넘으면 경고, 45일 넘거나 없으면 실패 (선정·지원은 제외) | 출처 20개 중 오래된 것 0개 | 그 출처 수집기가 새 글을 못 읽는지(사이트 구조 변경) 확인한다 — 원래 드물게 올리는 곳이면 기준에서 뺀다 |
| ✅ 통과 | 미래 날짜 신호 | 공연이 아닌 신호가 미래 날짜면 경고, 공연도 365일 넘게 뒤면 경고 | 0건 | 그 출처 수집기의 날짜 읽기(연도 추정·발표일 대신 행사일)를 확인한다 |
| ✅ 통과 | 신호의 팀이 팀 표에 있나 | 제외 목록 팀 말고 팀 표에 없는 신호가 있으면 실패 | 없는 팀 신호 0건 / 109,105건 (제외 목록 팀 신호 440건은 정상) | export_lab_data.py의 signals·teams 쿼리가 같은 sig 조건을 쓰는지 확인 (한쪽만 거르면 생김) |
| ✅ 통과 | 링크·사진·영상의 팀이 팀 표에 있나 | 표마다 팀 표에 없는 팀 비율이 15% 넘으면 경고 | links 133/20,720 (0.6%) · images 24/449 (5.3%) · videos 279/5,464 (5.1%) | 신호 없이 프로필만 받은 팀(멜론 보강 명단)인지, 팀 키 표기가 달라 못 이은 것인지 몇 개 열어 본다 |
| ⚠️ 경고 | 같은 팀 중복 의심 | 띄어쓰기·대소문자·the, 표기 흔들림(쓰/스·애/에·챠/차·즈/스·앞의 더), 같은 링크 주소(높음), 한글 로마자 표기(중간)가 있으면 경고 — 한 글자 차이(낮음)는 목록만 | 541쌍 (띄어쓰기·대소문자·the 11, 표기 흔들림 10, 같은 링크 주소 10, 로마자 표기 40, 한 글자 차이 414, 짧은 이름 표기 흔들림 56): godot = thegodot, harry = theharry, hills = thehills, january = thejanuary, jazz = thejazz, lee = thelee, loft = theloft, moss = themoss 외 63 | 같은 팀이면 config/artist_aliases.json aliases에 근거와 함께 묶고, 다른 팀이면 distinct에 적는다 (목록은 아래 '자세히') |
| ✅ 통과 | 정답 '셈' 판정 일관성 | 기성 팀이 섞인 정답(burock_main, hello_rookie, kma_genre, mucon)은 첫 발매 5년 이내만 셈, 나머지는 모두 셈 — 다르면 실패 | 불일치 0건 · 확인 못 함 62건(팀 표에 없음) / 정답 1289행 | sql/kr/00_core_views.sql의 v_outcome·v_team_profile과 export_lab_data.py의 팀 표 첫 발매 규칙이 같은지 확인 |
| ✅ 통과 | B등급 정답의 5년 규칙 | source_roles.json에서 B등급('첫 발매 5년 이내 팀만 셈')인 정답이 실제 5년 규칙 목록에 없으면 경고 | B등급 4개 중 규칙 밖 0개 | 그 정답을 csv_schema.CAREER_FILTERED·ref.outcome_tier에 넣거나, 설명에서 5년 규칙 예외라고 적는다 |
| ✅ 통과 | '같은 집안' 표시 | 점수 출처 표시(same_house_scored)는 집안 출처가 있을 때만 — 어긋나면 실패, 규칙이 켜졌는데 표시 0건이면 경고 | 표시 50건 (점수 출처 포함 9건) · 켜진 짝 3개 | export_lab_data.same_house_flags와 config same_house(apply=true) 짝을 확인 |
| ✅ 통과 | 장르 미분류 | 프로필 있는 팀 중 장르 빈칸이 20% 넘으면 경고, 60% 넘으면 실패 | 프로필 팀 122/1,259 (9.7%) · 전체 팀 67.0% | build_dashboard_data._infer_genres의 장르 이름표에 새 표기(멜론·스포티파이 장르)를 추가한다 |
| ✅ 통과 | 첫 발매일 보유율 | 프로필 있는 팀 중 첫 발매일이 있는 비율이 90% 밑이면 경고, 70% 밑이면 실패 | 프로필 팀 1231/1,259 (97.8%) · 전체 팀 4.4% | 멜론·스포티파이 프로필 수집기가 발매일을 못 읽는지(페이지 구조 변경) 확인한다 |
| ✅ 통과 | 링크·사진 주소 모양 | https가 아니거나 플랫폼 주소가 아니면 이상 — 하나라도 있으면 경고, 2% 넘으면 실패 (주소를 실제로 열어 보지는 않음) | 이상 0건 / 21,169건 (0.0%) | export_lab_data._link_url·image_rows의 주소 규칙(URL_TEMPLATES·IMAGE_CACHE_HOSTS)을 확인 |
| ⚠️ 경고 | 점수 상위 100팀 중 프로필 없음 | 프로필(멜론·스포티파이)이 없는 팀 비율이 30% 넘으면 경고, 80% 넘으면 실패 — 프로필이 없으면 신인인지 기성인지 모름 | 31/100팀 (31.0%) — 상위부터: 천둥오리, 최춘목밴드, 직사광선, oure, 디지먼지 외 26 | scripts/melon_names.py 보강 명단에 점수 상위 팀을 먼저 넣는다 (멜론 상세 페이지 차단이면 스포티파이로) |
| ✅ 통과 | 점수 스냅샷 | 오늘 스냅샷이 있어야 하고, 제외 목록 팀이나 팀 표에 없는 팀이 들어 있으면 경고 | 2026-11-29 · 300팀 | export_lab_data.py → lab_snapshot.py 순서로 다시 돌린다 (스냅샷이 옛 팀 표로 계산된 것) |
| ✅ 통과 | 앱 보조 데이터 8개 | meta.json extras 목록에 다 있고, 파일이 있고 비어 있지 않아야 함 — 하나라도 빠지면 실패 | 모두 있음 (갱신 2026-11-29 02:16) | daily_run.sh의 앱 보조 데이터 묶음(build_app_extras.sh)이 실패했는지 records/daily_run.log 확인 후 다시 돌린다 |
| ⚠️ 경고 | 팀 표 신인 확인·장르 확신도 분포 | newcomer_check·genre_confidence 칸에 정해진 값만 — 모르는 값이 있으면 경고 (분포는 참고) | newcomer_check: first_seen 24,844 · kopis_only 1,597 · verified 1,235 · unverified 462 / genre_confidence: (빈칸) 18,847 · inferred 3,136 · profile 2,656 · review 1,778 · inferred_low 1,537 · press 184 — 모르는 값: review | export_lab_data.py의 newcomer_check·genre_confidence 값 목록과 data_checks.py NEWCOMER_CHECKS·GENRE_CONFIDENCES를 맞춘다 |
| ✅ 통과 | 알림 날짜·중복 | 공연·선정 기반 알림 말고는 미래 날짜면 경고, 어떤 알림도 365일 넘게 뒤면 경고, 같은 종류·팀·날짜가 두 번이면 경고 | 알림 91건 · 이상한 미래 날짜 0건 · 중복 0건 | 미래 날짜는 build_alerts.py의 날짜 고르기, 중복은 공연장 표기 차이('대구 제임스레코드'/'제임스레코드' 등)를 config/venue_aliases.json에 묶는다 |
| ⚠️ 경고 | 공연장 좌표·체급 보유율 (공연 밤 기준) | 좌표 85% 밑 경고·60% 밑 실패, 체급 70% 밑 경고·40% 밑 실패 ('공연장 미정' 제외) | 좌표 12,221/16,512 (74.0%) · 체급 10,099/16,512 (61.2%) — 체급 빠진 곳(밤 많은 순): 펫사운즈 339, 카페 아이다호 189, KT&G 상상마당 라이브홀 [마포] 136, Hukez 135, 고인물 125, Vel.R 벨르 122, 올림픽공원 114, 숲세권 라이브 91 외 1000 | 공연 많은 공연장부터 config/venue_capacity.json(체급)·좌표 캐시를 채운다 — 아래 값의 '빠진 곳'부터 |
| ⚠️ 경고 | 공연장 목록(venues_kr) 짝 못 찾은 곳 | 짝 없는 공연장의 공연 밤이 10% 넘으면 경고 ('공연장 미정'·기획/레이블/행사 인스타 계정·not_venue 이름 제외) | 647곳 · 공연 밤 3,482/16,210 (21.5%) · 공연장 아님 302밤 뺌 — KT&G 상상마당 라이브홀 [마포] 136, Vel.R 벨르 122, 올림픽공원 114, 숲세권 라이브 91, 벡스코 57, KBS홀 [부산] 53, 엑스코(exco) 46, KBS스포츠월드(아레나) 42 외 639 | config/venues_kr.json에 공연장(aliases 포함)을 추가하거나, 인스타 계정명(@…)이면 공연장 연결표에 대표 이름으로 묶는다 |
| ✅ 통과 | DB 신호 수 = 랩 신호 수 | 차이가 1% 넘으면 경고 | DB 109,105행 · 랩 109,105행 | 적재(load_pg.py) 뒤 export_lab_data.py가 안 돌았거나 실패한 것 — 다시 돌린다 |
| ✅ 통과 | 등록 안 된 정답 프로그램 | ref.outcome_tier에 없는 정답 프로그램이 있으면 실패 (조용히 빠짐) | 0개 | csv_schema.OUTCOME_TIER에 등급(mid·final)을 추가하고 다시 적재 |
| ✅ 통과 | 팀 이름·날짜 없는 신호 | 합쳐서 1% 넘으면 경고 (랩에서 빠짐) | 팀 없음 22건 · 날짜 없음 0건 / 109,455건 (0.0%) | 그 출처 수집기의 이름·날짜 읽기를 확인 |
| ✅ 통과 | 5년 규칙 목록 DB = 코드 | ref.outcome_tier.career_filtered와 csv_schema.CAREER_FILTERED가 다르면 실패 | 같음 (burock_main, hello_rookie, kma_genre, mucon) | load_pg.py를 다시 돌려 ref 표를 코드 값으로 맞춘다 |
| ⚠️ 경고 | 멜론 본인 음반 첫 발매(first_release_own) | 최신 멜론 프로필 중 보유율 50% 밑이면 경고, 본인 음반이 전체보다 이르면(계산 오류) 경고 | 본인 음반 첫 발매 529/1294 (40.9%) · 전체 첫 발매 1276 · 본인 음반이 3년 넘게 늦은 프로필 50개 · 본인이 더 이른 오류 0개 | collect_artists.py --refresh가 7일마다 다시 받아 채움 — '늦은 프로필'은 참여·소속 음반 때문에 첫 발매가 앞당겨졌던 팀(뷰가 본인 음반 기준으로 바로잡음) |

## 자세히: 같은 팀 중복 의심

- 높음 · 띄어쓰기·대소문자·the · godot ↔ thegodot
- 높음 · 띄어쓰기·대소문자·the · harry ↔ theharry
- 높음 · 띄어쓰기·대소문자·the · hills ↔ thehills
- 높음 · 띄어쓰기·대소문자·the · january ↔ thejanuary
- 높음 · 띄어쓰기·대소문자·the · jazz ↔ thejazz
- 높음 · 띄어쓰기·대소문자·the · lee ↔ thelee
- 높음 · 띄어쓰기·대소문자·the · loft ↔ theloft
- 높음 · 띄어쓰기·대소문자·the · moss ↔ themoss
- 높음 · 띄어쓰기·대소문자·the · nostalgia ↔ thenostalgia
- 높음 · 띄어쓰기·대소문자·the · one ↔ theone
- 높음 · 띄어쓰기·대소문자·the · pictures ↔ thepictures
- 높음 · 표기 흔들림 · 더어쿠스틱 ↔ 어쿠스틱
- 높음 · 표기 흔들림 · 드림시어터 ↔ 드림씨어터
- 높음 · 표기 흔들림 · 래드클라인 ↔ 레드클라인
- 높음 · 표기 흔들림 · 루즌도어스 ↔ 루즌도어즈
- 높음 · 표기 흔들림 · 앨리워드 ↔ 엘리워드
- 높음 · 표기 흔들림 · 워터프레쉬샤워 ↔ 워터프레시샤워
- 높음 · 표기 흔들림 · 웨이킹선스 ↔ 웨이킹선즈
- 높음 · 표기 흔들림 · 코스모스 ↔ 코즈모스
- 높음 · 표기 흔들림 · 풀개러지 ↔ 풀게러지
- 높음 · 표기 흔들림 · 해서웨이 ↔ 헤서웨이
- 높음 · 같은 링크 주소 · 01 ↔ 정용찬 (www.instagram.com)
- 높음 · 같은 링크 주소 · 30 ↔ yyoi (www.instagram.com)
- 높음 · 같은 링크 주소 · 64ksana ↔ 64크사나 (www.instagram.com)
- 높음 · 같은 링크 주소 · daybreakofficial ↔ 데이브레이크 (www.instagram.com)
- 높음 · 같은 링크 주소 · khaki ↔ 카키 (www.instagram.com)
- 높음 · 같은 링크 주소 · mhd ↔ 메리헤이데이 (www.instagram.com)
- 높음 · 같은 링크 주소 · milena ↔ 밀레나 (open.spotify.com)
- 높음 · 같은 링크 주소 · 나르샤 ↔ 나르샤browneyedgirls (www.melon.com)
- 높음 · 같은 링크 주소 · 신준용 ↔ 알랜 (www.instagram.com)
- 높음 · 같은 링크 주소 · 재하음악경연대회총동문회 ↔ 지우 (www.instagram.com)
- 중간 · 로마자 표기 · 공상 ↔ gongsang
- 중간 · 로마자 표기 · 남윤지 ↔ namyunji
- 중간 · 로마자 표기 · 너울시 ↔ neoulsi
- 중간 · 로마자 표기 · 달담 ↔ daldam
- 중간 · 로마자 표기 · 도연 ↔ doyeon
- 중간 · 로마자 표기 · 미코메 ↔ mikome
- 중간 · 로마자 표기 · 바바바 ↔ bababa
- 중간 · 로마자 표기 · 별은 ↔ byeoleun
- 중간 · 로마자 표기 · 사랑 ↔ sarang
- 중간 · 로마자 표기 · 설연 ↔ seolyeon
- 중간 · 로마자 표기 · 성완 ↔ seongwan
- 중간 · 로마자 표기 · 수지x유나 ↔ sujixyuna
- 중간 · 로마자 표기 · 슬기 ↔ seulgi
- 중간 · 로마자 표기 · 승민 ↔ seungmin
- 중간 · 로마자 표기 · 시현 ↔ sihyeon
- 중간 · 로마자 표기 · 연준 ↔ yeonjun
- 중간 · 로마자 표기 · 연하 ↔ yeonha
- 중간 · 로마자 표기 · 유연 ↔ yuyeon
- 중간 · 로마자 표기 · 융단 ↔ yungdan
- 중간 · 로마자 표기 · 은하수 ↔ eunhasu
- 중간 · 로마자 표기 · 자연 ↔ jayeon
- 중간 · 로마자 표기 · 장호 ↔ jangho
- 중간 · 로마자 표기 · 재연 ↔ jaeyeon
- 중간 · 로마자 표기 · 재원 ↔ jaewon
- 중간 · 로마자 표기 · 주니엘 ↔ juniel
- 중간 · 로마자 표기 · 진우성 ↔ jinuseong
- 중간 · 로마자 표기 · 찬주 ↔ chanju
- 중간 · 로마자 표기 · 채린 ↔ chaerin
- 중간 · 로마자 표기 · 채지호 ↔ chaejiho
- 중간 · 로마자 표기 · 카네코아야노 ↔ kanekoayano
- 중간 · 로마자 표기 · 태용 ↔ taeyong
- 중간 · 로마자 표기 · 파랑 ↔ parang
- 중간 · 로마자 표기 · 한강 ↔ hangang
- 중간 · 로마자 표기 · 한길 ↔ hangil
- 중간 · 로마자 표기 · 한솔 ↔ hansol
- 중간 · 로마자 표기 · 한요한 ↔ hanyohan
- 중간 · 로마자 표기 · 한혜리 ↔ hanhyeri
- 중간 · 로마자 표기 · 혜원 ↔ hyewon
- 중간 · 로마자 표기 · 혜진 ↔ hyejin
- 중간 · 로마자 표기 · 화랑 ↔ hwarang
- 낮음 · 한 글자 차이 · 100kgold ↔ 100kgoldx
- 낮음 · 한 글자 차이 · aaprocky ↔ asaprocky
- 낮음 · 한 글자 차이 · ableakre ↔ bleakre
- 낮음 · 한 글자 차이 · advance ↔ advanced
- 낮음 · 한 글자 차이 · allica ↔ ellica
- 낮음 · 한 글자 차이 · altruisiticdrum ↔ altruisticdrum
- 낮음 · 한 글자 차이 · anakin ↔ manakin
- 낮음 · 한 글자 차이 · anyohan ↔ hanyohan
- 낮음 · 한 글자 차이 · asterisk ↔ asterism
- 낮음 · 한 글자 차이 · badwimps ↔ radwimps
- 낮음 · 한 글자 차이 · bbbbomb ↔ bbbomb
- 낮음 · 한 글자 차이 · bielro ↔ dielro
- 낮음 · 한 글자 차이 · bigpantsguy ↔ bigpantsguys
- 낮음 · 한 글자 차이 · billow ↔ billowy
- 낮음 · 한 글자 차이 · blesed ↔ blessed
- 낮음 · 한 글자 차이 · blight ↔ bright
- 낮음 · 한 글자 차이 · bugokhawaii ↔ bukokhawaii
- 낮음 · 한 글자 차이 · cansol ↔ hansol
- 낮음 · 한 글자 차이 · chameleon ↔ khameleon
- 낮음 · 한 글자 차이 · chevee ↔ chivee
- 낮음 · 한 글자 차이 · choyeon ↔ hoyeon
- 낮음 · 한 글자 차이 · cinema ↔ cinemas
- 낮음 · 한 글자 차이 · claire ↔ clairo
- 낮음 · 한 글자 차이 · codeine ↔ codemine
- 낮음 · 한 글자 차이 · courage ↔ ourage
- 낮음 · 한 글자 차이 · daisygun ↔ daisyyun
- 낮음 · 한 글자 차이 · darkmirrorovtragedy ↔ darkmirrorovtregedy
- 낮음 · 한 글자 차이 · daymoon ↔ dayoon
- 낮음 · 한 글자 차이 · dayoon ↔ uayoon
- 낮음 · 한 글자 차이 · dayoung ↔ doyoung
- 낮음 · 한 글자 차이 · dayoung ↔ dyoung
- 낮음 · 한 글자 차이 · dayoung ↔ hayoung
- 낮음 · 한 글자 차이 · dineon ↔ djneon
- 낮음 · 한 글자 차이 · djhyun ↔ dohyun
- 낮음 · 한 글자 차이 · dohyun ↔ hohyun
- 낮음 · 한 글자 차이 · dohyun ↔ johyun
- 낮음 · 한 글자 차이 · dohyun ↔ sohyun
- 낮음 · 한 글자 차이 · doreen ↔ moreen
- 낮음 · 한 글자 차이 · doyeon ↔ hoyeon
- 낮음 · 한 글자 차이 · doyoung ↔ dyoung
- 낮음 · 한 글자 차이 · doyoung ↔ soyoung
- 낮음 · 한 글자 차이 · easter ↔ raster
- 낮음 · 한 글자 차이 · easyhoon ↔ easyoon
- 낮음 · 한 글자 차이 · einner ↔ winner
- 낮음 · 한 글자 차이 · eroticwormsexhibition ↔ eroticwormsxxhibition
- 낮음 · 한 글자 차이 · eunhaso ↔ eunhasu
- 낮음 · 한 글자 차이 · forest ↔ norest
- 낮음 · 한 글자 차이 · freaks ↔ treaks
- 낮음 · 한 글자 차이 · friends ↔ friendz
- 낮음 · 한 글자 차이 · gabber ↔ grabber
- 낮음 · 한 글자 차이 · giwoong ↔ jiwoong
- 낮음 · 한 글자 차이 · giwoong ↔ xiwoong
- 낮음 · 한 글자 차이 · gori2lla ↔ gori2llaa
- 낮음 · 한 글자 차이 · griffo ↔ griffy
- 낮음 · 한 글자 차이 · groove ↔ groovek
- 낮음 · 한 글자 차이 · heiden ↔ heyden
- 낮음 · 한 글자 차이 · hohyun ↔ johyun
- 낮음 · 한 글자 차이 · hohyun ↔ sohyun
- 낮음 · 한 글자 차이 · hundred ↔ thehundreds
- 낮음 · 한 글자 차이 · jaehee ↔ taehee
- 낮음 · 한 글자 차이 · jaewon ↔ jaewxn
- 낮음 · 한 글자 차이 · jaewon ↔ naewon
- 낮음 · 한 글자 차이 · jaewon ↔ taewon
- 낮음 · 한 글자 차이 · jaeyeon ↔ jayeon
- 낮음 · 한 글자 차이 · jaeyoung ↔ jayyoung
- 낮음 · 한 글자 차이 · jaezae ↔ jaezze
- 낮음 · 한 글자 차이 · jaezze ↔ zaezze
- 낮음 · 한 글자 차이 · jangho ↔ kangho
- 낮음 · 한 글자 차이 · janmarie ↔ jaymarie
- 낮음 · 한 글자 차이 · jasminekelly ↔ jasminkelly
- 낮음 · 한 글자 차이 · jayden ↔ kayden
- 낮음 · 한 글자 차이 · jayeon ↔ jayyon
- 낮음 · 한 글자 차이 · jd밴드 ↔ jy밴드
- 낮음 · 한 글자 차이 · jinmoo ↔ jinsoo
- 낮음 · 한 글자 차이 · jinmoo ↔ jinwoo
- 낮음 · 한 글자 차이 · jinsoo ↔ jinwoo
- 낮음 · 한 글자 차이 · jiwoong ↔ xiwoong
- 낮음 · 한 글자 차이 · joanna ↔ moanna
- 낮음 · 한 글자 차이 · johngiven ↔ johngivens
- 낮음 · 한 글자 차이 · johyun ↔ sohyun
- 낮음 · 한 글자 차이 · jundfriends ↔ jungfriends
- 낮음 · 한 글자 차이 · jungin ↔ sungin
- 낮음 · 한 글자 차이 · jy밴드 ↔ ky밴드
- 낮음 · 한 글자 차이 · kamang ↔ kawang
- 낮음 · 한 글자 차이 · kaylin ↔ zaylin
- 낮음 · 한 글자 차이 · kimhanjoo ↔ kimhanjooo
- 낮음 · 한 글자 차이 · kingse ↔ kingshe
- 낮음 · 한 글자 차이 · komori ↔ tomori
- 낮음 · 한 글자 차이 · koomin ↔ woomin
- 낮음 · 한 글자 차이 · leebae ↔ leebaek
- 낮음 · 한 글자 차이 · leegoo ↔ leegoto
- 낮음 · 한 글자 차이 · leegoo ↔ leegyo
- 낮음 · 한 글자 차이 · leekyungminn ↔ leekyungminnn
- 낮음 · 한 글자 차이 · loosendoor ↔ loosendoors
- 낮음 · 한 글자 차이 · loveiscycle ↔ oveiscycle
- 낮음 · 한 글자 차이 · lushroom ↔ nushroom
- 낮음 · 한 글자 차이 · lyumin ↔ lyumln
- 낮음 · 한 글자 차이 · maalib ↔ madlib
- 낮음 · 한 글자 차이 · madgic ↔ maugic
- 낮음 · 한 글자 차이 · manami ↔ minami
- 낮음 · 한 글자 차이 · marviista ↔ marvista
- 낮음 · 한 글자 차이 · mechanic ↔ mechanica
- 낮음 · 한 글자 차이 · milimax ↔ minimax
- 낮음 · 한 글자 차이 · milkyday ↔ milkyjay
- 낮음 · 한 글자 차이 · millennium ↔ millxnnium
- 낮음 · 한 글자 차이 · moahlee ↔ noahlee
- 낮음 · 한 글자 차이 · mokhzolla ↔ mokzolla
- 낮음 · 한 글자 차이 · moonsu ↔ soonsu
- 낮음 · 한 글자 차이 · moreen ↔ morten
- 낮음 · 한 글자 차이 · naewon ↔ taewon
- 낮음 · 한 글자 차이 · nation ↔ notion
- 낮음 · 한 글자 차이 · netasia ↔ newasia
- 낮음 · 한 글자 차이 · nevermind ↔ theneverminds
- 낮음 · 한 글자 차이 · noname ↔ nonamer
- 낮음 · 한 글자 차이 · oneoffthem ↔ oneofthem
- 낮음 · 한 글자 차이 · papercup ↔ paperup
- 낮음 · 한 글자 차이 · papercutz ↔ thepapercuts
- 낮음 · 한 글자 차이 · parang ↔ sarang
- 낮음 · 한 글자 차이 · peaceb ↔ peacep
- 낮음 · 한 글자 차이 · perila ↔ perilla
- 낮음 · 한 글자 차이 · project ↔ projectd
- 낮음 · 한 글자 차이 · riddle ↔ ziddle
- 낮음 · 한 글자 차이 · rocket ↔ rockett
- 낮음 · 한 글자 차이 · rorang ↔ sorang
- 낮음 · 한 글자 차이 · roselia ↔ rosesia
- 낮음 · 한 글자 차이 · sadang ↔ sarang
- 낮음 · 한 글자 차이 · saewoong ↔ sewoong
- 낮음 · 한 글자 차이 · sannie ↔ sunnie
- 낮음 · 한 글자 차이 · santiagonicolas ↔ santiagonicols

기준값은 `scripts/data_checks.py` 맨 위 상수에 있어요. 주소는 모양만 보고 실제로 열어 보지는 않아요.
