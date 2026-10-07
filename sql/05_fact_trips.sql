-- Fact table: one row per yellow taxi trip, January 2026.
-- Loaded 1:1 from the downloaded Parquet (ELT: no filtering, no casting).
CREATE OR REPLACE TABLE trips AS
SELECT *
FROM read_parquet('data/yellow_tripdata_2026-01.parquet');
