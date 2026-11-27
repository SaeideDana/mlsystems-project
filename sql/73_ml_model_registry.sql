-- Lab 6 Step 2: Model registry, eine Zeile je Deployment (AGENTS.md "Deployment"). Genau eine Zeile hat
-- status = 'serving'; ein neues Deployment setzt die vorige auf 'retired' (src/register_model.py, eine Transaktion).
-- serving_from / serving_to: Zeiten des Szenarios (Buchungszeit, New Yorker Ortszeit);
-- registered_at / retired_at: echte Zeiten, zu denen die Zeile geschrieben bzw. beendet wurde.
CREATE TABLE IF NOT EXISTS lake.ml.model_registry (
    deployment_id INTEGER, run_id INTEGER, model VARCHAR, model_file VARCHAR, model_sha256 VARCHAR,
    training_snapshot BIGINT, feature_snapshot BIGINT, features VARCHAR,
    mae_validation_min DOUBLE, test_run INTEGER, mae_test_min DOUBLE,
    status VARCHAR, serving_from TIMESTAMP, serving_to TIMESTAMP,
    registered_at TIMESTAMP, retired_at TIMESTAMP, note VARCHAR
);
