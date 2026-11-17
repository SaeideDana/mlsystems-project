"""Lab 3 Step 5: Run der aktuellen Regel (R2) als Modell, mit vollständiger Herkunft (data lineage).

Ablauf: Snapshot-ID ZUERST lesen, dann alle Daten mit AT (VERSION => id) lesen, Mediane je Zonenpaar nur auf train fitten,
MAE auf validation auswerten (test bleibt gesperrt), und einen Run-Datensatz in die Lake schreiben:
lake.ml.runs (eine Zeile pro Run) und lake.ml.run_metrics (eine Zeile pro Slice).

Aufruf aus dem Projektordner, nachdem src/D5_ingest.py die Clean-Schicht gebaut hat:
    uv run python src/run_rule.py --note "run 1: aktuelle Regel"
"""
import argparse
import os
import subprocess
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"   # relativ, wie in AGENTS.md und src/D5_ingest.py

MODEL = "zone_pair_median"
MODEL_SETTINGS = "Median-Dauer je (pickup_location_id, dropoff_location_id) auf train; Fallback: globaler Train-Median"
FEATURES = "pickup_location_id, dropoff_location_id"
DATA_DEFINITION = "lake.clean.trips mit exclusion_reason IS NULL, Split aus lake.clean.splits (beide AT VERSION)"


def parse_args() -> argparse.Namespace:
    """Parse the note for the run and the lake folder."""
    parser = argparse.ArgumentParser(description="Run the current rule (R2) and record it in the lake.")
    parser.add_argument("--note", required=True, help="Why this run, e.g. 'run 1: aktuelle Regel'")
    parser.add_argument("--author", default=None, help="Author of the lake snapshot. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="Allow a run with uncommitted code (recorded as git_dirty = true). Not for report runs.")
    return parser.parse_args()


def git(*args: str) -> str:
    """Run a git command in the project root and return its output."""
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def git_state() -> tuple[str, bool]:
    """Return the current commit and whether the working tree has uncommitted changes."""
    return git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))


def connect(lake_dir: str) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with the project resource limits and the lake attached (the run needs no warehouse)."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    con.execute("INSTALL ducklake")
    con.execute("LOAD ducklake")
    con.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/')")
    return con


def read_snapshot_id(con: duckdb.DuckDBPyConnection) -> int:
    """Read the current snapshot ID; everything the run reads afterwards uses exactly this version."""
    return con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]


def run_sql_file(con: duckdb.DuckDBPyConnection, name: str, version: int) -> None:
    """Run one SQL file from sql/, with the snapshot ID filled in."""
    con.execute((ROOT / "sql" / name).read_text().replace("{version}", str(version)))


def split_definition(con: duckdb.DuckDBPyConnection, version: int) -> str:
    """The split definition as text, read from lake.clean.splits in the same snapshot."""
    return con.execute(f"""
        SELECT string_agg(split || ': ' || strftime(pickup_from, '%Y-%m-%d') || ' bis vor '
                          || strftime(pickup_to, '%Y-%m-%d'), '; ' ORDER BY pickup_from)
        FROM lake.clean.splits AT (VERSION => {version})
    """).fetchone()[0]


def row_counts(con: duckdb.DuckDBPyConnection) -> tuple[int, int, int]:
    """Training rows, validation rows, and validation rows that used the fallback."""
    return con.execute("""
        SELECT (SELECT COUNT(*) FROM run_data WHERE split = 'train'),
               (SELECT COUNT(*) FROM run_predictions),
               (SELECT COUNT(*) FROM run_predictions WHERE is_fallback)
    """).fetchone()


