"""Lab 4 Step 2: baut die Feature-Tabelle lake.features.trips in EINER Transaktion (= ein Snapshot mit Commit-Message).

Liest lake.clean.trips und lake.clean.splits (DuckLake) sowie raw.holidays und staging.weather_hourly (warehouse.duckdb).
SQL: sql/40_feature_history.sql (Statistiken aus dem Vormonat), sql/41_feature_rows.sql (TEMP: Zeilen und Berechnung),
sql/42_features_trips.sql (die Tabelle, explizite Spaltenliste).
Danach prüft es: Zeilen je Split = Modell-Fahrten je Split, NULLs je Feature und Split, Fallback-Ebene je Split.

Aufruf aus dem Projektordner, nach src/D5_ingest.py und src/weather_etl.py:
    uv run python src/build_features.py --commit-message "build features: + 3 eigene Features aus Step 5 (docs/design/lab4.md)"
    Run E1: uv run python src/train_forest.py --note "run E1: A + zone_pair_hour_median" --features "$A,zone_pair_hour_median"
    Run E2: uv run python src/train_forest.py --note "run E2: A + zone_pair_median_speed" --features "$A,zone_pair_median_speed"
    Run E3: uv run python src/train_forest.py --note "run E3: A + zone_pair_trip_count" --features "$A,zone_pair_trip_count"
    $A = die 13 Features von Run A:
    A="hour_of_day,day_of_week,is_rush_hour,is_federal_holiday,is_school_break,zone_pair_median,trip_distance,is_flex_fare,forecast_temperature_2m,forecast_precipitation,forecast_rain,forecast_snowfall,forecast_wind_speed_10m"
"""
import argparse
import os
import subprocess
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"
DEFAULT_LAKE_DIR = "data/lake"
SPLIT_ORDER = "CASE split WHEN 'train' THEN 1 WHEN 'validation' THEN 2 ELSE 3 END"

# Spalten der Feature-Tabelle, die KEINE Features sind (Label, Split, Slices); alle anderen sind Features.
# trip_id (Lab 5 Step 4) ist ein Schlüssel, kein Feature.
NON_FEATURE_COLUMNS = ["trip_id", "duration_min", "split", "pickup_borough", "service_type", "fahrtart",
                       "zone_pair_level"]


def parse_args() -> argparse.Namespace:
    """Parse the commit message, author and lake folder."""
    parser = argparse.ArgumentParser(description="Build lake.features.trips in one DuckLake transaction.")
    parser.add_argument("--commit-message", required=True, help="What changed in the feature table and why")
    parser.add_argument("--author", default=None, help="Author of the lake snapshot. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    return parser.parse_args()


def git_user_name() -> str:
    """git config user.name, used as the snapshot author."""
    result = subprocess.run(["git", "config", "user.name"], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() or "unknown"


def connect(lake_dir: str) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB: warehouse attached read-only (raw, staging; USE so the SQL can say raw.x), lake writable."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    con.execute(f"ATTACH '{WAREHOUSE}' AS warehouse (READ_ONLY)")
    con.execute("USE warehouse")
    con.execute("INSTALL ducklake")
    con.execute("LOAD ducklake")
    con.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/')")
    return con


def build_features(con: duckdb.DuckDBPyConnection, author: str, message: str) -> None:
    """Run sql/40, 41 (TEMP) and 42 (the lake table) inside one transaction with a commit message (= one snapshot)."""
    con.execute("BEGIN")
    try:
        con.execute("CALL lake.set_commit_message(?, ?)", [author, message])
        for name in ("40_feature_history.sql", "41_feature_rows.sql", "42_features_trips.sql"):
            print(f"Running sql/{name} ...")
            con.execute((ROOT / "sql" / name).read_text())
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def feature_columns(con: duckdb.DuckDBPyConnection) -> list[str]:
    """The feature columns of lake.features.trips, in table order (all columns except label, split, slices)."""
    columns = [row[0] for row in con.execute("DESCRIBE lake.features.trips").fetchall()]
    return [c for c in columns if c not in NON_FEATURE_COLUMNS]


def check_row_counts(con: duckdb.DuckDBPyConnection) -> None:
    """Rows per split in the feature table must equal the model trips (no exclusion_reason) per split."""
    rows = con.execute(f"""
        WITH model AS (
            SELECT s.split, count(*) AS n
            FROM lake.clean.trips AS t
            JOIN lake.clean.splits AS s ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
            WHERE t.exclusion_reason IS NULL
            GROUP BY s.split
        ),
        feat AS (SELECT split, count(*) AS n FROM lake.features.trips GROUP BY split)
        SELECT split, m.n, f.n FROM model AS m FULL JOIN feat AS f USING (split) ORDER BY {SPLIT_ORDER}
    """).fetchall()
    print(f"\n{'Split':<12}{'clean.trips_model':>20}{'features.trips':>18}{'gleich':>9}")
    for split, model_rows, feature_rows in rows:
        print(f"{split:<12}{model_rows:>20,}{feature_rows:>18,}{str(model_rows == feature_rows):>9}")
        assert model_rows == feature_rows, f"Feature-Tabelle hat für {split} nicht dieselben Zeilen wie trips_model"


def check_nulls(con: duckdb.DuckDBPyConnection) -> None:
    """NULLs per feature and split (one row per feature)."""
    features = feature_columns(con)
    splits = [r[0] for r in con.execute(f"SELECT DISTINCT split FROM lake.features.trips ORDER BY {SPLIT_ORDER}").fetchall()]
    counts = con.execute(
        "SELECT split, " + ", ".join(f"count(*) FILTER (WHERE {c} IS NULL)" for c in features)
        + f" FROM lake.features.trips GROUP BY split ORDER BY {SPLIT_ORDER}"
    ).fetchall()
    by_split = {row[0]: row[1:] for row in counts}
    print(f"\nNULLs je Feature und Split\n{'Feature':<26}" + "".join(f"{s:>12}" for s in splits))
    for i, feature in enumerate(features):
        print(f"{feature:<26}" + "".join(f"{by_split[s][i]:>12,}" for s in splits))


def check_fallback_levels(con: duckdb.DuckDBPyConnection) -> None:
    """Which fallback level zone_pair_median used, per split."""
    print(f"\nzone_pair_median: Ebene je Split\n{'Split':<12}{'zone_pair':>14}{'borough_pair':>14}{'all_trips':>12}")
    for split, pair, borough, all_trips in con.execute(f"""
        SELECT split,
               count(*) FILTER (WHERE zone_pair_level = 'zone_pair'),
               count(*) FILTER (WHERE zone_pair_level = 'borough_pair'),
               count(*) FILTER (WHERE zone_pair_level = 'all_trips')
        FROM lake.features.trips GROUP BY split ORDER BY {SPLIT_ORDER}
    """).fetchall():
        print(f"{split:<12}{pair:>14,}{borough:>14,}{all_trips:>12,}")


def main() -> None:
    """Build the feature table as a new snapshot, then print the checks for the report."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade sind relativ zum Projektordner
    con = connect(args.lake_dir)
    try:
        build_features(con, args.author or git_user_name(), args.commit_message)
        snapshot = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]
        print(f"lake.features.trips gebaut, Snapshot {snapshot}")
        print("Features:", ", ".join(feature_columns(con)))
        check_row_counts(con)
        check_nulls(con)
        check_fallback_levels(con)
    finally:
        con.close()


if __name__ == "__main__":
    main()
