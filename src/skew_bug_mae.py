"""Lab 6 Step 5: Was macht der absichtliche Service-Fehler mit der MAE auf test? ("Could you have found the bug by
looking at the MAE?")

Befehl (genau so im Terminal, aus dem Projektordner; Notebook-Kernel vorher schließen):
    uv run python src/skew_bug_mae.py --bug weather_gmt

Rechnet für ALLE test-Fahrten die Features zweimal mit derselben Feature-SQL (sql/39) und den Batch-Tabellen des
Feature-Snapshots der Registry: einmal richtig, einmal mit dem Fehler, den src/serve.py mit QUOTECAB_BUG einbaut
(apply_bug(), dieselbe Funktion). Dann sagt das registrierte Modell (sha256 geprüft) beide Male voraus; gedruckt werden
MAE und mittlerer Fehler gesamt, wie viele Fahrten eine andere Quote bekommen, und je Slice. Schreibt nichts in die Lake.
Die richtige MAE muss die MAE des test-Runs der Registry sein (Kontrolle).
"""
import argparse
import os
from pathlib import Path

import duckdb
import joblib
import numpy as np
from threadpoolctl import threadpool_limits

from build_features import BATCH_TABLES, BOOKING_FEATURES_SQL
from serve import BUGS, apply_bug, sha256_of


ROOT = Path(__file__).resolve().parent.parent
THREADS = 2


def parse_args() -> argparse.Namespace:
    """Parse the bug and the lake folder."""
    parser = argparse.ArgumentParser(description="Test MAE of the registered model with and without a serving bug.")
    parser.add_argument("--bug", required=True, choices=sorted(BUGS), help="The deliberate bug of src/serve.py")
    parser.add_argument("--lake-dir", default="data/lake", help="DuckLake folder (other folders only for tests)")
    parser.add_argument("--split", default="test", choices=["test", "validation"],
                        help="Split to evaluate. Default: test; validation only to check the script")
    return parser.parse_args()


def connect(lake_dir: str) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with the project limits and the lake attached read-only."""
    db = duckdb.connect()
    db.execute("SET memory_limit='3GB'")
    db.execute(f"SET threads={THREADS}")
    db.execute("INSTALL ducklake")
    db.execute("LOAD ducklake")
    db.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/', READ_ONLY)")
    return db


def serving_row(db) -> dict:
    """The serving registry row and the MAE of its test run."""
    row = db.execute("SELECT run_id, model_file, model_sha256, feature_snapshot, features, mae_test_min "
                     "FROM lake.ml.model_registry WHERE status = 'serving'").fetchone()
    return dict(zip(["run_id", "model_file", "sha256", "snapshot", "features", "mae_test"], row))


def test_features(db, snapshot: int, features: list[str], bug: str | None, split: str = "test") -> dict:
    """Features of all test trips through sql/39 (batch tables of the snapshot, optionally with the bug), label, slices."""
    for name, columns in BATCH_TABLES.items():
        db.execute(f"CREATE OR REPLACE TABLE batch_{name} AS "
                   f"SELECT {columns} FROM lake.features.{name} AT (VERSION => {snapshot})")
    apply_bug(db, bug)
    db.execute((ROOT / "sql" / "38_training_requests.sql").read_text())
    db.execute("CREATE OR REPLACE TEMP VIEW requests AS SELECT trip_id AS request_id, pickup_datetime, "
               "pickup_location_id, dropoff_location_id, service_type, trip_distance, fare_type "
               f"FROM training_trips WHERE split = '{split}'")
    cols = ", ".join(f"b.{f}" for f in features)
    return db.execute(f"""
        SELECT t.trip_id, t.duration_min, t.pickup_borough, t.fare_type, {cols}
        FROM ({BOOKING_FEATURES_SQL.read_text()}) AS b JOIN training_trips AS t ON t.trip_id = b.request_id
        ORDER BY t.trip_id
    """).fetchnumpy()


def main() -> None:
    """Predict all test trips with and without the bug and print the comparison."""
    args = parse_args()
    os.chdir(ROOT)
    db = connect(args.lake_dir)
    try:
        reg = serving_row(db)
        if sha256_of(ROOT / reg["model_file"]) != reg["sha256"]:
            raise SystemExit(f"sha256 von {reg['model_file']} passt nicht zur Registry")
        model = joblib.load(ROOT / reg["model_file"])
        features = [f.strip() for f in reg["features"].split(",")]
        results = {}
        for label, bug in (("richtig", None), (f"Fehler {args.bug}", args.bug)):
            data = test_features(db, reg["snapshot"], features, bug, args.split)
            x = np.column_stack([np.asarray(data[f], dtype=np.float64) for f in features])
            with threadpool_limits(limits=THREADS):
                results[label] = (data, model.predict(x))
    finally:
        db.close()

    (good, p_good), (bad, p_bad) = results.values()
    assert (good["trip_id"] == bad["trip_id"]).all()
    y = np.asarray(good["duration_min"], dtype=np.float64)
    print(f"Run {reg['run_id']} ({reg['model_file']}), Feature-Snapshot {reg['snapshot']}, alle {len(y):,} "
          f"{args.split}-Fahrten")
    print(f"Fehler: {args.bug} ({BUGS[args.bug]})\n")
    print(f"{'':<22}{'MAE (min)':>11}{'mittl. Fehler':>15}")
    for label, p in (("richtig", p_good), (f"mit Fehler {args.bug}", p_bad)):
        print(f"{label:<22}{np.mean(np.abs(p - y)):>11.4f}{np.mean(p - y):>+15.4f}")
    if args.split == "test" and reg["mae_test"] is not None:
        print(f"Kontrolle: MAE des test-Runs in der Registry {reg['mae_test']:.4f}")
    changed = np.abs(p_bad - p_good) >= 1e-9
    print(f"\nFahrten mit anderer Quote: {int(changed.sum()):,} von {len(y):,} ({changed.mean():.1%}); "
          f"Änderung der Quote: Median {np.median(np.abs(p_bad - p_good)[changed]) if changed.any() else 0:.3f} min, "
          f"max {np.abs(p_bad - p_good).max():.3f} min")
    print(f"\n{'Slice':<28}{'N':>11}{'MAE richtig':>13}{'MAE Fehler':>12}")
    for column in ("pickup_borough", "fare_type"):
        for value in sorted(set(good[column])):
            m = good[column] == value
            print(f"{column + ' = ' + str(value):<28}{int(m.sum()):>11,}{np.mean(np.abs(p_good[m] - y[m])):>13.4f}"
                  f"{np.mean(np.abs(p_bad[m] - y[m])):>12.4f}")


if __name__ == "__main__":
    main()
