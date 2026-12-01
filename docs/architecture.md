# Architecture (maintained by the coding agent)

> Generated from the **actual code** by the coding agent, as required by `AGENTS.md`.
> Compare it with `docs/design/labN.md` and note deviations in `reports/labN.md`.

## Block 1 — File-format benchmark (D1)

Implemented in `src/D1_B1_benchmark_formats.py`. No warehouse build yet; the benchmark works directly on files in `data/`.

### Datenfluss

```mermaid
flowchart LR
    source["data/yellow_tripdata_2026-01.parquet"]

    csv["data/trips.csv"]
    json["data/trips.json"]
    parquet["data/trips.parquet"]
    shuffled["data/trips_shuffled.parquet"]

    benchmark["Q1-Q3 Benchmark
    Q1: SELECT * LIMIT 100000
    Q2: AVG(fare_amount)
    Q3: Filter auf einen Pickup-Tag"]

    shuffled_q3["Q3 auf shuffled Parquet"]

    size["Dateigrößen"]

    report["reports/D1_B1_benchmark_block1.md"]

    source -->|"export_formats() CSV"| csv
    source -->|"export_formats() JSON"| json
    source -->|"export_formats() Parquet"| parquet
    source -->|"make_shuffled_copy()"| shuffled

    csv -->|"timed_median()"| benchmark
    json -->|"timed_median()"| benchmark
    parquet -->|"timed_median()"| benchmark

    shuffled -->|"timed_median() Q3"| shuffled_q3

    csv -->|"file size"| size
    json -->|"file size"| size
    parquet -->|"file size"| size
    shuffled -->|"file size"| size

    benchmark -->|"src/D1_B1_benchmark_formats.py"| report
    shuffled_q3 -->|"src/D1_B1_benchmark_formats.py"| report
    size -->|"src/D1_B1_benchmark_formats.py"| report
```

- `src/D1_B1_benchmark_formats.py` exportiert dieselben logischen Daten als CSV, JSON und Parquet.
- Q1, Q2 und Q3 werden auf CSV, JSON und Parquet mit derselben Benchmark-Logik ausgeführt.
- `trips_shuffled.parquet` wird zusätzlich nur mit Q3 getestet, um den Einfluss der Datenordnung auf Row-Group-Pruning zu untersuchen.
- Vor den gemessenen Läufen gibt es einen nicht gemessenen Warm-up; berichtet werden Median sowie Minimum und Maximum.
- Block 1 arbeitet direkt auf Dateien in `data/` und verwendet noch nicht die spätere `raw`-`staging`-`clean`-Pipeline.


### Benchmark-Setup

- 1 nicht gemessener Warm-up-Lauf, danach 7 gemessene Läufe.
- Berichtet werden Median, Minimum und Maximum.
- DuckDB: `memory_limit='3GB'`, `threads=2`.
- Q1: `SELECT * LIMIT 100000`
- Q2: `AVG(fare_amount)`
- Q3: Fahrten am 2026-01-15.
- Q3 liefert 141.194 Fahrten.
- `fetchall()` stellt sicher, dass das Ergebnis vollständig erzeugt und abgeholt wird.

| Format | Q1 ms | Q2 ms | Q3 ms |
|---|---:|---:|---:|
| CSV | 346.9 | 740.1 | 853.6 |
| JSON | 491.8 | 2834.9 | 3224.7 |
| Parquet | 209.1 | 12.2 | 6.0 |
| Parquet shuffled | – | – | 22.9 |

Beim Shuffling bleiben alle 3.724.889 Zeilen erhalten. Die Zeitordnung wird jedoch zerstört, sodass die Min/Max-Statistiken der Parquet-Row-Groups Q3 nicht mehr effektiv beschleunigen können.

---

## Block 2 — Star Schema und Document Model

Implementiert mit:

- `src/D1_B2_build_star.py`
- `sql/01_dim_zones.sql` bis `sql/06_zone_documents.sql`
- `sql/07_payment_type_counts.sql`
- `src/D1_B2_Q3_compare_sql_pandas.py`

### ER-Diagramm

```mermaid
erDiagram
    TRIPS }o--|| ZONES : "pickup"
    TRIPS }o--|| ZONES : "dropoff"
    TRIPS }o--o| VENDOR : "vendor"
    TRIPS }o--o| RATE_CODE : "rate code"
    TRIPS }o--o| PAYMENT_TYPE : "payment type"

    TRIPS {
        timestamp tpep_pickup_datetime
        timestamp tpep_dropoff_datetime
        int PULocationID FK
        int DOLocationID FK
        int VendorID FK
        int RatecodeID FK
        int payment_type FK
        double fare_amount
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

- Grain von `TRIPS`: eine Zeile pro Taxifahrt.
- Die Dimensionstabellen vermeiden redundante Texte wie `"Credit card"` in Millionen von Fact-Zeilen.
- Das relationale Modell ist für flexible OLAP-Abfragen mit Joins und Aggregationen geeignet.
- `RatecodeID` ist bei 1.088.058 Fahrten `NULL`.
- Die Beziehungen werden durch Sanity Checks geprüft; es gibt keine deklarierte Foreign-Key-Constraint in DuckDB.

### Datenfluss

```mermaid
flowchart LR
    trips_src["Yellow Taxi Parquet"]
    zones_src["taxi_zone_lookup.csv"]
    seeds["vendor, rate_code, payment_type seeds"]

    trips["TRIPS"]
    dims["ZONES, VENDOR, RATE_CODE, PAYMENT_TYPE"]
    docs["pickup_zone_documents"]
    json["reports/pickup_zone_documents.json"]

    trips_src -->|"sql/05_fact_trips.sql"| trips
    zones_src -->|"sql/01_dim_zones.sql"| dims
    seeds -->|"sql/02_dim_vendor.sql bis sql/04_dim_payment_type.sql"| dims

    trips -->|"sql/06_zone_documents.sql"| docs
    dims -->|"sql/06_zone_documents.sql"| docs
    docs -->|"src/D1_B2_build_star.py: export_documents()"| json
```

- Das aktuelle Block-2-Modell liest die Quelldateien direkt in die Tabellen ein.
- Ein vollständiger `raw -> staging -> clean`-ELT-Pfad ist hier noch nicht implementiert.
- Das Document Model enthält ein JSON-Dokument pro verwendeter Pickup-Zone.
- Es gibt 262 Dokumente für 262 tatsächlich verwendete Pickup-Zonen.
- Die JSON-Dokumente enthalten unter anderem Fahrten pro Zahlungsart und durchschnittliche Fare pro Dropoff-Borough.

### Validierung

| Objekt | Zeilen |
|---|---:|
| `trips` | 3.724.889 |
| `zones` | 265 |
| `vendor` | 4 |
| `rate_code` | 7 |
| `payment_type` | 7 |
| `pickup_zone_documents` | 262 |

Die JSON-Aggregate wurden gegen neu berechnete relationale Aggregate geprüft und stimmen überein.

### SQL vs. pandas

```mermaid
flowchart LR
    trips["TRIPS und PAYMENT_TYPE"]
    sql["SQL Aggregation"]
    pd["pandas Aggregation"]
    result["Gleiche Ergebnisse"]

    trips -->|"sql/07_payment_type_counts.sql"| sql
    trips -->|"src/D1_B2_Q3_compare_sql_pandas.py: run_pandas()"| pd
    sql -->|"Vergleich"| result
    pd -->|"Vergleich"| result
```

- SQL ist deklarativ: wir beschreiben das gewünschte Ergebnis, DuckDB entscheidet über die Ausführung.
- pandas ist stärker imperativ: Count, Join und Sortierung werden explizit programmiert.
- Beide Varianten liefern dieselben Ergebnisse für alle 3.724.889 Fahrten.
- Es werden nur die für pandas benötigten Spalten geladen.

## Abweichungen vom Design

### D1

Keine wesentliche funktionale Abweichung. `LIMIT 100000`, der Tag `2026-01-15` sowie 1 Warm-up + 7 Messungen sind konkrete Benchmark-Entscheidungen.

### D2

- Die aktuelle Implementierung verwendet noch nicht den vorgesehenen `raw -> staging -> clean`-ELT-Pfad, sondern liest die Quelldateien direkt in die Block-2-Tabellen.
- D2 verwendet die Namen `pickup_datetime` und `dropoff_datetime`; aktuell bleiben die TLC-Namen `tpep_pickup_datetime` und `tpep_dropoff_datetime` erhalten.
- Zusätzlich enthält jedes JSON-Dokument `total_trips` und `avg_fare_amount`, um die Konsistenz mit dem relationalen Modell prüfen zu können.

## Block 2b — Harmonizing yellow and green taxis (D3)

Implemented with:

- `src/D1_B2b_union_check.py`
- `src/D1_B2b_ingest.py`
- `sql/08_staging_trips.sql`
- `src/D1_B2b_build_staging.py`

### Naive union check

```mermaid
flowchart LR
    y["Yellow Parquet"]
    g["Green Parquet"]
    u["union_by_name=true"]

    y -->|"src/D1_B2b_union_check.py"| u
    g -->|"src/D1_B2b_union_check.py"| u
```

- Yellow contains 3,724,889 rows and green contains 40,272 rows.
- `union_by_name=true` preserves all 3,765,161 rows.
- The naive union keeps `tpep_*` and `lpep_*` timestamps as separate columns instead of harmonizing them.
- Yellow-only and green-only columns therefore produce structural `NULL` values.
- This step is batch-oriented and only inspects the source schemas; it does not modify the source Parquet files.

### Schema differences and mappings

| Yellow | Green | `staging.trips` |
|---|---|---|
| `tpep_pickup_datetime` | `lpep_pickup_datetime` | `pickup_datetime` |
| `tpep_dropoff_datetime` | `lpep_dropoff_datetime` | `dropoff_datetime` |
| `Airport_fee` | not present | `airport_fee`, green = `NULL` |
| not present | `trip_type` | `trip_type`, yellow = `NULL` |
| not present | `ehail_fee` | `ehail_fee`, yellow = `NULL` |
| yellow source | green source | `service_type = yellow/green` |

Common columns such as `VendorID`, `PULocationID`, `DOLocationID`, `fare_amount`, `payment_type`, and `trip_distance` are kept directly.

No trip rows are filtered or deduplicated.

### ELT data flow

```mermaid
flowchart LR
    ysrc["Yellow Parquet"]
    gsrc["Green Parquet"]

    yraw["raw.yellow_trips"]
    graw["raw.green_trips"]

    staging["staging.trips"]

    ysrc -->|"src/ingest.py: load_raw()"| yraw
    gsrc -->|"src/ingest.py: load_raw()"| graw

    yraw -->|"sql/08_staging_trips.sql: map tpep timestamps and yellow-only columns"| staging
    graw -->|"sql/08_staging_trips.sql: map lpep timestamps and green-only columns"| staging
```

- The pipeline follows ELT: source data is first loaded unchanged into the `raw` schema and harmonized afterwards in SQL.
- `raw.yellow_trips` and `raw.green_trips` preserve the source schemas.
- `staging.trips` provides one common relational schema for both taxi services.
- `UNION ALL` with explicit column order is used instead of a positional union.
- The pipeline is batch-based, not streaming.

### Mapping details

```mermaid
flowchart LR
    yt["yellow.tpep_pickup_datetime"]
    gt["green.lpep_pickup_datetime"]
    pickup["staging.trips.pickup_datetime"]

    yd["yellow.tpep_dropoff_datetime"]
    gd["green.lpep_dropoff_datetime"]
    dropoff["staging.trips.dropoff_datetime"]

    yt -->|"rename"| pickup
    gt -->|"rename"| pickup

    yd -->|"rename"| dropoff
    gd -->|"rename"| dropoff
