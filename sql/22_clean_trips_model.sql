-- Lab 3: clean.trips_model = die Fahrten, aus denen ein Modell lernen und auf denen es ausgewertet werden darf.
-- Das sind alle Fahrten von clean.trips ohne exclusion_reason (sql/21_clean_trips.sql).
CREATE SCHEMA IF NOT EXISTS clean;

CREATE OR REPLACE VIEW clean.trips_model AS
SELECT *
FROM clean.trips
WHERE exclusion_reason IS NULL;
