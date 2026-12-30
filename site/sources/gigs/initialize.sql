-- ============================================================
-- 데이터 입구는 이 파일 하나예요. (Evidence가 쿼리마다 먼저 실행)
-- 경로는 site/ 폴더 기준이에요. (`npm run sources`를 site/에서 실행)
--
-- 앱이 기대하는 '공연 × 출연 팀 한 줄' 모양 = src_event_rows
--   event_id VARCHAR, event_date DATE, start_time VARCHAR(없으면 NULL), kind VARCHAR('공연'|'파티'),
--   title VARCHAR, venue VARCHAR(공연장 키), venue_name VARCHAR, team_key VARCHAR(출연 팀 없으면 NULL),
--   source VARCHAR, ticket_url VARCHAR
--
-- 지금은 [A] docs/data/events.parquet(공연 한 줄 표, scripts/build_events.py)를 써요.
-- 그 파일이 없으면 [A]를 주석 처리하고 [B](랩 데이터 임시판)의 주석을 풀면 돼요.
-- ============================================================
SET memory_limit = '1GB';
SET threads = 2;

-- [A] 공연 한 줄 표 → 출연 팀마다 한 줄로 펼침 (팀이 없으면 team_key NULL 한 줄)
CREATE OR REPLACE VIEW src_event_rows AS
SELECT
    e.event_id,
    e."date"                                  AS event_date,
    e.start_time,
    e.kind,
    e.title,
    e.venue_key                               AS venue,
    coalesce(nullif(e.venue_name, ''), e.venue_key) AS venue_name,
    UNNEST(CASE WHEN len(coalesce(e.lineup, [])) = 0 THEN [NULL::VARCHAR] ELSE e.lineup END) AS team_key,
    array_to_string(e.sources, ', ')          AS source,
    e.ticket_url
FROM read_parquet('../docs/data/events.parquet') e
WHERE coalesce(e.venue_key, '') <> '';

-- [B] 임시판: 랩 데이터 공연 신호 (같은 날·같은 공연장 = 공연 1건)
-- CREATE OR REPLACE VIEW src_event_rows AS
-- SELECT
--     md5(signal_date || '|' || venue || '|공연') AS event_id,
--     CAST(signal_date AS DATE) AS event_date,
--     CAST(NULL AS VARCHAR)     AS start_time,
--     '공연'                    AS kind,
--     CAST(NULL AS VARCHAR)     AS title,
--     venue,
--     venue                     AS venue_name,
--     team_key,
--     source,
--     CAST(NULL AS VARCHAR)     AS ticket_url
-- FROM read_csv('../docs/lab/data/signals.csv', all_varchar = true)
-- WHERE branch = '공연' AND coalesce(venue, '') <> '' AND role <> 'excluded';

-- 공연장 성격(venue_profiles.json에서 필요한 칸만 지도형으로 읽음 — json_each로 풀면 메모리가 폭증해서)
CREATE OR REPLACE VIEW src_venue_scene AS
SELECT unnest(map_keys(venues)) AS venue, unnest(map_values(venues)) AS p
FROM read_json('../docs/lab/data/venue_profiles.json',
               columns = {venues: 'MAP(VARCHAR, STRUCT(scene VARCHAR, tier VARCHAR, map_only VARCHAR, type VARCHAR, display_name VARCHAR))'},
               maximum_object_size = 67108864);

-- 인디 공연인지 (앱 기본 보기). '공연장이 인디인가'로만 정하고, 출처(KOPIS 등)는 보지 않아요.
--   숨김(대형·공공): 체급 XL · map_only = kopis_major · 이름이 공공 회관·대형 시설(아래 규칙)
--   프로필이 있는 곳: scene = indie 이거나 종류가 라이브클럽·카페·창작공간이면 인디, 아니면(주류 공연장) 숨김
--   프로필이 없는 곳: 이름 규칙에 걸리는 대형·공공만 숨기고 나머지는 포함
CREATE OR REPLACE VIEW src_event_scene AS
WITH ev AS (
    SELECT event_id, any_value(venue) AS venue, any_value(venue_name) AS venue_name
    FROM src_event_rows GROUP BY event_id
),
judged AS (
    SELECT ev.event_id, s.p AS p,
           regexp_matches(concat_ws(' ', ev.venue, ev.venue_name, s.p.display_name),
               '문화회관|예술회관|문화예술회관|예술의전당|문화의전당|아트센터|문화센터|아트피아|국악당|아트홀 .*대극장|대극장|대공연장|체육관|아레나|경기장|컨벤션|돔|DOME|벡스코|킨텍스|엑스코|올림픽공원|올림픽홀|시민회관|구민회관|군민회관',
               'i') AS public_or_big_name
    FROM ev LEFT JOIN src_venue_scene s USING (venue)
)
SELECT event_id,
       CASE
           WHEN coalesce(p.tier, '') = 'XL' OR coalesce(p.map_only, '') = 'kopis_major' THEN false
           WHEN public_or_big_name AND coalesce(p.type, '') NOT IN ('live_club', 'cafe', 'creation_center') THEN false
           WHEN p IS NULL THEN true
           ELSE coalesce(p.scene = 'indie' OR p.type IN ('live_club', 'cafe', 'creation_center'), false)
       END AS is_indie
FROM judged;

-- 팀 이름·장르
CREATE OR REPLACE VIEW src_teams AS
SELECT team_key, coalesce(nullif(display_name, ''), team_key) AS team_name, nullif(primary_genre, '') AS genre
FROM read_csv('../docs/lab/data/teams.csv', all_varchar = true);

-- 공연장 좌표(작은 색인 파일) + 시·군·구
CREATE OR REPLACE VIEW src_venues AS
WITH idx AS (
    SELECT e.key AS venue,
           e.value ->> 'city' AS city,
           e.value ->> 'tier' AS tier,
           TRY_CAST(e.value -> 'll' ->> 0 AS DOUBLE) AS lat,
           TRY_CAST(e.value -> 'll' ->> 1 AS DOUBLE) AS lon
    FROM read_text('../docs/lab/data/venue_index.json') f,
         json_each(CAST(f.content AS JSON) -> 'venues') e
),
dist AS (
    SELECT venue, nullif(sido, '') AS sido, nullif(district, '') AS district
    FROM read_csv('../docs/lab/data/venue_districts.csv', all_varchar = true)
)
SELECT coalesce(idx.venue, dist.venue) AS venue,
       coalesce(dist.sido, idx.city) AS sido,
       dist.district,
       idx.tier, idx.lat, idx.lon
FROM idx FULL JOIN dist USING (venue);
