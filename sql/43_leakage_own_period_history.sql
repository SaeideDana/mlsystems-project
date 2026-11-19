-- Lab 4 Step 4, Leakage-Run C: zone_pair_median aus dem EIGENEN Zeitraum der Fahrt (absichtlich falsch, nur für Run C).
-- Eigener Zeitraum = der Split der Fahrt: train = Januar, validation = 1. bis 14. Februar, test = 15. bis 28. Februar.
-- Das enthält die Fahrt selbst und alle Fahrten NACH ihr (kein "dropoff vor Pickup"): genau das Leck, das Run C misst.
-- Gleicher Fallback wie im richtigen Feature: Zonenpaar -> Borough-Paar -> alle Fahrten (des eigenen Zeitraums).
-- TEMP-Tabelle aus feature_rows (sql/41_feature_rows.sql); ausgeführt von src/build_leakage.py.
CREATE OR REPLACE TEMP TABLE own_period_history AS
SELECT 'zone_pair' AS level, split, pickup_location_id, dropoff_location_id,
       NULL AS pickup_borough, NULL AS dropoff_borough, median(duration_min) AS median_min
FROM feature_rows GROUP BY split, pickup_location_id, dropoff_location_id
UNION ALL
SELECT 'borough_pair', split, NULL, NULL, pickup_borough, dropoff_borough, median(duration_min)
FROM feature_rows GROUP BY split, pickup_borough, dropoff_borough
UNION ALL
SELECT 'all_trips', split, NULL, NULL, NULL, NULL, median(duration_min)
FROM feature_rows GROUP BY split;
