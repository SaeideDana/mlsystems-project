"""Lab 5 Step 3: Learning curve für H2 (die Einstellungen des besten Trials einer Optuna-Study).

Ablauf:
1. Snapshot-ID ZUERST lesen; alle Daten danach mit AT (VERSION => id). validation einmal laden; test wird nicht gelesen.
2. Für jede Größe (50,000 … 2,000,000 und alle train-Fahrten): ein Reservoir-Sample von train
   (`USING SAMPLE reservoir(n ROWS) REPEATABLE (42)`, bei "alle" das ganze train), fit mit den H2-Einstellungen,
   MAE auf allen validation-Fahrten. Ein Fit nach dem anderen, höchstens 2 Threads.
3. Alle Punkte in EINER Transaktion nach lake.ml.learning_curve (Snapshot, git commit, Einstellungen, Größe, MAE, Fit-Zeit).
4. Abbildung reports/figures/lab5_learning_curve.png (MAE über Zahl der Trainingsfahrten, log-Achse).

Die validation-MAE ist optimistisch (die Einstellungen wurden auf validation gewählt); für den Verlauf der Kurve, also
"mehr Daten oder bessere Features?", ist das gleich für alle Punkte.

Aufruf aus dem Projektordner (Notebook-Kernel vorher schließen):
    uv run python src/learning_curve.py --study-name lab5_hgb_tpe
Nur die Abbildung neu zeichnen (aus lake.ml.learning_curve, ohne neuen Fit):
    uv run python src/learning_curve.py --study-name lab5_hgb_tpe --plot-only
"""
import argparse
import json
import os
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import NullFormatter
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from train_forest import LABEL, choose_features, connect, git, load_split
from train_model import RUN_A_FEATURES, THREADS, as_matrix64, best_params_from_study


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"
TABLE = "lake.features.trips"
SIZES = [50_000, 100_000, 200_000, 500_000, 1_000_000, 2_000_000, None]   # None = alle train-Fahrten
FIGURE = Path("reports/figures/lab5_learning_curve.png")


