"""Lab 4: schreibt die Feature-Dokumentation in docs/architecture.md, erzeugt aus dem aktuellen SQL (AGENTS.md).

Quelle: die Zeilen "-- @feature name | Quellspalten | verfügbar | berechnet auf welchen Zeilen" in
sql/41_features_trips.sql. Das Skript prüft, dass jedes dokumentierte Feature im SELECT als "AS name" vorkommt und
umgekehrt, und ersetzt den Abschnitt zwischen den Markern <!-- features:start --> und <!-- features:end -->.

Aufruf aus dem Projektordner:  uv run python src/doc_features.py
"""
import re
from pathlib import Path

from build_features import NON_FEATURE_COLUMNS   # eine Definition: Label, Split, Slices (src/ liegt im sys.path)


ROOT = Path(__file__).resolve().parent.parent
SQL = ROOT / "sql" / "41_features_trips.sql"
ARCHITECTURE = ROOT / "docs" / "architecture.md"
START, END = "<!-- features:start -->", "<!-- features:end -->"


def documented_features(sql: str) -> list[list[str]]:
    """The @feature comment lines, split into name, source columns, available at, computed on which rows."""
    rows = []
    for line in sql.splitlines():
        if line.startswith("-- @feature "):
            rows.append([part.strip() for part in line.removeprefix("-- @feature ").split("|")])
    return rows


def selected_columns(sql: str) -> list[str]:
    """Output column names of the final SELECT in the CREATE TABLE statement ("AS name" at the end of a line)."""
    body = sql.split("CREATE OR REPLACE TABLE lake.features.trips AS", 1)[1]
    final_select = body.rsplit("\nSELECT\n", 1)[1].split("\nFROM split_trips", 1)[0]
    return re.findall(r"\bAS (\w+),?\s*$", final_select, flags=re.MULTILINE)


def markdown_table(rows: list[list[str]]) -> str:
    """The feature table as Markdown."""
    lines = ["| Feature | Quellspalten | verfügbar | berechnet auf welchen Zeilen |", "|---|---|---|---|"]
    lines += [f"| `{name}` | {source} | {available} | {computed} |" for name, source, available, computed in rows]
    return "\n".join(lines)


def main() -> None:
    """Check the SQL against its documentation, then write the table into docs/architecture.md."""
    sql = SQL.read_text(encoding="utf-8")
    rows = documented_features(sql)
    documented = [row[0] for row in rows]
    features_in_select = [c for c in selected_columns(sql) if c not in NON_FEATURE_COLUMNS]
    assert documented == features_in_select, (
        f"Dokumentation und SELECT passen nicht zusammen:\n  @feature: {documented}\n  SELECT:   {features_in_select}")

    section = (f"{START}\n*Erzeugt von `src/doc_features.py` aus `sql/41_features_trips.sql` (nicht von Hand bearbeiten).*\n\n"
               f"{markdown_table(rows)}\n{END}")
    text = ARCHITECTURE.read_text(encoding="utf-8")
    if START in text:
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: section, text, flags=re.DOTALL)
    else:
        raise SystemExit(f"Marker {START} fehlt in {ARCHITECTURE.relative_to(ROOT)}")
    ARCHITECTURE.write_text(text, encoding="utf-8")
    print(f"{len(rows)} Features in {ARCHITECTURE.relative_to(ROOT)} geschrieben")


if __name__ == "__main__":
    main()
