-- Lab 4 Step 2: die Feature-Tabelle lake.features.trips. Explizite Spaltenliste = genau die Allow-List in
-- docs/design/lab4.md, dazu Label, Split und Slice-Spalten. Kein SELECT *. tests/test_feature_allowlist.py prüft das.
-- Zeilen: alle Modell-Fahrten (exclusion_reason IS NULL) mit einem Split (train, validation, test); Dezember hat keinen Split.
-- Buchungszeit = Pickup-Zeit. Braucht die TEMP-Tabelle feature_history (sql/40_feature_history.sql) und aus dem
-- Warehouse raw.holidays und staging.weather_hourly. Ausgeführt von src/build_features.py in einer Transaktion.
--
-- Dokumentation (src/doc_features.py liest diese Zeilen und schreibt die Feature-Tabelle in docs/architecture.md):
-- @feature hour_of_day | pickup_datetime | bei der Buchung | pro Zeile
-- @feature day_of_week | pickup_datetime | bei der Buchung | pro Zeile
-- @feature is_rush_hour | pickup_datetime, raw.holidays (federal) | bei der Buchung | pro Zeile
-- @feature is_federal_holiday | pickup_datetime, raw.holidays (federal) | bei der Buchung (Kalender steht vorher fest) | pro Zeile
-- @feature is_school_break | pickup_datetime, raw.holidays (nyc_schools) | bei der Buchung (Kalender steht vorher fest) | pro Zeile
-- @feature zone_pair_median | pickup_location_id, dropoff_location_id, pickup/dropoff_borough; duration_min anderer Fahrten | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (Fallback: Borough-Paar, dann alle)
-- @feature trip_distance | trip_distance (Taxameter, Stellvertreter für die geplante Route) | bei der Buchung (Annahme) | pro Zeile
-- @feature is_flex_fare | payment_type = 0 (nur das Flag) | bei der Buchung | pro Zeile
-- @feature forecast_temperature_2m | staging.weather_hourly (forecast) | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature forecast_precipitation | staging.weather_hourly (forecast) | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature forecast_rain | staging.weather_hourly (forecast) | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature forecast_snowfall | staging.weather_hourly (forecast) | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature forecast_wind_speed_10m | staging.weather_hourly (forecast) | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
CREATE SCHEMA IF NOT EXISTS lake.features;

CREATE OR REPLACE TABLE lake.features.trips AS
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
        t.service_type,
        t.duration_min,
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
    -- Features (Allow-List, docs/design/lab4.md)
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
    -- Label
    t.duration_min                                                 AS duration_min,
    -- Split
    t.split                                                        AS split,
    -- Slices (kein Feature): Borough, Taxi-Typ, Fahrtart, und welche Fallback-Ebene zone_pair_median geliefert hat
    t.pickup_borough                                               AS pickup_borough,
    t.service_type                                                 AS service_type,
    CASE WHEN t.payment_type = 0 THEN 'Flex Fare' ELSE 'übrige Fahrten' END AS fahrtart,
    CASE WHEN hp.median_min IS NOT NULL THEN 'zone_pair'
         WHEN hb.median_min IS NOT NULL THEN 'borough_pair'
         ELSE 'all_trips' END                                      AS zone_pair_level
FROM split_trips AS t
LEFT JOIN federal AS f  ON f.date  = t.pickup_date
LEFT JOIN school  AS sb ON sb.date = t.pickup_date
LEFT JOIN forecast AS w ON w.hour_local = t.pickup_hour
LEFT JOIN feature_history AS hp
    ON hp.level = 'zone_pair' AND hp.used_for_month = t.pickup_month
   AND hp.pickup_location_id = t.pickup_location_id AND hp.dropoff_location_id = t.dropoff_location_id
LEFT JOIN feature_history AS hb
    ON hb.level = 'borough_pair' AND hb.used_for_month = t.pickup_month
   AND hb.pickup_borough = t.pickup_borough AND hb.dropoff_borough = t.dropoff_borough
LEFT JOIN feature_history AS ha
    ON ha.level = 'all_trips' AND ha.used_for_month = t.pickup_month;
