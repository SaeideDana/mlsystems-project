# Lab 6 report — QuoteCab goes live

Numbers, tables and queries may be transferred by the agent (ask it to). Findings and decisions are written by you.
Instructions: [labs/lab6.md](../labs/lab6.md) · your design: [docs/design/lab6.md](../docs/design/lab6.md) ·
your recommendation: [reports/lab5.md](lab5.md)

## The test split, once

| | Run ID | Validation MAE | Test MAE | Signed error (test) | Manhattan | Brooklyn | Queens | Bronx | Staten Island | Flex Fare / other |
|---|---|---|---|---|---|---|---|---|---|---|
| your model (Lab 5): H0m | 17 (test-Run 18) | 4.6703 (optimistisch) | **3.6811** | −1.73 | 3.20 | 6.60 | 6.10 | 8.63 | 7.37 (177) | 3.52 / 3.75 |
| random forest, run A (untuned) | 11 (test-Run 19) | 4.6105 | **3.6377** | −1.63 | 3.15 | 6.52 | 6.12 | 8.80 | 7.46 (177) | 3.43 / 3.72 |
| rule | 2 (test-Run 20) | 5.4774 | **4.4205** | −1.17 | 3.80 | 7.81 | 7.69 | 11.52 | 14.01 (177) | 4.21 / 4.51 |
| gain over the rule: your model | | 0.8071 | 0.7394 | | 0.60 | 1.21 | 1.59 | 2.89 | 6.64 | 0.69 / 0.76 |
| gain over the rule: forest | | 0.8669 | 0.7828 | | 0.65 | 1.29 | 1.57 | 2.72 | 6.55 | 0.78 / 0.79 |

MAE in Minuten. Slices und Signed error (Vorhersage − Ist, negativ = zu kurz) auf test; gain = MAE der Regel − MAE des
Modells (positiv = Modell besser), gesamt mit 4 Stellen, je Slice aus den gerundeten Werten. Alle drei auf denselben
1,543,200 test-Fahrten (15.–28. Februar; geprüft: Anzahl, Summe Dauer, Summe Distanz). Lauf:
`uv run python src/eval_test.py --model-runs 17,11 --rule-run 2` im Lab-Container, einmal; Modelle aus ihren Dateien
(kein neuer Fit), H0m mit den Features aus Snapshot 87, der Wald aus Snapshot 19; die Regel mit ihren Medianen aus
Snapshot 6 (Kontrolle auf validation: 5.4773732465 min = Run 2). Aufgezeichnet als Runs 18, 19, 20
(`lake.ml.runs`, `eval_split = 'test'`), Mediane in `lake.ml.rule_medians`. Weitere Slices auf test: H0m EWR 11.72
(9 Fahrten), N/A 11.34 (135), Unknown 4.80 (1,522); green 3.75 / yellow 3.68. Wald: EWR 12.61, N/A 10.66, Unknown 4.71;
green 3.71 / yellow 3.64. Regel: EWR 21.58, N/A 13.96, Unknown 8.83; green 4.59 / yellow 4.42.

Änderung validation → test: H0m −0.9892 min, Wald −0.9728 min, Regel −1.0569 min.

- Your expectation from Lab 5 (copy it here): In Lab 5 nur für H2: „Die test-MAE von H2 wird **höher** als 4.7782 min."
  Für die drei ausgewerteten Modelle geschrieben in Lab 6, **vor** dem Öffnen des test-Splits
  ([docs/design/lab6.md](../docs/design/lab6.md)): H0m **höher** als 4.67, Random Forest A **höher** als 4.61, Regel
  **höher** als 5.48 (Feiertage und Schnee im test-Zeitraum; eine Änderung der Regel liegt am Zeitraum, nicht am
  Modell); H0m ändert sich am meisten.

