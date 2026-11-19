"""Lab 4 Step 1: Wetter als ETL-Schritt (Extract, Transform in Python, Load in raw).

Open-Meteo liefert verschachteltes JSON (hourly.time ist eine Liste, jede Variable eine gleich lange Liste).
Dieses Skript
1. lädt je Quelle EINE Antwort herunter und speichert sie unverändert unter data/raw/weather/<quelle>.json
   (nur wenn die Datei fehlt: ein zweiter Lauf fragt die API nicht noch einmal),
2. macht daraus in Python eine Zeile pro Stunde (flatten),
3. lädt je Quelle eine Tabelle in raw (raw.weather_observed, raw.weather_forecast) und eine Tabelle
   raw.weather_sources mit Endpoint, Gitterpunkt und Einheiten,
4. führt sql/14_staging_weather.sql aus: GMT -> New Yorker Ortszeit (AT TIME ZONE 'America/New_York').

Zeitstempel: angefragt in GMT (timeformat=unixtime, OHNE timezone-Parameter), weil Open-Meteos timezone die
Sommerzeit ignoriert (labs/lab4.md, AGENTS.md).

Aufruf aus dem Projektordner (nach src/D5_ingest.py):
    uv run python src/weather_etl.py
    oder mit dem Run-Knopf (▶) in VS Code (das Skript braucht keine Argumente)
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"
WEATHER_DIR = ROOT / "data" / "raw" / "weather"

# Central Park (labs/lab4.md). Die GMT-Daten reichen bis 2026-03-01, damit der Abend des 28. Februar (Ortszeit) drin ist.
PARAMS = {
    "latitude": "40.7812",
    "longitude": "-73.9665",
    "start_date": "2026-01-01",
    "end_date": "2026-03-01",
    "hourly": "temperature_2m,precipitation,rain,snowfall,wind_speed_10m",
    "timeformat": "unixtime",
}
HOURLY_VARIABLES = PARAMS["hourly"].split(",")

SOURCES = {
    # Quelle: (Endpoint, Beschreibung)
    "observed": ("https://archive-api.open-meteo.com/v1/archive",
                 "gemessenes Wetter (Archiv), erst Tage später bekannt"),
    "forecast": ("https://historical-forecast-api.open-meteo.com/v1/forecast",
                 "Wetter, wie es damals vorhergesagt wurde"),
}


def connect() -> duckdb.DuckDBPyConnection:
    """Open the warehouse with the required project resource limits."""
    con = duckdb.connect(str(WAREHOUSE))
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def request_url(endpoint: str) -> str:
    """The full request URL for one source (same parameters for both)."""
    return f"{endpoint}?{urllib.parse.urlencode(PARAMS, safe=',')}"


def download_if_missing(source: str) -> Path:
    """Extract: save the API answer unchanged as JSON, one request per source, only if the file is missing."""
    path = WEATHER_DIR / f"{source}.json"
    if path.exists():
        print(f"Schon vorhanden (keine neue Anfrage): {path.relative_to(ROOT)}")
        return path
    WEATHER_DIR.mkdir(parents=True, exist_ok=True)
    url = request_url(SOURCES[source][0])
    print(f"Lade {source}: {url}")
    with urllib.request.urlopen(url, timeout=60) as response:
        body = response.read()
    json.loads(body)                       # nur prüfen, dass es gültiges JSON ist; gespeichert wird unverändert
    path.write_bytes(body)
    return path


def flatten_hourly(answer: dict) -> pd.DataFrame:
    """Transform: one row per hour from the parallel lists in answer['hourly'] (no rows dropped, no values changed)."""
    hourly = answer["hourly"]
    lengths = {name: len(hourly[name]) for name in ["time", *HOURLY_VARIABLES]}
    assert len(set(lengths.values())) == 1, f"Listen unterschiedlich lang: {lengths}"
    frame = pd.DataFrame({"time_unix": hourly["time"]})
    for name in HOURLY_VARIABLES:
        frame[name] = pd.Series(hourly[name], dtype="float64")   # null -> NaN -> in DuckDB NULL
    return frame


def land_raw(con: duckdb.DuckDBPyConnection, source: str, frame: pd.DataFrame) -> None:
    """Load: one raw table per source, row count checked against the JSON."""
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    con.register("weather_frame", frame)
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.weather_{source} AS
        SELECT CAST(time_unix AS BIGINT) AS time_unix, {", ".join(HOURLY_VARIABLES)}
        FROM weather_frame
    """)
    con.unregister("weather_frame")
    rows = con.execute(f"SELECT count(*) FROM raw.weather_{source}").fetchone()[0]
    assert rows == len(frame), f"raw.weather_{source}: {rows} Zeilen, JSON: {len(frame)}"
    print(f"raw.weather_{source}: {rows:,} Stunden (JSON: {len(frame):,})")


def source_metadata(source: str, answer: dict) -> dict:
    """Endpoint, requested point, the grid point the weather model actually used, and the units."""
    return {
        "source": source,
        "endpoint": SOURCES[source][0],
        "description": SOURCES[source][1],
        "requested_latitude": float(PARAMS["latitude"]),
        "requested_longitude": float(PARAMS["longitude"]),
        "grid_latitude": answer.get("latitude"),
        "grid_longitude": answer.get("longitude"),
        "grid_elevation_m": answer.get("elevation"),
        "start_date_gmt": PARAMS["start_date"],
        "end_date_gmt": PARAMS["end_date"],
        "hourly_units": json.dumps(answer.get("hourly_units", {})),
    }


def land_sources(con: duckdb.DuckDBPyConnection, rows: list[dict]) -> None:
    """Load the metadata of both sources into raw.weather_sources."""
    con.register("sources_frame", pd.DataFrame(rows))
    con.execute("CREATE OR REPLACE TABLE raw.weather_sources AS SELECT * FROM sources_frame")
    con.unregister("sources_frame")


def run_staging_sql(con: duckdb.DuckDBPyConnection) -> None:
    """GMT -> New York local time in SQL (sql/14_staging_weather.sql)."""
    con.execute((ROOT / "sql" / "14_staging_weather.sql").read_text())
    for source, hours in con.execute("""
        SELECT source, count(*) FROM staging.weather_hourly GROUP BY source ORDER BY source
    """).fetchall():
        print(f"staging.weather_hourly ({source}): {hours:,} Stunden")


def main() -> None:
    """Extract both sources, flatten them, land them in raw and convert the time zone in staging."""
    con = connect()
    try:
        metadata = []
        for source in SOURCES:
            answer = json.loads(download_if_missing(source).read_text())
            land_raw(con, source, flatten_hourly(answer))
            metadata.append(source_metadata(source, answer))
        land_sources(con, metadata)
        run_staging_sql(con)
    finally:
        con.close()


if __name__ == "__main__":
    main()
