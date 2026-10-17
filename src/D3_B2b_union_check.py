"""Block 2b: inspect naive yellow/green union_by_name."""

from pathlib import Path

import duckdb
import urllib.request


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

YELLOW = DATA_DIR / "yellow_tripdata_2026-01.parquet"
GREEN = DATA_DIR / "green_tripdata_2026-01.parquet"

GREEN_URL = (
    "https://d37ci6vzurychx.cloudfront.net/"
    "trip-data/green_tripdata_2026-01.parquet"
)

def ensure_green_file() -> None:
    """Download January 2026 green taxi data if it is missing."""
    if not GREEN.exists():
        print("Downloading green taxi January 2026 ...")
        urllib.request.urlretrieve(GREEN_URL, GREEN)

def connect() -> duckdb.DuckDBPyConnection:
    """Open DuckDB with the project resource limits."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def main() -> None:
    ensure_green_file()
    con = connect()

    files = f"['{YELLOW}', '{GREEN}']"

    print("Yellow schema:")
    print(
        con.execute(
            f"DESCRIBE SELECT * FROM read_parquet('{YELLOW}')"
        ).fetchall()
    )

    print("\nGreen schema:")
    print(
        con.execute(
            f"DESCRIBE SELECT * FROM read_parquet('{GREEN}')"
        ).fetchall()
    )

    print("\nunion_by_name schema:")
    print(
        con.execute(
            f"DESCRIBE SELECT * FROM read_parquet({files}, union_by_name=true)"
        ).fetchall()
    )

    print("\nRow counts:")
    print(
        con.execute(
            f"""
            SELECT
                (SELECT count(*) FROM read_parquet('{YELLOW}')) AS yellow_rows,
                (SELECT count(*) FROM read_parquet('{GREEN}')) AS green_rows,
                (SELECT count(*) FROM read_parquet(
                    {files}, union_by_name=true
                )) AS union_rows
            """
        ).fetchone()
    )


if __name__ == "__main__":
    main()