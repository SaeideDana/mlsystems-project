"""Lab 5: ein Modell aus einer festen Liste (Random Forest oder HistGradientBoosting) trainieren, auswerten, seine
Kosten messen und als Run aufzeichnen. Gleicher Ablauf und gleicher Run-Datensatz wie src/train_forest.py (Lab 4):
Snapshot zuerst, nur Feature-Spalten, fit auf train, MAE je Slice auf validation (test wird nicht gelesen).

Zusätzlich (labs/lab5.md, Step 1, "Cost"):
- Fit-Zeit (s), Spitzenspeicher des ganzen Prozesses (MB, inkl. Laden der Daten), Größe der Modelldatei (MB,
  joblib unkomprimiert, gespeichert unter data/models/run_<id>.joblib, git-ignoriert),
- Zeit für EINE Quote: eine validation-Zeile 1,000-mal vorhersagen, Median und 95. Perzentil in ms.
Die Kosten liegen in lake.ml.run_costs, im selben Snapshot wie der Run.

Modelle (MODELS unten; Einstellungen explizit, AGENTS.md "Model development"):
- rf: Random Forest mit den festen Einstellungen aus Lab 4 (= Run A)
- h0: HistGradientBoostingRegressor mit den Voreinstellungen von scikit-learn (loss, early_stopping explizit = Default)
- h1: HistGradientBoostingRegressor, absolute_error, ohne early stopping (labs/lab5.md, Step 1)
- h2: HistGradientBoostingRegressor mit den Parametern des besten Trials einer Optuna-Study (--study-name, Step 2);
  Study-Name steht in data_definition des Run-Datensatzes. --random-state N ändert nur den Seed (Seed-Rauschen).
  --monotonic trip_distance: dieselben Einstellungen, aber eine längere Strecke darf die Vorhersage nie verkürzen (Step 4).

Aufruf aus dem Projektordner (Notebook-Kernel vorher schließen; ein Fit braucht bis zu 3 GB):
    Run1 : uv run python src/train_model.py --model rf --note "run A (Kosten): Random Forest, 13 Features" --features "$A"
    Run 2: uv run python src/train_model.py --model h0 --note "run H0: gradient boosting, defaults" --features "$A"
    Run 3: uv run python src/train_model.py --model h1 --note "run H1: gradient boosting, absolute error" --features "$A"
    
Run A hat die 13 Features aus Lab 4; mit 16 Features in lake.features.trips braucht es --features "$A" (siehe
src/build_features.py).

Run H2: uv run python src/train_model.py --model h2 --study-name lab5_hgb_tpe --note "run H2: bester Trial aus lab5_hgb_tpe, ganzer Januar" --features "$A"
Run H2, mit random_state=0: uv run python src/train_model.py --model h2 --study-name lab5_hgb_tpe --random-state 0 --note "run H2 seed 0: Seed-Rauschen" --features "$A"
"""
import argparse
import os
import resource
import sys
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from threadpoolctl import threadpool_limits

from train_forest import (FOREST_SETTINGS, LABEL, SLICE_COLUMNS, choose_features, connect, evaluate, git,
                          load_split, print_metrics, split_definition, write_run_record)


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"
DEFAULT_TABLE = "lake.features.trips"
MODEL_DIR = Path("data/models")
N_QUOTES = 1000
THREADS = 2   # AGENTS.md: höchstens 2 Jobs/Threads (gilt auch für OpenMP in HistGradientBoosting)

# Die 13 Features von Run A (Lab 4); dieselbe Liste wie "$A" in src/build_features.py
RUN_A_FEATURES = ["hour_of_day", "day_of_week", "is_rush_hour", "is_federal_holiday", "is_school_break",
                  "zone_pair_median", "trip_distance", "is_flex_fare", "forecast_temperature_2m",
                  "forecast_precipitation", "forecast_rain", "forecast_snowfall", "forecast_wind_speed_10m"]
STUDY_STORAGE = "sqlite:///data/optuna/lab5.sqlite"   # dieselbe Datei wie in src/tune_hgb.py
H2_FIXED = {"loss": "absolute_error", "early_stopping": False, "random_state": 42}   # wie beim Tuning

MODELS = {
    "rf": (RandomForestRegressor, FOREST_SETTINGS),
    "h0": (HistGradientBoostingRegressor, {"loss": "squared_error", "early_stopping": "auto", "random_state": 42}),
    "h1": (HistGradientBoostingRegressor, {"loss": "absolute_error", "early_stopping": False, "max_iter": 300,
                                           "learning_rate": 0.1, "max_leaf_nodes": 63, "random_state": 42}),
}


