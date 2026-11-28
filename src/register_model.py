"""Lab 6 Step 2: ein Modell in lake.ml.model_registry eintragen (Deployment), die vorige Zeile auf 'retired' setzen.

Befehl (genau so im Terminal, aus dem Projektordner; einmal, nach Lab 6 Step 3):
    uv run python src/register_model.py --run 17 --feature-snapshot 92 --serving-from "2026-02-15 00:00" --note "H0m: Empfehlung aus Lab 5 (test-Run 18), Batch-Features aus Snapshot 92"

Ablauf (eine Transaktion mit Commit-Message = ein Snapshot):
1. Run-Datensatz lesen (Modell, Features, Trainings-Snapshot, validation-MAE) und die test-Auswertung dieses Runs
   (lake.ml.runs, eval_split = 'test'); ohne test-Auswertung keine Registrierung.
2. Modelldatei aus lake.ml.run_costs, sha256 der Datei berechnen (der Service prüft ihn beim Start).
3. Prüfen: der Feature-Snapshot existiert; serving_from liegt nach dem Beginn des gerade dienenden Modells; der Run ist
   nicht schon 'serving'.
4. Vorige 'serving'-Zeile: status 'retired', serving_to = neues serving_from, retired_at = jetzt. Neue Zeile 'serving'.
   Danach genau eine Zeile 'serving', sonst ROLLBACK.
"""
import argparse
import hashlib
import os
from pathlib import Path

from train_forest import connect, git, run_ddl_file


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAKE_DIR = "data/lake"


def parse_args() -> argparse.Namespace:
    """Parse the run to deploy, the feature snapshot, the scenario start time and the lake folder."""
    parser = argparse.ArgumentParser(description="Register a model run as the serving model (retires the previous one).")
    parser.add_argument("--run", type=int, required=True, help="Run ID of the model (validation run with a model file)")
    parser.add_argument("--feature-snapshot", type=int, required=True,
                        help="Lake snapshot whose batch feature tables the service loads")
    parser.add_argument("--serving-from", required=True,
                        help="Scenario booking time from which this model quotes, e.g. '2026-02-15 00:00' (New York)")
    parser.add_argument("--note", required=True, help="Why this deployment")
    parser.add_argument("--author", default=None, help="Author of the lake snapshot. Default: git config user.name")
    parser.add_argument("--lake-dir", default=DEFAULT_LAKE_DIR,
                        help="DuckLake folder relative to the project root. Default: data/lake (other folders only for tests)")
    return parser.parse_args()


