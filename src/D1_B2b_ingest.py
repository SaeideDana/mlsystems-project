"""Load yellow and green taxi source data unchanged into the raw schema."""

from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"
DATA_DIR = ROOT / "data"

YELLOW = DATA_DIR / "yellow_tripdata_2026-01.parquet"
GREEN = DATA_DIR / "green_tripdata_2026-01.parquet"


def connect() -> duckdb.DuckDBPyConnection:
    """Open the warehouse with project resource limits."""
    con = duckdb.connect(WAREHOUSE)
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def load_raw(con: duckdb.DuckDBPyConnection, table: str, path: Path) -> None:
    """Load one Parquet source unchanged into the raw schema."""
    con.execute(
        f"CREATE OR REPLACE TABLE raw.{table} AS "
        f"SELECT * FROM read_parquet('{path}')"
    )

    source_rows = con.execute(
        f"SELECT count(*) FROM read_parquet('{path}')"
    ).fetchone()[0]

    raw_rows = con.execute(
        f"SELECT count(*) FROM raw.{table}"
    ).fetchone()[0]

    assert source_rows == raw_rows
    print(f"raw.{table}: {raw_rows:,} rows")


def main() -> None:
    con = connect()
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")

    load_raw(con, "yellow_trips", YELLOW)
    load_raw(con, "green_trips", GREEN)


if __name__ == "__main__":
    main()