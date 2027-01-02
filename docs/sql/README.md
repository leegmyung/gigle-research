# SQL 분석·검증 결과 (PostgreSQL)

_자동 생성: `python3 scripts/run_pg_queries.py` · 2027-01-02 15:15 기준 데이터_

모든 쿼리는 `sql/kr/`에 원문이 있어요. 같은 팀 잇기는 대표 팀 키(`team_key` — 연결표 `ref.artist_xref` 우선, 없으면 괄호 별칭), 날짜는 후보 신호 = 기간 끝, 정답 = 기간 첫날로 비교해요 (`sql/kr/00_core_views.sql`).

## 분석 SQL

신호가 나중의 성공(정답)을 얼마나 먼저 알려 주는지

### a01_signal_hit_rate

- 질문: 선정·지원 프로그램(신호)마다, 2020~2024년(정답 기간 전 5년)에 뽑힌 팀 중
- 2025년 이후 '센 정답'(counted 정답)을 받은 팀은 몇 %인가?
- 왜 중요한가: 어느 선정·지원 프로그램이 나중 성공을 미리 알려주는 '좋은 신호'인지 고르는 기준이 된다.
- 같은 프로그램 계열(예: 예선 → 본선)은 사실상 같은 대회라 정답에서 뺀다 (ref.same_program).
- 읽는 법: 맨 아래 '(기준선)' 줄은 같은 기간 아무 갈래에서든 신호가 있던 모든 팀의 적중률. 이보다 높아야 의미 있다.
- 신호_팀수 = 분모, 정답_팀수 = 신호 날짜 뒤에 정답을 받은 팀. 적중률이 높을수록 좋은 신호.
- 분모가 작으면(10팀 미만) 우연일 수 있으니 숫자보다 '0인지 아닌지' 정도로 본다.

<details><summary>쿼리 보기</summary>

```sql
WITH params AS (
    SELECT DATE '2025-01-01' AS outcome_from,
           DATE '2020-01-01' AS lookback_from          -- 정답 기간 시작 5년 전
),
sel_signal AS (                                       -- 기간 안 선정·지원 신호 (팀 × 프로그램, 가장 이른 날짜)
    SELECT s.program, s.team_key, MIN(s.signal_date) AS signal_date
    FROM core.v_signal s
    CROSS JOIN params p
    WHERE s.branch = '선정·지원'
      AND s.signal_date >= p.lookback_from
      AND s.signal_date <  p.outcome_from
    GROUP BY s.program, s.team_key
),
outcome AS (                                          -- 예측 대상 정답 (센 것만)
    SELECT o.program AS outcome_program, o.team_key, o.announced_start
    FROM core.v_outcome o
    CROSS JOIN params p
    WHERE o.counted
      AND o.announced_start >= p.outcome_from
),
any_signal AS (                                       -- 기준선: 기간 안 아무 갈래 신호 (팀별 가장 이른 날짜)
    SELECT s.team_key, MIN(s.signal_date) AS signal_date
    FROM core.v_signal s
    CROSS JOIN params p
    WHERE s.signal_date >= p.lookback_from
      AND s.signal_date <  p.outcome_from
    GROUP BY s.team_key
),
baseline AS (
    SELECT COUNT(DISTINCT a.team_key) AS signal_teams,
           COUNT(DISTINCT CASE WHEN EXISTS (
               SELECT 1 FROM outcome oc
               WHERE a.team_key = oc.team_key
                 AND a.signal_date < oc.announced_start) THEN a.team_key END) AS hit_teams
    FROM any_signal a
),
hit AS (                                              -- 신호 뒤에 정답이 온 팀 (같은 프로그램 계열 제외)
    SELECT DISTINCT ss.program, ss.team_key
    FROM sel_signal ss
    JOIN outcome oc
      ON ss.team_key = oc.team_key
     AND ss.signal_date < oc.announced_start
    WHERE NOT EXISTS (
        SELECT 1 FROM ref.same_program sp
        WHERE sp.selection_program = ss.program
          AND sp.outcome_program   = oc.outcome_program
    )
),
by_program AS (
    SELECT ss.program                                        AS 선정지원_프로그램,
           COUNT(DISTINCT ss.team_key)                     AS 신호_팀수,
           COUNT(DISTINCT h.team_key)                      AS 정답_팀수,
           0                                                 AS sort_group
    FROM sel_signal ss
    LEFT JOIN hit h
      ON h.program = ss.program AND h.team_key = ss.team_key
    GROUP BY ss.program
    UNION ALL
    SELECT '(기준선: 모든 신호 팀)', signal_teams, hit_teams, 1
    FROM baseline
)
SELECT 선정지원_프로그램, 신호_팀수, 정답_팀수,
       ROUND(100.0 * 정답_팀수 / NULLIF(신호_팀수, 0), 1) AS 적중률_pct
FROM by_program
ORDER BY sort_group, 적중률_pct DESC, 신호_팀수 DESC;
```

</details>

결과 10행

| 선정지원_프로그램 | 신호_팀수 | 정답_팀수 | 적중률_pct |
|---|---|---|---|
| cmyk | 3 | 2 | 66.7 |
| burock_rookies | 25 | 7 | 28.0 |
| band_discovery | 23 | 4 | 17.4 |
| yoojaeha_finalist | 51 | 4 | 7.8 |
| dmz_lineup | 52 | 4 | 7.7 |
| muse_sejong | 24 | 1 | 4.2 |
| hello_rookie_applicant | 487 | 12 | 2.5 |
| superrookie | 22 | 0 | 0.0 |
| gb_creation | 21 | 0 | 0.0 |
| (기준선: 모든 신호 팀) | 17540 | 113 | 0.6 |

### a02_lead_time

- 질문: 정답(센 것)을 받은 팀은, 정답 몇 개월 전에 처음 우리 레이더(신호)에 잡혔나?
- 왜 중요한가: 리드타임(미리 알아챈 기간)이 길수록 '남보다 먼저 발굴'했다는 뜻이다. 갈래별로 비교하면
- 어느 갈래가 가장 일찍 신호를 주는지 알 수 있다.
- 읽는 법: 갈래 = 그 갈래의 첫 신호 기준, '(전체)' = 갈래 무관 가장 이른 신호. 중앙값_개월 = 절반의 팀이 이보다 일찍 잡힘.
- 6/12/24개월_이상_pct = 그만큼 미리 잡힌 팀 비율. 신호는 2020-01-01 이후 · 정답 날짜보다 앞선 것만,
- 정답과 같은 프로그램 계열의 선정 신호(ref.same_program)는 뺀다.
- 데이터 주의: 발매·큐레이션은 2026-11 수집분뿐이라 정답보다 앞선 신호가 거의 없다(사실상 공연·선정 비교).

<details><summary>쿼리 보기</summary>

```sql
WITH params AS (
    SELECT DATE '2025-01-01' AS outcome_from,
           DATE '2020-01-01' AS lookback_from
),
outcome_team AS (                                    -- 팀별 첫 정답 (2025년 이후)
    SELECT t.team_key, t.first_program, t.first_outcome_date
    FROM core.v_outcome_team t
    CROSS JOIN params p
    WHERE t.first_outcome_date >= p.outcome_from
),
first_signal AS (                                    -- 팀 × 갈래별 정답 전 첫 신호
    SELECT ot.team_key, s.branch, ot.first_outcome_date,
           MIN(s.signal_date) AS first_signal_date
    FROM outcome_team ot
    CROSS JOIN params p
    JOIN core.v_signal s
      ON s.team_key = ot.team_key
     AND s.signal_date <  ot.first_outcome_date
     AND s.signal_date >= p.lookback_from
    WHERE NOT EXISTS (
        SELECT 1 FROM ref.same_program sp
        WHERE sp.selection_program = s.program
          AND sp.outcome_program   = ot.first_program
    )
    GROUP BY ot.team_key, s.branch, ot.first_outcome_date
),
lead AS (                                            -- 갈래별 + 갈래 무관(전체) 리드타임(개월)
    SELECT branch, team_key,
           (first_outcome_date - first_signal_date) / 30.44 AS lead_months
    FROM first_signal
    UNION ALL
    SELECT '(전체)', team_key,
           (MAX(first_outcome_date) - MIN(first_signal_date)) / 30.44
    FROM first_signal
    GROUP BY team_key
)
SELECT l.branch                                                       AS 갈래,
       COUNT(*)                                                       AS 팀수,
       (SELECT COUNT(*) FROM outcome_team)                            AS 정답_팀_전체,
       ROUND(CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY l.lead_months) AS numeric), 1) AS 중앙값_개월,
       ROUND(CAST(MIN(l.lead_months) AS numeric), 1)                  AS 최소_개월,
       ROUND(CAST(MAX(l.lead_months) AS numeric), 1)                  AS 최대_개월,
       ROUND(100.0 * SUM(CASE WHEN l.lead_months >= 6  THEN 1 ELSE 0 END) / COUNT(*), 1) AS "6개월_이상_pct",
       ROUND(100.0 * SUM(CASE WHEN l.lead_months >= 12 THEN 1 ELSE 0 END) / COUNT(*), 1) AS "12개월_이상_pct",
       ROUND(100.0 * SUM(CASE WHEN l.lead_months >= 24 THEN 1 ELSE 0 END) / COUNT(*), 1) AS "24개월_이상_pct"
FROM lead l
GROUP BY l.branch
ORDER BY CASE WHEN l.branch = '(전체)' THEN 0 ELSE 1 END, 팀수 DESC;
```

</details>

결과 5행

| 갈래 | 팀수 | 정답_팀_전체 | 중앙값_개월 | 최소_개월 | 최대_개월 | 6개월_이상_pct | 12개월_이상_pct | 24개월_이상_pct |
|---|---|---|---|---|---|---|---|---|
| (전체) | 112 | 121 | 21.2 | 0.5 | 64.8 | 85.7 | 65.2 | 45.5 |
| 큐레이션 | 82 | 121 | 10.5 | 0.1 | 64.8 | 74.4 | 45.1 | 25.6 |
| 발매 | 78 | 121 | 16.7 | 0.5 | 60.5 | 82.1 | 57.7 | 34.6 |
| 공연 | 67 | 121 | 14.7 | 0.3 | 62.6 | 79.1 | 56.7 | 41.8 |
| 선정·지원 | 30 | 121 | 4.0 | 0.8 | 43.9 | 36.7 | 20.0 | 20.0 |

### a03_mid_to_final

- 질문: 중간 정답(mid) 프로그램마다, 받은 팀 중 그 뒤 최종 정답(final)까지 받은 팀은 몇 %인가?
- 왜 중요한가: 중간 정답이 최종 정답의 '디딤돌'인지 알면, 중간 정답을 받은 팀을 다음 후보로 바로 올릴 수 있다.
- 같은 계열(예: 헬로루키 월간 → 헬로루키 올해의)은 한 대회 안의 승급이라 뺀다 (ref.outcome_same_family).
- 읽는 법: 중간을 신호로 보므로 중간 날짜 = 기간 마지막 날(announced_end), 최종 날짜 = 기간 첫날(announced_start).
- 최종_전환율이 높을수록 좋은 디딤돌. 중간 정답이 2025~2026에만 있어 '뒤에 올 시간'이 짧다는 점에 주의.

<details><summary>쿼리 보기</summary>

```sql
WITH mid AS (                                        -- 팀 × 중간 프로그램 (가장 이른 날짜)
    SELECT program AS mid_program, team_key,
           MIN(COALESCE(announced_end, announced_start)) AS mid_date
    FROM core.v_outcome
    WHERE counted AND tier = 'mid'
    GROUP BY program, team_key
),
final_o AS (
    SELECT program AS final_program, team_key, announced_start AS final_date
    FROM core.v_outcome
    WHERE counted AND tier = 'final'
),
converted AS (                                       -- 중간 뒤에 (다른 계열) 최종을 받은 팀
    SELECT m.mid_program, m.team_key,
           MIN(f.final_date - m.mid_date) AS days_to_final
    FROM mid m
    JOIN final_o f
      ON m.team_key = f.team_key
     AND m.mid_date < f.final_date
    WHERE NOT EXISTS (
        SELECT 1 FROM ref.outcome_same_family fam
        WHERE fam.mid_program   = m.mid_program
          AND fam.final_program = f.final_program
    )
    GROUP BY m.mid_program, m.team_key
)
SELECT m.mid_program                                       AS 중간_프로그램,
       COUNT(DISTINCT m.team_key)                        AS 중간_팀수,
       COUNT(DISTINCT c.team_key)                        AS 최종까지_팀수,
       ROUND(100.0 * COUNT(DISTINCT c.team_key)
             / NULLIF(COUNT(DISTINCT m.team_key), 0), 1) AS 최종_전환율_pct,
       ROUND(AVG(c.days_to_final) / 30.44, 1)              AS 평균_걸린_개월,
       MIN(m.mid_date)                                     AS 중간_첫날짜,
       MAX(m.mid_date)                                     AS 중간_끝날짜
FROM mid m
LEFT JOIN converted c
  ON c.mid_program = m.mid_program AND c.team_key = m.team_key
GROUP BY m.mid_program
ORDER BY 최종_전환율_pct DESC, 중간_팀수 DESC;
```

</details>

결과 7행

