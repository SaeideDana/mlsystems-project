"""Lab 4: Diagramme für docs/architecture.md als eigenständige SVG-Dateien (AGENTS.md: ab Lab 4 SVG, aus einem Skript).

Zeichnet den Datenfluss des aktuellen Codes. Nie ein SVG von Hand bearbeiten: nach jeder Änderung neu erzeugen mit
    uv run python src/figures_lab4.py
Die Zeilenzahlen in raw werden aus warehouse.duckdb gelesen, die der Feature-Tabelle aus der Lake (Stand beim Zeichnen,
mit Snapshot); fehlt eine Tabelle, steht dort "?". Andere Lake (nur für Tests): LAB4_LAKE_DIR=<ordner>.
"""
import os
from html import escape
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent.parent
FIGURES = ROOT / "docs" / "figures"

FONT = "Helvetica, Arial, sans-serif"
COLORS = {
    "background": "#ffffff",
    "text": "#1f2328",
    "muted": "#57606a",
    "line": "#57606a",
    "band": "#f6f8fa",
    "source": "#fff8e6",     # Quellen (Dateien, APIs)
    "warehouse": "#eaf2fb",  # warehouse.duckdb (raw, staging)
    "lake": "#eaf7ee",       # DuckLake
    "border": "#8c959f",
    "new": "#bf5700",        # neu in Lab 4
    "leak": "#fdecea",       # Leakage-Tabellen (nur für den Leakage-Versuch)
}

# Spalten (linker Rand) und Zeilen (oberer Rand) des Rasters
LEFT_BAND = 175
COL_W, COL_GAP = 270, 30
COLS = [LEFT_BAND + 15 + i * (COL_W + COL_GAP) for i in range(4)]
BOX_H = 78
ROWS = [60, 240, 420, 600, 780, 960]
WIDTH = COLS[-1] + COL_W + 20
HEIGHT = ROWS[-1] + BOX_H + 70


def raw_counts() -> dict[str, str]:
    """Row counts of the raw tables shown in the diagram, read from the warehouse ('?' if missing)."""
    queries = {
        "trips": "SELECT (SELECT count(*) FROM raw.yellow_trips) + (SELECT count(*) FROM raw.green_trips)",
        "holidays": "SELECT count(*) FROM raw.holidays",
        "observed": "SELECT count(*) FROM raw.weather_observed",
        "forecast": "SELECT count(*) FROM raw.weather_forecast",
    }
    counts = {}
    try:
        con = duckdb.connect(str(ROOT / "warehouse.duckdb"), read_only=True)
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
    except duckdb.Error:
        return {name: "?" for name in queries}
    try:
        for name, sql in queries.items():
            try:
                counts[name] = f"{con.execute(sql).fetchone()[0]:,}"
            except duckdb.Error:
                counts[name] = "?"
    finally:
        con.close()
    return counts


def feature_counts() -> str:
    """Rows of lake.features.trips per split and the snapshot, read-only from the lake ('?' if missing)."""
    lake_dir = os.environ.get("LAB4_LAKE_DIR", "data/lake")
    cwd = os.getcwd()
    os.chdir(ROOT)   # die Lake speichert ihren Datenpfad relativ zum Projektordner
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'; SET threads=2; INSTALL ducklake; LOAD ducklake;")
        con.execute(f"ATTACH 'ducklake:{lake_dir}/catalog.ducklake' AS lake (DATA_PATH '{lake_dir}/files/', READ_ONLY)")
        # der Snapshot, in dem features.trips zuletzt (neu) gebaut wurde, nicht der aktuelle (danach kommen Runs)
        snapshot = con.execute("""
            SELECT max(snapshot_id) FROM lake.snapshots()
            WHERE list_contains(changes['tables_created'], 'features.trips')
        """).fetchone()[0]
        rows = dict(con.execute("SELECT split, count(*) FROM lake.features.trips GROUP BY split").fetchall())
        return (f"train {rows.get('train', 0):,} · val. {rows.get('validation', 0):,} · "
                f"test {rows.get('test', 0):,} (Snapshot {snapshot})")
    except duckdb.Error:
        return "Zeilen: ? (keine Lake mit lake.features.trips)"
    finally:
        con.close()
        os.chdir(cwd)


def text(x: float, y: float, lines: list[str], size: int = 13, weight: str = "normal",
         color: str = COLORS["text"], anchor: str = "start") -> str:
    """SVG text, one <tspan> per line."""
    spans = "".join(
        f'<tspan x="{x}" dy="{0 if i == 0 else size + 3}">{escape(line)}</tspan>' for i, line in enumerate(lines)
    )
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{spans}</text>')


