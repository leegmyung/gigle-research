# 데이터 검사 (매일 자동)

_자동 생성: `.venv/bin/python scripts/data_checks.py` · 검사일 2026-12-28 · 랩 데이터 2026-12-28 22:51 기준 (데이터 끝 2026-12-28)_

**결과: 통과 24 · 경고 4 · 실패 1**

## 먼저 볼 것

- ❌ **출처별 마지막 수집** — 출처 37개 중 오래된 것 10개: superrookie(raw_kr_selection) 31일, weiv(raw_press) 30일, the(raw_press) 29일, pages(raw_outcome) 29일, manual(raw_outcome) 29일, hello(raw_kr_selection) 29일, festival(raw_kr_gig) 29일, contests(raw_kr_selection) 29일 외 2 · 한 번만 받은 출처 2개는 뺌(dmz(raw_kr_selection), sangsangmadang(raw_kr_selection))  
  → 고치는 법: records/daily_run.log에서 그 출처 줄의 ⚠️를 찾아 수집기를 직접 다시 돌려 본다
- ⚠️ **출처별 가장 최근 신호** — 출처 21개 중 오래된 것 3개: 큐레이션:weiv 42일, 큐레이션:hiphople 19일, 공연:regional 16일  
  → 고치는 법: 그 출처 수집기가 새 글을 못 읽는지(사이트 구조 변경) 확인한다 — 원래 드물게 올리는 곳이면 기준에서 뺀다
- ⚠️ **같은 팀 중복 의심** — 537쌍 (띄어쓰기·대소문자·the 19, 표기 흔들림 8, 같은 링크 주소 151, 같은 날·같은 공연장 한영 표기 6, 로마자 표기 37, 한 글자 차이 280, 짧은 이름 표기 흔들림 36) · 벅스·KOPIS 목록에만 있는 팀이 낀 쌍 393개 뺌: abyss = theabyss, colors = thecolors, coos = thecoos, garden = thegarden, hans = thehans, harry = theharry, hills = thehills, lee = thelee 외 213  
  → 고치는 법: 같은 팀이면 config/artist_aliases.json aliases에 근거와 함께 묶고, 다른 팀이면 distinct에 적는다 (목록은 아래 '자세히')
- ⚠️ **팀 표 신인 확인·장르 확신도 분포** — newcomer_check: first_seen 22,275 · verified 8,944 · kopis_only 1,465 · unverified 547 / genre_confidence: (빈칸) 18,192 · profile 10,088 · inferred 2,921 · inferred_low 1,286 · review 653 · press 91 — 모르는 값: review  
  → 고치는 법: export_lab_data.py의 newcomer_check·genre_confidence 값 목록과 data_checks.py NEWCOMER_CHECKS·GENRE_CONFIDENCES를 맞춘다
- ⚠️ **알림 날짜·중복** — 알림 159건 · 이상한 미래 날짜 0건 · 중복 11건 — 중복: new_gig ordinaryjoe 2026-12-31, new_gig 고스턴 2026-12-31, new_gig 다이섹티스트 2026-12-31, new_gig 두억시니 2026-12-31, new_gig 드림파이 2027-01-03, new_gig 버스데이신드롬 2027-01-03, new_gig 블랙테일 2026-12-31, new_gig 오피아 2027-01-03 외 3  
  → 고치는 법: 미래 날짜는 build_alerts.py의 날짜 고르기, 중복은 공연장 표기 차이('대구 제임스레코드'/'제임스레코드' 등)를 config/venue_aliases.json에 묶는다

## 전체 검사

