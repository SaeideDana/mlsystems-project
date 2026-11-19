"""Lab 4 Step 4: baut die drei Leakage-Tabellen für die Runs B, C und D, in EINER Transaktion (= ein Snapshot).

Nur weil die Studierenden den Leakage-Versuch verlangen (labs/lab4.md Step 4, AGENTS.md "Features"). Die Tabellen liegen
im eigenen Schema lake.leakage, nie in lake.features:
- lake.leakage.trips_fare               (Run B): die 13 Features von Run A + fare_amount
- lake.leakage.trips_own_period_median  (Run C): zone_pair_median aus dem eigenen Zeitraum statt aus dem Vormonat
- lake.leakage.trips_observed_weather   (Run D): gemessenes statt vorhergesagtes Wetter
Alle drei kommen aus denselben Zeilen wie lake.features.trips (TEMP feature_rows, sql/40 und sql/41), sodass sich jede
Tabelle nur in der einen Änderung von Run A unterscheidet. Danach prüft das Skript genau das.

Aufruf aus dem Projektordner:
    uv run python src/build_leakage.py --commit-message "leakage tables for runs B, C, D (Lab 4 Step 4)"
"""
import argparse
import os
import subprocess
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"
DEFAULT_LAKE_DIR = "data/lake"
SQL_FILES = ["40_feature_history.sql", "41_feature_rows.sql", "43_leakage_own_period_history.sql",
             "50_leakage_trips_fare.sql", "51_leakage_trips_own_period_median.sql", "52_leakage_trips_observed_weather.sql"]
LEAKAGE_TABLES = {"lake.leakage.trips_fare": "B", "lake.leakage.trips_own_period_median": "C",
                  "lake.leakage.trips_observed_weather": "D"}
# Text-Spalten (Split, Slices) werden nicht summiert
TEXT_COLUMNS = {"split", "pickup_borough", "service_type", "fahrtart", "zone_pair_level"}
# Spalten, in denen sich die Leakage-Tabelle von lake.features.trips unterscheiden darf (sonst müssen alle gleich sein)
CHANGED_COLUMNS = {
    "lake.leakage.trips_fare": {"fare_amount"},
    "lake.leakage.trips_own_period_median": {"zone_pair_median", "zone_pair_level"},
    "lake.leakage.trips_observed_weather": {"observed_temperature_2m", "observed_precipitation", "observed_rain",
                                            "observed_snowfall", "observed_wind_speed_10m", "forecast_temperature_2m",
                                            "forecast_precipitation", "forecast_rain", "forecast_snowfall",
                                            "forecast_wind_speed_10m"},
}


def parse_args() -> argparse.Namespace:
    """Parse the commit message, author and lake folder."""
    parser = argparse.ArgumentParser(description="Build the leakage tables for runs B, C, D in one DuckLake transaction.")
    parser.add_argument("--commit-message", required=True, help="What changed and why")
    parser.add_argument("--author", default=None, help="Author of the lake snapshot. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    return parser.parse_args()


def git_user_name() -> str:
    """git config user.name, used as the snapshot author."""
    result = subprocess.run(["git", "config", "user.name"], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() or "unknown"


def connect(lake_dir: str) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB: warehouse read-only (USE, so the SQL can say raw.x), lake writable, project limits."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    con.execute(f"ATTACH '{WAREHOUSE}' AS warehouse (READ_ONLY)")
    con.execute("USE warehouse")
    con.execute("INSTALL ducklake")
    con.execute("LOAD ducklake")
    con.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/')")
    return con


def build(con: duckdb.DuckDBPyConnection, author: str, message: str) -> None:
    """Run the SQL files inside one transaction with a commit message (= one snapshot)."""
    con.execute("BEGIN")
    try:
        con.execute("CALL lake.set_commit_message(?, ?)", [author, message])
        for name in SQL_FILES:
            print(f"Running sql/{name} ...")
            con.execute((ROOT / "sql" / name).read_text())
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def columns(con: duckdb.DuckDBPyConnection, table: str) -> list[str]:
    """Column names of a lake table."""
    return [row[0] for row in con.execute(f"DESCRIBE {table}").fetchall()]


def check_one_change(con: duckdb.DuckDBPyConnection) -> None:
    """Each leakage table has the rows of lake.features.trips and differs only in its one change (sums compared)."""
    base = set(columns(con, "lake.features.trips"))
    print(f"\n{'Run':<5}{'Tabelle':<42}{'Zeilen':>12}  gleiche Spalten wie Run A (Summe verglichen)")
    for table, run in LEAKAGE_TABLES.items():
        cols = set(columns(con, table))
        same = sorted((base & cols) - CHANGED_COLUMNS[table] - TEXT_COLUMNS)
        rows = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        sums = ", ".join(f"round(sum({c})::DOUBLE, 3)" for c in same)   # gerundet: Summenreihenfolge mit 2 Threads
        equal = con.execute(f"SELECT ({sums}) = (SELECT ({sums}) FROM lake.features.trips) FROM {table}").fetchone()[0]
        print(f"{run:<5}{table:<42}{rows:>12,}  {len(same)} Spalten gleich: {equal}")
        print(f"     neu oder anders: {sorted(cols - base) or '-'}; ersetzt: {sorted(base - cols) or '-'}")
        assert equal, f"{table} unterscheidet sich von lake.features.trips in mehr als der einen Änderung"


def check_nulls(con: duckdb.DuckDBPyConnection) -> None:
    """NULLs in the changed columns, per split (expected: 0)."""
    print("\nNULLs in den geänderten Spalten je Split")
    for table in LEAKAGE_TABLES:
        changed = [c for c in columns(con, table) if c in CHANGED_COLUMNS[table] and not c.startswith("forecast_")]
        rows = con.execute(
            "SELECT split, " + ", ".join(f"count(*) FILTER (WHERE {c} IS NULL)" for c in changed)
            + f" FROM {table} GROUP BY split ORDER BY split").fetchall()
        for split, *nulls in rows:
            print(f"  {table:<42}{split:<12}" + ", ".join(f"{c}={n:,}" for c, n in zip(changed, nulls)))


def main() -> None:
    """Build the three leakage tables as a new snapshot and check them against lake.features.trips."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade sind relativ zum Projektordner
    con = connect(args.lake_dir)
    try:
        build(con, args.author or git_user_name(), args.commit_message)
        snapshot = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]
        print(f"Leakage-Tabellen gebaut, Snapshot {snapshot}")
        check_one_change(con)
        check_nulls(con)
    finally:
        con.close()


if __name__ == "__main__":
    main()
