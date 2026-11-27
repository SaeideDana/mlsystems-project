-- Lab 5 Step 2: ein Datensatz je Optuna-Trial (Snapshot, git commit, Parameter, validation-MAE), geschrieben von
-- src/tune_hgb.py: record_trial(), ein Snapshot je Trial.
CREATE TABLE IF NOT EXISTS lake.ml.tuning_trials (
    study_name VARCHAR, trial_number INTEGER, trial_time TIMESTAMP, sampler VARCHAR,
    snapshot_id BIGINT, git_commit VARCHAR, git_dirty BOOLEAN, features VARCHAR,
    n_train_sample BIGINT, train_sample VARCHAR, n_validation BIGINT,
    fixed_settings VARCHAR, params VARCHAR, mae_validation_min DOUBLE, fit_seconds DOUBLE
);
