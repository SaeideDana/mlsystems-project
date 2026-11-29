"""Lab 6: Diagramm für docs/architecture.md als eigenständige SVG-Datei (AGENTS.md: aus einem Skript, nie von Hand).

Zeichnet den aktuellen Code von Lab 6: Step 1, die einmalige test-Auswertung (src/eval_test.py), und Step 2, die
Model registry (src/register_model.py).
Benutzt die Zeichen-Funktionen aus src/figures_lab4.py (gleicher Stil) mit einem eigenen Raster.
Nach jeder Änderung neu erzeugen:  uv run python src/figures_lab6.py
"""
from pathlib import Path

import figures_lab4 as fig   # Zeichen-Funktionen und Farben; das Raster wird unten für dieses Diagramm gesetzt


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures" / "lab6_deployment.svg"
FEATURE_PATH = ROOT / "docs" / "figures" / "lab6_feature_path.svg"


def set_grid() -> None:
    """A three-row grid for this diagram (the drawing functions read the module's grid at call time)."""
    fig.ROWS = [60, 330, 560]
    fig.WIDTH = fig.COLS[-1] + fig.COL_W + 20
    fig.HEIGHT = fig.ROWS[-1] + fig.BOX_H + 175


def test_once() -> str:
    """Lab 6 Step 1: saved models and the rule, evaluated once on the test split, recorded as test runs."""
    c, r = fig.COLS, fig.ROWS
    parts = [
        fig.layer_band(0, "Eingaben", "DuckLake und data/"),
        fig.layer_band(1, "Ergebnisse", "lake.ml"),
        fig.layer_band(2, "Deployment", "lake.ml"),

        fig.box(0, 0, "ml.runs, ml.run_costs",
                ["Run 17 (H0m), Run 11 (Wald A), Run 2 (Regel):", "Snapshot, Features, Pfad der Modelldatei"],
                fig.COLORS["lake"]),
        fig.box(1, 0, "data/models/run_<id>.joblib",
                ["gespeichertes Modell; geladen,", "nicht neu gefittet"], fig.COLORS["source"]),
        fig.box(2, 0, "features.trips AT VERSION",
                ["Snapshot des Modell-Runs:", "test-Fahrten (15.–28. Februar)"], fig.COLORS["lake"]),
        fig.box(3, 0, "clean.trips AT VERSION",
                ["Snapshot der Regel (6): train → Mediane;", "Snapshot der Modelle: test-Fahrten"], fig.COLORS["lake"]),

        fig.box(0, 1, "ml.runs (eval_split = 'test')",
                ["ein neuer Run je Auswertung; evaluated_run,", "n_test, mae_test_min (sql/70)"],
                fig.COLORS["lake"], span=2, new=True),
        fig.box(2, 1, "ml.run_metrics (split = 'test')",
                ["MAE und mittlerer Fehler je Slice", "(sql/31_run_metrics.sql)"], fig.COLORS["lake"], new=True),
        fig.box(3, 1, "ml.rule_medians",
                ["die Mediane, mit denen die Regel", "auf test lief (sql/71)"], fig.COLORS["lake"], new=True),

        fig.arrow(c[0] + 50, 0, 1, ["src/eval_test.py:", "already_on_test(): Abbruch,", "wenn schon geöffnet;",
                                    "record_test_run()"]),
        fig.arrow(c[1] + 50, 0, 1, ["evaluate_model():", "joblib.load(), predict()"]),
        fig.arrow(c[2] + 50, 0, 1, ["evaluate_model():", "load_split('test'),", "evaluate() → sql/31"]),
        fig.arrow(c[3] + 50, 0, 1, ["evaluate_rule(): sql/72", "(erst validation-Kontrolle,", "dann test);",
                                    "medians_writer()"]),

        fig.box(0, 2, "ml.model_registry",
                ["Run, Modelldatei + sha256, Trainings- und Feature-Snapshot, MAE validation/test;",
                 "status serving | retired, serving_from/to (Szenario), registered_at/retired_at"],
                fig.COLORS["lake"], span=2, new=True),
        fig.arrow(c[0] + 50, 1, 2, ["src/register_model.py:", "deployment_facts(), sha256_of(),",
                                    "register() (sql/73)"]),

        fig.text(c[2] + 12, r[2] + 20,
                 ["Step 2: ein neues Deployment setzt die dienende Zeile auf",
                  "retired (serving_to = neues serving_from) und trägt die neue",
                  "Zeile ein, in einer Transaktion; danach genau eine Zeile serving.",
                  "Die echte Registrierung von H0m folgt nach Step 3 (Batch-Features)."],
                 size=12, color=fig.COLORS["muted"]),
        fig.text(c[0] + 12, r[2] + fig.BOX_H + 30,
                 ["Ablauf: 1. Abbruch, wenn einer der Runs schon eine test-Auswertung hat oder der Code nicht committet ist.",
                  "2. Alle Modelle und die Regel rechnen und ausgeben (Regel: Kontrolle auf validation = MAE von Run 2;",
                  "dieselben test-Fahrten wie die Modelle: Anzahl, Summe Dauer, Summe Distanz). 3. Erst dann schreiben:",
                  "je Auswertung eine Transaktion mit Commit-Message (ein Snapshot). Orange Rahmen: neu in Lab 6."],
                 size=12, color=fig.COLORS["muted"]),
    ]
    return fig.svg_document(
        "\n".join(parts),
        "Lab 6, Step 1 und 2: der test-Split, einmal, und die Model registry (aktueller Code)",
        "Pfeile: Datei und Funktion des Schritts. Erzeugt mit src/figures_lab6.py.",
    )


