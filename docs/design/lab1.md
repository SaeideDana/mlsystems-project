# Design — Lab 1 (provided by the instructors)

These diagrams are the **target design** for Lab 1. Use them to instruct your coding agent.
The agent documents what it *actually* built in `docs/architecture.md`; your job is to compare both and explain the differences.

From Lab 2 on, you write the design yourselves in a planning session before prompting (`docs/design/lab2.md`, ...).

---

## D1 — Block 1: File-format benchmark

Same data, three formats, three access patterns.

```mermaid
flowchart LR
    src[("yellow_tripdata_2026-01.parquet<br/>downloaded original")]
    src -->|export with DuckDB COPY| csv["trips.csv<br/>text, row-major"]
    src -->|export with DuckDB COPY| json["trips.json<br/>text, row-major, self-describing"]
    src -->|export with DuckDB COPY| pq["trips.parquet<br/>binary, column-major"]

    csv & json & pq --> q1["Q1: read full rows<br/>SELECT * ... LIMIT n"]
    csv & json & pq --> q2["Q2: one column aggregate<br/>SELECT avg(fare_amount)"]
    csv & json & pq --> q3["Q3: selective filter<br/>SELECT count(*) WHERE pickup on one day"]
    csv & json & pq --> sz["file size on disk"]

    q1 & q2 & q3 & sz --> res[["results table<br/>format x query: median time, size"]]
```

Questions the design leaves to you: How many rows? How many repetitions? Is the OS file cache warm or cold, and does it matter?
For Q3: is the Parquet file sorted by pickup time? Does Q3 change if you write a second Parquet copy with the rows shuffled?

---

## D2 — Block 2: Relational model (star schema)

One fact table (a trip) and small dimension tables (code tables from `seeds/`, zones from TLC).

```mermaid
erDiagram
    TRIPS }o--|| ZONES : "pickup PULocationID"
    TRIPS }o--|| ZONES : "dropoff DOLocationID"
    TRIPS }o--o| VENDOR : "VendorID"
    TRIPS }o--o| RATE_CODE : "RatecodeID"
    TRIPS }o--o| PAYMENT_TYPE : "payment_type"

    TRIPS {
        timestamp pickup_datetime
        timestamp dropoff_datetime
        int PULocationID FK
        int DOLocationID FK
        int VendorID FK
        int RatecodeID FK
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

Document-model counterpart: one JSON document **per pickup zone** containing zone info and nested aggregates
(e.g. trips per payment type, average fare per dropoff borough).

---

## D3 — Block 2b: Harmonizing yellow and green

Yellow and green taxis report the same concept with different schemas. Target: one `staging.trips` view.

```mermaid
flowchart LR
    subgraph yellow["raw.yellow_trips"]
        y1[tpep_pickup_datetime]
        y2[tpep_dropoff_datetime]
        y3[Airport_fee]
        y4["common columns<br/>VendorID, PULocationID, fare_amount, ..."]
    end
    subgraph green["raw.green_trips"]
        g1[lpep_pickup_datetime]
        g2[lpep_dropoff_datetime]
        g3["trip_type, ehail_fee"]
        g4["common columns<br/>VendorID, PULocationID, fare_amount, ..."]
    end
    subgraph stg["staging.trips"]
        s0["service_type = 'yellow' or 'green'"]
        s1[pickup_datetime]
        s2[dropoff_datetime]
        s3["airport_fee (NULL for green)"]
        s4["trip_type (NULL for yellow)"]
        s5[common columns]
    end
    y1 --> s1
    g1 --> s1
    y2 --> s2
    g2 --> s2
    y3 --> s3
    g3 --> s4
    y4 --> s5
    g4 --> s5
