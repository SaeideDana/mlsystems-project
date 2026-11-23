"""Lab 4 Step 3: Random Forest mit festen Einstellungen auf der Feature-Tabelle, aufgezeichnet als Run (wie Lab 3, Run 1).

Ablauf:
1. Snapshot-ID ZUERST lesen; alle Daten danach mit AT (VERSION => id).
2. Nur die Feature-Spalten laden (explizite Liste, kein SELECT *), als numerische Arrays; fit auf train.
3. Vorhersage auf validation (test wird nicht gelesen), MAE je Slice mit sql/31_run_metrics.sql (wie die Lab-3-Regel).
4. Run-Datensatz in lake.ml.runs und lake.ml.run_metrics, in EINER Transaktion: Snapshot, git commit, Splits,
   Zeilenzahlen, Metriken je Slice, Modellname, Einstellungen und Feature-Liste.

Aufruf aus dem Projektordner (Notebook-Kernel vorher schließen: ein Run braucht rund 2 GB):
    Run A (13 Features): uv run python src/train_forest.py --note "run A: 13 Booking-time-Features, mit permutation importance" --importance 100000
    Run B (+ fare_amount): uv run python src/train_forest.py --note "run B: A + fare_amount (Leakage)" --table lake.leakage.trips_fare --importance 100000
    Run C (Median from February): uv run python src/train_forest.py --note "run C: zone_pair_median aus dem eigenen Zeitraum (Leakage)" --table lake.leakage.trips_own_period_median 
    Run D (observed weather): uv run python src/train_forest.py --note "run D: observed statt forecast weather (Leakage)" --table lake.leakage.trips_observed_weather
    Runs E1-E3 (Step 5): siehe src/build_features.py
Optionen: --table (andere Feature-Tabelle, z. B. eine Leakage-Tabelle in Step 4), --features (nur diese Feature-Spalten),
--dev-sample N (Reservoir-Sample von train, nur zum Testen), --importance N (Permutation importance auf einem
Reservoir-Sample von N validation-Fahrten, Step 4).
"""
import argparse
import os
import subprocess
import time
from pathlib import Path

import duckdb
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance

from build_features import NON_FEATURE_COLUMNS   # Label, Split, Slices: eine Definition (src/ liegt im sys.path)


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"
DEFAULT_TABLE = "lake.features.trips"
LABEL = "duration_min"
SLICE_COLUMNS = ["pickup_borough", "service_type", "fahrtart", "zone_pair_level"]

# Feste Einstellungen aus labs/lab4.md, Step 3. Keine Tuning-Option: in Lab 4 ändert sich nur die Feature-Liste.
MODEL = "RandomForestRegressor"
FOREST_SETTINGS = {"n_estimators": 100, "max_samples": 0.1, "min_samples_leaf": 50, "max_features": 0.5,
                   "n_jobs": 2, "random_state": 42}
IMPORTANCE_REPEATS = 5   # jede Spalte 5-mal mischen; Mittelwert und Standardabweichung der MAE-Zunahme


