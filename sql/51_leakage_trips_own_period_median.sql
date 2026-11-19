-- Lab 4 Step 4, Leakage-Run C: wie Run A, aber zone_pair_median aus dem EIGENEN Zeitraum der Fahrt
-- (own_period_history, sql/43) statt aus dem Kalendermonat davor. Alle anderen Spalten wie in lake.features.trips.
-- Nur für den Leakage-Run C; nie in lake.features.*. Ausgeführt von src/build_leakage.py.
CREATE SCHEMA IF NOT EXISTS lake.leakage;

CREATE OR REPLACE TABLE lake.leakage.trips_own_period_median AS
SELECT
    r.hour_of_day, r.day_of_week, r.is_rush_hour, r.is_federal_holiday, r.is_school_break,
    -- LEAKAGE: Median über den eigenen Zeitraum (enthält die Fahrt selbst und spätere Fahrten)
    COALESCE(op.median_min, ob.median_min, oa.median_min) AS zone_pair_median,
    r.trip_distance, r.is_flex_fare,
    r.forecast_temperature_2m, r.forecast_precipitation, r.forecast_rain, r.forecast_snowfall, r.forecast_wind_speed_10m,
    -- Label, Split, Slices (zone_pair_level hier: Ebene im eigenen Zeitraum)
    r.duration_min, r.split, r.pickup_borough, r.service_type, r.fahrtart,
    CASE WHEN op.median_min IS NOT NULL THEN 'zone_pair'
         WHEN ob.median_min IS NOT NULL THEN 'borough_pair'
         ELSE 'all_trips' END AS zone_pair_level
FROM feature_rows AS r
LEFT JOIN own_period_history AS op
    ON op.level = 'zone_pair' AND op.split = r.split
   AND op.pickup_location_id = r.pickup_location_id AND op.dropoff_location_id = r.dropoff_location_id
LEFT JOIN own_period_history AS ob
    ON ob.level = 'borough_pair' AND ob.split = r.split
   AND ob.pickup_borough = r.pickup_borough AND ob.dropoff_borough = r.dropoff_borough
LEFT JOIN own_period_history AS oa
    ON oa.level = 'all_trips' AND oa.split = r.split;
