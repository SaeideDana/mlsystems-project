-- Lab 6 Step 3: Batch-Feature-Tabelle Zonen: Borough je TLC-Zone (aus raw.zones, wie sql/21_clean_trips.sql).
-- Gelesen von sql/39_booking_features.sql (als batch_zones): eine Buchung bringt nur die Zonen-IDs mit, der Borough
-- (für den Fallback Borough-Paar) kommt von hier. Eine Zone, die hier fehlt, hat den Borough 'unbekannt'.
CREATE SCHEMA IF NOT EXISTS lake.features;

CREATE OR REPLACE TABLE lake.features.zones AS
SELECT CAST(LocationID AS INTEGER) AS location_id, Borough AS borough
FROM raw.zones;
