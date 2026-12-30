-- 검색용 팀 목록: 지난 1년·앞으로 공연이 있는 팀만 (3.1만 팀 전부를 싣지 않아요)
SELECT r.team_key,
       coalesce(t.team_name, r.team_key) AS team_name,
       t.genre,
       count(DISTINCT r.event_date || r.venue) AS gigs_1y,
       min(r.event_date) FILTER (WHERE r.event_date >= current_date) AS next_date,
       max(r.event_date) FILTER (WHERE r.event_date < current_date) AS last_date
FROM src_event_rows r LEFT JOIN src_teams t USING (team_key)
WHERE r.event_date >= current_date - INTERVAL 365 DAY AND r.team_key IS NOT NULL
GROUP BY ALL
ORDER BY gigs_1y DESC
