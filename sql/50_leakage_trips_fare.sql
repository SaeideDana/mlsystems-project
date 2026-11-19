-- Lab 4 Step 4, Leakage-Run B: die 13 Booking-time-Features von Run A PLUS fare_amount.
-- fare_amount wird erst am Ende der Fahrt vom Taxameter berechnet: zur Buchungszeit unbekannt = data leakage.
-- Nur für den Leakage-Run B (labs/lab4.md Step 4); nie in lake.features.*. Ausgeführt von src/build_leakage.py.
CREATE SCHEMA IF NOT EXISTS lake.leakage;

CREATE OR REPLACE TABLE lake.leakage.trips_fare AS
SELECT
    -- die 13 Features von Run A (gleiche Werte wie lake.features.trips)
    hour_of_day, day_of_week, is_rush_hour, is_federal_holiday, is_school_break,
    zone_pair_median, trip_distance, is_flex_fare,
    forecast_temperature_2m, forecast_precipitation, forecast_rain, forecast_snowfall, forecast_wind_speed_10m,
    -- LEAKAGE: am Ende der Fahrt gemessen
    fare_amount,
    -- Label, Split, Slices
    duration_min, split, pickup_borough, service_type, fahrtart, zone_pair_level
FROM feature_rows;
