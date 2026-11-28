-- Lab 6 Step 3: die Feature-Zeilen des Trainings = Ergebnis von sql/39_booking_features.sql (TEMP-View booking_features,
-- angelegt von src/build_features.py: create_feature_views()) zusammen mit Label, Split und Slices der Fahrt (training_trips,
-- sql/38). Die Feature-Werte kommen NUR aus sql/39; training_trips liefert nur Spalten, die keine Features sind
-- (Label, Split, Slices und die Spalten für die Leakage-Tabellen, sql/43 und sql/50 bis sql/52).
-- TEMP-View: lebt nur in der Verbindung von src/build_features.py bzw. src/build_leakage.py.
CREATE OR REPLACE TEMP VIEW feature_rows AS
SELECT
    b.* EXCLUDE (request_id),
    t.trip_id,
    t.duration_min,
    t.split,
    t.pickup_borough,
    t.service_type,
    t.fahrtart,
    t.pickup_location_id,
    t.dropoff_location_id,
    t.dropoff_borough,
    t.pickup_hour,
    t.fare_amount
FROM booking_features AS b
JOIN training_trips AS t ON t.trip_id = b.request_id;