| 중간_프로그램 | 중간_팀수 | 최종까지_팀수 | 최종_전환율_pct | 평균_걸린_개월 | 중간_첫날짜 | 중간_끝날짜 |
|---|---|---|---|---|---|---|
| museon_final | 70 | 12 | 17.1 | 13.5 | 2021-06-16 | 2026-06-04 |
| indiestance | 41 | 7 | 17.1 | 8.4 | 2019-10-25 | 2026-10-17 |
| kma_genre | 135 | 20 | 14.8 | 3.6 | 2021-01-26 | 2026-02-05 |
| hello_rookie | 8 | 1 | 12.5 | 5.1 | 2026-04-28 | 2026-08-31 |
| penta_superrookie | 38 | 4 | 10.5 | 6.2 | 2022-07-09 | 2026-05-30 |
| burock_main | 79 | 8 | 10.1 | 10.6 | 2021-09-30 | 2026-11-29 |
| mucon | 58 | 3 | 5.2 | 5.4 | 2021-08-10 | 2026-07-13 |

### a04_career_at_outcome

- 질문: 정답 프로그램별로, 정답 받을 당시 팀은 첫 발매 후 몇 년 차였나? 우리 '신인 기준'(3년 이내 & 앨범 10개 이하)을 몇 %가 통과하나?
- 왜 중요한가: 정답이 정말 '신인' 대상인지 확인한다. 기성 팀이 많이 섞인 프로그램은 신인 발굴의 정답으로 쓰기 어렵다.
- 읽는 법: 버전 '전체' = 프로필이 있는 모든 정답, '동명제외' = 같은 이름 프로필이 2개 이상(profile_count>1)인 팀 제외.
- 프로필_있음 / 정답_건수 = 연차를 알 수 있는 비율. 연차 구간 열은 건수, 신인기준_통과율은 프로필 있는 건 중 비율.
- 데이터 주의: 멜론 프로필이 83개뿐이라 일부 정답은 연차를 모른다. 현재 profile_count>1 인 팀이 없어 두 버전이 같다.

<details><summary>쿼리 보기</summary>

```sql
WITH newcomer_rule AS (
    SELECT 3 AS max_years, 10 AS max_albums
),
base AS (                                            -- 센 정답 1건 = 1행, 정답 당시 연차·앨범 수
    SELECT o.program, o.artist_key, o.years_at_outcome,
           ap.album_count, COALESCE(ap.profile_count, 0) AS profile_count
    FROM core.v_outcome o
    LEFT JOIN core.v_artist_profile ap ON ap.artist_key = o.artist_key
    WHERE o.counted
),
versioned AS (                                       -- 두 버전을 세로로 쌓기
    SELECT '전체' AS version, b.* FROM base b
    UNION ALL
    SELECT '동명제외', b.* FROM base b WHERE b.profile_count <= 1
)
SELECT v.version                                                      AS 버전,
       v.program                                                      AS 정답_프로그램,
       COUNT(*)                                                       AS 정답_건수,
       COUNT(v.years_at_outcome)                                      AS 프로필_있음,
       ROUND(CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY v.years_at_outcome) AS numeric), 1) AS 연차_중앙값,
       SUM(CASE WHEN v.years_at_outcome <  1 THEN 1 ELSE 0 END)       AS "1년미만",
       SUM(CASE WHEN v.years_at_outcome >= 1 AND v.years_at_outcome < 3 THEN 1 ELSE 0 END) AS "1_3년",
       SUM(CASE WHEN v.years_at_outcome >= 3 AND v.years_at_outcome < 5 THEN 1 ELSE 0 END) AS "3_5년",
       SUM(CASE WHEN v.years_at_outcome >= 5 THEN 1 ELSE 0 END)       AS "5년이상",
       ROUND(100.0 * SUM(CASE WHEN v.years_at_outcome <= r.max_years
                               AND COALESCE(v.album_count, 0) <= r.max_albums THEN 1 ELSE 0 END)
             / NULLIF(COUNT(v.years_at_outcome), 0), 1)               AS 신인기준_통과율_pct
FROM versioned v
CROSS JOIN newcomer_rule r
GROUP BY v.version, v.program
ORDER BY v.version DESC, 정답_건수 DESC, v.program;
```

</details>

결과 26행

| 버전 | 정답_프로그램 | 정답_건수 | 프로필_있음 | 연차_중앙값 | 1년미만 | 1_3년 | 3_5년 | 5년이상 | 신인기준_통과율_pct |
|---|---|---|---|---|---|---|---|---|---|
| 전체 | kma_genre | 182 | 182 | 2.4 | 47 | 61 | 73 | 1 | 44.0 |
| 전체 | burock_main | 111 | 111 | 2.2 | 18 | 51 | 40 | 2 | 36.9 |
| 전체 | musicy_rookie | 107 | 93 | 1.0 | 43 | 36 | 6 | 8 | 66.7 |
| 전체 | museon_final | 70 | 66 | 3.1 | 8 | 25 | 22 | 11 | 25.8 |
| 전체 | mucon | 66 | 66 | 2.9 | 7 | 27 | 31 | 1 | 31.8 |
| 전체 | khha_rookie | 57 | 48 | 2.1 | 7 | 28 | 10 | 3 | 39.6 |
| 전체 | hello_rookie_year | 54 | 52 | 1.9 | 12 | 29 | 7 | 4 | 51.9 |
| 전체 | kma_rookie | 50 | 44 | 1.2 | 16 | 20 | 4 | 4 | 45.5 |
| 전체 | cj_tuneup | 49 | 49 | 2.8 | 9 | 16 | 8 | 16 | 28.6 |
| 전체 | indiestance | 41 | 39 | 2.6 | 10 | 10 | 7 | 12 | 25.6 |
| 전체 | penta_superrookie | 38 | 36 | 3.8 | 6 | 9 | 13 | 8 | 33.3 |
| 전체 | hello_rookie | 8 | 8 | 1.5 | 2 | 6 | 0 | 0 | 75.0 |
| 전체 | izm_rookie | 2 | 2 | 0.8 | 1 | 1 | 0 | 0 | 100.0 |
| 동명제외 | kma_genre | 88 | 88 | 2.1 | 27 | 33 | 27 | 1 | 62.5 |
| 동명제외 | musicy_rookie | 72 | 59 | 1.0 | 26 | 27 | 4 | 2 | 88.1 |

_26행 중 15행만 표시_

### a05_cross_branch_now

- 질문: 최근 180일 안에 2개 이상 갈래(공연 / 선정·지원 / 발매 / 큐레이션)에 동시에 나온 팀은 누구인가?
- 왜 중요한가: 여러 갈래에서 동시에 보이는 팀은 '움직이고 있는' 팀이다. 지금 시점의 발굴 후보 미리보기.
- 읽는 법: 갈래_수가 많고 최근_날짜가 가까울수록 위. 이미_정답 = 이미 센 정답을 받은 팀(발굴 의미가 적음).
- 기준일은 오늘(CURRENT_DATE). 미래 날짜(예정 공연 등)는 뺀다. 같은 팀은 team_key(아티스트 연결표, 없으면 괄호 별칭)로 묶는다.

<details><summary>쿼리 보기</summary>

```sql
WITH params AS (
    SELECT CURRENT_DATE AS as_of, CURRENT_DATE - 180 AS window_from
),
recent AS (
    SELECT s.team_key,                                   -- 팀 대표 키 (core 뷰: 연결표 → 괄호 별칭)
           s.artist_text, s.branch, s.signal_date
    FROM core.v_signal s
    CROSS JOIN params p
    WHERE s.signal_date >= p.window_from
      AND s.signal_date <= p.as_of
      AND s.artist_key IS NOT NULL AND s.artist_key <> ''
),
team AS (
    SELECT team_key,
           MIN(artist_text)                                   AS 표시_이름,
           COUNT(DISTINCT branch)                             AS 갈래_수,
           STRING_AGG(DISTINCT branch, ', ')                  AS 갈래_목록,
           COUNT(*)                                           AS 신호_건수,
           MAX(signal_date)                                   AS 최근_날짜
    FROM recent
    GROUP BY team_key
    HAVING COUNT(DISTINCT branch) >= 2
)
SELECT t.표시_이름, t.team_key AS 팀_키, t.갈래_수, t.갈래_목록, t.신호_건수, t.최근_날짜,
       CASE WHEN EXISTS (
           SELECT 1 FROM core.v_outcome_team o
           WHERE o.team_key = t.team_key
       ) THEN 'Y' ELSE '' END                                 AS 이미_정답
FROM team t
ORDER BY t.갈래_수 DESC, t.최근_날짜 DESC, t.신호_건수 DESC
LIMIT 50;
```

</details>

결과 50행

| 표시_이름 | 팀_키 | 갈래_수 | 갈래_목록 | 신호_건수 | 최근_날짜 | 이미_정답 |
|---|---|---|---|---|---|---|
| 오이스터즈 | 오이스터즈 | 4 | 공연, 발매, 선정·지원, 큐레이션 | 51 | 2027-01-02 | Y |
| 최춘목밴드 | 최춘목밴드 | 4 | 공연, 발매, 선정·지원, 큐레이션 | 30 | 2026-12-31 |  |
| 에디앤더브릭스 | 에디앤더브릭스 | 4 | 공연, 발매, 선정·지원, 큐레이션 | 24 | 2026-12-27 | Y |
| 시인을 위하여 | 시인을위하여 | 4 | 공연, 발매, 선정·지원, 큐레이션 | 21 | 2026-12-24 |  |
| 델리움 | 델리움 | 4 | 공연, 발매, 선정·지원, 큐레이션 | 15 | 2026-12-20 |  |
| 퓨처피어클럽 | 퓨처피어클럽 | 3 | 공연, 발매, 큐레이션 | 32 | 2027-01-02 | Y |
| 다다다 | 다다다 | 3 | 공연, 발매, 선정·지원 | 30 | 2027-01-02 | Y |
| 올드잉글리쉬쉽독 | 올드잉글리쉬쉽독 | 3 | 공연, 발매, 큐레이션 | 28 | 2027-01-02 |  |
| 피스피자피스 | 피스피자피스 | 3 | 공연, 발매, 큐레이션 | 26 | 2027-01-02 |  |
| 이아직 | 이아직 | 3 | 공연, 발매, 큐레이션 | 21 | 2027-01-02 |  |
| 양치기소년단 | 양치기소년단 | 3 | 공연, 발매, 큐레이션 | 19 | 2027-01-02 | Y |
| 한로로 | 한로로 | 3 | 공연, 발매, 큐레이션 | 14 | 2027-01-02 | Y |
| 박진 | 진 | 3 | 공연, 발매, 큐레이션 | 8 | 2027-01-02 |  |
| 최윤서 | 최윤서 | 3 | 공연, 발매, 큐레이션 | 7 | 2027-01-02 |  |
| 허키 시바세키 | hukkyshibaseki | 3 | 공연, 발매, 큐레이션 | 7 | 2027-01-02 |  |

_50행 중 15행만 표시_

### a06_tastemaker_venues

- 질문: 2024년에 공연한 팀 기준으로, 어느 공연장의 출연 팀이 2025년 이후 센 정답을 가장 많이 받았나? (상위 15곳)
- 왜 중요한가: 될성부른 팀을 먼저 세우는 '안목 있는 공연장'을 찾으면, 그 공연장 라인업 자체가 좋은 신호가 된다.
- 읽는 법: 출연_팀수(최소 20팀) 중 정답_팀수 비율. 기준선_pct(2024년 공연한 모든 팀의 비율)보다 몇 배 높은지(배수)를 본다.
- 공연장 이름은 주소 괄호를 뗀 이름. 빈 값·'공연장 미정'은 뺀다. 정답 팀이 1~2팀만 달라져도 순위가 바뀌니 주의.

<details><summary>쿼리 보기</summary>

