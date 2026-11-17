-- Lab 3 Step 5: die aktuelle Regel (R2) als Modell. Wird von src/run_rule.py ausgeführt; {version} ist die Snapshot-ID,
-- die der Run ZUERST gelesen hat. Alle Daten kommen aus genau diesem Snapshot.
-- Gelesen werden die Basistabellen mit AT (VERSION => ...), nicht die Views clean.trips_model / clean.trips_split:
-- eine View mit AT liest die heutige View-Definition, die Tabellen mit AT dagegen genau den Stand des Snapshots.
-- Der Join mit clean.splits ist dieselbe Logik wie in sql/23_splits.sql (Pickup ab pickup_from, vor pickup_to).

-- Modell-Fahrten (ohne exclusion_reason) aus train und validation. test bleibt gesperrt: wird nicht einmal gelesen.
CREATE OR REPLACE TEMP TABLE run_data AS
SELECT
    t.service_type,
    t.pickup_location_id,
    t.dropoff_location_id,
    t.pickup_datetime,
    t.duration_min,
    COALESCE(t.pickup_borough, 'unbekannt') AS pickup_borough,
    CASE WHEN t.payment_type = 0 THEN 'Flex Fare' ELSE 'übrige Fahrten' END AS fahrtart,
    s.split
FROM lake.clean.trips AS t AT (VERSION => {version})
JOIN lake.clean.splits AS s AT (VERSION => {version})
    ON t.pickup_datetime >= s.pickup_from
   AND t.pickup_datetime <  s.pickup_to
WHERE t.exclusion_reason IS NULL
  AND s.split IN ('train', 'validation');

-- fit, nur auf train: Median-Dauer je Zonenpaar
CREATE OR REPLACE TEMP TABLE run_pair_medians AS
SELECT
    pickup_location_id,
    dropoff_location_id,
    MEDIAN(duration_min) AS pair_median
FROM run_data
WHERE split = 'train'
GROUP BY ALL;

-- predict auf validation: Zonenpaar-Median, für unbekannte Paare der globale Train-Median (Fallback)
CREATE OR REPLACE TEMP TABLE run_predictions AS
SELECT
    v.*,
    COALESCE(p.pair_median, g.global_median) AS prediction,
    p.pair_median IS NULL AS is_fallback
FROM run_data AS v
CROSS JOIN (
    SELECT MEDIAN(duration_min) AS global_median
    FROM run_data
    WHERE split = 'train'
) AS g
LEFT JOIN run_pair_medians AS p
    USING (pickup_location_id, dropoff_location_id)
WHERE v.split = 'validation';
