"""Lab 6 Step 4: eine echte Buchung aus dem test-Split an den laufenden Service schicken und die Quote mit der echten
Dauer vergleichen ("Look at one of your own trips from the test split").

Befehl (genau so im Terminal 2, aus dem Projektordner, während der Service in Terminal 1 läuft):
    uv run python src/quote_example.py --seed 42

Wählt eine Modell-Fahrt des test-Splits, die der Service annimmt (Flex Fare, Distanz > 0 und <= 50 Meilen), mit
USING SAMPLE reservoir(1 ROWS) REPEATABLE (<seed>), liest nur die Buchungsspalten und die echte Dauer, schickt die
Buchung an POST /quote und druckt Anfrage, Antwort und echte Dauer.
"""
import argparse
import json
import os
from pathlib import Path

import httpx

from train_forest import connect


ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    """Parse the seed, the service URL and the lake folder."""
    parser = argparse.ArgumentParser(description="Send one real test-split booking to the quote service.")
    parser.add_argument("--seed", type=int, default=42, help="Seed of the reservoir sample (another seed = another trip)")
    parser.add_argument("--url", default="http://127.0.0.1:8000/quote", help="Quote endpoint")
    parser.add_argument("--lake-dir", default="data/lake", help="DuckLake folder (other folders only for tests)")
    return parser.parse_args()


def one_test_booking(lake_dir: str, seed: int) -> tuple[dict, float]:
    """One accepted test-split booking (booking columns only) and its real duration in minutes."""
    con = connect(lake_dir)
    try:
        con.execute("SET threads=1")   # reservoir sample is only repeatable single-threaded
        row = con.execute(f"""
            SELECT * FROM (
                SELECT t.pickup_datetime, t.pickup_location_id, t.dropoff_location_id, t.service_type, t.trip_distance,
                       t.duration_min
                FROM lake.clean.trips AS t
                JOIN lake.clean.splits AS s ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
                WHERE s.split = 'test' AND t.exclusion_reason IS NULL AND t.payment_type = 0
                  AND t.trip_distance > 0 AND t.trip_distance <= 50
            ) USING SAMPLE reservoir(1 ROWS) REPEATABLE ({seed})
        """).fetchone()   # Stichprobe NACH dem Filter (sonst wird vor dem WHERE gezogen)
    finally:
        con.close()
    booking = {"booking_id": f"test-sample-{seed}", "pickup_datetime": row[0].isoformat(), "pickup_location_id": row[1],
               "dropoff_location_id": row[2], "service_type": row[3], "trip_distance": row[4], "fare_type": "flex"}
    return booking, row[5]


def main() -> None:
    """Pick the booking, send it, print request, answer and the real duration."""
    args = parse_args()
    os.chdir(ROOT)
    booking, actual = one_test_booking(args.lake_dir, args.seed)
    answer = httpx.post(args.url, json=booking, timeout=10)
    print("Anfrage:", json.dumps(booking, indent=2))
    print(f"Antwort (HTTP {answer.status_code}):", json.dumps(answer.json(), indent=2))
    if answer.status_code == 200:
        quoted = answer.json()["duration_min"]
        print(f"\nQuote {quoted:.1f} min, echte Dauer {actual:.1f} min, Fehler (Quote − Ist) {quoted - actual:+.1f} min")


if __name__ == "__main__":
    main()
