-- Lab 3 Step 5: Metriken eines Runs auf validation, gesamt und je Pflicht-Slice (Decision table Zeile 13 in reports/lab2.md).
-- Liest run_predictions aus sql/30_run_rule_predictions.sql. Fehler = Vorhersage − Ist (negativ = Dauer zu kurz geschätzt).
-- mae_usd: 0.70 $ pro Minute (labs/project-brief.md).
CREATE OR REPLACE TEMP TABLE run_metrics AS
WITH slices AS (
    SELECT 'alle' AS slice_type, 'alle Validation-Fahrten' AS slice, prediction, duration_min FROM run_predictions
    UNION ALL
    SELECT 'pickup_borough', pickup_borough, prediction, duration_min FROM run_predictions
    UNION ALL
    SELECT 'service_type', service_type, prediction, duration_min FROM run_predictions
    UNION ALL
    SELECT 'fahrtart', fahrtart, prediction, duration_min FROM run_predictions
)
SELECT
    slice_type,
    slice,
    COUNT(*)                                  AS n,
    AVG(ABS(prediction - duration_min))       AS mae_min,
    AVG(ABS(prediction - duration_min)) * 0.70 AS mae_usd,
    AVG(prediction - duration_min)            AS mean_error_min
FROM slices
GROUP BY slice_type, slice;
