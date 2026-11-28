-- Lab 6 Step 3: Batch-Feature-Tabelle Wetter-Vorhersage je Stunde in New Yorker Ortszeit (aus staging.weather_hourly,
-- source = 'forecast'; sql/14_staging_weather.sql). Das gemessene Wetter (observed) ist kein Feature.
-- Gelesen von sql/39_booking_features.sql (als batch_weather_forecast) über die Pickup-Stunde.
CREATE SCHEMA IF NOT EXISTS lake.features;

CREATE OR REPLACE TABLE lake.features.weather_forecast AS
SELECT hour_local, temperature_2m, precipitation, rain, snowfall, wind_speed_10m
FROM staging.weather_hourly
WHERE source = 'forecast';
