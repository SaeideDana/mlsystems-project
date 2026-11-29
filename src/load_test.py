"""Lab 6 Step 6: Latenz des Quote-Service gegen R4 (< 300 ms), gemessen vom Client über HTTP.

Befehle (genau so im Terminal, aus dem Projektordner):
  Terminal 1, Service starten (läuft, bis Ctrl+C):
    OMP_NUM_THREADS=1 uv run uvicorn serve:app --app-dir src --port 8000
  Terminal 2, Lasttest (Notebook-Kernel vorher schließen):
    uv run python src/load_test.py

Ablauf:
1. Buchungen: 1,050 echte Buchungen aus dem test-Split, die der Service annimmt (Flex Fare, Distanz > 0 und <= 50
   Meilen), als USING SAMPLE reservoir(1050 ROWS) REPEATABLE (42) nach dem Filter; nur die Buchungsspalten.
   Die ersten 50 sind das Aufwärmen (einzeln, vor allen Messungen; getrennt berichtet), die übrigen 1,000 werden je
   Stufe gesendet.
2. Je Stufe der Gleichzeitigkeit (1, 8, 32): so viele Client-Threads, jeder mit eigener HTTP-Verbindung, schicken die
   1,000 Buchungen; gemessen wird je Anfrage die ganze Zeit vom Senden bis zur fertigen Antwort (Client, über HTTP).
   Berichtet: Quotes je Sekunde (1,000 / Wanduhrzeit der Stufe), p50, p95, p99 und max; dazu die Zeiten, die der
   Service selbst meldet (timings_ms: check, features, predict, total bis zur Vorhersage, log = Schreiben ins
   Quote-Log ab Step 7; p50). Die Quotes des Lasttests landen im Quote-Log (booking_id beginnt mit "load-").
3. Bedarf: Buchungen je Stunde in der vollsten Stunde des test-Zeitraums, wenn QuoteCab jede Taxifahrt quoten würde
   (alle Fahrten in lake.clean.trips, auch markierte; nur gezählt).
Client und Service laufen im selben Container (2 CPUs): der Client verbraucht dabei selbst CPU. Keine Optimierung
(kein Caching, keine Worker), der Service wird gemessen, wie er ist (AGENTS.md "Deployment").
"""
import argparse
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import local

import duckdb
import httpx
import numpy as np


ROOT = Path(__file__).resolve().parent.parent
WARMUP = 50


def parse_args() -> argparse.Namespace:
    """Parse the service URL, the number of requests, the concurrency levels and the lake folder."""
    parser = argparse.ArgumentParser(description="Client-side latency of POST /quote at several concurrency levels.")
    parser.add_argument("--url", default="http://127.0.0.1:8000/quote", help="Quote endpoint")
    parser.add_argument("--requests", type=int, default=1000, help="Measured requests per concurrency level")
    parser.add_argument("--concurrency", default="1,8,32", help="Comma-separated concurrency levels")
    parser.add_argument("--seed", type=int, default=42, help="Seed of the reservoir sample of bookings")
    parser.add_argument("--lake-dir", default="data/lake", help="DuckLake folder (other folders only for tests)")
    return parser.parse_args()


def connect(lake_dir: str) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with the project limits and the lake attached read-only."""
    db = duckdb.connect()
    db.execute("SET memory_limit='3GB'")
    db.execute("SET threads=2")
    db.execute("INSTALL ducklake")
    db.execute("LOAD ducklake")
    db.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/', READ_ONLY)")
    return db


def test_bookings(db, n: int, seed: int) -> list[dict]:
    """n accepted test-split bookings (booking columns only), sampled after the filter, in a fixed order."""
    db.execute("SET threads=1")   # reservoir sample is only repeatable single-threaded
    rows = db.execute(f"""
        SELECT * FROM (
            SELECT t.pickup_datetime, t.pickup_location_id, t.dropoff_location_id, t.service_type, t.trip_distance
            FROM lake.clean.trips AS t
            JOIN lake.clean.splits AS s ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
            WHERE s.split = 'test' AND t.exclusion_reason IS NULL AND t.payment_type = 0
              AND t.trip_distance > 0 AND t.trip_distance <= 50
        ) USING SAMPLE reservoir({n} ROWS) REPEATABLE ({seed})
    """).fetchall()
    db.execute("SET threads=2")
    rows.sort(key=lambda r: (r[0], r[1], r[2], r[4]))
    return [{"pickup_datetime": r[0].isoformat(), "pickup_location_id": r[1], "dropoff_location_id": r[2],
             "service_type": r[3], "trip_distance": r[4], "fare_type": "flex"} for r in rows]


def busiest_hour(db) -> tuple:
    """The hour of the test period with the most trips (all trips in clean.trips, also flagged ones), counted."""
    return db.execute("""
        SELECT date_trunc('hour', t.pickup_datetime) AS hour, count(*) AS trips
        FROM lake.clean.trips AS t
        JOIN lake.clean.splits AS s ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
        WHERE s.split = 'test'
        GROUP BY ALL ORDER BY trips DESC, hour LIMIT 1
    """).fetchone()


def send(client: httpx.Client, url: str, booking: dict) -> tuple[float, int, dict]:
    """One request: whole client-side time in ms, HTTP status, the service's own timings."""
    start = time.perf_counter()
    answer = client.post(url, json=booking)
    elapsed = (time.perf_counter() - start) * 1000
    timings = answer.json().get("timings_ms", {}) if answer.status_code == 200 else {}
    return elapsed, answer.status_code, timings


