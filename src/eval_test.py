"""Lab 6 Step 1: den test-Split EINMAL öffnen, für die empfohlene Modell-Version, den ungetunten Wald und die Regel.

Befehl (genau so im Terminal, aus dem Projektordner, genau EINMAL; Notebook-Kernel vorher schließen):
    uv run python src/eval_test.py --model-runs 17,11 --rule-run 2

Ablauf (labs/lab6.md, Step 1; AGENTS.md "Deployment"):
1. Abbruch, wenn einer der Runs schon eine test-Auswertung hat (lake.ml.runs, eval_split = 'test'): der test-Split wird
   für jedes Modell nur einmal geöffnet. Abbruch auch bei ungespeichertem Code (der Run nennt seinen git commit).
2. Für jeden Modell-Run: Modell aus seiner Datei laden (Pfad aus lake.ml.run_costs, kein neuer Fit), Feature-Liste und
   Snapshot aus seinem Run-Datensatz, test-Fahrten von lake.features.trips AT (VERSION => Snapshot des Runs) laden,
   vorhersagen, MAE gesamt und je Slice (sql/31_run_metrics.sql).
3. Die Regel (Lab 3, Run 2): Mediane neu aus dem Snapshot, den der Regel-Run gelesen hat (sql/72). Zuerst Kontrolle
   auf validation: dieselbe MAE wie im Run-Datensatz der Regel, sonst Abbruch. Dann auf den test-Fahrten desselben
   Snapshots wie das erste Modell; Kontrolle, dass es dieselben Fahrten sind (Anzahl, Summe Dauer, Summe Distanz).
4. Erst wenn alles gerechnet und ausgegeben ist: je Auswertung ein Run-Datensatz mit eval_split = 'test' und evaluated_run (eine
   Transaktion mit Commit-Message je Run), Metriken je Slice mit split = 'test', die Mediane der Regel in
   lake.ml.rule_medians.
"""
import argparse
import os
import time
from pathlib import Path

import joblib
import numpy as np
from threadpoolctl import threadpool_limits

from train_forest import (LABEL, SLICE_COLUMNS, connect, evaluate, git, load_split, run_ddl_file, split_definition,
                          write_run_record)
from train_model import THREADS, as_matrix64


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"
TABLE = "lake.features.trips"
RULE_SQL = ROOT / "sql" / "72_rule_predictions_for_split.sql"
TOLERANCE_MIN = 1e-9   # Kontrolle der neu berechneten Regel-Mediane auf validation


