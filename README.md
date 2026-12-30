# Gigle Research (기글 리서치) — 국내 인디 신인을 '뜨기 전에' 찾는 데이터 파이프라인

> 공연·선정·발매·매체 소개 데이터를 매일 모아, 나중에 신인상·주요 신인 프로그램(정답)을 받을 팀을 **미리** 골라낼 수 있는지 SQL로 검증하는 프로젝트입니다.

**공연 찾기 → [/gigs/](https://leegmyung.github.io/gigle-research/gigs/)** — 국내 인디 공연·파티를 이번 주·내 근처·내 취향으로 찾는 새 앱 (만드는 법: [site/README.md](site/README.md))

**바로 보기** · [진행판](https://leegmyung.github.io/gigle-research/) · [앱(대시보드)](https://leegmyung.github.io/gigle-research/dashboard.html) · [SQL 결과](docs/sql/README.md) · [방법론](docs/methods.md) · [용어집](docs/glossary.md)

> **현재 규모·성적 (2026-11-29 최종 적재)** · 신호 **<!--score:signals-->118,291<!--/score-->행** · 팀 **<!--score:teams-->31,074<!--/score-->팀** · 공연장 **1,142곳** · 정답 **<!--score:outcomes-->1,380<!--/score-->행**(773팀, 계산 대상 419팀) · 성적(v3 AUC) **수상·선정 <!--score:award_v2-->0.857<!--/score--> / 페스티벌 <!--score:festival_v2-->0.908<!--/score-->** · 확대 검증(기준일 10개) **<!--score:expand_all10-->0.837<!--/score-->**(안 본 기준일 <!--score:expand_unseen4-->0.808<!--/score-->) · **기대 성능 0.80~0.85**

---

## 무엇을 푸는가

**"국내 신인을 수상·선정 전에 먼저 찾을 수 있나? 몇 달 먼저 찾나?"**

음악 플랫폼·레이블의 발굴 담당자는 작은 공연, 지원사업 선정, 매거진 소개 같은 흩어진 신호를 사람이 직접 훑습니다. 이 프로젝트는 그 신호를 자동으로 모아 한 팀 단위로 묶고, **과거로 돌아가 '그때 알 수 있던 정보만으로' 뽑았다면 맞혔을지**(백테스트)를 숫자로 확인합니다.

## 결과물 한눈에

| 결과물 | 무엇 | 바로 가기 |
|---|---|---|
| 앱 (대시보드) | 메뉴 홈 / 찾기(발굴·차트·공연장·도시·페스티벌) / 내 것(알림·내 목록) / 검증. 위쪽 검색(`/`)으로 팀·공연장·도시·페스티벌을 바로 찾고, 팀 페이지는 탭 7개(개요·공연·영상·사건·점수·관계·선례), 모든 탭 아래 '근거' 줄이 검증 화면으로 이어짐. 검수 결과는 화면에서 바로 올리고, 사람 판정에서 규칙을 배워 비슷한 줄을 자동으로 판정 (브라우저 안 DuckDB로 가중치를 바꿔 직접 확인). 아래 '앱 화면' 절 참고 | [열기](https://leegmyung.github.io/gigle-research/dashboard.html) · [사용 안내](https://leegmyung.github.io/gigle-research/dashboard.html#/help) |
| 주간 엑셀 | 요약·후보 TOP100·이번 주 변화·다가오는 공연·출처 성적표·점수 검증·정의 7시트 (앱과 같은 숫자) | [docs/report/gigle-research_weekly.xlsx](docs/report/gigle-research_weekly.xlsx) |
| Tableau 추출 | 바로 올릴 긴 형식 CSV 4개 + 시트·계산 필드 설계서 | [docs/tableau/](docs/tableau/README.md) |
| 사운드 지도 | 같은 무대 공동 출연으로 나눈 씬 묶음 244개, 묶음별 대표 공연장·상위 후보 | [docs/scene_map.md](docs/scene_map.md) |
| 서비스 기획 | 음악 스트리밍 서비스에 적용하는 3가지 안, A/B 실험 설계(지표·표본 크기·가드레일) | [docs/service_plan.md](docs/service_plan.md) |
| SQL (PostgreSQL · BigQuery) | 분석 9개·검증 8개 쿼리와 결과, 같은 쿼리의 BigQuery 문법판 | [결과](docs/sql/README.md) · [sql/kr/](sql/kr/) · [sql/bigquery/](sql/bigquery/) |
| 데이터 사전 | 모든 표의 칸·단위·출처·갱신 주기 (코드에서 자동 생성) | [docs/data_dictionary.md](docs/data_dictionary.md) |
| 방법론 | 정의·시점 누수 방지·점수 공식·백테스트·한계 | [docs/methods.md](docs/methods.md) |
| 화면 정보 분석 (점수 미반영) | 발굴 단계·공연장 크기와 사다리·공연장 프로필·도시·라인업 역할·알림·새 특징 실험·신원 점검 — 한 줄 정의와 점수에 안 넣은 이유(교차 검증 숫자) | [방법론 마지막 절](docs/methods.md) |
| 출처 분류 | 출처별 성적표와 역할(발굴·보조·제외·검증 대기), 정답 등급(최상위 상·주요 상·일반 상) | [docs/source_roles.md](docs/source_roles.md) |
| 점수 교차 검증 | 기준일을 하나씩 빼고 가중치를 고른 결과 | [docs/score_tuning.md](docs/score_tuning.md) |

### 앱 화면 (2026-11-29 정리)

경쟁 서비스(Chartmetric·Viberate)의 **정보 구조**(메뉴 나눔·검색 중심·팀 페이지 탭)를 가져와 우리 데이터에 맞게 바꾸고([화면 구조 설계](docs/app_structure_v2.md)), 11-29에 모든 탭을 한 번씩 정리했어요 — 원칙은 **정렬 먼저 · 기능 늘리지 않기 · 같은 정보는 한 번 · 팀 이름 = 링크 · 쉬운 말과 해요체**. 탭마다 '어지러운 곳 → 고친 것·지운 것'을 메모로 남겼어요([한 바퀴 정돈 기록](docs/ux_review_2026-11-29.md)). 주소는 모두 `dashboard.html#/…` 형식이고, 예전 주소(`#/today`·`#/candidates` 등)도 새 주소로 자동으로 넘어가요.

| 메뉴 | 주소 예시 | 무엇을 보나 | 화면 사진 · 정리 메모 |
|---|---|---|---|
| 홈 | `#/home` | 맨 위 '지금 확인할 것'(새 수상·선정 · 갑자기 오른 팀 · 처음 큰 무대 · 검수할 팀 · 올린 검수 결과 반영 대기) → 이번 주 볼 신인 5팀 → 떠오르는 5·갓 데뷔 5 → 다가오는 공연. 줄 글의 팀 이름이 바로 링크 | [사진](docs/ux/2026-11-29/home_team/after_home_1280.jpg) · [메모](docs/ux/2026-11-29/home_team/notes.md) |
| 발굴 | `#/discover` · `#/discover?preset=rising` | 왼쪽 한 곳에 '빠른 조건' + 필터(장르·지역·발굴 단계는 펼침, 나머지는 고르면 펼침), 오른쪽 후보 표. 주목 이유는 그 팀만의 드문 이유부터(첫 발매 N개월 · 지방 기반 · 큰 무대 첫 출연 · 늦깎이) | [사진](docs/ux/2026-11-29/discover/after2_discover.jpg) · [메모](docs/ux/2026-11-29/discover/notes.md) |
| 차트 | `#/charts` · `#/charts/genre/록·밴드` | 늘 같은 기준으로 매긴 순위표 — 종류 고르기 한 줄(전체·장르별·도시별·떠오르는·갓 데뷔), 차트마다 '무슨 뜻인지' 한 줄, 지난주 대비 ▲▼ | [사진](docs/ux/2026-11-29/charts/after_charts_1280.jpg) · [메모](docs/ux/2026-11-29/charts/notes.md) |
| 공연장 | `#/venues` · `#/venue/롤링홀/flow` | 왼쪽 필터(검색어·지역 시·도→구·크기·인디/대형까지 전체·장르·공간·다가오는 공연 있음) + 오른쪽 목록(최근 12개월 막대·발굴 주목도), 표·지도·씬 보기, 공연장 페이지(개요·출연 팀·공연·흐름) | [목록](docs/ux/2026-11-29/venues/after_list_filtered.jpg) · [공연장](docs/ux/2026-11-29/venues/after_venue.jpg) |
| 도시 | `#/cities` · `#/city/부산` | 시·도 → 시·군·구 → 일반구로 들어가는 지도 + 오른쪽 목록(필터: 기간·장르·크기·인디/대형·후보 출연만 · 오늘/예정/지남 꼬리표 · 조건은 주소에 남음), 올린 구역만 얇은 파란 테두리 | [마포](docs/ux/2026-11-29/citymap/after3_mapo_filters_light_1280.jpeg) · [창원](docs/ux/2026-11-29/citymap/after2_changwon_venues_dark_1920.jpeg) · [참고 원리](docs/citymap_reference_2026-11-29.md) |
| 페스티벌 | `#/festivals` · `#/festival/dmz` | 다가오는 페스티벌 · 회차별 라인업 표 · 페스티벌 페이지(질문 3개 · 회차 · 라인업 · 다른 페스티벌로 이동) | [목록](docs/ux/2026-11-29/rest/after_festivals_1280.jpg) · [페스티벌](docs/ux/2026-11-29/rest/after_festival_1280.jpg) · [메모](docs/ux/2026-11-29/rest/notes.md) |
| 알림 · 내 목록 | `#/alerts` · `#/mine` | 알림 센터(중요한 것 · 종류 칩 · 늦게 확인 표시), 관심 팀·구독 공연장·저장한 필터 | [알림](docs/ux/2026-11-29/rest/after_alerts_1280.jpg) · [메모](docs/ux/2026-11-29/rest/notes.md) |
| 팀 페이지 | `#/team/<팀 이름>/gigs` | 이름 아래 한 줄(발굴 단계 · 장르 · 첫 발매 · 늦깎이 · 지역), 탭 7개: 개요('지금까지' 먼저) · 공연(지도) · 영상(듣기) · 사건 · 점수 · 관계 · 선례, 출처는 맨 아래 한 줄 | [사진](docs/ux/2026-11-29/home_team/after_team_1280.jpg) · [메모](docs/ux/2026-11-29/home_team/notes.md) |
| 팀 비교 | `#/compare?teams=포져군단,pcr` | Chartmetric 'Artist Comparison'식 — **최대 10팀**을 골라 지표 6개(누적 공연·공연장·매체 소개·발매·선정·신호)의 **시간 추세**(값 그대로/늘어난 수/늘어난 비율 · 3개월~전체 · x축 사건 번호)와 **지표 자리 산점도**(네 구역)로 보고, 아래 '나란히 보기' 표·CSV·링크 복사. '한 팀 깊게' 탭은 한 팀의 지표 여러 개를 한 그래프에 | [사진](docs/ux/2026-12-01/final/compare_teams_포져군단_pcr_1280_light.jpeg) · [메모](docs/ux/2026-12-01/compare/notes.md) |
| 검수 | `#/review` | 자동으로 판단하기 어려운 팀을 사람이 확인 — 맞음·틀림·모름 + 메모를 남기고 '검수 결과 올리기'(미리 채운 GitHub 이슈)로 보내면, 반영할 때 판정에서 규칙을 배워 비슷한 줄을 자동으로 판정해요 | [규칙](docs/review_rules.md) |
| 검증 (고급) | `#/verify/backtest` · `#/verify/scorecard` | 백테스트·출처 성적표·신호 원본·데이터 품질·SQL — 우리가 앞선 부분 | — |
| 검색 · 사용 안내 | `#/search?q=부산` · `#/help` | 팀·공연장·도시·페스티벌 검색, 메뉴 설명·자주 쓰는 흐름·단축키(`/`·↑↓·Enter·Esc)·꼬리표 뜻 | — |

12-01 프로토타입 전 최종 점검(모든 화면 1280 밝게·375 어둡게 한 장씩, 찾은 것·고친 것·남긴 것)은 [최종 점검 메모](docs/ux/2026-12-01/final/notes.md)에 있어요.

강조색은 `docs/app/style.css` 두 줄(밝은 테마 `--accent-light` · 어두운 테마 `--accent`)만 바꾸면 앱 전체가 바뀌어요([디자인 토큰 점검](docs/design_tokens_audit_2026-11-29.md)).

## 데이터 4갈래 + 정답

모든 소스는 **후보 신호**(작고 이른 단계) 또는 **정답**(크고 경쟁이 센 단계) 중 한쪽으로만 씁니다.

| 갈래 | 무엇 | 출처 | 규모 (2026-11-29, 총 115,091행 · 30,239팀 · 공연장 1,142곳) |
|---|---|---|---|
| 공연 | 라이브 클럽·전국 공연장 출연 | 인디스트릿·인디고·상상마당·KOPIS(대형 기획 제외)·지역 창작소·공연장 인스타 | 48,558행 · 11,472팀 (2010~) |
| 발매 | 신보·과거 발매 | 벅스 과거 발매·포크라노스·멜론·지니·FLO | 45,597행 · 16,141팀 (2006~) |
| 큐레이션 | 매체가 골라 소개 | 인스타 음악 매거진, 웹진(IZM·음악취향Y·리드머·weiv·VISLA·overtone) | 14,912행 · 6,355팀 (2020~) |
| 선정·지원 | 지원사업·경연 선정·응모 | 부산 루키즈·뮤즈 인 세종·경북 창작소·유재하·밴드 디스커버리·DMZ·헬로루키 응모 | 6,024행 · 4,748팀 |
| **정답** | 신인상·주요 신인 프로그램 | 한국대중음악상 신인·올해의 헬로루키·CJ 튠업 등 (최상위 상·주요 상·일반 상) | 1,289행 · 711팀 (2018-01~2026-11), 계산 대상 306팀(최상위·주요 상 243팀) |

이 밖에 보조 데이터로 스포티파이 협업(피처링)·유튜브 무대 영상 조회수를 매일 모읍니다(기록이 짧아 '검증 대기'). 원본 수집 데이터는 공개하지 않습니다(`data/raw/`, 커밋 안 함). 저장소의 `data/`에는 가상 샘플만 있습니다.

## 파이프라인

```
 [소스]  공연 · 큐레이션 · 선정·지원 · 발매 · (협업·영상)     정답(신인상·신인 프로그램)
    │                                                          │
    ▼                                                          ▼
 ① 수집기 18개 (13개는 매일 21:00 자동)  → 원본 CSV (수정 금지) → 형식 검사
    │   └ 관찰 팀 멜론 팬 수 7일마다 다시 받기 → 팬 수 날짜별 기록 (기준일 시점 유명 판정 준비)
    │
 ② PostgreSQL 적재 (raw 스키마)
    │
 ③ 아티스트 매칭·메타데이터 검수  팀 표기 묶기(artist_xref) · 공연장 표기 묶기(venue_xref)
    │
 ④ 기초 뷰 (core.v_signal · v_outcome …)  날짜 규칙으로 시점 누수 차단
    │
 ⑤ 출처 성적표 → 역할 분류(발굴·보조·제외·검증 대기) · 정답 등급(최상위 상·주요 상·일반 상) · 같은 집안 규칙 (월요일 문서 자동 갱신)
    │
 ⑥ 점수 v2 · 백테스트 · 교차 검증(과거 기준일엔 '지금 팬 수' 유명 판정 안 씀) · 분석/검증 SQL
    │
 ⑦ 화면 정보(점수 미반영): 발굴 단계 · 공연장 크기(소형~초대형)·사다리·프로필 · 도시 · 라인업 역할 · 오늘 알림
    │   (단계·크기·도시·라인업은 점수 v2에 더해 교차 검증 — 채택 기준 미달이라 설명·탐색용으로만)
    │
 ⑧ 결과물: 앱 · 주간 엑셀 · Tableau 추출 · 사운드 지도 · SQL 결과 (매일 자동 갱신)
```

## 핵심 결과 (지금까지)

> ⚠️ **표본이 작습니다.** 기준일마다 맞혀야 할 정답 팀이 12~28팀뿐이라 아래 숫자는 '방향'으로만 읽어 주세요. 출처: [SQL 결과](docs/sql/README.md)(1·2번)·[점수 교차 검증](docs/score_tuning.md)(3번)·[확대 검증](docs/validation_expand_2026-11-29.md)·[큰 페스티벌 정답 재시험](docs/festival_outcome_test_2026-11-29.md)·[방법론](docs/methods.md)(5번). 5번의 두 판 숫자(<!--score:award_v2-->0.857<!--/score-->/<!--score:festival_v2-->0.908<!--/score-->)와 기대 성능(0.80~0.85)은 2026-11-29 최종 적재(신호 117,872행·팀 31,163·정답 1,381행, 04:03 내보내기) 기준입니다.

1. **정답 팀의 79%가 정답 전에 우리 레이더에 먼저 잡혔습니다.** 2025년 이후 최상위·주요 상을 받은 91팀 중 72팀이 정답 전에 공연·큐레이션·선정 신호가 있었고, 첫 신호는 정답보다 **중앙값 14.3개월** 먼저였습니다. 먼저 잡힌 팀의 81%는 6개월 이상, 57%는 12개월 이상 먼저였습니다 (a02).
2. **이미 상 받은 팀과 같은 무대에 선 신인이 더 많이 떴습니다.** 2024년 공연 기준, 공연 당시 이미 정답을 받은 팀과 같은 날·같은 공연장에 섰던 팀은 5.0%(343팀 중 17팀)가 이후 정답을 받았고, 정답 팀과 같이 선 적 없는 팀은 0.8%(726팀 중 6팀)였습니다(약 6배, 2025년 상반기 공연은 11.7% 대 1.0%). 공연 당시에도 알 수 있는 정보라 점수 v2에 가장 큰 가중치(2)로 들어갑니다 (a07).
   - _1·2번이 바뀐 이유: 빠져 있던 2021~2025년 정답(부산록페·인디스땅스·한대음 장르)을 채워 정답 표가 723 → 1,272행이 됐습니다. 보강 전 숫자는 74%(92팀 중 68팀)·중앙값 12.9개월, 같은 무대 5.0% 대 1.3%(약 3.8배)였습니다. 2021~24년 정답이 늘어 '공연 당시 이미 정답 팀'이 더 많이 확인됐고, 그 팀과 같이 서지 않은 팀의 비율은 더 낮아졌습니다._
3. **정답을 정리·보강하고 과거 기록을 되짚은 뒤, 처음 보는 시점으로 채점한 점수 성적은 등급 가중 AUC 약 0.89입니다.** 기획사 아이돌을 정답에서 빼고 상 후보는 수상보다 한 등급 낮게 세며([정답 정리](docs/methods.md)), '같은 집안' 짝(예: 힙합엘이↔한국힙합어워즈)을 적중에서 빼고([같은 집안 점검](docs/same_house.md)), '지금 팬 수'로 정하는 유명 팀 제외를 과거 기준일에는 쓰지 않습니다([규칙 시점 점검](docs/rule_leakage.md)). 11-28 오후에는 부산록페 본무대에 섞여 있던 신인 경연 팀 39행을 빼고 음악취향Y 2023·2024 신인을 넣었으며([정답 점검](docs/outcome_audit_2026-11-28.md), 정답 표 1,218행), 인디스트릿 공연 2018~·포크라노스 발매 2020~·웹진 2020~를 되짚어 신호가 32,244 → 62,079행이 됐습니다([수집 점검](docs/source_coverage_2026-11-28.md)). 기준일 6개 중 하나씩 빼고 가중치를 고른 교차 검증에서 고른 가중치 **0.889** · 학습 모델(로지스틱) 0.880 · v0 0.867 · 공연 수만 0.838이었고, **담당자가 실제로 보는 상위 50 적중은 지금 기본 점수(v2)가 32팀**으로 다시 고른 가중치(29)·v0(30)보다 많았습니다. 순위는 앱 화면과 같은 규칙(동점은 최근 신호 순)으로 잽니다. 새벽 숫자(0.81 안팎)보다 크게 오른 것은 2024년 이전 공연이 생겨 쉽게 구별되는 후보(공연 한두 번 하고 사라진 팀)가 많이 들어온 탓이 커서 직접 비교하지 않습니다. _데이터로 다시 고른 가중치('수상 팀과 같은 무대'·'갈래 수' 0, '선정 팀과 같은 무대'·'최근 180일 신호' 1)가 v2보다 교차 검증 +0.023·전체 +0.032 높아 변경 제안 기준(+0.01)을 넘었습니다 — 상위 50은 v2가 더 많이 맞혀, 바꿀지는 사용자가 정합니다([점수 재검토](docs/data/score_review.json))._ ([점수 교차 검증](docs/score_tuning.md), [점수 모델 비교](docs/score_model.md)).
4. **검증 안 된 출처를 빼도 성능은 그대로였습니다.** (정답 정리 전, 기준일 전체로 채점한 같은 조건끼리 비교) 검증 대기·제외 출처를 빼도 등급 가중 AUC는 0.742로 같았고(그동안 점수에 기여하지 않았다는 뜻), 기준선 수준인 보조 출처(큰 매거진)를 완전히 빼면 0.710으로 떨어져 약하게(가중치 0.5) 남겼습니다 ([출처 분류](docs/source_roles.md)).
5. **오늘(2026-11-29 최종 적재, 정답 1,381행) 성적은 수상·선정 판 v3 AUC <!--score:award_v2-->0.857<!--/score-->(교차 검증 <!--score:award_cv-->0.862<!--/score-->), 두 번째 검증 지표인 페스티벌 판 <!--score:festival_v2-->0.908<!--/score-->입니다.** 같은 날 02시 1차 측정 0.859에서 내린 것은 점수가 나빠져서가 아니라 정답이 늘어서입니다 — 멜론 프로필로 첫 발매일이 채워져 '첫 발매 5년 이내' 규칙에 걸려 안 세던 한대음 장르·뮤콘 정답 68행이 새로 세어졌고(−0.014), 음악취향Y 2007~2022 정답 되짚기와 2026 부산록페·한힙어 정답이 더해졌습니다(−0.007). 기준일 10개(2021~2025, 정답 281행)·1,000회 부트스트랩 확대 검증으로는 v3 AUC **0.830** [0.796~0.860], 상위 50 적중 61팀(무작위 기대 5.9팀)으로 '공연 수만'(+0.075)·'최근 활동만'(+0.056)보다 우연 범위를 넘어 낫고, 가중치를 고를 때 안 본 2021~2022 기준일 4개에서도 **0.813** [0.760~0.857]입니다([확대 검증](docs/validation_expand_2026-11-29.md) '11-29 새벽 재측정'). 신인 확인을 정답 팀 위주로 받은 멜론 프로필로 해 온 사후 편향(같은 기준 판 0.817·교차 검증 0.831, 지금 판보다 0.024 낮음, [편향 점검](docs/score_leak_audit_2026-11-28.md))까지 보아 **실제 기대 성능은 0.80~0.85**로 읽어 주세요. 큰 페스티벌 7곳 본무대 첫 출연은 정답에 섞지 않고 보조 검증(페스티벌 판 <!--score:festival_v2-->0.908<!--/score-->, 공연 수만 <!--score:festival_gigs-->0.814<!--/score--> — v2가 +<!--score:festival_minus_gigs-->0.137<!--/score--> [+<!--score:festival_minus_gigs_lo-->0.092<!--/score-->~+<!--score:festival_minus_gigs_hi-->0.178<!--/score-->]로 구간 아래 끝이 0 바로 위)으로 나란히 봅니다([큰 페스티벌 정답 재시험](docs/festival_outcome_test_2026-11-29.md)).

## 업계 용어로 보면

| 용어 | 이 프로젝트에서 |
|---|---|
| **아티스트 매칭 · 메타데이터 검수** | 플랫폼마다 다른 이름 표기('피치 트럭 하이재커스(Peach Truck Hijackers)' / 'Peach Truck Hijackers')를 한 팀으로 묶는 연결표 `artist_xref`(1,112팀 새로 묶음), 공연장 표기를 묶는 `venue_xref`(237개 표기 → 205곳) → [요약](docs/artist_xref.md) |
| **백테스트** | 과거 기준일을 정해 그 전 신호만으로 점수를 매기고, 그 뒤 실제 정답으로 채점 |
| **교차 검증** | 기준일 하나를 빼고 나머지로 가중치를 고른 뒤, 뺀 기준일로 채점 (고를 때 안 본 시점) |
| **기준선 대비 배수 (lift)** | 적중률 ÷ 무작위로 뽑았을 때의 기대 적중률. 1보다 커야 쓸모 있음 |
| **시점 누수 방지** | 날짜를 월·연도까지만 알면 신호는 기간 마지막 날, 정답은 첫날로 계산해 '미리 맞혔다'를 부풀리지 않음 |

## AI로 자동화한 방법

수집기 15개(공연·선정·발매·인스타·웹진·플랫폼 프로필·협업·영상 등)는 공개 API나 페이지 구조가 허용하는 곳은 파이썬 스크립트로, 로그인 없이 보이지만 스크립트 접근이 어려운 페이지는 브라우저 자동화로 읽습니다. 맥이 **매일 21:00** `scripts/daily_run.sh`를 실행해 수집부터 결과물 갱신, 커밋·push까지 사람 손 없이 돌립니다. 출처 분류가 성적과 어긋나면 일일 기록에 재분류 제안이 자동으로 붙습니다. 개발은 **여러 AI 에이전트가 분업**했습니다: 코디네이터 에이전트(Claude Code)가 계획·검토·커밋을 맡고, 작업자 에이전트들이 수집·아티스트 매칭·대시보드·결과물을 파일 단위로 나눠 동시에 만들었습니다. 새 코드는 테스트를 먼저 쓰고(현재 테스트 600개 이상, CI 설정 준비됨: `.github/workflows/tests.yml`), 결정과 그 이유는 [PROJECT.md](PROJECT.md)에 남겼습니다.

---

## 실행 방법

### 처음 한 번: 파이썬 환경 준비

```bash
python3 -m venv .venv                 # 프로젝트 전용 파이썬 공간 (커밋 안 됨)
source .venv/bin/activate             # 터미널을 새로 열 때마다 실행
pip install -r requirements.txt       # numpy·duckdb·sqlglot·openpyxl 등
python -m unittest discover -s tests  # 테스트 (비공개 원본 없이도 통과)
```

PostgreSQL(17)과 `.env`(유튜브·스포티파이 키, 커밋 안 됨)는 수집·적재에만 필요합니다. 공연·인스타 수집은 브라우저 자동화 앱(aside)이 켜져 있어야 합니다.

### 매일 21:00 자동 실행 (`scripts/daily_run.sh`)

설치·시간 변경: `bash scripts/install_daily.sh 21 0`. 단계는 순서대로:

| 단계 | 스크립트 | 결과 |
|---|---|---|
| 1. 수집 (스크립트) | `collect_poclanos` · `collect_selection` · `collect_superrookie`(슈퍼루키챌린지, 새 글만) · `collect_trackzero`(멜론 트랙제로) · `collect_webzines`(웹 매거진) · `collect_ssm_shows`(상상마당 공연) | `data/raw/*.csv` (비공개) |
| 1. 수집 (aside 브라우저) | `collect_gigs` · `collect_insta` · `collect_platforms` · `collect_artists`(새 아티스트) · `collect_hiphople`(힙합엘이 국내 뉴스) · `collect_ig_artists`(인스타 아티스트 프로필·팔로워) · `melon_names` → `collect_artists --names-file`(후보·정답 팀 프로필 보강) · `collect_artists --refresh`(관찰 팀 팬 수, 마지막으로 받은 지 7일 지난 것만) | 〃 |
| 1. 수집 (API) | `fan_history`(팬 수 날짜별 기록) · `collect_spotify` · `collect_spotify_collabs` · `collect_videos` | 〃, `data/raw/state/fan_history.json` + [팬 수 기록 요약](docs/fan_history.md) |
| 1. 수집 (KOPIS API) | `collect_kopis`(공연예술통합전산망 대중음악 공연, 전국 — 매일 지난 7일~앞으로 60일, 처음 한 번 `--backfill` 최근 2년. 인증키 `.env` 의 `KOPIS_API_KEY`) · `kopis_venues`(공연시설 객석·좌표 ↔ 공연장 목록 짝, `--apply` 는 확실한 짝의 빈 칸만) · `kopis_venue_link`(KOPIS 시설·홀 → 공연장 목록 짝·없으면 추가(`kopis_ids` 근거), 객석으로 체급 — `--apply` 뒤 `collect_kopis --rebuild`) | `data/raw/raw_kr_gig_*_kopis.csv` + [시설 짝 목록](docs/kopis_venues.md) · 출처: (재)예술경영지원센터 공연예술통합전산망(www.kopis.or.kr) |
| 2. 검사 | `validate_csv` | 형식 오류 표시 |
| 3. 적재·묶기 | `build_site_data` · `load_pg` · `artist_xref --load-pg` · `venue_xref --load-pg` | 진행판 데이터, PostgreSQL |
| 4. 분석 | `build_dashboard_data` · `run_pg_queries` | 대시보드 숫자, [SQL 결과](docs/sql/README.md) |
| 5. 랩·결과물 | `collect_artist_images` · `export_lab_data` · `source_roles_doc`(월요일, [출처 분류](docs/source_roles.md) 성적표 표) · `source_review` · `score_review`(월요일) · `collect_video_stats` · `export_video_momentum` · `export_excel`(월요일) · `lab_snapshot` · `refresh_analyses.sh`(월요일, 분석 문서 일괄 갱신) · `build_app_extras.sh`(공연장·도시·페스티벌·라인업·사건·알림) · `build_scene_map` | `docs/lab/data/`, 주간 엑셀, 사운드 지도 |
| 6. 기록 | `daily_note` · `build_status_report` → 커밋·push | `docs/log/<날짜>.md`, 진행 점검표 |

사진·바로 듣기 보강 ([규칙](docs/media_coverage.md)): `coverage_targets`(후보 상위 500 → 정답 팀 대상·커버리지, .venv) · `collect_musicbrainz`(공식 유튜브·스포티파이·인스타 링크) · `collect_yt_channels`(공식 채널 아바타·최신 영상) · `yt_channel_search`(하루 20번 채널 검색) · `en_names`(검색 전용 영문 활동명) · `collect_itunes`(30초 미리듣기, 확인된 것만) → `export_lab_data`가 `images.csv`(스포티파이 → 유튜브 아바타)·`players.csv`(팀별 스포티파이 + 대표 유튜브 영상)를 만든다.
지도 경계 (손으로 가끔): `build_kr_map`(시·도, Natural Earth 퍼블릭 도메인 → `docs/app/data/kr_sido.json`) · `build_kr_sigungu`(시·군·구·일반구·맞닿은 이웃, 통계청 SGIS 행정구역 경계 **공공누리 제1유형(출처표시)** · [admdongkor](https://github.com/vuski/admdongkor) 가공 CC BY 4.0 → `docs/app/data/kr_sigungu_KR-<시·도>.json` 17개, 합계 약 460KB, 시·도를 누를 때만 받음) · `venue_districts`(공연장 좌표 → 시·군·구, 주소의 구와 다르면 표시 → `docs/lab/data/venue_districts.csv`). 지도 아래에도 출처를 적는다.
틀리거나 애매한 연결은 [`config/link_blocklist.json`](config/link_blocklist.json)에 팀 키·플랫폼·계정(또는 주소)·이유·확인 날짜를 적기만 하면 다음 내보내기부터 링크·사진에서 빠진다 (틀린 연결보다 빈칸 — [점검](docs/link_audit_2026-11-28.md)).

### 손으로 가끔 돌리는 수집기 · 보강 · 분석

- **과거 기록 수집**:
  - `collect_gigs_history.py` — 인디스트릿 지난 공연 채우기 (과거 공연 보강 시)
  - `collect_hiphople.py --backfill` — 힙합엘이 과거 기사 보강 (21~23시 제외)
  - `collect_festival_lineups.py` — `config/festival_lineups.json` 국내 큰 페스티벌 라인업 → 공연 원본 CSV (회차 추가 시)
- **운영 · 데이터 보강 (필요할 때)**:
  - `add_missing_venues.py` → `geocode_venues.py` — 공연 기록에 새로 나타난 미등록 공연장을 `config/venues_kr.json`에 추가하고 좌표(lat·lon) 부여
  - `build_kr_map.py` — 앱 지도(`docs/app/data/kr_sido.json`) 시·도 경계 재생성 (지도 데이터 변경 시)
  - `profile_queue.py` — 프로필(멜론·스포티파이)이 빈 상위 후보 보강 대기열 뽑기
  - `followers_spotify_weekly.py` · `followers.py` — 관찰 팀 스포티파이 팔로워 주 1회 기록 및 30일 변화 집계 (기록이 3~4주 쌓인 뒤 매일 실행 편입 예정)
  - `collect_regional_audit.py` — 서울 밖 지방 공연장 최근 2년 공연 수·팀 수 점검
  - `sql_to_bigquery.py` — `sql/kr/` PostgreSQL 분석 SQL → `sql/bigquery/` 변환·검사 (SQL 수정 시)
- **일괄 분석 묶음 (`bash scripts/refresh_analyses.sh`, 매주 월요일 자동 + 수동 재실행)**:
  - 전용 7개: `debut_cohort.py`(데뷔 코호트) · `missed_analysis.py`(놓친 팀 분석) · `rule_leakage.py`(시점 누수 점검) · `same_house.py`(같은 집안 효과) · `genre_bias.py`(장르별 편향) · `candidate_audit.py`(후보 비대상 팀 점검) · `discovery_stage.py`(발굴 단계·모멘텀 성적표) + `score_model.py`(점수 모형 요약)
- **정기·수시 감사 · 실험 (규칙·점수 손보기 전후)**:
  - `identity_audit.py`(팀 신원 중복·오매칭) · `newcomer_audit.py`(데뷔 5년 초과 기성 팀) · `dormant_check.py`(휴면 의심 팀) · `score_leak_audit.py`(점수 누수 감사) · `similar_validate.py`(비슷한 팀 SQL 검증) · `live_sessions.py`(라이브 세션 채널 평가) · `recency_lab.py`(최근 1·2년 기간 실험) · `backtrace.py`(정답 팀 선행 신호 역추적) · `festival_outcome_test.py`(페스티벌 메인 무대 시험 정답 실험)

### 손으로 다시 만들기

```bash
python3 scripts/load_pg.py                     # 원본 CSV → PostgreSQL raw 스키마
python3 scripts/artist_xref.py --load-pg       # 팀 표기 연결표 → ref.artist_xref
python3 scripts/venue_xref.py --load-pg        # 공연장 표기 연결표 → ref.venue_xref
python3 scripts/run_pg_queries.py              # 기초 뷰 → 분석·검증 SQL → docs/sql/README.md
python3 scripts/export_lab_data.py             # 랩 데이터 → docs/lab/data/
.venv/bin/python scripts/export_excel.py       # 주간 엑셀 (duckdb·openpyxl)
.venv/bin/python scripts/export_tableau.py     # Tableau 추출
.venv/bin/python scripts/score_tune.py         # 점수 교차 검증 → docs/score_tuning.md
python3 scripts/build_data_dictionary.py       # 데이터 사전
python3 scripts/check_links.py                 # 문서 링크 검사
```

형식 규칙은 [docs/csv_spec.md](docs/csv_spec.md).

### 앱 화면 점검 (선택, 손으로)

앱(`docs/dashboard.html`)을 고친 뒤 `bash scripts/e2e_check.sh`를 돌린다. 내부적으로는 세 단계다. 먼저 로컬 서버(`tests/e2e/static_server.mjs`)를 띄운다. 다음으로 헤드리스 크롬으로 메뉴 16곳 × 화이트·블랙 × 1280·1920·375px = 96칸을 본다(`tests/e2e/route_check.mjs`). 마지막으로 서버를 끈다. 칸마다 콘솔 오류 0, 가로 넘침 0, 빈 화면 없음, 제한 시간(기본 20초, `--limit-ms`) 안에 그려짐을 확인한다. 하나라도 어기면 종료 코드 1이다. node 22 이상과 크롬(또는 크로미움)이 필요하다. 크롬 위치가 기본 설치 경로가 아니면 `--chrome <실행 파일>`이나 환경변수 `CHROME_PATH`로 알려 준다. 앱 서버 포트(`--port`)와 크롬 디버깅 포트(`--debug-port`)는 기본값이 0이고, 0이면 비어 있는 포트를 자동으로 고른다. 그래서 여러 작업자가 동시에 돌려도 겹치지 않는다. 결과를 파일로 남기려면 `--out 결과.json`을 붙인다. 파이썬 테스트(`unittest`)에는 들어 있지 않다.

---

## 예전 단계 — 해외 단계용(보관)

프로젝트 초기에 만든 Bandcamp 판매 대시보드·취향 추천 프로토타입입니다. 현재 방향은 위의 국내 신인 발굴이지만, 국내 이후 **해외 단계(Bandcamp)**에서 다시 쓸 수 있어 아래 스크립트 8개를 지우지 않고 보관합니다: `build_db.py` · `build_reco.py` · `curate.py` · `fetch_lastfm_tags.py` · `generate_reco_sample.py` · `generate_sample.py` · `run_queries.py` · `voyager_index.py`. 아래는 다시 만들 때를 위한 사용법입니다.

### Bandcamp Sales Pulse (판매 대시보드)

Bandcamp 판매 피드 데이터를 SQL로 집계하는 글로벌 인디 음악 판매 대시보드.

```
├─ sql/
│  ├─ schema.sql          # 스테이징 + 스타 스키마 (dim_* / fact_sales / item_tags) + v_sales 뷰
│  ├─ load.sql            # stg_salesfeed → 정규화 (정제, 포맷 분류, 환율 역산, 태그 분리)
│  └─ queries/            # 대시보드 패널 1개 = SQL 1개
│     ├─ 01_kpi_weekly.sql      최근 7일 vs 직전 7일 KPI
│     ├─ 02_daily_trend.sql     일별 디지털/실물 매출
│     ├─ 03_hourly_heatmap.sql  요일 × 시간대(UTC) 판매
│     ├─ 04_country_top.sql     국가별 매출 Top 15 (RANK, 점유율)
│     ├─ 05_format_mix.sql      포맷별 매출/평균가/정가초과율
│     ├─ 06_pay_ratio.sql       정가 대비 결제 비율 분포
│     ├─ 07_top_artists.sql     아티스트 Top 15 (ROW_NUMBER로 최대 구매국)
│     └─ 08_genre_revenue.sql   대표 장르별 매출 (태그 크롤 필요)
├─ scripts/
│  ├─ generate_sample.py  # 가상 샘플 CSV 생성 (실제 데이터 아님)
│  ├─ build_db.py         # CSV → SQLite (schema + load)
│  └─ run_queries.py      # queries/*.sql 실행 → out/*.json (SQL 원문 포함)
├─ dashboard/index.html   # 대시보드 페이지 원본
├─ data/sample_salesfeed.csv
└─ out/*.json             # 대시보드에 올리는 쿼리 결과
```

스키마:

```
stg_salesfeed (크롤 원본 그대로)
        │ load.sql
        ▼
dim_country ─┐
dim_currency ┤
dim_artist ──┼─ dim_item ── fact_sales (판매 1건 = 1행)
             │      └── item_tags (장르/태그, 선택)
             ▼
          v_sales (분석용 뷰: 시간·요일·채널·정가대비 비율 파생)
```

크롤링 CSV에 필요한 컬럼 (`stg_salesfeed`와 같은 이름으로 저장하면 그대로 들어가고, 없는 컬럼은 NULL):

| 컬럼 | 필수 | 설명 |
|---|---|---|
| utc_date | ✅ | 판매 시각 (UTC), `YYYY-MM-DD HH:MM:SS` |
| artist_name | ✅ | 아티스트명 |
| album_title | | 앨범명 |
| item_type | ✅ | `a` 디지털 앨범 / `t` 트랙 / `p` 실물 |
| item_description | | 포맷 분류용 (예: `Vinyl LP`, `Cassette`, `T-Shirt`) |
| url | ✅ | 상품 URL (`https://<아티스트>.bandcamp.com/...`) |
| item_price | ✅ | 정가 (판매 통화) |
| amount_paid | ✅ | 실제 결제액 (판매 통화) |
| amount_paid_usd | 권장 | USD 환산 결제액. 없으면 통화별 평균 환율로 보정 |
| currency | ✅ | `USD`, `GBP`, `EUR` ... |
| country / country_code | ✅ | 구매자 국가 |
| tags | | 앨범 페이지 태그, `|` 구분. 첫 번째 태그가 대표 장르 |

판매 피드 JSON의 실제 키 이름은 크롤링 후 꼭 확인하고, 다르면 CSV 저장 단계에서 위 이름으로 바꿔 주세요.

```bash
python3 scripts/generate_sample.py data/sample_salesfeed.csv   # 가상 판매 샘플 (선택)
python3 scripts/build_db.py data/my_crawl.csv
python3 scripts/run_queries.py bandcamp.db data/my_crawl.csv
```

그 뒤 `out/*.json` 8개를 대시보드 Sources에서 파일 교체하면 됩니다.
PostgreSQL에서 쓰려면 `schema.sql` 상단 주석대로 타입과 `strftime`/`date()` 함수를 바꾸면 됩니다.

### Bandcamp Taste Match (추천 프로토타입, 보류)

TuneMyMusic으로 내보낸 좋아요 CSV(Spotify / Apple Music / YouTube Music)를 취향 벡터로 바꾸고,
Bandcamp 카탈로그에서 인디 아티스트를 추천합니다.

```
data/likes/<user_id>.csv  ─▶ raw_tmm_export ─▶ user_likes ─▶ user_artist
data/ext_artist_tags.csv  ─▶ ext_artist_tags (실서비스: Last.fm/MusicBrainz) ─▶ liked_artist_vec ─▶ user_taste ─▶ user_segment
bandcamp.db (item_tags)   ─▶ bc_artist_vec ─┐
data/fan_collections.csv  ─▶ bc_fan_collection ─▶ reco_cofan ─┤
bandcamp.db (fact_sales)  ─▶ bc_artist_stats ───────────────┴▶ reco_score ─▶ reco_final
```

- `sql/reco/schema_reco.sql` 테이블, 태그 → 취향군 매핑
- `sql/reco/load_likes.sql` CSV 정규화 (주 아티스트 추출, 매칭 키)
- `sql/reco/reco.sql` 취향 벡터, 세분화, 코사인 유사도, 팬 공동구매, 점수, 다양성, 추천 이유
- `sql/reco/queries/r1~r4` 대시보드용 결과

점수 = 0.55·태그 유사도 + 0.25·팬 공동구매 + 0.10·상승세 + 0.10·발굴 (취향군당 최대 4팀, 사용자당 12팀)

```bash
python3 scripts/generate_reco_sample.py   # 샘플 생성 (실제 데이터가 있으면 생략)
python3 scripts/build_reco.py             # 계산 → out/reco/*.json
```

실제 데이터로 바꾸기: `data/likes/`에 TuneMyMusic CSV를 `<user_id>.csv`로 넣고,
`ext_artist_tags.csv`를 Last.fm 태그로, `fan_collections.csv`를 크롤링한 팬 컬렉션으로 교체합니다.
CSV 컬럼명이 달라도 `build_reco.py`의 ALIASES에 추가하면 됩니다.

내 데이터로 큐레이션 받기 (명령 한 번):

```bash
export LASTFM_API_KEY=발급받은키          # https://www.last.fm/api/account/create (무료)
python3 scripts/curate.py <내보낸_좋아요.csv> --user me
```

여러 플랫폼 CSV를 한꺼번에 넣어도 됩니다. 키가 없으면 기존 `data/ext_artist_tags.csv`를 씁니다.
결과는 터미널과 `out/curation_<user>.md`에 나오고, `out/reco/*.json`은 대시보드에 올리는 파일입니다.

Last.fm 태그 수집만 따로:

```bash
python3 scripts/fetch_lastfm_tags.py            # data/likes/*.csv 의 모든 아티스트
```

- 의미 없는 태그(seen live, 연도, 국적 등) 제거, 표기 통일(Hip Hop → hip-hop), 점수 10 미만 제외
- 못 찾은 아티스트는 `data/artist_aliases.csv`(artist_name,lastfm_name)로 보정 (예: 혁오,HYUKOH)
- `data/lastfm_report.csv` 아티스트별 결과, `data/lastfm_unmapped_tags.csv` 취향군 매핑이 없는 태그
- 응답은 `data/cache/lastfm/`에 캐시, 초당 4회 이하로 호출

앨범 상세 (`data/album_details.csv`): 앨범 페이지 크롤 결과 url, art_id, art_url, release_date, track_count, duration_sec, label, location, about.
대시보드에는 외부 이미지가 바로 안 뜨므로 실제 커버는 업로드한 파일 주소로 넣어야 하고, 없으면 생성형 커버를 그립니다.

Spotify Voyager로 후보 검색 (선택):

```bash
pip install voyager
python3 scripts/voyager_index.py --k 200
```

Bandcamp 아티스트 태그 벡터로 근사 최근접 이웃 인덱스(`data/bc_artist.voy`)를 만들고,
사용자 취향 벡터로 후보를 빠르게 찾습니다(`reco_ann`). 아티스트끼리 비슷한 팀도 저장합니다(`bc_similar`).
카탈로그가 수십만 팀 이상으로 커지면 "Voyager로 후보 수백 팀 → reco.sql로 정밀 점수" 2단계로 바꿉니다.
최종 추천은 팬 공동구매·발굴 점수로 순위가 바뀌므로, 후보 수(K)는 최종 추천 수보다 넉넉히(수백) 잡아야 합니다.
