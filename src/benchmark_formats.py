"""Block 1 (design D1): file-format benchmark CSV vs. JSON vs. Parquet.

Exports the January 2026 yellow taxi data to CSV, JSON and Parquet with
DuckDB COPY,     then benchmarks three queries
per format (Q1 full rows, Q2 one-column aggregate, Q3 selective filter for
one pickup day). Also compares Q3 on the original Parquet vs. a shuffled
copy (ORDER BY random()) to show the effect of row-group statistics.

Measurement setup: 1 untimed warm-up run, then 7 timed runs per query and
format; the reported value is the median (and min/max). Warm cache.

Usage:
    uv run python src/benchmark_formats.py
"""

import json
import statistics
import time
from pathlib import Path

import duckdb

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SOURCE = DATA_DIR / "yellow_tripdata_2026-01.parquet"
FILES = {
    "csv": DATA_DIR / "trips.csv",
    "json": DATA_DIR / "trips.json",
    "parquet": DATA_DIR / "trips.parquet",
}
SHUFFLED = DATA_DIR / "trips_shuffled.parquet"
REPORT = Path(__file__).resolve().parent.parent / "reports" / "benchmark_block1.md"

Q1_ROWS = 100_000
Q3_DAY = "2026-01-15"
WARMUP_RUNS = 1
TIMED_RUNS = 7


def connect() -> duckdb.DuckDBPyConnection:
    """Open a DuckDB connection with the resource limits from AGENTS.md."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'; SET threads=2;")
    return con


# ---------------------------------------------------------------- export
def export_formats(con: duckdb.DuckDBPyConnection) -> None:
    """Export the source Parquet to CSV, JSON and Parquet via DuckDB COPY."""
    src = f"'{SOURCE}'"
    con.execute(f"COPY (SELECT * FROM read_parquet({src})) TO '{FILES['csv']}' "
                f"(FORMAT CSV, HEADER)")
    con.execute(f"COPY (SELECT * FROM read_parquet({src})) TO '{FILES['json']}' "
                f"(FORMAT JSON, ARRAY)")
    con.execute(f"COPY (SELECT * FROM read_parquet({src})) TO '{FILES['parquet']}' "
                f"(FORMAT PARQUET)")


def row_counts(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Sanity check: row count of the source and of every exported file."""
    return {
        "source": con.execute(f"SELECT count(*) FROM read_parquet('{SOURCE}')").fetchone()[0],
        "csv": con.execute(f"SELECT count(*) FROM read_csv('{FILES['csv']}', header=true)").fetchone()[0],
        "json": con.execute(f"SELECT count(*) FROM read_json('{FILES['json']}')").fetchone()[0],
        "parquet": con.execute(f"SELECT count(*) FROM read_parquet('{FILES['parquet']}')").fetchone()[0],
    }


def check_parquet_ordering(con: duckdb.DuckDBPyConnection) -> bool:
    """Return True if tpep_pickup_datetime is non-decreasing in the source file."""
    return con.execute(
        f"""SELECT NOT EXISTS (
                SELECT 1 FROM (
                    SELECT tpep_pickup_datetime,
                           lag(tpep_pickup_datetime) OVER () AS prev
                    FROM read_parquet('{SOURCE}'))
                WHERE tpep_pickup_datetime < prev)"""
    ).fetchone()[0]

def show_parquet_metadata(con):
    """Show min/max pickup timestamps for each Parquet row group."""
    rows = con.execute(
        f"""
        SELECT 
            row_group_id,
            path_in_schema,
            stats_min,
            stats_max
        FROM parquet_metadata('{FILES["parquet"]}')
        WHERE path_in_schema = 'tpep_pickup_datetime'
        """
    ).fetchall()

    for row in rows:
        print(row)


def make_shuffled_copy(con: duckdb.DuckDBPyConnection) -> int:
    """Write a shuffled Parquet copy (ORDER BY random()); return its row count."""
    con.execute(
        f"COPY (SELECT * FROM read_parquet('{SOURCE}') ORDER BY random()) "
        f"TO '{SHUFFLED}' (FORMAT PARQUET)"
    )
    return con.execute(f"SELECT count(*) FROM read_parquet('{SHUFFLED}')").fetchone()[0]


# ------------------------------------------------------------- benchmark
def query_templates(fmt: str) -> dict[str, str]:
    """The three queries for one format; the same semantics for all formats."""
    reader = {
        "csv": f"read_csv('{FILES['csv']}', header=true, auto_detect=true)",
        "json": f"read_json('{FILES['json']}')",
        "parquet": f"read_parquet('{FILES['parquet']}')",
    }[fmt]
    return {
        "q1": f"SELECT * FROM {reader} LIMIT {Q1_ROWS}",
        "q2": f"SELECT avg(fare_amount) FROM {reader}",
        "q3": f"SELECT count(*) FROM {reader} WHERE tpep_pickup_datetime >= '{Q3_DAY}' "
              f"AND tpep_pickup_datetime < '{Q3_DAY}'::TIMESTAMP + INTERVAL 1 DAY",
    }


