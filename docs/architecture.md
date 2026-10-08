# Architecture (maintained by the coding agent)

> Generated from the **actual code** by the coding agent, as required by `AGENTS.md`.
> Compare it with `docs/design/labN.md` and note deviations in `reports/labN.md`.

## Block 1 — File-format benchmark (D1)

Implemented in `src/benchmark_formats.py`. No warehouse build yet; the benchmark works directly on files in `data/`.

### Data flow

```mermaid
flowchart LR
    src[("yellow_tripdata_2026-01.parquet<br/>downloaded original, 3,724,889 rows")]
    src -->|"benchmark_formats.py: export_formats()<br/>DuckDB COPY (FORMAT CSV, HEADER)"| csv["data/trips.csv<br/>text, row-major"]
    src -->|"benchmark_formats.py: export_formats()<br/>DuckDB COPY (FORMAT JSON, ARRAY)"| json["data/trips.json<br/>text, row-major, self-describing"]
    src -->|"benchmark_formats.py: export_formats()<br/>DuckDB COPY (FORMAT PARQUET)"| pq["data/trips.parquet<br/>binary, columnar"]
    src -->|"benchmark_formats.py: make_shuffled_copy()<br/>COPY ORDER BY random()"| pqs["data/trips_shuffled.parquet<br/>same rows, random order"]
    csv & json & pq --> q1["Q1: SELECT * LIMIT 100000"]
    csv & json & pq --> q2["Q2: SELECT avg(fare_amount)"]
    csv & json & pq --> q3["Q3: count(*) WHERE pickup on 2026-01-15"]
    pqs --> q3s["Q3 on shuffled Parquet"]

    q1 & q2 & q3 & q3s --> res[["reports/benchmark_block1.md<br/>median (min-max) of 7 timed runs<br/>after 1 untimed warm-up"]]
```



- The three formats are exported from **one** source Parquet with DuckDB `COPY`, so they contain logical rows— the benchmark compares formats, not data.
- CSV and JSON are **text, row-major** formats (JSON additionally self-describing: it repeats every column name per row, which explains its size); Parquet is a **binary, column-major** format with compression and per-row-group statistics.
- A sanity check (`row_counts()`, hard `assert`) verifies that source, CSV, JSON and Parquet all contain exactly **3,724,889 rows** before any timing happens — it counts the full exported files, so the exports have the same total row count and no net row loss is observed.
- For JSON, DuckDB automatically infers the schema when reading the file; for CSV, auto_detect=true is used. In the benchmark, tpep_pickup_datetime is interpreted as a timestamp in all formats, so Q3 has the same filter semantics.

### Row order and row groups (why Q3 differs)

```mermaid
flowchart LR
    subgraph source["yellow_tripdata_2026-01.parquet, source, 4 row groups"]
        srgs["rows are not strictly time-ordered<br/>3 groups cover roughly 1-2 weeks each<br/>1 group spans 2026-01-01 .. 2026-02-01"]
    end
    subgraph ordered["data/trips.parquet, 31 row groups"]
        rg1["most groups cover short ~1-5 day windows<br/>group 21 spans 2026-01-01 .. 2026-02-01"]
    end
    subgraph shuffled["data/trips_shuffled.parquet, 31 row groups"]
        rgs["rows are randomly ordered<br/>row-group min/max ranges strongly overlap"]
    end
    q3o["Q3 filter 2026-01-15:<br/>can skip many row groups<br/>via min/max statistics"]
    q3sh["Q3 filter 2026-01-15:<br/>row-group skipping becomes ineffective<br/>so more data must be scanned"]
    rg1 --> q3o
    rgs --> q3sh
```

- The **source** file's rows are *not* strictly ordered by `tpep_pickup_datetime` (checked with a `lag() over ()` query — answer documented in the benchmark report). It has **4 row groups** (min/max from `parquet_metadata()`): three cover windows of roughly 1–2 weeks, but row group 2 spans **2026-01-01 .. 2026-02-01**, i.e. almost the whole month — so even in the source, physical order and logical order disagree.
- The exported `data/trips.parquet` has **31 row groups** (DuckDB writes them in input order). Most cover short time windows of ~1–4 days, but **not all are 1–2 days**: row group 21 spans 2026-01-01 .. 2026-02-01 (almost the whole month), because it is written from the source's unsorted row group 2. Still, for the 2026-01-15 filter Q3 can **skip most row groups via min/max statistics** (predicate pushdown).
- In the shuffled copy (verified via `parquet_metadata()`, not assumed) **all 31 row groups** have min ≈ 2025-12-31/2026-01-01 and max ≈ 2026-01-31/2026-02-01, so every group may contain the target day and skipping is impossible: Q3 must decompress and scan all 31 row groups. Same rows, same row count (141,194 trips on 2026-01-15 in both — asserted), but ~3.8× slower.
- This shows that Parquet's advantage on selective filters is **not** the format alone but the combination *columnar layout + sorted-ish row order + statistics in the metadata*.

### Measurement setup and results