```

Decide and document: which columns are dropped (e.g. `ehail_fee`), how types are aligned, what happens with
columns that exist only in some months.

Careful: the two files also store their columns in a **different order** (e.g. `passenger_count`), and yellow spells
`Airport_fee` with a capital A. A positional `UNION` runs without error but mixes up columns. Check the result.

---

## D4 — Block 3: OLTP vs. OLAP benchmark

The same trips in a row store (SQLite) and a column store (DuckDB), two workload types.

```mermaid
sequenceDiagram
    participant B as benchmark script
    participant S as SQLite (row store)
    participant D as DuckDB (column store)

    Note over B,D: Load identical data (e.g. 1 month of yellow trips) into both
    rect rgb(240,240,240)
    Note over B,D: OLTP-like workload
    B->>S: 10,000 single-row INSERTs (one transaction each)
    B->>D: 10,000 single-row INSERTs (one transaction each)
    B->>S: 1,000 point lookups by trip id
    B->>D: 1,000 point lookups by trip id
    end
    rect rgb(240,240,240)
    Note over B,D: OLAP-like workload
    B->>S: GROUP BY PULocationID: count, avg(fare_amount)
    B->>D: GROUP BY PULocationID: count, avg(fare_amount)
    end
    B->>B: results table: engine x workload, median time
```

The TLC data has no trip id: add a surrogate key (e.g. `row_number()`) when loading.

Hypothesis to write down first: which engine wins which workload, and why (storage layout, not "tool X is faster").

---

## D5 — Block 4: The project pipeline (ELT)

This is the pipeline you keep for the rest of the semester.

```mermaid
flowchart LR
    subgraph sources["Sources (HTTPS)"]
        ys[yellow_tripdata_YYYY-MM.parquet]
        gs[green_tripdata_YYYY-MM.parquet]
        zs[taxi_zone_lookup.csv]
    end
    seeds["seeds/*.csv<br/>vendor, rate_code, payment_type, trip_type"]

    subgraph landing["data/raw/ (files, unchanged)"]
        yf[yellow files]
        gf[green files]
        zf[zones file]
    end

    subgraph wh["warehouse.duckdb"]
        subgraph raw["schema raw — tables, 1:1 copy"]
            ry[raw.yellow_trips]
            rg[raw.green_trips]
            rz[raw.zones]
            rs[raw.vendor, raw.rate_code, ...]
        end
        subgraph staging["schema staging — views"]
            sy[staging.yellow]
            sg[staging.green]
            st[staging.trips]
        end
        subgraph clean["schema clean — tables"]
            ct[clean.trips]
            dq[clean.dq_report]
        end
    end

    ys -->|Extract| yf
    gs -->|Extract| gf
    zs -->|Extract| zf
    yf -->|Load| ry
    gf -->|Load| rg
    zf -->|Load| rz
    seeds -->|Load| rs
    ry -->|Transform: rename, cast| sy
    rg -->|Transform: rename, cast| sg
    sy --> st
    sg --> st
    st -->|Transform: join dims, flag quality issues| ct
    rz --> ct
    rs --> ct
    st -->|count rule violations| dq
```

Requirements:
- `uv run python src/ingest.py --months 2026-01 2026-02` rebuilds everything from scratch (idempotent).
- `raw` is never modified after loading.
- Lab 1 only **counts** quality problems in `clean.dq_report` (negative fares, zero distance, dropoff before pickup,
  pickup outside the requested month, unknown zone). Deciding what to do with them is Lab 2.

---

## D6 — Block 4: The same thing as ETL (for comparison)

A pandas-only pipeline that transforms *before* loading. Build it for **one month of green trips only**.

```mermaid
flowchart LR
    gs[green_tripdata_2026-01.parquet] -->|Extract: pandas.read_parquet| df[DataFrame in RAM]
    df -->|"Transform: rename, drop rows with passenger_count = 0, join zones"| dfc[clean DataFrame]
    dfc -->|Load| ct[etl.trips in warehouse.duckdb]
    df -.->|discarded| x((raw data lost))
```

Then apply this **rule change** to both pipelines and compare the effort:
> "From now on, trips with `passenger_count = 0` are kept (previously dropped)."