def run_level(url: str, bookings: list[dict], concurrency: int) -> dict:
    """Send all bookings with `concurrency` threads (one HTTP connection each); latencies, statuses, wall time."""
    clients, threads = [], local()

    def task(item: tuple[int, dict]) -> tuple[float, int, dict]:
        if not hasattr(threads, "client"):
            threads.client = httpx.Client(timeout=30)
            clients.append(threads.client)
        i, booking = item
        return send(threads.client, url, dict(booking, booking_id=f"load-c{concurrency}-{i}"))

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(task, enumerate(bookings)))
    wall = time.perf_counter() - start
    for client in clients:
        client.close()
    return {"latency": np.array([r[0] for r in results]), "status": [r[1] for r in results],
            "timings": [r[2] for r in results], "wall_s": wall}


def p(values, q: float) -> float:
    """Percentile q (0-100) of a list or array."""
    return float(np.percentile(np.asarray(values, dtype=np.float64), q))


def main() -> None:
    """Warm up, measure each concurrency level, print the table and the demand estimate."""
    args = parse_args()
    os.chdir(ROOT)
    db = connect(args.lake_dir)
    try:
        bookings = test_bookings(db, WARMUP + args.requests, args.seed)
        hour, trips = busiest_hour(db)
    finally:
        db.close()
    warmup, measured = bookings[:WARMUP], bookings[WARMUP:]

    with httpx.Client(timeout=30) as client:
        info = client.get(args.url.rsplit("/", 1)[0] + "/model").json()
        warm = [send(client, args.url, dict(b, booking_id=f"load-warmup-{i}")) for i, b in enumerate(warmup)]
    warm_ms = [w[0] for w in warm]
    print(f"Service: Deployment {info['deployment_id']}, Run {info['model_run']}, Fehler im Service: {info.get('bug')}")
    print(f"Setup: {len(measured):,} echte test-Buchungen je Stufe (reservoir, Seed {args.seed}); Client und Service im "
          f"selben Container (2 CPUs), Service mit OMP_NUM_THREADS=1, ein uvicorn-Prozess")
    print(f"Aufwärmen (nicht in der Tabelle): {len(warm_ms)} Anfragen einzeln, p50 {p(warm_ms, 50):.1f} ms, "
          f"max {max(warm_ms):.1f} ms (erste Anfrage {warm_ms[0]:.1f} ms)\n")

    header = (f"{'gleichz.':>8}{'Quotes/s':>10}{'p50':>8}{'p95':>8}{'p99':>8}{'max':>8}"
              f"{'check p50':>11}{'features p50':>14}{'predict p50':>13}{'total p50':>11}{'log p50':>10}{'nicht 200':>11}")
    print("Ganze Anfrage, vom Client gemessen (ms); Zeiten im Service (ms, p50)\n" + header)
    for level in [int(c) for c in args.concurrency.split(",")]:
        result = run_level(args.url, measured, level)
        lat, timings = result["latency"], [t for t in result["timings"] if t]
        part = {k: p([t[k] for t in timings], 50) if timings and k in timings[0] else float("nan")
                for k in ("check", "features", "predict", "total", "log")}
        not_ok = sum(1 for s in result["status"] if s != 200)
        print(f"{level:>8}{len(lat) / result['wall_s']:>10.1f}{p(lat, 50):>8.1f}{p(lat, 95):>8.1f}{p(lat, 99):>8.1f}"
              f"{lat.max():>8.1f}{part['check']:>11.2f}{part['features']:>14.2f}{part['predict']:>13.2f}"
              f"{part['total']:>11.2f}{part['log']:>10.2f}{not_ok:>11}")

    print(f"\nBedarf: vollste Stunde im test-Zeitraum {hour:%Y-%m-%d %H:00} mit {trips:,} Fahrten "
          f"(alle Fahrten in lake.clean.trips) = {trips / 3600:.1f} Buchungen je Sekunde im Mittel dieser Stunde")


if __name__ == "__main__":
    main()
