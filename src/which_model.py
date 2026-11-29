"""Lab 6, R5: Welches Modell und welche Trainingsdaten haben die Quote für eine Buchung gemacht?

Befehl (genau so im Terminal, aus dem Projektordner; vorher den Service in Terminal 1 mit Ctrl+C stoppen, weil er das
Quote-Log offen hält):
    uv run python src/which_model.py --booking-id demo-1

Liest data/quotes.duckdb (read-only) und die Lake (read-only) und führt sql/76_r5_quote_lineage.sql aus: Quote ->
Deployment (Registry) -> Run -> Trainings-Snapshot. Druckt jede Zeile als Feld: Wert.
"""
import argparse
import os
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    """Parse the booking ID, the quote log and the lake folder."""
    parser = argparse.ArgumentParser(description="R5: which model and which training data made a booking's quote.")
    parser.add_argument("--booking-id", required=True, help="booking_id as sent to POST /quote")
    parser.add_argument("--log", default="data/quotes.duckdb", help="Quote log written by src/serve.py")
    parser.add_argument("--lake-dir", default="data/lake", help="DuckLake folder (other folders only for tests)")
    return parser.parse_args()


def main() -> None:
    """Attach log and lake read-only, run sql/76, print the lineage of every quote of the booking."""
    args = parse_args()
    os.chdir(ROOT)
    db = duckdb.connect()
    try:
        db.execute("SET memory_limit='3GB'")
        db.execute("SET threads=2")
        db.execute("INSTALL ducklake")
        db.execute("LOAD ducklake")
        db.execute(f"ATTACH '{args.log}' AS qlog (READ_ONLY)")
        db.execute(f"ATTACH 'ducklake:{args.lake_dir}/catalog.ducklake' AS lake "
                   f"(DATA_PATH '{args.lake_dir}/files/', READ_ONLY)")
        result = db.execute((ROOT / "sql" / "76_r5_quote_lineage.sql").read_text(), [args.booking_id])
        names = [d[0] for d in result.description]
        rows = result.fetchall()
    finally:
        db.close()
    if not rows:
        raise SystemExit(f"Keine Quote mit booking_id {args.booking_id} im Log {args.log}")
    for i, row in enumerate(rows, 1):
        print(f"Quote {i} von {len(rows)}:")
        for name, value in zip(names, row):
            print(f"  {name:<24} {value}")


if __name__ == "__main__":
    main()
