-- Lab 5 Step 1: Kosten je Run (Fit-Zeit, Spitzenspeicher, Modelldatei, Zeit für eine Quote), geschrieben von
-- src/train_model.py: cost_writer(), im selben Snapshot wie der Run.
CREATE TABLE IF NOT EXISTS lake.ml.run_costs (
    run_id INTEGER, fit_seconds DOUBLE, peak_memory_mb DOUBLE, model_file_mb DOUBLE, model_path VARCHAR,
    quote_median_ms DOUBLE, quote_p95_ms DOUBLE, n_quotes INTEGER, threads INTEGER
);
