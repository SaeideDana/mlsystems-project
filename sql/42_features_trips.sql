-- Lab 4 Step 2: die Feature-Tabelle lake.features.trips. Explizite Spaltenliste = genau die Allow-List in
-- docs/design/lab4.md, dazu Label, Split und Slice-Spalten. Kein SELECT *. tests/test_feature_allowlist.py prüft das.
-- Feature-Werte: sql/39_booking_features.sql über requests (Lab 6 Step 3); Zeilen mit Label, Split und Slices:
-- TEMP-View feature_rows (sql/40_feature_rows.sql); hier nur die explizite Auswahl der Spalten.
-- Ausgeführt von src/build_features.py nach sql/34 bis sql/40, in einer Transaktion.
--
-- Dokumentation (src/doc_features.py liest diese Zeilen und schreibt die Feature-Tabelle in docs/architecture.md):
-- @feature hour_of_day | pickup_datetime | bei der Buchung | pro Zeile
-- @feature day_of_week | pickup_datetime | bei der Buchung | pro Zeile
-- @feature is_rush_hour | pickup_datetime, lake.features.calendar (federal) | bei der Buchung | pro Zeile
-- @feature is_federal_holiday | pickup_datetime, lake.features.calendar (federal) | bei der Buchung (Kalender steht vorher fest) | pro Zeile
-- @feature is_school_break | pickup_datetime, lake.features.calendar (nyc_schools) | bei der Buchung (Kalender steht vorher fest) | pro Zeile
-- @feature zone_pair_median | pickup_location_id, dropoff_location_id, Borough aus lake.features.zones; lake.features.history (duration_min anderer Fahrten) | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (Fallback: Borough-Paar, dann alle)
-- @feature trip_distance | trip_distance der Buchung (im Training: Taxameter, Stellvertreter für die geplante Route) | bei der Buchung (Annahme) | pro Zeile
-- @feature is_flex_fare | fare_type der Buchung ('flex'; im Training aus payment_type = 0) | bei der Buchung | pro Zeile
-- @feature forecast_temperature_2m | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature forecast_precipitation | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature forecast_rain | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature forecast_snowfall | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature forecast_wind_speed_10m | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde)
-- @feature zone_pair_hour_median | duration_min anderer Fahrten, Zonenpaar und Tageszeit-Spanne (nacht/morgen/tag/rush/abend) | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (Fallback: zone_pair_median)
-- @feature zone_pair_median_speed | trip_distance / Dauer anderer Fahrten, Zonenpaar | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (Fallback: Borough-Paar, dann alle)
-- @feature zone_pair_trip_count | Anzahl anderer Fahrten, Zonenpaar | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (0, wenn keine)
CREATE SCHEMA IF NOT EXISTS lake.features;

CREATE OR REPLACE TABLE lake.features.trips AS
SELECT
    -- Schlüssel (kein Feature): trip_id aus sql/38_training_requests.sql
    trip_id,
    -- Features (Allow-List, docs/design/lab4.md)
    hour_of_day,
    day_of_week,
    is_rush_hour,
    is_federal_holiday,
    is_school_break,
    zone_pair_median,
    trip_distance,
    is_flex_fare,
    forecast_temperature_2m,
    forecast_precipitation,
    forecast_rain,
    forecast_snowfall,
    forecast_wind_speed_10m,
    -- Eigene Features (Step 5)
    zone_pair_hour_median,
    zone_pair_median_speed,
    zone_pair_trip_count,
    -- Label
    duration_min,
    -- Split
    split,
    -- Slices (kein Feature): Borough, Taxi-Typ, Fahrtart, Fallback-Ebene von zone_pair_median
    pickup_borough,
    service_type,
    fahrtart,
    zone_pair_level
FROM feature_rows;
