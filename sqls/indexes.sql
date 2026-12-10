CREATE INDEX idx_events_parcel_time ON tracking_events (parcel_id, event_time, id);

CREATE INDEX idx_events_warehouse_parcel ON tracking_events (warehouse_id, parcel_id);
-- Q5: события заданного типа за период
CREATE INDEX idx_events_type_time ON tracking_events (event_type,
event_time);
-- Q6: три последних события каждого склада
CREATE INDEX idx_events_warehouse_time ON tracking_events (warehouse_id,
event_time DESC, id DESC, parcel_id);
-- Q7: новый индекс не нужен, подходит idx_events_parcel_time
-- Q8: новый индекс не нужен, запрос обрабатывает все события