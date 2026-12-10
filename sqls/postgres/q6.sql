SELECT warehouse_id, id, parcel_id, event_time
FROM (
    SELECT warehouse_id, id, parcel_id, event_time,
           ROW_NUMBER() OVER (
               PARTITION BY warehouse_id
               ORDER BY event_time DESC, id DESC
           ) AS pos
    FROM tracking_events
) AS ranked
WHERE pos <= 3
ORDER BY warehouse_id, pos;