```

- Yellow `tpep_pickup_datetime` and green `lpep_pickup_datetime` are mapped to `pickup_datetime`.
- Yellow `tpep_dropoff_datetime` and green `lpep_dropoff_datetime` are mapped to `dropoff_datetime`.
- `Airport_fee` is preserved as `airport_fee`; green rows receive `NULL`.
- `trip_type` and `ehail_fee` are preserved; yellow rows receive `NULL`.
- `service_type` is added so yellow and green rows remain distinguishable.

### Row-count validation

| Dataset | Rows |
|---|---:|
| Yellow | 3,724,889 |
| Green | 40,272 |
| Combined | 3,765,161 |

The expected combined row count is:

`3,724,889 + 40,272 = 3,765,161`

No trip rows are dropped during harmonization.

### Schema-on-read vs. schema-on-write

- `staging.trips` is a SQL view. Its harmonization logic is applied when the view is queried, so in this exercise it behaves as schema-on-read.
- The Parquet source files contain their column names and data types in file metadata. Their schema is established when the files are written, so they are schema-on-write.
- The raw tables preserve the different source schemas, while the staging view exposes a common analytical schema.

## Deviations from design — D3

No major functional deviation from D3.

The implementation additionally keeps the green-only `ehail_fee` column explicitly instead of silently dropping it.

No source rows are filtered, deduplicated, or silently removed.

## Block 3 — OLTP vs. OLAP (D4)

Implementiert mit:

- `src/D1_B3_oltp_olap_benchmark.py`
- `sql/09_block3_benchmark_trips.sql`
- `sql/10_block3_olap.sql`

### Datenfluss

```mermaid
flowchart LR
    src["Yellow Taxi Parquet"]
    duck["DuckDB block3_benchmark_trips"]
    sqlite["SQLite block3_benchmark_trips"]
    oltp["OLTP Benchmarks"]
    olap["OLAP GROUP BY"]
    result["Benchmark-Ergebnisse"]

    src -->|"sql/09_block3_benchmark_trips.sql"| duck
    duck -->|"src/D1_B3_oltp_olap_benchmark.py: prepare_sqlite()"| sqlite

    duck -->|"10k Inserts und 1k Point Lookups"| oltp
    sqlite -->|"10k Inserts und 1k Point Lookups"| oltp

    duck -->|"sql/10_block3_olap.sql"| olap
    sqlite -->|"sql/10_block3_olap.sql"| olap

    oltp -->|"Timing"| result
    olap -->|"Timing"| result
```

- Beide Datenbanken enthalten dieselben 3.724.889 Fahrten.
- SQLite ist zeilenorientiert und für einzelne Datensatz-Zugriffe typisch für OLTP geeignet.
- DuckDB ist spaltenorientiert und für analytische Scans und Aggregationen typisch für OLAP geeignet.
- Die Verarbeitung ist batch-orientiert; es gibt keinen Streaming-Workload.
- Für Point Lookups wird ein künstlicher `trip_id` mit `row_number()` als Surrogate Key verwendet.

### Benchmark-Ablauf

```mermaid
sequenceDiagram
    participant B as Benchmark Script
    participant D as DuckDB
    participant S as SQLite

    B->>D: Benchmark-Tabelle erstellen
    B->>S: Gleiche Daten kopieren
    B->>D: 10000 Single-Row Inserts
    B->>S: 10000 Single-Row Inserts
    B->>D: 1000 Point Lookups
    B->>S: 1000 Point Lookups
    B->>D: GROUP BY
    B->>S: GROUP BY
```

- Inserts: 10.000 einzelne Inserts, jeweils mit eigener Transaktion.
- Point Lookups: 1.000 reproduzierbare IDs mit Seed 42.
- Point Lookups und OLAP erhalten vor der Messung einen nicht gemessenen Warm-up.
- Jede Messung wird dreimal ausgeführt; berichtet werden Median, Minimum und Maximum.
- Der `GROUP BY` läuft über alle 3.724.889 Zeilen.

### Ergebnisse

| Engine | 10k Inserts | 1k Point Lookups | GROUP BY |
|---|---:|---:|---:|
| SQLite | 35.904,7 ms | 28,4 ms | 2.143,7 ms |
| DuckDB | 8.512,2 ms | 328,4 ms | 19,4 ms |

- SQLite war bei Point Lookups deutlich schneller.
- DuckDB war beim analytischen `GROUP BY` deutlich schneller.
- Beim Insert-Test war DuckDB in diesem Benchmark ebenfalls schneller; die Kosten einzelner Transaktionen und Commits beeinflussen dieses Ergebnis stark.
- Für die Vorbereitung von ML-Trainingsdaten entspricht der Workload hauptsächlich OLAP.
- Eine Taxi-Buchungsanwendung hat dagegen eher einen OLTP-Workload mit kleinen, latenzkritischen Lese- und Schreiboperationen.

### Abweichungen vom Design

Keine wesentliche funktionale Abweichung von D4.

Das Insert-Ergebnis widerspricht jedoch der ursprünglichen Hypothese: SQLite war bei den 10.000 Einzeltransaktionen nicht schneller als DuckDB. Dies ist ein Messergebnis und keine Änderung des Benchmark-Designs.

## Block 4 — ETL vs. ELT (D5, D6)

### D5 — ELT-Projektpipeline

```mermaid
flowchart LR
    ys["Yellow Taxi Parquet HTTPS"]
    gs["Green Taxi Parquet HTTPS"]
    zs["Taxi Zone CSV HTTPS"]
    seeds["seeds/*.csv"]

    landing["data/raw/"]

    ry["raw.yellow_trips"]
    rg["raw.green_trips"]
    rz["raw.zones"]
    rc["raw code tables"]

    sy["staging.yellow"]
    sg["staging.green"]
    st["staging.trips"]

    ct["clean.trips"]
    dq["clean.dq_report"]

    ys -->|"src/ingest.py: download_if_missing()"| landing
    gs -->|"src/ingest.py: download_if_missing()"| landing
    zs -->|"src/ingest.py: download_if_missing()"| landing

    landing -->|"src/ingest.py: load_raw_parquet()"| ry
    landing -->|"src/ingest.py: load_raw_parquet()"| rg
    landing -->|"src/ingest.py: load_raw_csv()"| rz
    seeds -->|"src/ingest.py: load_seed_tables()"| rc

    ry -->|"sql/11_staging_yellow.sql"| sy
    rg -->|"sql/12_staging_green.sql"| sg

    sy -->|"sql/13_staging_trips.sql"| st
    sg -->|"sql/13_staging_trips.sql"| st

    st -->|"sql/14_clean_trips.sql"| ct
    rz -->|"sql/14_clean_trips.sql"| ct
    rc -->|"sql/14_clean_trips.sql"| ct

    st -->|"sql/15_clean_dq_report.sql"| dq
