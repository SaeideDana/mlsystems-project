-- Lab 3 Step 5: Metriken je Run und Slice (aus der TEMP-Tabelle run_metrics, sql/31_run_metrics.sql).
-- Geschrieben von src/run_rule.py und src/train_forest.py: write_run_record(), im selben Snapshot wie der Run.
CREATE TABLE IF NOT EXISTS lake.ml.run_metrics (
    run_id INTEGER, split VARCHAR, slice_type VARCHAR, slice VARCHAR,
    n BIGINT, mae_min DOUBLE, mae_usd DOUBLE, mean_error_min DOUBLE
);
