-- Lab 4 Step 2: Statistiken aus dem VORMONAT für zone_pair_median und seine Fallbacks (eine TEMP-Tabelle, drei Ebenen).
-- Regel (AGENTS.md "Statistics from the past only", labs/lab4.md Step 2): eine Statistik über andere Fahrten kommt aus dem
-- Kalendermonat vor dem Pickup-Monat (Dezember für Januar, Januar für Februar), nie aus dem eigenen Monat.
-- Point-in-time: nur Modell-Fahrten, die VOR dem 1. des Folgemonats geendet haben; eine Fahrt, die am 31.12. um 23:50
-- beginnt und am 1.1. um 00:20 endet, war für eine Buchung am 1.1. um 00:10 noch nicht zu Ende (Dauer unbekannt).
-- used_for_month = Pickup-Monat, für den die Statistik benutzt wird (= Monat der Historie + 1 Monat).
-- Ebenen (Fallback, docs/design/lab4.md Entscheidung 3): 1 zone_pair -> 2 borough_pair -> 3 all_trips.
CREATE OR REPLACE TEMP TABLE feature_history AS
WITH history AS (
    SELECT
        date_trunc('month', pickup_datetime) + INTERVAL 1 MONTH AS used_for_month,
        pickup_location_id,
        dropoff_location_id,
        COALESCE(pickup_borough, 'unbekannt')  AS pickup_borough,
        COALESCE(dropoff_borough, 'unbekannt') AS dropoff_borough,
        duration_min
    FROM lake.clean.trips
    WHERE exclusion_reason IS NULL
      AND dropoff_datetime < date_trunc('month', pickup_datetime) + INTERVAL 1 MONTH
)
SELECT 'zone_pair' AS level, used_for_month, pickup_location_id, dropoff_location_id,
       NULL AS pickup_borough, NULL AS dropoff_borough,
       median(duration_min) AS median_min, count(*) AS n_trips
FROM history GROUP BY used_for_month, pickup_location_id, dropoff_location_id
UNION ALL
SELECT 'borough_pair', used_for_month, NULL, NULL, pickup_borough, dropoff_borough,
       median(duration_min), count(*)
FROM history GROUP BY used_for_month, pickup_borough, dropoff_borough
UNION ALL
SELECT 'all_trips', used_for_month, NULL, NULL, NULL, NULL,
       median(duration_min), count(*)
FROM history GROUP BY used_for_month;
