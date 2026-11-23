-- Lab 4 (Step 2, Step 5): die Zeilen und Spalten, aus denen die Feature-Tabelle UND (nur auf Wunsch) die Leakage-Tabellen gebaut werden.
-- TEMP-Tabelle: lebt nur in der Verbindung von src/build_features.py bzw. src/build_leakage.py, nie in der Lake.
-- Zeilen: alle Modell-Fahrten (exclusion_reason IS NULL) mit einem Split (train, validation, test); Dezember hat keinen Split.
-- Buchungszeit = Pickup-Zeit. Braucht feature_history (sql/40_feature_history.sql), raw.holidays und staging.weather_hourly.
-- Enthält neben den Booking-time-Features auch Spalten, die KEINE Features sind (Schlüssel für Joins und fare_amount für
-- den Leakage-Run B). In lake.features.trips kommen nur die Spalten der expliziten Liste in sql/42_features_trips.sql.
CREATE OR REPLACE TEMP TABLE feature_rows AS
WITH split_trips AS (
    SELECT
        t.pickup_datetime,
        date_trunc('month', t.pickup_datetime) AS pickup_month,
        date_trunc('hour', t.pickup_datetime)  AS pickup_hour,
        CAST(t.pickup_datetime AS DATE)        AS pickup_date,
        t.pickup_location_id,
        t.dropoff_location_id,
        COALESCE(t.pickup_borough, 'unbekannt')  AS pickup_borough,
        COALESCE(t.dropoff_borough, 'unbekannt') AS dropoff_borough,
        t.trip_distance,
        t.payment_type,
        t.fare_amount,
        t.service_type,
        t.duration_min,
        -- Tageszeit-Spanne für zone_pair_hour_median (Step 5), gleiche Grenzen wie in sql/40_feature_history.sql
        CASE WHEN hour(t.pickup_datetime) <= 5  THEN 'nacht'
             WHEN hour(t.pickup_datetime) <= 9  THEN 'morgen'
             WHEN hour(t.pickup_datetime) <= 14 THEN 'tag'
             WHEN hour(t.pickup_datetime) <= 18 THEN 'rush'
             ELSE 'abend' END                  AS time_band,
        s.split
    FROM lake.clean.trips AS t
    JOIN lake.clean.splits AS s
        ON t.pickup_datetime >= s.pickup_from
       AND t.pickup_datetime <  s.pickup_to
    WHERE t.exclusion_reason IS NULL
),
federal AS (SELECT DISTINCT date FROM raw.holidays WHERE calendar = 'federal'),
school  AS (SELECT DISTINCT date FROM raw.holidays WHERE calendar = 'nyc_schools'),
forecast AS (
    SELECT hour_local, temperature_2m, precipitation, rain, snowfall, wind_speed_10m
    FROM staging.weather_hourly
    WHERE source = 'forecast'
)
SELECT
    -- Schlüssel (kein Feature, Lab 5 Step 4): fortlaufende Nummer über alle Modell-Fahrten mit Split, in einer festen
    -- Reihenfolge, damit dieselben Daten immer dieselben trip_id bekommen (z. B. trip_id % 100 = 0 = fester 1 %-Ausschnitt).
    -- Fahrten, die in allen Sortierspalten gleich sind, sind auch in allen Features gleich; ihre Reihenfolge ist egal.
    row_number() OVER (ORDER BY t.pickup_datetime, t.service_type, t.pickup_location_id, t.dropoff_location_id,
                                t.trip_distance, t.duration_min, t.payment_type, t.fare_amount) AS trip_id,
    -- Booking-time-Features (docs/design/lab4.md)
    hour(t.pickup_datetime)                                        AS hour_of_day,
    isodow(t.pickup_datetime)                                      AS day_of_week,
    CAST(hour(t.pickup_datetime) BETWEEN 15 AND 18
         AND isodow(t.pickup_datetime) <= 5
         AND f.date IS NULL AS INTEGER)                            AS is_rush_hour,
    CAST(f.date IS NOT NULL AS INTEGER)                            AS is_federal_holiday,
    CAST(sb.date IS NOT NULL AS INTEGER)                           AS is_school_break,
    COALESCE(hp.median_min, hb.median_min, ha.median_min)          AS zone_pair_median,
    t.trip_distance                                                AS trip_distance,
    CAST(COALESCE(t.payment_type = 0, false) AS INTEGER)           AS is_flex_fare,
    w.temperature_2m                                               AS forecast_temperature_2m,
    w.precipitation                                                AS forecast_precipitation,
    w.rain                                                         AS forecast_rain,
    w.snowfall                                                     AS forecast_snowfall,
    w.wind_speed_10m                                               AS forecast_wind_speed_10m,
    -- Eigene Features (Step 5), ebenfalls aus dem Vormonat
    COALESCE(hpb.median_min, hp.median_min, hb.median_min, ha.median_min) AS zone_pair_hour_median,
    COALESCE(hp.median_speed_mph, hb.median_speed_mph, ha.median_speed_mph) AS zone_pair_median_speed,
    COALESCE(hp.n_trips, 0)                                        AS zone_pair_trip_count,
    -- Label, Split, Slices
    t.duration_min                                                 AS duration_min,
    t.split                                                        AS split,
    t.pickup_borough                                               AS pickup_borough,
    t.service_type                                                 AS service_type,
    CASE WHEN t.payment_type = 0 THEN 'Flex Fare' ELSE 'übrige Fahrten' END AS fahrtart,
    CASE WHEN hp.median_min IS NOT NULL THEN 'zone_pair'
         WHEN hb.median_min IS NOT NULL THEN 'borough_pair'
         ELSE 'all_trips' END                                      AS zone_pair_level,
    -- Keine Features: Schlüssel für die Leakage-Tabellen und die Leakage-Spalte für Run B
    t.pickup_hour                                                  AS pickup_hour,
    t.pickup_location_id                                           AS pickup_location_id,
    t.dropoff_location_id                                          AS dropoff_location_id,
    t.dropoff_borough                                              AS dropoff_borough,
    t.fare_amount                                                  AS fare_amount
FROM split_trips AS t
LEFT JOIN federal AS f  ON f.date  = t.pickup_date
LEFT JOIN school  AS sb ON sb.date = t.pickup_date
LEFT JOIN forecast AS w ON w.hour_local = t.pickup_hour
LEFT JOIN feature_history AS hp
    ON hp.level = 'zone_pair' AND hp.used_for_month = t.pickup_month
   AND hp.pickup_location_id = t.pickup_location_id AND hp.dropoff_location_id = t.dropoff_location_id
LEFT JOIN feature_history AS hpb
    ON hpb.level = 'zone_pair_band' AND hpb.used_for_month = t.pickup_month
   AND hpb.pickup_location_id = t.pickup_location_id AND hpb.dropoff_location_id = t.dropoff_location_id
   AND hpb.time_band = t.time_band
LEFT JOIN feature_history AS hb
    ON hb.level = 'borough_pair' AND hb.used_for_month = t.pickup_month
   AND hb.pickup_borough = t.pickup_borough AND hb.dropoff_borough = t.dropoff_borough
LEFT JOIN feature_history AS ha
    ON ha.level = 'all_trips' AND ha.used_for_month = t.pickup_month;