| 상태 | 검사 | 기준 | 오늘 값 | 고치는 법 |
|---|---|---|---|---|
| ✅ 통과 | 랩 데이터 갱신 시각 | 1일 넘게 안 바뀌면 실패 | 2026-12-28 22:51 (0일 전) | daily_run.sh의 export_lab_data.py 줄이 실패했는지 records/daily_run.log 확인 |
| ✅ 통과 | meta.json 행 수 = 실제 CSV 행 수 | 다르면 실패 (내보내기가 중간에 끊긴 것) | 표 8개 모두 일치 | .venv/bin/python scripts/export_lab_data.py 를 다시 돌린다 |
| ✅ 통과 | 전날 대비 행 수 | 어제 20행 이상인 표가 30% 넘게 줄면 실패, 50% 넘게 늘면 경고 | 변화: signals 127,518→127,943, teams 33,155→33,231, links 32,778→33,267, videos 12,375→12,491, images 836→843, players 4,146→4,220 | 줄었으면 그날 수집·적재 로그 확인(수집 실패·연결표 오류), 늘었으면 같은 행이 두 번 들어갔는지 확인 |
| ❌ 실패 | 출처별 마지막 수집 | 성공 수집이 2일 넘으면 경고, 7일 넘으면 실패 | 출처 37개 중 오래된 것 10개: superrookie(raw_kr_selection) 31일, weiv(raw_press) 30일, the(raw_press) 29일, pages(raw_outcome) 29일, manual(raw_outcome) 29일, hello(raw_kr_selection) 29일, festival(raw_kr_gig) 29일, contests(raw_kr_selection) 29일 외 2 · 한 번만 받은 출처 2개는 뺌(dmz(raw_kr_selection), sangsangmadang(raw_kr_selection)) | records/daily_run.log에서 그 출처 줄의 ⚠️를 찾아 수집기를 직접 다시 돌려 본다 |
| ⚠️ 경고 | 출처별 가장 최근 신호 | 공연·발매·큐레이션 출처의 오늘 이전 마지막 신호가 14일 넘으면 경고, 45일 넘거나 없으면 실패 (선정·지원은 제외) | 출처 21개 중 오래된 것 3개: 큐레이션:weiv 42일, 큐레이션:hiphople 19일, 공연:regional 16일 | 그 출처 수집기가 새 글을 못 읽는지(사이트 구조 변경) 확인한다 — 원래 드물게 올리는 곳이면 기준에서 뺀다 |
| ✅ 통과 | 미래 날짜 신호 | 공연이 아닌 신호가 미래 날짜면 경고, 공연도 365일 넘게 뒤면 경고 | 0건 | 그 출처 수집기의 날짜 읽기(연도 추정·발표일 대신 행사일)를 확인한다 |
| ✅ 통과 | 신호의 팀이 팀 표에 있나 | 제외 목록 팀 말고 팀 표에 없는 신호가 있으면 실패 | 없는 팀 신호 0건 / 127,943건 (제외 목록 팀 신호 605건은 정상) | export_lab_data.py의 signals·teams 쿼리가 같은 sig 조건을 쓰는지 확인 (한쪽만 거르면 생김) |
| ✅ 통과 | 링크·사진·영상의 팀이 팀 표에 있나 | 표마다 팀 표에 없는 팀 비율이 15% 넘으면 경고 | links 558/33,267 (1.7%) · images 44/843 (5.2%) · videos 590/12,491 (4.7%) | 신호 없이 프로필만 받은 팀(멜론 보강 명단)인지, 팀 키 표기가 달라 못 이은 것인지 몇 개 열어 본다 |
| ⚠️ 경고 | 같은 팀 중복 의심 | 띄어쓰기·대소문자·the, 표기 흔들림(쓰/스·애/에·챠/차·즈/스·앞의 더), 같은 링크 주소(높음), 한글 로마자 표기(중간)가 있으면 경고 — 한 글자 차이(낮음)는 목록만. 벅스·KOPIS 목록에만 있는 팀끼리의 쌍, 그런 팀이 낀 한 글자 차이는 뺌 | 537쌍 (띄어쓰기·대소문자·the 19, 표기 흔들림 8, 같은 링크 주소 151, 같은 날·같은 공연장 한영 표기 6, 로마자 표기 37, 한 글자 차이 280, 짧은 이름 표기 흔들림 36) · 벅스·KOPIS 목록에만 있는 팀이 낀 쌍 393개 뺌: abyss = theabyss, colors = thecolors, coos = thecoos, garden = thegarden, hans = thehans, harry = theharry, hills = thehills, lee = thelee 외 213 | 같은 팀이면 config/artist_aliases.json aliases에 근거와 함께 묶고, 다른 팀이면 distinct에 적는다 (목록은 아래 '자세히') |
| ✅ 통과 | 정답 '셈' 판정 일관성 | 기성 팀이 섞인 정답(burock_main, hello_rookie, kma_genre, mucon)은 첫 발매 5년 이내만 셈, 나머지는 모두 셈 — 다르면 실패 | 불일치 0건 · 확인 못 함 57건(팀 표에서 뺀 팀 7 · 신호 없는 정답 팀 50 — 둘 다 첫 발매일로 다시 셀 수 없어 정상) / 정답 1382행 | 흔한 원인: config/debut_overrides.json 을 고친 뒤 load_pg 를 다시 안 돌림(DB ref.debut_overrides 가 옛 판) → load_pg → export. 아니면 sql/kr/00_core_views.sql의 v_outcome·v_team_profile과 export_lab_data.py의 팀 표 첫 발매 규칙이 같은지 확인 |
| ✅ 통과 | B등급 정답의 5년 규칙 | source_roles.json에서 B등급('첫 발매 5년 이내 팀만 셈')인 정답이 실제 5년 규칙 목록에 없으면 경고 | B등급 4개 중 규칙 밖 0개 | 그 정답을 csv_schema.CAREER_FILTERED·ref.outcome_tier에 넣거나, 설명에서 5년 규칙 예외라고 적는다 |
| ✅ 통과 | '같은 집안' 표시 | 점수 출처 표시(same_house_scored)는 집안 출처가 있을 때만 — 어긋나면 실패, 규칙이 켜졌는데 표시 0건이면 경고 | 표시 64건 (점수 출처 포함 22건) · 켜진 짝 3개 | export_lab_data.same_house_flags와 config same_house(apply=true) 짝을 확인 |
| ✅ 통과 | 장르 미분류 | 프로필 있는 팀 중 장르 빈칸이 20% 넘으면 경고, 60% 넘으면 실패 | 프로필 팀 565/9,237 (6.1%) · 전체 팀 54.7% | build_dashboard_data._infer_genres의 장르 이름표에 새 표기(멜론·스포티파이 장르)를 추가한다 |
| ✅ 통과 | 첫 발매일 보유율 | 프로필 있는 팀 중 첫 발매일이 있는 비율이 90% 밑이면 경고, 70% 밑이면 실패 | 프로필 팀 8954/9,237 (96.9%) · 전체 팀 27.1% | 멜론·스포티파이 프로필 수집기가 발매일을 못 읽는지(페이지 구조 변경) 확인한다 |
| ✅ 통과 | 링크·사진 주소 모양 | https가 아니거나 플랫폼 주소가 아니면 이상 — 하나라도 있으면 경고, 2% 넘으면 실패 (주소를 실제로 열어 보지는 않음) | 이상 0건 / 34,110건 (0.0%) | export_lab_data._link_url·image_rows의 주소 규칙(URL_TEMPLATES·IMAGE_CACHE_HOSTS)을 확인 |
| ✅ 통과 | 점수 상위 100팀 중 프로필 없음 | 프로필(멜론·스포티파이)이 없는 팀 비율이 30% 넘으면 경고, 80% 넘으면 실패 — 프로필이 없으면 신인인지 기성인지 모름 | 2/100팀 (2.0%) — 상위부터: 언더플로우, 에리즈 | scripts/melon_names.py 보강 명단에 점수 상위 팀을 먼저 넣는다 (멜론 상세 페이지 차단이면 스포티파이로) |
| ✅ 통과 | 점수 스냅샷 | 오늘 스냅샷이 있어야 하고, 제외 목록 팀이나 팀 표에 없는 팀이 들어 있으면 경고 | 2026-12-28 · 300팀 | export_lab_data.py → lab_snapshot.py 순서로 다시 돌린다 (스냅샷이 옛 팀 표로 계산된 것) |
| ✅ 통과 | 앱 보조 데이터 8개 | meta.json extras 목록에 다 있고, 파일이 있고 비어 있지 않아야 함 — 하나라도 빠지면 실패 | 모두 있음 (갱신 2026-12-28 23:09) | daily_run.sh의 앱 보조 데이터 묶음(build_app_extras.sh)이 실패했는지 records/daily_run.log 확인 후 다시 돌린다 |
| ⚠️ 경고 | 팀 표 신인 확인·장르 확신도 분포 | newcomer_check·genre_confidence 칸에 정해진 값만 — 모르는 값이 있으면 경고 (분포는 참고) | newcomer_check: first_seen 22,275 · verified 8,944 · kopis_only 1,465 · unverified 547 / genre_confidence: (빈칸) 18,192 · profile 10,088 · inferred 2,921 · inferred_low 1,286 · review 653 · press 91 — 모르는 값: review | export_lab_data.py의 newcomer_check·genre_confidence 값 목록과 data_checks.py NEWCOMER_CHECKS·GENRE_CONFIDENCES를 맞춘다 |
| ⚠️ 경고 | 알림 날짜·중복 | 공연·선정 기반 알림 말고는 미래 날짜면 경고, 어떤 알림도 365일 넘게 뒤면 경고, 같은 종류·팀·날짜가 두 번이면 경고 | 알림 159건 · 이상한 미래 날짜 0건 · 중복 11건 — 중복: new_gig ordinaryjoe 2026-12-31, new_gig 고스턴 2026-12-31, new_gig 다이섹티스트 2026-12-31, new_gig 두억시니 2026-12-31, new_gig 드림파이 2027-01-03, new_gig 버스데이신드롬 2027-01-03, new_gig 블랙테일 2026-12-31, new_gig 오피아 2027-01-03 외 3 | 미래 날짜는 build_alerts.py의 날짜 고르기, 중복은 공연장 표기 차이('대구 제임스레코드'/'제임스레코드' 등)를 config/venue_aliases.json에 묶는다 |
| ✅ 통과 | 공연장 좌표·크기 보유율 (공연 밤 기준) | 좌표 85% 밑 경고·60% 밑 실패, 크기 70% 밑 경고·40% 밑 실패 ('공연장 미정' 제외) | 좌표 17,546/18,452 (95.1%) · 크기 14,925/18,452 (80.9%) — 크기 빠진 곳(밤 많은 순): 펫사운즈 341, 카페 아이다호 189, 고인물 125, 달빛산책 76, 벡스코 66, 제이에스아트홀&뮤직바 52, 킨텍스 42, 인피니티클럽 40 외 739 | 공연 많은 공연장부터 config/venue_capacity.json(크기)·좌표 캐시를 채운다 — 아래 값의 '빠진 곳'부터 |
| ✅ 통과 | 공연장 목록(venues_kr) 짝 못 찾은 곳 | 짝 없는 공연장의 공연 밤이 10% 넘으면 경고 ('공연장 미정'·기획/레이블/행사 인스타 계정·not_venue 이름 제외) | 164곳 · 공연 밤 526/18,195 (2.9%) · 공연장 아님 257밤 뺌 — 스케치홀 23, @djpy0 15, @sacrificing_everything 12, @shelterseoul_ 12, @wav_kr 12, @argaseoul 11, K-POP STAGE 11, @_www.pider.nxt 10 외 156 | config/venues_kr.json에 공연장(aliases 포함)을 추가하거나, 인스타 계정명(@…)이면 공연장 연결표에 대표 이름으로 묶는다 |
| ✅ 통과 | 정답 발표 일정 | 예상 발표 달이 끝나고 30일 안에 새 정답(페스티벌은 그해 라인업)이 들어옴 | 늦음 0곳 / 일정 16곳 | docs/outcome_calendar.md 절차대로 발표를 확인해 data/raw/raw_outcome_*_manual_*.csv 로 넣기(발표가 미뤄졌으면 config/outcome_calendar.json months 수정) |
| ✅ 통과 | DB 신호 수 = 랩 신호 수 | 차이가 1% 넘으면 경고 | DB 127,943행 · 랩 127,943행 | 적재(load_pg.py) 뒤 export_lab_data.py가 안 돌았거나 실패한 것 — 다시 돌린다 |
| ✅ 통과 | 등록 안 된 정답 프로그램 | ref.outcome_tier에 없는 정답 프로그램이 있으면 실패 (조용히 빠짐) | 0개 | csv_schema.OUTCOME_TIER에 등급(mid·final)을 추가하고 다시 적재 |
| ✅ 통과 | 팀 이름·날짜 없는 신호 | 합쳐서 1% 넘으면 경고 (랩에서 빠짐) | 팀 없음 23건 · 날짜 없음 0건 / 128,393건 (0.0%) | 그 출처 수집기의 이름·날짜 읽기를 확인 |
| ✅ 통과 | 5년 규칙 목록 DB = 코드 | ref.outcome_tier.career_filtered와 csv_schema.CAREER_FILTERED가 다르면 실패 | 같음 (burock_main, hello_rookie, kma_genre, mucon) | load_pg.py를 다시 돌려 ref 표를 코드 값으로 맞춘다 |
| ✅ 통과 | 멜론 본인 음반 첫 발매(first_release_own) | 최신 멜론 프로필 중 보유율 50% 밑이면 경고, 본인 음반이 전체보다 이르면(계산 오류) 경고 | 본인 음반 첫 발매 8209/9364 (87.7%) · 전체 첫 발매 9067 · 본인 음반이 3년 넘게 늦은 프로필 639개 · 본인이 더 이른 오류 0개 | collect_artists.py --refresh가 7일마다 다시 받아 채움 — '늦은 프로필'은 참여·소속 음반 때문에 첫 발매가 앞당겨졌던 팀(뷰가 본인 음반 기준으로 바로잡음) |
| ✅ 통과 | 데뷔일 덮어쓰기 DB 반영 | config/debut_overrides.json 의 데뷔일이 모두 DB ref.debut_overrides 에 같은 날짜로 있음 | config 107팀 · DB 107팀 · 아직 안 들어간 0팀 | load_pg.py 를 다시 돌린 뒤 export_lab_data.py (새 데뷔일이 팀 표·정답 셈에 함께 들어감) |