def write_run_record(con: duckdb.DuckDBPyConnection, author: str, record: dict) -> int:
    """Write the run and its metrics to lake.ml in one transaction (= one snapshot); return the run ID."""
    con.execute("BEGIN")
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS lake.ml")
        con.execute("""
            CREATE TABLE IF NOT EXISTS lake.ml.runs (
                run_id INTEGER, run_time TIMESTAMP, note VARCHAR,
                model VARCHAR, model_settings VARCHAR, features VARCHAR,
                snapshot_id BIGINT, git_commit VARCHAR, git_dirty BOOLEAN,
                split_definition VARCHAR, data_definition VARCHAR,
                n_train BIGINT, n_validation BIGINT, n_validation_fallback BIGINT,
                mae_validation_min DOUBLE
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS lake.ml.run_metrics (
                run_id INTEGER, split VARCHAR, slice_type VARCHAR, slice VARCHAR,
                n BIGINT, mae_min DOUBLE, mae_usd DOUBLE, mean_error_min DOUBLE
            )
        """)
        run_id = con.execute("SELECT COALESCE(MAX(run_id), 0) + 1 FROM lake.ml.runs").fetchone()[0]
        con.execute("CALL lake.set_commit_message(?, ?)",
                    [author, f"run {run_id}: {record['note']} (liest Snapshot {record['snapshot_id']})"])
        con.execute("""
            INSERT INTO lake.ml.runs VALUES
                (?, now()::TIMESTAMP, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [run_id, record["note"], MODEL, MODEL_SETTINGS, FEATURES,
              record["snapshot_id"], record["git_commit"], record["git_dirty"],
              record["split_definition"], DATA_DEFINITION,
              record["n_train"], record["n_validation"], record["n_fallback"], record["mae"]])
        con.execute("""
            INSERT INTO lake.ml.run_metrics
            SELECT ?, 'validation', slice_type, slice, n, mae_min, mae_usd, mean_error_min
            FROM run_metrics
        """, [run_id])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return run_id


def print_metrics(con: duckdb.DuckDBPyConnection) -> None:
    """Print the validation metrics per slice."""
    print(f"\n{'Slice-Typ':<15}{'Slice':<26}{'N':>11}{'MAE (min)':>11}{'MAE ($)':>9}{'Fehler (min)':>14}")
    for slice_type, slice_, n, mae, usd, err in con.execute("""
        SELECT slice_type, slice, n, mae_min, mae_usd, mean_error_min
        FROM run_metrics
        ORDER BY CASE slice_type WHEN 'alle' THEN 1 WHEN 'pickup_borough' THEN 2
                                 WHEN 'service_type' THEN 3 ELSE 4 END, mae_min DESC
    """).fetchall():
        print(f"{slice_type:<15}{slice_:<26}{n:>11,}{mae:>11.2f}{usd:>9.2f}{err:>14.2f}")


def main() -> None:
    """Read the snapshot first, fit on train, evaluate on validation, record the run in the lake."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade sind relativ zum Projektordner

    git_commit, git_dirty = git_state()
    if git_dirty and not args.allow_dirty:
        raise SystemExit("Uncommitted changes: commit the code first, so the run can name its exact code (git_commit).")
    author = args.author or git("config", "user.name") or "unknown"

    con = connect(args.lake_dir)
    try:
        snapshot_id = read_snapshot_id(con)                                  # 1. Snapshot zuerst
        print(f"Run liest Snapshot {snapshot_id}, Code {git_commit[:7]}{' (dirty)' if git_dirty else ''}")

        run_sql_file(con, "30_run_rule_predictions.sql", snapshot_id)        # 2. fit auf train, predict auf validation
        run_sql_file(con, "31_run_metrics.sql", snapshot_id)                 # 3. MAE je Slice
        n_train, n_validation, n_fallback = row_counts(con)
        mae = con.execute(
            "SELECT mae_min FROM run_metrics WHERE slice_type = 'alle'"
        ).fetchone()[0]

        run_id = write_run_record(con, author, {                             # 4. Run-Datensatz in die Lake
            "note": args.note, "snapshot_id": snapshot_id,
            "git_commit": git_commit, "git_dirty": git_dirty,
            "split_definition": split_definition(con, snapshot_id),
            "n_train": n_train, "n_validation": n_validation, "n_fallback": n_fallback, "mae": mae,
        })

        print(f"Run {run_id}: train {n_train:,} Fahrten, validation {n_validation:,} Fahrten "
              f"(davon {n_fallback:,} mit Fallback)")
        print(f"MAE validation: {mae:.2f} min ({mae * 0.70:.2f} $)")
        print_metrics(con)
    finally:
        con.close()


if __name__ == "__main__":
    main()
