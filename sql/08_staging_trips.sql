CREATE SCHEMA IF NOT EXISTS staging;

CREATE OR REPLACE VIEW staging.trips AS

SELECT
    'yellow' AS service_type,
    tpep_pickup_datetime AS pickup_datetime,
    tpep_dropoff_datetime AS dropoff_datetime,
    VendorID,
    passenger_count,
    trip_distance,
    RatecodeID,
    store_and_fwd_flag,
    PULocationID,
    DOLocationID,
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
FROM raw.yellow_trips

UNION ALL

SELECT
    'green' AS service_type,
    lpep_pickup_datetime AS pickup_datetime,
    lpep_dropoff_datetime AS dropoff_datetime,
    VendorID,
    passenger_count,
    trip_distance,
    RatecodeID,
    store_and_fwd_flag,
    PULocationID,
    DOLocationID,
    payment_type,
    fare_amount,
    extra,
    mta_tax,
    tip_amount,
    tolls_amount,
    ehail_fee,
    improvement_surcharge,
    total_amount,
    congestion_surcharge,
    CAST(NULL AS DOUBLE) AS airport_fee,
    trip_type,
    cbd_congestion_fee
FROM raw.green_trips;