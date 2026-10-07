# Lab 1 report — Data engineering fundamentals

Fill in per block. Instructions: [labs/lab1.md](../labs/lab1.md) · design: [docs/design/lab1.md](../docs/design/lab1.md)

## Block 1 — Data formats
**Hypothesis:**

Ich erwarte, dass Parquet hat kleinste File Size, weil das column-oriented storage, encoding und compression hat. 

Für **Q1(reading full rows)**, ich erwarte, eine kleine Unterschied zwischen performance von verschiedenen Formats, weil alle columns gelesen werden müssen.

Für **Q2(AVG(fare_amount))**, ich erwarte, Parquet ist schneller als die andere Formats, weil Parquet ist columns-oriented, das bedeutet bei Query muss nicht alle dataen gelesen werden(wie bei  CSV & JSON).

Für **Q3(selective data filter)**, ich erwarte, dass sorted Parquet ist schneller als Schuffled-Parquet, weil in Parquet Daten werden als Row-Groups gespeichert, und DuckDB skip irrelevante Daten/Row-Groups druh Parquet-Metadata.

**Setup** (rows, repetitions, cache):

- Data: January 2026 yellow taxi trips
- Same rows for CSV, JSON, and Parquet
- Q1: first 100,000 full rows
- Warm-up: 1 untimed run before measurement
- Repetitions: 7 timed runs per query and format
- Reported value: median execution time
- Cache: warm-cache benchmark after the warm-up run
- Q3: one selected day (2026-01-15)
- Additional Q3 comparison: original Parquet vs. shuffled Parquet

**Results:**

| Format | Size | Q1 full rows (median) | Q2 one column (median) |
|---|---|---|---|
| CSV | | | |
| JSON | | | |
| Parquet | | | |

**Interpretation:**

**Deviations from design / problems found in the agent's benchmark:**

## Block 2 — Data models
**Hypothesis:**

**Hypothesis:**

I expect the relational star schema to be more flexible for different
analytical queries because facts and dimensions are stored separately.

I expect the document model to make pickup-zone-specific queries simpler,
because zone information and precomputed aggregates are stored together
in one JSON document.

**Results:**

**Interpretation:**

**Deviations from design:**

## Block 2b — Harmonizing yellow and green
**Mapping decisions:**

**Deviations from design:**

## Block 3 — OLTP vs. OLAP
**Hypothesis:**

**Results:**

| Engine | 10k inserts | 1k point lookups | GROUP BY |
|---|---|---|---|
| SQLite | | | |
| DuckDB | | | |

**Interpretation:**

## Block 4 — ETL vs. ELT
**Data quality report** (from `clean.dq_report`):

**Rule change — what changed in each pipeline:**

| | ELT (D5) | ETL (D6) |
|---|---|---|
| Files changed | | |
| Needed to re-download? | | |
| Effort | | |

**Interpretation:**

**Deviations from design:**
