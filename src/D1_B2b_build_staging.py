"""Build and validate the harmonized staging.trips view."""

from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"
SQL_FILE = ROOT / "sql" / "08_staging_trips.sql"


def connect() -> duckdb.DuckDBPyConnection:
    """Open the warehouse with project resource limits."""
    con = duckdb.connect(WAREHOUSE)
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def main() -> None:
    con = connect()

    con.execute(SQL_FILE.read_text())

    counts = con.execute("""
        SELECT service_type, count(*) AS trips
        FROM staging.trips
        GROUP BY service_type
        ORDER BY service_type
    """).fetchall()

    total = con.execute(
        "SELECT count(*) FROM staging.trips"
    ).fetchone()[0]

    print("staging.trips:", counts)
    print("total:", total)

    assert total == 3_765_161


if __name__ == "__main__":
    main()