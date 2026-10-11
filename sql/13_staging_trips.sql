CREATE SCHEMA IF NOT EXISTS staging;

CREATE OR REPLACE VIEW staging.trips AS
SELECT *
FROM staging.yellow

UNION ALL

SELECT *
FROM staging.green;