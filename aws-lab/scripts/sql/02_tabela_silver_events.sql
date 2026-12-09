-- Organização B: mesmos eventos em Parquet (Snappy), particionados por event_type.
CREATE EXTERNAL TABLE IF NOT EXISTS silver_events (
  event_id   string,
  user_id    bigint,
  product_id bigint,
  price      decimal(12,2),
  ts         bigint,
  event_ts   timestamp,
  event_date date
)
PARTITIONED BY (event_type string)
STORED AS PARQUET
LOCATION 's3://${BUCKET}/silver/events/'
