"""Lab 5 Step 2: HistGradientBoostingRegressor mit Optuna auf validation tunen; jeder Trial wird in der Lake aufgezeichnet.

Ablauf:
1. Snapshot-ID ZUERST lesen; alle Daten danach mit AT (VERSION => id).
2. Einmal laden: ein Reservoir-Sample von 300,000 train-Fahrten (fit) und alle validation-Fahrten (Bewertung).
   test wird nicht gelesen.
3. Optuna-Study (TPESampler(seed=42), gespeichert in SQLite unter data/optuna/, übersteht einen Neustart):
   je Trial Parameter aus dem Suchraum (docs/design/lab5.md), fit auf dem Sample, MAE auf allen validation-Fahrten.
   Trials laufen einer nach dem anderen (n_jobs=1), das Modell selbst mit höchstens 2 Threads.
4. Jeder fertige Trial wird sofort als eigene Transaktion in lake.ml.tuning_trials geschrieben (Snapshot, git commit,
   Parameter, MAE, Fit-Zeit).
5. Am Ende: bester Trial, die zehn besten, Parameter-Wichtigkeiten (optuna.importance.get_param_importances).

Die validation-MAE des besten Trials ist optimistisch: er wurde gerade WEGEN dieser MAE ausgewählt.

Aufruf aus dem Projektordner (Notebook-Kernel vorher schließen):
    uv run python src/tune_hgb.py --study-name lab5_hgb_tpe
Wiederholung derselben Study (gleicher Seed) unter neuem Namen:
    uv run python src/tune_hgb.py --study-name lab5_hgb_tpe_rerun
Danach H2: uv run python src/train_model.py --model h2 --study-name lab5_hgb_tpe --note "run H2: ..." --features "$A"
"""
import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
import optuna
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from train_forest import LABEL, choose_features, connect, git, load_split
from train_model import RUN_A_FEATURES, THREADS, as_matrix64


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"
DEFAULT_TABLE = "lake.features.trips"
STORAGE = "sqlite:///data/optuna/lab5.sqlite"
FIXED = {"loss": "absolute_error", "early_stopping": False, "random_state": 42}   # AGENTS.md: explizit