**Findings** (higher or lower than expected, and why; what the rule's change tells you; is the split spent now?):

1. **Die Erwartung war falsch:** test ist für alle drei Modelle **niedriger** als validation (H0m 3.68 statt 4.67,
   Wald 3.64 statt 4.61, Regel 4.42 statt 5.48). Erklärung (nach dem Öffnen geschrieben): In der zweiten Februarhälfte
   gab es wie im Januar Feiertage und Schnee; der test-Zeitraum ist dem Januar (train) darum ähnlicher als validation.
2. **Mit validation ausgewählt wurde H0m**; die Einstellungen des Waldes A waren fest (Lab 4). Gewinn über die Regel:
   H0m 0.81 → 0.74 min, Wald 0.87 → 0.78 min. Der Gewinn über die Regel misst die Optimismus-Frage besser als die MAE,
   weil die MAE für alle Modelle sinkt (auch für die Regel). Ein Optimismus durch die Auswahl von H0m ist nicht zu
   sehen: der Gewinn von H0m sinkt nicht stärker als der des Waldes (0.07 gegen 0.08 min).
3. **Wir wechseln nicht zum Wald**, obwohl er auf test etwas besser ist (3.64 statt 3.68), weil die Regel des Labs das
   verbietet und test jetzt schon gesehene Daten sind.
4. **Die nächste ehrliche Zahl** kommt aus den echten Quotes im Betrieb (Step 7, Quote-Log): nach jeder Fahrt ist die
   echte Dauer bekannt.

## Registry and R5

- Registry row of the serving model (run, file hash, feature snapshot, status, since):

  | deployment_id | run | Modell | Modelldatei | sha256 | Trainings-Snapshot | Feature-Snapshot | MAE validation | MAE test (Run) | status | serving_from |
  |---|---|---|---|---|---|---|---|---|---|---|
  | 1 | 17 (H0m) | HistGradientBoostingRegressor | `data/models/run_17.joblib` | `049898b701f9973be69aa69a0033261d4c1e8385783ff4fce982c69c57f021a9` | 87 | 92 | 4.6703 | 3.6811 (18) | serving | 2026-02-15 00:00 |

  Eingetragen mit `uv run python src/register_model.py --run 17 --feature-snapshot 92 --serving-from "2026-02-15 00:00"
  --note "H0m: Empfehlung aus Lab 5 (test-Run 18), Batch-Features aus Snapshot 92"` im Lab-Container
  (`lake.ml.model_registry`); `serving_from` ist Buchungszeit des Szenarios, `serving_to` leer (dient noch).
- The query that answers "which model and which training data produced the quote for booking X on February 20?":
  [`sql/76_r5_quote_lineage.sql`](../sql/76_r5_quote_lineage.sql), ausgeführt mit
  `uv run python src/which_model.py --booking-id <X>` (Quote-Log `data/quotes.duckdb` und Lake, beide read-only):

```sql
-- Lab 6 Step 2 / Step 7, R5: Welches Modell und welche Trainingsdaten haben die Quote für eine Buchung gemacht?
-- Liest das Quote-Log (qlog = data/quotes.duckdb, read-only) und die Lake (Registry und Run-Datensatz).
-- Parameter: die booking_id (z. B. eine Buchung am 20. Februar). Ausgeführt von src/which_model.py.
-- Kette: Quote (Log) -> Deployment (Registry: Modelldatei, sha256, Feature-Snapshot, Zeitraum) -> Run (Trainings-Snapshot,
-- git commit, Daten- und Split-Definition) -> die Trainingsdaten = lake.features.trips AT (VERSION => training_snapshot).
SELECT
    q.booking_id,
    q.pickup_datetime,
    q.duration_min                           AS quoted_min,
    q.logged_at,
    d.deployment_id,
    d.status,
    d.serving_from,
    d.serving_to,
    q.pickup_datetime >= d.serving_from
      AND (d.serving_to IS NULL OR q.pickup_datetime < d.serving_to) AS in_serving_period,
    d.run_id                                 AS model_run,
    d.model,
    d.model_file,
    d.model_sha256,
    q.model_sha256 = d.model_sha256          AS same_model_file,
    d.feature_snapshot                       AS batch_feature_snapshot,
    r.snapshot_id                            AS training_snapshot,
    r.git_commit,
    r.git_dirty,
    r.data_definition,
    r.split_definition,
    r.n_train
FROM qlog.quotes AS q
JOIN lake.ml.model_registry AS d ON d.deployment_id = q.deployment_id
JOIN lake.ml.runs AS r ON r.run_id = d.run_id
WHERE q.booking_id = ?
ORDER BY q.logged_at;
```

  Ergebnis im Lab-Container für die Buchung `demo-1` (Pickup 2026-02-20 08:15, 161 → 236, 2.1 mi, Quote 12.80 min):
  Deployment 1 (`serving` seit 2026-02-15 00:00, Zeitraum passt), Run 17 (`HistGradientBoostingRegressor`),
  `data/models/run_17.joblib` mit sha256 `049898b7…c57f021a9` (gleich der Registry), Batch-Features aus Snapshot 92,
  **Trainingsdaten: `lake.features.trips` in Snapshot 87** (train 2026-01-01 bis vor 2026-02-01, 3,657,774 Fahrten),
  git commit `9907286` (nicht dirty), Einstellungen: Voreinstellung h0, `monotonic_cst` +1 für `trip_distance`.
  Befehl: `uv run python src/which_model.py --booking-id demo-1` (nach dem Stopp des Service).

## One feature definition

- Feature SQL file and what `requests` contains: [`sql/39_booking_features.sql`](../sql/39_booking_features.sql).
  `requests` hat eine Zeile je Buchung: `request_id`, `pickup_datetime` (New Yorker Ortszeit), `pickup_location_id`,
  `dropoff_location_id`, `service_type`, `trip_distance`, `fare_type` (`flex` | `meter`). Im Training ist `requests` eine
  View über die Buchungsspalten aller Modell-Fahrten (`sql/38_training_requests.sql`). Batch-Feature-Tabellen in
  `lake.features`: `history` (Statistiken des Vormonats), `calendar`, `weather_forecast`, `zones` (`sql/34` bis `sql/37`).
- Check: `features.trips` rebuilt through `requests`, identical to the previous snapshot? (rows compared, differences):
  Ja. `uv run python src/build_features.py --compare-with current --commit-message "Lab 6 Step 3: …"` im Lab-Container:
  neue Feature-Zeilen gegen `lake.features.trips` in Snapshot 91, alle 23 Spalten, 7,002,002 Zeilen, `EXCEPT ALL` in
  beide Richtungen: **0** Zeilen nur neu, **0** Zeilen nur alt. Neu gebaut als **Snapshot 92** (mit den Batch-Feature-
  Tabellen). Zeilen je Split = `clean.trips_model` (train 3,657,774, validation 1,801,028, test 1,543,200), 0 NULLs in
  allen 16 Features, Fallback-Ebenen wie in Lab 4 (test: 1,539,471 Zonenpaar, 3,728 Borough-Paar, 1 alle Fahrten).
  Kontrolle des Vergleichs (Test-Lake am Mac, nicht im Report-Lauf): ein absichtlich falsches Feature
  (`is_school_break` immer 0) gab 867,982 Unterschiede, der Lauf brach ab und schrieb nichts.

## The quote service (Step 4)

Service im Lab-Container: `OMP_NUM_THREADS=1 uv run uvicorn serve:app --app-dir src --port 8000 --root-path /proxy/8000`
(`--root-path` nur, damit die Seite `/docs` hinter dem Proxy des Lab-Containers lädt). `GET /model`: Deployment 1,
Run 17 (`HistGradientBoostingRegressor`), sha256 `049898b7…c57f021a9`, Feature-Snapshot 92, 13 Features, quotet
Buchungen von 2026-02-15 00:00 bis vor 2026-03-01 00:00.

| Buchung | Pickup | Zonen | Distanz (mi) | Quote (min) | Ankunft | echte Dauer (min) | Quote − Ist (min) |
|---|---|---|---:|---:|---|---:|---:|
| `demo-1` (erfunden) | 2026-02-20 08:15 | 161 → 236 | 2.1 | 12.80 | 08:27:48 | – | – |
| `test-sample-42` (test-Split, Flex Fare, yellow) | 2026-02-15 00:24:14 | 17 → 148 | 3.93 | 16.75 | 00:40:59 | 19.0 | −2.2 |

Befehle: `curl` an `POST /quote` und `uv run python src/quote_example.py --seed 42` (eine Fahrt aus dem test-Split mit
`reservoir(1 ROWS) REPEATABLE (42)` unter den Buchungen, die der Service annimmt).

## Skew test

**Hypothesen (vor dem Lauf):**
- H1: Etwa 27 % der Stichprobe werden angenommen (rund 420 von 1,543), weil der Service nur Flex Fare annimmt (29.6 % in
  train) und davon 8.4 % die Distanz 0 haben.
- H2: Der Skew-Test erkennt den absichtlichen Fehler (Wetter der GMT-Stunde).
- H3: Die MAE auf test wird mit dem Fehler größer. Ob man den Fehler an der MAE erkennen könnte: wissen wir nicht.

| Sample trips | Refused by the service (why) | Max difference served vs. batch (min) | Passes? |
|---|---|---|---|
| 1,544 (test, `trip_id % 1000 = 0`); angenommen 390 (25.3 %) | 1,154: 1,116 `fare_type` nicht `flex` (Taxameter-Fahrten), 38 `trip_distance` = 0 | 0.000e+00 (Median 0.000e+00); 0 Fahrten ≥ 1e-9 | **ja** |

| Bug introduced on purpose | Skew test | Test MAE with the bug |
|---|---|---|
| Wetter der GMT-Stunde statt der New Yorker Stunde (`QUOTECAB_BUG=weather_gmt`, nur im Service) | **nicht bestanden**: 361 der 390 Quotes anders, max 8.349 min, Median 0.1085 min | **3.7471** statt 3.6811 min (+0.0660); mittlerer Fehler −1.6784 statt −1.7346 min |

Läufe im Lab-Container (Deployment 1, Run 17, Feature-Snapshot 92): `uv run pytest tests/test_skew.py -s -v` und
`QUOTECAB_BUG=weather_gmt uv run pytest tests/test_skew.py -s -v`; MAE mit `uv run python src/skew_bug_mae.py --bug
weather_gmt` auf allen 1,543,200 test-Fahrten (dieselbe Feature-SQL und dieselbe `apply_bug()` wie der Service; die
richtige MAE ist 3.6811 = test-Run 18, Kontrolle bestanden). Mit dem Fehler bekommen 1,364,015 der 1,543,200
test-Fahrten (88.4 %) eine andere Quote (Median der Änderung 0.108 min, max 9.106 min).

MAE auf test je Slice (min), ohne und mit Fehler:

| Slice | N | ohne Fehler | mit Fehler |
|---|---:|---:|---:|
| Manhattan | 1,314,280 | 3.2031 | 3.2679 |
| Queens | 140,939 | 6.1000 | 6.1884 |
| Brooklyn | 70,156 | 6.6017 | 6.6520 |
| Bronx | 15,982 | 8.6278 | 8.6631 |
| Staten Island | 177 | 7.3724 | 7.4183 |
| Unknown | 1,522 | 4.8042 | 4.8815 |
| N/A | 135 | 11.3398 | 11.3000 |
| EWR | 9 | 11.7212 | 12.0732 |
| Flex Fare (`flex`) | 443,435 | 3.5192 | 3.5715 |
| übrige Fahrten (`meter`) | 1,099,765 | 3.7464 | 3.8179 |

**Finding** (could the MAE have shown you the bug?):

1. **Abgelehnte Fahrten:** Der Service hat 1,154 der 1,544 Fahrten abgelehnt (1,116 Taxameter-Fahrten, 38 mit Distanz 0).
   Das Modell hat also auch von Taxameter-Fahrten gelernt, die der Service nie quotet.
2. **Hätte die MAE den Fehler gezeigt?** Nein. Mit dem Fehler ist die test-MAE 3.75 min; neben der validation-MAE (4.67)
   hätten wir gedacht, 3.75 ist besser, also dass die Vorhersage besser geworden ist.
3. **Was der Skew-Test erkennt und die MAE nicht:** training/serving skew (H2 war richtig: 361 der 390 Quotes anders).

## Latency (R4)

**Hypothesen (vor dem Lauf):**
- H1: Die meiste Zeit einer Quote braucht das Modell (nicht die Feature-SQL).
- H2: Mit 8 und 32 gleichzeitigen Anfragen wird p95 größer.
- H3: Viele gleichzeitige Fahrgäste bleiben unter 300 ms (R4).
- Messung zuerst ohne Quote-Log; in Step 7 derselbe Test mit Log (der Unterschied ist der Preis des Logs).

Setup: number of requests, concurrency, where the client runs. Je Stufe 1,000 echte Buchungen aus dem test-Split, die
der Service annimmt (Flex Fare, Distanz > 0 und ≤ 50 mi; `reservoir(1050 ROWS) REPEATABLE (42)`, davon 50 zum Aufwärmen),
gleichzeitig 1, 8 und 32 Client-Threads mit je eigener HTTP-Verbindung. Client und Service im selben Lab-Container
(2 CPUs); Service: ein uvicorn-Prozess, `OMP_NUM_THREADS=1`, Deployment 1 (Run 17), ohne Quote-Log. Gemessen: die ganze
Anfrage vom Senden bis zur fertigen Antwort (Client); dazu die Zeiten, die der Service selbst meldet (p50).
Aufwärmen (nicht in der Tabelle): 50 Anfragen einzeln, p50 44.5 ms, max 97.1 ms (die erste Anfrage).
Befehl: `uv run python src/load_test.py` (Service: `OMP_NUM_THREADS=1 uv run uvicorn serve:app --app-dir src --port 8000`).

| Concurrency | quotes/s | p50 (ms) | p95 (ms) | p99 (ms) | max (ms) | features p50 | predict p50 | log p50 |
|---|---|---|---|---|---|---|---|---|
| 1 | 21.8 | 44.4 | 56.7 | 68.5 | 193.0 | 39.59 | 1.49 | – (ohne Log) |
| 8 | 22.0 | 384.4 | 498.1 | 590.3 | 613.3 | 305.41 | 3.19 | – (ohne Log) |
| 32 | 13.4 | 2,421.2 | 3,294.5 | 3,701.6 | 3,998.2 | 2,105.64 | 116.10 | – (ohne Log) |

Zeit im Service insgesamt (p50, ohne HTTP und JSON): 41.14 / 310.61 / 2,302.99 ms; Prüfung der Anfrage (`check`) jeweils
≤ 0.01 ms. Alle 3,000 Anfragen mit HTTP 200.

- Busiest hour of the test period (bookings per hour, per second), and your headroom: 2026-02-27, 18:00–19:00 Uhr,
  11,417 Fahrten (alle Fahrten in `lake.clean.trips`, auch markierte) = 3.2 Buchungen je Sekunde im Mittel dieser Stunde.

**Findings** (where the milliseconds go, what happens under load, up to how many waiting riders R4 holds):

1. **Wohin die Millisekunden gehen:** Die meiste Zeit brauchen die Features (`sql/39`, p50 39.6 ms), nicht das Modell
   (1.5 ms). H1 war falsch.
2. **Unter Last:** Bei 8 und 32 gleichzeitigen Anfragen bilden sich Warteschlangen und jeder wartet länger: p95 steigt
   (498 und 3,295 ms), die Quotes je Sekunde steigen nicht (22.0) und sinken bei 32 sogar (13.4). H2 war richtig.
3. **Wie viele wartende Fahrgäste R4 hält:** etwa 6.5 gleichzeitig (300 ms ÷ 45 ms je Quote); mit 1 hält R4, mit 8 nicht.
   H3 war falsch.
4. **Bedarf und Reserve:** In der vollsten Stunde 3.2 Buchungen je Sekunde; der Service ist damit zu 15 % ausgelastet
   (3.2 ÷ 22), das sind etwa 6.9-mal so viel Platz (22 ÷ 3.2). Das reicht, aber wenn mehr als 7 Fahrgäste gleichzeitig
   buchen, hält R4 nicht mehr.

## Quote log

**Hypothesen (vor dem Lauf):**
- H1: Das Log kostet wenig Zeit je Anfrage (verglichen mit etwa 45 ms für eine ganze Quote).
- H2 (Frage des Labs): Dem Monitoring fehlt die echte Dauer der Fahrt; sie ist erst am Ende der Fahrt bekannt.

- Cost per request (log, one at a time): p50 **2.80 ms** für das Schreiben ins Quote-Log (Zeit im Service,
  `timings_ms["log"]`). Ganze Anfrage einzeln: p50 46.5 ms mit Log gegen 44.4 ms ohne Log (Step 6), p95 57.8 gegen 56.7 ms.

  Derselbe Lasttest wie in Step 6, jetzt mit Quote-Log (`uv run python src/load_test.py`, gleiches Setup, gleiche
  1,000 Buchungen; Aufwärmen: 50 einzeln, p50 45.9 ms, max 93.3 ms):

  | Concurrency | quotes/s | p50 (ms) | p95 (ms) | p99 (ms) | max (ms) | features p50 | predict p50 | log p50 |
  |---|---|---|---|---|---|---|---|---|
  | 1 | 20.7 | 46.5 | 57.8 | 69.7 | 88.6 | 38.82 | 1.52 | 2.80 |
  | 8 | 20.8 | 392.7 | 508.9 | 640.0 | 716.8 | 305.22 | 3.07 | 4.88 |
  | 32 | 13.2 | 2,508.1 | 3,196.9 | 3,496.5 | 3,907.2 | 2,097.88 | 196.37 | 98.19 |

  Alle 3,000 Anfragen mit HTTP 200.
- The column the monitoring lab will miss: die echte Dauer der Fahrt; sie ist erst am Ende der Fahrt bekannt.

## What is deployed now

Which model serves, on which data, how fast, and what do you **not** know about it yet? Use chapter-7 terms (online vs.
batch prediction, batch features, training/serving skew, inference latency, model registry, logging).
