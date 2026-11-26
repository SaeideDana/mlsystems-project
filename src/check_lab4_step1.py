"""Lab 4 Step 1: Prüfungen für den Report (nur lesen, schreibt nichts).

A. December als History: geladene Zeilen, Pickup-Monate in den Dezember-Dateien
B. Splits vorher (Snapshot --before) und nachher (aktueller Snapshot): wie viele Fahrten kamen zu train?
C. Wetter: Stunden je Quelle, NULLs, erste/letzte Ortszeit-Stunde, Gitterpunkt
D. Alignment: nasseste Stunde im Februar (gemessen) und dieselbe Stunde ein und zwei Wochen vorher: Fahrten,
   Median-Geschwindigkeit (eine Woche vorher = Feiertag, darum zusätzlich zwei Wochen vorher); für test-Stunden nur
   die Zahl der Fahrten (test ist seit Lab 5 gesperrt)
E. Der 23. Februar: Fahrten je Tag und Wetter je Tag (beide Quellen)
F. Feiertage: raw.holidays je Kalender

Aufruf aus dem Projektordner, nach src/D5_ingest.py und src/weather_etl.py:
    uv run python src/check_lab4_step1.py --before 7
(--before: der letzte Snapshot VOR dem Laden von Dezember)
"""
import argparse
import os
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"

# Ein Ausdruck, überall gleich: Durchschnittsgeschwindigkeit einer Fahrt in mph (wie in Lab 2 und Regel over_80_mph)
SPEED_MPH = "trip_distance / (duration_min / 60.0)"


def parse_args() -> argparse.Namespace:
    """Parse the snapshot before December was loaded and the lake folder."""
    parser = argparse.ArgumentParser(description="Lab 4 Step 1 checks (read-only).")
    parser.add_argument("--before", type=int, required=True,
                        help="Snapshot ID before December was loaded (for the split comparison)")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR, help="DuckLake folder. Default: data/lake")
    return parser.parse_args()


def connect(lake_dir: str) -> duckdb.DuckDBPyConnection:
    """Warehouse and lake, both read-only, with the project resource limits."""
    con = duckdb.connect(str(ROOT / "warehouse.duckdb"), read_only=True)
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    con.execute("INSTALL ducklake")
    con.execute("LOAD ducklake")
    con.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/', READ_ONLY)")
    return con


def show(con: duckdb.DuckDBPyConnection, title: str, sql: str) -> None:
    """Print a title and the result of one query as a table."""
    print(f"\n=== {title}")
    con.sql(sql).show(max_width=200, max_rows=60)


def check_december(con: duckdb.DuckDBPyConnection) -> None:
    """A: rows in the December files and the pickup months inside them."""
    show(con, "A. Dezember-Dateien: Zeilen je Pickup-Monat (direkt aus den Parquet-Dateien)", """
        SELECT service, strftime(pickup, '%Y-%m') AS pickup_month, count(*) AS trips
        FROM (
            SELECT 'yellow' AS service, tpep_pickup_datetime AS pickup
            FROM read_parquet('data/raw/yellow_tripdata_2025-12.parquet')
            UNION ALL
            SELECT 'green', lpep_pickup_datetime
            FROM read_parquet('data/raw/green_tripdata_2025-12.parquet')
        )
        GROUP BY ALL ORDER BY service, pickup_month
    """)
    show(con, "A. lake.clean.trips heute: Fahrten je Pickup-Monat, davon Modell-Fahrten", """
        SELECT strftime(pickup_datetime, '%Y-%m') AS pickup_month,
               count(*) AS trips,
               count(*) FILTER (WHERE exclusion_reason IS NULL) AS model_trips
        FROM lake.clean.trips
        GROUP BY ALL ORDER BY pickup_month
    """)


def split_counts_sql(version: int) -> str:
    """Trips and model trips per split, read at one snapshot (same join as sql/23_splits.sql)."""
    return f"""
        SELECT COALESCE(s.split, '(kein Split)') AS split,
               count(*) AS trips,
               count(*) FILTER (WHERE t.exclusion_reason IS NULL) AS model_trips
        FROM lake.clean.trips AS t AT (VERSION => {version})
        LEFT JOIN lake.clean.splits AS s AT (VERSION => {version})
            ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
        GROUP BY ALL
    """