def parse_args() -> argparse.Namespace:
    """Parse the model runs, the rule run and the lake folder."""
    parser = argparse.ArgumentParser(description="Open the test split once: model runs and the rule, no new fit.")
    parser.add_argument("--model-runs", required=True,
                        help="Comma-separated run IDs whose saved models are evaluated, first = recommended model")
    parser.add_argument("--rule-run", type=int, required=True, help="Run ID of the rule (Lab 3) evaluated on the same rows")
    parser.add_argument("--author", default=None, help="Author of the lake snapshots. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    parser.add_argument("--allow-dirty", action="store_true", help="Allow uncommitted code (only for tests, not for the report)")
    return parser.parse_args()


def already_on_test(con, run_ids: list[int]) -> list[int]:
    """Runs that already have a test evaluation (empty if the lake has no eval_split column yet)."""
    columns = [row[0] for row in con.execute("DESCRIBE lake.ml.runs").fetchall()]
    if "eval_split" not in columns:
        return []
    marks = ", ".join("?" for _ in run_ids)
    rows = con.execute(f"SELECT DISTINCT evaluated_run FROM lake.ml.runs WHERE eval_split = 'test' "
                       f"AND evaluated_run IN ({marks}) ORDER BY 1", run_ids).fetchall()
    return [r[0] for r in rows]


def run_record(con, run_id: int) -> dict:
    """The record of a validation run: model, settings, features, snapshot, validation MAE and the model file (if any)."""
    row = con.execute("""
        SELECT r.model, r.model_settings, r.features, r.snapshot_id, r.mae_validation_min, r.n_train, c.model_path
        FROM lake.ml.runs AS r LEFT JOIN lake.ml.run_costs AS c USING (run_id)
        WHERE r.run_id = ?
    """, [run_id]).fetchone() if has_table(con, "run_costs") else con.execute("""
        SELECT model, model_settings, features, snapshot_id, mae_validation_min, n_train, NULL
        FROM lake.ml.runs WHERE run_id = ?
    """, [run_id]).fetchone()
    if row is None:
        raise SystemExit(f"Run {run_id} steht nicht in lake.ml.runs")
    keys = ["model", "settings", "features", "snapshot_id", "mae_validation", "n_train", "model_path"]
    return dict(zip(keys, row))


def has_table(con, name: str) -> bool:
    """Whether lake.ml.<name> exists."""
    return con.execute("SELECT count(*) FROM duckdb_tables() WHERE database_name = 'lake' AND schema_name = 'ml' "
                       "AND table_name = ?", [name]).fetchone()[0] > 0


def keep_metrics(con, name: str) -> None:
    """Copy TEMP run_metrics (from sql/31) under its own name, with the overall slice named after the test split."""
    con.execute("UPDATE run_metrics SET slice = 'alle Test-Fahrten' WHERE slice_type = 'alle'")
    con.execute(f"CREATE OR REPLACE TEMP TABLE {name} AS SELECT * FROM run_metrics")


def evaluate_model(con, run_id: int) -> dict:
    """Load the saved model of a run, predict all test rows of its snapshot, keep the metrics per slice."""
    record = run_record(con, run_id)
    if not record["model_path"]:
        raise SystemExit(f"Run {run_id} hat keine Modelldatei in lake.ml.run_costs (kein neuer Fit erlaubt)")
    path = ROOT / record["model_path"]
    if not path.exists():
        raise SystemExit(f"Modelldatei fehlt: {path}")
    features = [f.strip() for f in record["features"].split(",")]
    model = joblib.load(path)
    columns = features + [LABEL] + SLICE_COLUMNS + ([] if "trip_distance" in features else ["trip_distance"])
    test = load_split(con, TABLE, record["snapshot_id"], "test", columns)
    with threadpool_limits(limits=THREADS):
        start = time.perf_counter()
        prediction = model.predict(as_matrix64(test, features))
        seconds = time.perf_counter() - start
    mae = evaluate(con, test, prediction)
    keep_metrics(con, f"metrics_run_{run_id}")
    print(f"Run {run_id} ({record['model']}): {len(prediction):,} test-Fahrten aus Snapshot {record['snapshot_id']}, "
          f"Vorhersage in {seconds:.1f} s; MAE test {mae:.4f} min (validation {record['mae_validation']:.4f})")
    return {"run_id": run_id, "record": record, "features": features, "mae": mae, "n": len(prediction),
            "n_fallback": int(np.sum(test["zone_pair_level"] != "zone_pair")),
            "check": (len(prediction), float(np.sum(test[LABEL])), float(np.sum(test["trip_distance"]))),
            "metrics": f"metrics_run_{run_id}"}


def rule_predictions(con, rule_version: int, rows_version: int, split: str) -> None:
    """Run sql/72 for one split: rule medians from the rule's snapshot, predictions for the split's model trips."""
    sql = (RULE_SQL.read_text().replace("{rule_version}", str(rule_version))
           .replace("{rows_version}", str(rows_version)).replace("{split}", split))
    con.execute(sql)
    con.execute((ROOT / "sql" / "31_run_metrics.sql").read_text())


def evaluate_rule(con, rule_run: int, rows_version: int, model_check: tuple) -> dict:
    """Recompute the rule's medians from its snapshot, check them on validation, then evaluate them on test."""
    record = run_record(con, rule_run)
    rule_version = record["snapshot_id"]
    rule_predictions(con, rule_version, rule_version, "validation")                     # Kontrolle: validation
    mae_validation = con.execute("SELECT mae_min FROM run_metrics WHERE slice_type = 'alle'").fetchone()[0]
    if abs(mae_validation - record["mae_validation"]) > TOLERANCE_MIN:
        raise SystemExit(f"Neu berechnete Mediane geben auf validation {mae_validation:.10f} min, Run {rule_run} hat "
                         f"{record['mae_validation']:.10f} min: nicht dieselbe Regel, Abbruch (test bleibt zu)")
    print(f"Regel (Run {rule_run}): Mediane aus Snapshot {rule_version}, validation-MAE {mae_validation:.10f} min = Run "
          f"{rule_run} (Kontrolle bestanden)")

    rule_predictions(con, rule_version, rows_version, "test")                           # test
    check = con.execute("SELECT count(*), sum(duration_min), sum(trip_distance) FROM run_predictions").fetchone()
    if check[0] != model_check[0] or abs(check[1] - model_check[1]) > 1e-6 or abs(check[2] - model_check[2]) > 1e-6:
        raise SystemExit(f"Regel und Modell sehen nicht dieselben test-Fahrten: Regel {check}, Modell {model_check}")
    mae = con.execute("SELECT mae_min FROM run_metrics WHERE slice_type = 'alle'").fetchone()[0]
    n_fallback = con.execute("SELECT count(*) FROM run_predictions WHERE is_fallback").fetchone()[0]
    keep_metrics(con, "metrics_rule")
    con.execute("CREATE OR REPLACE TEMP TABLE rule_medians_kept AS "
                "SELECT 'zone_pair' AS level, pickup_location_id, dropoff_location_id, median_min, n_trips "
                "FROM rule_pair_medians UNION ALL "
                "SELECT 'all_trips', NULL, NULL, median_min, n_trips FROM rule_global_median")
    print(f"Regel (Run {rule_run}): {check[0]:,} test-Fahrten (dieselben wie beim Modell), MAE test {mae:.4f} min "
          f"(validation {record['mae_validation']:.4f})")
    return {"run_id": rule_run, "record": record, "mae": mae, "n": check[0], "n_fallback": n_fallback,
            "metrics": "metrics_rule"}


def medians_writer(rule_run: int, rule_version: int):
    """Hook for write_run_record: store the rule's medians with the test run, in the same snapshot."""
    def write(con, run_id: int) -> None:
        run_ddl_file(con, "71_ml_rule_medians.sql")
        con.execute("INSERT INTO lake.ml.rule_medians SELECT ?, ?, ?, level, pickup_location_id, dropoff_location_id, "
                    "median_min, n_trips FROM rule_medians_kept", [run_id, rule_run, rule_version])
    return write


def show_metrics(con, title: str, table: str) -> None:
    """Print the kept metrics of one evaluation (before anything is written, so a print error writes nothing)."""
    print(f"\n{title}\n{'Slice-Typ':<15}{'Slice':<26}{'N':>11}{'MAE (min)':>11}{'MAE ($)':>9}{'Fehler (min)':>14}")
    for slice_type, slice_, n, mae, usd, err in con.execute(f"""
        SELECT slice_type, coalesce(slice, '(leer)'), n, mae_min, mae_usd, mean_error_min FROM {table}
        ORDER BY CASE slice_type WHEN 'alle' THEN 1 WHEN 'pickup_borough' THEN 2
                                 WHEN 'service_type' THEN 3 ELSE 4 END, mae_min DESC
    """).fetchall():
        print(f"{slice_type:<15}{slice_:<26}{n:>11,}{mae:>11.2f}{usd:>9.2f}{err:>14.2f}")


def record_test_run(con, author: str, git_commit: str, git_dirty: bool, result: dict, note: str,
                    data_definition: str, after_insert=None) -> int:
    """Write one test evaluation as a run (eval_split = 'test') with its metrics per slice."""
    con.execute(f"CREATE OR REPLACE TEMP TABLE run_metrics AS SELECT * FROM {result['metrics']}")
    record = result["record"]
    return write_run_record(con, author, {
        "note": note, "model": record["model"], "settings": record["settings"],
        "features": record["features"] or "", "snapshot_id": record["snapshot_id"], "git_commit": git_commit,
        "git_dirty": git_dirty, "split_definition": split_definition(con, record["snapshot_id"]),
        "data_definition": data_definition, "n_train": record["n_train"], "n_validation": None,
        "n_fallback": result["n_fallback"], "mae": None, "eval_split": "test", "evaluated_run": result["run_id"],
        "n_test": result["n"], "mae_test": result["mae"], "after_insert": after_insert,
    })


def main() -> None:
    """Refuse a second opening, evaluate all models and the rule on test, then record everything."""
    args = parse_args()
    os.chdir(ROOT)
    model_runs = [int(r) for r in args.model_runs.split(",")]
    git_commit, git_dirty = git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    if git_dirty and not args.allow_dirty:
        raise SystemExit("Uncommitted changes: commit the code first, so the test runs can name their exact code.")
    author = args.author or git("config", "user.name") or "unknown"

    con = connect(args.lake_dir)
    try:
        current = con.execute("SELECT id FROM lake.current_snapshot()").fetchone()[0]
        done = already_on_test(con, model_runs + [args.rule_run])
        if done:
            raise SystemExit(f"Der test-Split wurde für Run(s) {done} schon geöffnet (lake.ml.runs, eval_split = 'test'). "
                             "Ein zweites Mal gibt es nicht.")
        print(f"Lake: aktueller Snapshot {current}; Code {git_commit[:7]}{' (dirty)' if git_dirty else ''}\n")

        results = [evaluate_model(con, run_id) for run_id in model_runs]
        rows_version = results[0]["record"]["snapshot_id"]
        for r in results[1:]:
            if r["check"][0] != results[0]["check"][0] or abs(r["check"][1] - results[0]["check"][1]) > 1e-6:
                raise SystemExit(f"Run {r['run_id']} sieht andere test-Fahrten als Run {results[0]['run_id']}")
        rule = evaluate_rule(con, args.rule_run, rows_version, results[0]["check"])

        for r in results:
            show_metrics(con, f"Run {r['run_id']} ({r['record']['model']}) auf test:", r["metrics"])
        show_metrics(con, f"Regel (Run {args.rule_run}) auf test:", "metrics_rule")

        print("\nAlles gerechnet und ausgegeben; schreibe die test-Runs in die Lake ...")
        for r in results:
            new_id = record_test_run(
                con, author, git_commit, git_dirty, r, f"test: Run {r['run_id']} ({r['record']['model']}) auf test",
                f"{TABLE} AT VERSION {r['record']['snapshot_id']}, split test; Modell aus {r['record']['model_path']} "
                f"(Run {r['run_id']}), kein neuer Fit")
            print(f"  Run {new_id}: test-Auswertung von Run {r['run_id']}")
        rule_version = rule["record"]["snapshot_id"]
        new_id = record_test_run(
            con, author, git_commit, git_dirty, rule, f"test: Regel Run {args.rule_run} auf test",
            f"Mediane: lake.clean.trips AT VERSION {rule_version}, train (wie Run {args.rule_run}, sql/72); test-Fahrten: "
            f"lake.clean.trips AT VERSION {rows_version} (dieselben wie die Modelle); Mediane in lake.ml.rule_medians",
            medians_writer(args.rule_run, rule_version))
        print(f"  Run {new_id}: test-Auswertung der Regel (Run {args.rule_run})")
    finally:
        con.close()


if __name__ == "__main__":
    main()
