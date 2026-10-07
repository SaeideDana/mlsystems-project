-- Dimension: payment type code table (seeds/payment_type.csv)
CREATE OR REPLACE TABLE payment_type AS
SELECT payment_type_id, payment_type_name
FROM read_csv('seeds/payment_type.csv', header = true);
