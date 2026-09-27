# Lab 1 report — Data engineering fundamentals

Fill in per block. Instructions: [labs/lab1.md](../labs/lab1.md) · design: [docs/design/lab1.md](../docs/design/lab1.md)

## Block 1 — Data formats
**Hypothesis:**

**Setup** (rows, repetitions, cache):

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
