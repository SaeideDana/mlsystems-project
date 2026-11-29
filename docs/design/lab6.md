# Lab 6 – Plan: QuoteCab geht live

Anleitung: [labs/lab6.md](../../labs/lab6.md). Report: [reports/lab6.md](../../reports/lab6.md).
Empfehlung aus Lab 5: [docs/design/lab5.md](lab5.md), Step 5.

## Step 1 — Der test-Split, einmal

### Erwartung (geschrieben in Lab 6, vor dem Öffnen des test-Splits, 2026-11-27)

In Lab 5 haben wir die Erwartung nur für H2 geschrieben (test-MAE höher als 4.7782 min, `docs/design/lab5.md`).
Empfohlen ist aber H0m. Darum hier, **bevor** der test-Split geöffnet wird, die Erwartung für alle drei Modelle:

| Modell | Run | validation-MAE (min) | Erwartung test-MAE | Begründung |
|---|---|---:|---|---|
| H0m (unsere Empfehlung) | 17 | 4.67 (optimistisch: nach dem Blick auf validation gewählt) | **höher** | Im test-Zeitraum (15.–28. Februar) gibt es Feiertage und Schnee, in validation nicht. H0m war auf validation nicht das beste Modell, vielleicht ist es auf test auch nicht sehr gut. |
| Random Forest A (ungetunt) | 11 | 4.61 | **höher** | Feiertage und Schnee im test-Zeitraum. |
| Regel (Median je Zonenpaar) | 2 | 5.48 | **höher** | Die Regel wurde nie auf validation eingestellt: Wenn sich auch die Regel ändert, liegt die Änderung am Zeitraum selbst, nicht am Modell. |

- **Welches Modell ändert sich mehr?** H0m, weil es auf validation insgesamt nie besser war.

### Entscheidungen

- **Modelle:** H0m (Run 17) ist das Modell für das Deployment (Empfehlung aus Lab 5). Zum Vergleich der ungetunte
  Random Forest A als **Run 11**: dieselben festen Einstellungen und dieselbe validation-MAE (4.61) wie Run 3/4 aus
  Lab 4, und der einzige Run von A mit gespeicherter Modelldatei (das Lab verlangt das Modell aus dem Run-Datensatz,
  keinen neuen Fit). Die Regel ist **Run 2** (Lab 3, Regel > 120 min).
- **Mediane der Regel:** Run 2 hat seine Mediane nicht gespeichert, nur den Snapshot, den er gelesen hat (6). Die
  Mediane werden darum aus genau diesem Snapshot neu berechnet (`AT (VERSION => 6)`, train-Split, wie
  `sql/30_run_rule_predictions.sql`) und mit dem test-Run in der Lake gespeichert. Vorher prüft das Skript, dass diese
  Mediane auf validation dieselbe MAE geben wie Run 2. (Abweichung vom Lab-Text: siehe `docs/architecture.md`.)
- **Dieselben Fahrten:** Alle drei Modelle werden auf den test-Fahrten derselben Feature-Tabelle ausgewertet; das
  Skript prüft Anzahl, Summe der Dauer und Summe der Distanz.
- **Nur einmal:** Das Skript bricht ab, wenn einer der drei Runs schon eine test-Auswertung hat. Danach ändern wir kein
  Modell, kein Feature und keinen Schwellenwert mehr (sonst ist die test-Zahl verbraucht).

## Step 2 — Model registry

- **Tabelle:** `lake.ml.model_registry`, eine Zeile je Deployment: Run, Modelldatei und ihr sha256, Snapshot der
  Trainings-Features (aus dem Run-Datensatz), Snapshot der Batch-Features, die der Service lädt, validation- und
  test-MAE, Status `serving` / `retired`. Genau eine Zeile ist `serving`; ein neues Deployment setzt die vorige Zeile auf
  `retired` und trägt ihr Ende ein.
- **Zwei Zeiten:** `serving_from` / `serving_to` sind Zeiten des Szenarios (Buchungszeit): H0m quotet Buchungen ab dem
  15. Februar 2026, 00:00 (Beginn des test-Splits, `labs/lab6.md`). `registered_at` / `retired_at` sind die echten Zeiten,
  zu denen wir die Zeile geschrieben haben.
- **Wann registrieren:** Die Batch-Feature-Tabellen (Mediane des Vormonats, Feiertage, Wetter) sind bisher nur
  TEMP-Tabellen beim Bauen von `features.trips`; erst Step 3 legt sie in der Lake ab. Darum: Tabelle und Skript jetzt,
  die echte Registrierung von H0m (Run 17) einmal nach Step 3, mit dem Snapshot dieser Tabellen.

## Step 3 — Eine Feature-Definition für Training und Service

