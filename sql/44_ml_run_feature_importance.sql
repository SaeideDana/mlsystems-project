-- Lab 4 Step 4: permutation importance je Run und Feature (src/train_forest.py --importance N), im selben Snapshot wie der Run.
CREATE TABLE IF NOT EXISTS lake.ml.run_feature_importance (
    run_id INTEGER, feature VARCHAR, importance_mae_min DOUBLE, importance_std_min DOUBLE,
    n_validation_sample BIGINT, n_repeats INTEGER
);
