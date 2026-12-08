# 정답 발표 일정표

> 자동 생성: `scripts/outcome_calendar.py` (설정 `config/outcome_calendar.json`) · 기준일 2026-12-08. 예측 명단([docs/predictions](predictions/README.md))을 제때 채점하려면 새 정답이 발표 뒤 며칠 안에 들어와야 한다.

## 일정 (다음 예상 순)

| 프로그램 | 종류 | 예상 발표 달 | 다음 예상 창 | 마지막 정답 | 수집 | 출처 | 메모 |
|---|---|---|---|---|---|---|---|
| 올해의 헬로루키 (`hello_rookie_year`) | 정답 | 11~12월 | 2026-11~2026-12 | 2026-11-20 | 수동 | https://www.ebs.co.kr/space/rookie | 연말 결선(2026: 11-20). 본선 진출 발표가 8~10월에 먼저 나옴 |
| 음악취향Y 올해의 신인 (`musicy_rookie`) | 정답 | 12~1월 | 2026-12~2027-01 | 2025-12-29 | 자동 — `scripts/collect_year_end_rookies.py --site musicy` | http://musicy.kr/?c=choice&cidx=5 | 연말 결산 5선(2023: 12-29, 2024: 2025-01-30, 2025: 12-29). Y-Choice '올해의 신인' 목록에 순위와 함께 올라온다 |
| IZM 올해의 신인 (`izm_rookie`) | 정답 | 12월 | 2026-12~2026-12 | 2025-12-21 | 자동 — `scripts/collect_year_end_rookies.py --site izm` | https://www.izm.co.kr/posts?id=33756 | 2025년 처음 시작(12-21 '올해의 아티스트 & 신인', 1팀). IZM API 제목 검색 |
| 한대음 장르 부문 후보·수상 (`kma_genre`) | 정답 | 1~3월 | 2027-01~2027-03 | 2026-02-26 | 수동 | https://www.koreanmusicawards.com | 후보 1월 말~2월 초, 시상 2월 말~3월 |
| 한국힙합어워즈 올해의 신인 (`khha_rookie`) | 정답 | 1~3월 | 2027-01~2027-03 | 2026-02-11 | 자동 — `scripts/collect_outcome_pages.py --site khha` | https://koreanhiphopawards.com/nominees.html | 후보 1월 중순(2025: 01-15, 2026: 01-14), 수상 2월(2026: 02-11). 그해 후보·수상은 /nominees.html·/winners.html |
| 한대음 올해의 신인 (`kma_rookie`) | 정답 | 2~3월 | 2027-02~2027-03 | 2026-02-26 | 수동 | https://www.koreanmusicawards.com | 후보 2월 초, 시상 2월 말~3월 |
| 뷰티풀 민트 라이프 라인업 (`bml`) | 페스티벌 라인업 | 2~4월 | 2027-02~2027-04 | 2026년 라인업 | 수동 — `scripts/collect_festival_lineups.py` | https://www.mintpaper.co.kr | 5월 공연 — 라인업 2~4월. 예측 명단 '큰 페스티벌 첫 출연' 채점에 쓰임 |
| 인천펜타포트 락 페스티벌 라인업 (`penta_main`) | 페스티벌 라인업 | 3~7월 | 2027-03~2027-07 | 2026년 라인업 | 수동 — `scripts/collect_festival_lineups.py` | https://www.pentaportrock.com | 8월 초 공연 — 라인업 3~7월 차수 발표 |
| CJ 튠업 (`cj_tuneup`) | 정답 | 4~6월 | 2027-04~2027-06 | 2026-04-27 | 수동 | https://cjnews.cj.net | 기수 선정 발표 4~6월(가끔 1월). 공식 보도자료·기사 |
| 헬로루키 월간 (`hello_rookie`) | 정답 | 4~9월 | 2027-04~2027-09 | 2026-08-31 | 수동 | https://www.ebs.co.kr/space/rookie | 봄~여름 매달 선정(월간 헬로루키). 연말 결선은 올해의 헬로루키 |
| 뮤즈온 최종 (`museon_final`) | 정답 | 5~6월 | 2027-05~2027-06 | 2026-06-04 | 수동 | https://www.kocca.kr/kocca/bbs/list/B0000137.do?menuNo=204201 | 한국콘텐츠진흥원 공지(5~6월) |
| 펜타포트 슈퍼루키 (`penta_superrookie`) | 정답 | 5~7월 | 2027-05~2027-07 | 2026-05-30 | 수동 | https://www.pentaportrock.com | 본선·최종 5~7월(경기일보·스포츠경향 보도) |
| 뮤콘 쇼케이스 (`mucon`) | 정답 | 5~8월 | 2027-05~2027-08 | 2026-07-13 | 수동 | https://www.kocca.kr/kocca/bbs/list/B0000137.do?menuNo=204201 | 한국콘텐츠진흥원 공지(5~8월, 차수별) |
| 그랜드 민트 페스티벌 라인업 (`gmf`) | 페스티벌 라인업 | 7~9월 | 2027-07~2027-09 | 2026년 라인업 | 수동 — `scripts/collect_festival_lineups.py` | https://www.mintpaper.co.kr | 10월 공연 — 라인업 7~9월 |
| 인디스땅스 결선 (`indiestance`) | 정답 | 8~10월 | 2027-08~2027-10 | 2026-10-17 | 수동 | https://www.gcon.or.kr | 경기콘텐츠진흥원 — 본선 10팀 7~8월, 결선 9~10월 |
| 부산록페 본무대 (`burock_main`) | 정답 | 8~9월 | 2027-08~2027-09 | 2026-11-29 | 자동 — `scripts/collect_outcome_pages.py --site burock` | https://busanrockfestival.com/LINEUP/ | 라인업 8~9월 차수 발표. 같은 해 루키즈(히든스테이지)는 /ROOKIES/·선정 원본으로 자동으로 뺌. 해외·확인 필요 이름은 출력만 |

