"""Lab 6 Step 4: der Quote-Service (FastAPI). POST /quote gibt Dauer, Ankunftszeit und das Modell zurück.

Befehle (genau so im Terminal, aus dem Projektordner):
  Terminal 1, Service starten (läuft, bis Ctrl+C):
    OMP_NUM_THREADS=1 uv run uvicorn serve:app --app-dir src --port 8000 --root-path /proxy/8000
  dann im Browser (Tab PORTS, Port 8000, "Open in Browser") an die Adresse /docs anhängen, z. B.
    https://<adresse>/proxy/8000/docs
  ohne /docs-Seite geht auch:
    OMP_NUM_THREADS=1 uv run uvicorn serve:app --app-dir src --port 8000
  Terminal 2, Anfragen:
    curl -s http://127.0.0.1:8000/model
    curl -s -X POST http://127.0.0.1:8000/quote -H "Content-Type: application/json" -d '{"booking_id": "demo-1", "pickup_datetime": "2026-02-20T08:15:00", "pickup_location_id": 161, "dropoff_location_id": 236, "service_type": "yellow", "trip_distance": 2.1, "fare_type": "flex"}'
    uv run python src/quote_example.py --seed 42

Beim Start, EINMAL (lifespan):
1. die Zeile status = 'serving' aus lake.ml.model_registry lesen,
2. den sha256 der Modelldatei prüfen (stimmt er nicht, startet der Service nicht) und das Modell laden,
3. die Batch-Feature-Tabellen des registrierten Feature-Snapshots (lake.features.*, AT VERSION) in eine DuckDB im
   Speicher kopieren (als batch_history, batch_calendar, batch_weather_forecast, batch_zones), dann die Lake abhängen.
Je Anfrage: eigener DuckDB-Cursor; die Anfrage wird die Ein-Zeilen-Tabelle requests, sql/39_booking_features.sql
(DIESELBE Datei wie im Training) macht daraus die Features, das Modell sagt voraus. Keine Anfrage liest die Lake.
Quote-Log (Step 7): jede Quote eine Zeile in data/quotes.duckdb (Tabelle quotes, sql/74), jede Ablehnung eine Zeile in
refusals (sql/75); synchron in der Anfrage, die Zeit dafür steht in timings_ms["log"]. Solange der Service läuft, hält
er die Datei offen: andere Prozesse lesen das Log erst nach dem Stopp (Ctrl+C). Andere Datei: QUOTECAB_LOG=<datei>.
Abgelehnt (HTTP 422, mit Grund): die Regeln in docs/design/lab6.md, Step 4.
Andere Lake (nur für Tests): QUOTECAB_LAKE_DIR=<ordner>.
Absichtlicher Fehler NUR für den Skew-Test (Lab 6 Step 5, "break it on purpose once"): QUOTECAB_BUG=weather_gmt nimmt das
Wetter der GMT-Stunde statt der New Yorker Stunde (5 Stunden verschoben). GET /model zeigt den Fehler an.
"""
import hashlib
import json
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

import duckdb
import joblib
import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field

from build_features import BATCH_TABLES   # dieselben Batch-Tabellen und Spalten wie im Training


ROOT = Path(__file__).resolve().parent.parent
LAKE_DIR = os.environ.get("QUOTECAB_LAKE_DIR", "data/lake")
FEATURE_SQL = ROOT / "sql" / "39_booking_features.sql"
QUOTE_LOG = os.environ.get("QUOTECAB_LOG", "data/quotes.duckdb")   # Lab 6 Step 7; Tests schreiben in eine eigene Datei
LOG_TABLES = ("74_quote_log_quotes.sql", "75_quote_log_refusals.sql")
# Regel 6: bis Ende 28. Februar 2026; src/weather_etl.py lädt die Vorhersage für Januar und Februar (Ortszeit).
QUOTE_UNTIL = datetime(2026, 3, 1, 0, 0)
MAX_DISTANCE_MI = 50.0   # Regel 5 (docs/design/lab6.md): 99.99 % der train-Fahrten liegen unter 50 Meilen
STATE: dict = {}   # beim Start einmal gefüllt: Modell, Feature-Liste, Registry-Zeile, DuckDB im Speicher, SQL
BUG = os.environ.get("QUOTECAB_BUG")   # None im Betrieb; nur für den Skew-Test (Lab 6 Step 5)
BUGS = {"weather_gmt": "Wetter der GMT-Stunde statt der New Yorker Stunde (5 Stunden später)"}


