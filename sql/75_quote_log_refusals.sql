-- Lab 6 Step 7: abgelehnte Anfragen (HTTP 422) in data/quotes.duckdb, eine Zeile je Ablehnung: echte Zeit, die Anfrage
-- so, wie sie kam (JSON), der Grund und das Modell, das gerade dient. Geschrieben von src/serve.py: log_refusal().
CREATE TABLE IF NOT EXISTS refusals (
    logged_at TIMESTAMP, booking_id VARCHAR, request JSON, reason VARCHAR, deployment_id INTEGER, model_run INTEGER
);