## 지금 볼 것

- 발표 시기: 음악취향Y 올해의 신인 (예상 12~1월)
- 발표 시기: IZM 올해의 신인 (예상 12월)
- 곧 발표: 한대음 장르 부문 후보·수상 (예상 1~3월)
- 곧 발표: 한국힙합어워즈 올해의 신인 (예상 1~3월)
- 곧 발표: 한대음 올해의 신인 (예상 2~3월)
- 곧 발표: 뷰티풀 민트 라이프 라인업 (예상 2~4월)

## 수동 정답 넣는 절차

수동 정답은 발표 뒤 3일 안에 넣는다: ① 출처 URL에서 공식 명단 확인(기사는 공식 발표 인용만) ② data/raw/raw_outcome_<날짜>_manual_<프로그램>.csv 를 csv_schema raw_outcome 형식으로 작성(round=회차·연도, result=winner/finalist/selected 등, note에 상·순위) ③ .venv/bin/python scripts/validate_csv.py 로 형식 검사 ④ 코디네이터가 load_pg.py → export_lab_data.py 로 적재 ⑤ 다음 매일 실행에서 prediction_log.py 가 예측 명단을 채점한다. 한 줄로 넣기: .venv/bin/python scripts/add_outcome.py --program <코드> --year <회차> --result <winner|finalist|selected|nominee|shortlist> --date <발표일> --url <근거> "팀1" "팀2" — 형식 검사까지 하고, 팀 이름이 우리 팀 표에 없으면 비슷한 이름을 알려 준다. 12월 발표 당일 표: docs/outcome_watch_2026-12.md.

- 늦음 경고는 매일 데이터 검사(`docs/data_checks.md` '정답 발표 일정')에도 뜬다.
- 예상 달은 지난 발표일로 정했다. 해마다 바뀌면 `config/outcome_calendar.json` 의 months 만 고친다.
