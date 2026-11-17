"""Lab 4 Step 2: die Feature-Tabelle in der Lake darf nur Features aus der Allow-List in docs/design/lab4.md enthalten.

Der Test liest
- die Allow-List: die Feature-Namen in der ersten Spalte der Tabelle unter "## Feature-Tabelle" in docs/design/lab4.md,
- die Spalten von lake.features.trips (DESCRIBE, Lake nur lesend),
und schlägt fehl, wenn die Tabelle eine Spalte hat, die weder in der Allow-List steht noch Label, Split oder Slice ist,
oder wenn ein Feature der Allow-List fehlt. Ohne Lake (z. B. auf einem Rechner ohne Daten) wird er übersprungen.

Aufruf aus dem Projektordner:  uv run pytest tests/test_feature_allowlist.py -v
Andere Lake (nur für Tests):   LAB4_LAKE_DIR=<ordner> uv run pytest ...
"""
import importlib.util
import os
import re
from pathlib import Path

import duckdb
import pytest


ROOT = Path(__file__).resolve().parent.parent
DESIGN = ROOT / "docs" / "design" / "lab4.md"
LAKE_DIR = os.environ.get("LAB4_LAKE_DIR", "data/lake")

# Spalten, die während oder nach der Fahrt gemessen werden (AGENTS.md): nie in der Feature-Tabelle.
LEAKAGE_COLUMNS = {"fare_amount", "extra", "tip_amount", "tolls_amount", "total_amount", "congestion_surcharge",
                   "cbd_congestion_fee", "store_and_fwd_flag", "dropoff_datetime", "payment_type"}


def non_feature_columns() -> set[str]:
    """Label, split and slice columns, taken from src/build_features.py (one definition)."""
    spec = importlib.util.spec_from_file_location("build_features", ROOT / "src" / "build_features.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return set(module.NON_FEATURE_COLUMNS)


def allow_list() -> set[str]:
    """Feature names from the first column of the table under '## Feature-Tabelle' in docs/design/lab4.md."""
    text = DESIGN.read_text(encoding="utf-8")
    section = text.split("## Feature-Tabelle", 1)[1].split("\n## ", 1)[0]
    return set(re.findall(r"^\| `([a-z0-9_]+)` \|", section, flags=re.MULTILINE))


def lake_columns() -> set[str]:
    """Columns of lake.features.trips, read-only."""
    os.chdir(ROOT)
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'; SET threads=2;")
        con.execute("INSTALL ducklake; LOAD ducklake;")
        con.execute(f"ATTACH 'ducklake:{LAKE_DIR}/catalog.ducklake' AS lake (DATA_PATH '{LAKE_DIR}/files/', READ_ONLY)")
        return {row[0] for row in con.execute("DESCRIBE lake.features.trips").fetchall()}
    finally:
        con.close()


@pytest.fixture(scope="module")
def columns() -> set[str]:
    """The lake table's columns, or skip when there is no lake with a feature table."""
    if not (ROOT / LAKE_DIR / "catalog.ducklake").exists() and not Path(LAKE_DIR, "catalog.ducklake").exists():
        pytest.skip(f"keine DuckLake unter {LAKE_DIR}")
    try:
        return lake_columns()
    except duckdb.Error as error:
        pytest.skip(f"lake.features.trips nicht lesbar: {error}")


def test_allow_list_is_not_empty():
    """The design file has a feature table the test can read."""
    assert len(allow_list()) >= 1


def test_no_column_outside_the_allow_list(columns):
    """Every column is a feature from the allow-list, or label / split / slice."""
    extra = columns - allow_list() - non_feature_columns()
    assert not extra, f"Spalten ohne Eintrag in docs/design/lab4.md: {sorted(extra)}"


def test_every_allowed_feature_is_built(columns):
    """Every feature in the allow-list exists in the lake table."""
    missing = allow_list() - columns
    assert not missing, f"Features aus docs/design/lab4.md fehlen in lake.features.trips: {sorted(missing)}"


def test_no_leakage_column(columns):
    """No column measured during or after the trip (AGENTS.md), whatever the allow-list says."""
    leaked = columns & LEAKAGE_COLUMNS
    assert not leaked, f"Leakage-Spalten in der Feature-Tabelle: {sorted(leaked)}"
