# Architecture (maintained by the coding agent)

> Generated from the **actual code** by the coding agent, as required by `AGENTS.md`.
> Compare it with `docs/design/labN.md` and note deviations in `reports/labN.md`.

## Block 1 — File-format benchmark (D1)

Implemented in `src/D1_B1_benchmark_formats.py`. No warehouse build yet; the benchmark works directly on files in `data/`.

### Datenfluss

```mermaid
flowchart LR
    src["yellow_tripdata_2026-01.parquet"]
    csv["data/trips.csv"]
    json["data/trips.json"]
    pq["data/trips.parquet"]
    sh["data/trips_shuffled.parquet"]
    result["reports/D1_B1_benchmark_block1.md"]

    src -->|"src/benchmark_formats.py: export_formats() CSV"| csv
    src -->|"src/benchmark_formats.py: export_formats() JSON"| json
    src -->|"src/benchmark_formats.py: export_formats() Parquet"| pq
    src -->|"src/benchmark_formats.py: make_shuffled_copy()"| sh

    csv -->|"src/benchmark_formats.py: timed_median()"| result
    json -->|"src/benchmark_formats.py: timed_median()"| result
    pq -->|"src/benchmark_formats.py: timed_median()"| result
    sh -->|"src/benchmark_formats.py: timed_median() Q3"| result
```

- CSV und JSON sind textbasierte, zeilenorientierte Formate; Parquet ist binär und spaltenorientiert.
- Alle Formate enthalten 3.724.889 logische Zeilen; dies wird mit `row_counts()` geprüft.
- Der Benchmark arbeitet direkt auf Dateien und baut noch keinen Warehouse-ELT-Pfad auf.
- Parquet kann bei Q2 Column Pruning und bei Q3 zusätzlich Row-Group-Statistiken verwenden.
- Die Verarbeitung erfolgt als Batch, nicht als Stream.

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