- Data: January 2026 yellow taxi trips, 3,724,889 rows; `data/yellow_tripdata_2026-01.parquet` (61.2 MiB) downloaded from the TLC CDN.
- Warm-up: one untimed warm-up run, then **7 timed runs** per query and format; reported value is the **median** (min/max in parentheses). The benchmark is intended to represent a warm-cache scenario after one untimed warm-up run; DuckDB limited to `memory_limit='3GB'`, `threads=2`.
- Every query ends in `fetchall()`, i.e. the result is fully produced and fetched to the client, not only planned.
- Q1: `SELECT * ... LIMIT 100,000`; Q2: `SELECT avg(fare_amount)`; Q3: `SELECT count(*)` where pickup is on 2026-01-15 (matches 141,194 trips).

| File | Size |
|---|---|
| trips.csv | 369.4 MiB |
| trips.json | 1588.8 MiB |
| trips.parquet | 73.5 MiB |
| trips_shuffled.parquet | 95.0 MiB |

| Format | Q1 full rows (ms) | Q2 avg(fare_amount) (ms) | Q3 one day (ms) |
|---|---|---|---|
| csv | 346.9 (322.7–354.4) | 740.1 (719.4–758.2) | 853.6 (845.6–869.4) |
| json | 491.8 (453.6–503.5) | 2834.9 (2829.0–2931.4) | 3224.7 (3206.3–3350.5) |
| parquet | 209.1 (205.2–217.0) | 12.2 (10.1–14.3) | 6.0 (5.5–6.2) |
| parquet (shuffled) | – | – | 22.9 (21.5–46.5) |

(Numbers regenerated by `uv run python src/benchmark_formats.py`; full report in `reports/benchmark_block1.md`.)

- Q1 is the fairest fight: all formats must produce the same 100k full rows. Parquet still wins (binary decoding vs. text parsing), but only ~1.7× vs. CSV — because **all columns are read**, Parquet's columnar advantage (reading only needed columns) does not apply; what remains is the cheaper binary decoding.
- Q2 shows **column pruning**: Parquet reads only the `fare_amount` column chunk (~61× faster than CSV, ~232× faster than JSON), while CSV/JSON are row-oriented text and must scan and parse every byte of every row. JSON pays extra for parsing per-row keys and a 1.5 GiB file.
- Q3 combines **column pruning** (only the timestamp column is read) with **row-group skipping** via min/max metadata in the footer: 6 ms instead of seconds. On the shuffled copy, where every row group's min/max spans almost the whole month, it degrades to 23 ms — still fast, because column pruning alone avoids parsing the text formats; confirming the cost is dominated by what is *read*, not what matches.
- JSON is ~4× the CSV size mainly because each row repeats all 19 column names; Parquet is ~5× smaller than CSV thanks to encoding (dictionary/RLE) plus compression on a **column-major** layout.
- Fairness checks built into the script: identical row counts across formats (assert), identical Q3 result original vs. shuffled (assert), same reader semantics (timestamps materialized, full `fetchall()` execution).

## Block 2 — Relational star schema + document model (D2)

Implemented in `src/build_star.py` + `sql/01_...sql` … `sql/06_...sql`, output: `warehouse.duckdb` (root schema) and `reports/pickup_zone_documents.json`. Idempotent: `CREATE OR REPLACE` everywhere, second run gives the same warehouse.

### ER diagram (as implemented)

```mermaid
erDiagram
    TRIPS }o--|| ZONES : "pickup PULocationID"
    TRIPS }o--|| ZONES : "dropoff DOLocationID"
    TRIPS }o--|| VENDOR : "VendorID"
    TRIPS }o--o| RATE_CODE : "RatecodeID"
    TRIPS }o--|| PAYMENT_TYPE : "payment_type"

    TRIPS {
        timestamp tpep_pickup_datetime
        timestamp tpep_dropoff_datetime
        int PULocationID FK
        int DOLocationID FK
        int VendorID FK
        int RatecodeID FK "NULL in 1088058 rows"
        int payment_type FK
        double trip_distance
        double fare_amount
        double tip_amount
        double total_amount
    }
    ZONES {
        int LocationID PK
        string Borough
        string Zone
        string service_zone
    }
    VENDOR {
        int vendor_id PK
        string vendor_name
    }
    RATE_CODE {
        int rate_code_id PK
        string rate_code_name
    }
    PAYMENT_TYPE {
        int payment_type_id PK
        string payment_type_name
    }
```

