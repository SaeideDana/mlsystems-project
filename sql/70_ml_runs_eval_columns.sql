-- Lab 6 Step 1: lake.ml.runs bekommt die Spalten für test-Auswertungen. Bisherige Runs bleiben unverändert und
-- bekommen eval_split = 'validation' (Default). Ein test-Run zeigt mit evaluated_run auf den Run, dessen Modell er
-- auswertet (kein neuer Fit). ADD COLUMN IF NOT EXISTS: ein zweiter Lauf ändert nichts.
ALTER TABLE lake.ml.runs ADD COLUMN IF NOT EXISTS eval_split VARCHAR DEFAULT 'validation';
ALTER TABLE lake.ml.runs ADD COLUMN IF NOT EXISTS evaluated_run INTEGER;
ALTER TABLE lake.ml.runs ADD COLUMN IF NOT EXISTS n_test BIGINT;
ALTER TABLE lake.ml.runs ADD COLUMN IF NOT EXISTS mae_test_min DOUBLE;
