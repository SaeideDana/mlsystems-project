-- Lab 3: die einzige Definition der Splits (labs/lab3.md, Step 4). Gleich für alle Paare, nach Pickup-Zeit, nie zufällig.
-- Jede Auswertung und jeder Run liest die Splits von hier (lake.clean.splits bzw. lake.clean.trips_split).
-- pickup_from ist inklusiv, pickup_to exklusiv. Fahrten außerhalb aller Bereiche (z. B. Dezember) haben split = NULL.
CREATE SCHEMA IF NOT EXISTS lake.clean;

CREATE OR REPLACE TABLE lake.clean.splits AS
SELECT
    split,
    CAST(pickup_from AS TIMESTAMP) AS pickup_from,
    CAST(pickup_to   AS TIMESTAMP) AS pickup_to,
    used_for
FROM (
    VALUES
        ('train',      '2026-01-01', '2026-02-01', 'fitting (heute: Mediane je Zonenpaar)'),
        ('validation', '2026-02-01', '2026-02-15', 'Modelle und Entscheidungen vergleichen'),
        ('test',       '2026-02-15', '2026-03-01', 'gesperrt: nur zählen, keine Metriken bis zum Modell-Lab')
) AS s (split, pickup_from, pickup_to, used_for);

-- Modell-Fahrten (ohne exclusion_reason) mit ihrem Split
CREATE OR REPLACE VIEW lake.clean.trips_split AS
SELECT
    t.*,
    s.split
FROM lake.clean.trips_model AS t
LEFT JOIN lake.clean.splits AS s
    ON t.pickup_datetime >= s.pickup_from
   AND t.pickup_datetime <  s.pickup_to;
