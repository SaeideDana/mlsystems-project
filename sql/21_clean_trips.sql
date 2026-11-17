-- Lab 3: clean.trips = alle Fahrten aus staging.trips, angereichert, plus exclusion_reason.
-- Flag, don't delete: keine Fahrt wird gelöscht oder gefiltert, count(clean.trips) = count(staging.trips).
-- Die Regeln kommen aus der Decision table (reports/lab2.md); Plan: docs/design/lab3.md.
-- First match wins: jede Fahrt bekommt nur den ersten passenden Reason, in der Reihenfolge von
-- clean.exclusion_reasons (sql/20_clean_exclusion_reasons.sql). NULL = die Fahrt darf ins Modell.
-- Liest staging.trips und raw.* aus warehouse.duckdb und schreibt nach DuckLake (lake.clean): jeder Lauf ist ein Snapshot.
CREATE SCHEMA IF NOT EXISTS lake.clean;

CREATE OR REPLACE TABLE lake.clean.trips AS
WITH enriched AS (
    SELECT
        t.*,

        -- Label: Dauer in Minuten (Dropoff − Pickup)
        date_diff('second', t.pickup_datetime, t.dropoff_datetime) / 60.0 AS duration_min,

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

        -- Lab-1-Qualitätsflags (nur gezählt in clean.dq_report, keine Regel)
        t.fare_amount < 0 AS has_negative_fare,
        t.trip_distance = 0 AS has_zero_distance,
        t.dropoff_datetime < t.pickup_datetime AS has_dropoff_before_pickup,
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
        ON t.dropoff_location_id = do_zone.LocationID
)

SELECT
    *,
    CASE
        -- Decision table Zeile 2 (Scope): Fahrt liegt nicht in den geladenen Monaten
        WHEN has_pickup_outside_requested_month THEN 'pickup_outside_months'
        -- Zeile 3 (Label-Qualität): Helix misst die Dauer bei allen Fahrten falsch
        WHEN vendor_id = 7 THEN 'vendor_helix'
        -- Zeile 4 (Label-Qualität): unter 1 Minute, vermutlich storniert oder Gerät defekt
        WHEN duration_min < 1 THEN 'under_1_minute'
        -- Zeile 5 (Label-Qualität): über 120 Minuten. Bis Run 1 (Snapshot 4) war die Grenze 180 min; im Audit drill
        -- (Lab 3 Step 6) auf 120 min gesenkt: 99 % der Fahrten dauern höchstens 72 min, 99.9 % höchstens 126 min.
        WHEN duration_min > 120 THEN 'over_120_minutes'
        -- Zeile 6 (Label-Qualität): über 80 mph ist in New York unmöglich (Dauer ist hier ≥ 1 min)
        WHEN trip_distance / (duration_min / 60.0) > 80 THEN 'over_80_mph'
        -- Zeile 9 (Scope): Negotiated fare, der Preis hängt nicht von der Dauer ab
        WHEN rate_code_id = 5 THEN 'negotiated_fare'
    END AS exclusion_reason
FROM enriched;
