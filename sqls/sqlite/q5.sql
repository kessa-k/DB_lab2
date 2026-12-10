SELECT id, parcel_id, warehouse_id, event_type, event_time
FROM tracking_events
WHERE event_type = :event_type
  AND event_time >= :q5_start
  AND event_time < :q5_end
ORDER BY id;
