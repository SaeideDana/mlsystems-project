""" Diese Datei steuert die ELT-Pipeline: Quelldaten herunterladen, unverändert in DuckDB laden, mit SQL transformieren und die Datenqualität prüfen."""
import argparse
import os
import subprocess
import urllib.request
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"

RAW_DIR = ROOT / "data" / "raw"
SEEDS_DIR = ROOT / "seeds"

# DuckLake (Lab 3): relative path, as in AGENTS.md; main() runs from the project root.
DEFAULT_LAKE_DIR = "data/lake"

# Lab 4: December 2025 is loaded as history (statistics from the month before), in no split.
DEFAULT_MONTHS = ["2025-12", "2026-01", "2026-02"]
MAX_MONTHS = 3   # AGENTS.md: at most 3 months without asking

TRIP_URL = (
    "https://d37ci6vzurychx.cloudfront.net/trip-data/"
    "{service}_tripdata_{month}.parquet"
)

ZONE_URL = (
    "https://d37ci6vzurychx.cloudfront.net/misc/"
    "taxi_zone_lookup.csv"
)


def connect() -> duckdb.DuckDBPyConnection:
    """Open the warehouse with the required project resource limits."""
    con = duckdb.connect(str(WAREHOUSE))
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def git_user_name() -> str:
    """Return git config user.name, used as the author of lake snapshots."""
    result = subprocess.run(
        ["git", "config", "user.name"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() or "unknown"


def attach_lake(
    con: duckdb.DuckDBPyConnection,
    lake_dir: str,
) -> None:
    """Attach the DuckLake catalog as `lake` (DuckLake does not create the folders itself)."""
    Path(lake_dir, "files").mkdir(parents=True, exist_ok=True)
    con.execute("INSTALL ducklake")
    con.execute("LOAD ducklake")
    con.execute(
        f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake "
        f"(DATA_PATH '{lake_dir}/files/')"
    )


def parse_args() -> argparse.Namespace:
    """Parse and validate requested taxi months."""
    parser = argparse.ArgumentParser(
        description="Extract source data and rebuild the raw DuckDB schema."
    )

    parser.add_argument(
        "--months",
        nargs="+",
        default=DEFAULT_MONTHS,
        help=(
            "Up to three months in YYYY-MM format. "
            "Default: 2025-12 2026-01 2026-02"
        ),
    )

    parser.add_argument(
        "--commit-message",
        required=True,
        help=(
            "What changed in the clean layer and why, e.g. 'load 2026-01'. "
            "Stored with the new DuckLake snapshot."
        ),
    )

    parser.add_argument(
        "--author",
        default=git_user_name(),
        help="Author of the DuckLake snapshot. Default: git config user.name",
    )

    parser.add_argument(
        "--lake-dir",
        default=DEFAULT_LAKE_DIR,
        help="DuckLake folder, relative to the project root. Default: data/lake (other folders only for tests)",
    )

    args = parser.parse_args()

    if len(args.months) > MAX_MONTHS:
        parser.error(
            f"At most {MAX_MONTHS} months of trip data may be downloaded "
            "without explicit approval."
        )

    if len(set(args.months)) != len(args.months):
        parser.error("Duplicate months are not allowed.")

    for month in args.months:
        if (
            len(month) != 7
            or month[4] != "-"
            or not month[:4].isdigit()
            or not month[5:].isdigit()
        ):
            parser.error(
                f"Invalid month '{month}'. Expected format YYYY-MM."
            )

        month_number = int(month[5:])

        if not 1 <= month_number <= 12:
            parser.error(
                f"Invalid month '{month}'. Month must be between 01 and 12."
            )

    return args


def download_if_missing(url: str, path: Path) -> None:
    """Download a source file unchanged if it is not already present."""
    if path.exists():
        print(f"Already exists: {path.relative_to(ROOT)}")
        return

    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = path.with_suffix(path.suffix + ".tmp")

    print(f"Downloading {path.name} ...")

    try:
        urllib.request.urlretrieve(url, temporary_path)
        temporary_path.replace(path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def extract_sources(months: list[str]) -> None:
    """Download requested TLC trip files and taxi-zone lookup."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    for month in months:
        for service in ("yellow", "green"):
            filename = f"{service}_tripdata_{month}.parquet"
            path = RAW_DIR / filename

            url = TRIP_URL.format(
                service=service,
                month=month,
            )

            download_if_missing(url, path)

    download_if_missing(
        ZONE_URL,
        RAW_DIR / "taxi_zone_lookup.csv",
    )


def parquet_paths(
    service: str,
    months: list[str],
) -> list[Path]:
    """Return requested Parquet paths for one taxi service."""
    return [
        RAW_DIR / f"{service}_tripdata_{month}.parquet"
        for month in months
    ]


def load_raw_parquet(
    con: duckdb.DuckDBPyConnection,
    table: str,
    paths: list[Path],
) -> None:
    """Load Parquet source rows unchanged into one raw table."""
    files = [str(path) for path in paths]

    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw.{table} AS
        SELECT *
        FROM read_parquet(?, union_by_name = true)
        """,
        [files],
    )

    source_rows = con.execute(
        """
        SELECT count(*)
        FROM read_parquet(?, union_by_name = true)
        """,
        [files],
    ).fetchone()[0]

    raw_rows = con.execute(
        f"SELECT count(*) FROM raw.{table}"
    ).fetchone()[0]

    assert source_rows == raw_rows, (
        f"Row-count mismatch for raw.{table}: "
        f"source={source_rows}, raw={raw_rows}"
    )

    print(
        f"raw.{table}: {raw_rows:,} rows "
        f"(source: {source_rows:,})"
    )


def load_raw_csv(
    con: duckdb.DuckDBPyConnection,
    table: str,
    path: Path,
) -> None:
    """Load one CSV source unchanged into the raw schema."""
    if not path.exists():
        raise FileNotFoundError(
            f"Required source file not found: {path}"
        )

    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw.{table} AS
        SELECT *
        FROM read_csv_auto(?)
        """,
        [str(path)],
    )

    source_rows = con.execute(
        """
        SELECT count(*)
        FROM read_csv_auto(?)
        """,
        [str(path)],
    ).fetchone()[0]

    raw_rows = con.execute(
        f"SELECT count(*) FROM raw.{table}"
    ).fetchone()[0]

    assert source_rows == raw_rows, (
        f"Row-count mismatch for raw.{table}: "
        f"source={source_rows}, raw={raw_rows}"
    )

    print(
        f"raw.{table}: {raw_rows:,} rows "
        f"(source: {source_rows:,})"
    )


def load_seed_tables(
    con: duckdb.DuckDBPyConnection,
) -> list[str]:
    """Load every instructor-provided seed CSV unchanged into raw."""
    seed_paths = sorted(SEEDS_DIR.glob("*.csv"))

    if not seed_paths:
        raise FileNotFoundError(
            f"No seed CSV files found in {SEEDS_DIR}"
        )

    loaded_tables = []

    for path in seed_paths:
        table = path.stem

        load_raw_csv(
            con,
            table,
            path,
        )

        loaded_tables.append(table)

    return loaded_tables


def load_raw(
    con: duckdb.DuckDBPyConnection,
    months: list[str],
) -> list[str]:
    """Rebuild raw tables from unchanged landing files."""
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")

    load_raw_parquet(
        con,
        "yellow_trips",
        parquet_paths("yellow", months),
    )

    load_raw_parquet(
        con,
        "green_trips",
        parquet_paths("green", months),
    )

    load_raw_csv(
        con,
        "zones",
        RAW_DIR / "taxi_zone_lookup.csv",
    )

    return load_seed_tables(con)
def set_requested_months(
    con: duckdb.DuckDBPyConnection,
    months: list[str],
) -> None:
    """Expose requested months to SQL transformations for this run."""
    con.execute(
        "CREATE OR REPLACE TEMP TABLE requested_months(month VARCHAR)"
    )

    con.executemany(
        "INSERT INTO requested_months VALUES (?)",
        [(month,) for month in months],
    )


def run_transformations(
    con: duckdb.DuckDBPyConnection,
) -> None:
    """Run the warehouse SQL in dependency order: staging views and the dq report."""
    sql_files = [
        ROOT / "sql" / "11_staging_yellow.sql",
        ROOT / "sql" / "12_staging_green.sql",
        ROOT / "sql" / "13_staging_trips.sql",
        ROOT / "sql" / "15_clean_dq_report.sql",
    ]

    for path in sql_files:
        print(f"Running {path.relative_to(ROOT)} ...")
        con.execute(path.read_text())


def write_clean_layer_to_lake(
    con: duckdb.DuckDBPyConnection,
    author: str,
    commit_message: str,
) -> None:
    """Rebuild lake.clean (reasons, trips with rules, trips_model, splits) in one transaction = one snapshot."""
    sql_files = [
        ROOT / "sql" / "20_clean_exclusion_reasons.sql",
        ROOT / "sql" / "21_clean_trips.sql",
        ROOT / "sql" / "22_clean_trips_model.sql",
        ROOT / "sql" / "23_splits.sql",
    ]

    con.execute("BEGIN")
    try:
        con.execute(
            "CALL lake.set_commit_message(?, ?)",
            [author, commit_message],
        )
        for path in sql_files:
            print(f"Running {path.relative_to(ROOT)} (DuckLake) ...")
            con.execute(path.read_text())
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def print_snapshots(
    con: duckdb.DuckDBPyConnection,
) -> None:
    """Print all DuckLake snapshots with author and commit message."""
    print("\nDuckLake snapshots:")

    for snapshot_id, snapshot_time, author, message in con.execute(
        """
        SELECT snapshot_id,
               strftime(snapshot_time, '%Y-%m-%d %H:%M:%S') AS snapshot_time,   -- as text: no pytz needed
               author,
               commit_message
        FROM lake.snapshots()
        ORDER BY snapshot_id
        """
    ).fetchall():
        print(f"  {snapshot_id}  {snapshot_time}  {author or '-'}  {message or '-'}")

def print_summary(
    con: duckdb.DuckDBPyConnection,
    seed_tables: list[str],
) -> None:
    """Print row counts for all tables in the raw schema."""
    tables = [
        "yellow_trips",
        "green_trips",
        "zones",
        *seed_tables,
    ]

    print("\nRaw schema summary:")

    for table in tables:
        rows = con.execute(
            f"SELECT count(*) FROM raw.{table}"
        ).fetchone()[0]

        print(f"  raw.{table}: {rows:,}")


def print_exclusion_summary(
    con: duckdb.DuckDBPyConnection,
) -> None:
    """Print trips per exclusion_reason (Lab 3 rules) and check that every reason is defined."""
    unknown = con.execute(
        """
        SELECT DISTINCT t.exclusion_reason
        FROM lake.clean.trips t
        LEFT JOIN lake.clean.exclusion_reasons r USING (exclusion_reason)
        WHERE t.exclusion_reason IS NOT NULL
          AND r.exclusion_reason IS NULL
        """
    ).fetchall()

    assert not unknown, f"Reasons missing in lake.clean.exclusion_reasons: {unknown}"

    print("\nTrips per exclusion_reason (first match wins):")

    for reason, reason_type, trips in con.execute(
        """
        SELECT r.exclusion_reason, r.reason_type, count(t.exclusion_reason)
        FROM lake.clean.exclusion_reasons r
        LEFT JOIN lake.clean.trips t USING (exclusion_reason)
        GROUP BY r.rule_order, r.exclusion_reason, r.reason_type
        ORDER BY r.rule_order
        """
    ).fetchall():
        print(f"  {reason} ({reason_type}): {trips:,}")

    model_rows = con.execute(
        "SELECT count(*) FROM lake.clean.trips_model"
    ).fetchone()[0]

    print(f"lake.clean.trips_model: {model_rows:,}")


def main() -> None:
    """Extract sources, rebuild raw and staging, and write the clean layer to DuckLake as a new snapshot."""
    args = parse_args()
    os.chdir(ROOT)   # the DuckLake paths are relative to the project root

    print("Requested months:")
    for month in args.months:
        print(f"  {month}")

    print("\nExtracting source files ...")
    extract_sources(args.months)

    print("\nLoading raw schema ...")

    con = connect()

    try:
        seed_tables = load_raw(
            con,
            args.months,
        )

        set_requested_months(
            con,
            args.months,
            )
        print("\nRunning SQL transformations ...")

        run_transformations(con)

        print("\nWriting the clean layer to DuckLake ...")
        attach_lake(con, args.lake_dir)
        write_clean_layer_to_lake(con, args.author, args.commit_message)

        print_summary(
            con,
            seed_tables,
        )

        # sanity check
        staging_rows = con.execute(
            "SELECT count(*) FROM staging.trips"
        ).fetchone()[0]

        clean_rows = con.execute(
            "SELECT count(*) FROM lake.clean.trips"
        ).fetchone()[0]

        assert staging_rows == clean_rows, "a rule deleted rows: flag, don't delete"

        print(f"\nstaging.trips:    {staging_rows:,}")
        print(f"lake.clean.trips: {clean_rows:,}")

        print("\nData-quality report:")

        for rule, affected_rows in con.execute(
            """
            SELECT rule, affected_rows
            FROM clean.dq_report
            ORDER BY rule
            """
            ).fetchall():
            print(f"  {rule}: {affected_rows:,}")

        print_exclusion_summary(con)
        print_snapshots(con)

    finally:
        con.close()


if __name__ == "__main__":
    main()