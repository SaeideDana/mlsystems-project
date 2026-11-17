# Lab 3 report — Training data you can trust and rebuild

Numbers, tables and queries may be transferred by the agent (ask it to). Hypotheses, findings and decisions are written by you.
Instructions: [labs/lab3.md](../labs/lab3.md) · your plan: [docs/design/lab3.md](../docs/design/lab3.md) ·
decision table: [reports/lab2.md](lab2.md)

## Rules

| Decision table # | `exclusion_reason` | Condition (short) | Rows expected (Lab 2) | Rows flagged now | Difference explained |
|---|---|---|---|---|---|
| 2 | `pickup_outside_months` | Pickup-Monat nicht unter den geladenen Monaten | 17 | 17 | |
| 3 | `vendor_helix` | `vendor_id = 7` | 84,946 | 84,946 | |
| 4 | `under_1_minute` | Dauer < 1 min | 74,815 | 74,810 | −5: 5 der 17 Fahrten außerhalb der Monate dauern unter 1 min. Weil `pickup_outside_months` zuerst geprüft wird (first match wins), bekommen sie diesen Reason und nicht `under_1_minute`. In Lab 2 wurde Zeile 2 nicht abgezogen. |
| 5 | `over_180_minutes` | Dauer > 180 min | 3,554 | 3,554 | |
| 6 | `over_80_mph` | `trip_distance` / Dauer (h) > 80 mph | 992 | 992 | |
| 9 | `negotiated_fare` | `rate_code_id = 5` | 30,895 | 30,878 | −17: In Lab 2 haben wir für Zeile 9 nur die Zeilen 3–5 (Helix, unter 1 min, über 180 min) abgezogen, nicht Zeile 6. 17 Negotiated-fare-Fahrten sind schneller als 80 mph; `over_80_mph` kommt vor `negotiated_fare`, deshalb bekommen sie `over_80_mph`. |
| | **gesamt markiert** | | | **195,197** | |

*Lauf: `uv run python src/D5_ingest.py --months 2026-01 2026-02`; Regeln in `sql/21_clean_trips.sql`, first match wins in der
Reihenfolge der Tabelle.*

- `count(clean.trips)` = 7,202,400, `count(staging.trips)` = 7,202,400; `count(clean.trips_model)` = 7,007,203 (= 7,202,400 − 195,197)
- **One reason or several, label quality or scope** (your decision and why): Ein Reason pro Fahrt, first match wins in der
  Reihenfolge der Decision table, weil die Spalte so einfach bleibt und nicht größer wird (ein Wort statt einer Liste).
  Label-Qualität und Scope stehen in derselben Spalte `exclusion_reason`; die kleine Tabelle `clean.exclusion_reasons` sagt
  für jeden Reason, ob es Label-Qualität oder Scope ist. Das ist einfach, und der Grund ist trotzdem klar.
  Scope: `pickup_outside_months`, `negotiated_fare`; Label-Qualität: `vendor_helix`, `under_1_minute`, `over_180_minutes`, `over_80_mph`.

## Snapshots

| Snapshot ID | Commit message | What changed | Rows in `clean.trips_model` |
|---|---|---|---|
| 0 | – | von DuckLake beim ersten `ATTACH` angelegt (Schema `main`), noch keine Tabellen | – |
| 1 | load 2026-01: Lab-3-Regeln auf Januar | `clean.exclusion_reasons`, `clean.trips` (3,765,161 Fahrten aus den Januar-Dateien) und `clean.trips_model` angelegt | 3,660,517 |
| 2 | append 2026-02: Februar dazu | alle drei neu gebaut aus den Januar- und Februar-Dateien (`clean.trips`: 7,202,400 Fahrten) | 7,007,203 |

*Gebaut im Lab-Container am 2026-11-17 mit `src/D5_ingest.py --months 2026-01 --commit-message …` und danach
`--months 2026-01 2026-02 --commit-message …`; Liste aus `FROM lake.snapshots()`.*

Markierte Fahrten je Reason in beiden Snapshots:

| `exclusion_reason` | Snapshot 1 (nur Januar-Dateien) | Snapshot 2 (Januar und Februar) |
|---|---|---|
| `pickup_outside_months` | 29 | 17 |
| `vendor_helix` | 44,705 | 84,946 |
| `under_1_minute` | 40,265 | 74,810 |
| `over_180_minutes` | 1,891 | 3,554 |
| `over_80_mph` | 492 | 992 |
| `negotiated_fare` | 17,262 | 30,878 |

- **Hypothesis** (what `clean.trips` looks like at the first snapshot): `clean.trips` hat 7,202,400 Fahrten, es gibt darin auch
  Fahrten mit Pickup im Februar, und `pickup_outside_months` markiert 17 Fahrten.
- **Check:** `FROM lake.clean.trips AT (VERSION => 1)`: 3,765,161 Fahrten, davon 19 mit Pickup ab dem 2026-02-01,
  `pickup_outside_months` = 29.
- **Finding:** Die Hypothese stimmt nur teilweise. Snapshot 1 hat nicht 7,202,400, sondern 3,765,161 Fahrten, weil nur die
  Januar-Dateien geladen wurden; das ist ungefähr die Hälfte. Es gibt darin tatsächlich Fahrten mit Pickup im Februar, aber nur 19:
  Die Januar-Dateien enthalten selbst 19 Fahrten vom 1. Februar (18 green, 1 yellow, alle vendor 2, über den ganzen Tag verteilt).
  Vermutlich hat vendor 2 sie in die falsche Monatsdatei geschickt. `pickup_outside_months` ist in Snapshot 1 nicht 17, sondern 29,
  weil die Regel von den geladenen Monaten abhängt: 10 Fahrten aus dem Dezember plus diese 19 Februar-Fahrten (Februar war noch
  nicht geladen). In Snapshot 2 ist der Februar geladen, die 19 Fahrten sind nicht mehr „außerhalb“, dafür kommen 7 Fahrten vom
  1. März aus den Februar-Dateien dazu: 10 + 7 = 17.

## Splits

| Split | Trips in `clean.trips` | Trips in `clean.trips_model` | yellow | green |
|---|---|---|---|---|
| train | | | | |
| validation | | | | |
| test | | | | |

### Development sample

| Pickup borough | Full train split (%) | Development sample (%) | `LIMIT` (%) |
|---|---|---|---|
| Manhattan | | | |
| ... | | | |

**Finding:**

## Run 1 — the current rule

- **Hypothesis:**
- Run ID, snapshot ID, git commit:

| Slice | N | MAE (min) |
|---|---|---|
| all validation trips | | |
| Manhattan | | |
| ... | | |
| yellow / green | | |
| Flex Fare / other | | |

**Finding:**

## Audit drill (R5)

- **Rule change and reason:**
- **Run 2** (snapshot, overall validation MAE):
- **Rebuilding run 1** (the query you used):

```sql
```

- Run 1 recorded MAE: … · rebuilt MAE: …
- **Hypothesis and answer: could the Lab 2 warehouse have done this?**

## Interpretation

What did this lab change about how far you trust your number for the current rule? Use chapter-4 terms
(sampling, selection bias, label quality, lineage, splits, versioning).
