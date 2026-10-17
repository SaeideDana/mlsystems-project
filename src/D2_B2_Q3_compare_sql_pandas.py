"""Block 2: run the same aggregation with SQL and pandas."""

from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"
SQL_FILE = ROOT / "sql" / "07_payment_type_counts.sql"


def connect() -> duckdb.DuckDBPyConnection:
    """Open DuckDB with the project resource limits."""
    con = duckdb.connect(WAREHOUSE)
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def run_sql(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Calculate trip counts per payment type with SQL."""
    sql = SQL_FILE.read_text()
    return con.execute(sql).fetchdf()


def run_pandas(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Calculate the same result with pandas."""
    trips = con.execute(
        "SELECT payment_type FROM trips"
    ).fetchdf()

    payment_types = con.execute(
        "SELECT payment_type_id, payment_type_name FROM payment_type"
    ).fetchdf()

    counts = (
        trips["payment_type"]
        .value_counts(dropna=False)
        .rename_axis("payment_type_id")
        .reset_index(name="trips")
    )

    result = counts.merge(
        payment_types,
        on="payment_type_id",
        how="left",
    )

    result["payment_type"] = result["payment_type_name"].fillna(
        "unknown id " + result["payment_type_id"].astype(str)
    )

    return (
        result[["payment_type", "trips"]]
        .sort_values("trips", ascending=False)
        .reset_index(drop=True)
    )


def main() -> None:
    con = connect()

    sql_result = run_sql(con)
    pandas_result = run_pandas(con)

    print("SQL result:")
    print(sql_result)

    print("\nPandas result:")
    print(pandas_result)


if __name__ == "__main__":
    main()