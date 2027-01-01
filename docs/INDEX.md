# 문서 색인 (docs/INDEX.md)

> **다음 개발(2027-01-01):** [공연 플랫폼 메타데이터 검수 계획](metadata_qa_plan_2027-01-01.md)

> **새 앱 소개(2026-12-30):** [기글 공연 찾기 — 무엇을 하는 앱인지 · 데이터 출처와 공연 수 · 취향 추천 · 쓴 오픈소스 · 아직 약한 곳](gigs_overview_2026-12-30.md) · [앱 바로 보기](https://leegmyung.github.io/gigle-research/gigs/)

> **방향 전환(2026-12-30):** [공연·파티 찾기 계획](pivot_plan_2026-12-30.md)

> 다음 계획: [A&R 관계도 계획 (2026-12-01)](ar_network_plan_2026-12-01.md)

> **프로토타입 소개 (2026-12-02):** [무엇을 하는 대시보드인지 · 5분 시연 순서 · 숫자 · 아직 약한 곳 · 한 줄 요약](prototype_2026-12-02.md)

> 가장 최근 요약: [아침에 볼 한 장 (2026-11-29)](morning_2026-11-29.md)

> `docs/` 아래 기준 문서와 날짜별 분석·조사 문서를 주제별로 모은 색인입니다. (2026-11-29 기준)
> 프로젝트 전체 안내와 실행 방법은 [README.md](../README.md), 진행 방향과 재개 지점은 [PROJECT.md](../PROJECT.md), 날짜별 경과는 [HISTORY.md](../HISTORY.md)를 보세요.

---

## 핵심 기준 · 요약

| 문서 | 한 줄 설명 |
|---|---|
| [portfolio_summary_2026-11-29.md](portfolio_summary_2026-11-29.md) | 포트폴리오·자소서·면접용 한 장 요약과 스스로 찾은 문제·해결 5가지 |
| [methods.md](methods.md) | 정의·시점 누수 방지·점수 공식 v2·백테스트·성능 숫자 읽는 법·한계 |
| [glossary.md](glossary.md) | 앱 화면의 쉬운 말 ↔ 문서·코드 용어 대조표와 데이터 기본 용어 |
| [source_roles.md](source_roles.md) | 신호 출처 31개의 역할(발굴·보조·제외·검증 대기)과 정답 14개 등급(최상위 상·주요 상·일반 상) |
| [data_dictionary.md](data_dictionary.md) | 원본·공개 표의 칸 이름·단위·출처·갱신 주기(코드에서 자동 생성) |
| [csv_spec.md](csv_spec.md) | 국내 수집 원본 CSV 형식 정의서 |
| [sql/README.md](sql/README.md) | PostgreSQL 분석 9개·검증 8개 SQL 원문과 최신 실행 결과 |
| [tableau/README.md](tableau/README.md) | Tableau 추출 CSV 4종과 시트·계산 필드 설계서 |
| [service_plan.md](service_plan.md) | 음악 스트리밍 서비스 적용안 3가지와 A/B 실험 설계(지표·표본·가드레일) |

---

## 검증 (점수 · 백테스트 · 편향 · 오류 분석)

| 문서 | 한 줄 설명 |
|---|---|
| [validation_expand_2026-11-29.md](validation_expand_2026-11-29.md) | 기준일 10개(2021~2025)·부트스트랩 1,000회 확대 검증 — 11-29 최종 적재 정답 281행: v2 0.830, 안 본 기준일 0.813, 기대 성능 0.80~0.85 (1차 213행: 0.852·0.802) |
| [festival_outcome_test_2026-11-29.md](festival_outcome_test_2026-11-29.md) | 큰 페스티벌 7곳 본무대 첫 출연 정답 재시험 — 정답 미혼입·보조 검증 지표(최종 0.856) 권장 근거 |
| [score_errors_2026-11-29.md](score_errors_2026-11-29.md) | 놓친 정답 379건(1위 신호 0)·헛짚은 팀 377건의 원인별 분해 |
| [early_traces_2026-11-29.md](early_traces_2026-11-29.md) | 놓친 정답 30팀의 가장 이른 흔적 추적(음원 발매 13·라이브 세션 7·응모 3) |
| [feature_lab_2026-11-29.md](feature_lab_2026-11-29.md) | 최근 12개월 발매 수·헬로루키 응모의 점수 특징 시험 결과 |
| [score_leak_audit_2026-11-28.md](score_leak_audit_2026-11-28.md) | 신인 판정(멜론 프로필) 사후 수집 편향 점검과 '같은 기준 판' 비교 |
| [genre_bias_audit_2026-11-28.md](genre_bias_audit_2026-11-28.md) | 확인된 장르의 사후 수집 편향 점검과 '장르 처음 확인한 날' 도입 |
| [score_drift_2026-11-28.md](score_drift_2026-11-28.md) | 11-28 새벽 교차 검증에서 v0가 앞섰던 이유(2023 기준일 표본 편차) 점검 |
| [similar_teams.md](similar_teams.md) | 비슷한 팀 유사도가 실제 같은 진로를 맞히는지 검증(둘러보기용 판정) |
| [score_tuning.md](score_tuning.md) | 기준일 하나씩 빼는 교차 검증으로 가중치 10,368가지 비교(자동 생성) |
| [score_model.md](score_model.md) | 손 공식(v2) 대 로지스틱 회귀 비교·선행 기간·점수 안정성 |
| [feature_lab.md](feature_lab.md) | 점수 새 특징 10종 추가 교차 검증 실험(채택 기준 +0.005 미달) |
| [rule_leakage.md](rule_leakage.md) | 유명 팀 제외·신인 규칙의 미래 정보 시점 누수 점검 |
| [same_house.md](same_house.md) | 신호 출처와 정답이 같은 주최일 때 적중 부풀림 차단 규칙 |
| [genre_bias.md](genre_bias.md) | 점수 v2의 장르별 편향·쏠림 지수·출처 성적표 |
| [debut_cohort.md](debut_cohort.md) | 첫 발매 뒤 외부 언급 없는 '백지 신인' 코호트 성적표 |
| [missed_analysis.md](missed_analysis.md) | 2025년 이후 최상위·주요 상 팀 중 상위 100 밖이던 팀 분석 |
| [backtrace.md](backtrace.md) | 정답 팀을 거꾸로 따라가 첫 신호·선행 기간을 계산한 결과 |
| [discovery_stage.md](discovery_stage.md) | 발굴 단계(백지→첫 신호→여러 갈래→선정→졸업)별 이후 정답률 |
| [live_sessions.md](live_sessions.md) | 유튜브 라이브 세션 채널 6곳의 선행 신호 평가 |
| [predictions/README.md](predictions/README.md) | 고정일 이후 적중을 추적하는 앞으로 검증 안내 |
| [predictions/2026-11-29.md](predictions/2026-11-29.md) | 2026-11-29 고정 예측 명단(사후 수정 금지) |

---

## 데이터 품질 · 신원 검수

| 문서 | 한 줄 설명 |
|---|---|
| [metadata_quality.md](metadata_quality.md) | 메타데이터 6묶음 관리 기준, 검수 3단계, 품질 숫자 4종, 확인 날짜 꼬리표 운영 규칙 |
| [quality_scorecard.md](quality_scorecard.md) | 상위 50·상위 300·정답 팀 기준 주간 채움률·일치율·최신성·정확도 점수판(자동 생성) |
| [data_checks.md](data_checks.md) | 매일 21시 자동으로 도는 데이터 검사 27종 결과 |
| [outcome_audit_2026-11-28.md](outcome_audit_2026-11-28.md) | 정답 13개 프로그램 회차 점검(부산록페 루키즈 39행·아이돌 19팀 제외, 음악취향Y 보강) |
| [outcome_freshness.md](outcome_freshness.md) | 정답 표의 누락 회차·최신성 점검(11-27) |
| [artist_xref.md](artist_xref.md) | 아티스트 표기 연결표 요약(대표 팀·새로 묶음·정답 연결률·확인 필요 건수) |
| [identity_audit.md](identity_audit.md) | 이름 중심 연결표를 멜론·스포티파이 번호 우선으로 바꿀 때의 시뮬레이션 |
| [link_audit_2026-11-28.md](link_audit_2026-11-28.md) | 새로 붙은 외부 링크(인스타·유튜브·iTunes) 표본 76건 정확도 점검과 차단 목록 |
| [candidate_audit.md](candidate_audit.md) | 인디 신인 발굴 비대상 후보(기성 팀·합동 표기 등) 점검 |
| [newcomer_audit_2026-11-28.md](newcomer_audit_2026-11-28.md) | 상위 300 후보에 데뷔 5년 넘은 기성 팀이 섞였는지 점검 |
| [dormant_check.md](dormant_check.md) | 1년 이상 활동 없는 휴면 팀 점검 및 공연장 수 최근 2년 제한 시험 |
| [top_candidates_review.md](top_candidates_review.md) | 후보 상위 50팀 표본 사람 검증(11-27) |
| [alerts_quality.md](alerts_quality.md) | 데이터 재적재 가짜 알림 제거 및 알림 품질 개선(진짜 비율 37% → 93%) |
| [genre_fill.md](genre_fill.md) | 장르 빈칸 채우기 규칙과 확신도(프로필·기사·추정) |
| [genre_map.md](genre_map.md) | 세부 장르 표기를 큰 갈래(록·포크·힙합·R&B·일렉·재즈·팝)로 묶는 기준 |

---

## 수집 · 지역 · 공연장 · 미디어

| 문서 | 한 줄 설명 |
|---|---|
| [source_expansion_2026-11-29.md](source_expansion_2026-11-29.md) | 벅스 과거 발매(39,065행)·헬로루키 응모(7,261건)·라이브 세션·R&B 인스타·인디고 되짚기 결과 |
| [kopis_coverage.md](kopis_coverage.md) | KOPIS 대중음악 공연 수집 도입으로 늘어난 전국·지방 공연 규모 |
| [kopis_venues.md](kopis_venues.md) | KOPIS 공연시설·홀 ↔ 공연장 마스터 짝짓기(410 → 1,142곳, 좌표 96%·크기 82%) |
| [source_coverage_2026-11-28.md](source_coverage_2026-11-28.md) | 원본 수집기 전수 점검과 2018~2020년 과거 되짚기 결과 |
| [regional_coverage_2026-11-28.md](regional_coverage_2026-11-28.md) | 세종·부산·충청·강원·제주 등 지방 공연장·지역 페스티벌 보강 |
| [festival_coverage_2026-11-28.md](festival_coverage_2026-11-28.md) | 국내 페스티벌 20곳·54회차 라인업 채우기 및 `festival` 역할 분리 |
| [venue_master_gap_2026-11-28.md](venue_master_gap_2026-11-28.md) | 미연결 공연장 줄이기(기획·행사 계정 분리, 별칭·공연장 추가) |
| [venues_kr.md](venues_kr.md) | 한국 공연장·도시 마스터 목록과 커버리지 요약 |
| [venue_ladder.md](venue_ladder.md) | 공연장 크기(S→M→L→XL) 이동 흐름 분석(화면 정보용) |
| [city_profiles.md](city_profiles.md) | 도시별 공연장·활동 팀 프로필과 지방 → 서울 이동 분석 |
| [festival_profiles.md](festival_profiles.md) | 페스티벌별 라인업·신인 비율·페스티벌 간 이동 분석 |
| [lineup_roles.md](lineup_roles.md) | 단독·헤드라이너·서포트 역할 분류와 점수 미반영 근거 |
| [scene_map.md](scene_map.md) | 같은 무대 공동 출연으로 나눈 씬 관계도(사운드 지도) 데이터 |
| [media_coverage.md](media_coverage.md) | 팀 사진·바로 듣기(유튜브·iTunes·스포티파이·MusicBrainz) 보강 규칙과 현황 |
| [followers_plan.md](followers_plan.md) | 플랫폼별 팔로워 시계열 수집 점검과 설계 |
| [fan_history.md](fan_history.md) | 멜론 팬 수 날짜별 누적 기록 요약 |
| [insta_audit.md](insta_audit.md) | 인스타그램 수집 누락 복구(696행) 및 주기 최적화 점검 |

---

## 화면 · UX · 코드 정리

| 문서 | 한 줄 설명 |
|---|---|
| [app_structure_v2.md](app_structure_v2.md) | 앱 정보 구조 v2 설계(홈/찾기/내 것/검증, 전역 검색, 팀 7탭, 공연장 4탭) |
| [ux_review_2026-11-29.md](ux_review_2026-11-29.md) | 화면이 늘어난 뒤 한 바퀴 다시 정돈한 기록(11-29 아침 사진 `ux/2026-11-29/morning/`) |
| [ux/2026-11-29/discover/notes.md](ux/2026-11-29/discover/notes.md) | 발굴 정리 1·2차 — 조건은 왼쪽 한 곳, 필터 접기, 주목 이유는 드문 이유부터 ([사진](ux/2026-11-29/discover/after2_discover.jpg)) |
| [ux/2026-11-29/charts/notes.md](ux/2026-11-29/charts/notes.md) | 차트 정리 — 종류 고르기 한 줄, 차트마다 뜻 한 줄, 같은 색 규칙 ([사진](ux/2026-11-29/charts/after_charts_1280.jpg)) |
| [ux/2026-11-29/home_team/notes.md](ux/2026-11-29/home_team/notes.md) | 홈·팀 페이지 정리 — 반영 대기 줄, 팀 머리 한 줄, 탭 순서, 출처 한 줄 ([홈](ux/2026-11-29/home_team/after_home_1280.jpg) · [팀](ux/2026-11-29/home_team/after_team_1280.jpg)) |
| [ux/2026-11-29/rest/notes.md](ux/2026-11-29/rest/notes.md) | 페스티벌·알림·내 목록 정리와 늦깎이 표시(데이터 → 화면) ([페스티벌](ux/2026-11-29/rest/after_festival_1280.jpg) · [알림](ux/2026-11-29/rest/after_alerts_1280.jpg)) |
| [citymap_reference_2026-11-29.md](citymap_reference_2026-11-29.md) | 도시 지도 시·군·구 확대 + 오른쪽 목록·필터의 참고 원리 ([마포](ux/2026-11-29/citymap/after3_mapo_filters_light_1280.jpeg)) |
| [terms_audit_2026-11-29.md](terms_audit_2026-11-29.md) | 등급·크기 용어 통일(소형·중형·대형·초대형 / 최상위 상·주요 상·일반 상)과 해요체 |
| [design_tokens_audit_2026-11-29.md](design_tokens_audit_2026-11-29.md) | 색·글자·간격·모서리·그림자 토큰 점검, 강조색 두 줄로 앱 전체 바꾸기 |
| [review_rules.md](review_rules.md) | 검수 결과 올리기(GitHub 이슈) → 판정에서 규칙 배우기 → 비슷한 줄 자동 판정 |
| [ux_simplify_2026-11-28.md](ux_simplify_2026-11-28.md) | 처음 온 사람 관점의 단순화 개선안 10개(쉬운 화면 1~3차 근거) |
| [layout_rules.md](layout_rules.md) | 표·목록·카드 정렬 규칙과 숫자·배지 배치 기준 |
| [ui_review_2026-11-28.md](ui_review_2026-11-28.md) | 32화면 × 2폭(데스크톱·모바일) 와이어프레임 대비 점검과 수정 내역 |
| [peer_rising.md](peer_rising.md) | 동료 비교·떠오르는 팀·순위 변화 계산과 화면 표시 |
| [app_cleanup_2026-11-28.md](app_cleanup_2026-11-28.md) | 앱 미사용 코드·CSS·중복 함수 9묶음 점검 보고(1~2단계 정리 근거) |
| [scripts_cleanup_2026-11-28.md](scripts_cleanup_2026-11-28.md) | 파이썬 스크립트 미도달 파일·함수·중복 유틸 점검 보고 |
| [app_rework_plan.md](app_rework_plan.md) | 앱 초기 재설계 작업 목록(11-27 기록) |

---

## 경쟁 서비스 분석 · 사전 조사

| 문서 | 한 줄 설명 |
|---|---|
| [chartmetric_gap_2026-11-28.md](chartmetric_gap_2026-11-28.md) | Chartmetric 대비 화면·기능·분석 빈칸 점검과 반영 계획 |
| [design_spec_from_chartmetric.md](design_spec_from_chartmetric.md) | Chartmetric에서 도출한 레이아웃·밀도·시각화 디자인 기준서 |
| [research_2026-11-27_chartmetric_artist.md](research_2026-11-27_chartmetric_artist.md) | Chartmetric 로그인 관찰 ① — 아티스트·점수·발굴·알림·대시보드 |
| [research_2026-11-27_chartmetric_live.md](research_2026-11-27_chartmetric_live.md) | Chartmetric 로그인 관찰 ② — 공연·공연장·도시·페스티벌 |
| [research_2026-11-27_viberate_inside.md](research_2026-11-27_viberate_inside.md) | Viberate 로그인 관찰 — A&R 차트·공연·페스티벌·도시·알림 |
| [research_2026-11-27_competitor_logic.md](research_2026-11-27_competitor_logic.md) | 경쟁 서비스 4곳의 분석·검증 로직 비교 및 우리 프로젝트 대입 |
| [research_2026-11-27_ops_dashboards.md](research_2026-11-27_ops_dashboards.md) | 매일 보는 업무 대시보드·이상 배너·리포트 양식 조사 |
| [research_2026-11-27_dashboard_patterns.md](research_2026-11-27_dashboard_patterns.md) | 대시보드 화면 구조·계산 분리 패턴 조사 |
| [research_2026-11-27_dashboard_samples.md](research_2026-11-27_dashboard_samples.md) | 음악 업계·스카우팅 대시보드 사례 조사 |
| [research_2026-11-27_design_samples.md](research_2026-11-27_design_samples.md) | 초기 대시보드 디자인 시안 후보 비교 |
| [research_2026-11-27_festivals.md](research_2026-11-27_festivals.md) | 큰 페스티벌 국내 라인업 수집 가능성과 1차 정답 시험 |
| [research_2026-11-28_hiphop_gigs.md](research_2026-11-28_hiphop_gigs.md) | 힙합·R&B 공연 출처 조사(11-28) |
| [research_2026-11-27_hiphop_rnb_sources.md](research_2026-11-27_hiphop_rnb_sources.md) | 힙합·R&B 초기 신호 출처 조사(11-27) |
| [research_2026-11-27_genre_sources.md](research_2026-11-27_genre_sources.md) | 전 장르 확장을 위한 편중 보완 소스 조사 |
| [research_2026-11-27_regional_gigs.md](research_2026-11-27_regional_gigs.md) | 지방 공연장·정기 무대 출처 조사 |
| [research_2026-11-26_festival_foundation_digging.md](research_2026-11-26_festival_foundation_digging.md) | 페스티벌 신인 무대·전국 문화재단·업계 디깅 방식 초기 조사 |

---

## 일일 자동 기록

- `docs/log/YYYY-MM-DD.md` — 매일 21시 자동 실행(`scripts/daily_note.py`)이 수집 건수·경고·커밋 요약을 날짜별로 남깁니다.
