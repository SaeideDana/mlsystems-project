# Lab 4 report — Features that exist at booking time

Numbers, tables and queries may be transferred by the agent (ask it to). Findings and decisions are written by you.
Instructions: [labs/lab4.md](../labs/lab4.md) · your feature table: [docs/design/lab4.md](../docs/design/lab4.md) ·
splits and run 1: [reports/lab3.md](lab3.md)

## New data (Step 1)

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

  | Split | alle Fahrten vorher (ohne Dezember) | alle Fahrten nachher (mit Dezember) | Differenz | Modell-Fahrten vorher (ohne Flag, ohne Dezember) | Modell-Fahrten nachher (ohne Flag, mit Dezember) | Differenz |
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

**Warum gibt es kein Wetter für Dezember?** Das Wetter ist ein Feature der einzelnen Fahrt: Es wird über die Pickup-Stunde mit der Fahrt verbunden. Die
Dezember-Fahrten liegen in keinem Split und stehen nicht in der Feature-Tabelle. Sie dienen nur als History für die
Statistiken der Januar-Fahrten (z. B. `zone_pair_median`), und diese Statistiken benutzen kein Wetter. Deshalb lädt
`src/weather_etl.py` nur das Wetter für Januar und Februar.

**Buch (*Designing ML Systems*):** Chapter 3 (ETL) und Chapter 5 (point-in-time correctness).

Angefragt ist bei Open-Meteo das Wetter für den Central Park (40.7812, −73.9665). Die API hat aber nicht für jeden genauen
Punkt eigene Daten: Sie teilt die Erde in ein Gitter ein und liefert die Werte eines nahe gelegenen Gitterpunkts.

Gitterpunkt laut API (angefragt: 40.7812, −73.9665):

| Source | Breite | Länge | Höhe (m) |
|---|---:|---:|---:|
| observed | 40.808 | −74.020 | 33 |
| forecast | 40.789 | −73.966 | 33 |

