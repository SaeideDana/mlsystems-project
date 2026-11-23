"""Lab 5: Diagramm für docs/architecture.md als eigenständige SVG-Datei (AGENTS.md: aus einem Skript, nie von Hand).

Zeichnet den aktuellen Code von Lab 5: Feature-Tabelle -> Trainings-Skripte -> Run-Tabellen und Modelldateien.
Benutzt die Zeichen-Funktionen aus src/figures_lab4.py (gleicher Stil) mit einem eigenen, kleineren Raster.
Nach jeder Änderung neu erzeugen:  uv run python src/figures_lab5.py
"""
from pathlib import Path

import figures_lab4 as fig   # Zeichen-Funktionen und Farben; das Raster wird unten für dieses Diagramm gesetzt


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures" / "lab5_models.svg"


def set_grid() -> None:
    """A two-row grid for this diagram (the drawing functions read the module's grid at call time)."""
    fig.ROWS = [60, 330]
    fig.WIDTH = fig.COLS[-1] + fig.COL_W + 20
    fig.HEIGHT = fig.ROWS[-1] + fig.BOX_H + 160


def models_step2() -> str:
    """Lab 5 so far: feature table -> runs with costs and model files (Step 1), tuning study and trials (Step 2)."""
    c, r = fig.COLS, fig.ROWS
    parts = [
        fig.layer_band(0, "lake.features", "DuckLake (Snapshots)"),
        fig.layer_band(1, "Ergebnisse", "lake.ml und data/"),

        fig.box(0, 0, "features.trips",
                ["Run A: die 13 Features aus Lab 4 (RUN_A_FEATURES, \"$A\");",
                 "train: fit (Tuning: reservoir 300,000), validation: MAE; test nicht gelesen"],
                fig.COLORS["lake"], span=4),

        fig.box(0, 1, "ml.runs, run_metrics, run_costs",
                ["A, H0, H1, H2 (bester Trial, ganz Januar);", "H0m, H2m mit monotonic_cst"], fig.COLORS["lake"], new=True),
        fig.box(1, 1, "data/models/run_<id>.joblib",
                ["gespeichertes Modell (Tests in", "Step 4, Deployment)"], fig.COLORS["source"], new=True),
        fig.box(2, 1, "ml.tuning_trials, learning_curve",
                ["Trials (ein Snapshot je Trial) und", "Kurve: Größe, MAE, Fit-Zeit"], fig.COLORS["lake"], new=True),
        fig.box(3, 1, "data/optuna/lab5.sqlite",
                ["Optuna-Study (TPE, seed 42),", "übersteht einen Neustart"], fig.COLORS["source"], new=True),

        fig.arrow(c[0] + 50, 0, 1, ["src/train_model.py --model", "rf | h0 | h1 | h2:", "fit, predict, sql/31,",
                                    "write_run_record(), cost_writer()"]),
        fig.arrow(c[1] + 50, 0, 1, ["train_model.py:", "save_model()"]),
        fig.arrow(c[2] + 50, 0, 1, ["src/tune_hgb.py: objective(),", "record_trial() (30 Trials);", "src/learning_curve.py:",
                                    "record_curve(), plot_curve()"]),
        fig.arrow(c[3] + 50, 0, 1, ["tune_hgb.py:", "optuna.create_study()"]),

        fig.text(c[0] + 12, r[1] + fig.BOX_H + 30,
                 ["H2: src/train_model.py --model h2 --study-name <study> liest den besten Trial aus data/optuna/lab5.sqlite",
                  "(best_params_from_study()); --random-state 0 für das Seed-Rauschen. learning_curve.py fittet dieselben Einstellungen",
                  "auf 50,000 … 3.6 Mio. train-Fahrten; Abbildung reports/figures/lab5_learning_curve.png.",
                  "Tests (Step 4): tests/test_behaviour.py lädt data/models/run_<id>.joblib (Pfad aus ml.run_costs) und 1 % von validation",
                  "(features.trips: trip_id % 100 = 0). --monotonic trip_distance: H2 mit monotonic_cst. Orange Rahmen: neu in Lab 5."],
                 size=12, color=fig.COLORS["muted"]),
    ]
    return fig.svg_document(
        "\n".join(parts),
        "Lab 5: Modelle trainieren, tunen, Kosten messen, Runs aufzeichnen (aktueller Code)",
        "Pfeile: Datei und Funktion des Schritts. Erzeugt mit src/figures_lab5.py.",
    )


def main() -> None:
    """Write the Lab 5 diagram."""
    set_grid()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(models_step2(), encoding="utf-8")
    print(f"geschrieben: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
