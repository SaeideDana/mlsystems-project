"""Lab 5 Step 4: Verhaltenstests (behavioural tests) für das getunte Modell H2.

Der Test lädt
- das Modell eines Runs aus seiner Modelldatei (Pfad aus lake.ml.run_costs, Feature-Liste aus lake.ml.runs):
  Standard = der letzte Run, dessen note mit "run H2:" beginnt; ein anderer Run mit LAB5_MODEL_RUN=<run_id>,
- einen festen 1 %-Ausschnitt von validation: alle Fahrten mit trip_id % 100 = 0 (lake.features.trips, aktueller
  Snapshot; die Feature-Spalten sind dieselben wie beim Training). test wird nicht gelesen.

und prüft (labs/lab5.md, Step 4):
1. directional:  +1 Meile trip_distance macht die Quote im Mittel nicht kürzer, und für höchstens 5 % der Fahrten kürzer,
2. perturbation: ±10 % Rauschen auf trip_distance erhöht die MAE um weniger als ein Fünftel des Gewinns des Modells
   über die Regel (Regel = letzter Run des Modells zone_pair_median in lake.ml.runs),
3. taxi type:    wie weit sich die Quote bewegt, wenn nur der Taxi-Typ wechselt (nur berichtet, keine Schwelle).

Gemessene Effekte werden gedruckt:  uv run pytest tests/test_behaviour.py -s -v
Ein fehlschlagender Test ist ein Ergebnis (Report), keine Schwelle zum Lockern.
Andere Lake (nur für Tests): LAB5_LAKE_DIR=<ordner>.
"""
import os
from pathlib import Path

import duckdb
import joblib
import numpy as np
import pytest


ROOT = Path(__file__).resolve().parent.parent
LAKE_DIR = os.environ.get("LAB5_LAKE_DIR", "data/lake")
NOISE_SEED = 42
MAX_SHORTER_SHARE = 0.05


def lake_query(sql: str, params: list | None = None) -> list[tuple]:
    """Run one read-only query against the lake (project resource limits) and return all rows."""
    os.chdir(ROOT)
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'; SET threads=2; INSTALL ducklake; LOAD ducklake;")
        con.execute(f"ATTACH 'ducklake:{LAKE_DIR}/catalog.ducklake' AS lake (DATA_PATH '{LAKE_DIR}/files/', READ_ONLY)")
        return con.execute(sql, params or []).fetchall()
    finally:
        con.close()


@pytest.fixture(scope="module")
def model_run() -> dict:
    """The model under test: run id, features, model, its MAE and the rule's MAE (skip without lake or model file)."""
    if not (ROOT / LAKE_DIR / "catalog.ducklake").exists() and not Path(LAKE_DIR, "catalog.ducklake").exists():
        pytest.skip(f"keine DuckLake unter {LAKE_DIR}")
    run_id = os.environ.get("LAB5_MODEL_RUN")
    where = "r.run_id = ?" if run_id else "r.note LIKE 'run H2:%'"
    rows = lake_query(f"""
        SELECT r.run_id, r.features, r.mae_validation_min, c.model_path
        FROM lake.ml.runs AS r JOIN lake.ml.run_costs AS c USING (run_id)
        WHERE {where} ORDER BY r.run_id DESC LIMIT 1
    """, [int(run_id)] if run_id else [])
    if not rows:
        pytest.skip("kein Run mit Modelldatei gefunden (erst src/train_model.py --model h2 laufen lassen)")
    rid, features, mae, path = rows[0]
    if not (ROOT / path).exists():
        pytest.skip(f"Modelldatei fehlt: {path}")
    rule = lake_query("SELECT mae_validation_min FROM lake.ml.runs WHERE model = 'zone_pair_median' "
                      "ORDER BY run_id DESC LIMIT 1")
    return {"run_id": rid, "features": [f.strip() for f in features.split(",")], "mae": mae,
            "model": joblib.load(ROOT / path), "rule_mae": rule[0][0] if rule else None}