def box(col: int, row: int, title: str, lines: list[str], fill: str, span: int = 1,
        new: bool = False, dashed: bool = False) -> str:
    """A rounded box in the grid with a bold title and detail lines; orange border = new in Lab 4."""
    x, y = COLS[col], ROWS[row]
    w = COL_W * span + COL_GAP * (span - 1)
    stroke = COLORS["new"] if new else COLORS["border"]
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{BOX_H}" rx="8" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{2 if new else 1.2}"{dash}/>'
            + text(x + 12, y + 22, [title], size=14, weight="bold")
            + text(x + 12, y + 42, lines, size=12, color=COLORS["muted"]))


def arrow(x: float, row_from: int, row_to: int, label: list[str], x_to: float | None = None,
          label_x: float | None = None) -> str:
    """A downward arrow from the bottom of one row to the top of another, labelled with file and function."""
    y1, y2 = ROWS[row_from] + BOX_H, ROWS[row_to]
    x2 = x if x_to is None else x_to
    line = (f'<line x1="{x}" y1="{y1}" x2="{x2}" y2="{y2 - 2}" stroke="{COLORS["line"]}" stroke-width="1.6" '
            f'marker-end="url(#head)"/>')
    label_y = y1 + (y2 - y1) / 2 - (len(label) - 1) * 7 + 4
    return line + text(label_x if label_x is not None else min(x, x2) + 9, label_y, label, size=11)


def layer_band(row: int, title: str, where: str) -> str:
    """The layer name on the left of a row."""
    y = ROWS[row]
    return (f'<rect x="10" y="{y}" width="{LEFT_BAND - 10}" height="{BOX_H}" rx="6" fill="{COLORS["band"]}"/>'
            + text(22, y + 30, [title], size=14, weight="bold")
            + text(22, y + 50, [where], size=11, color=COLORS["muted"]))


def svg_document(body: str, title: str, caption: str) -> str:
    """Standalone SVG with explicit white background (readable in light and dark mode), arrow head and title."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">
<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
<path d="M 0 0 L 10 5 L 0 10 z" fill="{COLORS["line"]}"/></marker></defs>
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="{COLORS["background"]}"/>
{text(15, 32, [title], size=18, weight="bold")}
{body}
{text(15, HEIGHT - 22, [caption], size=11, color=COLORS["muted"])}
</svg>
"""


