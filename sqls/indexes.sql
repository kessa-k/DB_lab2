CREATE INDEX idx_events_parcel_time ON tracking_events (parcel_id, event_time, id);

CREATE INDEX idx_events_warehouse_parcel ON tracking_events (warehouse_id, parcel_id);