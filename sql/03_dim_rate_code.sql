-- Dimension: rate code table (seeds/rate_code.csv)
CREATE OR REPLACE TABLE rate_code AS
SELECT rate_code_id, rate_code_name
FROM read_csv('seeds/rate_code.csv', header = true);
