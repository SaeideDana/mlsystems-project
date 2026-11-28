-- Lab 6 Step 3: die Buchungen des Trainings. training_trips = alle Modell-Fahrten mit Split (wie bisher in Lab 4), mit
-- Label, Slices und den Spalten für die Leakage-Tabellen; requests = NUR die Buchungsspalten davon (dieselbe Form wie
-- eine Anfrage an den Service, src/serve.py). sql/39_booking_features.sql liest nur requests.
-- trip_id: fortlaufende Nummer in derselben festen Reihenfolge wie in Lab 4/5 (Schlüssel, kein Feature). Fahrten, die in
-- allen Sortierspalten gleich sind, sind in allen Spalten hier gleich; welche Nummer welche bekommt, ist darum egal.
-- TEMP-View (keine Tabelle): wird beim Bauen gelesen, nicht im Speicher gehalten (Speichergrenze 3 GB).
-- fare_type: 'flex' bei payment_type = 0 (Flex Fare), sonst 'meter' (auch bei payment_type NULL).
CREATE OR REPLACE TEMP VIEW training_trips AS
SELECT
    row_number() OVER (ORDER BY t.pickup_datetime, t.service_type, t.pickup_location_id, t.dropoff_location_id,
                                t.trip_distance, t.duration_min, t.payment_type, t.fare_amount) AS trip_id,
    t.pickup_datetime,
    t.pickup_location_id,
    t.dropoff_location_id,
    t.service_type,
    t.trip_distance,
    CASE WHEN t.payment_type = 0 THEN 'flex' ELSE 'meter' END                AS fare_type,
    -- Label, Split, Slices (kein Feature)
    t.duration_min,
    s.split,
    COALESCE(t.pickup_borough, 'unbekannt')                                  AS pickup_borough,
    CASE WHEN t.payment_type = 0 THEN 'Flex Fare' ELSE 'übrige Fahrten' END AS fahrtart,
    -- nur für die Leakage-Tabellen (sql/43, sql/50 bis sql/52)
    COALESCE(t.dropoff_borough, 'unbekannt')                                 AS dropoff_borough,
    date_trunc('hour', t.pickup_datetime)                                    AS pickup_hour,
    t.fare_amount
FROM lake.clean.trips AS t
JOIN lake.clean.splits AS s
    ON t.pickup_datetime >= s.pickup_from
   AND t.pickup_datetime <  s.pickup_to
WHERE t.exclusion_reason IS NULL;

CREATE OR REPLACE TEMP VIEW requests AS
SELECT trip_id AS request_id, pickup_datetime, pickup_location_id, dropoff_location_id, service_type, trip_distance,
       fare_type
FROM training_trips;
