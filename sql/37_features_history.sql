-- Lab 4 Step 2 und 5, seit Lab 6 Step 3 eine Batch-Feature-Tabelle in der Lake (lake.features.history; vorher TEMP):
-- Statistiken aus dem VORMONAT für zone_pair_median, seine Fallbacks und die eigenen Features aus Step 5 (vier Ebenen).
-- Gelesen von sql/39_booking_features.sql (als batch_history), im Training und im Service (Lab 6).
-- Regel (AGENTS.md "Statistics from the past only", labs/lab4.md Step 2): eine Statistik über andere Fahrten kommt aus dem
-- Kalendermonat vor dem Pickup-Monat (Dezember für Januar, Januar für Februar), nie aus dem eigenen Monat.
-- Point-in-time: nur Modell-Fahrten, die VOR dem 1. des Folgemonats geendet haben; eine Fahrt, die am 31.12. um 23:50
-- beginnt und am 1.1. um 00:20 endet, war für eine Buchung am 1.1. um 00:10 noch nicht zu Ende (Dauer unbekannt).
-- used_for_month = Pickup-Monat, für den die Statistik benutzt wird (= Monat der Historie + 1 Monat).
-- Ebenen (Fallback, docs/design/lab4.md Entscheidung 3): zone_pair -> borough_pair -> all_trips;
-- zone_pair_band (Step 5): Zonenpaar UND Tageszeit-Spanne. Spannen (docs/design/lab4.md, Step 5), gleiche Grenzen wie in
-- sql/39_booking_features.sql: nacht 0–5, morgen 6–9, tag 10–14, rush 15–18, abend 19–23 Uhr (Pickup-Stunde).
-- Je Ebene: Median-Dauer (min), Median-Geschwindigkeit (mph = trip_distance / Dauer in Stunden), Anzahl Fahrten.
CREATE OR REPLACE TABLE lake.features.history AS
WITH history AS (
    SELECT
        date_trunc('month', pickup_datetime) + INTERVAL 1 MONTH AS used_for_month,
        pickup_location_id,
        dropoff_location_id,
        COALESCE(pickup_borough, 'unbekannt')  AS pickup_borough,
        COALESCE(dropoff_borough, 'unbekannt') AS dropoff_borough,
        CASE WHEN hour(pickup_datetime) <= 5  THEN 'nacht'
             WHEN hour(pickup_datetime) <= 9  THEN 'morgen'
             WHEN hour(pickup_datetime) <= 14 THEN 'tag'
             WHEN hour(pickup_datetime) <= 18 THEN 'rush'
             ELSE 'abend' END                  AS time_band,
        duration_min,
        trip_distance / (duration_min / 60.0)   AS speed_mph
    FROM lake.clean.trips
    WHERE exclusion_reason IS NULL
      AND dropoff_datetime < date_trunc('month', pickup_datetime) + INTERVAL 1 MONTH
)
SELECT 'zone_pair' AS level, used_for_month, pickup_location_id, dropoff_location_id,
       NULL AS pickup_borough, NULL AS dropoff_borough, NULL AS time_band,
       median(duration_min) AS median_min, median(speed_mph) AS median_speed_mph, count(*) AS n_trips
FROM history GROUP BY used_for_month, pickup_location_id, dropoff_location_id
UNION ALL
SELECT 'zone_pair_band', used_for_month, pickup_location_id, dropoff_location_id, NULL, NULL, time_band,
       median(duration_min), median(speed_mph), count(*)
FROM history GROUP BY used_for_month, pickup_location_id, dropoff_location_id, time_band
UNION ALL
SELECT 'borough_pair', used_for_month, NULL, NULL, pickup_borough, dropoff_borough, NULL,
       median(duration_min), median(speed_mph), count(*)
FROM history GROUP BY used_for_month, pickup_borough, dropoff_borough
UNION ALL
SELECT 'all_trips', used_for_month, NULL, NULL, NULL, NULL, NULL,
       median(duration_min), median(speed_mph), count(*)
FROM history GROUP BY used_for_month;
