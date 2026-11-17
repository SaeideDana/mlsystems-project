-- Lab 4 Step 1: Wetter je Stunde in New Yorker Ortszeit, beide Quellen in einer View (Spalte source).
-- raw.weather_observed / raw.weather_forecast kommen aus src/weather_etl.py (Zeit als Unix-Sekunden in GMT).
-- TLC-Zeitstempel sind New Yorker Ortszeit ohne Zone, darum: GMT -> TIMESTAMPTZ -> AT TIME ZONE 'America/New_York'.
-- Jan./Feb. 2026 haben keinen Sommerzeit-Wechsel (der ist am 8. März), also ist jede Ortszeit-Stunde eindeutig.
-- Kein Filter: die View enthält alle angefragten GMT-Stunden (2026-01-01 00:00 bis 2026-03-01 23:00 GMT),
-- also auch 5 Ortszeit-Stunden am 31. Dezember abends und den 1. März; die Features joinen nur die Pickup-Stunde.
CREATE SCHEMA IF NOT EXISTS staging;

CREATE OR REPLACE VIEW staging.weather_hourly AS
WITH both_sources AS (
    SELECT 'observed' AS source, * FROM raw.weather_observed
    UNION ALL BY NAME
    SELECT 'forecast' AS source, * FROM raw.weather_forecast
)
SELECT
    source,
    to_timestamp(time_unix) AT TIME ZONE 'America/New_York' AS hour_local,   -- TIMESTAMP, wie pickup_datetime
    to_timestamp(time_unix) AT TIME ZONE 'UTC'              AS hour_gmt,
    temperature_2m,      -- °C
    precipitation,       -- mm in der Stunde (Regen + Schnee als Wasser)
    rain,                -- mm
    snowfall,            -- cm
    wind_speed_10m       -- km/h
FROM both_sources;
