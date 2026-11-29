-- Lab 6 Step 7: Quote-Log in data/quotes.duckdb (eigene DuckDB-Datei, nicht die Lake): eine Zeile je Quote.
-- Anfrage, die Features so, wie das Modell sie gesehen hat (JSON: Name -> Wert, in der Reihenfolge der Registry),
-- Fallback-Ebene von zone_pair_median, Vorhersage, Modell (Deployment, Run, sha256), Zeiten im Service bis zur Vorhersage.
-- Geschrieben von src/serve.py: log_quote(), synchron in jeder Anfrage. logged_at = echte Zeit (UTC) des Schreibens;
-- pickup_datetime = Buchungszeit des Szenarios (New Yorker Ortszeit).
-- Noch nicht im Log: die echte Dauer der Fahrt (erst am Ende der Fahrt bekannt; braucht das Monitoring, Lab 7).
CREATE TABLE IF NOT EXISTS quotes (
    logged_at TIMESTAMP, booking_id VARCHAR,
    pickup_datetime TIMESTAMP, pickup_location_id INTEGER, dropoff_location_id INTEGER, service_type VARCHAR,
    trip_distance DOUBLE, fare_type VARCHAR,
    features JSON, zone_pair_level VARCHAR,
    duration_min DOUBLE, arrival_time TIMESTAMP,
    deployment_id INTEGER, model_run INTEGER, model_sha256 VARCHAR, feature_snapshot BIGINT, bug VARCHAR,
    check_ms DOUBLE, features_ms DOUBLE, predict_ms DOUBLE, total_ms DOUBLE
);
