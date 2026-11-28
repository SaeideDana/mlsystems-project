-- Lab 6 Step 3: Batch-Feature-Tabelle Kalender, ein Datum je Zeile (aus raw.holidays, seeds/holidays.csv).
-- is_federal_holiday / is_school_break = 1, wenn das Datum im Kalender 'federal' bzw. 'nyc_schools' steht; Daten, die nur
-- in 'ny_state' stehen, haben beide Flags 0 (ny_state ist kein Feature, docs/design/lab4.md Entscheidung 2).
-- Gelesen von sql/39_booking_features.sql (als batch_calendar); ein Datum, das hier fehlt, ist kein Feiertag.
CREATE SCHEMA IF NOT EXISTS lake.features;

CREATE OR REPLACE TABLE lake.features.calendar AS
SELECT
    date,
    CAST(bool_or(calendar = 'federal') AS INTEGER)     AS is_federal_holiday,
    CAST(bool_or(calendar = 'nyc_schools') AS INTEGER) AS is_school_break
FROM raw.holidays
GROUP BY date;
