CREATE SCHEMA IF NOT EXISTS clean;

CREATE OR REPLACE TABLE clean.dq_report AS
WITH quality_counts AS (
    SELECT
        count(*) FILTER (
            WHERE fare_amount < 0
        ) AS negative_fare,

        count(*) FILTER (
            WHERE trip_distance = 0
        ) AS zero_distance,

        count(*) FILTER (
            WHERE dropoff_datetime < pickup_datetime
        ) AS dropoff_before_pickup,

        count(*) FILTER (
            WHERE strftime(pickup_datetime, '%Y-%m') NOT IN (
                SELECT month
                FROM requested_months
            )
        ) AS pickup_outside_requested_month,

        count(*) FILTER (
            WHERE NOT EXISTS (
                SELECT 1
                FROM raw.zones z
                WHERE z.LocationID = staging.trips.pickup_location_id
            )
            OR NOT EXISTS (
                SELECT 1
                FROM raw.zones z
                WHERE z.LocationID = staging.trips.dropoff_location_id
            )
        ) AS unknown_zone

    FROM staging.trips
)

SELECT
    'negative_fare' AS rule,
    negative_fare AS affected_rows
FROM quality_counts

UNION ALL

SELECT
    'zero_distance',
    zero_distance
FROM quality_counts

UNION ALL

SELECT
    'dropoff_before_pickup',
    dropoff_before_pickup
FROM quality_counts

UNION ALL

SELECT
    'pickup_outside_requested_month',
    pickup_outside_requested_month
FROM quality_counts

UNION ALL

SELECT
    'unknown_zone',
    unknown_zone
FROM quality_counts;