def sha256_of(path: Path) -> str:
    """sha256 of a file, read in blocks (the service computes the same value at startup)."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def deployment_facts(con, run_id: int) -> dict:
    """Run record, model file and test evaluation of the run to deploy; stop if something is missing."""
    row = con.execute("""
        SELECT r.model, r.features, r.snapshot_id, r.mae_validation_min, c.model_path
        FROM lake.ml.runs AS r JOIN lake.ml.run_costs AS c USING (run_id)
        WHERE r.run_id = ? AND r.eval_split = 'validation'
    """, [run_id]).fetchone()
    if row is None:
        raise SystemExit(f"Run {run_id}: kein validation-Run mit Modelldatei (lake.ml.runs, lake.ml.run_costs)")
    test = con.execute("SELECT run_id, mae_test_min FROM lake.ml.runs WHERE eval_split = 'test' AND evaluated_run = ?",
                       [run_id]).fetchone()
    if test is None:
        raise SystemExit(f"Run {run_id} hat keine test-Auswertung (src/eval_test.py): nicht registrieren")
    path = ROOT / row[4]
    if not path.exists():
        raise SystemExit(f"Modelldatei fehlt: {path}")
    return {"model": row[0], "features": row[1], "training_snapshot": row[2], "mae_validation": row[3],
            "model_file": row[4], "sha256": sha256_of(path), "test_run": test[0], "mae_test": test[1]}


def register(con, author: str, run_id: int, facts: dict, feature_snapshot: int, serving_from: str, note: str) -> int:
    """Retire the serving row and insert the new one, in one transaction; return the deployment ID."""
    con.execute("BEGIN")
    try:
        run_ddl_file(con, "73_ml_model_registry.sql")
        current = con.execute("SELECT deployment_id, run_id, serving_from FROM lake.ml.model_registry "
                              "WHERE status = 'serving'").fetchall()
        if current and current[0][1] == run_id:
            raise SystemExit(f"Run {run_id} ist schon das dienende Modell (Deployment {current[0][0]})")
        if current and current[0][2] >= con.execute("SELECT CAST(? AS TIMESTAMP)", [serving_from]).fetchone()[0]:
            raise SystemExit(f"serving_from {serving_from} liegt nicht nach dem Beginn des dienenden Modells ({current[0][2]})")
        deployment_id = con.execute("SELECT COALESCE(max(deployment_id), 0) + 1 FROM lake.ml.model_registry").fetchone()[0]
        con.execute("CALL lake.set_commit_message(?, ?)",
                    [author, f"deployment {deployment_id}: Run {run_id} serving ab {serving_from} "
                             f"(Features aus Snapshot {feature_snapshot}); {note}"])
        con.execute("UPDATE lake.ml.model_registry SET status = 'retired', serving_to = CAST(? AS TIMESTAMP), "
                    "retired_at = now()::TIMESTAMP WHERE status = 'serving'", [serving_from])
        con.execute("INSERT INTO lake.ml.model_registry (deployment_id, run_id, model, model_file, model_sha256, "
                    "training_snapshot, feature_snapshot, features, mae_validation_min, test_run, mae_test_min, status, "
                    "serving_from, serving_to, registered_at, retired_at, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                    "'serving', CAST(? AS TIMESTAMP), NULL, now()::TIMESTAMP, NULL, ?)",
                    [deployment_id, run_id, facts["model"], facts["model_file"], facts["sha256"],
                     facts["training_snapshot"], feature_snapshot, facts["features"], facts["mae_validation"],
                     facts["test_run"], facts["mae_test"], serving_from, note])
        serving = con.execute("SELECT count(*) FROM lake.ml.model_registry WHERE status = 'serving'").fetchone()[0]
        if serving != 1:
            raise RuntimeError(f"{serving} Zeilen mit status 'serving' statt genau einer")
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    return deployment_id


def main() -> None:
    """Check the run and the snapshot, then register the deployment."""
    args = parse_args()
    os.chdir(ROOT)
    author = args.author or git("config", "user.name") or "unknown"
    con = connect(args.lake_dir)
    try:
        if not con.execute("SELECT count(*) FROM lake.snapshots() WHERE snapshot_id = ?",
                           [args.feature_snapshot]).fetchone()[0]:
            raise SystemExit(f"Snapshot {args.feature_snapshot} gibt es in der Lake nicht")
        facts = deployment_facts(con, args.run)
        deployment_id = register(con, author, args.run, facts, args.feature_snapshot, args.serving_from, args.note)
        print(f"Deployment {deployment_id}: Run {args.run} ({facts['model']}) serving ab {args.serving_from}")
        print(f"  Datei {facts['model_file']}, sha256 {facts['sha256']}")
        print(f"  Trainings-Snapshot {facts['training_snapshot']}, Feature-Snapshot {args.feature_snapshot}; "
              f"MAE validation {facts['mae_validation']:.4f}, test {facts['mae_test']:.4f} (Run {facts['test_run']})")
        for row in con.execute("SELECT deployment_id, run_id, status, serving_from, serving_to FROM lake.ml.model_registry "
                               "ORDER BY deployment_id").fetchall():
            print("  ", row)
    finally:
        con.close()


if __name__ == "__main__":
    main()
