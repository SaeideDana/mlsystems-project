"""Lab 6 Step 5: Skew-Test. Service und Training müssen für dieselben test-Fahrten dieselbe Vorhersage geben.

Befehle (genau so im Terminal, aus dem Projektordner; der Service muss NICHT laufen, der Test benutzt TestClient):
    uv run pytest tests/test_skew.py -s -v
  mit dem absichtlichen Fehler im Service (Wetter der GMT-Stunde; der Test soll fehlschlagen):
    QUOTECAB_BUG=weather_gmt uv run pytest tests/test_skew.py -s -v

Ablauf:
1. Der Service startet wie im Betrieb (src/serve.py: Registry, sha256, Batch-Tabellen des Feature-Snapshots).
2. Stichprobe: alle test-Fahrten mit trip_id % 1000 = 0. Die Buchungsspalten kommen aus requests (sql/38, wie im
   Training), die Batch-Features aus lake.features.trips im Feature-Snapshot der Registry; Kontrolle, dass beide
   Quellen dieselbe Fahrt meinen (Dauer und Distanz gleich).
3. Jede Buchung geht an POST /quote (mit ihrem fare_type, wie sie war). Abgelehnte Buchungen werden je Grund gezählt
   und gedruckt, nie still übersprungen.
4. Für jede angenommene Buchung: Vorhersage des Service gegen die Batch-Vorhersage desselben Modells auf der Zeile von
   features.trips. Der Test besteht nur, wenn alle Unterschiede < 1e-9 min sind.
Andere Lake (nur für Tests): QUOTECAB_LAKE_DIR=<ordner>. Die Quotes des Tests gehen in data/quotes_skew_test.duckdb,
nicht in das Quote-Log des Betriebs (data/quotes.duckdb).
"""
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("QUOTECAB_LOG", "data/quotes_skew_test.duckdb")   # Test-Quotes nicht ins Quote-Log des Betriebs
from fastapi.testclient import TestClient   # noqa: E402

import serve                                 # noqa: E402
from train_forest import connect             # noqa: E402

TOLERANCE_MIN = 1e-9
SAMPLE = "trip_id % 1000 = 0"


def sample_trips(lake_dir: str, snapshot: int, features: list[str]) -> list[dict]:
    """Bookings (sql/38 requests) and batch features (features.trips in the registry snapshot) of the fixed sample."""
    con = connect(lake_dir)
    try:
        con.execute((ROOT / "sql" / "38_training_requests.sql").read_text())
        bookings = con.execute(f"""
            SELECT r.request_id, r.pickup_datetime, r.pickup_location_id, r.dropoff_location_id, r.service_type,
                   r.trip_distance, r.fare_type, t.duration_min
            FROM requests AS r JOIN training_trips AS t ON t.trip_id = r.request_id
            WHERE t.split = 'test' AND {SAMPLE.replace('trip_id', 'r.request_id')}
            ORDER BY r.request_id
        """).fetchall()
        cols = ", ".join(features)
        batch = con.execute(f"""
            SELECT trip_id, duration_min, trip_distance, {cols}
            FROM lake.features.trips AT (VERSION => {snapshot})
            WHERE split = 'test' AND {SAMPLE}
        """).fetchall()
    finally:
        con.close()
    by_id = {row[0]: row for row in batch}
    trips = []
    for request_id, pickup, pu, do, service, distance, fare_type, duration in bookings:
        row = by_id[request_id]
        assert row[1] == duration and row[2] == distance, f"Fahrt {request_id}: requests und features.trips passen nicht"
        trips.append({"booking": {"booking_id": f"skew-{request_id}", "pickup_datetime": pickup.isoformat(),
                                  "pickup_location_id": pu, "dropoff_location_id": do, "service_type": service,
                                  "trip_distance": distance, "fare_type": fare_type},
                      "x": np.array([row[3:]], dtype=np.float64), "trip_id": request_id})
    assert len(trips) == len(batch), "Stichprobe: requests und features.trips haben nicht dieselben Fahrten"
    return trips


def reason(response) -> str:
    """Short refusal reason from a 422 answer (pydantic message or our rule text)."""
    detail = response.json().get("detail")
    if isinstance(detail, list):
        return f"{detail[0]['loc'][-1]}: {detail[0]['msg']}"
    return str(detail).split(":")[0]


def test_served_equals_batch():
    """Every accepted sample booking: |served − batch| < 1e-9 min; refusals counted per reason."""
    with TestClient(serve.app) as client:
        state = serve.STATE
        trips = sample_trips(serve.LAKE_DIR, state["feature_snapshot"], state["features"])
        refused, diffs = Counter(), []
        for trip in trips:
            answer = client.post("/quote", json=trip["booking"])
            if answer.status_code != 200:
                refused[reason(answer)] += 1
                continue
            batch = float(state["model"].predict(trip["x"])[0])
            diffs.append(abs(answer.json()["duration_min"] - batch))
    diffs = np.array(diffs)
    print(f"\nModell: Deployment {state['deployment_id']}, Run {state['run_id']}, Feature-Snapshot "
          f"{state['feature_snapshot']}; Fehler im Service: {state['bug'] or 'keiner'}")
    print(f"Stichprobe ({SAMPLE}, test): {len(trips):,} Fahrten; angenommen {len(diffs):,}; "
          f"abgelehnt {sum(refused.values()):,}")
    for why, n in refused.most_common():
        print(f"  abgelehnt: {n:>5,}  {why}")
    if len(diffs):
        print(f"Unterschied Service − Batch: max {diffs.max():.3e} min, Median {np.median(diffs):.3e} min; "
              f"Fahrten mit Unterschied >= {TOLERANCE_MIN:g}: {int((diffs >= TOLERANCE_MIN).sum()):,}")
    assert len(diffs) > 0, "keine Buchung angenommen: nichts verglichen"
    assert (diffs < TOLERANCE_MIN).all(), "Service und Training geben nicht dieselbe Vorhersage (training/serving skew)"
