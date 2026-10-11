CREATE SCHEMA IF NOT EXISTS staging;

CREATE OR REPLACE VIEW staging.yellow AS
SELECT
    'yellow'::VARCHAR AS service_type,
    tpep_pickup_datetime AS pickup_datetime,
    tpep_dropoff_datetime AS dropoff_datetime,
    VendorID AS vendor_id,
    passenger_count,
    trip_distance,
    RatecodeID AS rate_code_id,
    store_and_fwd_flag,
    PULocationID AS pickup_location_id,
    DOLocationID AS dropoff_location_id,
    payment_type,
    fare_amount,
    extra,
    mta_tax,
    tip_amount,
    tolls_amount,
    CAST(NULL AS DOUBLE) AS ehail_fee,
    improvement_surcharge,
    total_amount,
    congestion_surcharge,
    Airport_fee AS airport_fee,
    CAST(NULL AS BIGINT) AS trip_type,
    cbd_congestion_fee
FROM raw.yellow_trips;