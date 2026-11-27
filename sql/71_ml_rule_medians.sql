-- Lab 6 Step 1: die Mediane der Regel, mit denen sie auf test ausgewertet wurde (Run 2 hatte sie nicht gespeichert).
-- level 'zone_pair' = Median je Zonenpaar, 'all_trips' = Median aller train-Fahrten (Fallback, ohne Zonen).
-- Geschrieben von src/eval_test.py im selben Snapshot wie der test-Run der Regel.
CREATE TABLE IF NOT EXISTS lake.ml.rule_medians (
    run_id INTEGER, rule_run INTEGER, rule_snapshot BIGINT, level VARCHAR,
    pickup_location_id INTEGER, dropoff_location_id INTEGER, median_min DOUBLE, n_trips BIGINT
);