def parse_args() -> argparse.Namespace:
    """Parse the model, the run note, the feature table and an optional feature subset."""
    parser = argparse.ArgumentParser(description="Train one model of a fixed list, measure its cost, record the run.")
    parser.add_argument("--model", required=True, choices=sorted(MODELS) + ["h2"],
                        help="Model preset (see MODELS); h2 = best parameters of --study-name")
    parser.add_argument("--note", required=True, help="Why this run, e.g. 'run H1: gradient boosting, absolute error'")
    parser.add_argument("--study-name", default=None,
                        help="Only for --model h2: Optuna study whose best parameters are refitted on all of train")
    parser.add_argument("--monotonic", default=None,
                        help="Comma-separated features whose effect must be non-decreasing (monotonic_cst = +1), "
                             "e.g. trip_distance (Step 4; only for gradient boosting)")
    parser.add_argument("--random-state", type=int, default=None,
                        help="Override random_state (e.g. 0 for the seed-noise check of H2)")
    parser.add_argument("--table", default=DEFAULT_TABLE, help=f"Feature table in the lake. Default: {DEFAULT_TABLE}")
    parser.add_argument("--features", default=None,
                        help="Comma-separated feature columns. Default: the 13 features of run A (RUN_A_FEATURES)")
    parser.add_argument("--dev-sample", type=int, default=None,
                        help="Train on a reservoir sample of N train rows (development only, not for the report)")
    parser.add_argument("--author", default=None, help="Author of the lake snapshot. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="Allow a run with uncommitted code (recorded as git_dirty = true). Not for report runs.")
    return parser.parse_args()


def best_params_from_study(study_name: str) -> dict:
    """The best trial's parameters of an Optuna study (data/optuna/lab5.sqlite), plus the fixed settings."""
    import optuna   # nur für H2 nötig
    study = optuna.load_study(study_name=study_name, storage=STUDY_STORAGE)
    return {**H2_FIXED, **study.best_trial.params}


def model_and_settings(args: argparse.Namespace) -> tuple[type, dict, str]:
    """Model class, explicit settings and where they come from (preset, or the best trial of a study for h2)."""
    if args.model == "h2":
        if not args.study_name:
            raise SystemExit("--model h2 braucht --study-name (die Optuna-Study aus src/tune_hgb.py)")
        settings, origin = best_params_from_study(args.study_name), f"bester Trial der Study {args.study_name}"
        model_class = HistGradientBoostingRegressor
    else:
        model_class, settings = MODELS[args.model]
        settings, origin = dict(settings), f"Voreinstellung {args.model}"
    if args.random_state is not None:
        settings["random_state"] = args.random_state
        origin += f", random_state={args.random_state}"
    return model_class, settings, origin


def as_matrix64(data: dict[str, np.ndarray], features: list[str]) -> np.ndarray:
    """Feature columns as one float64 matrix (gradient boosting would copy float32 anyway, AGENTS.md)."""
    return np.column_stack([np.asarray(data[f], dtype=np.float64) for f in features])


def peak_memory_mb() -> float:
    """Peak resident memory of this process so far (Linux reports KB, macOS bytes)."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 1024 / 1024 if sys.platform == "darwin" else peak / 1024


def quote_latency_ms(model, row: np.ndarray, repeats: int = N_QUOTES) -> tuple[float, float]:
    """Predict ONE row `repeats` times; return median and 95th percentile in milliseconds."""
    one = row.reshape(1, -1)
    model.predict(one)   # warm-up, nicht gemessen
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        model.predict(one)
        times.append((time.perf_counter() - start) * 1000)
    return float(np.median(times)), float(np.percentile(times, 95))


def save_model(model, path: Path) -> float:
    """Save the fitted model with joblib (uncompressed) and return the file size in MB."""
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)
    return path.stat().st_size / 1024 / 1024


def cost_writer(cost: dict, temp_path: Path):
    """Return a hook that renames the model file to run_<id>.joblib and writes lake.ml.run_costs (same transaction)."""
    def write(con, run_id: int) -> None:
        final = MODEL_DIR / f"run_{run_id}.joblib"
        temp_path.replace(final)
        con.execute("""
            CREATE TABLE IF NOT EXISTS lake.ml.run_costs (
                run_id INTEGER, fit_seconds DOUBLE, peak_memory_mb DOUBLE, model_file_mb DOUBLE, model_path VARCHAR,
                quote_median_ms DOUBLE, quote_p95_ms DOUBLE, n_quotes INTEGER, threads INTEGER
            )
        """)
        con.execute("INSERT INTO lake.ml.run_costs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [run_id, cost["fit_seconds"], cost["peak_memory_mb"], cost["model_file_mb"], str(final),
                     cost["quote_median_ms"], cost["quote_p95_ms"], N_QUOTES, THREADS])
        cost["model_path"] = str(final)
    return write


def main() -> None:
    """Snapshot first, fit the chosen model on train, evaluate on validation, measure cost, record the run."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade sind relativ zum Projektordner
    git_commit, git_dirty = git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    if git_dirty and not args.allow_dirty:
        raise SystemExit("Uncommitted changes: commit the code first, so the run can name its exact code (git_commit).")
    author = args.author or git("config", "user.name") or "unknown"
    model_class, settings, origin = model_and_settings(args)

    con = connect(args.lake_dir)
    try:
        version = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]   # 1. Snapshot zuerst
        features = choose_features(con, args.table, version,
                                   args.features if args.features is not None else ",".join(RUN_A_FEATURES))
        if args.monotonic:                                                               # Step 4: monotone Features
            if model_class is not HistGradientBoostingRegressor:
                raise SystemExit("--monotonic gibt es nur für HistGradientBoosting (h0, h1, h2)")
            increasing = [f.strip() for f in args.monotonic.split(",")]
            unknown = [f for f in increasing if f not in features]
            if unknown:
                raise SystemExit(f"--monotonic: keine Feature-Spalten: {unknown}")
            settings["monotonic_cst"] = [1 if f in increasing else 0 for f in features]
            origin += f"; monotonic_cst +1 für {', '.join(increasing)}"
        print(f"Run liest {args.table} in Snapshot {version}, Code {git_commit[:7]}{' (dirty)' if git_dirty else ''}")
        print(f"Modell {model_class.__name__} {settings} ({origin})")
        print(f"{len(features)} Features: {', '.join(features)}")

        train = load_split(con, args.table, version, "train", features + [LABEL], args.dev_sample)
        x_train, y_train = as_matrix64(train, features), np.asarray(train[LABEL], dtype=np.float64)
        del train
        with threadpool_limits(limits=THREADS):                                          # 2. fit auf train
            start = time.perf_counter()
            model = model_class(**settings).fit(x_train, y_train)
            fit_seconds = time.perf_counter() - start
        n_train = len(y_train)
        del x_train, y_train
        memory_after_fit = peak_memory_mb()

        validation = load_split(con, args.table, version, "validation", features + [LABEL] + SLICE_COLUMNS)
        x_validation = as_matrix64(validation, features)
        with threadpool_limits(limits=THREADS):                                          # 3. validation
            prediction = model.predict(x_validation)
            quote_median, quote_p95 = quote_latency_ms(model, x_validation[0])
        mae = evaluate(con, validation, prediction)
        n_validation = len(prediction)
        n_fallback = int(np.sum(validation["zone_pair_level"] != "zone_pair"))
        if getattr(model, "n_iter_", None) is not None:
            print(f"Boosting-Iterationen: {model.n_iter_} (early stopping: {settings.get('early_stopping')})")

        temp_path = MODEL_DIR / f"tmp_{os.getpid()}.joblib"
        cost = {"fit_seconds": fit_seconds, "peak_memory_mb": max(memory_after_fit, peak_memory_mb()),
                "model_file_mb": save_model(model, temp_path), "quote_median_ms": quote_median,
                "quote_p95_ms": quote_p95}
        del model

        data_definition = (f"{args.table} AT VERSION {version}: fit auf train, Auswertung auf validation; "
                           f"Einstellungen: {origin}")
        if args.dev_sample:
            data_definition += f"; DEV: train als reservoir({args.dev_sample} ROWS) REPEATABLE (42)"
        run_id = write_run_record(con, author, {                                          # 4. Run-Datensatz
            "note": args.note, "model": model_class.__name__, "settings": repr(settings),
            "features": ", ".join(features), "snapshot_id": version, "git_commit": git_commit, "git_dirty": git_dirty,
            "split_definition": split_definition(con, version), "data_definition": data_definition,
            "n_train": n_train, "n_validation": n_validation, "n_fallback": n_fallback, "mae": mae,
            "after_insert": cost_writer(cost, temp_path),
        })
        print(f"\nRun {run_id}: train {n_train:,} Fahrten, validation {n_validation:,} Fahrten")
        print(f"MAE validation: {mae:.2f} min ({mae * 0.70:.2f} $)")
        print(f"Kosten: fit {cost['fit_seconds']:.1f} s, Spitzenspeicher {cost['peak_memory_mb']:,.0f} MB, "
              f"Modelldatei {cost['model_file_mb']:,.1f} MB ({cost['model_path']}), eine Quote: Median "
              f"{cost['quote_median_ms']:.2f} ms, 95. Perzentil {cost['quote_p95_ms']:.2f} ms ({N_QUOTES:,} Wiederholungen)")
        print_metrics(con)
    finally:
        con.close()


if __name__ == "__main__":
    main()
