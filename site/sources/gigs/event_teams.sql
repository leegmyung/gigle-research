-- 공연 × 출연 팀 (아티스트·공연장·내 취향 화면용)
SELECT DISTINCT
    r.event_id, r.event_date, r.kind, r.venue AS venue_key, r.venue_name,
    r.team_key, coalesce(t.team_name, r.team_key) AS team_name, sc.is_indie
FROM src_event_rows r LEFT JOIN src_teams t USING (team_key)
     LEFT JOIN src_event_scene sc USING (event_id)
WHERE r.event_date >= current_date - INTERVAL 365 DAY AND r.team_key IS NOT NULL
ORDER BY r.event_date