## 자세히: 같은 팀 중복 의심

- 높음 · 띄어쓰기·대소문자·the · abyss ↔ theabyss
- 높음 · 띄어쓰기·대소문자·the · colors ↔ thecolors
- 높음 · 띄어쓰기·대소문자·the · coos ↔ thecoos
- 높음 · 띄어쓰기·대소문자·the · garden ↔ thegarden
- 높음 · 띄어쓰기·대소문자·the · hans ↔ thehans
- 높음 · 띄어쓰기·대소문자·the · harry ↔ theharry
- 높음 · 띄어쓰기·대소문자·the · hills ↔ thehills
- 높음 · 띄어쓰기·대소문자·the · lee ↔ thelee
- 높음 · 띄어쓰기·대소문자·the · loft ↔ theloft
- 높음 · 띄어쓰기·대소문자·the · lucete ↔ thelucete
- 높음 · 띄어쓰기·대소문자·the · mind ↔ themind
- 높음 · 띄어쓰기·대소문자·the · mondayfeeling ↔ themondayfeeling
- 높음 · 띄어쓰기·대소문자·the · moss ↔ themoss
- 높음 · 띄어쓰기·대소문자·the · one ↔ theone
- 높음 · 띄어쓰기·대소문자·the · percnt ↔ thepercnt
- 높음 · 띄어쓰기·대소문자·the · pictures ↔ thepictures
- 높음 · 띄어쓰기·대소문자·the · scene ↔ thescene
- 높음 · 띄어쓰기·대소문자·the · seoul ↔ theseoul
- 높음 · 띄어쓰기·대소문자·the · the이재훈 ↔ 이재훈
- 높음 · 표기 흔들림 · 더스트레이 ↔ 스트레이
- 높음 · 표기 흔들림 · 더어쿠스틱 ↔ 어쿠스틱
- 높음 · 표기 흔들림 · 더히치하이커 ↔ 히치하이커
- 높음 · 표기 흔들림 · 래드클라인 ↔ 레드클라인
- 높음 · 표기 흔들림 · 미래도시 ↔ 미레도시
- 높음 · 표기 흔들림 · 앨리스유 ↔ 엘리스유
- 높음 · 표기 흔들림 · 앨리워드 ↔ 엘리워드
- 높음 · 표기 흔들림 · 헬리비전 ↔ 헬리비젼
- 높음 · 같은 링크 주소 · 00 ↔ rack (www.instagram.com)
- 높음 · 같은 링크 주소 · 00 ↔ roxy (www.instagram.com)
- 높음 · 같은 링크 주소 · 00 ↔ seohyuna (www.instagram.com)
- 높음 · 같은 링크 주소 · 01 ↔ 정용찬 (www.instagram.com)
- 높음 · 같은 링크 주소 · 7ip7o3 ↔ tiptoe (www.instagram.com)
- 높음 · 같은 링크 주소 · 9 ↔ 9와숫자들 (www.instagram.com)
- 높음 · 같은 링크 주소 · __non_artist__ ↔ artois (www.instagram.com)
- 높음 · 같은 링크 주소 · __non_artist__ ↔ bojvck (www.instagram.com)
- 높음 · 같은 링크 주소 · __non_artist__ ↔ geda (www.instagram.com)
- 높음 · 같은 링크 주소 · __non_artist__ ↔ 듀겜보이즈 (www.instagram.com)
- 높음 · 같은 링크 주소 · __non_artist__ ↔ 디어데몬 (www.instagram.com)
- 높음 · 같은 링크 주소 · __non_artist__ ↔ 브론 (www.instagram.com)
- 높음 · 같은 링크 주소 · __non_artist__ ↔ 승택 (www.instagram.com)
- 높음 · 같은 링크 주소 · afb ↔ 아이온 (www.instagram.com)
- 높음 · 같은 링크 주소 · aiai ↔ 사랑 (open.spotify.com)
- 높음 · 같은 링크 주소 · aiiyh ↔ 아이노이즈 (www.instagram.com)
- 높음 · 같은 링크 주소 · audiogothh ↔ levy (www.instagram.com)
- 높음 · 같은 링크 주소 · audiogothh ↔ 오디오고스 (www.instagram.com)
- 높음 · 같은 링크 주소 · avantgardevak ↔ avantgardevakakavansernu (www.instagram.com)
- 높음 · 같은 링크 주소 · awordlessorange ↔ 沉默橙乐队 (www.instagram.com)
- 높음 · 같은 링크 주소 · badassgatsby ↔ 개츠비너무나빠 (www.instagram.com)
- 높음 · 같은 링크 주소 · becur ↔ 비컬 (music.bugs.co.kr)
- 높음 · 같은 링크 주소 · billionhappy ↔ yihan (www.instagram.com)
- 높음 · 같은 링크 주소 · bleakre ↔ 양승준 (www.instagram.com)
- 높음 · 같은 링크 주소 · chapter22 ↔ 챕터22 (www.instagram.com)
- 높음 · 같은 링크 주소 · choijungae ↔ 융 (www.instagram.com)
- 높음 · 같은 링크 주소 · chs ↔ lazyneet (www.instagram.com)
- 높음 · 같은 링크 주소 · citijeong ↔ 시티정 (www.instagram.com)
- 높음 · 같은 링크 주소 · cockrasher ↔ 카크래셔 (www.instagram.com)
- 높음 · 같은 링크 주소 · cosmonott ↔ 박범진 (www.instagram.com)
- 높음 · 같은 링크 주소 · culthates ↔ 허준호 (www.instagram.com)
- 높음 · 같은 링크 주소 · cynico ↔ cy니코 (www.instagram.com)
- 높음 · 같은 링크 주소 · daisygun ↔ 데이지건 (www.instagram.com)
- 높음 · 같은 링크 주소 · ddd ↔ dddd35u (www.instagram.com)
- 높음 · 같은 링크 주소 · def ↔ jayb (www.melon.com)
- 높음 · 같은 링크 주소 · desonide ↔ 데소나이드 (www.instagram.com)
- 높음 · 같은 링크 주소 · dguru ↔ dgurusin (www.instagram.com)
- 높음 · 같은 링크 주소 · dim ↔ 딤 (www.instagram.com)
- 높음 · 같은 링크 주소 · dimorex ↔ 디모렉스 (www.instagram.com)
- 높음 · 같은 링크 주소 · djllyoonj ↔ llyoonj (www.instagram.com)
- 높음 · 같은 링크 주소 · donghoonhan ↔ mohani (www.instagram.com)
- 높음 · 같은 링크 주소 · donghyeonseo ↔ 서동현 (www.instagram.com)
- 높음 · 같은 링크 주소 · doomkat ↔ 둠캣 (www.instagram.com)
- 높음 · 같은 링크 주소 · el ↔ 형스카이 (music.bugs.co.kr)
- 높음 · 같은 링크 주소 · eunboshim ↔ shimeunboss (www.instagram.com)
- 높음 · 같은 링크 주소 · ewe ↔ 에로틱웜즈익스히비션 (www.instagram.com)
- 높음 · 같은 링크 주소 · firstaid ↔ 허민 (www.instagram.com)
- 높음 · 같은 링크 주소 · flame ↔ 트래비스스캇 (www.instagram.com)
- 높음 · 같은 링크 주소 · fog ↔ 포그 (www.instagram.com)
- 높음 · 같은 링크 주소 · future ↔ futureplutohendrix (www.instagram.com)
- 높음 · 같은 링크 주소 · gimagine ↔ 김하진 (www.instagram.com)
- 높음 · 같은 링크 주소 · grandcinemathemepark ↔ 그랜드시네마파크 (www.instagram.com)
- 높음 · 같은 링크 주소 · groupsoundjannabi ↔ 잔나비 (www.instagram.com)
- 높음 · 같은 링크 주소 · gummy ↔ 거미gummy (www.melon.com)
- 높음 · 같은 링크 주소 · hedgehog ↔ 헤지호그 (www.instagram.com)
- 높음 · 같은 링크 주소 · heejungoh ↔ 오희정 (www.instagram.com)
- 높음 · 같은 링크 주소 · hill ↔ 힐 (www.instagram.com)
- 높음 · 같은 링크 주소 · hyejin ↔ 혜진 (www.instagram.com)
- 높음 · 같은 링크 주소 · jeongminmoon ↔ moongoamerica (www.instagram.com)
- 높음 · 같은 링크 주소 · jia ↔ 지아 (www.instagram.com)
- 높음 · 같은 링크 주소 · kimdongwoon ↔ 김동원 (www.instagram.com)
- 높음 · 같은 링크 주소 · kimildu ↔ 김일두 (www.instagram.com)
- 높음 · 같은 링크 주소 · kimoki ↔ 김오키 (www.instagram.com)
- 높음 · 같은 링크 주소 · kimoki ↔ 퇴마왕김오키 (www.instagram.com)
- 높음 · 같은 링크 주소 · kimseungjoo ↔ 김승주 (www.instagram.com)
- 높음 · 같은 링크 주소 · konradbecker ↔ 콘라드 (www.instagram.com)
- 높음 · 같은 링크 주소 · leaveourtears ↔ 리브아워티어스 (www.instagram.com)
- 높음 · 같은 링크 주소 · levy ↔ 오디오고스 (www.instagram.com)
- 높음 · 같은 링크 주소 · meldy ↔ meldy멜디 (www.melon.com)
- 높음 · 같은 링크 주소 · mewn ↔ muin (www.instagram.com)
- 높음 · 같은 링크 주소 · mhd ↔ 메리헤이데이 (www.instagram.com)
- 높음 · 같은 링크 주소 · midasbeats ↔ musicbardelight (www.instagram.com)
- 높음 · 같은 링크 주소 · miki ↔ 金美希kimmiki (www.instagram.com)
- 높음 · 같은 링크 주소 · mitsooya ↔ mitsu (www.instagram.com)
- 높음 · 같은 링크 주소 · mj ↔ mj써니사이드 (www.melon.com)
- 높음 · 같은 링크 주소 · naun ↔ 나언 (www.instagram.com)
- 높음 · 같은 링크 주소 · nibuy ↔ 니바이 (www.instagram.com)
- 높음 · 같은 링크 주소 · pakaowlla ↔ 파카울라 (www.instagram.com)
- 높음 · 같은 링크 주소 · paperpickle ↔ 페이퍼피클 (www.instagram.com)
- 높음 · 같은 링크 주소 · pluggboi ↔ 플럭보이 (www.instagram.com)
- 높음 · 같은 링크 주소 · plzy ↔ plzy플리지 (www.melon.com)
- 높음 · 같은 링크 주소 · ps ↔ 사공 (www.instagram.com)
- 높음 · 같은 링크 주소 · qfrompeace ↔ qthetrumpet (www.instagram.com)
- 높음 · 같은 링크 주소 · remjithunder ↔ 렘지썬더 (www.instagram.com)
- 높음 · 같은 링크 주소 · roxy ↔ seohyuna (www.instagram.com)
- 높음 · 같은 링크 주소 · sinko ↔ 신코 (www.instagram.com)
- 높음 · 같은 링크 주소 · sionjung ↔ 시온 (www.instagram.com)
- 높음 · 같은 링크 주소 · sonicstones소닉스톤즈official ↔ 소닉스톤즈 (www.instagram.com)
- 높음 · 같은 링크 주소 · sun ↔ sunshinehwang (www.instagram.com)
- 높음 · 같은 링크 주소 · sundaylee ↔ 선데이리 (www.instagram.com)
- 높음 · 같은 링크 주소 · telematicvisions ↔ テレマビ (www.instagram.com)
- 높음 · 같은 링크 주소 · thereseters더 ↔ 더리셋터즈 (www.instagram.com)
- 높음 · 같은 링크 주소 · thereseters더 ↔ 리셋터즈 (www.instagram.com)
- 높음 · 같은 링크 주소 · tomoreraw ↔ 투모로우 (www.instagram.com)
- 높음 · 같은 링크 주소 · tsu1nosora ↔ 유령빛 (www.instagram.com)
- 높음 · 같은 링크 주소 · tsuku ↔ tsukumd (www.instagram.com)
- 높음 · 같은 링크 주소 · unoff ↔ unofficialboyy (www.instagram.com)
- 높음 · 같은 링크 주소 · unoff ↔ 언오피셜보이 (www.instagram.com)
- 높음 · 같은 링크 주소 · unofficialboyy ↔ 언오피셜보이 (www.instagram.com)
- 높음 · 같은 링크 주소 · wallwall ↔ 월월 (www.instagram.com)
- 높음 · 같은 링크 주소 · wifematerial ↔ 와이프마테리얼 (www.instagram.com)
- 높음 · 같은 링크 주소 · wiki ↔ 위키 (www.instagram.com)
- 높음 · 같은 링크 주소 · winterback ↔ 루트 (www.instagram.com)
- 높음 · 같은 링크 주소 · yetsuby ↔ 예츠비 (www.instagram.com)
- 높음 · 같은 링크 주소 · youngin ↔ 권영인 (www.instagram.com)
- 높음 · 같은 링크 주소 · youthlim流水林 ↔ 유수림 (www.instagram.com)
- 높음 · 같은 링크 주소 · zino ↔ 지노 (www.instagram.com)
- 높음 · 같은 링크 주소 · ㄹㅂㅌㅁ ↔ 로보토미 (www.instagram.com)
- 높음 · 같은 링크 주소 · 長谷川陽平 ↔ 하세가와요헤이 (www.instagram.com)
- 높음 · 같은 링크 주소 · 고릴라 ↔ 허유민 (www.instagram.com)
- 높음 · 같은 링크 주소 · 공원 ↔ 김지원 (www.instagram.com)
- 높음 · 같은 링크 주소 · 구수아 ↔ 구수해요구수아 (www.instagram.com)
- 높음 · 같은 링크 주소 · 김모레 ↔ 김모레김 (www.instagram.com)
- 높음 · 같은 링크 주소 · 김민지 ↔ 벨루지아belodia (www.instagram.com)
- 높음 · 같은 링크 주소 · 김수잔 ↔ 수잔 (www.instagram.com)
- 높음 · 같은 링크 주소 · 김영석 ↔ 김영석밴드 (www.instagram.com)
- 높음 · 같은 링크 주소 · 김오키 ↔ 퇴마왕김오키 (www.instagram.com)
- 높음 · 같은 링크 주소 · 김한울 ↔ 싱어송라이터김한울 (www.instagram.com)
- 높음 · 같은 링크 주소 · 나비춤 ↔ 나비춤navitumナビツム (www.instagram.com)
- 높음 · 같은 링크 주소 · 노승환 ↔ 승환 (www.instagram.com)
- 높음 · 같은 링크 주소 · 녹 ↔ 밴드 (www.instagram.com)
- 높음 · 같은 링크 주소 · 다빈밴드ydbb ↔ 유다빈밴드 (www.instagram.com)
- 높음 · 같은 링크 주소 · 델리움 ↔ 밴드델리움 (www.instagram.com)
- 높음 · 같은 링크 주소 · 동화 ↔ 동화입니다 (www.instagram.com)
- 높음 · 같은 링크 주소 · 딘딘 ↔ 딘딘dindin (www.melon.com)
- 높음 · 같은 링크 주소 · 리도어 ↔ 어redoor (www.instagram.com)
- 높음 · 같은 링크 주소 · 문채솔 ↔ 채솔 (www.instagram.com)
- 높음 · 같은 링크 주소 · 미나미 ↔ 미나미ofrescene (www.melon.com)
- 높음 · 같은 링크 주소 · 미닝리스 ↔ 밴드미닝리스 (www.instagram.com)
- 높음 · 같은 링크 주소 · 미미크리엑스 ↔ 엑스 (www.instagram.com)
- 높음 · 같은 링크 주소 · 밴드bandklaff ↔ 클라프 (www.instagram.com)
- 높음 · 같은 링크 주소 · 밴드소울트레인 ↔ 소울트레인 (www.instagram.com)
- 높음 · 같은 링크 주소 · 밴드커서 ↔ 커서 (www.instagram.com)
- 높음 · 같은 링크 주소 · 밴드트리케라톱스 ↔ 트리케라톱스 (www.instagram.com)
- 높음 · 같은 링크 주소 · 밴드한가 ↔ 한가 (www.instagram.com)
- 높음 · 같은 링크 주소 · 비제로 ↔ 비제로ビゼロ (www.instagram.com)
- 높음 · 같은 링크 주소 · 비지 ↔ 비지bizzy (www.melon.com)
- 높음 · 같은 링크 주소 · 식케이 ↔ 식케이sikk (www.melon.com)
- 높음 · 같은 링크 주소 · 아넌딜라이트 ↔ 아넌딜라이트anandelight (www.melon.com)
- 높음 · 같은 링크 주소 · 아뮤하 ↔ 아톰뮤직하트 (www.instagram.com)
- 높음 · 같은 링크 주소 · 안마루 ↔ 안마루ahnmaru (www.instagram.com)
- 높음 · 같은 링크 주소 · 유노윤호 ↔ 유노윤호uknow (www.melon.com)
- 높음 · 같은 링크 주소 · 음성녹음 ↔ 음성녹음音聲錄音recordthevoicemessage (www.instagram.com)
- 높음 · 같은 링크 주소 · 재규어트윈 ↔ 잭워트윈 (www.instagram.com)
- 높음 · 같은 링크 주소 · 정홍일 ↔ 정홍일밴드 (www.instagram.com)
- 높음 · 같은 링크 주소 · 제이유나 ↔ 준에이 (www.instagram.com)
- 높음 · 같은 링크 주소 · 제이켠 ↔ 제이켠jkyun (www.melon.com)
- 높음 · 같은 링크 주소 · 크램 ↔ 크램공식계정 (www.instagram.com)
- 높음 · 같은 링크 주소 · 키디비 ↔ 키디비kittib (www.melon.com)
- 높음 · 같은 링크 주소 · 한동 ↔ 한동규 (www.instagram.com)
- 높음 · 같은 링크 주소 · 현진 ↔ 현진straykids (www.melon.com)
- 높음 · 같은 날·같은 공연장 한영 표기 · bbalegunjohde ↔ 빨래건조대 (2026-12-05 축제 (을지로) 등 1번 같은 무대 · 발음 같음 · 같은 공연을 출처마다 한 이름씩만 적음(같은 팀 정황) · 인스타·멜론으로 확인 못 함)
- 높음 · 같은 날·같은 공연장 한영 표기 · colors ↔ 컬러즈 (2025-11-01 오방가르드 등 1번 같은 무대 · 발음 같음 · 같은 공연을 출처마다 한 이름씩만 적음(같은 팀 정황) · 인스타·멜론으로 확인 못 함)
- 높음 · 같은 날·같은 공연장 한영 표기 · delaycat ↔ 딜레이캣 (2024-10-26 오방가르드 등 1번 같은 무대 · 발음 같음 · 같은 공연을 출처마다 한 이름씩만 적음(같은 팀 정황) · 인스타·멜론으로 확인 못 함)
- 높음 · 같은 날·같은 공연장 한영 표기 · getbetter ↔ 겟베러 (2022-07-02 A.O.R 등 4번 같은 무대 · 발음 같음 · 한 출처가 두 이름을 같이 적은 공연 있음 · 인스타·멜론으로 확인 못 함)
- 높음 · 같은 날·같은 공연장 한영 표기 · musicmantra ↔ 뮤직만트라 (2026-11-29 록집 등 1번 같은 무대 · 발음 같음 · 같은 공연을 출처마다 한 이름씩만 적음(같은 팀 정황) · 인스타·멜론으로 확인 못 함)
- 높음 · 같은 날·같은 공연장 한영 표기 · roxy ↔ 록시 (2026-09-23 채널1969 등 1번 같은 무대 · 발음 같음 · 같은 공연을 출처마다 한 이름씩만 적음(같은 팀 정황) · 인스타·멜론으로 확인 못 함)
- 중간 · 로마자 표기 · 2단지 ↔ 2danji
- 중간 · 로마자 표기 · ggm킴보 ↔ ggmkimbo
- 중간 · 로마자 표기 · la갈비 ↔ lagalbi
- 중간 · 로마자 표기 · 기석 ↔ giseok
- 중간 · 로마자 표기 · 늘보 ↔ neulbo
- 중간 · 로마자 표기 · 덕호씨 ↔ deokhossi
- 중간 · 로마자 표기 · 도현 ↔ dohyeon
- 중간 · 로마자 표기 · 바바바 ↔ bababa
- 중간 · 로마자 표기 · 박지지 ↔ bakjiji
- 중간 · 로마자 표기 · 별은 ↔ byeoleun
- 중간 · 로마자 표기 · 사기소멀 ↔ sagisomeol
- 중간 · 로마자 표기 · 사람하나 ↔ saramhana
- 중간 · 로마자 표기 · 사랑 ↔ sarang
- 중간 · 로마자 표기 · 슬기 ↔ seulgi
- 중간 · 로마자 표기 · 승원 ↔ seungwon
- 중간 · 로마자 표기 · 연준 ↔ yeonjun

기준값은 `scripts/data_checks.py` 맨 위 상수에 있어요. 주소는 모양만 보고 실제로 열어 보지는 않아요.