def check_splits(con: duckdb.DuckDBPyConnection, before: int) -> None:
    """B: rows per split before and after December was loaded."""
    after = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]
    show(con, f"B. Splits vorher (Snapshot {before}) und nachher (Snapshot {after})", f"""
        WITH vorher AS ({split_counts_sql(before)}), nachher AS ({split_counts_sql(after)})
        SELECT split,
               v.trips AS trips_vorher, n.trips AS trips_nachher, n.trips - v.trips AS diff_trips,
               v.model_trips AS model_vorher, n.model_trips AS model_nachher,
               n.model_trips - v.model_trips AS diff_model
        FROM nachher AS n FULL JOIN vorher AS v USING (split)
        ORDER BY CASE split WHEN 'train' THEN 1 WHEN 'validation' THEN 2 WHEN 'test' THEN 3 ELSE 4 END
    """)
    show(con, f"B. Ausschlussgründe vorher (Snapshot {before}) und nachher (Snapshot {after})", f"""
        WITH vorher AS (SELECT COALESCE(exclusion_reason, '(Modell-Fahrt)') AS exclusion_reason, count(*) AS n
                        FROM lake.clean.trips AT (VERSION => {before}) GROUP BY ALL),
             nachher AS (SELECT COALESCE(exclusion_reason, '(Modell-Fahrt)') AS exclusion_reason, count(*) AS n
                         FROM lake.clean.trips AT (VERSION => {after}) GROUP BY ALL)
        SELECT exclusion_reason,
               v.n AS vorher, n.n AS nachher, n.n - v.n AS diff
        FROM nachher AS n FULL JOIN vorher AS v USING (exclusion_reason)
        ORDER BY exclusion_reason <> '(Modell-Fahrt)', exclusion_reason
    """)


def check_weather(con: duckdb.DuckDBPyConnection) -> None:
    """C: hours per source, NULLs, first and last local hour, the grid point."""
    show(con, "C. Wetter je Quelle (Ortszeit; 59 Tage x 24 = 1,416 Stunden im Januar und Februar)", """
        SELECT source,
               count(*) AS hours_all_gmt,
               count(*) FILTER (WHERE hour_local >= '2026-01-01' AND hour_local < '2026-03-01') AS hours_jan_feb_local,
               count(*) FILTER (WHERE hour_local >= '2026-01-01' AND hour_local < '2026-03-01'
                                AND (temperature_2m IS NULL OR precipitation IS NULL OR rain IS NULL
                                     OR snowfall IS NULL OR wind_speed_10m IS NULL)) AS hours_with_nulls,
               min(hour_local) FILTER (WHERE hour_local >= '2026-01-01') AS first_hour_local,
               max(hour_local) FILTER (WHERE hour_local < '2026-03-01') AS last_hour_local,
               count(DISTINCT hour_local) = count(*) AS hours_unique
        FROM staging.weather_hourly
        GROUP BY source ORDER BY source
    """)
    show(con, "C. Gitterpunkt, den das Wettermodell benutzt hat (angefragt: 40.7812, -73.9665)", """
        SELECT source, grid_latitude, grid_longitude, grid_elevation_m FROM raw.weather_sources ORDER BY source
    """)


