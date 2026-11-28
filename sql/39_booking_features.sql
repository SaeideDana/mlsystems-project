-- Lab 6 Step 3: DIE Feature-Definition, eine Abfrage über die Relation requests (eine Zeile je Buchung).
-- Dieselbe Datei für Training (src/build_features.py: requests = Buchungsspalten aller Modell-Fahrten, sql/38) und
-- Service (src/serve.py: requests = eine Zeile aus der HTTP-Anfrage). Keine Feature-Logik woanders (AGENTS.md).
-- requests: request_id, pickup_datetime (New Yorker Ortszeit), pickup_location_id, dropoff_location_id, service_type,
--           trip_distance, fare_type ('flex' | 'meter').
-- Batch-Feature-Tabellen (im Training TEMP-Views auf lake.features.*, im Service Kopien im Speicher):
--   batch_history (sql/37), batch_calendar (sql/34), batch_weather_forecast (sql/35), batch_zones (sql/36).
-- Buchungszeit = Pickup-Zeit. Statistiken über andere Fahrten nur aus dem Kalendermonat vor dem Pickup-Monat
-- (batch_history.used_for_month = Pickup-Monat). Ergebnis: request_id, die 16 Features und zone_pair_level (Fallback-Ebene,
-- kein Feature). Welche Features ein Modell bekommt, steht in seinem Run-Datensatz.
WITH req AS (
    SELECT
        r.request_id,
        r.pickup_datetime,
        r.trip_distance,
        r.fare_type,
        r.pickup_location_id,
        r.dropoff_location_id,
        date_trunc('month', r.pickup_datetime)   AS pickup_month,
        date_trunc('hour', r.pickup_datetime)    AS pickup_hour,
        CAST(r.pickup_datetime AS DATE)          AS pickup_date,
        COALESCE(pz.borough, 'unbekannt')        AS pickup_borough,
        COALESCE(dz.borough, 'unbekannt')        AS dropoff_borough,
        -- Tageszeit-Spanne für zone_pair_hour_median, gleiche Grenzen wie in sql/37_features_history.sql
        CASE WHEN hour(r.pickup_datetime) <= 5  THEN 'nacht'
             WHEN hour(r.pickup_datetime) <= 9  THEN 'morgen'
             WHEN hour(r.pickup_datetime) <= 14 THEN 'tag'
             WHEN hour(r.pickup_datetime) <= 18 THEN 'rush'
             ELSE 'abend' END                    AS time_band
    FROM requests AS r
    LEFT JOIN batch_zones AS pz ON pz.location_id = r.pickup_location_id
    LEFT JOIN batch_zones AS dz ON dz.location_id = r.dropoff_location_id
)
SELECT
    t.request_id,
    -- Booking-time-Features (docs/design/lab4.md)
    hour(t.pickup_datetime)                                        AS hour_of_day,
    isodow(t.pickup_datetime)                                      AS day_of_week,
    CAST(hour(t.pickup_datetime) BETWEEN 15 AND 18
         AND isodow(t.pickup_datetime) <= 5
         AND COALESCE(c.is_federal_holiday, 0) = 0 AS INTEGER)     AS is_rush_hour,
    COALESCE(c.is_federal_holiday, 0)                              AS is_federal_holiday,
    COALESCE(c.is_school_break, 0)                                 AS is_school_break,
    COALESCE(hp.median_min, hb.median_min, ha.median_min)          AS zone_pair_median,
    t.trip_distance                                                AS trip_distance,
    CAST(t.fare_type = 'flex' AS INTEGER)                          AS is_flex_fare,
    w.temperature_2m                                               AS forecast_temperature_2m,
    w.precipitation                                                AS forecast_precipitation,
    w.rain                                                         AS forecast_rain,
    w.snowfall                                                     AS forecast_snowfall,
    w.wind_speed_10m                                               AS forecast_wind_speed_10m,
    -- Eigene Features (Lab 4 Step 5), ebenfalls aus dem Vormonat
    COALESCE(hpb.median_min, hp.median_min, hb.median_min, ha.median_min)   AS zone_pair_hour_median,
    COALESCE(hp.median_speed_mph, hb.median_speed_mph, ha.median_speed_mph) AS zone_pair_median_speed,
    COALESCE(hp.n_trips, 0)                                        AS zone_pair_trip_count,
    -- Fallback-Ebene von zone_pair_median (Slice, kein Feature)
    CASE WHEN hp.median_min IS NOT NULL THEN 'zone_pair'
         WHEN hb.median_min IS NOT NULL THEN 'borough_pair'
         ELSE 'all_trips' END                                      AS zone_pair_level
FROM req AS t
LEFT JOIN batch_calendar AS c          ON c.date = t.pickup_date
LEFT JOIN batch_weather_forecast AS w  ON w.hour_local = t.pickup_hour
LEFT JOIN batch_history AS hp
    ON hp.level = 'zone_pair' AND hp.used_for_month = t.pickup_month
   AND hp.pickup_location_id = t.pickup_location_id AND hp.dropoff_location_id = t.dropoff_location_id
LEFT JOIN batch_history AS hpb
    ON hpb.level = 'zone_pair_band' AND hpb.used_for_month = t.pickup_month
   AND hpb.pickup_location_id = t.pickup_location_id AND hpb.dropoff_location_id = t.dropoff_location_id
   AND hpb.time_band = t.time_band
LEFT JOIN batch_history AS hb
    ON hb.level = 'borough_pair' AND hb.used_for_month = t.pickup_month
   AND hb.pickup_borough = t.pickup_borough AND hb.dropoff_borough = t.dropoff_borough
LEFT JOIN batch_history AS ha
    ON ha.level = 'all_trips' AND ha.used_for_month = t.pickup_month