def feature_path() -> str:
    """Lab 6 Step 3: one feature definition (sql/39) over requests, fed by training trips or by one HTTP request."""
    c, r = fig.COLS, fig.ROWS
    parts = [
        fig.layer_band(0, "Eingaben", "Buchung und Batch"),
        fig.layer_band(1, "Features", "eine SQL-Datei"),
        fig.layer_band(2, "Ergebnis", "Training | Service"),

        fig.box(0, 0, "requests (Training)",
                ["View über alle Modell-Fahrten (sql/38):", "nur Buchungsspalten, request_id = trip_id"],
                fig.COLORS["lake"], new=True),
        fig.box(1, 0, "requests (Service)",
                ["eine Zeile aus POST /quote (geprüft:", "QuoteRequest, check_booking())"],
                fig.COLORS["source"], new=True),
        fig.box(2, 0, "lake.features: calendar,",
                ["weather_forecast, zones (sql/34–36,", "aus warehouse.duckdb); Batch-Features"],
                fig.COLORS["lake"], new=True),
        fig.box(3, 0, "lake.features.history",
                ["Mediane, Geschwindigkeit, Anzahl je", "Zonenpaar des Vormonats (sql/37)"],
                fig.COLORS["lake"], new=True),

        fig.box(0, 1, "sql/39_booking_features.sql: DIE Feature-Definition",
                ["liest requests und batch_history, batch_calendar, batch_weather_forecast, batch_zones;",
                 "gibt request_id, 16 Features und zone_pair_level zurück (Pickup-Zeit = Buchungszeit)"],
                fig.COLORS["lake"], span=4, new=True),

        fig.box(0, 2, "lake.features.trips (Training)",
                ["sql/40 (+ Label, Split, Slices aus", "training_trips) und sql/42; identisch geprüft"],
                fig.COLORS["lake"], span=2),
        fig.box(2, 2, "Quote (src/serve.py)",
                ["Features in der Reihenfolge der Registry → H0m (sha256 geprüft)", "→ Dauer, Ankunft, Modell; Log in data/quotes.duckdb"],
                fig.COLORS["source"], span=2, new=True),

        fig.arrow(c[0] + 50, 0, 1, ["sql/38: View", "requests"]),
        fig.arrow(c[1] + 50, 0, 1, ["src/serve.py:", "booking_features():", "TEMP requests (1 Zeile)"]),
        fig.arrow(c[2] + 50, 0, 1, ["Training: create_feature_views();", "Service: load_serving_state()",
                                    "kopiert Snapshot 92 einmal"]),
        fig.arrow(c[3] + 50, 0, 1, ["batch_history"]),
        fig.arrow(c[0] + 50, 1, 2, ["src/build_features.py:", "build_features(),", "--compare-with"]),
        fig.arrow(c[2] + 50, 1, 2, ["src/serve.py: quote():", "model.predict()"]),

        fig.text(c[0] + 12, r[2] + fig.BOX_H + 30,
                 ["Skew-Test (Step 5): tests/test_skew.py schickt die test-Fahrten mit trip_id % 1000 = 0 durch den Service",
                  "(TestClient) und vergleicht jede Quote mit der Batch-Vorhersage desselben Modells auf features.trips (< 1e-9 min);",
                  "abgelehnte Buchungen werden je Grund gezählt. QUOTECAB_BUG=weather_gmt baut absichtlich einen Fehler nur in den",
                  "Service ein (apply_bug()); src/skew_bug_mae.py misst damit die MAE auf allen test-Fahrten.",
                  "Latenz (Step 6): src/load_test.py schickt 1,000 test-Buchungen über HTTP mit 1, 8, 32 gleichzeitigen Anfragen;",
                  "quote() meldet seine eigenen Zeiten (timings_ms: check, features, predict, total, log).",
                  "Quote-Log (Step 7): log_quote() schreibt jede Quote nach data/quotes.duckdb (quotes, sql/74), log_refusal() jede",
                  "Ablehnung (refusals, sql/75); src/which_model.py beantwortet R5 mit sql/76 (Log -> Registry -> Run -> Snapshot)."],
                 size=12, color=fig.COLORS["muted"]),
    ]
    return fig.svg_document(
        "\n".join(parts),
        "Lab 6, Step 3 bis 7: Feature-Definition, Trainings- und Anfrage-Pfad, Skew-Test, Lasttest, Quote-Log (aktueller Code)",
        "Links: Training (Batch); rechts: Service (eine Anfrage, keine Lake-Zugriffe). Orange Rahmen: neu in Lab 6. Erzeugt mit src/figures_lab6.py.",
    )


def main() -> None:
    """Write the Lab 6 diagrams."""
    set_grid()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(test_once(), encoding="utf-8")
    print(f"geschrieben: {OUT.relative_to(ROOT)}")
    fig.HEIGHT = fig.ROWS[-1] + fig.BOX_H + 215
    FEATURE_PATH.write_text(feature_path(), encoding="utf-8")
    print(f"geschrieben: {FEATURE_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