```

- Die Pipeline folgt dem ELT-Prinzip: Daten werden zuerst unverändert geladen und danach im Warehouse transformiert.
- Die Parquet-Quelldaten sind binäre, spaltenorientierte Dateien; DuckDB dient als analytisches OLAP-System.
- Das Schema `raw` enthält 1:1-Kopien der Quelldaten. Die Daten bleiben zusätzlich unverändert unter `data/raw/` erhalten.
- `staging` besteht aus Views und harmonisiert Yellow- und Green-Taxi-Daten durch Umbenennung und gemeinsame Spalten.
- `clean.trips` ist eine materialisierte Tabelle; in Lab 1 werden keine Fahrten aufgrund von Qualitätsproblemen entfernt.

### Tabellen und Beziehungen

```mermaid
erDiagram
    RAW_YELLOW_TRIPS {
        TIMESTAMP tpep_pickup_datetime
        TIMESTAMP tpep_dropoff_datetime
        INTEGER VendorID
        INTEGER PULocationID
        INTEGER DOLocationID
        BIGINT payment_type
        DOUBLE fare_amount
    }

    RAW_GREEN_TRIPS {
        TIMESTAMP lpep_pickup_datetime
        TIMESTAMP lpep_dropoff_datetime
        INTEGER VendorID
        INTEGER PULocationID
        INTEGER DOLocationID
        BIGINT payment_type
        DOUBLE fare_amount
    }

    STAGING_TRIPS {
        VARCHAR service_type
        TIMESTAMP pickup_datetime
        TIMESTAMP dropoff_datetime
        INTEGER vendor_id
        INTEGER pickup_location_id
        INTEGER dropoff_location_id
        BIGINT payment_type
        DOUBLE trip_distance
        DOUBLE fare_amount
    }

    RAW_ZONES {
        BIGINT LocationID
        VARCHAR Borough
        VARCHAR Zone
        VARCHAR service_zone
    }

    RAW_VENDOR {
        BIGINT vendor_id
        VARCHAR vendor_name
    }

    RAW_RATE_CODE {
        BIGINT rate_code_id
        VARCHAR rate_code_name
    }

    RAW_PAYMENT_TYPE {
        BIGINT payment_type_id
        VARCHAR payment_type_name
    }

    CLEAN_TRIPS {
        VARCHAR service_type
        TIMESTAMP pickup_datetime
        TIMESTAMP dropoff_datetime
        INTEGER pickup_location_id
        INTEGER dropoff_location_id
        DOUBLE trip_distance
        DOUBLE fare_amount
        BOOLEAN has_negative_fare
        BOOLEAN has_zero_distance
        BOOLEAN has_unknown_zone
    }

    CLEAN_DQ_REPORT {
        VARCHAR rule
        BIGINT affected_rows
    }

    RAW_YELLOW_TRIPS ||--o{ STAGING_TRIPS : harmonisiert
    RAW_GREEN_TRIPS ||--o{ STAGING_TRIPS : harmonisiert
    RAW_ZONES ||--o{ CLEAN_TRIPS : pickup_zone
    RAW_ZONES ||--o{ CLEAN_TRIPS : dropoff_zone
    RAW_VENDOR ||--o{ CLEAN_TRIPS : vendor
    RAW_RATE_CODE ||--o{ CLEAN_TRIPS : rate_code
    RAW_PAYMENT_TYPE ||--o{ CLEAN_TRIPS : payment_type
    STAGING_TRIPS ||--|| CLEAN_TRIPS : transformiert
```

- Die Grain von `staging.trips` und `clean.trips` ist eine Taxifahrt pro Zeile.
- Die Code- und Zonentabellen sind normalisierte relationale Dimensionen und werden mit `LEFT JOIN` ergänzt.
- Die Beziehungen werden im Pipeline-Code verwendet; sie werden nicht als physische Foreign-Key-Constraints erzwungen.
- `clean.dq_report` enthält aggregierte Qualitätszählungen und hat daher eine andere Grain: eine Zeile pro Qualitätsregel.
- `clean.trips` behält alle 7.202.400 Fahrten aus `staging.trips`.

### Ausführungsreihenfolge

```mermaid
sequenceDiagram
    participant U as Benutzer
    participant I as src/ingest.py
    participant W as DuckDB
    participant S as SQL-Dateien

    U->>I: uv run python src/ingest.py
    I->>I: extract_sources()
    I->>W: load_raw()
    I->>W: set_requested_months()
    I->>S: run_transformations()
    S->>W: staging Views erzeugen
    S->>W: clean.trips erzeugen
    S->>W: clean.dq_report erzeugen
    I->>W: Row-Count-Sanity-Checks
```

- Die Pipeline läuft batch-orientiert für maximal zwei angeforderte Monate.
- Standardmäßig werden `2026-01` und `2026-02` verarbeitet.
- `CREATE OR REPLACE` macht die Pipeline idempotent; ein zweiter Lauf erzeugte dieselben Zeilenzahlen.
- DuckDB wird mit `memory_limit='3GB'` und `threads=2` betrieben.
- Die temporäre Tabelle `requested_months` wird nur während eines Pipeline-Laufs für die Qualitätsprüfung verwendet.

### Zeilenzahlen und Datenqualität

| Objekt | Zeilen |
|---|---:|
| `raw.yellow_trips` | 7.124.755 |
| `raw.green_trips` | 77.645 |
| `staging.trips` | 7.202.400 |
| `clean.trips` | 7.202.400 |

| Regel | Betroffene Zeilen |
|---|---:|
| `negative_fare` | 66.409 |
| `zero_distance` | 251.666 |
| `dropoff_before_pickup` | 4 |
| `pickup_outside_requested_month` | 17 |
| `unknown_zone` | 0 |

Es wurden in D5 keine Zeilen gefiltert, dedupliziert oder aufgrund von Qualitätsproblemen entfernt. `clean.dq_report` zählt nur Regelverletzungen. Eine Fahrt kann mehrere Regeln gleichzeitig verletzen.

---

### D6 — pandas ETL-Variante

```mermaid
flowchart LR
    source["green_tripdata_2026-01.parquet"]
    df["pandas DataFrame"]
    transformed["transformierte DataFrame"]
    etl["etl.trips"]

    source -->|"src/D1_B4_etl_variant.py: extract_green()"| df
    df -->|"src/D1_B4_etl_variant.py: transform()"| transformed
    transformed -->|"src/D1_B4_etl_variant.py: load()"| etl
```

- D6 verarbeitet nur Green Taxi Januar 2026 mit 40.272 Quelldatensätzen.
- Die Transformation erfolgt vor dem Laden in DuckDB und entspricht damit ETL.
- Pandas liest nur die benötigten Spalten, damit nicht unnötig viele Daten in den Arbeitsspeicher geladen werden.
- Die ursprüngliche DataFrame wird nicht als Raw-Tabelle im Warehouse gespeichert.
- Nach der Regeländerung enthält `etl.trips` alle 40.272 Quelldatensätze.

### Regeländerung in D6

Vor der Regeländerung entfernte `transform()` alle Fahrten mit
`passenger_count = 0`.

- Quelldatensätze: 40.272
- `passenger_count = 0`: 562
- Vor der Änderung in `etl.trips`: 39.710
- Nach der Änderung in `etl.trips`: 40.272

Für die neue Regel wurde der pandas-Filter aus
`src/D1_B4_etl_variant.py` entfernt und die ETL-Pipeline erneut von der
Parquet-Quelldatei ausgeführt.

In D5 war keine entsprechende Filteränderung notwendig, weil die ELT-Pipeline
in Lab 1 Qualitätsprobleme nur markiert bzw. zählt und keine Fahrten entfernt.

### Abweichungen von D5 und D6

- D5 verwendet zusätzlich eine temporäre Tabelle `requested_months`, damit die angeforderten Monate nicht fest im SQL-Code hinterlegt sind.
- Die D6-Implementierung liest nur die tatsächlich benötigten Spalten in pandas, entsprechend den Speicherregeln des Projekts.
- Es gibt keine Zeilenverluste in der D5-Pipeline: `staging.trips` und `clean.trips` enthalten jeweils 7.202.400 Fahrten.
- Die 562 in der ursprünglichen D6-Regel entfernten Fahrten werden nach der Regeländerung wieder vollständig geladen.
---

## Lab 3 — Regeln: flag, don't delete (Step 2)

Implementiert mit:

- `sql/20_clean_exclusion_reasons.sql` (neu)
- `sql/21_clean_trips.sql` (früher `sql/14_clean_trips.sql`, um `duration_min` und `exclusion_reason` erweitert)
- `sql/22_clean_trips_model.sql` (neu)
- `src/D5_ingest.py: run_transformations()` und `print_exclusion_summary()`

### Datenfluss

```mermaid
flowchart LR
    stg["staging.trips"]
    rm["requested_months (TEMP, aus --months)"]
    lookups["raw.vendor, raw.rate_code, raw.payment_type, raw.trip_type, raw.zones"]
    er["clean.exclusion_reasons"]
    ct["clean.trips"]
    ctm["clean.trips_model (View)"]
    dq["clean.dq_report"]

    rm -->|"src/D5_ingest.py: set_requested_months()"| ct
    stg -->|"sql/21_clean_trips.sql: 6 Regeln, first match wins"| ct
    lookups -->|"sql/21_clean_trips.sql: LEFT JOIN"| ct
    er -.->|"Reihenfolge und Typ je Reason"| ct
    ct -->|"sql/22_clean_trips_model.sql: exclusion_reason IS NULL"| ctm
    stg -->|"sql/15_clean_dq_report.sql"| dq
```

- **Flag, don't delete:** `clean.trips` behält jede Zeile von `staging.trips` (7,202,400 = 7,202,400). Eine Regel schreibt
  nur einen `exclusion_reason`; gefiltert wird erst in der View `clean.trips_model`.
- **Label quality vs. Scope:** `clean.exclusion_reasons` speichert pro Reason den Typ (`label_quality` oder `scope`), die
  Reihenfolge und die Zeile der Decision table (Datenherkunft der Regel, *data lineage*).
- **First match wins:** Die Reihenfolge im `CASE` ist die Reihenfolge der Decision table; jede Fahrt hat höchstens einen Reason,
  die Zahlen je Reason ergeben zusammen die Zahl der markierten Fahrten.
- **ELT, Batch:** Die Regeln laufen als SQL im Warehouse (OLAP, column-major) nach dem Laden, nicht beim Laden.
- Die Regeln liegen in Step 2 noch im Schema `clean` von `warehouse.duckdb`; die Versionierung mit DuckLake folgt in Step 3.

### Tabellen

```mermaid
erDiagram
    STAGING_TRIPS ||--|| CLEAN_TRIPS : "1 zu 1, keine Zeile fehlt"
    CLEAN_EXCLUSION_REASONS ||--o{ CLEAN_TRIPS : "exclusion_reason"
    CLEAN_TRIPS ||--o| CLEAN_TRIPS_MODEL : "nur ohne Reason"

    CLEAN_EXCLUSION_REASONS {
        INTEGER rule_order
        VARCHAR exclusion_reason PK
        VARCHAR reason_type
        INTEGER decision_table_row
        VARCHAR description
    }

    CLEAN_TRIPS {
        VARCHAR service_type
        TIMESTAMP pickup_datetime
        TIMESTAMP dropoff_datetime
        INTEGER vendor_id
        INTEGER pickup_location_id
        INTEGER dropoff_location_id
        DOUBLE trip_distance
        BIGINT rate_code_id
        BIGINT payment_type
        DOUBLE duration_min
        VARCHAR pickup_borough
        VARCHAR exclusion_reason
    }

    CLEAN_TRIPS_MODEL {
        DOUBLE duration_min
        VARCHAR exclusion_reason "immer NULL"
    }
```

- Grain von `clean.trips` und `clean.trips_model`: eine Taxifahrt pro Zeile; `clean.exclusion_reasons`: eine Regel pro Zeile.
- `duration_min` ist das Label (Dropoff − Pickup in Minuten); es wird einmal in `sql/21_clean_trips.sql` berechnet.
- `clean.trips_model` ist eine View und speichert keine Daten doppelt (schema-on-read über `clean.trips`).

### Regeln und markierte Fahrten (Lauf mit `--months 2026-01 2026-02`)

| Reihenfolge | `exclusion_reason` | Typ | Bedingung | Markierte Fahrten |
|---:|---|---|---|---:|
| 1 | `pickup_outside_months` | scope | Pickup-Monat nicht in `requested_months` | 17 |
| 2 | `vendor_helix` | label_quality | `vendor_id = 7` | 84,946 |
| 3 | `under_1_minute` | label_quality | `duration_min < 1` | 74,810 |
| 4 | `over_180_minutes` | label_quality | `duration_min > 180` | 3,554 |
| 5 | `over_80_mph` | label_quality | `trip_distance / (duration_min / 60) > 80` | 992 |
| 6 | `negotiated_fare` | scope | `rate_code_id = 5` | 30,878 |
| | **markiert gesamt** | | | **195,197** |
| | **`clean.trips_model`** | | `exclusion_reason IS NULL` | **7,007,203** |

Keine Zeile wird gelöscht, dedupliziert oder gecastet; `clean.trips_model` lässt genau die 195,197 markierten Fahrten weg.

## Lab 3 — Versionierung mit DuckLake (Step 3)

Implementiert mit `src/D5_ingest.py: attach_lake()`, `write_clean_layer_to_lake()`, `print_snapshots()`;
`sql/20` bis `sql/22` schreiben nach `lake.clean`. Die Lake liegt in `data/lake/` (git-ignoriert).

### Datenfluss

```mermaid
flowchart LR
    subgraph WH["warehouse.duckdb (ohne Historie)"]
        raw["raw.*"]
        stg["staging.trips"]
        dq["clean.dq_report"]
    end
    subgraph LAKE["DuckLake: data/lake/catalog.ducklake und data/lake/files/"]
        er["lake.clean.exclusion_reasons"]
        ct["lake.clean.trips"]
        ctm["lake.clean.trips_model (View)"]
        snap["lake.snapshots(): ID, Zeit, Autor, Commit-Message"]
    end
    raw -->|"sql/11 bis 13"| stg
    stg -->|"sql/15_clean_dq_report.sql"| dq
    stg -->|"write_clean_layer_to_lake(): sql/20, 21, 22 in einer Transaktion"| ct
    er -.->|"Reihenfolge und Typ"| ct
    ct -->|"sql/22_clean_trips_model.sql"| ctm
    ct -->|"jeder Lauf = ein Snapshot"| snap
```

- **Versioning:** Jeder Lauf von `src/D5_ingest.py` baut `lake.clean.*` mit `CREATE OR REPLACE` neu, in **einer** Transaktion
  mit `lake.set_commit_message(author, message)`; das ergibt genau einen Snapshot. Ältere Versionen bleiben mit
  `AT (VERSION => <id>)` lesbar.
- **Data lineage:** `--commit-message` ist Pflicht, der Autor ist `git config user.name`. Ein Run kann sich später auf eine
  Snapshot-ID beziehen und genau diese Daten wieder lesen (R5).
- `raw`, `staging` und `clean.dq_report` bleiben in `warehouse.duckdb` und werden bei jedem Lauf überschrieben; sie lassen sich
  aus `data/raw/` neu erzeugen. Die Lake-Historie dagegen nicht: Snapshots und Dateien unter `data/lake/` werden nie gelöscht.
- Speicherformat in der Lake: Parquet-Dateien (binär, column-major) unter `data/lake/files/`, Metadaten im Katalog
  `catalog.ducklake`.
- Die Pfade sind relativ zum Projektordner (`main()` wechselt dorthin), wie der `ATTACH`-Befehl in `AGENTS.md`.

### Reihenfolge eines Laufs

```mermaid
sequenceDiagram
    participant U as Benutzer
    participant I as src/D5_ingest.py
    participant W as warehouse.duckdb
    participant L as DuckLake

    U->>I: --months ... --commit-message "..."
    I->>I: extract_sources(): fehlende Dateien nach data/raw/ laden
    I->>W: load_raw(), set_requested_months()
    I->>W: run_transformations(): sql/11, 12, 13, 15 (staging, dq_report)
    I->>L: attach_lake()
    I->>L: write_clean_layer_to_lake(): BEGIN, set_commit_message(author, message)
    I->>L: sql/20, sql/21, sql/22, sql/23
    I->>L: COMMIT = neuer Snapshot
    I->>L: Prüfung count(lake.clean.trips) = count(staging.trips)
    I->>L: print_exclusion_summary(), print_snapshots()
```

- **Batch, ELT:** ein Lauf lädt die angefragten Monate unverändert nach `raw` (Dateien, die schon in `data/raw/` liegen,
  werden nicht neu geladen) und baut alles Weitere in SQL neu (`CREATE OR REPLACE`): ein zweiter Lauf gibt dasselbe Ergebnis.
- **Versionierung:** `sql/20` bis `sql/23` laufen in **einer** Transaktion mit Commit-Message; das gibt genau einen neuen
  DuckLake-Snapshot. Bricht ein Schritt ab, gibt es keinen halben Snapshot (`ROLLBACK`).
- **Data lineage, flag, don't delete:** Nach dem `COMMIT` prüft `main()`, dass `lake.clean.trips` genauso viele Zeilen hat
  wie `staging.trips`; sonst bricht der Lauf ab. `raw` und `staging` bleiben in `warehouse.duckdb`, nur die Clean-Schicht
  ist versioniert.

### Snapshots im Lab-Container (Stand 2026-11-19)

| Snapshot | Commit-Message | Geladene Monate | `lake.clean.trips` | `lake.clean.trips_model` |
|---:|---|---|---:|---:|
| 0 | – (DuckLake legt beim ersten `ATTACH` das Schema `main` an) | – | – | – |
| 1 | load 2026-01: Lab-3-Regeln auf Januar | 2026-01 | 3,765,161 | 3,660,517 |
| 2 | append 2026-02: Februar dazu | 2026-01, 2026-02 | 7,202,400 | 7,007,203 |
| 8 | load 2025-12 as history: Lab 4 statistics come from the month before | 2025-12, 2026-01, 2026-02 | 11,555,642 | 11,217,423 |
| 9 | build features: 13 booking-time features (docs/design/lab4.md), statistics from the month before | (unverändert) | 11,555,642 | 11,217,423 |
| 10 | run 3: run A: Random Forest, 13 Booking-time-Features (liest Snapshot 9) | (unverändert) | 11,555,642 | 11,217,423 |
| 11 | leakage tables for runs B, C, D (Lab 4 Step 4) | (unverändert) | 11,555,642 | 11,217,423 |
| 12 | run 4: run A: 13 Booking-time-Features, mit permutation importance (liest Snapshot 11) | (unverändert) | 11,555,642 | 11,217,423 |
| 13 | run 5: run B: A + fare_amount (Leakage) (liest Snapshot 12) | (unverändert) | 11,555,642 | 11,217,423 |
| 14 | run 6: run C: zone_pair_median aus dem eigenen Zeitraum (Leakage) (liest Snapshot 13) | (unverändert) | 11,555,642 | 11,217,423 |
| 15 | run 7: run D: observed statt forecast weather (Leakage) (liest Snapshot 14) | (unverändert) | 11,555,642 | 11,217,423 |
| 16 | build features: + 3 eigene Features aus Step 5 (docs/design/lab4.md) | (unverändert) | 11,555,642 | 11,217,423 |
| 17 | run 8: run E1: A + zone_pair_hour_median (liest Snapshot 16) | (unverändert) | 11,555,642 | 11,217,423 |
| 18 | run 9: run E2: A + zone_pair_median_speed (liest Snapshot 17) | (unverändert) | 11,555,642 | 11,217,423 |
| 19 | run 10: run E3: A + zone_pair_trip_count (liest Snapshot 18) | (unverändert) | 11,555,642 | 11,217,423 |

- `pickup_outside_months` hängt von den geladenen Monaten ab (`requested_months`): in Snapshot 1 sind es 29 Fahrten
  (darunter 19 mit Pickup im Februar aus den Januar-Dateien), in Snapshot 2 sind es 17.

## Lab 3 — Splits und Development Sample (Step 4)

Implementiert mit `sql/23_splits.sql` (läuft in `src/D5_ingest.py: write_clean_layer_to_lake()` im selben Snapshot wie
`sql/20` bis `sql/22`) und dem Notebook `notebooks/lab3_training_data.ipynb` (nur lesend).

```mermaid
flowchart LR
    ct["lake.clean.trips"]
    ctm["lake.clean.trips_model (View)"]
    sp["lake.clean.splits: split, pickup_from, pickup_to"]
    ts["lake.clean.trips_split (View): trips_model plus split"]
    nb["notebooks/lab3_training_data.ipynb"]

    ct -->|"sql/22_clean_trips_model.sql"| ctm
    ctm -->|"sql/23_splits.sql: LEFT JOIN nach Pickup-Zeit"| ts
    sp -->|"sql/23_splits.sql"| ts
    ts -->|"P2: Zählung je Split; P3: reservoir(100000 ROWS) REPEATABLE (42) auf train"| nb
```

| Split | Pickup ab (inklusiv) | Pickup bis (exklusiv) | Verwendung |
|---|---|---|---|
| train | 2026-01-01 | 2026-02-01 | Fitting (Mediane je Zonenpaar) |
| validation | 2026-02-01 | 2026-02-15 | Modelle vergleichen |
| test | 2026-02-15 | 2026-03-01 | gesperrt: nur zählen, keine Metriken |

- **Splits nach Zeit, genau einmal definiert:** `lake.clean.splits` ist die einzige Quelle; Validation liegt zeitlich nach Train,
  so wie QuoteCab mit vergangenen Fahrten künftige Fahrten bepreist. Kein zufälliger Split.
- `lake.clean.trips_split` enthält nur Modell-Fahrten (ohne `exclusion_reason`); Fahrten außerhalb aller Bereiche
  (Dezember, März) haben `split = NULL`. Die Split-Tabelle liegt in der Lake und ist damit Teil jedes Snapshots (Versioning).
- **Sampling:** Die Development Sample ist `USING SAMPLE reservoir(100000 ROWS) REPEATABLE (42)` auf dem bereits gefilterten
  Train-Split (in DuckDB wirkt `USING SAMPLE` vor dem `WHERE`), mit `threads = 1`, damit dieselben Fahrten gezogen werden.
  `LIMIT` ist keine Stichprobe: die ersten Zeilen decken nur wenige Tage ab (Selection Bias).
- Ergebnisse für `reports/` werden auf den vollen Splits berechnet, nie auf der Development Sample; auf `test` wird keine Metrik berechnet.

## Lab 3 — Run 1: die aktuelle Regel mit Herkunft (Step 5)

Implementiert mit `src/run_rule.py`, `sql/30_run_rule_predictions.sql` und `sql/31_run_metrics.sql`. Die Tabellen des
Run-Datensatzes sind in `sql/32_ml_runs.sql` und `sql/33_ml_run_metrics.sql` definiert (`CREATE TABLE IF NOT EXISTS`,
ausgeführt von `run_ddl_file()` in derselben Transaktion wie der Run).

```mermaid
flowchart LR
    cs["lake.current_snapshot()"]
    ct["lake.clean.trips AT VERSION"]
    sp["lake.clean.splits AT VERSION"]
    rd["run_data (TEMP): Modell-Fahrten aus train und validation"]
    pm["run_pair_medians (TEMP): Median je Zonenpaar, nur train"]
    pr["run_predictions (TEMP): validation mit Vorhersage"]
    rm["run_metrics (TEMP): MAE je Slice"]
    runs["lake.ml.runs"]
    met["lake.ml.run_metrics"]

    cs -->|"src/run_rule.py: read_snapshot_id(), zuerst"| rd
    ct -->|"sql/30_run_rule_predictions.sql"| rd
    sp -->|"sql/30_run_rule_predictions.sql"| rd
    rd -->|"sql/30: fit auf train"| pm
    rd -->|"sql/30: predict auf validation"| pr
    pm --> pr
    pr -->|"sql/31_run_metrics.sql"| rm
    rm -->|"src/run_rule.py: write_run_record()"| met
    pr -->|"src/run_rule.py: write_run_record()"| runs
```

```mermaid
erDiagram
    ML_RUNS ||--o{ ML_RUN_METRICS : "run_id"
    ML_RUNS {
        INTEGER run_id PK
        TIMESTAMP run_time
        VARCHAR note
        VARCHAR model
        VARCHAR model_settings
        VARCHAR features
        BIGINT snapshot_id
        VARCHAR git_commit
        BOOLEAN git_dirty
        VARCHAR split_definition
        VARCHAR data_definition
        BIGINT n_train
        BIGINT n_validation
        BIGINT n_validation_fallback
        DOUBLE mae_validation_min
    }
    ML_RUN_METRICS {
        INTEGER run_id FK
        VARCHAR split
        VARCHAR slice_type
        VARCHAR slice
        BIGINT n
        DOUBLE mae_min
        DOUBLE mae_usd
        DOUBLE mean_error_min
    }
```

- **Data lineage:** Der Run liest zuerst `lake.current_snapshot()` und danach alle Daten mit `AT (VERSION => id)`. Er liest die
  **Basistabellen** (`clean.trips`, `clean.splits`), nicht die Views: eine View mit `AT` verwendet die heutige View-Definition.
  Der Datensatz in `lake.ml.runs` speichert Snapshot-ID, Git-Commit, `git_dirty`, Split-Definition, Zeilenzahlen und Modell.
- **Kein Run auf ungespeichertem Code:** Bei ungespeicherten Änderungen bricht `src/run_rule.py` ab (Ausnahme nur mit
  `--allow-dirty`, dann `git_dirty = true` im Datensatz).
- **Fit on train only, Splits nach Zeit:** Die Mediane je Zonenpaar und der Fallback-Median kommen nur aus `train`; ausgewertet wird
  auf `validation`. `test` wird nicht einmal gelesen.
- **Slices:** MAE, MAE in Dollar (0.70 $/min) und mittlerer Fehler (Vorhersage − Ist) für alle Validation-Fahrten, je Pickup-Borough,
  je Taxi-Typ und für Flex Fare / übrige Fahrten (Pflicht-Slices aus Lab 2, Decision table Zeile 13).
- Der Run-Datensatz wird in einer Transaktion mit Commit-Message geschrieben (eigener Snapshot, z. B. „run 1: … (liest Snapshot 4)“);
  die Zwischentabellen sind TEMP-Tabellen in einer In-Memory-DuckDB und werden nicht gespeichert.

## Lab 3 — Audit drill (Step 6)

Implementiert mit `src/audit_run.py`; Regeländerung in `sql/20_clean_exclusion_reasons.sql` und `sql/21_clean_trips.sql`.

```mermaid
flowchart LR
    runs["lake.ml.runs: snapshot_id, git_commit, split_definition, MAE"]
    git["git show git_commit:sql/30 und sql/31"]
    data["lake.clean.trips und lake.clean.splits AT VERSION snapshot_id"]
    rebuilt["neu gebaute MAE"]
    cmp["Vergleich: gespeichert = neu gebaut"]

    runs -->|"src/audit_run.py: read_run_record()"| git
    runs -->|"src/audit_run.py: read_run_record()"| data
    git -->|"src/audit_run.py: rebuild()"| rebuilt
    data -->|"src/audit_run.py: rebuild()"| rebuilt
    rebuilt --> cmp
    runs --> cmp
```

- **Regeländerung:** `over_180_minutes` wird zu `over_120_minutes` (Dauer > 120 min). Die Änderung ist ein neuer Snapshot mit
  Commit-Message; ältere Snapshots behalten die 180-Minuten-Regel (Versioning).
- **Reproduzierbarkeit (R5):** `src/audit_run.py` benutzt nur den Run-Datensatz: die Daten aus `snapshot_id` (`AT VERSION`) und den
  SQL-Code aus `git_commit` (`git show`), nicht den heutigen Code. Es schreibt nichts in die Lake (`READ_ONLY`).
- Geprüft werden Train- und Validation-Zeilen, die Split-Definition und die MAE. Bei der MAE kann sich die letzte Gleitkomma-Stelle
  unterscheiden (Summe mit 2 Threads in anderer Reihenfolge); als gleich gilt eine Differenz unter 1e-9 min.
- Test auf einer Test-Lake (nicht `data/lake`): gespeichert 5.544716723393 min, neu gebaut 5.544716723393 min (Differenz 3.8e-14).

## Abweichungen vom Design — Lab 3

- Im Design heißt die Split-Datei `sql/23_splits.sql`; zusätzlich zur View `clean.trips_split` gibt es die Tabelle
  `clean.splits`, damit die Split-Definition als Daten lesbar ist (z. B. für den Run-Datensatz in Step 5).
- Audit drill: Die Regel aus Zeile 5 der Decision table (`over_180_minutes`, Dauer > 180 min) ist jetzt `over_120_minutes`
  (Dauer > 120 min). Die Zahlen im Abschnitt „Lab 3 — Regeln“ gelten für die 180-Minuten-Regel (bis Snapshot 4).
- `sql/14_clean_trips.sql` wurde zu `sql/21_clean_trips.sql` umbenannt und erweitert; die Lab-1-Flags (`has_*`) bleiben als
  Spalten erhalten, sind aber keine Regeln.

## Lab 4 — Step 1 und 2: Dezember als History, Wetter, Feiertage, Feature-Tabelle

Implementiert mit `src/D5_ingest.py` (jetzt 3 Monate: `2025-12 2026-01 2026-02`), `src/weather_etl.py`,
`sql/14_staging_weather.sql`, Prüfungen in `src/check_lab4_step1.py` (nur lesen). Diagramm: `src/figures_lab4.py`.

![Lab 4: Datenfluss vom Download bis zur Feature-Tabelle und den Runs](figures/lab4_dataflow.svg)

- **Dezember als History, gleiche Regeln:** Dezember läuft als **Batch** durch dieselbe **ELT**-Pipeline wie Januar und
  Februar (raw unverändert, dann SQL), mit denselben Lab-3-Regeln (flag, don't delete) in einem neuen DuckLake-Snapshot
  (**Versionierung**, **data lineage**: frühere Snapshots bleiben lesbar). Dezember-Fahrten liegen in keinem **Split**
  (`split = NULL`); sie sind nur für **statistics from the past only** da (Feature-Tabelle, Step 2).
- **Wetter als ETL:** Open-Meteo liefert verschachteltes JSON (**Textformat**, **Dokumentmodell**: parallele Listen).
  `src/weather_etl.py` speichert die Antwort unverändert unter `data/raw/weather/<quelle>.json` und macht sie **vor** dem
  Laden in Python flach: `raw.weather_observed` und `raw.weather_forecast` haben schon eine Zeile pro Stunde
  (**relationales Modell**, **schema-on-write** mit festen Spalten). Eine Anfrage je Quelle; ein zweiter Lauf fragt die
  API nicht noch einmal.
- **Zeitzonen:** angefragt in GMT (`timeformat=unixtime`, ohne `timezone`), umgerechnet in SQL mit
  `AT TIME ZONE 'America/New_York'`, damit `hour_local` dieselbe Zeit ist wie `pickup_datetime` (Ortszeit ohne Zone).
  Januar und Februar haben keinen Sommerzeit-Wechsel, jede Ortszeit-Stunde ist eindeutig (geprüft: `hours_unique`).
  Die GMT-Daten reichen vom 31.12. 19:00 bis 01.03. 18:00 Ortszeit; Januar und Februar sind vollständig (1,416 Stunden).
- **Observed und forecast getrennt:** zwei Tabellen, gleiche Spalten; `raw.weather_sources` hält Endpoint, Gitterpunkt und
  Einheiten. Die gemessene Stunde ist erst Tage später bekannt (nicht zur **booking time**), die Vorhersage schon vorher.
  Gitterpunkte laut API: forecast 40.789 / −73.966 (Central Park), observed 40.808 / −74.020 (rund 5 km westlich).
- **Feiertage:** `seeds/holidays.csv` wird wie alle Seeds von `load_seed_tables()` bei jedem Lauf von `src/D5_ingest.py`
  nach `raw.holidays` geladen (33 Tage: federal 11, ny_state 2, nyc_schools 20). Seit Step 2 lesen die
  Features daraus (`federal`, `nyc_schools`) und aus der Wetter-Vorhersage.
### Zeilenzahlen nach dem Laden von Dezember (berechnet, nicht geschätzt)

Gerechnet mit `src/check_lab4_step1.py --before 7` auf der Lake im Lab-Container, **Snapshot 8**
(`load 2025-12 as history`; Snapshots 3 bis 7 aus Lab 3 haben `clean.trips` nicht oder nur die Regel geändert).

| | Zeilen |
|---|---|
| `raw.yellow_trips` + `raw.green_trips` (3 Monate) | 11,555,642 |
| `lake.clean.trips` (= `staging.trips`, nichts gelöscht) | 11,555,642 |
| davon Pickup im Dezember 2025 | 4,353,217 |
| Fahrten mit Pickup im Januar 2026 aus den Dezember-Dateien (green), jetzt in train | 14 |
| `lake.clean.trips_model` (ohne `exclusion_reason`) | 11,217,423 |

| `exclusion_reason` (first match wins) | markierte Fahrten, 3 Monate |
|---|---|
| `pickup_outside_months` (Nov. 2025, Dez. 2008, März 2026) | 28 |
| `vendor_helix` | 142,362 |
| `under_1_minute` | 124,027 |
| `over_120_minutes` | 15,118 |
| `over_80_mph` | 1,688 |
| `negotiated_fare` | 54,996 |

Kein neuer Filter: Wetter und Feiertage werden vollständig geladen, die View `staging.weather_hourly` filtert nichts.

### Wetter: Dezember und Alignment check (Step 1)

**Kein Wetter für Dezember (ETL, point-in-time correctness):** Das Wetter ist ein Feature der einzelnen Fahrt und wird
über die Pickup-Stunde verbunden (`sql/39_booking_features.sql`). Dezember-Fahrten liegen in keinem Split und damit in
keiner Zeile der Feature-Tabelle (Join mit `lake.clean.splits`); die Statistiken aus dem Dezember
(`sql/37_features_history.sql`) benutzen nur Dauer, Distanz, Zonen und Tageszeit, kein Wetter. Darum fragt
`src/weather_etl.py` nur Januar und Februar an (Chapter 3: ETL; Chapter 5: point-in-time correctness).

**Alignment check (`src/check_lab4_step1.py`, Teil D, nur lesen):** nasseste Februar-Stunde (observed) und dieselbe
Stunde eine und zwei Wochen vorher; die Woche vorher (16. Februar) ist ein Bundesfeiertag, darum zusätzlich der 9.
Februar. Je Stunde: Niederschlag und Schnee (observed und forecast), Modell-Fahrten, Median-Geschwindigkeit. Die Stunden
am 16. und 23. Februar liegen im test-Split: seit Lab 5 dürfen von test nur Zeilen gezählt werden. Teil D zählt darum
für test-Stunden nur die Fahrten und rechnet keine Geschwindigkeit (`median(...) FILTER (WHERE NOT is_test)`, Grenzen
aus `lake.clean.splits`); die beiden Geschwindigkeiten im Report stammen aus Lab 4.

### Step 2: Feature-Tabelle `lake.features.trips`

Implementiert mit `src/build_features.py` (eine Transaktion = ein Snapshot mit Commit-Message), `sql/37_features_history.sql`
(Statistiken aus dem Vormonat; seit Lab 6 Tabelle `lake.features.history`), `sql/39_booking_features.sql` und
`sql/40_feature_rows.sql` (seit Lab 6 Step 3: Berechnung aller Features über `requests`; vorher `sql/41_feature_rows.sql`)
und `sql/42_features_trips.sql` (die Lake-Tabelle, explizite Spaltenliste).
Allow-List: `docs/design/lab4.md`; Test: `tests/test_feature_allowlist.py`. Diagramm oben (Zeile `lake.features`).

- **Booking-time features, explizite Spaltenliste:** 13 Features (seit Step 5: 16, siehe unten), dazu Label `duration_min`, `split` und die Slices
  `pickup_borough`, `service_type`, `fahrtart`, `zone_pair_level`; kein `SELECT *`. Der Test schlägt fehl, wenn die
  Tabelle eine Spalte hat, die nicht in der Allow-List steht, oder eine Leakage-Spalte (`fare_amount`, `payment_type`,
  Dropoff-Zeit, ...). Von `payment_type` geht nur das Flag `is_flex_fare` ein (**Encoding** als 0/1).
- **Statistics from the past only, point-in-time correctness:** `zone_pair_median` und seine Fallbacks kommen aus dem
  **Kalendermonat vor dem Pickup-Monat** (Dezember für train, Januar für validation und test), nur aus Modell-Fahrten,
  die vor dem 1. des Pickup-Monats geendet haben. Der eigene Monat wird nie benutzt (sonst **data leakage**: die Fahrt
  selbst und spätere Fahrten).
- **Fallback (Entscheidung 3):** Zonenpaar → Borough-Paar → alle Fahrten des Vormonats; welche Ebene benutzt wurde,
  steht in der Slice-Spalte `zone_pair_level` (für Step 6: was kann validation beurteilen?).
- **Wetter = Vorhersage:** Join über die Pickup-Stunde (`date_trunc('hour', pickup_datetime)` = `hour_local`) mit
  `source = 'forecast'`; das gemessene Wetter ist kein Feature. Feiertage: Kalender `federal` und `nyc_schools` aus
  `raw.holidays`; `is_rush_hour` = Stunde 15–18, Mo–Fr, kein `federal`-Feiertag.
- **Zonen-IDs** gehen nicht als eigene Spalten ins Modell (kein One-hot, keine Nummern), nur über `zone_pair_median`.

#### Features (erzeugt aus dem aktuellen SQL)

<!-- features:start -->
*Erzeugt von `src/doc_features.py` aus `sql/42_features_trips.sql` (nicht von Hand bearbeiten).*

| Feature | Quellspalten | verfügbar | berechnet auf welchen Zeilen |
|---|---|---|---|
| `hour_of_day` | pickup_datetime | bei der Buchung | pro Zeile |
| `day_of_week` | pickup_datetime | bei der Buchung | pro Zeile |
| `is_rush_hour` | pickup_datetime, lake.features.calendar (federal) | bei der Buchung | pro Zeile |
| `is_federal_holiday` | pickup_datetime, lake.features.calendar (federal) | bei der Buchung (Kalender steht vorher fest) | pro Zeile |
| `is_school_break` | pickup_datetime, lake.features.calendar (nyc_schools) | bei der Buchung (Kalender steht vorher fest) | pro Zeile |
| `zone_pair_median` | pickup_location_id, dropoff_location_id, Borough aus lake.features.zones; lake.features.history (duration_min anderer Fahrten) | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (Fallback: Borough-Paar, dann alle) |
| `trip_distance` | trip_distance der Buchung (im Training: Taxameter, Stellvertreter für die geplante Route) | bei der Buchung (Annahme) | pro Zeile |
| `is_flex_fare` | fare_type der Buchung ('flex'; im Training aus payment_type = 0) | bei der Buchung | pro Zeile |
| `forecast_temperature_2m` | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde) |
| `forecast_precipitation` | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde) |
| `forecast_rain` | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde) |
| `forecast_snowfall` | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde) |
| `forecast_wind_speed_10m` | lake.features.weather_forecast | bei der Buchung (Vorhersage) | pro Zeile (Pickup-Stunde) |
| `zone_pair_hour_median` | duration_min anderer Fahrten, Zonenpaar und Tageszeit-Spanne (nacht/morgen/tag/rush/abend) | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (Fallback: zone_pair_median) |
| `zone_pair_median_speed` | trip_distance / Dauer anderer Fahrten, Zonenpaar | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (Fallback: Borough-Paar, dann alle) |
| `zone_pair_trip_count` | Anzahl anderer Fahrten, Zonenpaar | bei der Buchung | Modell-Fahrten des Vormonats, die vor dem 1. des Pickup-Monats geendet haben (0, wenn keine) |
<!-- features:end -->

#### Zeilen und Filter

Die Feature-Tabelle enthält genau die Modell-Fahrten (`exclusion_reason IS NULL`) mit einem Split; kein neuer Filter.
Nicht enthalten: die 4,215,421 Modell-Fahrten im Dezember (kein Split, nur Historie) und alle markierten Fahrten.
Geprüft von `src/build_features.py` (Zeilen je Split = `clean.trips_model` je Split):

| Split | `clean.trips_model` | `features.trips` | NULLs in Features | `zone_pair_median`: Zonenpaar / Borough-Paar / alle |
|---|---:|---:|---:|---|
| train | 3,657,774 | 3,657,774 | 0 | 3,650,271 / 7,494 / 9 |
| validation | 1,801,028 | 1,801,028 | 0 | 1,796,851 / 4,177 / 0 |
| test | 1,543,200 | 1,543,200 | 0 | 1,539,471 / 3,728 / 1 |

*Bestätigt im Lab-Container: Snapshot 9 (`build features: 13 booking-time features ...`), identisch mit der Test-Lake auf dem Mac.*

### Step 3: Random Forest mit festen Einstellungen

Implementiert mit `src/train_forest.py`; Metriken mit demselben `sql/31_run_metrics.sql` wie die Lab-3-Regel.
Diagramm oben (Pfeil `features.trips` → `ml.runs`).

- **Baseline und Modell:** `RandomForestRegressor` mit den festen Einstellungen aus `labs/lab4.md`
  (`n_estimators=100, max_samples=0.1, min_samples_leaf=50, max_features=0.5, n_jobs=2, random_state=42`), keine
  **hyperparameter tuning** (das würde validation verbrauchen). Ein **ensemble** (Bagging): jeder Baum sieht 10 % von train.
  Vergleich mit der Lab-3-Regel (Run 2) auf **denselben** 1,801,028 validation-Fahrten.
- **Nur Feature-Spalten, explizite Liste:** das Skript nimmt die Spalten von `lake.features.trips` ohne Label, Split und
  Slices (eine Definition: `NON_FEATURE_COLUMNS` in `src/build_features.py`) und lädt nur diese, als `float32`-Matrix.
  Zonen-IDs sind keine Spalten der Feature-Tabelle, gehen also nicht ins Modell (Entscheidung 7).
- **Data lineage und Reproduzierbarkeit:** Snapshot-ID zuerst, alle Daten `AT (VERSION => id)`; Zeilen in fester
  Reihenfolge (`ORDER BY ALL`), damit `random_state=42` bei gleichem Snapshot denselben Wald gibt. Der Run-Datensatz in
  `lake.ml.runs` hält zusätzlich Modellname, Einstellungen und Feature-Liste; `n_validation_fallback` = validation-Fahrten
  ohne Zonenpaar im Vormonat. Ohne `--allow-dirty` läuft kein Run mit uncommitted Code.
- **Ressourcen (gemessen auf dem Mac, Test-Lake, ein Lauf):** volles train (3,657,774 Zeilen, 13 Features): laden 3 s,
  fit 78 s, validation laden und vorhersagen 21 s; maximaler Speicher des Prozesses 1.6 GB. Im Lab-Container (2 CPUs, NFS)
  langsamer; ein Run zur Zeit, Notebook-Kernel vorher schließen.
- **Für die nächsten Steps:** `--table` (andere Feature-Tabelle, z. B. Leakage-Tabellen in Step 4) und `--features`
  (Teilmenge der Feature-Spalten); `--dev-sample N` nur zum Testen (`USING SAMPLE reservoir(N ROWS) REPEATABLE (42)`
  auf train, im Run-Datensatz als `DEV` markiert).

### Step 4: Leakage-Versuch (Runs B, C, D)

Implementiert mit `src/build_leakage.py` (eine Transaktion = ein Snapshot) und `sql/43_leakage_own_period_history.sql`,
`sql/50_leakage_trips_fare.sql`, `sql/51_leakage_trips_own_period_median.sql`, `sql/52_leakage_trips_observed_weather.sql`;
trainiert mit `src/train_forest.py --table lake.leakage.<tabelle>`. Diagramm oben (gestrichelter Kasten `leakage.*`).
Tabelle der permutation importance: `sql/44_ml_run_feature_importance.sql`.

- **Data leakage, absichtlich und getrennt:** Die drei Tabellen liegen im eigenen Schema `lake.leakage`, nie in
  `lake.features`; sie werden nur für den Leakage-Versuch gebaut (labs/lab4.md Step 4). Der Allow-List-Test prüft nur
  `lake.features.trips` und bleibt grün.
- **Genau eine Änderung je Run:** Alle Tabellen kommen aus derselben TEMP-Tabelle `feature_rows` wie `lake.features.trips`
  (seit Lab 6: `sql/38` bis `sql/40`), deshalb sind Zeilen und alle übrigen Spalten gleich. `src/build_leakage.py` prüft das (Summen der gleichen
  Spalten gegen `lake.features.trips`): B = Run A + `fare_amount` (erst am Ende der Fahrt bekannt); C = `zone_pair_median`
  aus dem **eigenen** Zeitraum (train: Januar, validation: 1.–14. Februar), also ohne **statistics from the past only**
  und ohne **point-in-time correctness** (enthält die Fahrt selbst und spätere Fahrten); D = gemessenes statt
  vorhergesagtes Wetter (zur **booking time** noch nicht bekannt).
- **Feature importance:** `src/train_forest.py --importance N` rechnet die **permutation importance** auf einem
  Reservoir-Sample von N validation-Fahrten (`USING SAMPLE reservoir(N ROWS) REPEATABLE (42)`, 5 Wiederholungen,
  `random_state=42`): um wie viele Minuten die MAE steigt, wenn eine Spalte gemischt wird. Gespeichert in
  `lake.ml.run_feature_importance` (eine Zeile je Run und Feature), im selben Snapshot wie der Run.
- **Was die importance nicht sagt:** ein Feature, das in validation konstant ist (z. B. `is_federal_holiday`: kein
  Bundesfeiertag zwischen 1. und 14. Februar), hat dort immer importance 0, egal was das Modell gelernt hat
  (**generalization**: validation kann es nicht beurteilen; Step 6).
- **Umbau ohne Änderung der Daten:** `sql/41_features_trips.sql` wurde in `sql/41_feature_rows.sql` (TEMP, Berechnung)
  und `sql/42_features_trips.sql` (explizite Auswahl) geteilt, damit Feature- und Leakage-Tabellen denselben Code
  benutzen. Geprüft auf der Test-Lake: die neu gebaute `lake.features.trips` hat 0 Zeilen Unterschied zur alten
  (`EXCEPT ALL` in beide Richtungen). Run A (Snapshot 9) bleibt gültig; sein Code steht in seinem git commit.

### Step 5: eigene Features (Runs E1, E2, E3)

Implementiert in denselben Dateien wie die übrigen Features: `sql/37_features_history.sql` (neue Ebene `zone_pair_band`,
neue Spalte `median_speed_mph`), `sql/39_booking_features.sql` (Tageszeit-Spanne und die drei Spalten; bis Lab 6 in
`sql/41_feature_rows.sql`),
`sql/42_features_trips.sql` (explizite Liste, jetzt 16 Features); Allow-List in `docs/design/lab4.md`, Abschnitt
"Eigene Features". Trainiert mit `src/train_forest.py --features "<13 Features von Run A>,<ein neues Feature>"`.

- **Aggregate und feature crossing aus dem Vormonat:** `zone_pair_hour_median` kreuzt Zonenpaar und Tageszeit-Spanne
  (nacht 0–5, morgen 6–9, tag 10–14, rush 15–18, abend 19–23; Fallback: `zone_pair_median`); `zone_pair_median_speed` ist
  die Median-Geschwindigkeit des Paars (Fallback Borough-Paar, dann alle); `zone_pair_trip_count` die Anzahl der Fahrten
  des Paars (0, wenn keine). Alle drei folgen **statistics from the past only** und **point-in-time correctness** wie
  `zone_pair_median` (Vormonat, nur Fahrten, die vor dem 1. des Pickup-Monats geendet haben).
- **Ein Feature je Run:** E1, E2, E3 = die 13 Features von Run A plus genau ein neues Feature, damit jeder Gewinn eine
  Ursache hat. Run A muss dafür nicht neu laufen: die 13 alten Spalten sind nach dem Umbau unverändert (Test-Lake: 0
  Unterschiede gegen den alten Snapshot, `EXCEPT ALL`).
- **Leakage-Tabellen unverändert:** `sql/50`–`52` wählen weiterhin genau die 13 Features von Run A plus ihre eine Änderung.
- **Prüfungen:** keine NULLs in den drei neuen Spalten (alle Splits); Allow-List-Test mit 16 Features grün (4 passed).

## Abweichungen vom Design — Lab 4

- Wetter: zusätzlich zu den drei Pflichtvariablen `rain` und `wind_speed_10m` (labs/lab4.md erlaubt mehr Variablen).

## Lab 5 — Step 1: zweite Modellfamilie und Kosten

Implementiert mit `src/train_model.py` (Modell-Voreinstellungen `rf`, `h0`, `h1`; benutzt Laden, Auswertung und
`write_run_record()` aus `src/train_forest.py`); Versuch mit Zonen-IDs als Kategorie: `notebooks/lab5_models.ipynb`,
Zelle K1. Diagramm: `src/figures_lab5.py`. Tabelle der Kosten: `sql/60_ml_run_costs.sql`.

![Lab 5: Feature-Tabelle, Trainings-Skript, Run-Tabellen, Kosten und Modelldateien](figures/lab5_models.svg)

- **Model selection gegen eine Baseline:** dieselben 13 Features wie Run A (Lab 4), dieselben Splits und dieselbe
  Auswertung je Slice (`sql/31_run_metrics.sql`) für Random Forest (`rf`, **bagging**), H0 und H1
  (HistGradientBoosting, **boosting**). Vergleichsmaßstab bleibt die Regel (Run 2, 5.48 min) und Run A (4.61 min).
- **Explizite Einstellungen (AGENTS.md):** `loss`, `early_stopping` und `random_state` stehen bei jedem
  HistGradientBoosting-Modell im Code und im Run-Datensatz, auch bei H0 (`loss="squared_error", early_stopping="auto"`
  = die Voreinstellungen). H1: `loss="absolute_error", early_stopping=False, max_iter=300, learning_rate=0.1,
  max_leaf_nodes=63`. Merkmale als `float64`-Matrix; höchstens 2 Threads (`threadpool_limits`, auch für OpenMP).
- **Kosten (R4) als Teil des Run-Datensatzes, experiment tracking:** `lake.ml.run_costs` (im selben Snapshot wie der Run):
  Fit-Zeit, Spitzenspeicher des **ganzen Prozesses** (inkl. Laden von train und validation, gemessen mit
  `getrusage`), Größe der Modelldatei (`joblib`, unkomprimiert, `data/models/run_<id>.joblib`, git-ignoriert) und die Zeit
  für **eine** Quote: eine validation-Zeile 1,000-mal vorhersagen, Median und 95. Perzentil in ms (nach einem
  Aufwärm-Aufruf, 2 Threads). Gemessen wird nur das Modell, nicht die ganze Quote (Laden der Features, Netz).
- **Gespeicherte Modelle:** jede Modelldatei trägt die Run-ID; die Tests in Step 4 laden das Modell von dort, das
  Deployment (Lab 6) ebenso. Rebuild aus dem Run-Datensatz (R5): Snapshot, git commit, Modell und Einstellungen stehen in
  `lake.ml.runs`.
- **Zonen-IDs als Kategorie (ein Versuch, kein Run):** `HistGradientBoostingRegressor(categorical_features=...)` mit
  `pickup_location_id` scheitert: Kategorien dürfen höchstens `max_bins` = 255 verschiedene Werte haben, train hat 261
  Pickup-Zonen (alle 3,657,774 train-Fahrten, Zelle K1).

## Lab 5 — Step 2: Tuning mit Optuna

Implementiert mit `src/tune_hgb.py` (Study, Trials, Aufzeichnung) und `src/train_model.py --model h2 --study-name <study>`
(Refit des besten Trials auf ganz Januar; `--random-state 0` für das Seed-Rauschen). Suchraum: `docs/design/lab5.md`.
Diagramm oben (`ml.tuning_trials`, `data/optuna/lab5.sqlite`). Tabelle: `sql/61_ml_tuning_trials.sql`.

- **Hyperparameter tuning auf validation:** `TPESampler(seed=42)`, 30 Trials, einer nach dem anderen (`n_jobs=1`,
  das Modell mit höchstens 2 Threads). Jeder Trial wird auf einem **Sample** von 300,000 train-Fahrten gefittet
  (`USING SAMPLE reservoir(300000 ROWS) REPEATABLE (42)`, einmal geladen) und auf **allen** validation-Fahrten bewertet.
  Fest: `loss="absolute_error"`, `early_stopping=False`, `random_state=42`. test wird nicht gelesen.
- **Validation ist danach "verbraucht":** der beste Trial wurde wegen seiner validation-MAE ausgewählt, seine MAE (und die
  von H2) ist darum optimistisch. Ehrlich misst erst der test-Split, einmal, im Deployment-Lab (**model selection**).
- **Experiment tracking und data lineage:** die Study liegt in SQLite (`data/optuna/lab5.sqlite`, git-ignoriert, ein Neustart
  setzt sie fort: `load_if_exists=True`, bis 30 Trials fertig sind); zusätzlich schreibt jeder fertige Trial sofort eine
  Zeile in `lake.ml.tuning_trials` (eigene Transaktion mit Commit-Message): Study, Trial-Nummer, Sampler, gelesener
  Snapshot, git commit, Feature-Liste, Sample-Definition, feste Einstellungen, Parameter, MAE, Fit-Zeit.
- **H2 und Seed-Rauschen:** `--model h2` liest den besten Trial der Study (`best_params_from_study()`) und fittet ihn auf
  allen 3,657,774 train-Fahrten; Run-Datensatz mit allen Parametern, die Study steht in `data_definition`. Derselbe Refit
  mit `--random-state 0` zeigt, wie viel der MAE nur am Zufall hängt (Vergleich mit dem Abstand der besten Trials).
- **Wiederholbarkeit:** eine zweite Study mit demselben Seed (`--study-name lab5_hgb_tpe_rerun`) zeigt, ob dieselbe
  Suche dieselben Trials und denselben Bestwert liefert.

## Lab 5 — Step 3: Learning curve

Implementiert mit `src/learning_curve.py`; Diagramm oben (`ml.learning_curve`), Tabelle: `sql/62_ml_learning_curve.sql`.
Abbildung: `reports/figures/lab5_learning_curve.png`.

- **Learning curve:** die H2-Einstellungen (bester Trial der Study, `best_params_from_study()`) werden auf Reservoir-Samples
  von train gefittet (50,000, 100,000, 200,000, 500,000, 1,000,000, 2,000,000 Fahrten: `USING SAMPLE reservoir(n ROWS)
  REPEATABLE (42)`, nicht verschachtelt) und auf allen 3,657,774 Fahrten; jeder Punkt wird auf denselben 1,801,028
  validation-Fahrten bewertet. Ein Fit nach dem anderen, höchstens 2 Threads; test wird nicht gelesen.
- **Wozu:** zeigt, ob mehr Daten (ein weiterer Monat) oder bessere Features der nächste Schritt sind (fällt die Kurve bei
  3.6 Mio. noch, oder ist sie flach?). Die validation-MAE aller Punkte ist optimistisch (Einstellungen auf validation
  gewählt), für den Verlauf der Kurve gilt das für alle Punkte gleich.
- **Experiment tracking:** alle Punkte in einer Transaktion in `lake.ml.learning_curve` (gelesener Snapshot, git commit,
  Einstellungen, Feature-Liste, Größe, Sample-Definition, MAE, Fit-Zeit).

## Lab 5 — Step 4: Verhaltenstests (behavioural tests)

Implementiert mit `tests/test_behaviour.py` (`uv run pytest tests/test_behaviour.py -s -v`), `trip_id` in
`sql/38_training_requests.sql` (seit Lab 6; vorher `sql/41_feature_rows.sql`) und `sql/42_features_trips.sql`, und `src/train_model.py --monotonic trip_distance`.

- **Fester 1 %-Ausschnitt über `trip_id`:** `trip_id` = `row_number()` über alle Modell-Fahrten mit Split, in einer festen
  Reihenfolge (Pickup-Zeit, Taxi-Typ, Zonen, Distanz, Dauer, Zahlungsart, Fahrpreis); ein Schlüssel, kein Feature
  (`NON_FEATURE_COLUMNS`). Die Tests lesen die validation-Fahrten mit `trip_id % 100 = 0` (18,011 Fahrten). Der Umbau ändert
  keine Feature-Werte (neuer Snapshot der Feature-Tabelle, gleiche 13 Spalten, gleiche Zeilen).
- **Directional / perturbation / invariance tests:** (1) +1 Meile `trip_distance` darf die Quote im Mittel nicht kürzer
  machen und für höchstens 5 % der Fahrten; (2) ±10 % Rauschen auf `trip_distance` (gleichverteilt, Seed 42; die geplante
  Route passt nicht genau zum Taxameter) darf die MAE um weniger als ein Fünftel des Gewinns über die Regel erhöhen (Regel
  und Modell-MAE aus `lake.ml.runs`); (3) Taxi-Typ-Wechsel: nur berichtet. Der Taxi-Typ ist kein Feature, die Quote kann
  sich durch ihn nicht ändern; der Test berichtet MAE und mittleren Fehler je Taxi-Typ (**slices**, R3).
- **Getestetes Modell aus dem Run-Datensatz:** Standard ist der letzte Run mit der note `run H2:`; Modelldatei und
  Feature-Liste kommen aus `lake.ml.run_costs` und `lake.ml.runs` (**experiment tracking**), ein anderer Run mit
  `LAB5_MODEL_RUN=<id>`. test wird nicht gelesen.
- **`monotonic_cst`:** `--monotonic trip_distance` setzt `monotonic_cst` = +1 für `trip_distance` (sonst 0), sonst dieselben
  H2-Einstellungen; der Run-Datensatz hält die Liste. Hinweis aus dem scikit-learn-Code: bei `loss="absolute_error"`
  werden die Blattwerte nach dem Wachsen jedes Baums durch den Median der Residuen ersetzt (`_update_leaves_values`);
  dieser Schritt beachtet die Monotonie nicht, deshalb kann die Bedingung bei absolute_error verletzt werden.

## Abweichungen vom Design — Lab 5

- **Zonen-IDs:** `labs/lab5.md` sagt "Zone IDs go in as numbers (as in Lab 4)". In unserem Lab 4 gehen die Zonen-IDs
  nicht ins Modell (docs/design/lab4.md, Entscheidung 7: nur über `zone_pair_median`). H0 und H1 benutzen deshalb genau
  die 13 Features von Run A, ohne Zonen-IDs; der Versuch mit `categorical_features` läuft nur einmal im Notebook.

## Lab 6 — Step 1 und 2: der test-Split, einmal, und die Model registry

Implementiert mit `src/eval_test.py`, `sql/70_ml_runs_eval_columns.sql` (neue Spalten in `lake.ml.runs`),
`sql/71_ml_rule_medians.sql` und `sql/72_rule_predictions_for_split.sql` (die Regel für einen Split); Metriken je Slice
wie bisher mit `sql/31_run_metrics.sql`. Step 2: `src/register_model.py` und `sql/73_ml_model_registry.sql`.
Diagramm: `src/figures_lab6.py`. Plan und Erwartungen: `docs/design/lab6.md`.

![Lab 6 Step 1 und 2: gespeicherte Modelle und die Regel einmal auf test, test-Runs, Model registry](figures/lab6_deployment.svg)

- **Batch-Auswertung, kein neuer Fit (model registry vorbereitet):** das Modell kommt aus der Datei, die sein Run
  gespeichert hat (`lake.ml.run_costs.model_path`), die Features aus dem Snapshot, den der Run gelesen hat
  (`AT (VERSION => …)`). So misst test genau das Modell, das ausgeliefert wird, nicht ein neu trainiertes.
- **Der test-Split öffnet einmal:** `already_on_test()` bricht ab, wenn einer der Runs schon einen Datensatz mit
  `eval_split = 'test'` hat. Alles wird zuerst gerechnet und ausgegeben, erst dann geschrieben (je Auswertung eine
  Transaktion mit Commit-Message), damit ein Fehler beim Ausgeben keine halbe Auswertung hinterlässt.
- **Baseline auf denselben Fahrten:** die Regel (Run 2) wird mit ihren Medianen aus Snapshot 6 auf genau den
  test-Fahrten der Modelle ausgewertet (Prüfung: Anzahl, Summe Dauer, Summe Distanz). Ihr Unterschied zwischen
  validation und test zeigt, wie sehr sich der Zeitraum ändert; der Gewinn eines Modells über die Regel zeigt, wie viel
  davon am Modell liegt (**model selection**: optimistische validation-MAE).
- **Data lineage:** ein test-Run zeigt mit `evaluated_run` auf den Run seines Modells; `lake.ml.rule_medians` hält
  die Mediane, mit denen die Regel auf test lief. Bisherige Runs bekommen `eval_split = 'validation'` (Default der
  neuen Spalte, ohne die alten Zeilen umzuschreiben).
- **Model registry (Step 2):** `lake.ml.model_registry` hält je Deployment Run, Modelldatei mit sha256 (der Service
  prüft ihn), Trainings- und Feature-Snapshot, MAE auf validation und test und die Zeiten. Ein neues Deployment setzt in
  derselben Transaktion die dienende Zeile auf `retired`; danach gibt es genau eine `serving`-Zeile (sonst `ROLLBACK`).
  `serving_from`/`serving_to` sind Buchungszeiten des Szenarios (R5: welches Modell quotete am 20. Februar?),
  `registered_at`/`retired_at` echte Zeiten. Getestet nur auf einer synthetischen Mini-Lake; die Registrierung von
  H0m folgt nach Step 3.

## Lab 6 — Step 3: eine Feature-Definition für Training und Service

Implementiert mit `sql/34_features_calendar.sql`, `sql/35_features_weather_forecast.sql`, `sql/36_features_zones.sql`,
`sql/37_features_history.sql` (Batch-Feature-Tabellen in `lake.features`), `sql/38_training_requests.sql`
(`requests` im Training), `sql/39_booking_features.sql` (die Feature-Definition), `sql/40_feature_rows.sql` und
`sql/42_features_trips.sql`; ausgeführt von `src/build_features.py`, die Leakage-Tabellen von `src/build_leakage.py`
über dieselben Dateien. Diagramm: `src/figures_lab6.py`.

![Lab 6 Step 3: requests und Batch-Feature-Tabellen treffen sich in sql/39; Training und Service benutzen dieselbe Datei](figures/lab6_feature_path.svg)

- **Online prediction mit batch features:** die Buchung bringt Zeit, Zonen, Taxi-Typ, geplante Distanz und `fare_type`
  mit; alles, was aus anderen Fahrten oder Quellen kommt (Mediane des Vormonats, Kalender, Wetter-Vorhersage, Borough je
  Zone), liegt vorher berechnet in `lake.features` und ist mit `features.trips` im selben Snapshot versioniert.
- **Training/serving skew vermeiden:** `sql/39` ist die einzige Feature-Logik. Im Training ist `requests` eine View über
  die Buchungsspalten aller Modell-Fahrten, im Service eine Zeile aus der Anfrage; die Batch-Tabellen heißen in beiden
  Fällen `batch_*` (Training: TEMP-Views auf `lake.features.*`, Service: Kopien im Speicher).
- **Point-in-time correctness unverändert:** `batch_history.used_for_month` = Pickup-Monat, gebaut nur aus Fahrten des
  Vormonats, die vor dem 1. des Pickup-Monats geendet haben (`sql/37`, wie in Lab 4).
- **Geprüft, nicht angenommen:** `--compare-with` vergleicht die neuen Feature-Zeilen vor dem Schreiben mit
  `features.trips` eines früheren Snapshots (`EXCEPT ALL` in beide Richtungen, alle 23 Spalten) und bricht sonst ab.
  Auf der Test-Lake am Mac: 7,002,002 Zeilen, 0 Unterschiede; ein absichtlich falsches Feature (`is_school_break`
  immer 0) wurde mit 867,982 Unterschieden erkannt und nicht geschrieben. Die Leakage-Tabellen aus dem neuen Code
  sind Zeile für Zeile gleich denen aus dem alten Code.
- **Speicher:** `training_trips` ist eine View, keine Tabelle (sonst passt der Bau nicht in 3 GB); `src/build_leakage.py`
  berechnet `feature_rows` einmal als TEMP-Tabelle, weil vier Tabellen sie lesen.

## Lab 6 — Step 4: der Quote-Service

Implementiert mit `src/serve.py` (FastAPI; Start: `OMP_NUM_THREADS=1 uv run uvicorn serve:app --app-dir src --port 8000`)
und `src/quote_example.py` (schickt eine Buchung aus dem test-Split an den laufenden Service). Der Anfrage-Pfad ist im
Diagramm von Step 3 rechts gezeichnet (`lab6_feature_path.svg`). Ablehnungsregeln: `docs/design/lab6.md`, Step 4.

**Online prediction.** Beim Start liest `load_serving_state()` einmal die `serving`-Zeile von `lake.ml.model_registry`,
prüft den sha256 der Modelldatei (bei Abweichung startet der Service nicht), lädt das Modell und kopiert die vier
Batch-Feature-Tabellen des registrierten Snapshots (`AT (VERSION => feature_snapshot)`) in eine DuckDB im Speicher;
danach wird die Lake abgehängt. Eine Anfrage wird mit pydantic geprüft (`QuoteRequest`: Regeln 1, 2, 3, 5), dann mit
`check_booking()` (Zonen, Zeitraum); `booking_features()` legt im eigenen Cursor die Ein-Zeilen-Tabelle `requests` an und
führt `sql/39_booking_features.sql` aus, dieselbe Datei wie im Training. Leere Features führen zur Ablehnung (Regel 7).
Die Features gehen in der Reihenfolge der Registry (`features`) als `float64` ins Modell; die Antwort nennt Deployment,
Run und sha256 des Modells. Kein Lake-Zugriff je Anfrage (der Lake-Lock würde sonst Trainingsläufe blockieren).

Getestet auf der Test-Lake am Mac mit einem dafür registrierten Test-Modell (Deployment 1 dort, Run 2) und erfundenen
Buchungen: gültige Buchung 200; `meter`, Distanz 0 und 60, Pickup am 10. Februar und am 1. März, Zone 999, Zeit mit
Zeitzone, Taxi-Typ `blue` und fehlende `booking_id` jeweils 422; falscher sha256: Start bricht ab.

## Lab 6 — Step 5: der Skew-Test

Implementiert mit `tests/test_skew.py` und `src/skew_bug_mae.py`; der absichtliche Fehler steckt in `src/serve.py:
apply_bug()` und ist nur mit `QUOTECAB_BUG=weather_gmt` an (`GET /model` zeigt ihn). Im Diagramm von Step 3 unten.

**Training/serving skew prüfen, nicht annehmen.** Der Test startet den Service wie im Betrieb (TestClient, kein Server),
holt die Buchungen der Stichprobe (`trip_id % 1000 = 0`, test) aus `requests` (`sql/38`) und die Batch-Features aus
`lake.features.trips` im Feature-Snapshot der Registry, prüft, dass beide dieselbe Fahrt meinen (Dauer und Distanz gleich),
und vergleicht jede Quote mit der Batch-Vorhersage desselben Modells. Bestanden nur bei Unterschied < 1e-9 min;
Ablehnungen werden je Grund gezählt. `src/skew_bug_mae.py` rechnet die Features aller test-Fahrten mit derselben SQL und
denselben Batch-Tabellen einmal richtig und einmal mit `apply_bug()` und vergleicht die MAE (schreibt nichts).

Geprüft auf der Test-Lake am Mac (Test-Modell Run 2 dort): ohne Fehler 1,544 Fahrten, 390 angenommen, 1,116 abgelehnt
(`fare_type` nicht `flex`), 38 abgelehnt (Distanz 0), größter Unterschied 0.0 min: bestanden. Mit `weather_gmt`: 359 der
390 Quotes anders (max 7.5 min): nicht bestanden. `src/skew_bug_mae.py` dort nur auf validation (Code-Prüfung).

## Lab 6 — Step 6: Latenz (R4)

Implementiert mit `src/load_test.py`; `src/serve.py: quote()` gibt seine eigenen Zeiten zurück (`timings_ms`: `check`,
`features` = `sql/39` im eigenen Cursor, `predict` = Modell, `total`; ohne HTTP und JSON). Im Diagramm von Step 3 unten.

**Inference latency, ganze Anfrage.** Ablauf eines Laufs: (1) 1,050 Buchungen aus dem test-Split, die der Service annimmt,
als `reservoir(1050 ROWS) REPEATABLE (42)` nach dem Filter, nur Buchungsspalten; (2) 50 davon einzeln zum Aufwärmen
(getrennt berichtet); (3) je Stufe 1, 8, 32 gleichzeitige Client-Threads mit eigener HTTP-Verbindung schicken dieselben
1,000 Buchungen; je Anfrage misst der Client die Zeit vom Senden bis zur fertigen Antwort; (4) Quotes je Sekunde =
1,000 / Wanduhrzeit der Stufe, p50/p95/p99/max, dazu die Service-Zeiten (p50); (5) Bedarf: Fahrten in der vollsten Stunde
des test-Zeitraums (alle Fahrten in `lake.clean.trips`, nur gezählt). Client und Service laufen im selben Container (2 CPUs,
Service mit `OMP_NUM_THREADS=1`, ein uvicorn-Prozess); keine Optimierung (AGENTS.md). Erster Lauf ohne Quote-Log;
derselbe Lauf mit Log in Step 7.

## Lab 6 — Step 7: Quote-Log und R5

Implementiert mit `src/serve.py: open_quote_log(), log_quote(), log_refusal()`, `sql/74_quote_log_quotes.sql`,
`sql/75_quote_log_refusals.sql`; R5 mit `src/which_model.py` und `sql/76_r5_quote_lineage.sql`. Im Diagramm von Step 3.

**Logging für das Monitoring.** `data/quotes.duckdb` ist eine eigene DuckDB-Datei (nicht die Lake: kein Lake-Lock je
Anfrage, kein Snapshot je Quote). `quotes`: eine Zeile je Quote mit Anfrage, den Features so, wie das Modell sie gesehen
hat (JSON in der Reihenfolge der Registry), `zone_pair_level`, Vorhersage, Deployment, Run, sha256, Feature-Snapshot und den
Zeiten bis zur Vorhersage; `refusals`: jede Ablehnung (422) mit der Anfrage, wie sie kam, und dem Grund (pydantic-Regeln
über einen eigenen Exception-Handler, die übrigen Regeln in `quote()`). Geschrieben wird synchron in der Anfrage, mit
einem eigenen Cursor; die Zeit dafür steht in `timings_ms["log"]` und im Lasttest in der Spalte `log p50`. Der Service
hält die Datei offen; gelesen wird das Log nach dem Stopp. Der Skew-Test schreibt in `data/quotes_skew_test.duckdb`.

**Model registry und data lineage (R5).** `sql/76` verbindet eine Quote (`booking_id`) mit ihrem Deployment in
`lake.ml.model_registry` (Modelldatei, sha256, Feature-Snapshot, Zeitraum `serving_from`/`serving_to`) und dem
Run-Datensatz in `lake.ml.runs` (Trainings-Snapshot, git commit, Daten- und Split-Definition): die Trainingsdaten sind
`lake.features.trips AT (VERSION => training_snapshot)`. Noch nicht im Log: die echte Dauer der Fahrt.

Geprüft auf der Test-Lake am Mac: gültige Quote geloggt; `fare_type` `meter`, Pickup am 10. Februar und kaputtes JSON als
Ablehnungen geloggt; Lasttest mit Log (`log p50` wird berichtet); `src/which_model.py --booking-id demo-1` findet
Deployment, Run, sha256 (gleich der Registry) und Trainings-Snapshot; Skew-Test besteht weiterhin.

## R5: einen Modell-Run aus seinem Datensatz neu bauen

Implementiert mit `src/rebuild_run.py` (Gegenstück zu `src/audit_run.py` aus Lab 3, das Läufe der Regel neu baut).

**Data lineage, experiment tracking.** Das Skript benutzt nur den Run-Datensatz (`lake.ml.runs`, `lake.ml.run_costs`):
Feature-Tabelle `lake.features.trips AT (VERSION => snapshot_id)`, nur train und validation (test wird nicht gelesen), bei
einem DEV-Run dasselbe `reservoir(n ROWS) REPEATABLE (42)` wie damals (aus `data_definition`); Modellklasse, Einstellungen
(auch `monotonic_cst`) und Feature-Liste aus dem Datensatz. Es fittet neu und vergleicht Zeilenzahlen, validation-MAE
(< 1e-9 min) und die Vorhersagen mit der gespeicherten Modelldatei. Den `git_commit` des Runs druckt es und sagt, ob sich
der Trainings-Code (`src/train_model.py`, `src/train_forest.py`) seitdem geändert hat; gefittet wird mit dem heutigen Code
(anders als `src/audit_run.py`, das die SQL-Dateien aus dem Commit liest). Schreibt nichts.

Geprüft auf der Test-Lake am Mac: Run 2 (H0, DEV 100,000) und Run 7 (H2 mit `monotonic_cst`, DEV 50,000) neu gebaut,
gleiche Zeilen, MAE-Unterschied 3.6e-14 bzw. 1.2e-14 min, Vorhersagen gleich der Modelldatei (Unterschied 0), obwohl der
Trainings-Code seit ihren Commits geändert wurde; ein Regel-Run wird mit Hinweis auf `src/audit_run.py` abgelehnt.

## Abweichungen vom Design — Lab 6

- **Mediane der Regel:** `labs/lab6.md` sagt "the medians stored with your rule run". Run 2 (Lab 3) hat seine Mediane
  nicht gespeichert, nur den gelesenen Snapshot (6). `src/eval_test.py` berechnet sie aus genau diesem Snapshot neu
  (`sql/72`), prüft sie auf validation gegen die MAE von Run 2 (Abbruch bei mehr als 1e-9 min Unterschied) und speichert
  sie mit dem test-Run in `lake.ml.rule_medians`.
- **`fare_type` statt eines eigenen Flex-Fare-Felds:** die Anfrage in `labs/lab6.md` nennt Zonen, Zeit, Taxi-Typ und
  Distanz. H0m benutzt aber `is_flex_fare`; die Anfrage hat darum zusätzlich `fare_type`, der Service nimmt nur `flex` an
  (QuoteCab verkauft nur Flex Fare, `docs/design/lab6.md`).
- **Random Forest A = Run 11:** Run 3/4 aus Lab 4 haben keine Modelldatei; Run 11 (Lab 5) ist derselbe Wald mit
  denselben Einstellungen und derselben validation-MAE (4.61) und hat eine.