def dataflow_step1() -> str:
    """Data flow of Lab 4 so far: December as history, weather ETL, holidays, clean layer, feature table, Lab 3 runs."""
    n = raw_counts()
    parts = [
        layer_band(0, "Quellen", "Dateien und APIs"),
        layer_band(1, "raw", "warehouse.duckdb"),
        layer_band(2, "staging", "warehouse.duckdb"),
        layer_band(3, "lake.clean", "DuckLake (Snapshots)"),
        layer_band(4, "lake.features", "DuckLake (Snapshots)"),
        layer_band(5, "lake.ml", "DuckLake (Snapshots)"),

        # Quellen
        box(0, 0, "TLC Parquet, yellow + green",
            ["2025-12 (History, neu), 2026-01, 2026-02", "data/raw/*_tripdata_YYYY-MM.parquet"],
            COLORS["source"], new=True),
        box(1, 0, "CSV: Zonen und seeds/",
            ["taxi_zone_lookup.csv, seeds/*.csv", "neu: seeds/holidays.csv"], COLORS["source"], new=True),
        box(2, 0, "Open-Meteo: Archive API",
            ["observed = gemessen, Central Park", "data/raw/weather/observed.json"], COLORS["source"], new=True),
        box(3, 0, "Open-Meteo: Historical Forecast",
            ["forecast = damals vorhergesagt", "data/raw/weather/forecast.json"], COLORS["source"], new=True),

        # raw
        box(0, 1, "raw.yellow_trips, raw.green_trips",
            [f"{n['trips']} Zeilen (3 Monate)", "unverändert aus Parquet"], COLORS["warehouse"]),
        box(1, 1, "raw.zones, raw.holidays, ...",
            [f"raw.holidays: {n['holidays']} Tage, 3 Kalender", "vendor, rate_code, payment_type, ..."],
            COLORS["warehouse"]),
        box(2, 1, "raw.weather_observed",
            [f"{n['observed']} GMT-Stunden, time_unix", "+ raw.weather_sources (Gitterpunkt)"],
            COLORS["warehouse"], new=True),
        box(3, 1, "raw.weather_forecast",
            [f"{n['forecast']} GMT-Stunden, time_unix", "eine Zeile je Stunde (flach)"],
            COLORS["warehouse"], new=True),

        # staging
        box(0, 2, "staging.trips (View)",
            ["yellow + green harmonisiert", "pickup_datetime = Ortszeit New York"], COLORS["warehouse"]),
        box(2, 2, "staging.weather_hourly (View)",
            ["source (observed | forecast), hour_local = GMT AT TIME ZONE",
             "'America/New_York', Temperatur, Niederschlag, Schnee, Wind"],
            COLORS["warehouse"], span=2, new=True),

        # clean (nur Spalte 0, damit die Pfeile in Spalte 1 frei vorbeikommen)
        box(0, 3, "clean.trips (+ trips_model, splits)",
            ["Dez. bis Feb., exclusion_reason", "Dezember: kein Split"], COLORS["lake"]),

        # features
        box(1, 4, "features.trips (explizite Spaltenliste)",
            ["16 Features (13 + 3 eigene aus Step 5) + Label, split, Slices",
             feature_counts()], COLORS["lake"], span=2, new=True),
        box(3, 4, "leakage.* (nur Step 4)",
            ["B: + fare_amount · C: Median eigener", "Zeitraum · D: observed statt forecast"],
            COLORS["leak"], new=True, dashed=True),

        # ml
        box(0, 5, "ml.runs, ml.run_metrics",
            ["Runs: Lab-3-Regel und Random Forest", "Snapshot, commit, Features, MAE je Slice"], COLORS["lake"], new=True),

        # Pfeile: Datei und Funktion, die den Schritt ausführen
        arrow(COLS[0] + 50, 0, 1, ["src/D5_ingest.py:", "extract_sources(), load_raw()"]),
        arrow(COLS[1] + 50, 0, 1, ["src/D5_ingest.py:", "load_raw(), load_seed_tables()"]),
        arrow(COLS[2] + 50, 0, 1, ["src/weather_etl.py: download_if_missing(),", "flatten_hourly(), land_raw()"]),
        arrow(COLS[3] + 50, 0, 1, ["src/weather_etl.py: download_if_missing(),", "flatten_hourly(), land_raw()"]),
        arrow(COLS[0] + 50, 1, 2, ["sql/11, 12, 13_staging_*.sql", "(D5_ingest.py: run_transformations())"]),
        arrow(COLS[2] + 50, 1, 2, ["sql/14_staging_weather.sql", "(weather_etl.py: run_staging_sql())"]),
        arrow(COLS[3] + 50, 1, 2, ["sql/14_staging_weather.sql"]),
        arrow(COLS[0] + 50, 2, 3, ["sql/20 bis 23 in einer Transaktion", "(D5_ingest.py: write_clean_layer_to_lake())"]),
        arrow(COLS[1] + 50, 1, 3, ["Lookups", "(sql/21)"], x_to=COLS[0] + 240, label_x=COLS[1] + 30),
        arrow(COLS[1] + 200, 1, 4, ["raw.holidays: federal,", "nyc_schools (sql/34, 39)"], label_x=COLS[1] + 209),
        arrow(COLS[2] + 150, 2, 4, ["Wetter (forecast) je Pickup-Stunde", "(sql/35, sql/39_booking_features.sql)"],
              label_x=COLS[2] + 159),
        arrow(COLS[0] + 200, 3, 4, ["src/build_features.py:", "build_features(), eine", "Transaktion: sql/34–40, 42"],
              x_to=COLS[1] + 40, label_x=COLS[1] + 5),
        arrow(COLS[0] + 50, 3, 5, ["src/run_rule.py:", "sql/30, sql/31", "(liest AT VERSION)"], label_x=COLS[0] + 59),
        arrow(COLS[0] + 262, 3, 4, ["src/build_leakage.py:", "sql/38–40, 43, 50–52"],
              x_to=COLS[3] + 40, label_x=COLS[3] + 8),
        arrow(COLS[3] + 150, 2, 4, ["observed", "(nur Run D)"], label_x=COLS[3] + 159),
        arrow(COLS[3] + 60, 4, 5, ["train_forest.py --table lake.leakage.*", "(Runs B, C, D)"],
              x_to=COLS[0] + 262, label_x=COLS[2] + 175),
        arrow(COLS[1] + 60, 4, 5, ["src/train_forest.py", "(Run A, feste", "Einstellungen)"],
              x_to=COLS[0] + 245, label_x=COLS[1] + 50),

        text(COLS[2] + 12, ROWS[5] + 26, ["Orange Rahmen: neu in Lab 4"], size=12, color=COLORS["new"]),
    ]
    return svg_document(
        "\n".join(parts),
        "Lab 4: Datenfluss bis zur Feature-Tabelle und zu den Runs (aktueller Code)",
        "Zeilenzahlen: raw aus warehouse.duckdb, features aus der Lake (Snapshot), beim Zeichnen. Pfeile: Datei und Funktion. "
        "Erzeugt mit src/figures_lab4.py.",
    )


def main() -> None:
    """Write every Lab 4 diagram to docs/figures/."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    path = FIGURES / "lab4_dataflow.svg"
    path.write_text(dataflow_step1(), encoding="utf-8")
    print(f"geschrieben: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
