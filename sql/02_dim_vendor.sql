-- Dimension: vendor code table (seeds/vendor.csv)
CREATE OR REPLACE TABLE vendor AS
SELECT vendor_id, vendor_name
FROM read_csv('seeds/vendor.csv', header = true);
