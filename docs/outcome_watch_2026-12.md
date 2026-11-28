# 12월에 올 정답 — 발표 당일 바로 돌릴 표 (2026-12)

> [정답 발표 일정표](outcome_calendar.md)에서 2026-12~2027-01에 예상되는 것만 골랐다. 작년 날짜·글 주소는 이미 넣은 원본(data/raw/raw_outcome_*.csv)에서 확인했다.
> 자동 수집은 매일 21:00 실행에 들어 있다(12·1월 연말 결산). 아래 명령은 발표를 보고 **바로** 넣고 싶을 때 손으로 돌리는 것이다.

| 정답 | 올해 예상 | 작년(지난 회차) 발표일 | 작년 글 주소 | 올해 확인할 곳 | 발표 당일 명령 |
|---|---|---|---|---|---|
| 음악취향Y 올해의 신인 (`musicy_rookie`, A) | 12월 말 (늦으면 1월 말) | 2025-12-29 (2025 회차) · 2025-01-30 (2024 회차) | Y-Choice 목록 http://musicy.kr/?c=choice&cidx=5 (2025 1위 글 `ix=9187`) · 2024 요약 글 http://musicy.kr/?c=zine&s=1&gbn=viewok&ix=8867 | 위 Y-Choice 목록 첫 쪽 | `.venv/bin/python scripts/collect_year_end_rookies.py --site musicy` |
| IZM 올해의 신인 (`izm_rookie`, A) | 12월 셋째 주 | 2025-12-21 (첫 회) | https://www.izm.co.kr/posts?id=33756 ('2025 올해의 아티스트 & 신인') | IZM 연말결산 글 ('YYYY 올해의 아티스트 & 신인') | `.venv/bin/python scripts/collect_year_end_rookies.py --site izm` |
| 올해의 헬로루키 (`hello_rookie_year`, S) | **올해 분은 이미 들어옴** — 결선 2026-11-20 | 2026-11-20 (2023~2025는 대회 없음, 그 전 2022-11-24) | https://n.news.naver.com/mnews/article/001/0016455619?sid=103 | EBS 스페이스 공감 헬로루키 https://www.ebs.co.kr/space/rookie | 할 일 없음 (빠진 팀이 보이면 아래 `add_outcome.py`) |
| 한국힙합어워즈 올해의 신인 후보 (`khha_rookie`, A) | 1월 중순 (12월에 나올 수도) | 후보 2026-01-14 · 수상 2026-02-11 (2025: 후보 01-15 · 수상 02-28) | https://koreanhiphopawards.com/nominees.html · /winners.html (지난해는 /2025/nominees.html) | 같은 주소 (그해 것만 루트 주소) | `.venv/bin/python scripts/collect_outcome_pages.py --site khha` |

**그다음(1~2월):** 한대음 장르 부문·올해의 신인 후보(작년 2026-01 말~02-26) — 수동이라 발표 기사를 보고 `add_outcome.py`로 넣는다.

## 수동으로 넣을 때 (한 줄)

```
.venv/bin/python scripts/add_outcome.py --program kma_rookie --year 2027 --result nominee \
    --date 2027-02-03 --url https://www.koreanmusicawards.com "팀1" "팀2"
```

- 형식 검사까지 하고, 팀 이름이 우리 팀 표에 있는지(없으면 비슷한 이름) 알려 준다. 이미 넣은 팀은 건너뛴다.
- 결과 코드: winner(수상) · finalist(결선) · selected(선정·본선) · nominee(후보) · shortlist(최종 후보·상위) — 등급은 적재 때 기존 규칙으로 정해진다.
- 넣은 뒤: 코디네이터 적재(load_pg → export_lab_data) → 다음 매일 실행에서 예측 명단(docs/predictions) 채점.