```sql
WITH params AS (
    SELECT DATE '2024-01-01' AS gig_from, DATE '2024-12-31' AS gig_to,
           DATE '2025-01-01' AS outcome_from, 20 AS min_teams
),
gig_2024 AS (                                        -- 공연장 × 팀 (2024년)
    SELECT DISTINCT
           COALESCE(vm.venue, TRIM(split_part(g.venue_text, ' (', 1))) AS venue,
           COALESCE(tm.team_key, g.artist_key) AS team_key   -- 팀 대표 키
    FROM raw.raw_kr_gig g
    CROSS JOIN params p
    LEFT JOIN core.v_venue_map vm ON vm.variant = TRIM(split_part(g.venue_text, ' (', 1))   -- 공연장 대표 이름
    LEFT JOIN core.v_team_map tm ON tm.variant_key = g.artist_key
    WHERE g.gig_date BETWEEN p.gig_from AND p.gig_to
      AND g.artist_key IS NOT NULL AND g.artist_key <> ''
),
gig_clean AS (
    SELECT * FROM gig_2024
    WHERE venue <> '' AND venue <> '공연장 미정'
),
outcome AS (
    SELECT o.team_key
    FROM core.v_outcome o
    CROSS JOIN params p
    WHERE o.counted AND o.announced_start >= p.outcome_from   -- 2024 공연은 항상 2025+ 정답보다 앞선다
),
team_hit AS (                                        -- 팀별 정답 여부 (같은 팀 규칙)
    SELECT t.team_key,
           MAX(CASE WHEN oc.team_key IS NOT NULL THEN 1 ELSE 0 END) AS is_hit
    FROM (SELECT DISTINCT team_key FROM gig_2024) t
    LEFT JOIN outcome oc ON oc.team_key = t.team_key
    GROUP BY t.team_key
),
baseline AS (
    SELECT 100.0 * SUM(is_hit) / COUNT(*) AS base_pct FROM team_hit
),
venue_stat AS (
    SELECT gc.venue,
           COUNT(DISTINCT gc.team_key)                                      AS team_cnt,
           COUNT(DISTINCT CASE WHEN th.is_hit = 1 THEN gc.team_key END)     AS hit_cnt
    FROM gig_clean gc
    JOIN team_hit th ON th.team_key = gc.team_key
    GROUP BY gc.venue
    HAVING COUNT(DISTINCT gc.team_key) >= (SELECT min_teams FROM params)   -- 순위 매기기 전에 거른다
)
SELECT RANK() OVER (ORDER BY 1.0 * v.hit_cnt / v.team_cnt DESC)  AS 순위,
       v.venue                                                    AS 공연장,
       v.team_cnt                                                 AS 출연_팀수,
       v.hit_cnt                                                  AS 정답_팀수,
       ROUND(100.0 * v.hit_cnt / v.team_cnt, 1)                   AS 정답_비율_pct,
       ROUND(CAST(b.base_pct AS numeric), 1)                      AS 기준선_pct,
       ROUND(CAST(100.0 * v.hit_cnt / v.team_cnt / NULLIF(b.base_pct, 0) AS numeric), 1) AS 배수
FROM venue_stat v
CROSS JOIN baseline b
ORDER BY 1.0 * v.hit_cnt / v.team_cnt DESC, v.team_cnt DESC
LIMIT 15;
```

</details>

결과 15행

| 순위 | 공연장 | 출연_팀수 | 정답_팀수 | 정답_비율_pct | 기준선_pct | 배수 |
|---|---|---|---|---|---|---|
| 1 | 송도달빛축제공원 | 42 | 10 | 23.8 | 3.3 | 7.3 |
| 2 | 삼락생태공원 | 61 | 14 | 23.0 | 3.3 | 7.0 |
| 3 | 임진각 평화누리공원 | 25 | 5 | 20.0 | 3.3 | 6.1 |
| 4 | 홍대 일대 라이브클럽 | 29 | 5 | 17.2 | 3.3 | 5.3 |
| 5 | 올림픽공원 | 96 | 13 | 13.5 | 3.3 | 4.1 |
| 6 | 클럽 온에어 | 23 | 3 | 13.0 | 3.3 | 4.0 |
| 7 | KT&G 상상마당 홍대 라이브홀 | 33 | 4 | 12.1 | 3.3 | 3.7 |
| 8 | KT&G 상상마당 부산 3층 라이브홀 | 40 | 4 | 10.0 | 3.3 | 3.1 |
| 9 | 무신사개러지 | 97 | 9 | 9.3 | 3.3 | 2.8 |
| 10 | A.O.R | 72 | 6 | 8.3 | 3.3 | 2.5 |
| 11 | 석촌호수 아뜰리에 | 26 | 2 | 7.7 | 3.3 | 2.3 |
| 12 | 오방가르드 | 121 | 9 | 7.4 | 3.3 | 2.3 |
| 13 | Club FF | 315 | 22 | 7.0 | 3.3 | 2.1 |
| 14 | 언드 | 52 | 3 | 5.8 | 3.3 | 1.8 |
| 15 | 무대륙 | 24 | 1 | 4.2 | 3.3 | 1.3 |

### a07_cobill_with_outcome

- 질문: '같은 무대 동료' — 같은 날·같은 공연장에서 정답 받은 팀과 함께 선 적 있는 팀은, 그렇지 않은 팀보다 나중에 정답을 더 많이 받나?
- 왜 중요한가: 잘되는 팀과 자주 같은 무대에 서는 팀은 같은 씬·같은 기획자 눈에 든 팀일 가능성이 크다(네트워크 신호).
- 읽는 법: 동료_유형 3가지 — '이미 정답 팀과 같이 섬' = 공연 당시 상대가 이미 정답을 받은 상태(지금 시점에서도 쓸 수 있는 신호),
- '나중 정답 팀과만 같이 섬' = 상대가 공연 뒤에 정답을 받음(그때는 몰랐던 정보라 예측 신호로는 못 쓰고 '씬 근접도' 참고용),
- '정답 팀과 같이 선 적 없음' = 비교 기준. 정답_비율이 기준보다 높으면 동료 신호가 있다는 뜻.
- 데이터 주의: 정답이 모두 2025년 이후라 2024 공연에서는 '이미 정답' 그룹이 생길 수 없다. 그래서 2025 상반기 공연을
- 두 번째 기간으로 함께 본다(그 기간 전에 이미 정답을 받은 팀은 후보에서 뺀다). 페스티벌처럼 출연 팀이 많은 날도 그대로 센다.
- '나중 정답' 그룹에는 서로가 둘 다 나중에 정답을 받은 경우(같은 쇼케이스 출신 등)도 섞여 비율이 부풀 수 있다.

<details><summary>쿼리 보기</summary>

```sql
WITH periods AS (
    SELECT '2024 공연' AS period, DATE '2024-01-01' AS gig_from, DATE '2024-12-31' AS gig_to
    UNION ALL
    SELECT '2025 상반기 공연', DATE '2025-01-01', DATE '2025-06-30'
),
outcome_team AS (                                    -- 팀별 첫 센 정답 날짜
    SELECT team_key, first_outcome_date
    FROM core.v_outcome_team
),
gig AS (                                             -- 공연 1회 = 날짜 × 공연장, 출연 팀
    SELECT DISTINCT p.period, g.gig_date,
           COALESCE(vm.venue, TRIM(split_part(g.venue_text, ' (', 1))) AS venue,
           COALESCE(tm.team_key, g.artist_key) AS team_key   -- 팀 대표 키
    FROM raw.raw_kr_gig g
    JOIN periods p ON g.gig_date BETWEEN p.gig_from AND p.gig_to
    LEFT JOIN core.v_venue_map vm ON vm.variant = TRIM(split_part(g.venue_text, ' (', 1))   -- 공연장 대표 이름
    LEFT JOIN core.v_team_map tm ON tm.variant_key = g.artist_key
    WHERE g.artist_key IS NOT NULL AND g.artist_key <> ''
      AND TRIM(split_part(g.venue_text, ' (', 1)) NOT IN ('', '공연장 미정')
),
gig_with_outcome AS (                                -- 공연 출연 팀에 '첫 정답 날짜' 붙이기
    SELECT gg.*, ot.first_outcome_date
    FROM gig gg
    LEFT JOIN outcome_team ot ON ot.team_key = gg.team_key
),
cobill AS (                                          -- 팀 A × 같은 무대의 정답 팀 B
    SELECT a.period, a.team_key,
           MAX(CASE WHEN b.first_outcome_date <= a.gig_date THEN 1 ELSE 0 END) AS with_already,
           MAX(CASE WHEN b.first_outcome_date >  a.gig_date THEN 1 ELSE 0 END) AS with_later
    FROM gig_with_outcome a
    JOIN gig_with_outcome b
      ON b.period = a.period AND b.gig_date = a.gig_date AND b.venue = a.venue
     AND b.team_key <> a.team_key
    WHERE b.first_outcome_date IS NOT NULL
    GROUP BY a.period, a.team_key
),
candidate AS (                                       -- 기간 안 출연 팀 (기간 시작 전에 이미 정답 받은 팀 제외)
    SELECT gw.period, gw.team_key,
           MIN(gw.gig_date)            AS first_gig,
           MIN(gw.first_outcome_date)  AS own_outcome_date
    FROM gig_with_outcome gw
    JOIN periods p ON p.period = gw.period
    GROUP BY gw.period, gw.team_key, p.gig_from
    HAVING MIN(gw.first_outcome_date) IS NULL OR MIN(gw.first_outcome_date) >= p.gig_from
),
labeled AS (
    SELECT c.period, c.team_key,
           CASE WHEN cb.with_already = 1 THEN '1) 이미 정답 팀과 같이 섬'
                WHEN cb.with_later   = 1 THEN '2) 나중 정답 팀과만 같이 섬'
                ELSE                          '3) 정답 팀과 같이 선 적 없음' END AS peer_type,
           CASE WHEN c.own_outcome_date > c.first_gig
                 AND c.own_outcome_date >= DATE '2025-01-01' THEN 1 ELSE 0 END AS is_hit
    FROM candidate c
    LEFT JOIN cobill cb ON cb.period = c.period AND cb.team_key = c.team_key
)
SELECT period                                       AS 기간,
       peer_type                                    AS 동료_유형,
       COUNT(*)                                     AS 팀수,
       SUM(is_hit)                                  AS 이후_정답_팀수,
       ROUND(100.0 * SUM(is_hit) / COUNT(*), 1)     AS 정답_비율_pct
FROM labeled
GROUP BY period, peer_type
ORDER BY period, peer_type;
```

</details>

결과 6행

| 기간 | 동료_유형 | 팀수 | 이후_정답_팀수 | 정답_비율_pct |
|---|---|---|---|---|
| 2024 공연 | 1) 이미 정답 팀과 같이 섬 | 548 | 26 | 4.7 |
| 2024 공연 | 2) 나중 정답 팀과만 같이 섬 | 94 | 2 | 2.1 |
| 2024 공연 | 3) 정답 팀과 같이 선 적 없음 | 1025 | 8 | 0.8 |
| 2025 상반기 공연 | 1) 이미 정답 팀과 같이 섬 | 282 | 24 | 8.5 |
| 2025 상반기 공연 | 2) 나중 정답 팀과만 같이 섬 | 28 | 0 | 0.0 |
| 2025 상반기 공연 | 3) 정답 팀과 같이 선 적 없음 | 1207 | 11 | 0.9 |

### a08_platform_presence

- 질문: 같은 발매(팀 × 제목)가 몇 개 음원 플랫폼(멜론·벅스·지니·플로)에 동시에 잡혔나? 유통사 상위 10곳은 어디고,
- 각 유통사 발매는 몇 %가 여러 플랫폼에 잡혔나?
- 왜 중요한가: 여러 플랫폼 '신곡' 목록에 동시에 올라온 발매는 유통 힘이 있는(또는 주목받는) 발매다. 유통사별로 보면
- 인디 신인이 주로 어느 유통사를 거치는지, 그 유통사가 노출을 얼마나 넓게 주는지 알 수 있다.
- 읽는 법: 구분 '플랫폼 수 분포' = N개 플랫폼에 잡힌 발매 수와 전체 대비 비율. 구분 '유통사 상위10' = 그 유통사가 적힌 발매 수와
- 그중 2개 이상 플랫폼에 잡힌 비율. 발매 키 = (artist_key, title_key).
- 데이터 주의: 2026-11-23~26 며칠치 신곡 목록뿐이라 표본이 작다(약 100개 발매). 포크라노스는 제목 키가 없어 제외.
- 유통사 이름은 플랫폼마다 표기가 달라(예: Dreamus/드림어스) 같은 회사가 따로 셀 수 있다.

<details><summary>쿼리 보기</summary>

```sql
WITH release_rows AS (
    SELECT artist_key, title_key, source,
           NULLIF(TRIM(distributor_text), '') AS distributor
    FROM raw.raw_kr_release
    WHERE title_key IS NOT NULL AND title_key <> ''
      AND artist_key IS NOT NULL AND artist_key <> ''
),
release_platforms AS (                               -- 발매별 플랫폼 수
    SELECT artist_key, title_key, COUNT(DISTINCT source) AS platform_cnt
    FROM release_rows
    GROUP BY artist_key, title_key
),
platform_dist AS (
    SELECT '1) 플랫폼 수 분포'                             AS 구분,
           CAST(platform_cnt AS varchar(10)) || '개 플랫폼' AS 항목,
           COUNT(*)                                         AS 발매_수,
           ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS 비율_pct,
           platform_cnt                                     AS sort_key
    FROM release_platforms
    GROUP BY platform_cnt
),
distributor_release AS (                             -- 유통사 × 발매 (한 발매가 여러 유통사 표기를 가질 수 있음)
    SELECT DISTINCT r.distributor, r.artist_key, r.title_key, rp.platform_cnt
    FROM release_rows r
    JOIN release_platforms rp
      ON rp.artist_key = r.artist_key AND rp.title_key = r.title_key
    WHERE r.distributor IS NOT NULL
),
distributor_rank AS (
    SELECT distributor,
           COUNT(*)                                                   AS release_cnt,
           SUM(CASE WHEN platform_cnt >= 2 THEN 1 ELSE 0 END)         AS multi_cnt,
           ROW_NUMBER() OVER (ORDER BY COUNT(*) DESC, distributor)    AS rn
    FROM distributor_release
    GROUP BY distributor
),
distributor_top AS (
    SELECT '2) 유통사 상위10'                                         AS 구분,
           distributor                                                AS 항목,
           release_cnt                                                AS 발매_수,
           ROUND(100.0 * multi_cnt / release_cnt, 1)                  AS 비율_pct,   -- 다중 플랫폼 비율
           rn                                                         AS sort_key
    FROM distributor_rank
    WHERE rn <= 10
)
SELECT 구분, 항목, 발매_수, 비율_pct
FROM (
    SELECT * FROM platform_dist
    UNION ALL
    SELECT * FROM distributor_top
) x
ORDER BY 구분, sort_key;
```