- **Eine Buchung (`requests`):** `request_id`, `pickup_datetime` (New Yorker Ortszeit), `pickup_location_id`,
  `dropoff_location_id`, `service_type` (yellow/green), `trip_distance` (geplante Distanz, Meilen), `fare_type`.
- **`is_flex_fare` und `fare_type`:** QuoteCab verkauft nur Flex Fare. Die Anfrage hat darum `fare_type`, und der Service
  nimmt nur `fare_type = 'flex'` an (andere werden abgelehnt). Im Training kommt `fare_type` aus `payment_type`
  (0 = `flex`, sonst `meter`); das Feature `is_flex_fare` bleibt, weil das Modell (H0m) damit trainiert ist.
- **Batch-Feature-Tabellen in der Lake:** Mediane des Vormonats, Feiertage, Wetter-Vorhersage und Zonen liegen als
  Tabellen in `lake.features`, im selben Snapshot wie `features.trips`, damit sie versioniert sind und die Registry
  genau einen Snapshot nennt (bisher: TEMP-Tabellen bzw. `warehouse.duckdb` ohne Versionen).
- **Leakage-Tabellen (Lab 4):** `src/build_leakage.py` benutzt dieselbe Feature-SQL, damit es im Projekt nur eine
  Feature-Definition gibt. Die Tabellen werden nicht neu gebaut, nur auf der Test-Lake geprüft.

## Step 4 — Der Quote-Service

- **Anfrage (`POST /quote`):** `booking_id`, `pickup_datetime` (New Yorker Ortszeit, ohne Zeitzone), `pickup_location_id`,
  `dropoff_location_id`, `service_type`, `trip_distance` (geplante Distanz, Meilen), `fare_type`.
- **Antwort:** `booking_id`, `duration_min`, `arrival_time` (Pickup + Dauer) und das Modell, das quotet (Deployment,
  Run, sha256 der Modelldatei).
- **Der Service lehnt ab (HTTP 422, mit Grund):**

  | # | Feld | Regel | Grund |
  |---|---|---|---|
  | 1 | `booking_id` | Pflicht, Text | für das Quote-Log und die R5-Frage („Buchung X") |
  | 2 | `fare_type` | nur `flex` | QuoteCab verkauft nur Flex Fare |
  | 3 | `service_type` | `yellow` oder `green` | nur diese beiden gibt es in den Daten |
  | 4 | Zonen | müssen in `lake.features.zones` stehen | eine unbekannte Zone hat keinen Median |
  | 5 | `trip_distance` | größer als 0, höchstens 50 Meilen | 99.99 % der train-Fahrten liegen unter 50 Meilen (47.95); eine geplante Distanz 0 ergibt keinen Sinn |
  | 6 | `pickup_datetime` | ab `serving_from` des Modells (15. Februar 2026) bis Ende 28. Februar 2026 | vorher diente das Modell nicht; danach gibt es keine Wetter-Vorhersage |
  | 7 | Features | keines der Features darf leer sein | das Modell wurde nie mit leeren Features trainiert |

- **Beobachtung zu Regel 5 (train, Januar):** 90,691 Flex-Fare-Fahrten (8.4 %) haben `trip_distance` = 0, bei den
  Taxameter-Fahrten 7,879 (0.3 %). Diese Fahrten würde der Service ablehnen.

## Step 5 — Skew-Test

- **Stichprobe:** alle test-Fahrten mit `trip_id % 1000 = 0` (fest, wiederholbar, über den ganzen test-Zeitraum verteilt).
- **Bestanden** nur, wenn jede angenommene Quote genau der Batch-Vorhersage desselben Modells entspricht
  (Unterschied < 1e-9 min). Abgelehnte Buchungen werden je Grund gezählt und berichtet.
- **Absichtlicher Fehler (einmal):** das Wetter der GMT-Stunde statt der New Yorker Stunde (5 Stunden verschoben), nur im
  Service (`QUOTECAB_BUG=weather_gmt`). Gemessen: Skew-Test und MAE auf allen test-Fahrten mit dem Fehler.

## Step 7 — Quote-Log

- **Jede Quote** wird in `data/quotes.duckdb` geschrieben: die Anfrage, die Features so, wie das Modell sie gesehen hat,
  die Vorhersage, das Modell (Deployment, Run, sha256) und die Zeiten im Service.
- **Abgelehnte Anfragen** werden auch geloggt, in einer eigenen Tabelle (Zeit, Anfrage, Grund), damit das Monitoring
  sieht, wie viele und warum abgelehnt werden.
- **Preis des Logs:** derselbe Lasttest wie in Step 6, jetzt mit Log; der Service meldet die Zeit für das Schreiben.
