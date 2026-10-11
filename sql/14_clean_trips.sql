CREATE SCHEMA IF NOT EXISTS clean;

CREATE OR REPLACE TABLE clean.trips AS
SELECT
    t.*,

    v.vendor_name,
    r.rate_code_name,
    p.payment_type_name,
    tt.trip_type_name,

    pu_zone.Borough AS pickup_borough,
    pu_zone.Zone AS pickup_zone,
    pu_zone.service_zone AS pickup_service_zone,

    do_zone.Borough AS dropoff_borough,
    do_zone.Zone AS dropoff_zone,
    do_zone.service_zone AS dropoff_service_zone,

    t.fare_amount < 0 AS has_negative_fare,

    t.trip_distance = 0 AS has_zero_distance,

    t.dropoff_datetime < t.pickup_datetime
        AS has_dropoff_before_pickup,

    strftime(t.pickup_datetime, '%Y-%m') NOT IN (
        SELECT month
        FROM requested_months
    ) AS has_pickup_outside_requested_month,

    (
        pu_zone.LocationID IS NULL
        OR do_zone.LocationID IS NULL
    ) AS has_unknown_zone

FROM staging.trips AS t

LEFT JOIN raw.vendor AS v
    ON t.vendor_id = v.vendor_id

LEFT JOIN raw.rate_code AS r
    ON t.rate_code_id = r.rate_code_id

LEFT JOIN raw.payment_type AS p
    ON t.payment_type = p.payment_type_id

LEFT JOIN raw.trip_type AS tt
    ON t.trip_type = tt.trip_type_id

LEFT JOIN raw.zones AS pu_zone
    ON t.pickup_location_id = pu_zone.LocationID

LEFT JOIN raw.zones AS do_zone
    ON t.dropoff_location_id = do_zone.LocationID;