class QuoteRequest(BaseModel):
    """One booking as the app sends it (rules 1-3 and 5 are checked here, the others need the batch tables)."""
    booking_id: str = Field(min_length=1, max_length=100)
    pickup_datetime: datetime = Field(description="New York local time, without a time zone")
    pickup_location_id: int
    dropoff_location_id: int
    service_type: Literal["yellow", "green"]
    trip_distance: float = Field(gt=0, le=MAX_DISTANCE_MI, description="planned distance in miles")
    fare_type: Literal["flex"]


class QuoteResponse(BaseModel):
    """The quote and the model that made it."""
    booking_id: str
    duration_min: float
    arrival_time: datetime
    deployment_id: int
    model_run: int
    model: str
    model_sha256: str
    timings_ms: dict[str, float] = Field(description="Zeit im Service: check, features (sql/39), predict, total, log")


def sha256_of(path: Path) -> str:
    """sha256 of a file, read in blocks (same function as src/register_model.py)."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def apply_bug(db: duckdb.DuckDBPyConnection, bug: str | None) -> None:
    """The deliberate serving-only bug of Lab 6 Step 5 (also used by src/skew_bug_mae.py to measure its test MAE).
    weather_gmt: the forecast row of the GMT hour is joined to the New York pickup hour (February: GMT = local + 5 h)."""
    if bug is None:
        return
    if bug not in BUGS:
        raise RuntimeError(f"unbekannter Fehler {bug}; bekannt: {sorted(BUGS)}")
    columns = BATCH_TABLES["weather_forecast"].replace("hour_local, ", "")
    db.execute(f"CREATE TABLE batch_weather_forecast_bug AS SELECT hour_local - INTERVAL 5 HOUR AS hour_local, {columns} "
               "FROM batch_weather_forecast")
    db.execute("DROP TABLE batch_weather_forecast")
    db.execute("ALTER TABLE batch_weather_forecast_bug RENAME TO batch_weather_forecast")


def load_serving_state(lake_dir: str) -> dict:
    """Read the serving registry row, check the model file's hash, load the model, copy the batch feature tables."""
    os.chdir(ROOT)
    db = duckdb.connect()   # DuckDB im Speicher, nur für diesen Prozess
    db.execute("SET memory_limit='3GB'")
    db.execute("SET threads=2")
    db.execute("INSTALL ducklake")
    db.execute("LOAD ducklake")
    db.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/', READ_ONLY)")
    rows = db.execute("SELECT deployment_id, run_id, model, model_file, model_sha256, feature_snapshot, features, "
                      "serving_from FROM lake.ml.model_registry WHERE status = 'serving'").fetchall()
    if len(rows) != 1:
        raise RuntimeError(f"{len(rows)} Zeilen mit status 'serving' in lake.ml.model_registry statt genau einer")
    deployment_id, run_id, model_name, model_file, expected_sha, snapshot, features, serving_from = rows[0]
    actual_sha = sha256_of(ROOT / model_file)
    if actual_sha != expected_sha:
        raise RuntimeError(f"sha256 von {model_file} ist {actual_sha}, die Registry erwartet {expected_sha}: kein Start")
    model = joblib.load(ROOT / model_file)
    for name, columns in BATCH_TABLES.items():
        db.execute(f"CREATE TABLE batch_{name} AS SELECT {columns} FROM lake.features.{name} AT (VERSION => {snapshot})")
    apply_bug(db, BUG)
    if BUG:
        print(f"ACHTUNG: absichtlicher Fehler {BUG}: {BUGS[BUG]} (nur für den Skew-Test)")
    zones = {row[0] for row in db.execute("SELECT location_id FROM batch_zones").fetchall()}
    db.execute("DETACH lake")   # ab hier liest keine Anfrage die Lake
    return {"db": db, "model": model, "features": [f.strip() for f in features.split(",")], "zones": zones,
            "sql": FEATURE_SQL.read_text(), "serving_from": serving_from, "deployment_id": deployment_id,
            "run_id": run_id, "model_name": model_name, "sha256": expected_sha, "feature_snapshot": snapshot,
            "bug": BUG}


