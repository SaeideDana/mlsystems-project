-- Lab 4 Step 4, Leakage-Run D: wie Run A, aber das GEMESSENE Wetter (Archive API, observed) statt der Vorhersage.
-- Das gemessene Wetter einer Stunde ist erst Tage später bekannt, zur Buchungszeit gibt es nur die Vorhersage.
-- Join wie im Feature: über die Pickup-Stunde (Ortszeit). Nur für den Leakage-Run D. Ausgeführt von src/build_leakage.py.
CREATE SCHEMA IF NOT EXISTS lake.leakage;

CREATE OR REPLACE TABLE lake.leakage.trips_observed_weather AS
SELECT
    r.hour_of_day, r.day_of_week, r.is_rush_hour, r.is_federal_holiday, r.is_school_break,
    r.zone_pair_median, r.trip_distance, r.is_flex_fare,
    -- LEAKAGE: gemessenes Wetter statt Vorhersage
    w.temperature_2m AS observed_temperature_2m,
    w.precipitation  AS observed_precipitation,
    w.rain           AS observed_rain,
    w.snowfall       AS observed_snowfall,
    w.wind_speed_10m AS observed_wind_speed_10m,
    -- Label, Split, Slices
    r.duration_min, r.split, r.pickup_borough, r.service_type, r.fahrtart, r.zone_pair_level
FROM feature_rows AS r
LEFT JOIN staging.weather_hourly AS w
    ON w.source = 'observed' AND w.hour_local = r.pickup_hour;