</details>

결과 14행

| 구분 | 항목 | 발매_수 | 비율_pct |
|---|---|---|---|
| 1) 플랫폼 수 분포 | 1개 플랫폼 | 43910 | 94.2 |
| 1) 플랫폼 수 분포 | 2개 플랫폼 | 2475 | 5.3 |
| 1) 플랫폼 수 분포 | 3개 플랫폼 | 162 | 0.3 |
| 1) 플랫폼 수 분포 | 4개 플랫폼 | 78 | 0.2 |
| 2) 유통사 상위10 | 뮤즈플랫폼 | 1886 | 5.0 |
| 2) 유통사 상위10 | 주식회사 뮤즈플랫폼 | 203 | 34.5 |
| 2) 유통사 상위10 | 미러볼뮤직 | 125 | 24.0 |
| 2) 유통사 상위10 | 사운드리퍼블리카 | 69 | 63.8 |
| 2) 유통사 상위10 | 카카오엔터테인먼트 | 65 | 12.3 |
| 2) 유통사 상위10 | 지니뮤직, STONE MUSIC | 63 | 47.6 |
| 2) 유통사 상위10 | 캔디드뮤직 | 60 | 73.3 |
| 2) 유통사 상위10 | (주)지니뮤직 | 60 | 86.7 |
| 2) 유통사 상위10 | YG PLUS | 58 | 27.6 |
| 2) 유통사 상위10 | 마운드미디어 | 47 | 97.9 |

### a09_score_v0_backtest

- 질문: 손으로 정한 점수 v0로 '그때 기준' 상위 K팀을 뽑았다면, 그중 몇 팀이 나중에 실제로 정답(신인상·주요 신인 프로그램)을 받았나? 무작위·단순 기준보다 나은가?
- 왜 중요한가: 점수가 쓸모 있으려면 '미래를 모르는 상태'에서 뽑은 상위 목록이 무작위보다 정답을 많이 담아야 한다(백테스트).
- 읽는 법: 기준일(cutoff) 전 3년 신호만으로 점수를 매기고, 기준일 뒤 정답으로 채점한다. 적중률 = 상위 K팀 중 정답 팀 비율,
- 배수 = 적중률 ÷ 기준율(후보 전체의 정답 비율 = 무작위로 K팀 뽑았을 때 기대값). 배수가 1보다 크면 무작위보다 낫다.
- 비교 방법: '점수 v0' / '공연 수만' / '갈래 수만' / '무작위'(기준율 × K).
- 점수 v0 (가중치는 데이터에 맞춰 조정하지 않은 손 규칙 — 과적합 방지, PROJECT.md 점수 규칙 후보 그대로):
- 2 × (갈래 수 − 1) + 선정 최고 단계(STAGE_RANK 0~4) + 1 × 선정 팀과 같은 무대 + 0.5 × DMZ 출연
- + 0.5 × ln(1 + 직전 1년 공연 수) + 1 × min(큐레이션 매체 수, 3)
- 데이터 주의: 정답이 모두 2025년 이후라 '중간 정답 보유'·'이미 정답 팀과 같은 무대' 신호는 기준일 전에 생길 수 없어
- '선정(selected 이상) 팀과 같은 무대'로 대신했다. 발매 갈래는 2026-11 이후만 있어 백테스트에 안 쓴다.
- 신인 대용: 멜론 프로필이 대부분 없어서 '우리 데이터에 처음 나온 지 3년 이내' 팀만 후보로 둔다(없으면 이센스·9와숫자들 같은
- 기성 팀이 DMZ·큐레이션 덕에 상위를 차지함). DMZ 출연은 선정 단계에서 빼고 0.5 가점으로만 센다.
- 유명 팀 제외는 지금의 멜론 프로필 기준이라 약간의 미래 정보가 섞인다(프로필 없는 팀은 그대로 둔다).
- 팀 묶기: core 뷰의 team_key (아티스트 연결표 ref.artist_xref, 없으면 괄호 별칭). 유명 팀 판정도 team_key로 찾는다
- (영문 키로 저장된 프로필 — 예: xdinaryheroes — 도 한글 팀 이름에 붙도록).
- 기준일 뒤 관찰 기간이 2026-11까지로 짧아(17~23개월) 나중에 정답을 받을 팀이 '틀림'으로 세어질 수 있다.

<details><summary>쿼리 보기</summary>

```sql
WITH params AS (
    SELECT DATE '2025-01-01' AS cutoff UNION ALL
    SELECT DATE '2025-07-01'
),
sig AS (                                              -- 기준일 전 3년 신호, 팀 키 통일
    SELECT p.cutoff, s.team_key,                     -- 팀 대표 키 (core 뷰: 연결표 → 괄호 별칭)
           s.branch, s.program, s.stage_rank, s.signal_date, s.venue AS detail   -- 공연장은 대표 이름 (ref.venue_xref)
    FROM core.v_signal s
    JOIN params p ON s.signal_date <  p.cutoff
                 AND s.signal_date >= p.cutoff - INTERVAL '3 years'
    WHERE s.artist_key IS NOT NULL AND s.artist_key <> ''
),
outcome AS (                                          -- 센 정답, 팀 키 통일
    SELECT o.team_key, MIN(o.announced_start) AS first_outcome
    FROM core.v_outcome o
    WHERE o.counted
    GROUP BY 1
),
selected_team AS (                                    -- 선정(selected 이상)된 팀과 그 날짜
    SELECT cutoff, team_key, MIN(signal_date) AS selected_on
    FROM sig WHERE branch = '선정·지원' AND stage_rank >= 3
    GROUP BY 1, 2
),
gig AS (
    SELECT DISTINCT cutoff, team_key, signal_date AS gig_date, detail AS venue
    FROM sig WHERE branch = '공연' AND COALESCE(detail, '') NOT IN ('', '공연장 미정')
),
peer AS (                                             -- 공연 당시 이미 선정된 다른 팀과 같은 날·같은 공연장에 섬
    SELECT DISTINCT a.cutoff, a.team_key
    FROM gig a
    JOIN gig b ON b.cutoff = a.cutoff AND b.gig_date = a.gig_date AND b.venue = a.venue AND b.team_key <> a.team_key
    JOIN selected_team st ON st.cutoff = b.cutoff AND st.team_key = b.team_key AND st.selected_on <= a.gig_date
),
feat AS (
    SELECT s.cutoff, s.team_key,
           COUNT(DISTINCT s.branch)                                                        AS n_branch,
           COALESCE(MAX(CASE WHEN s.program <> 'dmz_lineup' THEN s.stage_rank END), 0)     AS best_stage,   -- DMZ는 아래 가점으로만
           MAX(CASE WHEN s.program = 'dmz_lineup' THEN 1 ELSE 0 END)                       AS dmz,
           COUNT(DISTINCT CASE WHEN s.branch = '공연' AND s.signal_date >= s.cutoff - INTERVAL '1 year'
                               THEN s.signal_date END)                                     AS gigs_1y,
           COUNT(DISTINCT CASE WHEN s.branch = '큐레이션' THEN s.program END)               AS outlets
    FROM sig s
    GROUP BY s.cutoff, s.team_key
),
first_seen AS (                                       -- 우리 데이터 전체에서 팀이 처음 나온 날 (상상마당 공연은 2010~)
    SELECT s.team_key, MIN(s.signal_date) AS first_seen
    FROM core.v_signal s
    WHERE s.artist_key IS NOT NULL AND s.artist_key <> ''
    GROUP BY 1
),
pool AS (                                             -- 후보: 기준일 전에 정답 없음, 유명 팀 아님, 처음 나온 지 3년 이내(신인 대용)
    SELECT f.*,
           CASE WHEN pe.team_key IS NOT NULL THEN 1 ELSE 0 END AS peer_selected,
           CASE WHEN o.first_outcome >= f.cutoff THEN 1 ELSE 0 END AS is_hit
    FROM feat f
    LEFT JOIN peer pe ON pe.cutoff = f.cutoff AND pe.team_key = f.team_key
    LEFT JOIN outcome o ON o.team_key = f.team_key
    JOIN first_seen fs ON fs.team_key = f.team_key
    WHERE fs.first_seen >= f.cutoff - INTERVAL '3 years'
      AND (o.first_outcome IS NULL OR o.first_outcome >= f.cutoff)
      AND NOT EXISTS (SELECT 1 FROM core.v_artist_status st             -- 유명 팀 제외 (팀 대표 키로, 프로필 중 하나라도 유명이면)
                      WHERE st.team_key = f.team_key AND st.status = 'famous')
),
scored AS (
    SELECT p.*,
           2 * (n_branch - 1) + best_stage + peer_selected + 0.5 * dmz
           + 0.5 * LN(1 + gigs_1y) + LEAST(outlets, 3)                                     AS score_v0
    FROM pool p
),
ranked AS (                                           -- 동점은 팀 키 해시로 고정(매번 같은 결과)
    SELECT cutoff, is_hit,
           ROW_NUMBER() OVER (PARTITION BY cutoff ORDER BY score_v0 DESC, MD5(team_key)) AS r_score,
           ROW_NUMBER() OVER (PARTITION BY cutoff ORDER BY gigs_1y  DESC, MD5(team_key)) AS r_gigs,
           ROW_NUMBER() OVER (PARTITION BY cutoff ORDER BY n_branch DESC, MD5(team_key)) AS r_branch
    FROM scored
),
base AS (
    SELECT cutoff, COUNT(*) AS pool_n, SUM(is_hit) AS pool_hits, 1.0 * SUM(is_hit) / COUNT(*) AS base_rate
    FROM scored GROUP BY cutoff
),
ks AS (SELECT 20 AS k UNION ALL SELECT 50 UNION ALL SELECT 100 UNION ALL SELECT 200),
result AS (
    SELECT r.cutoff, ks.k, '점수 v0' AS method, SUM(CASE WHEN r.r_score  <= ks.k THEN r.is_hit ELSE 0 END) AS hits
    FROM ranked r CROSS JOIN ks GROUP BY 1, 2
    UNION ALL
    SELECT r.cutoff, ks.k, '공연 수만', SUM(CASE WHEN r.r_gigs   <= ks.k THEN r.is_hit ELSE 0 END)
    FROM ranked r CROSS JOIN ks GROUP BY 1, 2
    UNION ALL
    SELECT r.cutoff, ks.k, '갈래 수만', SUM(CASE WHEN r.r_branch <= ks.k THEN r.is_hit ELSE 0 END)
    FROM ranked r CROSS JOIN ks GROUP BY 1, 2
)
SELECT res.cutoff                                         AS 기준일,
       b.pool_n                                           AS 후보_팀수,
       b.pool_hits                                        AS 이후_정답_팀수,
       res.k                                              AS 상위_k,
       res.method                                         AS 방법,
       res.hits                                           AS 맞힌_팀수,
       ROUND(100.0 * res.hits / res.k, 1)                 AS 적중률_pct,
       ROUND(b.base_rate * res.k, 1)                      AS 무작위_기대_팀수,
       ROUND(res.hits / NULLIF(b.base_rate * res.k, 0), 1) AS 무작위_대비_배수
FROM result res
JOIN base b ON b.cutoff = res.cutoff
ORDER BY res.cutoff, res.k, res.method;
```

</details>

결과 24행

| 기준일 | 후보_팀수 | 이후_정답_팀수 | 상위_k | 방법 | 맞힌_팀수 | 적중률_pct | 무작위_기대_팀수 | 무작위_대비_배수 |
|---|---|---|---|---|---|---|---|---|
| 2025-01-01 | 12392 | 53 | 20 | 갈래 수만 | 1 | 5.0 | 0.1 | 11.7 |
| 2025-01-01 | 12392 | 53 | 20 | 공연 수만 | 2 | 10.0 | 0.1 | 23.4 |
| 2025-01-01 | 12392 | 53 | 20 | 점수 v0 | 4 | 20.0 | 0.1 | 46.8 |
| 2025-01-01 | 12392 | 53 | 50 | 갈래 수만 | 3 | 6.0 | 0.2 | 14.0 |
| 2025-01-01 | 12392 | 53 | 50 | 공연 수만 | 4 | 8.0 | 0.2 | 18.7 |
| 2025-01-01 | 12392 | 53 | 50 | 점수 v0 | 6 | 12.0 | 0.2 | 28.1 |
| 2025-01-01 | 12392 | 53 | 100 | 갈래 수만 | 4 | 4.0 | 0.4 | 9.4 |
| 2025-01-01 | 12392 | 53 | 100 | 공연 수만 | 8 | 8.0 | 0.4 | 18.7 |
| 2025-01-01 | 12392 | 53 | 100 | 점수 v0 | 9 | 9.0 | 0.4 | 21.0 |
| 2025-01-01 | 12392 | 53 | 200 | 갈래 수만 | 10 | 5.0 | 0.9 | 11.7 |
| 2025-01-01 | 12392 | 53 | 200 | 공연 수만 | 13 | 6.5 | 0.9 | 15.2 |
| 2025-01-01 | 12392 | 53 | 200 | 점수 v0 | 14 | 7.0 | 0.9 | 16.4 |
| 2025-07-01 | 13404 | 37 | 20 | 갈래 수만 | 1 | 5.0 | 0.1 | 18.1 |
| 2025-07-01 | 13404 | 37 | 20 | 공연 수만 | 3 | 15.0 | 0.1 | 54.3 |
| 2025-07-01 | 13404 | 37 | 20 | 점수 v0 | 2 | 10.0 | 0.1 | 36.2 |

