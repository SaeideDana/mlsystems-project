# Lab 3 – Plan: Trainingsdaten, denen man vertrauen und die man neu bauen kann

Grundlage: Decision table in [reports/lab2.md](../../reports/lab2.md). Anleitung: [labs/lab3.md](../../labs/lab3.md).

## Zielbild

```mermaid
flowchart LR
    subgraph SRC["Quellen"]
        PQ["TLC Parquet yellow und green"]
        ZC["taxi_zone_lookup.csv"]
        SD["seeds/*.csv"]
    end
    subgraph WH["warehouse.duckdb (nicht versioniert)"]
        RAW["raw.*"]
        STG["staging.trips"]
    end
    subgraph LAKE["DuckLake: data/lake (versioniert, jede Änderung ein Snapshot)"]
        ER["clean.exclusion_reasons: Reason und Typ (Label-Qualität oder Scope)"]
        CT["clean.trips: alle Zeilen plus exclusion_reason"]
        CTM["clean.trips_model (View): nur Zeilen ohne exclusion_reason"]
        SPL["clean.trips_split (View): Spalte split = train, validation, test"]
        RUNS["ml.runs: ein Datensatz pro Run"]
        MET["ml.run_metrics: MAE je Slice"]
    end
    PQ -->|"src/D5_ingest.py: load_raw()"| RAW
    ZC -->|"src/D5_ingest.py: load_raw()"| RAW
    SD -->|"src/D5_ingest.py: load_seed_tables()"| RAW
    RAW -->|"sql/11 bis 13: staging"| STG
    STG -->|"sql/21_clean_trips.sql: 6 Regeln, first match wins"| CT
    ER -.->|"Typ je Reason"| CT
    CT -->|"sql/22_clean_trips_model.sql"| CTM
    CTM -->|"sql/23_splits.sql: einzige Split-Definition"| SPL
    SPL -->|"src/run_rule.py: Mediane je Zonenpaar nur auf train"| R1["Run 1: aktuelle Regel (R2)"]
    R1 -->|"MAE auf validation; test bleibt gesperrt"| MET
    R1 -->|"Snapshot-ID, Git-Commit, Splits, Zeilenzahlen"| RUNS
```

- `raw` und `staging` bleiben in `warehouse.duckdb`; die Clean-Schicht und die Run-Datensätze liegen in DuckLake,
  damit jede Version von `clean.trips` als Snapshot wieder lesbar ist (R5).
- Die Regeln **markieren** nur (`exclusion_reason`), sie löschen nichts: `count(clean.trips) = count(staging.trips)`.
- Die Splits werden genau einmal definiert (`sql/23_splits.sql`) und überall verwendet.
- Run 1 liest zuerst die aktuelle Snapshot-ID und dann alle Daten mit `AT (VERSION => <id>)`.

## Regeln

Reihenfolge = Reihenfolge der Decision table. Jede Fahrt bekommt nur den **ersten** Reason, der passt (first match wins).

| Decision table # | `exclusion_reason` | Bedingung | Label-Qualität oder Scope? | Rows expected (Lab 2) |
|---|---|---|---|---|
| 2 | `pickup_outside_months` | Pickup-Monat gehört nicht zu den geladenen Monaten | Scope | 17 |
| 3 | `vendor_helix` | `vendor_id = 7` | Label-Qualität | 84,946 |
| 4 | `under_1_minute` | Dauer < 1 min | Label-Qualität | 74,815 |
| 5 | `over_180_minutes` | Dauer > 180 min | Label-Qualität | 3,554 |
| 6 | `over_80_mph` | `trip_distance` / Dauer in Stunden > 80 mph | Label-Qualität | 992 |
| 9 | `negotiated_fare` | `rate_code_id = 5` | Scope | 30,895 |

- Die erwarteten Zahlen stammen aus der Decision table in Lab 2 und zählen schon „ohne die vorherigen Regeln“
  (z. B. Zeile 4 ohne Helix, Zeile 6 und 9 nur Fahrten, die die Zeilen 3–5 nicht schon markieren).
- Kleine Abweichungen sind möglich: In Lab 2 wurde Zeile 2 nicht abgezogen. Von den 17 Fahrten außerhalb der Monate dauern
  5 unter 1 min; diese bekommen jetzt `pickup_outside_months` statt `under_1_minute`. Außerdem hat Lab 2 für Zeile 9 nur die
  Zeilen 3–5 abgezogen, nicht Zeile 6; Negotiated-fare-Fahrten über 80 mph bekommen jetzt `over_80_mph`.
- Erwartet insgesamt: etwa 195,200 markierte Fahrten (Summe der Spalte, minus die kleine Überschneidung mit Zeile 2).

## Entscheidungen

- **Ein Reason oder mehrere? Ein Reason, first match wins.** Jede Fahrt bekommt nur den ersten passenden Reason in der
  Reihenfolge der Decision table. So bleibt die Spalte einfach (ein Wort statt einer Liste), und die Zahlen je Reason ergeben
  zusammen genau die Zahl der markierten Fahrten. Nachteil: Die Zahl je Reason hängt von der Reihenfolge ab.
- **Label-Qualität oder Scope: eine Spalte oder zwei? Eine Spalte plus eine kleine Tabelle.** `exclusion_reason` ist die
  einzige Spalte in `clean.trips`. Die Tabelle `clean.exclusion_reasons` sagt für jeden Reason, ob es um Label-Qualität
  („wir vertrauen dieser Dauer nicht“) oder um Scope („QuoteCab würde diese Fahrt nie anbieten“) geht. Das ist einfach,
  und der Grund ist trotzdem klar.
- **Fahrten außerhalb der Monate sind Scope:** Ihre Dauern sehen normal aus (z. B. 6, 12, 18, 53 min); sie gehören nur nicht
  zu den Monaten, die wir laden.