def parse_args() -> argparse.Namespace:
    """Parse the run note, the feature table, an optional feature subset and the lake folder."""
    parser = argparse.ArgumentParser(description="Train the fixed random forest and record the run in the lake.")
    parser.add_argument("--note", required=True, help="Why this run, e.g. 'run A: alle Booking-time-Features'")
    parser.add_argument("--table", default=DEFAULT_TABLE, help=f"Feature table in the lake. Default: {DEFAULT_TABLE}")
    parser.add_argument("--features", default=None,
                        help="Comma-separated feature columns. Default: all feature columns of the table")
    parser.add_argument("--dev-sample", type=int, default=None,
                        help="Train on a reservoir sample of N train rows (development only, not for the report)")
    parser.add_argument("--importance", type=int, default=None,
                        help="Permutation importance on a reservoir sample of N validation rows (Step 4)")
    parser.add_argument("--author", default=None, help="Author of the lake snapshot. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="Allow a run with uncommitted code (recorded as git_dirty = true). Not for report runs.")
    return parser.parse_args()


def git(*args: str) -> str:
    """Run a git command in the project root and return its output."""
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def connect(lake_dir: str) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with the project resource limits and the lake attached."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    con.execute("INSTALL ducklake")
    con.execute("LOAD ducklake")
    con.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/')")
    return con


def choose_features(con: duckdb.DuckDBPyConnection, table: str, version: int, requested: str | None) -> list[str]:
    """The explicit feature list: the table's feature columns at this snapshot, or the requested subset of them."""
    columns = [row[0] for row in con.execute(f"DESCRIBE SELECT * FROM {table} AT (VERSION => {version})").fetchall()]
    available = [c for c in columns if c not in NON_FEATURE_COLUMNS]
    if requested is None:
        return available
    features = [c.strip() for c in requested.split(",") if c.strip()]
    if not features:
        raise SystemExit("--features ist leer (ist die Shell-Variable $A gesetzt? Siehe src/build_features.py)")
    unknown = [c for c in features if c not in available]
    if unknown:
        raise SystemExit(f"Keine Feature-Spalten von {table}: {unknown}")
    return features


def load_split(con: duckdb.DuckDBPyConnection, table: str, version: int, split: str, columns: list[str],
               sample: int | None = None) -> dict[str, np.ndarray]:
    """Load only the given columns of one split as numpy arrays, in a fixed row order (reproducible fit)."""
    cols = ", ".join(columns)
    source = f"SELECT {cols} FROM {table} AS f AT (VERSION => {version}) WHERE split = '{split}'"
    if sample is not None:
        con.execute("SET threads=1")   # reservoir sample is only repeatable single-threaded (Lab 3)
        source = f"SELECT * FROM ({source}) USING SAMPLE reservoir({sample} ROWS) REPEATABLE (42)"
    data = con.execute(f"SELECT {cols} FROM ({source}) ORDER BY ALL").fetchnumpy()
    con.execute("SET threads=2")
    return data


def as_matrix(data: dict[str, np.ndarray], features: list[str]) -> np.ndarray:
    """Feature columns as one float32 matrix (the forest works in float32 anyway)."""
    return np.column_stack([np.asarray(data[f], dtype=np.float32) for f in features])


def permutation_scores(con: duckdb.DuckDBPyConnection, forest: RandomForestRegressor, table: str, version: int,
                       features: list[str], n_rows: int) -> list[tuple[str, float, float]]:
    """Permutation importance on a repeatable validation sample: how much the MAE (min) grows when one column is shuffled."""
    sample = load_split(con, table, version, "validation", features + [LABEL], n_rows)
    result = permutation_importance(forest, as_matrix(sample, features), np.asarray(sample[LABEL], dtype=np.float64),
                                    scoring="neg_mean_absolute_error", n_repeats=IMPORTANCE_REPEATS,
                                    random_state=42, n_jobs=1)
    scores = [(f, float(m), float(sd)) for f, m, sd in zip(features, result.importances_mean, result.importances_std)]
    return sorted(scores, key=lambda row: -row[1])


def split_definition(con: duckdb.DuckDBPyConnection, version: int) -> str:
    """The split definition as text, read from lake.clean.splits in the same snapshot (same text as Lab 3 runs)."""
    return con.execute(f"""
        SELECT string_agg(split || ': ' || strftime(pickup_from, '%Y-%m-%d') || ' bis vor '
                          || strftime(pickup_to, '%Y-%m-%d'), '; ' ORDER BY pickup_from)
        FROM lake.clean.splits AT (VERSION => {version})
    """).fetchone()[0]


def evaluate(con: duckdb.DuckDBPyConnection, validation: dict[str, np.ndarray], prediction: np.ndarray) -> float:
    """Build TEMP run_predictions and run sql/31_run_metrics.sql (same slices as the Lab 3 rule); return overall MAE."""
    frame = {"prediction": prediction.astype(np.float64), LABEL: validation[LABEL]}
    frame.update({c: validation[c] for c in SLICE_COLUMNS})
    import pandas as pd   # only for handing the arrays to DuckDB
    con.register("prediction_frame", pd.DataFrame(frame))
    con.execute("CREATE OR REPLACE TEMP TABLE run_predictions AS SELECT * FROM prediction_frame")
    con.unregister("prediction_frame")
    con.execute((ROOT / "sql" / "31_run_metrics.sql").read_text())
    return con.execute("SELECT mae_min FROM run_metrics WHERE slice_type = 'alle'").fetchone()[0]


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
        """)   # gleiches Schema wie in src/run_rule.py; nötig, wenn noch kein Regel-Run in dieser Lake liegt
        run_id = con.execute("SELECT COALESCE(MAX(run_id), 0) + 1 FROM lake.ml.runs").fetchone()[0]
        con.execute("CALL lake.set_commit_message(?, ?)",
                    [author, f"run {run_id}: {record['note']} (liest Snapshot {record['snapshot_id']})"])
        con.execute("INSERT INTO lake.ml.runs VALUES (?, now()::TIMESTAMP, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [run_id, record["note"], record.get("model", MODEL), record["settings"], record["features"],
                     record["snapshot_id"], record["git_commit"], record["git_dirty"],
                     record["split_definition"], record["data_definition"],
                     record["n_train"], record["n_validation"], record["n_fallback"], record["mae"]])
        con.execute("""
            INSERT INTO lake.ml.run_metrics
            SELECT ?, 'validation', slice_type, slice, n, mae_min, mae_usd, mean_error_min FROM run_metrics
        """, [run_id])
        if record.get("after_insert"):   # z. B. Kosten eines Runs (src/train_model.py), im selben Snapshot
            record["after_insert"](con, run_id)
        if record.get("importance"):
            con.execute("""
                CREATE TABLE IF NOT EXISTS lake.ml.run_feature_importance (
                    run_id INTEGER, feature VARCHAR, importance_mae_min DOUBLE, importance_std_min DOUBLE,
                    n_validation_sample BIGINT, n_repeats INTEGER
                )
            """)
            for feature, mean, std in record["importance"]:
                con.execute("INSERT INTO lake.ml.run_feature_importance VALUES (?, ?, ?, ?, ?, ?)",
                            [run_id, feature, mean, std, record["importance_rows"], IMPORTANCE_REPEATS])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return run_id


def print_metrics(con: duckdb.DuckDBPyConnection) -> None:
    """Print the validation metrics per slice."""
    print(f"\n{'Slice-Typ':<15}{'Slice':<26}{'N':>11}{'MAE (min)':>11}{'MAE ($)':>9}{'Fehler (min)':>14}")
    for slice_type, slice_, n, mae, usd, err in con.execute("""
        SELECT slice_type, slice, n, mae_min, mae_usd, mean_error_min FROM run_metrics
        ORDER BY CASE slice_type WHEN 'alle' THEN 1 WHEN 'pickup_borough' THEN 2
                                 WHEN 'service_type' THEN 3 ELSE 4 END, mae_min DESC
    """).fetchall():
        print(f"{slice_type:<15}{slice_:<26}{n:>11,}{mae:>11.2f}{usd:>9.2f}{err:>14.2f}")


def main() -> None:
    """Snapshot first, fit the fixed forest on train, evaluate on validation, record the run."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade sind relativ zum Projektordner
    git_commit, git_dirty = git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    if git_dirty and not args.allow_dirty:
        raise SystemExit("Uncommitted changes: commit the code first, so the run can name its exact code (git_commit).")
    author = args.author or git("config", "user.name") or "unknown"

    con = connect(args.lake_dir)
    try:
        version = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]   # 1. Snapshot zuerst
        features = choose_features(con, args.table, version, args.features)
        print(f"Run liest {args.table} in Snapshot {version}, Code {git_commit[:7]}{' (dirty)' if git_dirty else ''}")
        print(f"{len(features)} Features: {', '.join(features)}")

        t0 = time.perf_counter()                                                          # 2. fit auf train
        train = load_split(con, args.table, version, "train", features + [LABEL], args.dev_sample)
        x_train, y_train = as_matrix(train, features), np.asarray(train[LABEL], dtype=np.float64)
        del train
        t1 = time.perf_counter()
        forest = RandomForestRegressor(**FOREST_SETTINGS).fit(x_train, y_train)
        n_train = len(y_train)
        del x_train, y_train
        t2 = time.perf_counter()

        validation = load_split(con, args.table, version, "validation", features + [LABEL] + SLICE_COLUMNS)
        prediction = forest.predict(as_matrix(validation, features))                     # 3. validation
        importance = None
        if args.importance:
            importance = permutation_scores(con, forest, args.table, version, features, args.importance)
        del forest
        mae = evaluate(con, validation, prediction)
        n_validation = len(prediction)
        n_fallback = int(np.sum(validation["zone_pair_level"] != "zone_pair"))
        t3 = time.perf_counter()
        print(f"Zeit: laden train {t1 - t0:.0f} s, fit {t2 - t1:.0f} s, validation laden und vorhersagen {t3 - t2:.0f} s")

        data_definition = f"{args.table} AT VERSION {version}: fit auf train, Auswertung auf validation"
        if args.dev_sample:
            data_definition += f"; DEV: train als reservoir({args.dev_sample} ROWS) REPEATABLE (42)"
        run_id = write_run_record(con, author, {                                          # 4. Run-Datensatz
            "note": args.note, "settings": repr(FOREST_SETTINGS), "features": ", ".join(features),
            "snapshot_id": version, "git_commit": git_commit, "git_dirty": git_dirty,
            "split_definition": split_definition(con, version), "data_definition": data_definition,
            "n_train": n_train, "n_validation": n_validation, "n_fallback": n_fallback, "mae": mae,
            "importance": importance, "importance_rows": args.importance,
        })
        print(f"\nRun {run_id}: train {n_train:,} Fahrten, validation {n_validation:,} Fahrten "
              f"({n_fallback:,} ohne Zonenpaar im Vormonat)")
        print(f"MAE validation: {mae:.2f} min ({mae * 0.70:.2f} $)")
        print_metrics(con)
        if importance:
            print(f"\nPermutation importance (validation-Sample, {args.importance:,} Fahrten, reservoir REPEATABLE (42), "
                  f"{IMPORTANCE_REPEATS} Wiederholungen): Zunahme der MAE in Minuten, wenn die Spalte gemischt wird")
            for feature, mean, std in importance:
                print(f"  {feature:<28}{mean:>8.3f}  ± {std:.3f}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
