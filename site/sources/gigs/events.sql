-- 공연 1건 = 1줄 (지난 1년 + 앞으로)
WITH rows AS (
    SELECT r.*, t.team_name
    FROM src_event_rows r LEFT JOIN src_teams t USING (team_key)
    WHERE r.event_date >= current_date - INTERVAL 365 DAY
)
SELECT
    event_id,
    any_value(event_date) AS event_date,
    min(start_time) AS start_time,
    any_value(kind) AS kind,
    any_value(title) AS title,
    any_value(venue) AS venue_key,
    any_value(venue_name) AS venue_name,
    any_value(v.sido) AS sido, any_value(v.district) AS district,
    any_value(v.lat) AS lat, any_value(v.lon) AS lon,
    string_agg(DISTINCT coalesce(team_name, team_key), ' · ' ORDER BY coalesce(team_name, team_key)) AS lineup,
    count(DISTINCT team_key) AS team_count,
    string_agg(DISTINCT source, ', ' ORDER BY source) AS sources,
    any_value(ticket_url) AS ticket_url,
    any_value(sc.is_indie) AS is_indie
FROM rows LEFT JOIN src_venues v USING (venue)
     LEFT JOIN src_event_scene sc USING (event_id)
GROUP BY event_id
ORDER BY event_date, venue_name