@pytest.fixture(scope="module")
def sample(model_run) -> dict:
    """The fixed 1 % of validation (trip_id % 100 = 0): feature matrix in the model's column order, label, taxi type."""
    cols = ", ".join(model_run["features"])
    rows = lake_query(f"""
        SELECT {cols}, duration_min, service_type
        FROM lake.features.trips
        WHERE split = 'validation' AND trip_id % 100 = 0
        ORDER BY trip_id
    """)
    n = len(model_run["features"])
    x = np.array([r[:n] for r in rows], dtype=np.float64)
    y = np.array([r[n] for r in rows], dtype=np.float64)
    taxi = np.array([r[n + 1] for r in rows])
    print(f"\nModell: Run {model_run['run_id']}, {n} Features; Ausschnitt: {len(y):,} validation-Fahrten "
          f"(trip_id % 100 = 0)")
    return {"x": x, "y": y, "taxi": taxi}


def test_directional_one_more_mile(model_run, sample):
    """+1 mile of trip_distance never shortens the quote on average, and for at most 5 % of trips."""
    model, x = model_run["model"], sample["x"]
    i = model_run["features"].index("trip_distance")
    longer = x.copy()
    longer[:, i] += 1.0
    change = model.predict(longer) - model.predict(x)
    shorter = float(np.mean(change < 0))
    print(f"[directional] +1 Meile: Quote im Mittel {np.mean(change):+.3f} min, Median {np.median(change):+.3f} min; "
          f"kürzer bei {shorter:.2%} der Fahrten (erlaubt: höchstens {MAX_SHORTER_SHARE:.0%}); "
          f"kürzeste Änderung {np.min(change):+.3f} min")
    assert np.mean(change) >= 0, "eine Meile mehr macht die Quote im Mittel kürzer"
    assert shorter <= MAX_SHORTER_SHARE, f"eine Meile mehr macht die Quote bei {shorter:.2%} der Fahrten kürzer"


def test_perturbation_distance_noise(model_run, sample):
    """±10 % noise on trip_distance raises the MAE by less than a fifth of the model's gain over the rule."""
    if model_run["rule_mae"] is None:
        pytest.skip("kein Regel-Run (zone_pair_median) in lake.ml.runs")
    model, x, y = model_run["model"], sample["x"], sample["y"]
    i = model_run["features"].index("trip_distance")
    noisy = x.copy()
    noisy[:, i] *= np.random.default_rng(NOISE_SEED).uniform(0.9, 1.1, size=len(noisy))
    mae_clean = float(np.mean(np.abs(model.predict(x) - y)))
    mae_noisy = float(np.mean(np.abs(model.predict(noisy) - y)))
    gain = model_run["rule_mae"] - model_run["mae"]
    limit = gain / 5
    print(f"[perturbation] ±10 % Rauschen (gleichverteilt, Seed {NOISE_SEED}) auf trip_distance: MAE "
          f"{mae_clean:.4f} → {mae_noisy:.4f} min (+{mae_noisy - mae_clean:.4f}); erlaubt: < {limit:.4f} "
          f"(= ein Fünftel des Gewinns über die Regel, {model_run['rule_mae']:.4f} − {model_run['mae']:.4f} min)")
    assert mae_noisy - mae_clean < limit, "das Rauschen kostet mehr als ein Fünftel des Gewinns über die Regel"


def test_taxi_type_swap_report(model_run, sample):
    """How far the quote moves if only the taxi type changes (reported, no threshold; fairness is the students' call)."""
    model, x, y, taxi = model_run["model"], sample["x"], sample["y"], sample["taxi"]
    taxi_features = [f for f in model_run["features"] if f in ("service_type", "is_green", "is_yellow")]
    if not taxi_features:
        effect = "0.000 min für jede Fahrt: der Taxi-Typ ist kein Feature des Modells, er kann die Quote nicht ändern"
    else:
        i = model_run["features"].index(taxi_features[0])
        swapped = x.copy()
        swapped[:, i] = 1 - swapped[:, i]
        change = model.predict(swapped) - model.predict(x)
        effect = f"im Mittel {np.mean(change):+.3f} min, |Änderung| im Mittel {np.mean(np.abs(change)):.3f} min"
    prediction = model.predict(x)
    lines = [f"[taxi type] Wechsel yellow ↔ green: {effect}"]
    for t in ("yellow", "green"):
        mask = taxi == t
        error = prediction[mask] - y[mask]
        lines.append(f"            {t}: {mask.sum():,} Fahrten, MAE {np.mean(np.abs(error)):.3f} min, "
                     f"mittlerer Fehler {np.mean(error):+.3f} min")
    print("\n".join(lines))