def open_quote_log(path: str) -> duckdb.DuckDBPyConnection:
    """Open (or create) the quote log data/quotes.duckdb with its two tables (sql/74, sql/75)."""
    (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
    log = duckdb.connect(str(ROOT / path))
    log.execute("SET memory_limit='3GB'")
    log.execute("SET threads=2")
    for name in LOG_TABLES:
        log.execute((ROOT / "sql" / name).read_text())
    return log


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Load everything once at startup and open the quote log; close both databases at shutdown."""
    STATE.update(load_serving_state(LAKE_DIR))
    STATE["log"] = open_quote_log(QUOTE_LOG)
    yield
    STATE["log"].close()
    STATE["db"].close()


app = FastAPI(title="QuoteCab quote service", lifespan=lifespan)


def log_quote(booking: "QuoteRequest", features: dict, duration: float, arrival: datetime, timings: dict) -> None:
    """One row in quotes (own cursor, synchronous, in the request)."""
    cursor = STATE["log"].cursor()
    try:
        model_features = {f: features[f] for f in STATE["features"]}
        cursor.execute("INSERT INTO quotes VALUES (now()::TIMESTAMP, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                       "?, ?, ?, ?)",
                       [booking.booking_id, booking.pickup_datetime, booking.pickup_location_id,
                        booking.dropoff_location_id, booking.service_type, booking.trip_distance, booking.fare_type,
                        json.dumps(model_features), features.get("zone_pair_level"), duration, arrival,
                        STATE["deployment_id"], STATE["run_id"], STATE["sha256"], STATE["feature_snapshot"], STATE["bug"],
                        timings["check"], timings["features"], timings["predict"], timings["total"]])
    finally:
        cursor.close()


def log_refusal(request_json, reason: str) -> None:
    """One row in refusals for an answer with HTTP 422 (own cursor)."""
    booking_id = request_json.get("booking_id") if isinstance(request_json, dict) else None
    cursor = STATE["log"].cursor()
    try:
        cursor.execute("INSERT INTO refusals VALUES (now()::TIMESTAMP, ?, ?, ?, ?, ?)",
                       [str(booking_id) if booking_id is not None else None, json.dumps(request_json, default=str),
                        reason, STATE["deployment_id"], STATE["run_id"]])
    finally:
        cursor.close()


@app.exception_handler(RequestValidationError)
async def refused_by_validation(request: Request, exc: RequestValidationError):
    """Rules checked by pydantic (QuoteRequest): log the refusal, then answer like FastAPI does (422)."""
    if request.url.path.endswith("/quote"):
        first = exc.errors()[0] if exc.errors() else {}
        log_refusal(exc.body, f"{first.get('loc', [''])[-1]}: {first.get('msg', '')}")
    return await request_validation_exception_handler(request, exc)


def check_booking(booking: QuoteRequest) -> None:
    """Rules 4 and 6 of docs/design/lab6.md (zones known, pickup time within the serving period)."""
    unknown = [z for z in (booking.pickup_location_id, booking.dropoff_location_id) if z not in STATE["zones"]]
    if unknown:
        raise HTTPException(422, f"Regel 4: unbekannte Zone(n) {unknown}")
    if booking.pickup_datetime.tzinfo is not None:
        raise HTTPException(422, "pickup_datetime bitte als New Yorker Ortszeit ohne Zeitzone")
    if not STATE["serving_from"] <= booking.pickup_datetime < QUOTE_UNTIL:
        raise HTTPException(422, f"Regel 6: Pickup-Zeit außerhalb von {STATE['serving_from']} bis "
                                 f"{QUOTE_UNTIL - timedelta(seconds=1)} (Modell dient nicht / keine Wetter-Vorhersage)")


def booking_features(booking: QuoteRequest) -> dict:
    """The booking as the one-row table requests, through sql/39 (own cursor); the features by name."""
    cursor = STATE["db"].cursor()
    try:
        cursor.execute("CREATE OR REPLACE TEMP TABLE requests AS SELECT CAST(? AS VARCHAR) AS request_id, "
                       "CAST(? AS TIMESTAMP) AS pickup_datetime, CAST(? AS INTEGER) AS pickup_location_id, "
                       "CAST(? AS INTEGER) AS dropoff_location_id, CAST(? AS VARCHAR) AS service_type, "
                       "CAST(? AS DOUBLE) AS trip_distance, CAST(? AS VARCHAR) AS fare_type",
                       [booking.booking_id, booking.pickup_datetime, booking.pickup_location_id,
                        booking.dropoff_location_id, booking.service_type, booking.trip_distance, booking.fare_type])
        result = cursor.execute(STATE["sql"])
        names = [d[0] for d in result.description]
        row = result.fetchone()
    finally:
        cursor.close()
    return dict(zip(names, row))


@app.post("/quote", response_model=QuoteResponse)
def quote(booking: QuoteRequest) -> QuoteResponse:
    """Quote one booking: check it, compute its features with sql/39, predict with the registered model."""
    start = time.perf_counter()                      # Zeiten im Service (Lab 6 Step 6), ohne HTTP und JSON
    try:
        check_booking(booking)
        t_check = time.perf_counter()
        features = booking_features(booking)
        t_features = time.perf_counter()
        empty = [f for f in STATE["features"] if features.get(f) is None]
        if empty:
            raise HTTPException(422, f"Regel 7: leere Features {empty}")
    except HTTPException as refused:                 # Regeln 4, 6, 7: loggen, dann ablehnen
        log_refusal(booking.model_dump(mode="json"), str(refused.detail))
        raise
    x = np.array([[features[f] for f in STATE["features"]]], dtype=np.float64)   # Reihenfolge wie im Training
    duration = float(STATE["model"].predict(x)[0])
    t_predict = time.perf_counter()
    timings = {"check": (t_check - start) * 1000, "features": (t_features - t_check) * 1000,
               "predict": (t_predict - t_features) * 1000, "total": (t_predict - start) * 1000}
    arrival = booking.pickup_datetime + timedelta(minutes=duration)
    log_quote(booking, features, duration, arrival, timings)    # Lab 6 Step 7: jede Quote, synchron
    timings["log"] = (time.perf_counter() - t_predict) * 1000
    return QuoteResponse(booking_id=booking.booking_id, duration_min=duration, arrival_time=arrival,
                         deployment_id=STATE["deployment_id"], model_run=STATE["run_id"], model=STATE["model_name"],
                         model_sha256=STATE["sha256"], timings_ms=timings)


@app.get("/model")
def serving_model() -> dict:
    """Which model serves, with which batch features (read once at startup)."""
    return {"deployment_id": STATE["deployment_id"], "model_run": STATE["run_id"], "model": STATE["model_name"],
            "model_sha256": STATE["sha256"], "feature_snapshot": STATE["feature_snapshot"],
            "features": STATE["features"], "serving_from": STATE["serving_from"], "quote_until": QUOTE_UNTIL,
            "bug": STATE["bug"]}