_24행 중 15행만 표시_

## 데이터 검증 SQL

아티스트 매칭·메타데이터 검수: 수집 데이터의 문제 행 찾기

### c01_release_date_mismatch

- 무엇을 찾나: 같은 앨범(artist_key + title_key)이 2개 이상 플랫폼에 올라왔는데 발매일(released_at)이 서로 다른 경우.
- 왜 문제인가: 플랫폼마다 발매일을 다르게 적으면 "언제 처음 나왔나"가 흔들려 신호 시점·첫 발매 계산이 틀어진다.
- 결과를 보고 할 일: 날짜 차이가 큰 줄부터 원본 페이지를 확인하고, 앨범 발매일은 가장 이른 날(또는 신뢰 플랫폼)로 정한다.

<details><summary>쿼리 보기</summary>

```sql
WITH per_platform AS (
    SELECT artist_key, title_key, source,
           min(released_at) AS released_at,
           min(artist_text) AS artist_text,
           min(title)       AS title
    FROM raw.raw_kr_release
    WHERE artist_key IS NOT NULL AND title_key IS NOT NULL AND title_key <> ''
    GROUP BY artist_key, title_key, source
),
albums AS (
    SELECT artist_key, title_key,
           count(DISTINCT source)      AS platform_count,
           count(DISTINCT released_at) AS date_count,
           min(released_start)         AS earliest,
           max(released_start)         AS latest
    FROM raw.raw_kr_release
    WHERE artist_key IS NOT NULL AND title_key IS NOT NULL AND title_key <> ''
    GROUP BY artist_key, title_key
    HAVING count(DISTINCT source) >= 2 AND count(DISTINCT released_at) >= 2
)
SELECT a.artist_key, p.artist_text, p.title,
       a.platform_count, a.date_count,
       (a.latest - a.earliest)                                         AS gap_days,
       string_agg(p.source || '=' || p.released_at, ', ' ORDER BY p.released_at, p.source) AS dates_by_platform
FROM albums a
JOIN per_platform p ON p.artist_key = a.artist_key AND p.title_key = a.title_key
GROUP BY a.artist_key, a.title_key, p.artist_text, p.title, a.platform_count, a.date_count, a.latest, a.earliest
ORDER BY gap_days DESC NULLS LAST, a.artist_key;
```

</details>

결과 28행

| artist_key | artist_text | title | platform_count | date_count | gap_days | dates_by_platform |
|---|---|---|---|---|---|---|
| 예위 | 예위 (yewee) | 위요 | 2 | 2 | 7309 | poclanos=2006, bugs=2026-01-05 |
| 공공카펫 | 공공카펫 | 공공카펫 | 2 | 3 | 1504 | poclanos=2021-03-14 |
| 공공카펫 | 공공카펫(OOcarpet) | 공공카펫 Ⅱ | 2 | 3 | 1504 | bugs=2024-08-24 |
| chan | CHAN | Smile! | 2 | 2 | 908 | bugs=2024-06-05 |
| chan | Chan (찬) | SMILE (feat. SHIRT) | 2 | 2 | 908 | melon=2026-11-30 |
| 이즈미차일드 | 이즈미차일드 | ismechild | 2 | 2 | 787 | bugs=2024-10-13, melon=2026-12-09 |
| 손지연 | 손지연 | synch breath | 3 | 7 | 544 | bugs=2025-06-01, flo=2026-11-27, melon=2026-11-27 |
| 잠 | 잠 (zzzaam) | 빛나 | 2 | 2 | 384 | bugs=2023-08-14, poclanos=2023-08-14 |
| 스킵잭 | 스킵잭 (SKIPJACK) | Amphetamine | 2 | 2 | 366 | poclanos=2024-01-24, bugs=2025-01-24 |
| 정비 | 정비 | 일기장 | 2 | 2 | 366 | poclanos=2024-02-10, bugs=2025-02-10 |
| tuesdaybeachclub | Tuesday Beach Club | Tuesday Beach Club | 2 | 2 | 238 | poclanos=2022-03-22, bugs=2022-11-15 |
| 사비나앤드론즈 | 사비나앤드론즈(Savina & Drones) | Lasha | 2 | 2 | 163 | bugs=2024-03-30 |
| 사비나앤드론즈 | 사비나앤드론즈 (Savina & Drones) | Lasha | 2 | 2 | 163 | poclanos=2024-03-30 |
| leem | Leem | 한국에서 | 2 | 2 | 116 | poclanos=2025-09-01, bugs=2025-12-26 |
| oddeen | oddeen | Damso | 2 | 2 | 95 | bugs=2026-02-02, poclanos=2026-02-02 |

_28행 중 15행만 표시_

### c02_name_variants

- 무엇을 찾나: 같은 artist_key인데 원문 표기(artist_text)가 2가지 이상으로 적힌 팀 (모든 raw 표 통틀어).
- 왜 문제인가: 표기가 여러 개면 매칭 규칙(괄호·공백·대소문자 제거)에 의존하게 되고, 규칙이 바뀌면 같은 팀이 둘로 갈라진다.
- 결과를 보고 할 일: 표기 수가 많은 팀부터 대표 표기를 정해 별칭 사전(ref)에 등록하고, 다른 팀이 섞였는지 눈으로 확인한다.

<details><summary>쿼리 보기</summary>

```sql
WITH all_names AS (
    SELECT 'release' AS tbl, artist_key, artist_text FROM raw.raw_kr_release
    UNION ALL SELECT 'gig',       artist_key, artist_text FROM raw.raw_kr_gig
    UNION ALL SELECT 'selection', artist_key, artist_text FROM raw.raw_kr_selection
    UNION ALL SELECT 'press',     artist_key, artist_text FROM raw.raw_press
    UNION ALL SELECT 'outcome',   artist_key, artist_text FROM raw.raw_outcome
    UNION ALL SELECT 'profile',   artist_key, artist_text FROM raw.raw_artist_profile
),
spelling AS (
    SELECT artist_key, artist_text,
           count(*) AS rows_n,
           string_agg(DISTINCT tbl, '/') AS tables
    FROM all_names
    WHERE artist_key IS NOT NULL AND artist_key <> '' AND artist_text IS NOT NULL
    GROUP BY artist_key, artist_text
),
ranked AS (
    SELECT artist_key,
           count(*)    AS variant_count,
           sum(rows_n) AS total_rows,
           string_agg(artist_text || ' [' || rows_n || ', ' || tables || ']', ' | ' ORDER BY rows_n DESC, artist_text) AS spellings
    FROM spelling
    GROUP BY artist_key
    HAVING count(*) >= 2
)
SELECT artist_key, variant_count, total_rows, spellings
FROM ranked
ORDER BY variant_count DESC, total_rows DESC, artist_key
LIMIT 30;
```

</details>

결과 30행

| artist_key | variant_count | total_rows | spellings |
|---|---|---|---|
| 오아 | 7 | 124 | 오아! [76, gig/selection] \| 오아 [21, gig/press] \| 오아! (OAH!) [18, profile/release/selection] \| 오아(OHAH) [4, release] \| 오아 (OHAH) [2, profile/selection] \| 오;아(o;a) [2, release] \| 오;아 [1, gig] |
| 사비나앤드론즈 | 7 | 24 | 사비나앤드론즈 [12, gig/press/profile] \| 사비나앤드론즈 (최민영) [5, profile] \| 사비나앤드론즈 (Savina & Drones) [3, press/release] \| 사비나 앤 드론즈 [1, outcome] \| 사비나 앤 드론즈 (Savina & Drones) [1, press] \| 사비나앤드론즈 (Savina and Drones) [1, outcome] \| 사비나앤드론즈(Savina & Drones) [1, release] |
| one | 7 | 11 | one(원) [5, profile/release] \| O:ne (오네) [1, release] \| O:ne(오네) [1, selection] \| one [1, gig] \| ONE [1, gig] \| one (원) [1, release] \| ONE (정제원) [1, profile] |
| 김태균 | 7 | 9 | 김태균 [2, gig/profile] \| 김태균 (TAKEWON) [2, press] \| 김태균 (Takeone) [1, press] \| 김태균(테이크원) [1, press] \| 김태균(Taegyun Kim) [1, release] \| 김태균(TAKEONE) [1, press] \| 김태균(TAKEWON) [1, press] |
| 피치트럭하이재커스 | 6 | 45 | 피치트럭하이재커스 [38, gig/outcome/press/selection] \| 피치트럭하이재커스 (Peach Truck Hijackers) [3, press] \| 피치트럭 하이재커스 [1, gig] \| 피치 트럭 하이재커스 [1, gig] \| 피치 트럭 하이재커스(Peach Truck Hijackers) [1, outcome] \| 피치트럭 하이재커스(Peach Truck Hijackers) [1, outcome] |
| 이소 | 6 | 27 | 이소 [14, gig/press] \| 이소 (iiso) [4, press/profile/release] \| 이소(e_so) [4, release] \| 이소 (e_so) [3, press] \| 이소 (E.SO) [1, release] \| 이소 (IISO) [1, release] |
| cantbeblue | 6 | 27 | can't be blue [10, gig/outcome/profile/selection] \| can’t be blue [9, press/profile/release] \| CAN'T BE BLUE [5, gig] \| Can't be blue [1, gig] \| can‘t be blue [1, gig] \| CAN’T BE BLUE [1, gig] |
| dante | 6 | 20 | Dante [11, release/selection] \| DaNTe'(단테) [4, release] \| DANTE [2, gig] \| DANTE (김승준) [1, release] \| DaNTe' [1, profile] \| DaNTe' (단테) [1, profile] |
| 달리 | 6 | 18 | 달리 [7, gig/selection] \| 달리 (Dar;ly) [4, release] \| 달리(Darley) [3, release] \| 달리 (DALIE) [2, release] \| 달리 (DALI) [1, profile] \| 달리 (Darley) [1, press] |
| 바이바이배드맨 | 6 | 16 | 바이 바이 배드맨 [6, gig/press] \| 바이바이배드맨 [4, gig] \| 바이 바이 배드맨(Bye Bye Badman) [2, release] \| 바이바이배드맨 (Bye Bye Badman) [2, outcome/press] \| 바이 바이 배드맨 (Bye Bye Badman) [1, press] \| 바이바이 배드맨(Bye Bye Badman) [1, selection] |
| 코드쿤스트 | 6 | 15 | 코드 쿤스트 [3, press] \| 코드 쿤스트 (Code Kunst) [3, press] \| 코드 쿤스트 (CODE KUNST) [3, press/profile/release] \| 코드쿤스트 [2, press] \| 코드 쿤스트(Code Kunst) [2, press] \| 코드쿤스트 (Code Kunst) [2, press] |
| 요셉 | 6 | 14 | 요셉(앤드오어) [5, gig] \| 요셉 (Yoseph) [3, release] \| 요셉 [2, gig] \| 요셉 (YOSEB) [2, profile/release] \| 요셉 (KORE) [1, release] \| 요셉(Yoseph) [1, release] |
| 미지 | 6 | 12 | 미지 [5, gig/profile] \| 미지 (Miji) [3, release] \| 미지 (mezee) [1, release] \| 미지 (Mijii) [1, release] \| 미지 (MIJII) [1, selection] \| 미지 (Mizy) [1, release] |
| 플리키뱅 | 6 | 10 | 플리키뱅 [5, press] \| 플리키 뱅 [1, press] \| 플리키 뱅 (Fleeky Bang) [1, press] \| 플리키 뱅(Fleeky Bang) [1, press] \| 플리키뱅 (Fleeky Bang) [1, press] \| 플리키뱅(Fleeky Bang) [1, outcome] |
| 갓오브유니버스 | 5 | 111 | 갓오브유니버스 [72, gig] \| 갓 오브 유니버스 [31, gig] \| 갓 오브 유니버스(God Of Universe) [6, release] \| 갓 오브 유니버스 (God Of Universe) [1, profile] \| 갓 오브 유니버스(God of universe) [1, selection] |

_30행 중 15행만 표시_

### c03_daily_volume_drop

- 무엇을 찾나: 표·소스·수집일(collected_at 날짜)별 행 수를 세고, 직전 수집일보다 50% 넘게 줄어든 날을 표시한다.
- 왜 문제인가: 사이트 구조가 바뀌거나 차단되면 수집기는 오류 없이 "적게" 가져온다. 행 수 급감이 가장 빠른 고장 신호다.
- 결과를 보고 할 일: is_drop = true 인 줄의 수집기를 바로 다시 돌려 보고, 원본 페이지와 파서를 점검한다. (첫 수집일은 비교 대상 없음)

<details><summary>쿼리 보기</summary>

