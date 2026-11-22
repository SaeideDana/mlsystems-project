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
    """A three-row grid for this diagram (the drawing functions read the module's grid at call time)."""
    fig.ROWS = [60, 300, 480]
    fig.WIDTH = fig.COLS[-1] + fig.COL_W + 20
    fig.HEIGHT = fig.ROWS[-1] + fig.BOX_H + 70


def models_step1() -> str:
    """Lab 5 so far: the feature table, the model presets (rf, h0, h1), run records, costs and model files."""
    c, r = fig.COLS, fig.ROWS
    parts = [
        fig.layer_band(0, "lake.features", "DuckLake (Snapshots)"),
        fig.layer_band(1, "lake.ml", "DuckLake (Snapshots)"),
        fig.layer_band(2, "data/models", "Dateien (git-ignoriert)"),

        fig.box(0, 0, "features.trips",
                ["Run A: die 13 Features aus Lab 4 (--features \"$A\")", "train: fit, validation: MAE; test nicht gelesen"],
                fig.COLORS["lake"], span=2),

        fig.box(0, 1, "ml.runs, ml.run_metrics",
                ["Modell, Einstellungen, Features,", "Snapshot, commit, MAE je Slice"], fig.COLORS["lake"]),
        fig.box(1, 1, "ml.run_costs",
                ["fit (s), Spitzenspeicher (MB), Datei (MB),", "eine Quote: Median von 1,000 (ms)"],
                fig.COLORS["lake"], new=True),
        fig.box(2, 2, "run_<id>.joblib",
                ["gespeichertes Modell (für die", "Tests in Step 4 und das Deployment)"], fig.COLORS["source"], new=True),

        fig.arrow(c[0] + 50, 0, 1, ["src/train_model.py --model rf | h0 | h1:", "fit auf train (2 Threads), predict auf",
                                    "validation, MAE je Slice mit sql/31;", "write_run_record() aus train_forest.py"]),
        fig.arrow(c[1] + 50, 0, 1, ["cost_writer(): im selben", "Snapshot wie der Run"]),
        fig.arrow(c[1] + 230, 0, 2, ["save_model():", "joblib.dump"], x_to=c[2] + 60, label_x=c[2] + 20),

        fig.text(c[2] + 12, r[0] + 26, ["Modelle (MODELS in src/train_model.py):", "rf = Random Forest (Lab 4, Run A)",
                                        "h0 = HistGradientBoosting, Voreinstellungen", "h1 = HistGradientBoosting, absolute_error"],
                 size=12, color=fig.COLORS["muted"]),
        fig.text(c[3] + 12, r[2] + 26, ["Orange Rahmen: neu in Lab 5"], size=12, color=fig.COLORS["new"]),
    ]
    return fig.svg_document(
        "\n".join(parts),
        "Lab 5: Modelle trainieren, Kosten messen, Runs aufzeichnen (aktueller Code)",
        "Pfeile: Datei und Funktion des Schritts. Erzeugt mit src/figures_lab5.py.",
    )


def main() -> None:
    """Write the Lab 5 diagram."""
    set_grid()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(models_step1(), encoding="utf-8")
    print(f"geschrieben: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
