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
               columns = {venues: 'MAP(VARCHAR, STRUCT(scene VARCHAR, tier VARCHAR, map_only VARCHAR, type VARCHAR))'},
               maximum_object_size = 67108864);

-- 인디 공연인지 (앱 기본 보기). 기준:
--   공연장 scene = indie 이고, 지도 전용(map_only: kopis_major 등)이 아니고, 체급 XL 이 아니며,
--   'KOPIS에만 올라온 홀·극장 공연'(구민회관·예술의전당류 공공 공연)이 아닐 것.
--   체급 L(롤링홀·무신사개러지 등)도 인디 출처(인디고·인디스트릿·인스타)로 잡힌 공연은 인디로 봐요.
--   공연장 프로필이 없는 곳은 모르니 기본 보기에서 빼요('대형·공공 공연도 보기'에서 보임).
CREATE OR REPLACE VIEW src_event_scene AS
WITH ev AS (
    SELECT event_id, any_value(venue) AS venue,
           bool_and(source = 'kopis') AS kopis_only
    FROM src_event_rows GROUP BY event_id
)
SELECT ev.event_id,
       coalesce(s.p.scene = 'indie'
                AND s.p.map_only IS NULL
                AND coalesce(s.p.tier, '?') <> 'XL'
                AND NOT (ev.kopis_only AND coalesce(s.p.type, '') IN ('hall', 'theater')),
                false) AS is_indie
FROM ev LEFT JOIN src_venue_scene s USING (venue);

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