def timed_median(con: duckdb.DuckDBPyConnection, sql: str) -> tuple[float, float, float]:
    """1 untimed warm-up run, then 7 timed runs; return median, min, max (ms)."""
    for _ in range(WARMUP_RUNS):
        con.execute(sql).fetchall()
    times = []
    for _ in range(TIMED_RUNS):
        t0 = time.perf_counter()
        con.execute(sql).fetchall()
        times.append((time.perf_counter() - t0) * 1000)
    return statistics.median(times), min(times), max(times)


def main() -> None:
    con = connect()

    print("Exporting CSV / JSON / Parquet ...")
    export_formats(con)

    counts = row_counts(con)
    print("Row counts:", counts)
    assert len(set(counts.values())) == 1, "Row counts differ between formats!"
    n_rows = counts["source"]

    ordered = check_parquet_ordering(con)
    print(f"Source ordered by tpep_pickup_datetime: {ordered}")
    
    show_parquet_metadata(con)

    n_shuffled = make_shuffled_copy(con)
    assert n_shuffled == n_rows, "Shuffled copy row count differs!"

    sizes = {name: path.stat().st_size for name, path in FILES.items()}
    sizes["shuffled_parquet"] = SHUFFLED.stat().st_size

    results: dict[str, dict[str, tuple[float, float, float]]] = {}
    for fmt in ("csv", "json", "parquet"):
        results[fmt] = {}
        for q, sql in query_templates(fmt).items():
            print(f"  benchmarking {fmt} {q} ...")
            results[fmt][q] = timed_median(con, sql)

    # Q3 on shuffled parquet vs. original parquet (sanity: same count).
    q3_pq = query_templates("parquet")["q3"]
    q3_sh = q3_pq.replace(str(FILES["parquet"]), str(SHUFFLED))
    cnt_orig = con.execute(q3_pq).fetchone()[0]
    cnt_shuf = con.execute(q3_sh).fetchone()[0]
    assert cnt_orig == cnt_shuf
    print("  benchmarking parquet-shuffled q3 ...")
    results["parquet (shuffled)"] = {"q3": timed_median(con, q3_sh)}

    report = render_report(n_rows, counts, sizes, ordered, results, cnt_orig)
    REPORT.write_text(report)
    print(f"\nWrote {REPORT}\n")
    print(report)


def mib(size: int) -> str:
    return f"{size / 1024**2:.1f} MiB"


def fmt_ms(stats: tuple[float, float, float]) -> str:
    med, lo, hi = stats
    return f"{med:.1f} (min {lo:.1f}, max {hi:.1f})"


def render_report(n_rows, counts, sizes, ordered, results, q3_count) -> str:
    """Render the benchmark report as Markdown."""
    lines = [
        "# Block 1 — File-format benchmark results",
        "",
        "> Generated by `src/benchmark_formats.py`. Setup details in `docs/architecture.md`.",
        "",
        "## Measurement setup",
        "",
        f"- Data: January 2026 yellow taxi trips (`{SOURCE}`), {n_rows:,} rows",
        "- Formats: CSV, JSON, Parquet — exported with DuckDB `COPY` from the same source",
        f"- Sanity check: all formats contain {n_rows:,} rows "
        f"(counts: {json.dumps(counts)})",
        "- Warm-up: one untimed warm-up run before the 7 timed runs per query and "
        "format; reported value: median (min/max in parentheses), warm cache",
        "- Every query is executed with `fetchall()`, i.e. the query result is "
        "fully produced and fetched, not only planned",
        f"- Q1: `SELECT * ... LIMIT {Q1_ROWS:,}`; Q2: `SELECT avg(fare_amount)`; "
        f"Q3: `SELECT count(*)` where pickup on {Q3_DAY} (matters: {q3_count:,} trips)",
        f"- Source Parquet ordered by tpep_pickup_datetime: **{ordered}**",
        "",
        "## File size on disk",
        "",
        "| File | Size |",
        "|---|---|",
    ]
    for name, size in sizes.items():
        label = {"csv": "trips.csv", "json": "trips.json", "parquet": "trips.parquet",
                 "shuffled_parquet": "trips_shuffled.parquet"}[name]
        lines.append(f"| {label} | {mib(size)} |")

    lines += [
        "",
        "## Median execution time (ms, min–max)",
        "",
        "| Format | Q1 full rows | Q2 avg(fare_amount) | Q3 one day |",
        "|---|---|---|---|",
    ]
    for name, res in results.items():
        lines.append(
            f"| {name} | {fmt_ms(res['q1']) if 'q1' in res else '–'} | "
            f"{fmt_ms(res['q2']) if 'q2' in res else '–'} | {fmt_ms(res['q3'])} |"
        )
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