def check_alignment(con: duckdb.DuckDBPyConnection) -> None:
    """D: the wettest February hour (observed) and the same hour one (a holiday) and two weeks earlier: trips, median speed.

    Since Lab 5 the test split is locked (AGENTS.md: test rows only for a row count until Lab 6): for test hours this part
    counts trips and computes no speed (NULL); the speeds of 16 and 23 February in reports/lab4.md are from Lab 4.
    """
    show(con, "D. Nasseste Stunde im Februar (gemessen) und dieselbe Stunde ein und zwei Wochen vorher", f"""
        WITH wettest AS (
            SELECT hour_local
            FROM staging.weather_hourly
            WHERE source = 'observed' AND hour_local >= '2026-02-01' AND hour_local < '2026-03-01'
            ORDER BY precipitation DESC, hour_local
            LIMIT 1
        ),
        hours AS (
            SELECT 'nasseste Stunde' AS welche, hour_local FROM wettest
            UNION ALL
            SELECT 'eine Woche vorher', hour_local - INTERVAL 7 DAY FROM wettest
            UNION ALL
            SELECT 'zwei Wochen vorher', hour_local - INTERVAL 14 DAY FROM wettest
        ),
        weather AS (
            SELECT hour_local,
                   max(precipitation) FILTER (WHERE source = 'observed') AS precip_observed_mm,
                   max(precipitation) FILTER (WHERE source = 'forecast') AS precip_forecast_mm,
                   max(snowfall)      FILTER (WHERE source = 'observed') AS snow_observed_cm,
                   max(snowfall)      FILTER (WHERE source = 'forecast') AS snow_forecast_cm
            FROM staging.weather_hourly GROUP BY hour_local
        ),
        test_range AS (SELECT pickup_from, pickup_to FROM lake.clean.splits WHERE split = 'test')
        SELECT h.welche, h.hour_local, w.precip_observed_mm, w.precip_forecast_mm, w.snow_observed_cm,
               w.snow_forecast_cm,
               count(t.pickup_datetime) AS model_trips,
               round(median({SPEED_MPH}) FILTER (WHERE NOT h.is_test), 2) AS median_speed_mph,
               round(median({SPEED_MPH}) FILTER (WHERE NOT h.is_test) * 1.609344, 2) AS median_speed_kmh
        FROM (SELECT hours.*, hours.hour_local >= r.pickup_from AND hours.hour_local < r.pickup_to AS is_test
              FROM hours CROSS JOIN test_range AS r) AS h
        JOIN weather AS w USING (hour_local)
        LEFT JOIN lake.clean.trips AS t
            ON t.exclusion_reason IS NULL
           AND t.pickup_datetime >= h.hour_local AND t.pickup_datetime < h.hour_local + INTERVAL 1 HOUR
        GROUP BY h.welche, h.hour_local, h.is_test, w.precip_observed_mm, w.precip_forecast_mm, w.snow_observed_cm,
                 w.snow_forecast_cm
        ORDER BY h.hour_local DESC
    """)


def check_feb_23(con: duckdb.DuckDBPyConnection) -> None:
    """E: trips per day around February 23 and the daily weather of both sources."""
    show(con, "E. Fahrten je Tag (alle Fahrten in lake.clean.trips) und Wetter je Tag, 16. bis 27. Februar", """
        WITH trips AS (
            SELECT CAST(pickup_datetime AS DATE) AS day, count(*) AS trips
            FROM lake.clean.trips
            WHERE pickup_datetime >= '2026-02-16' AND pickup_datetime < '2026-02-28'
            GROUP BY ALL
        ),
        weather AS (
            SELECT CAST(hour_local AS DATE) AS day,
                   round(sum(snowfall)      FILTER (WHERE source = 'observed'), 1) AS snow_obs_cm,
                   round(sum(snowfall)      FILTER (WHERE source = 'forecast'), 1) AS snow_fc_cm,
                   round(sum(precipitation) FILTER (WHERE source = 'observed'), 1) AS precip_obs_mm,
                   round(sum(precipitation) FILTER (WHERE source = 'forecast'), 1) AS precip_fc_mm,
                   round(min(temperature_2m) FILTER (WHERE source = 'observed'), 1) AS temp_min_obs_c,
                   round(max(wind_speed_10m) FILTER (WHERE source = 'observed'), 1) AS wind_max_obs_kmh
            FROM staging.weather_hourly
            GROUP BY ALL
        )
        SELECT day, dayname(day) AS weekday, trips, w.* EXCLUDE (day)
        FROM trips JOIN weather AS w USING (day)
        ORDER BY day
    """)


def check_holidays(con: duckdb.DuckDBPyConnection) -> None:
    """F: raw.holidays exists, rows per calendar."""
    show(con, "F. raw.holidays je Kalender", """
        SELECT calendar, count(*) AS days, min(date) AS first_day, max(date) AS last_day
        FROM raw.holidays GROUP BY ALL ORDER BY calendar
    """)


def main() -> None:
    """Run all Step 1 checks and print them."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade sind relativ zum Projektordner
    con = connect(args.lake_dir)
    try:
        check_december(con)
        check_splits(con, args.before)
        check_weather(con)
        check_alignment(con)
        check_feb_23(con)
        check_holidays(con)
    finally:
        con.close()


if __name__ == "__main__":
    main()
