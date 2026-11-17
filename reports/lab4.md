# Lab 4 report — Features that exist at booking time

Numbers, tables and queries may be transferred by the agent (ask it to). Findings and decisions are written by you.
Instructions: [labs/lab4.md](../labs/lab4.md) · your feature table: [docs/design/lab4.md](../docs/design/lab4.md) ·
splits and run 1: [reports/lab3.md](lab3.md)

## New data

- **December as history:** rows loaded, rows per split before and after (and how many trips joined train):
  - *Hypothese (vor dem Laden):* train wird größer, weil in den Dezember-Dateien auch einige Fahrten mit Pickup im Januar liegen.
  - Geladen mit `uv run python src/D5_ingest.py --commit-message "load 2025-12 as history: ..."` → **Snapshot 8**
    (Snapshots 0 bis 7 aus Lab 3 bleiben lesbar). Zahlen aus `uv run python src/check_lab4_step1.py --before 7`
    (vorher = Snapshot 7, nachher = Snapshot 8).

  Zeilen in den Dezember-Dateien, nach Pickup-Monat (direkt aus den Parquet-Dateien):

  | Datei | Pickup-Monat | Fahrten |
  |---|---|---:|
  | green 2025-12 | 2008-12 | 1 |
  | green 2025-12 | 2025-11 | 11 |
  | green 2025-12 | **2025-12** | 48,210 |
  | green 2025-12 | **2026-01** | **14** |
  | yellow 2025-12 | 2025-11 | 9 |
  | yellow 2025-12 | **2025-12** | 4,304,997 |
  | **Summe** | | **4,353,242** |

  Fahrten je Split, vorher (Snapshot 7) und nachher (Snapshot 8):

  | Split | alle Fahrten vorher | alle Fahrten nachher | Differenz | Modell-Fahrten vorher | Modell-Fahrten nachher | Differenz |
  |---|---:|---:|---:|---:|---:|---:|
  | train | 3,765,152 | 3,765,166 | **+14** | 3,657,760 | 3,657,774 | **+14** |
  | validation | 1,851,739 | 1,851,739 | 0 | 1,801,028 | 1,801,028 | 0 |
  | test | 1,585,492 | 1,585,492 | 0 | 1,543,200 | 1,543,200 | 0 |
  | kein Split (Dezember und Rest) | 17 | 4,353,245 | +4,353,228 | 0 | 4,215,421 | +4,215,421 |

  Markierte Fahrten je `exclusion_reason`, vorher (2 Monate) und nachher (3 Monate):

  | `exclusion_reason` | vorher | nachher | Differenz |
  |---|---:|---:|---:|
  | (Modell-Fahrt, kein Grund) | 7,001,988 | 11,217,423 | +4,215,435 |
  | `pickup_outside_months` | 17 | 28 | +11 |
  | `vendor_helix` | 84,946 | 142,362 | +57,416 |
  | `under_1_minute` | 74,810 | 124,027 | +49,217 |
  | `over_120_minutes` | 8,842 | 15,118 | +6,276 |
  | `over_80_mph` | 992 | 1,688 | +696 |
  | `negotiated_fare` | 30,805 | 54,996 | +24,191 |

  `lake.clean.trips` nach Pickup-Monat (Snapshot 8): 2008-12: 1 · 2025-11: 20 · 2025-12: 4,353,217 · 2026-01: 3,765,166 ·
  2026-02: 3,437,231 · 2026-03: 7. Summe 11,555,642 = `staging.trips` (nichts gelöscht).
  - *Finding:* Die Hypothese war richtig: train ist um 14 Fahrten größer geworden. Nur train hat sich verändert, weil
    validation und test aus dem Februar sind, und die Dezember-Dateien enthalten keine Fahrten aus dem Februar.

### Weather and holidays

| Source | Hours | Hours with NULLs | First hour | Last hour |
|---|---|---|---|---|
| observed | 1,416 (von 1,440 GMT-Stunden) | 0 | 2026-01-01 00:00 | 2026-02-28 23:00 |
| forecast | 1,416 (von 1,440 GMT-Stunden) | 0 | 2026-01-01 00:00 | 2026-02-28 23:00 |

Stunden in New Yorker Ortszeit (`staging.weather_hourly`, 59 Tage × 24 = 1,416); jede Ortszeit-Stunde kommt genau einmal vor.
Die übrigen 24 GMT-Stunden fallen auf den 31. Dezember abends (5) und den 1. März (19). Variablen: `temperature_2m`,
`precipitation`, `rain`, `snowfall`, `wind_speed_10m`. `raw.holidays`: 33 Tage (federal 11, ny_state 2, nyc_schools 20;
nyc_schools reicht nur bis 2026-06-19).

Gitterpunkt laut API (angefragt: 40.7812, −73.9665):

| Source | Breite | Länge | Höhe (m) |
|---|---:|---:|---:|
| observed | 40.808 | −74.020 | 33 |
| forecast | 40.789 | −73.966 | 33 |

