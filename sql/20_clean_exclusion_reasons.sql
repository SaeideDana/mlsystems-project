-- Lab 3: Liste der exclusion_reasons (docs/design/lab3.md).
-- Eine Zeile pro Regel: Reihenfolge (first match wins), Typ (Label-Qualität oder Scope)
-- und die Zeile der Decision table in reports/lab2.md, aus der die Regel kommt.
-- Liegt in DuckLake (lake.clean); läuft in derselben Transaktion wie sql/21 und sql/22 (src/D5_ingest.py: write_clean_layer_to_lake()).
CREATE SCHEMA IF NOT EXISTS lake.clean;

CREATE OR REPLACE TABLE lake.clean.exclusion_reasons AS
SELECT *
FROM (
    VALUES
        (1, 'pickup_outside_months', 'scope',         2, 'Pickup-Monat gehört nicht zu den geladenen Monaten'),
        (2, 'vendor_helix',          'label_quality', 3, 'vendor_id = 7 (Helix): Gerät misst die Dauer falsch'),
        (3, 'under_1_minute',        'label_quality', 4, 'Dauer unter 1 Minute'),
        -- Audit drill (Lab 3 Step 6): Grenze von 180 auf 120 Minuten gesenkt, nahe am 99.9-%-Quantil (126 min)
        (4, 'over_120_minutes',      'label_quality', 5, 'Dauer über 120 Minuten'),
        (5, 'over_80_mph',           'label_quality', 6, 'trip_distance / Dauer in Stunden über 80 mph'),
        (6, 'negotiated_fare',       'scope',         9, 'rate_code_id = 5: Preis wird nicht nach der Zeit berechnet')
) AS reasons (rule_order, exclusion_reason, reason_type, decision_table_row, description);
