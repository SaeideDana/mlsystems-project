-- Lab 3 Step 5 (erweitert in Lab 4): ein Datensatz je Run (data lineage). Geschrieben von src/run_rule.py und
-- src/train_forest.py: write_run_record(), in derselben Transaktion wie der Run (ein Snapshot mit Commit-Message).
-- IF NOT EXISTS: die Tabelle wächst mit jedem Run, frühere Runs bleiben stehen.
CREATE TABLE IF NOT EXISTS lake.ml.runs (
    run_id INTEGER, run_time TIMESTAMP, note VARCHAR,
    model VARCHAR, model_settings VARCHAR, features VARCHAR,
    snapshot_id BIGINT, git_commit VARCHAR, git_dirty BOOLEAN,
    split_definition VARCHAR, data_definition VARCHAR,
    n_train BIGINT, n_validation BIGINT, n_validation_fallback BIGINT,
    mae_validation_min DOUBLE
);
