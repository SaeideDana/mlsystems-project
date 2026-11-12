""" Diese Datei steuert die ELT-Pipeline: Quelldaten herunterladen, unverändert in DuckDB laden, mit SQL transformieren und die Datenqualität prüfen."""
import argparse
import urllib.request
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"

RAW_DIR = ROOT / "data" / "raw"
SEEDS_DIR = ROOT / "seeds"

DEFAULT_MONTHS = ["2026-01", "2026-02"]
MAX_MONTHS = 2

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
            "Up to two months in YYYY-MM format. "
            "Default: 2026-01 2026-02"
        ),
    )

    args = parser.parse_args()

    if len(args.months) > MAX_MONTHS:
        parser.error(
            "At most 2 months of trip data may be downloaded "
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
    """Run the SQL transformations in dependency order (staging, Lab 3 rules, dq report)."""
    sql_files = [
        ROOT / "sql" / "11_staging_yellow.sql",
        ROOT / "sql" / "12_staging_green.sql",
        ROOT / "sql" / "13_staging_trips.sql",
        ROOT / "sql" / "20_clean_exclusion_reasons.sql",
        ROOT / "sql" / "21_clean_trips.sql",
        ROOT / "sql" / "22_clean_trips_model.sql",
        ROOT / "sql" / "15_clean_dq_report.sql",
    ]

    for path in sql_files:
        print(f"Running {path.relative_to(ROOT)} ...")
        con.execute(path.read_text())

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
        FROM clean.trips t
        LEFT JOIN clean.exclusion_reasons r USING (exclusion_reason)
        WHERE t.exclusion_reason IS NOT NULL
          AND r.exclusion_reason IS NULL
        """
    ).fetchall()

    assert not unknown, f"Reasons missing in clean.exclusion_reasons: {unknown}"

    print("\nTrips per exclusion_reason (first match wins):")

    for reason, reason_type, trips in con.execute(
        """
        SELECT r.exclusion_reason, r.reason_type, count(t.exclusion_reason)
        FROM clean.exclusion_reasons r
        LEFT JOIN clean.trips t USING (exclusion_reason)
        GROUP BY r.rule_order, r.exclusion_reason, r.reason_type
        ORDER BY r.rule_order
        """
    ).fetchall():
        print(f"  {reason} ({reason_type}): {trips:,}")

    model_rows = con.execute(
        "SELECT count(*) FROM clean.trips_model"
    ).fetchone()[0]

    print(f"clean.trips_model: {model_rows:,}")


def main() -> None:
    """Extract source files and rebuild the raw layer."""
    args = parse_args()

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

        print_summary(
            con,
            seed_tables,
        )

        # sanity check
        staging_rows = con.execute(
            "SELECT count(*) FROM staging.trips"
        ).fetchone()[0]

        clean_rows = con.execute(
            "SELECT count(*) FROM clean.trips"
        ).fetchone()[0]

        assert staging_rows == clean_rows

        print(f"\nstaging.trips: {staging_rows:,}")
        print(f"clean.trips:   {clean_rows:,}")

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

    finally:
        con.close()


if __name__ == "__main__":
    main()