def parse_args() -> argparse.Namespace:
    """Parse the study name, budget, sample size and the lake folder."""
    parser = argparse.ArgumentParser(description="Tune HistGradientBoostingRegressor with Optuna on validation.")
    parser.add_argument("--study-name", required=True, help="Name of the Optuna study (stored in data/optuna/lab5.sqlite)")
    parser.add_argument("--n-trials", type=int, default=30, help="Budget: number of finished trials. Default: 30")
    parser.add_argument("--sample", type=int, default=300_000, help="Train rows per trial (reservoir sample). Default: 300000")
    parser.add_argument("--features", default=",".join(RUN_A_FEATURES), help="Comma-separated features. Default: run A")
    parser.add_argument("--author", default=None, help="Author of the lake snapshots. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    parser.add_argument("--allow-dirty", action="store_true", help="Allow uncommitted code (not for report runs)")
    return parser.parse_args()


def search_space(trial: optuna.Trial) -> dict:
    """The search space from docs/design/lab5.md (the lab's suggestion)."""
    return {
        "learning_rate": trial.suggest_float("learning_rate", 0.02, 0.3, log=True),
        "max_iter": trial.suggest_int("max_iter", 100, 600),
        "max_leaf_nodes": trial.suggest_int("max_leaf_nodes", 15, 255, log=True),
        "min_samples_leaf": trial.suggest_int("min_samples_leaf", 20, 2000, log=True),
        "l2_regularization": trial.suggest_float("l2_regularization", 0.001, 10, log=True),
        "max_features": trial.suggest_float("max_features", 0.3, 1.0),
    }


def record_trial(con, author: str, row: dict) -> None:
    """Write one finished trial to lake.ml.tuning_trials, in its own transaction with a commit message."""
    con.execute("BEGIN")
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS lake.ml")
        con.execute("""
            CREATE TABLE IF NOT EXISTS lake.ml.tuning_trials (
                study_name VARCHAR, trial_number INTEGER, trial_time TIMESTAMP, sampler VARCHAR,
                snapshot_id BIGINT, git_commit VARCHAR, git_dirty BOOLEAN, features VARCHAR,
                n_train_sample BIGINT, train_sample VARCHAR, n_validation BIGINT,
                fixed_settings VARCHAR, params VARCHAR, mae_validation_min DOUBLE, fit_seconds DOUBLE
            )
        """)
        con.execute("CALL lake.set_commit_message(?, ?)",
                    [author, f"tuning {row['study_name']} trial {row['trial_number']}: MAE {row['mae']:.4f} "
                             f"(liest Snapshot {row['snapshot_id']})"])
        con.execute("""
            INSERT INTO lake.ml.tuning_trials
                (study_name, trial_number, trial_time, sampler, snapshot_id, git_commit, git_dirty, features,
                 n_train_sample, train_sample, n_validation, fixed_settings, params, mae_validation_min, fit_seconds)
            VALUES (?, ?, now()::TIMESTAMP, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
                    [row["study_name"], row["trial_number"], row["sampler"], row["snapshot_id"], row["git_commit"],
                     row["git_dirty"], row["features"], row["n_train"], row["train_sample"], row["n_validation"],
                     json.dumps(FIXED), json.dumps(row["params"]), row["mae"], row["fit_seconds"]])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def remaining_trials(study: optuna.Study, budget: int) -> int:
    """How many trials are still missing to reach the budget (a restarted study continues where it stopped)."""
    done = sum(1 for t in study.trials if t.state == optuna.trial.TrialState.COMPLETE)
    return max(0, budget - done)


def print_summary(study: optuna.Study) -> None:
    """Best trial, the ten best trials and the parameter importances."""
    best = study.best_trial
    print(f"\nBester Trial: Nr. {best.number}, MAE validation {best.value:.4f} min")
    print("  " + json.dumps(best.params))
    done = sorted((t for t in study.trials if t.value is not None), key=lambda t: t.value)
    print("\nDie zehn besten Trials (MAE validation, min):")
    for rank, t in enumerate(done[:10], start=1):
        print(f"  {rank:>2}. Trial {t.number:>3}: {t.value:.4f}  {json.dumps(t.params)}")
    print("\nParameter-Wichtigkeiten (optuna.importance.get_param_importances):")
    for name, value in optuna.importance.get_param_importances(study).items():
        print(f"  {name:<20}{value:.3f}")


def main() -> None:
    """Load the data once, run the study trial by trial, record every trial in the lake."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade und data/optuna sind relativ zum Projektordner
    git_commit, git_dirty = git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    if git_dirty and not args.allow_dirty:
        raise SystemExit("Uncommitted changes: commit the code first, so every trial can name its exact code.")
    author = args.author or git("config", "user.name") or "unknown"
    Path("data/optuna").mkdir(parents=True, exist_ok=True)

    con = connect(args.lake_dir)
    try:
        version = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]   # Snapshot zuerst
        features = choose_features(con, DEFAULT_TABLE, version, args.features)
        train = load_split(con, DEFAULT_TABLE, version, "train", features + [LABEL], args.sample)
        validation = load_split(con, DEFAULT_TABLE, version, "validation", features + [LABEL])
        x_train, y_train = as_matrix64(train, features), np.asarray(train[LABEL], dtype=np.float64)
        x_val, y_val = as_matrix64(validation, features), np.asarray(validation[LABEL], dtype=np.float64)
        del train, validation
        print(f"Study {args.study_name}: liest Snapshot {version}, Code {git_commit[:7]}; "
              f"train-Sample {len(y_train):,}, validation {len(y_val):,}, {len(features)} Features")

        sampler = optuna.samplers.TPESampler(seed=42)
        study = optuna.create_study(study_name=args.study_name, storage=STORAGE, direction="minimize",
                                    sampler=sampler, load_if_exists=True)

        def objective(trial: optuna.Trial) -> float:
            """Fit on the train sample with the trial's parameters, return the MAE on all validation rows."""
            params = search_space(trial)
            with threadpool_limits(limits=THREADS):
                start = time.perf_counter()
                model = HistGradientBoostingRegressor(**FIXED, **params).fit(x_train, y_train)
                fit_seconds = time.perf_counter() - start
                mae = float(np.mean(np.abs(model.predict(x_val) - y_val)))
            record_trial(con, author, {
                "study_name": args.study_name, "trial_number": trial.number, "sampler": "TPESampler(seed=42)",
                "snapshot_id": version, "git_commit": git_commit, "git_dirty": git_dirty,
                "features": ", ".join(features), "n_train": len(y_train),
                "train_sample": f"train AT VERSION {version}, reservoir({args.sample} ROWS) REPEATABLE (42)",
                "n_validation": len(y_val), "params": params, "mae": mae, "fit_seconds": fit_seconds,
            })
            print(f"Trial {trial.number:>3}: MAE {mae:.4f} min, fit {fit_seconds:.0f} s, {json.dumps(params)}")
            return mae

        optuna.logging.set_verbosity(optuna.logging.WARNING)
        study.optimize(objective, n_trials=remaining_trials(study, args.n_trials), n_jobs=1)
        print_summary(study)
    finally:
        con.close()


if __name__ == "__main__":
    main()
