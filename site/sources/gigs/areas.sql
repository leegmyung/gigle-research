-- 동네(시·군·구) 고르기: 그 동네 공연장들의 가운데 좌표
SELECT sido, district,
       sido || ' ' || district AS area,
       avg(lat) AS lat, avg(lon) AS lon,
       count(*) AS venue_count
FROM src_venues
WHERE district IS NOT NULL AND lat IS NOT NULL
GROUP BY sido, district
ORDER BY sido, district
