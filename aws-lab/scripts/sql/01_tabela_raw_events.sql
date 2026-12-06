-- Organização A: eventos como chegaram (JSON Lines, um arquivo, sem partição).
CREATE EXTERNAL TABLE IF NOT EXISTS raw_events (
  event_id   string,
  user_id    bigint,
  product_id bigint,
  event_type string,
  price      double,
  ts         bigint
)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe'
LOCATION 's3://${BUCKET}/raw/events_jsonl/'