- **Alignment check** (wettest hour in February vs. the same hour a week earlier: trips, median speed):

  | Stunde (Ortszeit) | Niederschlag observed (mm) | Niederschlag forecast (mm) | Schnee observed (cm) | Modell-Fahrten | Median-Geschwindigkeit |
  |---|---:|---:|---:|---:|---:|
  | 2026-02-23 08:00 (nasseste Stunde im Februar, observed) | 2.7 | 2.9 | 1.89 | 394 | 11.37 mph (18.30 km/h) |
  | 2026-02-16 08:00 (eine Woche vorher) | 0.0 | 0.0 | 0.0 | 2,503 | 11.65 mph (18.75 km/h) |

  Fahrten = `lake.clean.trips` ohne `exclusion_reason` mit Pickup in dieser Stunde; Geschwindigkeit =
  `trip_distance / (duration_min / 60)`. Beide Stunden liegen im test-Split: gezählt werden nur Fahrten und
  Geschwindigkeiten, keine Modellfehler.
  - *Finding:* In der nassesten Stunde ist die Zahl der Fahrten gesunken (394 statt 2,503 eine Woche vorher).
    Die Geschwindigkeit hat sich kaum verändert, weil weniger Autos auf den Straßen waren.
    Der Rückgang der Fahrten liegt genau in der Stunde mit dem meisten Niederschlag: Wetter- und Fahrtstunden passen
    zusammen (die Umrechnung von GMT in New Yorker Ortszeit stimmt).
- **February 23** (what does the weather say?):
  - *Hypothese (vor dem Blick auf die Daten):* Das Wetter war an diesem Tag sehr schlecht.

  | Tag | Wochentag | Fahrten | Schnee obs. (cm) | Schnee fc. (cm) | Niederschlag obs. (mm) | Niederschlag fc. (mm) | Tiefsttemperatur obs. (°C) | max. Wind obs. (km/h) |
  |---|---|---:|---:|---:|---:|---:|---:|---:|
  | 2026-02-16 | Mo | 87,624 | 1.0 | 1.3 | 1.4 | 2.6 | −2.2 | 13.0 |
  | 2026-02-17 | Di | 107,401 | 0.0 | 0.0 | 0.0 | 0.0 | 0.4 | 11.6 |
  | 2026-02-18 | Mi | 122,911 | 0.0 | 0.0 | 2.8 | 1.6 | 0.1 | 9.8 |
  | 2026-02-19 | Do | 127,375 | 0.0 | 0.0 | 0.0 | 0.0 | 1.2 | 10.0 |
  | 2026-02-20 | Fr | 131,029 | 0.0 | 0.0 | 7.9 | 9.8 | 0.7 | 13.9 |
  | 2026-02-21 | Sa | 137,275 | 0.0 | 0.0 | 0.1 | 0.0 | −0.4 | 11.3 |
  | 2026-02-22 | So | 86,389 | 9.2 | 9.6 | 14.7 | 20.7 | −0.6 | 26.5 |
  | **2026-02-23** | **Mo** | **26,185** | **12.9** | **13.0** | **18.4** | **26.4** | **−2.3** | **31.9** |
  | 2026-02-24 | Di | 105,616 | 0.0 | 0.0 | 0.0 | 0.0 | −12.3 | 17.4 |
  | 2026-02-25 | Mi | 124,463 | 1.5 | 0.9 | 3.1 | 2.0 | −11.2 | 13.5 |
  | 2026-02-26 | Do | 134,799 | 0.0 | 0.0 | 0.0 | 0.0 | −3.6 | 13.5 |
  | 2026-02-27 | Fr | 140,679 | 0.0 | 0.0 | 0.0 | 0.0 | −8.7 | 11.5 |

  Fahrten = alle Fahrten in `lake.clean.trips` (auch markierte) mit Pickup an diesem Tag (Ortszeit); Wetter = Summe
  bzw. Minimum/Maximum der Ortszeit-Stunden des Tages (`staging.weather_hourly`).
  - *Finding:* Die Hypothese war richtig: Das Wetter war an diesem Tag verschneit. In der Tabelle sind observed und forecast fast gleich, also hat
    die Vorhersage diesen Schnee schon vorher vorhergesagt.
- **Why ETL for the weather, not ELT:** Das Wetter hat nur wenige Zeilen, darum lässt es sich leicht (in Python) umwandeln.
  Und weil wir die Fahrtdaten als Parquet bekommen (schon als Tabelle), ist es besser, das Wetter in dieselbe Form zu
  bringen wie unsere Fahrtdaten. Die Original-Antwort in `data/raw/weather/` bleibt unverändert, für ein Audit.

## Feature table

| Split | Rows in `clean.trips_model` | Rows in the feature table |
|---|---|---|
| train | | |
| validation | | |
| test | | |

- NULLs per feature and split (table or link to the query):
- The allow-list test (file, and what it checks):
- **Decisions** (rush hour, holiday calendars, fallback for unseen pairs, Flex Fare, zone IDs per model) and why:

## Runs

| Run | Run ID | Snapshot | Validation MAE (min) | Manhattan | Brooklyn | Queens | Bronx | Staten Island | Flex Fare / other |
|---|---|---|---|---|---|---|---|---|---|
| rule (latest Lab 3 rule run) | | | | | | | | | |
| A | | | | | | | | | |
| B | | | | | | | | | |
| C | | | | | | | | | |
| D | | | | | | | | | |

Permutation importance, runs A and B (top features):

| Run | Feature | Importance |
|---|---|---|
| | | |

**Findings** (every gap compared with run A, overall and per slice, explained; which run would QuoteCab regret in production?):

## Features of your own

| Run | Feature (built from) | Why it should help | Run ID | Validation MAE (min) | Gain vs. A | Slice that gains most |
|---|---|---|---|---|---|---|
| E1 | | | | | | |

**Findings** (why did each feature help or not? which would you keep for QuoteCab?):

## What validation can judge

| | train | validation | test |
|---|---|---|---|
| federal holiday days | | | |
| school break days | | | |
| share of trips on zone pairs without trips in the month before | | | |
| hours with snowfall | | | |

**Finding:**

## Interpretation

Which of your features would you defend in front of the regulator, and which would you drop? Use chapter-5 terms
(booking time, data leakage, point-in-time, statistics from the past only, feature importance, generalization).
