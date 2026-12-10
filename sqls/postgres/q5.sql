SELECT id, parcel_id, warehouse_id, event_type, event_time
FROM tracking_events
WHERE event_type = %(event_type)s
  AND event_time >= %(q5_start)s
  AND event_time < %(q5_end)s
ORDER BY id;