- **Alignment check** (wettest hour in February vs. the same hour a week earlier: trips, median speed):

  | Stunde (Ortszeit) | Niederschlag observed (mm) | Niederschlag forecast (mm) | Schnee observed (cm) | Schnee forecast (cm) | Modell-Fahrten | Median-Geschwindigkeit |
  |---|---:|---:|---:|---:|---:|---:|
  | 2026-02-23 08:00 (nasseste Stunde im Februar, observed) | 2.7 | 2.9 | 1.89 | 1.40 | 394 | 11.37 mph (18.30 km/h) |
  | 2026-02-16 08:00 (eine Woche vorher, **Feiertag**: Washington's Birthday) | 0.0 | 0.0 | 0.0 | 0.0 | 2,503 | 11.65 mph (18.75 km/h) |
  | 2026-02-09 08:00 (zwei Wochen vorher, kein Feiertag) | 0.0 | 0.0 | 0.0 | 0.0 | 6,893 | 8.19 mph (13.18 km/h) |

  Fahrten = `lake.clean.trips` ohne `exclusion_reason` mit Pickup in dieser Stunde; Geschwindigkeit =
  `trip_distance / (duration_min / 60)`. Die Stunden am 23. und 16. Februar liegen im test-Split (nur Fahrten und
  Geschwindigkeiten, keine Modellfehler), die am 9. Februar in validation. Die Zeile vom 9. Februar wurde später ergänzt
  (berechnet auf der Test-Lake, die für den 23. und 16. Februar dieselben Zahlen liefert, `src/check_lab4_step1.py`, Teil D).
  - *Finding:* Gegenüber dem 9. Februar ist die Zahl der Fahrten gesunken (394 statt 6,893) und die Geschwindigkeit
    gestiegen (11.37 statt 8.19 mph), weil die Straßen leer waren.
    Diese Prüfung allein kann nicht beweisen, dass die Stunden richtig zugeordnet sind, weil es zwei Zeiten gibt
    (GMT und New Yorker Ortszeit).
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

## Feature table (Step 2)

Beim Bauen der Features ist keine Fahrt verloren gegangen und keine doppelt vorgekommen: In jedem Split ist die Zahl der
Zeilen vorher und nachher gleich.

| Split | Rows in `clean.trips_model` | Rows in the feature table |
|---|---|---|
| train | 3,657,774 | 3,657,774 |
| validation | 1,801,028 | 1,801,028 |
| test | 1,543,200 | 1,543,200 |

Gebaut mit `uv run python src/build_features.py --commit-message "build features: 13 booking-time features ..."` →
`lake.features.trips`, **Snapshot 9**. SQL: `sql/40_feature_history.sql` (Statistiken aus dem Vormonat),
`sql/41_features_trips.sql` (explizite Spaltenliste). Die Feature-Tabelle enthält 13 Features, das Label `duration_min`,
`split` und die Slices `pickup_borough`, `service_type`, `fahrtart`, `zone_pair_level`.

- NULLs per feature and split: **0** für alle 13 Features in train, validation und test (Ausgabe von
  `src/build_features.py`, Funktion `check_nulls()`: `count(*) FILTER (WHERE <feature> IS NULL)` je Split).

  | Feature | train | validation | test |
  |---|---:|---:|---:|
  | `hour_of_day`, `day_of_week`, `is_rush_hour`, `is_federal_holiday`, `is_school_break` | 0 | 0 | 0 |
  | `zone_pair_median`, `trip_distance`, `is_flex_fare` | 0 | 0 | 0 |
  | `forecast_temperature_2m`, `forecast_precipitation`, `forecast_rain`, `forecast_snowfall`, `forecast_wind_speed_10m` | 0 | 0 | 0 |

  Die Tabelle zeigt, woher der Median jeder Fahrt kommt: fast immer vom genauen Zonenpaar (99.8 %), nur selten vom
  Borough-Paar.

  Woher `zone_pair_median` kommt (Fallback-Ebene, Spalte `zone_pair_level`):

  | Split | Zonenpaar | Borough-Paar | alle Fahrten |
  |---|---:|---:|---:|
  | train (Statistik aus Dezember) | 3,650,271 | 7,494 | 9 |
  | validation (aus Januar) | 1,796,851 | 4,177 | 0 |
  | test (aus Januar) | 1,539,471 | 3,728 | 1 |

- The allow-list test: `tests/test_feature_allowlist.py` (`uv run pytest tests/test_feature_allowlist.py -v`: 4 passed).
  Er liest die Feature-Namen aus der Tabelle in `docs/design/lab4.md` und die Spalten von `lake.features.trips` und schlägt
  fehl, wenn die Tabelle eine Spalte hat, die weder in der Allow-List steht noch Label, Split oder Slice ist, wenn ein
  Feature der Allow-List fehlt, oder wenn eine Leakage-Spalte (`fare_amount`, `payment_type`, Dropoff-Zeit, ...) vorkommt.
- **Decisions** (rush hour, holiday calendars, fallback for unseen pairs, Flex Fare, zone IDs per model) and why: siehe
  [docs/design/lab4.md](../docs/design/lab4.md), Entscheidungen 1 bis 7 mit Begründung und Evidenz. Kurz:
  - Rush hour: Stunden 15–18, Mo–Fr, nicht an `federal`-Feiertagen; weil 15 bis 18 Uhr die langsamsten und gleichzeitig die
    vollsten Stunden sind.
  - Feiertage: zwei Flags, `is_federal_holiday` und `is_school_break`, `ny_state` kein Feature; wenn wir die Schulferien
    nicht beachten, weiß das Modell nicht, welche Tage Schulferien sind. Die Rush hour fällt in den Schulferien nicht weg,
    weil die Erwachsenen zur Arbeit fahren.
  - Fallback: Zonenpaar → Borough-Paar → alle Fahrten des Vormonats; das Borough-Paar ist besser als der Median aller Fahrten.
  - Distanz: `trip_distance` als Stellvertreter für die geplante Route; optimistisch, weil das Modell die wirklich
    gefahrene Distanz schon vorher kennt.
  - Flex Fare: `is_flex_fare` (nur das Flag) ist ein Feature, weil wir mit Flex Fare arbeiten wollen.
  - Zonen-IDs: nur über `zone_pair_median`, weil One-hot nicht möglich ist und die Zonennummer ein Name ist, kein Wert.

## Runs (Step 3 und Step 4)

**Hypothesen vor Run A (Step 3, geschrieben vor dem Lauf):**
1. Der Random Forest wird sicher besser als die Regel (Run 2, 5.48 min), vielleicht um etwa 1 Minute.
2. Am meisten gewinnt vielleicht ein Borough-Slice, die Bronx, weil dort der Fehler groß ist und die Zonen groß sind.
3. Der Wald schätzt die Dauer nicht mehr zu kurz (mittlerer Fehler nicht mehr negativ), weil wir die Distanz haben.

| Run | Run ID | Snapshot | Validation MAE (min) | Manhattan | Brooklyn | Queens | Bronx | Staten Island | Flex Fare / other |
|---|---|---|---|---|---|---|---|---|---|
| rule (latest Lab 3 rule run) | 2 | 6 | 5.48 | 4.80 | 8.81 | 9.82 | 12.52 | 13.93 (201 Fahrten) | 5.01 / 5.70 |
| A (Random Forest, 13 Features) | 3 (Step 3), 4 (Step 4, mit importance) | 9 / 11 | **4.61** | 4.15 | 7.36 | 7.25 | 9.68 | 7.24 (201 Fahrten) | 4.25 / 4.78 |
| B (A + `fare_amount`) | 5 | 12 | **2.70** | 2.06 | 6.58 | 6.51 | 8.90 | 6.04 (201 Fahrten) | 3.73 / 2.21 |
| C (Median aus dem eigenen Zeitraum) | 6 | 13 | **4.18** | 3.79 | 6.09 | 6.76 | 7.64 | 4.42 (201 Fahrten) | 3.85 / 4.33 |
| D (observed statt forecast) | 7 | 14 | **4.64** | 4.17 | 7.41 | 7.37 | 9.77 | 7.26 (201 Fahrten) | 4.28 / 4.82 |

Run A: `uv run python src/train_forest.py --note "run A: Random Forest, 13 Booking-time-Features (docs/design/lab4.md)"`,
liest `lake.features.trips` in Snapshot 9; train 3,657,774 Fahrten, validation 1,801,028 Fahrten (dieselben wie in Run 2),
davon 4,177 ohne Zonenpaar im Vormonat. Gleiche Zahl auf der Test-Lake auf dem Mac (4.61): der Lauf ist reproduzierbar.

Run A gegen die Regel (Run 2), dieselben validation-Fahrten:

| Slice | N | Regel (Run 2): MAE | Run A: MAE | Differenz (min) | Regel: mittlerer Fehler | Run A: mittlerer Fehler |
|---|---:|---:|---:|---:|---:|---:|
| alle Validation-Fahrten | 1,801,028 | 5.48 | 4.61 | −0.87 | −2.83 | −2.77 |
| Manhattan | 1,551,590 | 4.80 | 4.15 | −0.65 | −2.57 | −2.64 |
| Brooklyn | 81,866 | 8.81 | 7.36 | −1.45 | −3.81 | −4.62 |
| Queens | 146,573 | 9.82 | 7.25 | −2.57 | −4.88 | −3.09 |
| Bronx | 18,654 | 12.52 | 9.68 | −2.84 | −3.69 | −2.95 |
| Staten Island | 201 | 13.93 | 7.24 | −6.69 | −9.29 | −0.56 |
| yellow | 1,781,999 | 5.48 | 4.61 | −0.87 | −2.83 | −2.78 |
| green | 19,029 | 5.56 | 4.46 | −1.10 | −3.03 | −1.85 |
| Flex Fare | 576,808 | 5.01 | 4.25 | −0.76 | −2.02 | −2.29 |
| übrige Fahrten | 1,224,220 | 5.70 | 4.78 | −0.92 | −3.21 | −3.00 |

*Mittlerer Fehler = Vorhersage − Ist (negativ = zu kurz geschätzt). Mittlerer Fehler der Regel: aus `lake.ml.run_metrics`
des gleichen Regel-Laufs auf der Test-Lake auf dem Mac (gleicher Code, gleiche Daten, gleiche MAE je Slice wie Run 2 im
Lab). Weitere Slices von Run A: N/A (121 Fahrten) 12.05, Unknown (2,016) 5.64, EWR (7) 5.22.*

**Finding Run A gegen die Regel (Step 3):**
1. Hypothese 1 war richtig: Der Random Forest ist besser als die Regel, aber um weniger als 1 Minute (5.48 → 4.61 min).
2. Hypothese 2 war richtig: Die Bronx gewinnt am meisten (12.52 → 9.68 min), weil die Zonen dort größer sind.
   Staten Island hat einen größeren Gewinn, aber nur sehr wenige Fahrten (201).
3. Hypothese 3 war falsch: Der mittlere Fehler bleibt negativ (−2.77 min). Die Distanz sagt nicht, dass der Februar
   langsamer ist als der Januar.

**Hypothesen vor den Leakage-Runs (Step 4, geschrieben vor den Läufen):**
- B (+ `fare_amount`): Die MAE wird besser, weil `fare_amount` den Verkehr und die Zeit enthält.
- C (Median aus dem eigenen Zeitraum): Wenn der Median aus dem Februar kommt, wird die MAE viel besser, weil der Februar
  langsamer war als der Januar.
- D (gemessenes Wetter): Wenn das Modell das gemessene Wetter sieht, wird es sicher besser: die MAE von D wird deutlich
  kleiner als die MAE von A (4.61).

Permutation importance, runs A and B (top features):

| Run | Feature | Importance (Zunahme der MAE in min, ± Standardabweichung) |
|---|---|---|
| A (Run 4) | `trip_distance` | 3.765 ± 0.015 |
| A | `zone_pair_median` | 2.809 ± 0.012 |
| A | `hour_of_day` | 0.778 ± 0.005 |
| A | `day_of_week` | 0.402 ± 0.002 |
| A | `is_rush_hour` | 0.120 ± 0.004 |
| A | `is_flex_fare` | 0.087 ± 0.002 |
| A | `is_federal_holiday`, `is_school_break`, `forecast_precipitation`, `forecast_rain`, `forecast_snowfall` | 0.000 ± 0.000 |
| A | `forecast_wind_speed_10m` | −0.006 ± 0.001 |
| A | `forecast_temperature_2m` | −0.109 ± 0.001 |
| B (Run 5) | **`fare_amount`** | **6.163 ± 0.016** |
| B | `trip_distance` | 1.917 ± 0.006 |
| B | `zone_pair_median` | 1.600 ± 0.003 |
| B | `is_flex_fare` | 1.243 ± 0.007 |
| B | `hour_of_day` | 0.485 ± 0.006 |
| B | `day_of_week` | 0.165 ± 0.004 |
| B | `is_rush_hour` | 0.075 ± 0.002 |
| B | `is_federal_holiday`, `is_school_break`, `forecast_precipitation`, `forecast_rain`, `forecast_snowfall` | 0.000 ± 0.000 |
| B | `forecast_wind_speed_10m` | −0.000 ± 0.000 |
| B | `forecast_temperature_2m` | −0.048 ± 0.001 |

Permutation importance: `src/train_forest.py --importance 100000`, auf einem Sample von 100,000 validation-Fahrten
(`USING SAMPLE reservoir(100000 ROWS) REPEATABLE (42)`), jede Spalte 5-mal gemischt (`random_state=42`); Wert = um wie
viele Minuten die MAE steigt, wenn die Spalte gemischt wird (negativ = MAE sinkt). Gespeichert in
`lake.ml.run_feature_importance`.

Alle Leakage-Runs gegen Run A, dieselben 1,801,028 validation-Fahrten (MAE in min; in Klammern Differenz zu A):

| Slice | A | B (+ fare) | C (eigener Zeitraum) | D (observed) |
|---|---:|---:|---:|---:|
| alle Validation-Fahrten | 4.61 | 2.70 (−1.91) | 4.18 (−0.43) | 4.64 (+0.03) |
| Manhattan | 4.15 | 2.06 (−2.09) | 3.79 (−0.36) | 4.17 (+0.02) |
| Brooklyn | 7.36 | 6.58 (−0.78) | 6.09 (−1.27) | 7.41 (+0.05) |
| Queens | 7.25 | 6.51 (−0.74) | 6.76 (−0.49) | 7.37 (+0.12) |
| Bronx | 9.68 | 8.90 (−0.78) | 7.64 (−2.04) | 9.77 (+0.09) |
| Staten Island (201 Fahrten) | 7.24 | 6.04 (−1.20) | 4.42 (−2.82) | 7.26 (+0.02) |
| yellow | 4.61 | 2.70 (−1.91) | 4.18 (−0.43) | 4.64 (+0.03) |
| green | 4.46 | 2.56 (−1.90) | 4.19 (−0.27) | 4.55 (+0.09) |
| Flex Fare | 4.25 | 3.73 (−0.52) | 3.85 (−0.40) | 4.28 (+0.03) |
| übrige Fahrten | 4.78 | 2.21 (−2.57) | 4.33 (−0.45) | 4.82 (+0.04) |
| **mittlerer Fehler (alle)** | −2.77 | −1.07 | −1.03 | −2.66 |

Runs: `src/train_forest.py --table lake.leakage.trips_fare` (B), `--table lake.leakage.trips_own_period_median` (C),
`--table lake.leakage.trips_observed_weather` (D); Tabellen gebaut mit `src/build_leakage.py` (Snapshot 11; jede Tabelle
unterscheidet sich von `lake.features.trips` nur in der einen Änderung, geprüft). Snapshot = Snapshot, den der Run gelesen
hat (jeder Run-Datensatz ist ein eigener Snapshot). Run C: 0 Fahrten ohne Zonenpaar (im eigenen Zeitraum hat jedes Paar
mindestens die Fahrt selbst). Run D, Zeile Flex Fare (in der Lab-Ausgabe abgeschnitten): aus demselben Lauf auf der
Test-Lake auf dem Mac, alle übrigen Zahlen dort identisch (4.64).

**Findings** (every gap compared with run A, overall and per slice, explained; which run would QuoteCab regret in production?):

- **B (+ `fare_amount`, 4.61 → 2.70 min):** Bei den übrigen Fahrten (Taxameter) wird die MAE viel besser (4.78 → 2.21),
  bei Flex Fare nur wenig (4.25 → 3.73), weil bei Flex Fare der Preis gleich am Anfang gezeigt wird und sich mit der Zeit
  nicht ändert.
- **C (Median aus dem eigenen Zeitraum, 4.61 → 4.18 min):** Der Median kommt aus demselben Zeitraum wie die Fahrt.
  Am meisten gewinnen Bronx (9.68 → 7.64) und Staten Island (7.24 → 4.42), weil dort pro Zonenpaar nur wenige Fahrten
  liegen: dann ist der Median nah an der Dauer der Fahrt selbst.
- **D (gemessenes Wetter, 4.61 → 4.64 min):** Die Hypothese war falsch: D ist nicht besser, sondern ein wenig schlechter.
  Das Modell lernt aus dem Wetter nicht viel; ob gemessen oder vorhergesagt, macht kaum einen Unterschied. (Wetter je
  Zeitraum, `staging.weather_hourly`: in validation, 1.–14. Februar, sagt die Vorhersage 0 Stunden mit Schnee oder Regen
  voraus, gemessen 11 Stunden Schnee mit zusammen 1.0 cm; in train, Januar, 33 Stunden Schnee laut Vorhersage.)
- **Permutation importance von `is_federal_holiday` und `is_school_break` = 0:** Zwischen dem 1. und 14. Februar gibt es
  keinen Feiertag und keine Schulferien.
- **Welchen Run würde QuoteCab im Betrieb bereuen?** Run B, um 1.91 min (2.70 auf validation, im Betrieb aber nur
  4.61 wie Run A, weil `fare_amount` bei der Buchung nicht bekannt ist).
- **Welchen Leak hätten wir ohne Run A daneben nicht bemerkt?** Run C, weil 4.18 min vernünftig aussieht und nicht
  auffällig ist.

## Features of your own (Step 5)

| Run | Feature (built from) | Why it should help | Run ID | Validation MAE (min) | Gain vs. A | Slice that gains most |
|---|---|---|---|---|---|---|
| E1 | `zone_pair_hour_median` (Median-Dauer je Zonenpaar und Tageszeit-Spanne, Vormonat) | Weil wir die Uhrzeit brauchen | 8 | 4.60 | −0.01 | Brooklyn (7.36 → 7.31) |
| E2 | `zone_pair_median_speed` (Median-Geschwindigkeit je Zonenpaar, Vormonat) | Aus Distanz und Ein- und Aussteigezeit der früheren Fahrten kann man die Geschwindigkeit berechnen und für spätere Vorhersagen benutzen | 9 | **4.53** | **−0.08** | Brooklyn (7.36 → 7.19); Staten Island 7.24 → 6.82 (201 Fahrten) |
| E3 | `zone_pair_trip_count` (Anzahl Fahrten je Zonenpaar, Vormonat) | Bei vielen Fahrten ist der Einfluss kleiner, bei wenigen Fahrten sehr groß | 10 | 4.60 | −0.01 | Bronx (9.68 → 9.16) |

Gebaut mit `uv run python src/build_features.py --commit-message "build features: + 3 eigene Features aus Step 5 ..."`
(Snapshot 16; 16 Features, 0 NULLs, die 13 Features von Run A unverändert). Jeder Run = die 13 Features von Run A plus
genau ein neues Feature (`src/train_forest.py --features "$A,<feature>"`), gleiche Einstellungen, dieselben
1,801,028 validation-Fahrten. Run A = Run 3/4 (4.61). Gelesene Snapshots: E1 16, E2 17, E3 18.
Hypothese vor den Läufen: keine geschrieben.

MAE je Slice (min), in Klammern Differenz zu Run A:

| Slice | A | E1 (+ hour median) | E2 (+ median speed) | E3 (+ trip count) |
|---|---:|---:|---:|---:|
| alle Validation-Fahrten | 4.61 | 4.60 (−0.01) | 4.53 (−0.08) | 4.60 (−0.01) |
| Manhattan | 4.15 | 4.13 (−0.02) | 4.08 (−0.07) | 4.14 (−0.01) |
| Brooklyn | 7.36 | 7.31 (−0.05) | 7.19 (−0.17) | 6.89 (−0.47) |
| Queens | 7.25 | 7.34 (+0.09) | 7.15 (−0.10) | 7.65 (+0.40) |
| Bronx | 9.68 | 9.79 (+0.11) | 9.56 (−0.12) | 9.16 (−0.52) |
| Staten Island (201 Fahrten) | 7.24 | 7.39 (+0.15) | 6.82 (−0.42) | 7.24 (0.00) |
| yellow | 4.61 | 4.60 (−0.01) | 4.53 (−0.08) | 4.60 (−0.01) |
| green | 4.46 | 4.46 (0.00) | 4.38 (−0.08) | 4.51 (+0.05) |
| Flex Fare | 4.25 | 4.25 (0.00) | 4.16 (−0.09) | 4.22 (−0.03) |
| übrige Fahrten | 4.78 | 4.76 (−0.02) | 4.70 (−0.08) | 4.78 (0.00) |
| **mittlerer Fehler (alle)** | −2.77 | −2.78 | −2.83 | −2.71 |

*Hinweis zu E3: Bronx (−0.52) und Brooklyn (−0.47) gewinnen, Queens wird schlechter (+0.40); insgesamt bleibt fast
nichts übrig (−0.01).*

**Findings** (why did each feature help or not? which would you keep for QuoteCab?):

1. **E1 (`zone_pair_hour_median`, −0.01 min):** hilft kaum, weil das Modell `hour_of_day` schon hatte.
2. **E2 (`zone_pair_median_speed`, −0.08 min, alle Slices besser):** hilft am meisten, weil das Modell jetzt den Wert der
   Geschwindigkeit hat.
3. **E3 (`zone_pair_trip_count`, −0.01 min):** bei wenigen Fahrten ist der Einfluss groß: die Bronx wird viel besser
   (9.68 → 9.16). Insgesamt bleibt fast nichts übrig, weil Queens schlechter wird (7.25 → 7.65).
4. **Für QuoteCab behalten wir E2** (`zone_pair_median_speed`).

## What validation can judge (Step 6)

| | train | validation | test |
|---|---|---|---|
| federal holiday days | 2 (1. und 19. Januar) | **0** | 1 (16. Februar) |
| school break days | 3 (1., 2., 19. Januar) | **0** | 5 (16.–20. Februar) |
| share of trips on zone pairs without trips in the month before | 0.21 % (7,503) | 0.23 % (4,177) | 0.24 % (3,729) |
| hours with snowfall (forecast / observed) | 33 / 63 | **0** / 11 | 39 / 44 |
| hours with precipitation (forecast / observed) | 44 / 84 | **0** / 13 | 51 / 72 |
| temperature range, forecast (°C) | −14.5 bis 11.0 | **−16.5** bis 8.3 | −6.9 bis 11.5 |

Notebook `notebooks/lab4_features.ipynb`, Zelle V1 (Split-Zeiträume aus `lake.clean.splits`; Feiertage aus `raw.holidays`;
ungesehenes Paar = `zone_pair_level` nicht `zone_pair` in `lake.features.trips`; Wetter-Stunden aus `staging.weather_hourly`
mit `snowfall > 0` bzw. `precipitation > 0`). Für test nur Zählungen, keine Fehler. Zusammenhang mit Step 4: die
permutation importance von `is_federal_holiday`, `is_school_break`, `forecast_precipitation`, `forecast_rain` und
`forecast_snowfall` ist in validation 0.000 (Runs A und B).

**Finding:**
1. Validation kann die Feiertage (`is_federal_holiday`, `is_school_break`) und Schnee und Niederschlag
   (`forecast_snowfall`, `forecast_rain`, `forecast_precipitation`) nicht beurteilen: in validation gibt es keinen
   Feiertag und laut Vorhersage keine Stunde mit Schnee oder Niederschlag.
2. Beurteilen kann validation die Fahrten mit ungesehenem Zonenpaar (Fallback; Anteil wie in train und test, etwa 0.2 %)
   und die Temperatur (Vorhersage).
3. Validation kann Feiertage und Wetter nicht beurteilen.
4. Für QuoteCab ist es besser, sich auf die Temperatur zu stützen als auf den Schnee, weil validation die Temperatur
   sieht, den Schnee aber nicht.

## Interpretation

Which of your features would you defend in front of the regulator, and which would you drop? Use chapter-5 terms
(booking time, data leakage, point-in-time, statistics from the past only, feature importance, generalization).

**Verteidigen** würden wir die Zeit-Features und `zone_pair_median` mit unserem eigenen Feature `zone_pair_median_speed` (E2):

1. **`trip_distance` (Taxameter): weglassen**, weil der Stellvertreter optimistisch ist (Step 2: das Modell kennt die
   wirklich gefahrene Distanz schon vorher). Im Betrieb benutzen wir die Distanz des Kartendienstes; nur das
   `trip_distance` des Taxameters lassen wir weg, weil es ein optimistischer Stellvertreter ist.
2. **`zone_pair_median` und `zone_pair_median_speed` (E2): verteidigen**; mit E2 werden alle Slices besser.
3. **Zeit-Features (`hour_of_day`, `day_of_week`, `is_rush_hour`): verteidigen**, weil sie bei der Eingabe, also zur
   Buchungszeit (booking time), bekannt sind. **`is_flex_fare`: weglassen**, weil wir viele Daten verlieren, wenn wir
   die Bedingung `is_flex_fare` prüfen wollen.
4. **Feiertage und Wetter: weglassen**, weil wir sie in validation nicht haben: validation kann sie nicht beurteilen.
5. **E1 (`zone_pair_hour_median`) und E3 (`zone_pair_trip_count`): nicht behalten**, weil sie nicht geholfen haben.
6. **Leakage-Spalten (`fare_amount`, Median aus dem eigenen Zeitraum, gemessenes Wetter): nie**, weil sie manchmal
   falsch gute Ergebnisse zeigen (data leakage).
