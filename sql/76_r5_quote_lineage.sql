-- Lab 6 Step 2 / Step 7, R5: Welches Modell und welche Trainingsdaten haben die Quote für eine Buchung gemacht?
-- Liest das Quote-Log (qlog = data/quotes.duckdb, read-only) und die Lake (Registry und Run-Datensatz).
-- Parameter: die booking_id (z. B. eine Buchung am 20. Februar). Ausgeführt von src/which_model.py.
-- Kette: Quote (Log) -> Deployment (Registry: Modelldatei, sha256, Feature-Snapshot, Zeitraum) -> Run (Trainings-Snapshot,
-- git commit, Daten- und Split-Definition) -> die Trainingsdaten = lake.features.trips AT (VERSION => training_snapshot).
SELECT
    q.booking_id,
    q.pickup_datetime,
    q.duration_min                           AS quoted_min,
    q.logged_at,
    d.deployment_id,
    d.status,
    d.serving_from,
    d.serving_to,
    q.pickup_datetime >= d.serving_from
      AND (d.serving_to IS NULL OR q.pickup_datetime < d.serving_to) AS in_serving_period,
    d.run_id                                 AS model_run,
    d.model,
    d.model_file,
    d.model_sha256,
    q.model_sha256 = d.model_sha256          AS same_model_file,
    d.feature_snapshot                       AS batch_feature_snapshot,
    r.snapshot_id                            AS training_snapshot,
    r.git_commit,
    r.git_dirty,
    r.data_definition,
    r.split_definition,
    r.n_train
FROM qlog.quotes AS q
JOIN lake.ml.model_registry AS d ON d.deployment_id = q.deployment_id
JOIN lake.ml.runs AS r ON r.run_id = d.run_id
WHERE q.booking_id = ?
ORDER BY q.logged_at;