```sql
WITH all_rows AS (
    SELECT 'raw_kr_release' AS tbl, source, collected_at FROM raw.raw_kr_release
    UNION ALL SELECT 'raw_kr_gig',         source, collected_at FROM raw.raw_kr_gig
    UNION ALL SELECT 'raw_kr_selection',   source, collected_at FROM raw.raw_kr_selection
    UNION ALL SELECT 'raw_press',          source, collected_at FROM raw.raw_press
    UNION ALL SELECT 'raw_outcome',        source, collected_at FROM raw.raw_outcome
    UNION ALL SELECT 'raw_artist_profile', source, collected_at FROM raw.raw_artist_profile
),
daily AS (
    SELECT tbl, source, CAST(collected_at AS date) AS collected_date, count(*) AS rows_n
    FROM all_rows
    GROUP BY tbl, source, CAST(collected_at AS date)
),
with_prev AS (
    SELECT d.*,
           lag(rows_n)         OVER (PARTITION BY tbl, source ORDER BY collected_date) AS prev_rows,
           lag(collected_date) OVER (PARTITION BY tbl, source ORDER BY collected_date) AS prev_date
    FROM daily d
)
SELECT tbl, source, collected_date, rows_n, prev_date, prev_rows,
       CASE WHEN prev_rows IS NULL THEN NULL
            ELSE round(100.0 * (rows_n - prev_rows) / prev_rows, 1) END AS change_pct,
       COALESCE(rows_n < prev_rows * 0.5, false)                         AS is_drop
FROM with_prev
ORDER BY is_drop DESC, tbl, source, collected_date DESC;
```

</details>

결과 419행

| tbl | source | collected_date | rows_n | prev_date | prev_rows | change_pct | is_drop |
|---|---|---|---|---|---|---|---|
| raw_artist_profile | instagram | 2027-01-01 | 9 | 2026-12-29 | 82 | -89.0 | t |
| raw_artist_profile | instagram | 2026-12-29 | 82 | 2026-12-28 | 381 | -78.5 | t |
| raw_artist_profile | instagram | 2026-12-23 | 84 | 2026-12-22 | 181 | -53.6 | t |
| raw_artist_profile | instagram | 2026-12-20 | 82 | 2026-12-19 | 174 | -52.9 | t |
| raw_artist_profile | instagram | 2026-12-08 | 90 | 2026-12-07 | 182 | -50.5 | t |
| raw_artist_profile | instagram | 2026-11-27 | 19 | 2026-11-26 | 107 | -82.2 | t |
| raw_artist_profile | melon | 2027-01-01 | 39 | 2026-12-29 | 277 | -85.9 | t |
| raw_artist_profile | melon | 2026-12-23 | 88 | 2026-12-22 | 498 | -82.3 | t |
| raw_artist_profile | melon | 2026-12-17 | 52 | 2026-12-15 | 554 | -90.6 | t |
| raw_artist_profile | melon | 2026-12-13 | 70 | 2026-12-11 | 205 | -65.9 | t |
| raw_artist_profile | melon | 2026-12-07 | 161 | 2026-12-06 | 654 | -75.4 | t |
| raw_artist_profile | melon | 2026-12-02 | 130 | 2026-12-01 | 682 | -80.9 | t |
| raw_artist_profile | melon | 2026-11-30 | 939 | 2026-11-29 | 4975 | -81.1 | t |
| raw_artist_profile | spotify | 2027-01-02 | 2 | 2027-01-01 | 31 | -93.5 | t |
| raw_artist_profile | spotify | 2026-12-15 | 38 | 2026-12-13 | 83 | -54.2 | t |

_419행 중 15행만 표시_

### c04_missing_fields

- 무엇을 찾나: 핵심 칸이 비었거나 덜 정확한 비율 — 공연(장소·시각), 발매(유통사·레이블·장르), 선정(연도만 아는 날짜), 정답(연·월만 아는 날짜).
- 왜 문제인가: 빈 칸이 많은 소스는 장소·장르 분석에서 빠지고, 날짜가 거칠면 "신호가 정답보다 먼저였나" 판정이 흐려진다.
- 결과를 보고 할 일: 비율이 높은 소스부터 수집기에서 해당 칸을 더 가져올 수 있는지 보고, 안 되면 다른 소스로 보충한다.

<details><summary>쿼리 보기</summary>

```sql
WITH checks AS (
    SELECT 'raw_kr_gig' AS tbl, source, 'venue_text 없음' AS check_name,
           count(*) AS total_rows,
           sum(CASE WHEN COALESCE(trim(venue_text), '') = '' THEN 1 ELSE 0 END) AS problem_rows
    FROM raw.raw_kr_gig GROUP BY source
    UNION ALL
    SELECT 'raw_kr_gig', source, 'gig_time 없음', count(*),
           sum(CASE WHEN COALESCE(trim(gig_time), '') = '' THEN 1 ELSE 0 END)
    FROM raw.raw_kr_gig GROUP BY source
    UNION ALL
    SELECT 'raw_kr_release', source, 'distributor_text 없음', count(*),
           sum(CASE WHEN COALESCE(trim(distributor_text), '') = '' THEN 1 ELSE 0 END)
    FROM raw.raw_kr_release GROUP BY source
    UNION ALL
    SELECT 'raw_kr_release', source, 'label_text 없음', count(*),
           sum(CASE WHEN COALESCE(trim(label_text), '') = '' THEN 1 ELSE 0 END)
    FROM raw.raw_kr_release GROUP BY source
    UNION ALL
    SELECT 'raw_kr_release', source, 'genre 없음', count(*),
           sum(CASE WHEN COALESCE(trim(genre), '') = '' THEN 1 ELSE 0 END)
    FROM raw.raw_kr_release GROUP BY source
    UNION ALL
    SELECT 'raw_kr_selection', source, 'announced_at 연도만(YYYY)', count(*),
           sum(CASE WHEN length(trim(announced_at)) = 4 THEN 1 ELSE 0 END)
    FROM raw.raw_kr_selection GROUP BY source
    UNION ALL
    SELECT 'raw_kr_selection', source, 'announced_at 비어 있음', count(*),
           sum(CASE WHEN COALESCE(trim(announced_at), '') = '' THEN 1 ELSE 0 END)
    FROM raw.raw_kr_selection GROUP BY source
    UNION ALL
    SELECT 'raw_outcome', program, 'announced_at 연·월만(YYYY 또는 YYYY-MM)', count(*),
           sum(CASE WHEN length(trim(announced_at)) IN (4, 7) THEN 1 ELSE 0 END)
    FROM raw.raw_outcome GROUP BY program
)
SELECT tbl, source AS source_or_program, check_name, total_rows, problem_rows,
       round(100.0 * problem_rows / NULLIF(total_rows, 0), 1) AS problem_pct
FROM checks
ORDER BY tbl, check_name, problem_pct DESC, source;
```

</details>

결과 63행

| tbl | source_or_program | check_name | total_rows | problem_rows | problem_pct |
|---|---|---|---|---|---|
| raw_kr_gig | festival | gig_time 없음 | 1667 | 1667 | 100.0 |
| raw_kr_gig | regional | gig_time 없음 | 723 | 721 | 99.7 |
| raw_kr_gig | sangsangmadang | gig_time 없음 | 850 | 205 | 24.1 |
| raw_kr_gig | kopis | gig_time 없음 | 9229 | 1772 | 19.2 |
| raw_kr_gig | indistreet | gig_time 없음 | 39428 | 848 | 2.2 |
| raw_kr_gig | indiego | gig_time 없음 | 12092 | 159 | 1.3 |
| raw_kr_gig | indistreet | venue_text 없음 | 39428 | 933 | 2.4 |
| raw_kr_gig | festival | venue_text 없음 | 1667 | 0 | 0.0 |
| raw_kr_gig | indiego | venue_text 없음 | 12092 | 0 | 0.0 |
| raw_kr_gig | kopis | venue_text 없음 | 9229 | 0 | 0.0 |
| raw_kr_gig | regional | venue_text 없음 | 723 | 0 | 0.0 |
| raw_kr_gig | sangsangmadang | venue_text 없음 | 850 | 0 | 0.0 |
| raw_kr_release | poclanos | distributor_text 없음 | 6775 | 6775 | 100.0 |
| raw_kr_release | bugs | distributor_text 없음 | 40027 | 39228 | 98.0 |
| raw_kr_release | flo | distributor_text 없음 | 341 | 0 | 0.0 |

_63행 중 15행만 표시_

### c05_namesake_risk

- 무엇을 찾나: 동명 팀 의심 — (A) 같은 플랫폼 안에서 한 artist_key가 아티스트 번호 2개 이상에 연결,
- (C) 플랫폼끼리 첫 발매(데뷔) 연도가 3년 이상 차이(멜론 vs 스포티파이), (B) 2010년 이전 선정 기록과 2024년 이후 공연이 같은 키에 함께 있음.
- (이전 판은 멜론 번호·스포티파이 번호·인스타 계정을 모두 '멜론 ID'로 세어, 플랫폼마다 번호가 다른 같은 팀을 잘못 잡았음)
- 왜 문제인가: 이름만으로 팀을 잇기 때문에, 다른 두 팀이 한 팀으로 합쳐지면 연차·첫 발매·적중 계산이 모두 틀어진다.
- 결과를 보고 할 일: 번호·활동 연도·장르를 비교해 다른 팀이면 별도 키(예: 이름+번호)로 나누는 수동 매핑을 만든다.

<details><summary>쿼리 보기</summary>

```sql
WITH multi_profile AS (                         -- (A) 같은 플랫폼 안 여러 번호
    SELECT artist_key, source,
           count(DISTINCT artist_source_id) AS id_count,
           string_agg(DISTINCT artist_text || ' (' || source || ' ' || artist_source_id || ', 데뷔 '
                      || COALESCE(debut_date, first_release_date, '?') || ')', ' | ') AS evidence
    FROM raw.raw_artist_profile
    WHERE artist_key IS NOT NULL AND source IN ('melon', 'spotify')
    GROUP BY artist_key, source
    HAVING count(DISTINCT artist_source_id) >= 2
),
debut AS (                                      -- 플랫폼별 가장 이른 데뷔 연도
    SELECT artist_key, source,
           min(left(COALESCE(NULLIF(debut_date, ''), NULLIF(first_release_date, '')), 4))::int AS y
    FROM raw.raw_artist_profile
    WHERE artist_key IS NOT NULL AND source IN ('melon', 'spotify')
      AND COALESCE(NULLIF(debut_date, ''), NULLIF(first_release_date, '')) ~ '^[0-9]{4}'
    GROUP BY artist_key, source
),
debut_gap AS (                                  -- (C) 멜론과 스포티파이의 데뷔 연도 차이
    SELECT m.artist_key, abs(m.y - s.y) AS gap, '멜론 ' || m.y || ' / 스포티파이 ' || s.y AS evidence
    FROM debut m JOIN debut s ON s.artist_key = m.artist_key AND s.source = 'spotify'
    WHERE m.source = 'melon' AND abs(m.y - s.y) >= 3
),
old_selection AS (
    SELECT artist_key, min(announced_start) AS first_sel, min(program) AS program
    FROM raw.raw_kr_selection
    WHERE announced_end < DATE '2010-01-01'
    GROUP BY artist_key
),
recent_gig AS (
    SELECT artist_key, max(gig_date) AS last_gig, count(*) AS recent_gigs
    FROM raw.raw_kr_gig
    WHERE gig_date >= DATE '2024-01-01'
    GROUP BY artist_key
)
SELECT 'A: 같은 플랫폼 번호 여러 개' AS risk_type, artist_key, id_count AS strength, evidence
FROM multi_profile
UNION ALL
SELECT 'C: 플랫폼별 데뷔 3년+ 차이', artist_key, gap, evidence
FROM debut_gap
UNION ALL
SELECT 'B: 2010년 전 선정 + 2024년 후 공연', s.artist_key, g.recent_gigs,
       s.program || ' ' || s.first_sel || ' 선정 / 최근 공연 ' || g.recent_gigs || '회 (마지막 ' || g.last_gig || ')'
FROM old_selection s
JOIN recent_gig g ON g.artist_key = s.artist_key
ORDER BY risk_type, strength DESC, artist_key;
```

</details>

결과 182행

