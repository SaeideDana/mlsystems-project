"""Block 3: benchmark OLTP and OLAP workloads in SQLite vs DuckDB."""

import random
import sqlite3
import statistics
import time
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"
SQLITE_DB = ROOT / "data" / "block3.sqlite"
SETUP_SQL = ROOT / "sql" / "09_block3_benchmark_trips.sql"
OLAP_SQL = ROOT / "sql" / "10_block3_olap.sql"
REPORT = ROOT / "reports" / "benchmark_block3.md"

INSERT_ROWS = 10_000
LOOKUPS = 1_000
TIMED_RUNS = 3


def connect_duckdb() -> duckdb.DuckDBPyConnection:
    """Open DuckDB with the required resource limits."""
    con = duckdb.connect(str(WAREHOUSE))
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def connect_sqlite() -> sqlite3.Connection:
    """Open SQLite in autocommit mode."""
    return sqlite3.connect(str(SQLITE_DB), isolation_level=None)


def prepare_duckdb(con: duckdb.DuckDBPyConnection) -> None:
    """Create the common benchmark table in DuckDB."""
    con.execute(SETUP_SQL.read_text())


def prepare_sqlite(
    duck: duckdb.DuckDBPyConnection,
) -> sqlite3.Connection:
    """Copy the same benchmark rows from DuckDB into SQLite."""
    SQL_SCRIPT = """
    CREATE TABLE block3_benchmark_trips (
        trip_id INTEGER PRIMARY KEY,
        PULocationID INTEGER,
        DOLocationID INTEGER,
        payment_type INTEGER,
        fare_amount REAL
    );
    """
    if SQLITE_DB.exists():
        SQLITE_DB.unlink()

    sqlite = connect_sqlite()
    sqlite.executescript(SQL_SCRIPT)

    cursor = duck.execute("""
        SELECT
            trip_id,
            PULocationID,
            DOLocationID,
            payment_type,
            fare_amount
        FROM block3_benchmark_trips
    """)

    sqlite.execute("BEGIN")

    while True:
        rows = cursor.fetchmany(50_000)
        if not rows:
            break

        sqlite.executemany(
            """
            INSERT INTO block3_benchmark_trips
            VALUES (?, ?, ?, ?, ?)
            """,
            rows,
        )

    sqlite.execute("COMMIT")
    return sqlite


def check_same_data(
    duck: duckdb.DuckDBPyConnection,
    sqlite: sqlite3.Connection,
) -> int:
    """Verify that both engines contain the same number of rows."""
    duck_n = duck.execute(
        "SELECT count(*) FROM block3_benchmark_trips"
    ).fetchone()[0]

    sqlite_n = sqlite.execute(
        "SELECT count(*) FROM block3_benchmark_trips"
    ).fetchone()[0]

    assert duck_n == sqlite_n
    return duck_n


def sample_insert_rows(
    duck: duckdb.DuckDBPyConnection,
) -> list[tuple]:
    """Return 10,000 rows used identically by both insert benchmarks."""
    return duck.execute(
        f"""
        SELECT trip_id, PULocationID, fare_amount
        FROM block3_benchmark_trips
        ORDER BY trip_id
        LIMIT {INSERT_ROWS}
        """
    ).fetchall()


def benchmark_duckdb_inserts(
    con: duckdb.DuckDBPyConnection,
    rows: list[tuple],
) -> float:
    """Insert rows one at a time with one transaction per row."""
    con.execute("DROP TABLE IF EXISTS block3_insert_test")
    con.execute("""
        CREATE TABLE block3_insert_test (
            trip_id BIGINT,
            PULocationID INTEGER,
            fare_amount DOUBLE
        )
    """)

    start = time.perf_counter()

    for row in rows:
        con.execute("BEGIN TRANSACTION")
        con.execute(
            "INSERT INTO block3_insert_test VALUES (?, ?, ?)",
            row,
        )
        con.execute("COMMIT")

    return (time.perf_counter() - start) * 1000


def benchmark_sqlite_inserts(
    con: sqlite3.Connection,
    rows: list[tuple],
) -> float:
    """Insert rows one at a time with one transaction per row."""
    con.execute("DROP TABLE IF EXISTS block3_insert_test")
    con.execute("""
        CREATE TABLE block3_insert_test (
            trip_id INTEGER,
            PULocationID INTEGER,
            fare_amount REAL
        )
    """)

    start = time.perf_counter()

    for row in rows:
        con.execute("BEGIN")
        con.execute(
            "INSERT INTO block3_insert_test VALUES (?, ?, ?)",
            row,
        )
        con.execute("COMMIT")

    return (time.perf_counter() - start) * 1000