- **Grain of TRIPS:** one row per yellow taxi trip, 3,724,889 rows (Jan 2026), loaded 1:1 from `data/yellow_tripdata_2026-01.parquet` — ELT: no filtering, no casting, no dedup. All 19 source columns kept.
- Key structure matches D2 exactly; cardinalities are `}o--||` (every fact row resolves) except `RatecodeID`, which is genuinely **optional in the data**: 1,088,058 fact rows have `RatecodeID = NULL` (computed in the FK check below, matches D2's `}o--o|`).
- Zones is a classic small **dimension** (265 rows, TLC lookup), vendor/rate_code/payment_type are **code tables** from `seeds/` loaded as-is — normalization keeps `"Credit card"` out of 3.7 M fact rows.

### Data flow

```mermaid
flowchart LR
    pq[("data/yellow_tripdata_2026-01.parquet<br/>3724889 rows")]
    zc["TLC taxi_zone_lookup.csv<br/>downloaded to data/ if missing"]
    seeds["seeds/vendor.csv, rate_code.csv,<br/>payment_type.csv, trip_type.csv"]

    pq -->|"sql/05_fact_trips.sql"| trips["TRIPS (fact)"]
    zc -->|"sql/01_dim_zones.sql"| zones["ZONES"]
    seeds -->|"sql/02..04_dim_*.sql"| dims["VENDOR, RATE_CODE, PAYMENT_TYPE"]

    trips --> zones
    trips --> dims

    trips -->|"sql/06_zone_documents.sql<br/>GROUP BY PULocationID + nested lists"| docs["pickup_zone_documents<br/>262 JSON documents"]
    zones --> docs
    dims --> docs
    docs -->|"build_star.py: export_documents()"| out[("reports/pickup_zone_documents.json")]
```

- Relational model: **schema-on-write**, OLAP-style analytical queries over a column store (DuckDB) — the star layout (fact + dimensions) is the classic relational answer to "what happened per zone/payment type".
- Document model: one **self-contained JSON document per pickup zone** (262 docs — exactly the distinct `PULocationID` values in the facts; zones with zero pickups get no document). Nests `trips_per_payment_type` and `avg_fare_per_dropoff_borough` as JSON lists.
- The document view denormalizes: better for "give me everything about zone X" (one lookup, no joins), worse for cross-zone aggregates (all documents must be parsed; sums would double-count nothing because each fact row has exactly one pickup zone).
- `note`: `seeds/trip_type.csv` exists but is unused in Block 2 — it belongs to green taxis (Block 2b); it is not loaded here (no silent unused data).

### Sanity checks (all computed, all passing)

```mermaid
sequenceDiagram
    participant B as build_star.py
    participant W as warehouse.duckdb
    B->>W: sql/01..06 in numbered order
    B->>W: check_tables_not_empty()
    W-->>B: trips 3724889, zones 265, vendor 4, rate_code 7, payment_type 7, docs 262
    B->>W: check_fk_coverage(): LEFT JOIN ... IS NULL per FK
    W-->>B: zones 0, vendor 0, payment_type 0 unmatched; ratecode: 1088058 NULL facts
    B->>W: check_documents()
    W-->>B: 262 docs == 262 distinct PULocationIDs; doc trip counts sum to 3724889;
    W-->>B: total_trips / payment / borough aggregates == SQL re-computation (EXCEPT both ways)
    B->>B: assert on every mismatch -> hard failure before export
```

- Non-empty checks on all six tables (counts above).
- FK coverage per D2 mapping: `PULocationID`→zones **0 unmatched**, `DOLocationID`→zones **0 unmatched**, `VendorID`→vendor **0**, `payment_type`→payment_type **0**, `RatecodeID`→rate_code **1,088,058 unmatched = NULL rows** (fact-side NULLs, not missing dimension rows; dimension covers IDs 1–6 and 99).
- Document checks: document count == distinct pickup zones; `sum(total_trips)` over documents == fact row count; `trips_per_payment_type` and `avg_fare_per_dropoff_borough` unpacked back from JSON and compared with fresh SQL aggregates via symmetric difference — **0 differences**.
- Nothing is dropped, filtered or cast silently: the only intentional transform anywhere is joining IDs to names and `coalesce` for the 'unknown' borough bucket (0 rows affected: every DOLocationID resolves to a zone).

## Deviations from design

- **D1 (Block 1):** none. The Q3 day (2026-01-15) and Q1 row count (100,000) are the exact values fixed in `reports/lab1.md`.
- **D2 (Block 2):**
  - The ER diagram in D2 shows `TRIPS }o--o| VENDOR` and `}o--o| PAYMENT_TYPE` as optional; in the actual Jan-2026 data **every** fact row matches these dimensions (`}o--||` enforced by data, verified by the FK check). Only `RatecodeID` is truly optional. Diagram above shows the measured reality.
  - `TRIPS` keeps the TLC source column names (`tpep_pickup_datetime`, …) instead of the D2 renames (`pickup_datetime`, …) — renaming belongs to Block 2b/3's staging layer; here the fact is a 1:1 ELT landing. All D2 keys/columns exist with their D2 names where D2 uses the TLC names.
  - `avg_fare_per_dropoff_borough` uses a `LEFT JOIN` on dropoff zones with an `'unknown'` bucket so no trip can silently vanish from the documents; in Jan-2026 data the bucket is empty for all 262 zones (0 unmatched DOLocationIDs).
  - D2 asks for "one JSON document per pickup zone with nested aggregates"; additionally each document carries `total_trips` and `avg_fare_amount` at zone level — needed to verify that no fact row is lost in the denormalization (sum check above).
