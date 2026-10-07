-- Dimension: TLC taxi zones (lookup table, 265 rows)
CREATE OR REPLACE TABLE zones AS
SELECT LocationID, Borough, Zone, service_zone
FROM read_csv('data/taxi_zone_lookup.csv', header = true);
