"""Lab 3 Step 6 (Audit drill, R5): einen alten Run nur aus seinem Run-Datensatz neu bauen.

Der Regulator fragt nach einem Run. Dieses Skript benutzt nur, was der Run in lake.ml.runs gespeichert hat:
- snapshot_id: die Daten (clean.trips und clean.splits) genau in diesem Snapshot (AT VERSION),
- git_commit:  den SQL-Code genau aus diesem Commit (git show <commit>:sql/...), nicht den heutigen Code.
Dann rechnet es die Validation-MAE neu und vergleicht sie mit der gespeicherten Zahl. Es schreibt nichts in die Lake.

Aufruf aus dem Projektordner:
    uv run python src/audit_run.py --run-id 1
"""
import argparse
import os
import subprocess
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"   # relativ, wie in AGENTS.md


def parse_args() -> argparse.Namespace:
    """Parse the run to rebuild and the lake folder."""
    parser = argparse.ArgumentParser(description="Rebuild a recorded run from its record and compare the MAE.")
    parser.add_argument("--run-id", type=int, required=True, help="run_id in lake.ml.runs")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    return parser.parse_args()


def connect(lake_dir: str) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with the project resource limits and the lake attached read-only."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    con.execute("INSTALL ducklake")
    con.execute("LOAD ducklake")
    con.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/', READ_ONLY)")
    return con


def read_run_record(con: duckdb.DuckDBPyConnection, run_id: int) -> dict:
    """Read what the run recorded: snapshot, code version, split definition and its MAE."""
    row = con.execute(f"""
        SELECT snapshot_id, git_commit, git_dirty, split_definition, n_train, n_validation, mae_validation_min, note
        FROM lake.ml.runs
        WHERE run_id = {run_id}
    """).fetchone()
    if row is None:
        raise SystemExit(f"Run {run_id} ist nicht in lake.ml.runs.")
    keys = ["snapshot_id", "git_commit", "git_dirty", "split_definition", "n_train", "n_validation", "mae", "note"]
    return dict(zip(keys, row))


def sql_from_commit(commit: str, name: str) -> str:
    """The SQL file exactly as it was in the recorded commit (not today's version)."""
    return subprocess.run(["git", "show", f"{commit}:sql/{name}"], cwd=ROOT,
                          capture_output=True, text=True, check=True).stdout


def rebuild(con: duckdb.DuckDBPyConnection, record: dict) -> tuple[int, int, float, str]:
    """Rerun the recorded code on the recorded snapshot; return train rows, validation rows, MAE, split definition."""
    version = record["snapshot_id"]
    for name in ("30_run_rule_predictions.sql", "31_run_metrics.sql"):
        con.execute(sql_from_commit(record["git_commit"], name).replace("{version}", str(version)))
    n_train, n_validation = con.execute("""
        SELECT (SELECT COUNT(*) FROM run_data WHERE split = 'train'), (SELECT COUNT(*) FROM run_predictions)
    """).fetchone()
    mae = con.execute("SELECT mae_min FROM run_metrics WHERE slice_type = 'alle'").fetchone()[0]
    splits = con.execute(f"""
        SELECT string_agg(split || ': ' || strftime(pickup_from, '%Y-%m-%d') || ' bis vor '
                          || strftime(pickup_to, '%Y-%m-%d'), '; ' ORDER BY pickup_from)
        FROM lake.clean.splits AT (VERSION => {version})
    """).fetchone()[0]
    return n_train, n_validation, mae, splits


def main() -> None:
    """Read the run record, rebuild the run from it, and compare."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade sind relativ zum Projektordner

    con = connect(args.lake_dir)
    try:
        record = read_run_record(con, args.run_id)
        current = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]
        print(f"Run {args.run_id} ({record['note']}): Snapshot {record['snapshot_id']}, "
              f"Code {record['git_commit'][:7]}{' (dirty!)' if record['git_dirty'] else ''}; "
              f"die Lake ist heute bei Snapshot {current}")

        n_train, n_validation, mae, splits = rebuild(con, record)

        print(f"\n{'':<22}{'gespeichert':>24}{'neu gebaut':>24}")
        print(f"{'Train-Fahrten':<22}{record['n_train']:>24,}{n_train:>24,}")
        print(f"{'Validation-Fahrten':<22}{record['n_validation']:>24,}{n_validation:>24,}")
        print(f"{'MAE validation (min)':<22}{record['mae']:>24.12f}{mae:>24.12f}")
        print(f"Split-Definition gleich: {splits == record['split_definition']}")

        same = (n_train == record["n_train"] and n_validation == record["n_validation"]
                and abs(mae - record["mae"]) < 1e-9 and splits == record["split_definition"])
        print("\nErgebnis:", "Run neu gebaut, alles gleich." if same else "ABWEICHUNG: Run ist nicht reproduzierbar.")
        if same and mae != record["mae"]:
            print(f"(Unterschied in der MAE nur {abs(mae - record['mae']):.1e} min: Rundung der Gleitkomma-Summe, "
                  "weil DuckDB mit 2 Threads in anderer Reihenfolge addieren kann.)")
    finally:
        con.close()


if __name__ == "__main__":
    main()