| risk_type | artist_key | strength | evidence |
|---|---|---|---|
| A: 같은 플랫폼 번호 여러 개 | 가호 | 2 | 가호 (Gaho) (melon 13494, 데뷔 2018-05-03) \| 가호 (melon 672747, 데뷔 2012-05-17) |
| A: 같은 플랫폼 번호 여러 개 | 김정현 | 2 | 김정현 (melon 5476555, 데뷔 2026-12-24) \| 김정현 (melon 674870, 데뷔 2012-05-25) |
| A: 같은 플랫폼 번호 여러 개 | 박봉순 | 2 | 박봉순 (melon 3211627, 데뷔 2023-03-17) \| 박봉순 (melon 4347421, 데뷔 2025-06-17) |
| A: 같은 플랫폼 번호 여러 개 | 배진영 | 2 | 배진영 (melon 1865965, 데뷔 2017-08-07) \| 배진영 (melon 2751905, 데뷔 2019-10-28) |
| A: 같은 플랫폼 번호 여러 개 | 성현 | 2 | 성현 (melon 4491308, 데뷔 2025-09-08) \| 성현 (melon 4633954, 데뷔 2025-10-22) |
| A: 같은 플랫폼 번호 여러 개 | 오아 | 2 | 오아 (OHAH) (melon 3135344, 데뷔 2022-10-14) \| 오아! (OAH!) (melon 2890196, 데뷔 2020-09-09) |
| A: 같은 플랫폼 번호 여러 개 | 하은 | 2 | 하은 (HAEUN) (melon 2297933, 데뷔 2018-09-14) \| 하은 (melon 4727218, 데뷔 2026-11-03) |
| A: 같은 플랫폼 번호 여러 개 | 효연 | 2 | 효연 (HYO) (melon 2137110, 데뷔 2018-04-18) \| 효연 (HYOYEON) (melon 435380, 데뷔 2007-08-03) |
| A: 같은 플랫폼 번호 여러 개 | dori | 2 | dori (melon 2960225, 데뷔 2023-03-30) \| DORI (melon 3114242, 데뷔 2022-07-22) |
| A: 같은 플랫폼 번호 여러 개 | eson | 2 | ESON (Eson Nextbigthing) (melon 4191465, 데뷔 2025-04-09) \| ESON (melon 2296282, 데뷔 2019-05-27) |
| A: 같은 플랫폼 번호 여러 개 | one | 2 | ONE (정제원) (melon 830520, 데뷔 2015-01-23) \| one(원) (melon 4935034, 데뷔 2026-05-31) |
| B: 2010년 전 선정 + 2024년 후 공연 | 스윗소로우 | 16 | yoojaeha_finalist 2004-01-01 선정 / 최근 공연 16회 (마지막 2026-12-25) |
| B: 2010년 전 선정 + 2024년 후 공연 | 김태연 | 14 | yoojaeha_finalist 2001-01-01 선정 / 최근 공연 14회 (마지막 2027-01-15) |
| B: 2010년 전 선정 + 2024년 후 공연 | 박경환 | 9 | yoojaeha_finalist 2002-01-01 선정 / 최근 공연 9회 (마지막 2026-11-14) |
| B: 2010년 전 선정 + 2024년 후 공연 | 박세진 | 9 | yoojaeha_finalist 2008-01-01 선정 / 최근 공연 9회 (마지막 2026-10-06) |

_182행 중 15행만 표시_

### c06_multi_person_cells

- 무엇을 찾나: 한 칸(artist_text)에 여러 사람·팀이 들어간 것처럼 보이는 값 (', ' / ' 외 ' / ' x ' / '&' / '/' 포함).
- 왜 문제인가: "A, B" 가 통째로 하나의 팀 키가 되어 A·B 각각의 기록에 잡히지 않는다 (신호 누락).
- 결과를 보고 할 일: 진짜 합동 무대면 행을 팀별로 나누고, "한글 / English" 병기나 이름 자체의 &(예: ~ & the band)는 예외 목록에 넣는다.
- (HTML 엔티티 &apos; &amp; 는 먼저 풀어서 판정한다 — 엔티티 자체는 c08에서 따로 본다)

<details><summary>쿼리 보기</summary>

```sql
WITH all_names AS (
    SELECT 'release' AS tbl, artist_text FROM raw.raw_kr_release
    UNION ALL SELECT 'gig',       artist_text FROM raw.raw_kr_gig
    UNION ALL SELECT 'selection', artist_text FROM raw.raw_kr_selection
    UNION ALL SELECT 'press',     artist_text FROM raw.raw_press
    UNION ALL SELECT 'outcome',   artist_text FROM raw.raw_outcome
    UNION ALL SELECT 'profile',   artist_text FROM raw.raw_artist_profile
),
decoded AS (
    SELECT tbl, artist_text,
           replace(replace(replace(artist_text, '&apos;', ''''), '&#39;', ''''), '&amp;', '&') AS name
    FROM all_names
    WHERE artist_text IS NOT NULL
),
classified AS (
    SELECT tbl, artist_text,
           CASE
             WHEN name LIKE '% 외 %' OR name LIKE '% 외' OR name ~ ' 외 ?[0-9]+명' THEN '외 N명'
             WHEN name LIKE '% x %' OR name LIKE '% X %'                         THEN 'x 협업'
             WHEN name LIKE '%, %'                                                THEN '쉼표 나열'
             WHEN name LIKE '%&%'                                                 THEN '& 연결'
             WHEN name ~ '^[^/]*[가-힣][^/]* / [^가-힣/]+$'
               OR name ~ '^[^가-힣/]+ / [^/]*[가-힣][^/]*$'                       THEN '/ 한영 병기(대개 한 팀)'
             WHEN name LIKE '%/%'                                                 THEN '/ 나열'
           END AS pattern
    FROM decoded
),
flagged AS (
    SELECT tbl, pattern, artist_text, count(*) AS rows_n
    FROM classified
    WHERE pattern IS NOT NULL
    GROUP BY tbl, pattern, artist_text
),
ranked AS (
    SELECT f.*, row_number() OVER (PARTITION BY tbl, pattern ORDER BY rows_n DESC, artist_text) AS rn,
           count(*)    OVER (PARTITION BY tbl, pattern) AS distinct_values,
           sum(rows_n) OVER (PARTITION BY tbl, pattern) AS total_rows
    FROM flagged f
)
SELECT tbl, pattern, distinct_values, total_rows,
       string_agg(artist_text || ' (' || rows_n || ')', ' | ' ORDER BY rn) AS top_examples
FROM ranked
WHERE rn <= 5
GROUP BY tbl, pattern, distinct_values, total_rows
ORDER BY tbl, total_rows DESC;
```

</details>

결과 28행

