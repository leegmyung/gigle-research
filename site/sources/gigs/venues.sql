-- 공연장: 지난 1년·앞으로 공연이 있는 곳
SELECT r.venue AS venue_key, any_value(r.venue_name) AS venue_name,
       v.sido, v.district, v.tier, v.lat, v.lon,
       count(DISTINCT r.event_date) FILTER (WHERE r.event_date >= current_date) AS upcoming_nights,
       count(DISTINCT r.event_date) FILTER (WHERE r.event_date < current_date) AS nights_1y,
       coalesce(bool_or(sc.is_indie), false) AS is_indie
FROM src_event_rows r LEFT JOIN src_venues v USING (venue)
     LEFT JOIN src_event_scene sc USING (event_id)
WHERE r.event_date >= current_date - INTERVAL 365 DAY
GROUP BY r.venue, v.sido, v.district, v.tier, v.lat, v.lon
ORDER BY upcoming_nights DESC, nights_1y DESC
