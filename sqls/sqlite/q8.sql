WITH daily AS (
    SELECT warehouse_id,
           date(event_time) AS day,
           COUNT(DISTINCT parcel_id) AS parcels_count
    FROM tracking_events
    GROUP BY warehouse_id, date(event_time)
)
SELECT warehouse_id,
       day,
       parcels_count,
       parcels_count - LAG(parcels_count) OVER (
           PARTITION BY warehouse_id
           ORDER BY day
       ) AS diff_prev_day
FROM daily
ORDER BY warehouse_id, day;
