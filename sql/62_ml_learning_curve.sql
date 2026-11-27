-- Lab 5 Step 3: Punkte der Learning curve (Größe des train-Samples, validation-MAE), geschrieben von
-- src/learning_curve.py: record_curve(), alle Punkte einer Kurve in einem Snapshot.
CREATE TABLE IF NOT EXISTS lake.ml.learning_curve (
    study_name VARCHAR, curve_time TIMESTAMP, snapshot_id BIGINT, git_commit VARCHAR, git_dirty BOOLEAN,
    settings VARCHAR, features VARCHAR, n_train BIGINT, train_definition VARCHAR, n_validation BIGINT,
    mae_validation_min DOUBLE, fit_seconds DOUBLE
);
