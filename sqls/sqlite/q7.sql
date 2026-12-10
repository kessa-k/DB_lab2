SELECT p.id, p.customer_id, p.status
FROM parcels p
WHERE NOT EXISTS (
    SELECT 1
    FROM tracking_events e
    WHERE e.parcel_id = p.id
      AND e.event_time >= :q7_start
      AND e.event_time < :q7_end
)
ORDER BY p.id;
