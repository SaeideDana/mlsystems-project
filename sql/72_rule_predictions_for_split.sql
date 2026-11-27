-- Lab 6 Step 1: die Regel aus Lab 3 (Median der Dauer je Zonenpaar, Fallback: Median aller Fahrten) für einen Split.
-- Mediane: train-Modell-Fahrten des Snapshots, den der Regel-Run gelesen hat ({rule_version}), wie
-- sql/30_run_rule_predictions.sql. Ausgewertet: Modell-Fahrten des Splits {split} im Snapshot {rows_version}.
-- Ergebnis: TEMP rule_pair_medians, rule_global_median und run_predictions (Spalten für sql/31_run_metrics.sql).
CREATE OR REPLACE TEMP TABLE rule_pair_medians AS
SELECT t.pickup_location_id, t.dropoff_location_id, MEDIAN(t.duration_min) AS median_min, count(*) AS n_trips
FROM lake.clean.trips AS t AT (VERSION => {rule_version})
JOIN lake.clean.splits AS s AT (VERSION => {rule_version})
    ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
WHERE t.exclusion_reason IS NULL AND s.split = 'train'
GROUP BY ALL;

CREATE OR REPLACE TEMP TABLE rule_global_median AS
SELECT MEDIAN(t.duration_min) AS median_min, count(*) AS n_trips
FROM lake.clean.trips AS t AT (VERSION => {rule_version})
JOIN lake.clean.splits AS s AT (VERSION => {rule_version})
    ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
WHERE t.exclusion_reason IS NULL AND s.split = 'train';

CREATE OR REPLACE TEMP TABLE run_predictions AS
SELECT
    COALESCE(p.median_min, g.median_min)                                     AS prediction,
    p.median_min IS NULL                                                     AS is_fallback,
    t.duration_min,
    t.trip_distance,
    COALESCE(t.pickup_borough, 'unbekannt')                                  AS pickup_borough,
    t.service_type,
    CASE WHEN t.payment_type = 0 THEN 'Flex Fare' ELSE 'übrige Fahrten' END AS fahrtart
FROM lake.clean.trips AS t AT (VERSION => {rows_version})
JOIN lake.clean.splits AS s AT (VERSION => {rows_version})
    ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
CROSS JOIN rule_global_median AS g
LEFT JOIN rule_pair_medians AS p USING (pickup_location_id, dropoff_location_id)
WHERE t.exclusion_reason IS NULL AND s.split = '{split}';
