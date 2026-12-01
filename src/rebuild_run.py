"""R5 (Lab 5 Check-off: "Rebuild one run from its record"): einen Modell-Run nur aus seinem Run-Datensatz neu bauen.

Befehl (genau so im Terminal, aus dem Projektordner; Notebook-Kernel vorher schließen, ein Fit braucht bis zu 3 GB):
    uv run python src/rebuild_run.py --run-id 17

Benutzt nur, was der Run in lake.ml.runs und lake.ml.run_costs gespeichert hat:
- snapshot_id:      die Feature-Tabelle lake.features.trips genau in diesem Snapshot (AT VERSION), nur train und validation
                    (test wird nicht gelesen); bei einem DEV-Run dasselbe reservoir-Sample von train wie damals,
- model, model_settings, features: Modellklasse, Einstellungen (mit monotonic_cst) und Feature-Liste,
- mae_validation_min, n_train, n_validation: zum Vergleich,
- git_commit:       wird gedruckt; das Skript sagt, ob sich der Trainings-Code seit diesem Commit geändert hat,
- model_path:       die gespeicherte Modelldatei: ihre Vorhersagen werden mit denen des neuen Fits verglichen.
Fittet neu, sagt validation voraus und vergleicht. Schreibt nichts in die Lake und speichert kein Modell.
Für Läufe der Regel (Lab 3) gibt es src/audit_run.py.
"""
import argparse
import ast
import os
import re
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from threadpoolctl import threadpool_limits

from train_forest import LABEL, connect, git, load_split
from train_model import THREADS, as_matrix64


ROOT = Path(__file__).resolve().parent.parent
TABLE = "lake.features.trips"
MODEL_CLASSES = {"HistGradientBoostingRegressor": HistGradientBoostingRegressor,
                 "RandomForestRegressor": RandomForestRegressor}
TRAINING_CODE = ["src/train_model.py", "src/train_forest.py"]
TOLERANCE_MIN = 1e-9


def parse_args() -> argparse.Namespace:
    """Parse the run to rebuild and the lake folder."""
    parser = argparse.ArgumentParser(description="Rebuild a model run from its record and compare with the record.")
    parser.add_argument("--run-id", type=int, required=True, help="Run ID of a model run (validation run with a model file)")
    parser.add_argument("--lake-dir", default="data/lake", help="DuckLake folder (other folders only for tests)")
    return parser.parse_args()


def read_record(con, run_id: int) -> dict:
    """The run record and the path of its model file."""
    row = con.execute("""
        SELECT r.note, r.model, r.model_settings, r.features, r.snapshot_id, r.git_commit, r.git_dirty,
               r.data_definition, r.n_train, r.n_validation, r.mae_validation_min, c.model_path
        FROM lake.ml.runs AS r LEFT JOIN lake.ml.run_costs AS c USING (run_id)
        WHERE r.run_id = ?
    """, [run_id]).fetchone()
    if row is None:
        raise SystemExit(f"Run {run_id} steht nicht in lake.ml.runs")
    keys = ["note", "model", "settings", "features", "snapshot", "git_commit", "git_dirty", "data_definition",
            "n_train", "n_validation", "mae", "model_path"]
    record = dict(zip(keys, row))
    if record["model"] not in MODEL_CLASSES:
        raise SystemExit(f"Run {run_id} ist kein Modell-Run ({record['model']}); für die Regel: src/audit_run.py")
    if record["mae"] is None:
        raise SystemExit(f"Run {run_id} hat keine validation-MAE (z. B. ein test-Run); bitte den Modell-Run angeben")
    return record


def dev_sample(data_definition: str) -> int | None:
    """The reservoir size of a DEV run (train as a sample), read from its data definition; None = all of train."""
    match = re.search(r"reservoir\((\d+) ROWS\)", data_definition or "")
    return int(match.group(1)) if match else None


def code_changed_since(commit: str) -> bool:
    """Whether the training code differs between the run's commit and the current working tree."""
    return bool(git("diff", "--name-only", commit, "--", *TRAINING_CODE))


def main() -> None:
    """Read the record, load the same data, fit the same model, compare MAE and predictions."""
    args = parse_args()
    os.chdir(ROOT)
    con = connect(args.lake_dir)
    try:
        record = read_record(con, args.run_id)
        current = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]
        features = [f.strip() for f in record["features"].split(",")]
        sample = dev_sample(record["data_definition"])
        train = load_split(con, TABLE, record["snapshot"], "train", features + [LABEL], sample)
        validation = load_split(con, TABLE, record["snapshot"], "validation", features + [LABEL])
    finally:
        con.close()

    settings = ast.literal_eval(record["settings"])
    x_train, y_train = as_matrix64(train, features), np.asarray(train[LABEL], dtype=np.float64)
    x_val, y_val = as_matrix64(validation, features), np.asarray(validation[LABEL], dtype=np.float64)
    del train, validation
    print(f"Run {args.run_id} ({record['note']})")
    print(f"  Datensatz: {record['model']} {settings}")
    print(f"  Daten: {TABLE} AT VERSION {record['snapshot']} (die Lake ist heute bei Snapshot {current}); "
          f"train {'reservoir(' + str(sample) + ' ROWS) REPEATABLE (42)' if sample else 'ganz'}; {len(features)} Features")
    changed = code_changed_since(record["git_commit"])
    print(f"  Code: Commit {record['git_commit'][:7]} (dirty: {record['git_dirty']}); Trainings-Code seitdem geändert: "
          f"{'ja' if changed else 'nein'} ({', '.join(TRAINING_CODE)})\n")

    with threadpool_limits(limits=THREADS):
        start = time.perf_counter()
        model = MODEL_CLASSES[record["model"]](**settings).fit(x_train, y_train)
        seconds = time.perf_counter() - start
        rebuilt = model.predict(x_val)
        saved = joblib.load(ROOT / record["model_path"]).predict(x_val) if record["model_path"] else None
    mae = float(np.mean(np.abs(rebuilt - y_val)))

    print(f"{'':<28}{'gespeichert':>22}{'neu gebaut':>22}")
    print(f"{'Train-Fahrten':<28}{record['n_train']:>22,}{len(y_train):>22,}")
    print(f"{'Validation-Fahrten':<28}{record['n_validation']:>22,}{len(y_val):>22,}")
    print(f"{'MAE validation (min)':<28}{record['mae']:>22.12f}{mae:>22.12f}")
    print(f"Fit: {seconds:.1f} s")
    same_rows = record["n_train"] == len(y_train) and record["n_validation"] == len(y_val)
    same_mae = abs(mae - record["mae"]) < TOLERANCE_MIN
    if saved is not None:
        diff = float(np.max(np.abs(rebuilt - saved)))
        print(f"Vorhersagen neu gebaut gegen gespeicherte Modelldatei ({record['model_path']}): größter Unterschied "
              f"{diff:.3e} min auf {len(y_val):,} validation-Fahrten")
    ok = same_rows and same_mae
    print(f"\nErgebnis: {'Run neu gebaut, alles gleich.' if ok else 'NICHT gleich, siehe oben.'}")
    if ok and abs(mae - record["mae"]) > 0:
        print(f"(Unterschied in der MAE nur {abs(mae - record['mae']):.1e} min: Rundung der Gleitkomma-Summe.)")


if __name__ == "__main__":
    main()