def parse_args() -> argparse.Namespace:
    """Parse the study whose best settings are used, the sizes and the lake folder."""
    parser = argparse.ArgumentParser(description="Learning curve of H2 on samples of train, evaluated on validation.")
    parser.add_argument("--study-name", required=True, help="Optuna study (data/optuna/lab5.sqlite); its best trial = H2")
    parser.add_argument("--sizes", default=None,
                        help="Comma-separated train sizes, 'all' for the whole train split. Default: 50k … 2M and all")
    parser.add_argument("--plot-only", action="store_true",
                        help="Only redraw the figure from the latest curve in lake.ml.learning_curve (no fit, no write)")
    parser.add_argument("--author", default=None, help="Author of the lake snapshot. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    parser.add_argument("--allow-dirty", action="store_true", help="Allow uncommitted code (not for report runs)")
    return parser.parse_args()


def parse_sizes(text: str | None) -> list[int | None]:
    """Sizes from the command line ('all' = whole train split) or the default list."""
    if text is None:
        return SIZES
    return [None if part.strip() == "all" else int(part) for part in text.split(",")]


def fit_and_score(settings: dict, x_train, y_train, x_val, y_val) -> tuple[float, float]:
    """Fit H2's settings on one training set; return validation MAE (min) and fit seconds."""
    with threadpool_limits(limits=THREADS):
        start = time.perf_counter()
        model = HistGradientBoostingRegressor(**settings).fit(x_train, y_train)
        seconds = time.perf_counter() - start
        mae = float(np.mean(np.abs(model.predict(x_val) - y_val)))
    return mae, seconds


def record_curve(con, author: str, rows: list[dict]) -> None:
    """Write all points of the curve in one transaction (= one snapshot) to lake.ml.learning_curve."""
    con.execute("BEGIN")
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS lake.ml")
        con.execute("""
            CREATE TABLE IF NOT EXISTS lake.ml.learning_curve (
                study_name VARCHAR, curve_time TIMESTAMP, snapshot_id BIGINT, git_commit VARCHAR, git_dirty BOOLEAN,
                settings VARCHAR, features VARCHAR, n_train BIGINT, train_definition VARCHAR, n_validation BIGINT,
                mae_validation_min DOUBLE, fit_seconds DOUBLE
            )
        """)
        con.execute("CALL lake.set_commit_message(?, ?)",
                    [author, f"learning curve {rows[0]['study_name']}: {len(rows)} Punkte "
                             f"(liest Snapshot {rows[0]['snapshot_id']})"])
        for r in rows:
            con.execute("""
                INSERT INTO lake.ml.learning_curve
                    (study_name, curve_time, snapshot_id, git_commit, git_dirty, settings, features, n_train,
                     train_definition, n_validation, mae_validation_min, fit_seconds)
                VALUES (?, now()::TIMESTAMP, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [r["study_name"], r["snapshot_id"], r["git_commit"], r["git_dirty"], r["settings"], r["features"],
                  r["n_train"], r["train_definition"], r["n_validation"], r["mae"], r["fit_seconds"]])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def size_label(n: int, is_all: bool) -> str:
    """Readable tick label: 50,000 -> '50,000'; the last point also says that it is all train rows."""
    return f"{n:,}\n(alle)" if is_all else f"{n:,}"


def rows_from_lake(con, study: str) -> tuple[list[dict], int]:
    """The points of the latest curve of a study from lake.ml.learning_curve (for --plot-only, no new fit)."""
    result = con.execute("""
        SELECT n_train, mae_validation_min, n_validation, snapshot_id, train_definition
        FROM lake.ml.learning_curve
        WHERE study_name = ?
          AND curve_time = (SELECT max(curve_time) FROM lake.ml.learning_curve WHERE study_name = ?)
        ORDER BY n_train
    """, [study, study]).fetchall()
    if not result:
        raise SystemExit(f"Keine Learning curve der Study {study} in lake.ml.learning_curve")
    rows = [{"n_train": n, "mae": mae, "n_validation": n_val, "train_definition": definition}
            for n, mae, n_val, _, definition in result]
    return rows, result[0][3]


def plot_curve(rows: list[dict], study: str, version: int) -> None:
    """MAE over training rows (log x-axis) with title, units and a caption with N and the sample definition."""
    x = [r["n_train"] for r in rows]
    y = [r["mae"] for r in rows]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(x, y, marker="o", color="#1f77b4")
    for xi, yi in zip(x, y):
        ax.annotate(f"{yi:.3f}", (xi, yi), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    ax.set_xscale("log")
    ax.set_xticks(x)                                    # jede Stichprobengröße bekommt ihre eigene Beschriftung
    ax.set_xticklabels([size_label(r["n_train"], r["train_definition"] == "alle train-Fahrten") for r in rows])
    ax.xaxis.set_minor_formatter(NullFormatter())       # keine Zwischenmarken wie 10^5, 10^6
    ax.set_xlabel("Trainingsfahrten (Anzahl, log-Skala)")
    ax.set_ylabel("MAE auf validation (Minuten)")
    ax.set_title(f"Learning curve: H2-Einstellungen (bester Trial der Study {study})")
    ax.grid(alpha=0.3, which="both")
    fig.text(0.01, 0.01,
             f"N validation = {rows[0]['n_validation']:,} Fahrten (1.–14. Februar), alle Punkte gleich. Train: "
             "reservoir(n ROWS) REPEATABLE (42) aus dem Januar, letzter Punkt = alle train-Fahrten.\n"
             f"lake.features.trips, Snapshot {version}; 13 Features von Run A; HistGradientBoostingRegressor, 2 Threads. "
             "validation-MAE optimistisch (Einstellungen auf validation gewählt).", fontsize=7.5)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    FIGURE.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE, dpi=150)
    plt.close(fig)


def main() -> None:
    """Snapshot first, fit H2's settings on growing samples of train, score on validation, record and plot."""
    args = parse_args()
    os.chdir(ROOT)   # die Lake-Pfade, data/optuna und reports/figures sind relativ zum Projektordner
    if args.plot_only:                                   # nur neu zeichnen, aus den gespeicherten Punkten
        con = connect(args.lake_dir)
        try:
            rows, version = rows_from_lake(con, args.study_name)
        finally:
            con.close()
        plot_curve(rows, args.study_name, version)
        print(f"Abbildung neu gezeichnet aus lake.ml.learning_curve: {FIGURE}")
        return
    git_commit, git_dirty = git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    if git_dirty and not args.allow_dirty:
        raise SystemExit("Uncommitted changes: commit the code first, so the curve can name its exact code.")
    author = args.author or git("config", "user.name") or "unknown"
    settings = best_params_from_study(args.study_name)

    con = connect(args.lake_dir)
    try:
        version = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]
        features = choose_features(con, TABLE, version, ",".join(RUN_A_FEATURES))
        validation = load_split(con, TABLE, version, "validation", features + [LABEL])
        x_val, y_val = as_matrix64(validation, features), np.asarray(validation[LABEL], dtype=np.float64)
        del validation
        print(f"Learning curve: Snapshot {version}, Code {git_commit[:7]}, Einstellungen {json.dumps(settings)}")

        rows = []
        for size in parse_sizes(args.sizes):
            train = load_split(con, TABLE, version, "train", features + [LABEL], size)
            x_train, y_train = as_matrix64(train, features), np.asarray(train[LABEL], dtype=np.float64)
            del train
            mae, seconds = fit_and_score(settings, x_train, y_train, x_val, y_val)
            definition = ("alle train-Fahrten" if size is None
                          else f"train AT VERSION {version}, reservoir({size} ROWS) REPEATABLE (42)")
            rows.append({"study_name": args.study_name, "snapshot_id": version, "git_commit": git_commit,
                         "git_dirty": git_dirty, "settings": json.dumps(settings), "features": ", ".join(features),
                         "n_train": len(y_train), "train_definition": definition, "n_validation": len(y_val),
                         "mae": mae, "fit_seconds": seconds})
            print(f"  {len(y_train):>10,} Trainingsfahrten: MAE validation {mae:.4f} min, fit {seconds:.0f} s")
            del x_train, y_train

        record_curve(con, author, rows)
        plot_curve(rows, args.study_name, version)
        print(f"Abbildung: {FIGURE}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
