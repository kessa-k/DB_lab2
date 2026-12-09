SELECT w.id, w.name, COUNT(*) AS events_count, COUNT(DISTINCT e.parcel_id) AS parcels_count
FROM warehouses w
JOIN tracking_events e ON e.warehouse_id = w.id
GROUP BY w.id, w.name
ORDER BY w.id;