"""Block 2 (design D2): relational star schema + document-model counterpart.

Builds warehouse.duckdb for Block 2 of Lab 1:
- fact table `trips` (January 2026 yellow trips, loaded 1:1, ELT style)
- dimensions `zones` (TLC lookup, downloaded if missing), `vendor`,
  `rate_code`, `payment_type` (seeds/*.csv, loaded as-is)
- document model: one JSON document per pickup zone with nested aggregates
- sanity checks: tables non-empty, FK coverage, JSON document count ==
  distinct pickup zones in facts, aggregates equal to relational re-computation

The script is idempotent (all SQL uses CREATE OR REPLACE).

Usage:
    uv run python src/build_star.py
"""

import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
ZONES_CSV = ROOT / "data" / "taxi_zone_lookup.csv"
ZONES_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
WAREHOUSE = ROOT / "warehouse.duckdb"
JSON_OUT = ROOT / "reports" / "pickup_zone_documents.json"
SQL_ORDER = [
    "01_dim_zones.sql",
    "02_dim_vendor.sql",
    "03_dim_rate_code.sql",
    "04_dim_payment_type.sql",
    "05_fact_trips.sql",
    "06_zone_documents.sql",
]


def connect() -> duckdb.DuckDBPyConnection:
    """Open the warehouse with the resource limits from AGENTS.md."""
    con = duckdb.connect(WAREHOUSE)
    con.execute("SET memory_limit='3GB'; SET threads=2;")
    return con


def ensure_zones_csv() -> None:
    """Download the TLC zone lookup if it is not present in data/ yet."""
    if not ZONES_CSV.exists():
        import urllib.request
        print(f"Downloading {ZONES_URL} ...")
        urllib.request.urlretrieve(ZONES_URL, ZONES_CSV)


def build_schema(con: duckdb.DuckDBPyConnection) -> None:
    """Run all Block-2 SQL files in numbered order."""
    for name in SQL_ORDER:
        print(f"  applying sql/{name}")
        con.execute((ROOT / "sql" / name).read_text())


def scalar(con, sql: str):
    """Run a one-line helper query and return its single value."""
    return con.execute(sql).fetchone()[0]


# ------------------------------------------------------------ sanity checks
def check_tables_not_empty(con) -> dict[str, int]:
    """Fact and dimension tables must contain data."""
    counts = {t: scalar(con, f"SELECT count(*) FROM {t}")
              for t in ["trips", "zones", "vendor", "rate_code",
                        "payment_type", "pickup_zone_documents"]}
    for table, n in counts.items():
        assert n > 0, f"table {table} is empty"
    return counts


def check_fk_coverage(con) -> dict[str, tuple[int, int]]:
    """How many fact-row IDs have a matching dimension row (computed, not guessed)."""
    checks = {
        "PULocationID->zones": "SELECT count(*) FROM trips t LEFT JOIN zones z "
                               "ON z.LocationID = t.PULocationID WHERE z.LocationID IS NULL",
        "DOLocationID->zones": "SELECT count(*) FROM trips t LEFT JOIN zones z "
                               "ON z.LocationID = t.DOLocationID WHERE z.LocationID IS NULL",
        "VendorID->vendor":    "SELECT count(*) FROM trips t LEFT JOIN vendor v "
                               "ON v.vendor_id = t.VendorID WHERE v.vendor_id IS NULL",
        "RatecodeID->rate_code": "SELECT count(*) FROM trips t LEFT JOIN rate_code r "
                                 "ON r.rate_code_id = t.RatecodeID WHERE r.rate_code_id IS NULL",
        "payment_type->payment_type": "SELECT count(*) FROM trips t LEFT JOIN payment_type p "
                                      "ON p.payment_type_id = t.payment_type "
                                      "WHERE p.payment_type_id IS NULL",
    }
    unmatched = {name: scalar(con, sql) for name, sql in checks.items()}
    n_trips = scalar(con, "SELECT count(*) FROM trips")
    # Reported, not asserted: D2 names these FKs "optional" (}o--o|) except zones.
    print("  FK check (unmatched fact rows / total):")
    for name, n in unmatched.items():
        print(f"    {name}: {n} / {n_trips}")
    return unmatched, n_trips


