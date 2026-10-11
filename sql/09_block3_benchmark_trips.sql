CREATE OR REPLACE TABLE block3_benchmark_trips AS
SELECT
    row_number() OVER () AS trip_id,
    PULocationID,
    DOLocationID,
    payment_type,
    fare_amount
FROM read_parquet('data/yellow_tripdata_2026-01.parquet');

CREATE UNIQUE INDEX IF NOT EXISTS idx_block3_trip_id
ON block3_benchmark_trips(trip_id);