| tbl | pattern | distinct_values | total_rows | top_examples |
|---|---|---|---|---|
| gig | & 연결 | 86 | 191 | 팻햄스터&캉뉴 (27) \| SHUDO & RUDIES (12) \| 해미&승혜 (9) \| 팻햄스터 & 캉뉴 (8) \| 김목경 & 블루스밴드 (7) |
| gig | / 한영 병기(대개 한 팀) | 20 | 127 | 디아틱 / The ATIC (36) \| 매기스가든 / Maggie's Garden (20) \| 일가인 / ilgyne (19) \| 위댄스 / Wedance (12) \| 칩포스트갱 / Chip Post Gang (11) |
| gig | x 협업 | 30 | 50 | 임보영 x EROWLY (7) \| 김진섭 X 최다영 (5) \| 한달소영 X 김효상 (5) \| Love X Stereo (3) \| 넉살 X 까데호 (2) |
| gig | 쉼표 나열 | 8 | 10 | 그 여름날, 우리는 (3) \| 해, 빛 (1) \| 저, 밴드맨이 됩니다 (1) \| 고요, 비눗방울, 우주 (1) \| 주영준(구스다운, 오드) (1) |
| gig | / 나열 | 6 | 8 | Sunn-Row w/ WeDaBand (3) \| 엔분의일 (1/N) (1) \| 펜타클 (Pentacle)  서경대학교 / 더티슈 (Dirty Shoe)  경희대학교 / 울림터 (Ullimteo) 연세대학교 / 마젠타 (Magenta) 국민대학교 / 데스티니 (Destiny)  숙명여자대학교 (1) \| 반문화(1/2 게이트 플라워즈) (1) \| 슬피/Slpy (1) |
| outcome | & 연결 | 4 | 4 | 우자 앤 쉐인(UZA & SHANE) (1) \| 정지수 & Baroque in Blue (1) \| 제이에이+에이조쿠 (JA & Aeizoku) (1) \| yonglee & the DOLTANG (1) |
| outcome | / 나열 | 1 | 1 | 엔분의일(1/N) (1) |
| press | & 연결 | 74 | 93 | King Gizzard & The Lizard Wizard (6) \| 소울소스(NST & The Soul Sauce) (4) \| 차붐 & 리비도 (3) \| 노선택과 소울소스(NST & The Soul Sauce) (2) \| 노선택과 소울소스(NST & The Soul Sauce) 김율희 (2) |
| press | 쉼표 나열 | 15 | 21 | 치스비치 (치즈, 스텔라장, 러비, 박문치) (2) \| 카더가든 (Car, the garden) (2) \| 이규진, 엽(yup) (2) \| Black Country, New Road (2) \| Mandy, Indiana (2) |
| press | / 나열 | 9 | 11 | 제이미 / 박지민 (Jamie) (2) \| Model/Actriz (2) \| 시월 (Cwar) / 반타01 (VANTA01) (1) \| 케이에이치씨/모리벳 (khc/moribet) (1) \| AC/DC (1) |
| press | x 협업 | 9 | 10 | 투모로우바이투게더 (Tomorrow X Together) (2) \| 데이지둠 (Love X Stereo (1) \| 장기하 x 얼굴들 전일준 (1) \| 수지 x 유나 (Suji x Yuna) (1) \| 김일두 X HIPE (1) |
| press | / 한영 병기(대개 한 팀) | 1 | 1 | 루광중 (Crowd Lu / 盧廣仲) (1) |
| profile | / 나열 | 61 | 63 | 디나이/DENY (2) \| Balancequeen69 / aka Samantha Gang (2) \| 스톰프 : 파티기획/공연,이벤트/시스템 에이전시 (1) \| 무이 (153/Joombas) (1) \| 서주영 / 잔이음 (1) |
| profile | & 연결 | 49 | 59 | 안덕근 & 99 Problems (5) \| yonglee & the DOLTANG (5) \| Brian Shin & the Swing Makers (2) \| SHUDO&RUDIES (2) \| 단편선 순간들 Danpyunsun & The Moments Ensemble (1) |
| profile | / 한영 병기(대개 한 팀) | 24 | 46 | 조자숙 \| Beauty / Lookbook HMU (18) \| Phantom Lunatics / 팬텀 루나틱스 (3) \| 복숭아를 던져라 / PITCH THE PEACH (2) \| Band_Cursor / 밴드 커서 (2) \| POLYAMORY / 폴리아모리 (2) |

_28행 중 15행만 표시_

### c07_duplicate_keys

- 무엇을 찾나: 표마다 업무상 같은 행(비즈니스 키)이 여러 번 들어간 경우 — 대개 같은 날 수집기를 다시 돌려 생긴 파일(_HHMMSS.csv) 때문.
- 키: 공연 gig_url+artist_text, 발매 source+source_id(없으면 url), 선정 program+round+stage+artist_text, 정답 program+round+result+artist_text,
- 기사 url+artist_text, 프로필 artist_source_id.
- 왜 문제인가: 중복을 그대로 세면 공연 횟수·신호 수가 부풀려진다. raw는 원본 보존용이므로 뷰(core.*)에서 반드시 중복을 걸러야 한다.
- 결과를 보고 할 일: 표별 중복 비율을 확인하고, 뷰에 DISTINCT ON(키) ORDER BY collected_at DESC 같은 "최신 1건" 규칙을 넣는다.

<details><summary>쿼리 보기</summary>

```sql
WITH keyed AS (
    SELECT 'raw_kr_gig' AS tbl, COALESCE(gig_url, source_id) || ' | ' || artist_text AS biz_key, source_file
    FROM raw.raw_kr_gig
    UNION ALL
    SELECT 'raw_kr_release', source || ':' || COALESCE(source_id, release_url) || ' | ' || artist_text, source_file
    FROM raw.raw_kr_release
    UNION ALL
    SELECT 'raw_kr_selection', program || ' | ' || COALESCE(round, '') || ' | ' || COALESCE(stage, '') || ' | ' || artist_text, source_file
    FROM raw.raw_kr_selection
    UNION ALL
    SELECT 'raw_outcome', program || ' | ' || COALESCE(round, '') || ' | ' || COALESCE(result, '') || ' | ' || artist_text, source_file
    FROM raw.raw_outcome
    UNION ALL
    SELECT 'raw_press', url || ' | ' || artist_text, source_file
    FROM raw.raw_press
    UNION ALL
    SELECT 'raw_artist_profile', source || ':' || artist_source_id, source_file
    FROM raw.raw_artist_profile
),
dup_keys AS (
    SELECT tbl, biz_key, count(*) AS copies,
           count(DISTINCT source_file) AS files,
           string_agg(DISTINCT source_file, ', ') AS file_list
    FROM keyed
    WHERE biz_key IS NOT NULL
    GROUP BY tbl, biz_key
    HAVING count(*) >= 2
),
totals AS (
    SELECT tbl, count(*) AS total_rows FROM keyed GROUP BY tbl
),
ranked AS (
    SELECT d.*, row_number() OVER (PARTITION BY tbl ORDER BY copies DESC, biz_key) AS rn
    FROM dup_keys d
)
SELECT t.tbl, t.total_rows,
       COALESCE(s.dup_keys, 0)    AS dup_keys,
       COALESCE(s.extra_rows, 0)  AS extra_rows,
       round(100.0 * COALESCE(s.extra_rows, 0) / t.total_rows, 1) AS extra_pct,
       COALESCE(s.cross_file_keys, 0) AS keys_in_2plus_files,
       e.examples
FROM totals t
LEFT JOIN (
    SELECT tbl, count(*) AS dup_keys, sum(copies - 1) AS extra_rows,
           sum(CASE WHEN files >= 2 THEN 1 ELSE 0 END) AS cross_file_keys
    FROM dup_keys GROUP BY tbl
) s ON s.tbl = t.tbl
LEFT JOIN (
    SELECT tbl, string_agg(biz_key || ' x' || copies || ' [' || file_list || ']', E'\n' ORDER BY rn) AS examples
    FROM ranked WHERE rn <= 3 GROUP BY tbl
) e ON e.tbl = t.tbl
ORDER BY extra_rows DESC;
```

</details>

결과 6행

| tbl | total_rows | dup_keys | extra_rows | extra_pct | keys_in_2plus_files | examples |
|---|---|---|---|---|---|---|
| raw_kr_gig | 63989 | 3261 | 12275 | 19.2 | 3261 | https://indistreet.com/gigs/2026-12-03-%EB%A0%88%EC%9D%B4%EB%B8%90%EC%A6%88ravens-uncharted-ep-%EB%B0%9C%EB%A7%A4%EA%B8%B0%EB%85%90-%EB%8B%A8%EB%8F%85%EA%B3%B5%EC%97%B0-oz6uzmn3pjn3wicr4tfh5ywx \| 레이븐즈 x9 [raw_kr_gig_2026-11-26_indistreet_212810.csv, raw_kr_gig_2026-11-26_indistreet.csv, raw_kr_gig_2026-11-27_indistreet.csv, raw_kr_gig_2026-11-29_indistreet_211825.csv, raw_kr_gig_2026-11-29_indistreet.csv, raw_kr_gig_2026-11-30_indistreet.csv, raw_kr_gig_2026-12-01_indistreet.csv, raw_kr_gig_2026-12-02_indistreet.csv, raw_kr_gig_2026-12-03_indistreet.csv] https://indistreet.com/gigs/2026-12-03-%EB%A0%88%ED%86%A0leto-%EB%8B%A8%EB%8F%85-%EC%BD%98%EC%84%9C%ED%8A%B8-jn2ghzaqdjzc8tu1mpljgnkg \| 레토 x9 [raw_kr_gig_2026-11-26_indistreet_212810.csv, raw_kr_gig_2026-11-26_indistreet.csv, raw_kr_gig_2026-11-27_indistreet.csv, raw_kr_gig_2026-11-29_indistreet_211825.csv, raw_kr_gig_2026-11-29_indistreet.csv, raw_kr_gig_2026-11-30_indistreet.csv, raw_kr_gig_2026-12-01_indistreet.csv, raw_kr_gig_2026-12-02_indistreet.csv, raw_kr_gig_2026-12-03_indistreet.csv] https://indistreet.com/gigs/2026-12-03-%EB%A1%9C%EC%BC%93%EB%9D%BC%EC%9D%B4%EB%B8%8C-105-zpn9bjcgcefwjnljoipzrjww \| 민타 x9 [raw_kr_gig_2026-11-26_indistreet_212810.csv, raw_kr_gig_2026-11-26_indistreet.csv, raw_kr_gig_2026-11-27_indistreet.csv, raw_kr_gig_2026-11-29_indistreet_211825.csv, raw_kr_gig_2026-11-29_indistreet.csv, raw_kr_gig_2026-11-30_indistreet.csv, raw_kr_gig_2026-12-01_indistreet.csv, raw_kr_gig_2026-12-02_indistreet.csv, raw_kr_gig_2026-12-03_indistreet.csv] |
| raw_artist_profile | 17309 | 1084 | 3935 | 22.7 | 1084 | instagram:Contraworms x28 [raw_artist_profile_2026-11-28_instagram_230501.csv, raw_artist_profile_2026-11-29_instagram.csv, raw_artist_profile_2026-12-01_instagram.csv, raw_artist_profile_2026-12-02_instagram.csv, raw_artist_profile_2026-12-03_instagram.csv, raw_artist_profile_2026-12-06_instagram_223221.csv, raw_artist_profile_2026-12-06_instagram.csv, raw_artist_profile_2026-12-08_instagram.csv, raw_artist_profile_2026-12-09_instagram_221633.csv, raw_artist_profile_2026-12-09_instagram.csv, raw_artist_profile_2026-12-11_instagram.csv, raw_artist_profile_2026-12-13_instagram.csv, raw_artist_profile_2026-12-15_instagram.csv, raw_artist_profile_2026-12-16_instagram.csv, raw_artist_profile_2026-12-17_instagram.csv, raw_artist_profile_2026-12-19_instagram_221349.csv, raw_artist_profile_2026-12-19_instagram.csv, raw_artist_profile_2026-12-20_instagram.csv, raw_artist_profile_2026-12-22_instagram_224312.csv, raw_artist_profile_2026-12-22_instagram.csv, raw_artist_profile_2026-12-23_instagram.csv, raw_artist_profile_2026-12-24_instagram.csv, raw_artist_profile_2026-12-25_instagram.csv, raw_artist_profile_2026-12-26_instagram.csv, raw_artist_profile_2026-12-28_instagram_032803.csv, raw_artist_profile_2026-12-28_instagram_220510.csv, raw_artist_profile_2026-12-29_instagram.csv, raw_artist_profile_2027-01-02_instagram.csv] instagram:Soundspace x28 [raw_artist_profile_2026-11-28_instagram_230501.csv, raw_artist_profile_2026-11-29_instagram.csv, raw_artist_profile_2026-12-01_instagram.csv, raw_artist_profile_2026-12-02_instagram.csv, raw_artist_profile_2026-12-03_instagram.csv, raw_artist_profile_2026-12-06_instagram_223221.csv, raw_artist_profile_2026-12-06_instagram.csv, raw_artist_profile_2026-12-08_instagram.csv, raw_artist_profile_2026-12-09_instagram_221633.csv, raw_artist_profile_2026-12-09_instagram.csv, raw_artist_profile_2026-12-11_instagram.csv, raw_artist_profile_2026-12-13_instagram.csv, raw_artist_profile_2026-12-15_instagram.csv, raw_artist_profile_2026-12-16_instagram.csv, raw_artist_profile_2026-12-17_instagram.csv, raw_artist_profile_2026-12-19_instagram_221349.csv, raw_artist_profile_2026-12-19_instagram.csv, raw_artist_profile_2026-12-20_instagram.csv, raw_artist_profile_2026-12-22_instagram_224312.csv, raw_artist_profile_2026-12-22_instagram.csv, raw_artist_profile_2026-12-23_instagram.csv, raw_artist_profile_2026-12-24_instagram.csv, raw_artist_profile_2026-12-25_instagram.csv, raw_artist_profile_2026-12-26_instagram.csv, raw_artist_profile_2026-12-28_instagram_032803.csv, raw_artist_profile_2026-12-28_instagram_220510.csv, raw_artist_profile_2026-12-29_instagram.csv, raw_artist_profile_2027-01-02_instagram.csv] instagram:Sckatt528 x19 [raw_artist_profile_2026-12-09_instagram_221633.csv, raw_artist_profile_2026-12-11_instagram.csv, raw_artist_profile_2026-12-13_instagram.csv, raw_artist_profile_2026-12-15_instagram.csv, raw_artist_profile_2026-12-16_instagram.csv, raw_artist_profile_2026-12-17_instagram.csv, raw_artist_profile_2026-12-19_instagram_221349.csv, raw_artist_profile_2026-12-19_instagram.csv, raw_artist_profile_2026-12-20_instagram.csv, raw_artist_profile_2026-12-22_instagram_224312.csv, raw_artist_profile_2026-12-22_instagram.csv, raw_artist_profile_2026-12-23_instagram.csv, raw_artist_profile_2026-12-24_instagram.csv, raw_artist_profile_2026-12-25_instagram.csv, raw_artist_profile_2026-12-26_instagram.csv, raw_artist_profile_2026-12-28_instagram_032803.csv, raw_artist_profile_2026-12-28_instagram_220510.csv, raw_artist_profile_2026-12-29_instagram.csv, raw_artist_profile_2027-01-02_instagram.csv] |
| raw_press | 27356 | 542 | 639 | 2.3 | 542 | https://www.instagram.com/wowchristmasexpress/p/DgCxrCUSQ-K/ \| marshall x4 [raw_press_2026-11-26_instagram.csv, raw_press_2026-11-27_instagram_230728_dedup.csv, raw_press_2026-11-28_instagram_133730.csv, raw_press_2026-12-26_instagram.csv] https://www.instagram.com/bcc_session/p/Df8T4QhybWH/ \| desonide.n3t x3 [raw_press_2026-11-27_instagram_221730_dedup.csv, raw_press_2026-11-28_instagram_135107.csv, raw_press_2026-12-26_instagram.csv] https://www.instagram.com/bcc_session/p/Df8T4QhybWH/ \| exhibitapunk x3 [raw_press_2026-11-27_instagram_221730_dedup.csv, raw_press_2026-11-28_instagram_135107.csv, raw_press_2026-12-26_instagram.csv] |
| raw_kr_release | 50118 | 316 | 316 | 0.6 | 316 | bugs:20487967 \| Wabi King x2 [raw_kr_release_2026-11-29_bugs_history.csv, raw_kr_release_2026-12-01_bugs_genre.csv] bugs:20498927 \| 젬베콜라 x2 [raw_kr_release_2026-11-29_bugs_genre.csv, raw_kr_release_2026-11-29_bugs_history.csv] bugs:20533594 \| 조동희 x2 [raw_kr_release_2026-11-29_bugs_history.csv, raw_kr_release_2026-12-01_bugs_genre.csv] |
| raw_kr_selection | 6128 | 46 | 49 | 0.8 | 46 | burock_rookies \| 2026 \| final \| 데이네버체인지 x3 [raw_kr_selection_2026-11-26_busan_201156.csv, raw_kr_selection_2026-11-27_busan_manual.csv, raw_kr_selection_2026-11-28_busan.csv] burock_rookies \| 2026 \| final \| 아사달 x3 [raw_kr_selection_2026-11-26_busan_201156.csv, raw_kr_selection_2026-11-27_busan_manual.csv, raw_kr_selection_2026-11-28_busan.csv] burock_rookies \| 2026 \| final \| Eddie and the Bricks x3 [raw_kr_selection_2026-11-26_busan_201156.csv, raw_kr_selection_2026-11-27_busan_manual.csv, raw_kr_selection_2026-11-28_busan.csv] |
| raw_outcome | 1476 | 0 | 0 | 0.0 | 0 |  |

### c08_html_entities_and_handles

- 무엇을 찾나: (A) HTML 특수문자 코드(&amp; &#39; 등)가 그대로 남은 이름, (B) 인스타그램 계정명처럼 보이는 이름(소문자·숫자·_·. 만, 공백·한글 없음).
- 왜 문제인가: "a&amp;b" 와 "a&b", "@band_official" 과 "밴드" 는 다른 키가 되어 같은 팀인데 이어지지 않는다.
- 결과를 보고 할 일: (A)는 적재 전에 HTML 디코딩을 넣고, (B)는 계정명→팀 이름 매핑표(ref)를 만들어 키를 바꾼다.

<details><summary>쿼리 보기</summary>

```sql
WITH all_names AS (
    SELECT 'release' AS tbl, artist_text FROM raw.raw_kr_release
    UNION ALL SELECT 'gig',       artist_text FROM raw.raw_kr_gig
    UNION ALL SELECT 'selection', artist_text FROM raw.raw_kr_selection
    UNION ALL SELECT 'press',     artist_text FROM raw.raw_press
    UNION ALL SELECT 'outcome',   artist_text FROM raw.raw_outcome
    UNION ALL SELECT 'profile',   artist_text FROM raw.raw_artist_profile
),
flagged AS (
    SELECT tbl, artist_text,
           CASE WHEN artist_text ~ '&(#[0-9]+|#x[0-9a-fA-F]+|[a-zA-Z]+);' THEN 'A: HTML 엔티티'
                WHEN artist_text ~ '^@?[a-z0-9._]+$'
                     AND artist_text ~ '[._]'          -- 계정명 특징: _ 또는 . 포함
                     AND artist_text ~ '[a-z]'
                THEN 'B: 인스타 계정명 모양'
           END AS issue,
           count(*) AS rows_n
    FROM all_names
    WHERE artist_text IS NOT NULL
    GROUP BY tbl, artist_text
)
SELECT issue, tbl, artist_text, rows_n
FROM flagged
WHERE issue IS NOT NULL
ORDER BY issue, rows_n DESC, tbl, artist_text;
```

</details>

결과 2824행

| issue | tbl | artist_text | rows_n |
|---|---|---|---|
| B: 인스타 계정명 모양 | press | gmail.com | 38 |
| B: 인스타 계정명 모양 | press | robin.mpeg | 35 |
| B: 인스타 계정명 모양 | press | rnb.seoul | 30 |
| B: 인스타 계정명 모양 | press | soar.wav | 24 |
| B: 인스타 계정명 모양 | press | net_taskforce | 23 |
| B: 인스타 계정명 모양 | press | visla.fm | 21 |
| B: 인스타 계정명 모양 | press | galactique_seoul | 20 |
| B: 인스타 계정명 모양 | press | untitled_wav | 19 |
| B: 인스타 계정명 모양 | press | kim.qna | 18 |
| B: 인스타 계정명 모양 | press | chris_isu_m | 17 |
| B: 인스타 계정명 모양 | press | k_supermotel | 17 |
| B: 인스타 계정명 모양 | press | band_lowhighlow | 16 |
| B: 인스타 계정명 모양 | press | _sun_music | 15 |
| B: 인스타 계정명 모양 | press | doberman___kr | 15 |
| B: 인스타 계정명 모양 | press | _muse_on | 14 |

_2824행 중 15행만 표시_