def check_documents(con, n_trips: int) -> int:
    """One JSON document per pickup zone that occurs in the fact data,
    and aggregate values consistent with the relational source."""
    n_docs = scalar(con, "SELECT count(*) FROM pickup_zone_documents")
    n_zones = scalar(con, "SELECT count(DISTINCT PULocationID) FROM trips")
    assert n_docs == n_zones, f"{n_docs} documents != {n_zones} distinct pickup zones"

    # Trip counts inside the documents must sum to the fact row count (no trip lost).
    total_in_docs = scalar(
        con,
        "SELECT sum((document->>'total_trips')::BIGINT) FROM pickup_zone_documents")
    assert total_in_docs == n_trips, "document trip counts do not sum to fact rows"

    # Per-zone grand totals and payment-type breakdowns must match SQL.
    diff_total = scalar(
        con,
        "SELECT count(*) FROM pickup_zone_documents d "
        "WHERE (d.document->>'total_trips')::BIGINT != ("
        "  SELECT count(*) FROM trips t WHERE t.PULocationID = d.location_id)")
    assert diff_total == 0, "total_trips differs between documents and relational model"

    # Nested aggregates: unpack the JSON lists back into relational rows and
    # compare with fresh SQL aggregates via symmetric difference (EXCEPT).
    diff_pay = scalar(
        con,
        "WITH rel AS (SELECT PULocationID AS loc, coalesce(p.payment_type_name, "
        "  'unknown id ' || t.payment_type) AS pt, count(*) AS n "
        "  FROM trips t LEFT JOIN payment_type p "
        "    ON p.payment_type_id = t.payment_type GROUP BY ALL),"
        "doc AS (SELECT d.location_id AS loc, (e.value->>'payment_type') AS pt,"
        "        (e.value->>'trips')::BIGINT AS n "
        "        FROM pickup_zone_documents d,"
        "        json_each((d.document->>'trips_per_payment_type')::JSON) e) "
        "SELECT count(*) FROM ((SELECT * FROM rel EXCEPT SELECT * FROM doc) "
        "                      UNION ALL "
        "                      (SELECT * FROM doc EXCEPT SELECT * FROM rel))")
    assert diff_pay == 0, "trips_per_payment_type differs from relational aggregates"

    # avg(fare) per dropoff borough: float avg -> round both sides, compare sets
    diff_borough = scalar(
        con,
        "WITH rel AS (SELECT t.PULocationID AS loc, coalesce(z.Borough,'unknown') AS b,"
        "             round(avg(t.fare_amount), 6) AS a, count(*) AS n "
        "             FROM trips t LEFT JOIN zones z "
        "               ON z.LocationID = t.DOLocationID GROUP BY ALL),"
        "doc AS (SELECT d.location_id AS loc, (e.value->>'dropoff_borough') AS b,"
        "        round((e.value->>'avg_fare')::DOUBLE, 6) AS a,"
        "        (e.value->>'trips')::BIGINT AS n "
        "        FROM pickup_zone_documents d,"
        "        json_each((d.document->>'avg_fare_per_dropoff_borough')::JSON) e) "
        "SELECT count(*) FROM ((SELECT * FROM rel EXCEPT SELECT * FROM doc) "
        "                      UNION ALL "
        "                      (SELECT * FROM doc EXCEPT SELECT * FROM rel))")
    assert diff_borough == 0, "avg fare per dropoff borough differs from relational model"
    return n_docs


def export_documents(con) -> None:
    """Write the zone documents as pretty-printed JSON for inspection."""
    docs = con.execute(
        "SELECT document::VARCHAR FROM pickup_zone_documents ORDER BY location_id"
    ).fetchall()
    JSON_OUT.parent.mkdir(exist_ok=True)
    JSON_OUT.write_text(
        "[\n" + ",\n".join(json.dumps(json.loads(d[0]), indent=2) for d in docs) + "\n]\n")
    print(f"  wrote {JSON_OUT} ({len(docs)} documents)")


def main() -> None:
    ensure_zones_csv()
    con = connect()
    print("Building star schema ...")
    build_schema(con)

    print("Sanity checks ...")
    counts = check_tables_not_empty(con)
    print("  row counts:", counts)
    unmatched, n_trips = check_fk_coverage(con)
    n_docs = check_documents(con, n_trips)
    print(f"  documents consistent: {n_docs} zones, aggregates match relational model")
    export_documents(con)
    print("Done.")


if __name__ == "__main__":
    main()