def lookup_ids(n_rows: int) -> list[int]:
    """Choose reproducible IDs for 1,000 point lookups."""
    rng = random.Random(42)
    return rng.sample(range(1, n_rows + 1), LOOKUPS)


def benchmark_duckdb_lookups(
    con: duckdb.DuckDBPyConnection,
    ids: list[int],
) -> None:
    """Execute 1,000 individual indexed point lookups."""
    for trip_id in ids:
        con.execute(
            """
            SELECT PULocationID, DOLocationID, fare_amount
            FROM block3_benchmark_trips
            WHERE trip_id = ?
            """,
            [trip_id],
        ).fetchone()


def benchmark_sqlite_lookups(
    con: sqlite3.Connection,
    ids: list[int],
) -> None:
    """Execute 1,000 individual indexed point lookups."""
    for trip_id in ids:
        con.execute(
            """
            SELECT PULocationID, DOLocationID, fare_amount
            FROM block3_benchmark_trips
            WHERE trip_id = ?
            """,
            (trip_id,),
        ).fetchone()


def time_function(function) -> tuple[float, float, float]:
    """Run three timed repetitions and return median, min and max in ms."""
    times = []

    for _ in range(TIMED_RUNS):
        start = time.perf_counter()
        function()
        times.append((time.perf_counter() - start) * 1000)

    return statistics.median(times), min(times), max(times)


def format_ms(values: tuple[float, float, float]) -> str:
    """Format median, minimum and maximum milliseconds."""
    med, lo, hi = values
    return f"{med:.1f} (min {lo:.1f}, max {hi:.1f})"


def main() -> None:
    duck = connect_duckdb()

    print("Preparing DuckDB benchmark table ...")
    prepare_duckdb(duck)

    print("Copying equivalent data into SQLite ...")
    sqlite = prepare_sqlite(duck)

    n_rows = check_same_data(duck, sqlite)
    print(f"Rows in both engines: {n_rows:,}")

    rows = sample_insert_rows(duck)

    print("\nBenchmarking 10,000 single-row inserts ...")

    duck_insert_times = [
        benchmark_duckdb_inserts(duck, rows)
        for _ in range(TIMED_RUNS)
    ]

    sqlite_insert_times = [
        benchmark_sqlite_inserts(sqlite, rows)
        for _ in range(TIMED_RUNS)
    ]

    duck_insert = (
        statistics.median(duck_insert_times),
        min(duck_insert_times),
        max(duck_insert_times),
    )

    sqlite_insert = (
        statistics.median(sqlite_insert_times),
        min(sqlite_insert_times),
        max(sqlite_insert_times),
    )

    ids = lookup_ids(n_rows)

    # Untimed warm-up for read workloads.
    benchmark_duckdb_lookups(duck, ids[:50])
    benchmark_sqlite_lookups(sqlite, ids[:50])

    print("Benchmarking 1,000 point lookups ...")

    duck_lookup = time_function(
        lambda: benchmark_duckdb_lookups(duck, ids)
    )

    sqlite_lookup = time_function(
        lambda: benchmark_sqlite_lookups(sqlite, ids)
    )

    olap_sql = OLAP_SQL.read_text()

    # Untimed warm-up for OLAP.
    duck.execute(olap_sql).fetchall()
    sqlite.execute(olap_sql).fetchall()

    print("Benchmarking OLAP GROUP BY ...")

    duck_olap = time_function(
        lambda: duck.execute(olap_sql).fetchall()
    )

    sqlite_olap = time_function(
        lambda: sqlite.execute(olap_sql).fetchall()
    )

    duck_result = duck.execute(olap_sql).fetchall()
    sqlite_result = sqlite.execute(olap_sql).fetchall()

    assert duck_result == sqlite_result

    print("\nResults:")
    print("DuckDB inserts :", format_ms(duck_insert))
    print("SQLite inserts :", format_ms(sqlite_insert))
    print("DuckDB lookups :", format_ms(duck_lookup))
    print("SQLite lookups :", format_ms(sqlite_lookup))
    print("DuckDB OLAP    :", format_ms(duck_olap))
    print("SQLite OLAP    :", format_ms(sqlite_olap))


if __name__ == "__main__":
    main()