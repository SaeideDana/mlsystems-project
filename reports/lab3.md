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
| 3 | add splits: lake.clean.splits und trips_split (Lab 3 Step 4) | wie Snapshot 2, dazu `clean.splits` und die View `clean.trips_split` (Step 4) | 7,007,203 |
| 4 | add splits: lake.clean.splits und trips_split (Lab 3 Step 4) | derselbe Befehl ein zweites Mal ausgeführt; gleicher Inhalt wie Snapshot 3 | 7,007,203 |
| 5 | run 1: … (liest Snapshot 4) | Run-Datensatz von Run 1 in `ml.runs` und `ml.run_metrics`; `clean.*` unverändert | 7,007,203 |
| 6 | change rule: over_180_minutes -> over_120_minutes, … | Regel Zeile 5 jetzt Dauer > 120 min (Audit drill) | siehe Run 2 |
| 7 | run 2: … (liest Snapshot 6) | Run-Datensatz von Run 2; `clean.*` unverändert | siehe Run 2 |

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
| train | 3,765,152 | 3,660,533 | 3,622,607 | 37,926 |
| validation | 1,851,739 | 1,802,808 | 1,783,747 | 19,061 |
| test | 1,585,492 | 1,543,862 | 1,527,705 | 16,157 |
| kein Split (Dezember, März) | 17 | 0 | 0 | 0 |

*Notebook `notebooks/lab3_training_data.ipynb`, Zellen P1 und P2, Snapshot 4. Split-Definition (einzige Quelle: `sql/23_splits.sql`,
Tabelle `lake.clean.splits`): train = Pickup ab 2026-01-01 bis vor 2026-02-01, validation = ab 2026-02-01 bis vor 2026-02-15,
test = ab 2026-02-15 bis vor 2026-03-01. Die Spalten yellow und green zählen Fahrten in `clean.trips_model`.
Auf dem Test-Split wird nur gezählt, keine Metrik berechnet.*

### Development sample

| Pickup borough | Full train split (%) | Development sample (%) | `LIMIT` (%) |
|---|---|---|---|
| Manhattan | 85.54 | 85.50 | 85.19 |
| Queens | 8.98 | 8.95 | 12.10 |
| Brooklyn | 4.34 | 4.39 | 1.87 |
| Bronx | 1.01 | 1.01 | 0.64 |
| Unknown | 0.11 | 0.12 | 0.17 |
| Staten Island | 0.01 | 0.01 | 0.01 |
| N/A | 0.01 | 0.01 | 0.01 |
| EWR | 0.00 | 0.00 | 0.00 |

| Variante | Fahrten | frühester Pickup | spätester Pickup | verschiedene Tage |
|---|---|---|---|---|
| ganzer Train-Split | 3,660,533 | 2026-01-01 00:00:00 | 2026-01-31 23:59:59 | 31 |
| Development Sample | 100,000 | 2026-01-01 00:00:11 | 2026-01-31 23:59:57 | 31 |
| `LIMIT` | 100,000 | 2026-01-01 00:00:02 | 2026-01-02 16:11:54 | 2 |

*Notebook P3: Development Sample = `SELECT * FROM (train-Split von lake.clean.trips_split) USING SAMPLE reservoir(100000 ROWS)
REPEATABLE (42)` mit `threads = 1`; `LIMIT` = die ersten 100,000 Zeilen des Train-Splits ohne `ORDER BY`.*

**Finding:** Die Development Sample sieht aus wie der ganze Train-Split (alle Boroughs auf etwa 0.1 Prozentpunkte gleich,
alle 31 Tage dabei), weil jede Fahrt im Januar dieselbe Chance hat, gezogen zu werden. `LIMIT` dagegen nimmt einfach die ersten
100,000 Zeilen; weil die Daten nach der Zeit sortiert sind, sind das nur Fahrten vom 1. und 2. Januar. Diese zwei Tage
(Neujahr) sehen anders aus als der Monat: mehr Pickups in Queens (12.10 % statt 8.98 %), weniger in Brooklyn (1.87 % statt 4.34 %);
vermutlich wegen Flughafenfahrten (JFK liegt in Queens) und anderer Fahrten an Feiertagen. Ein Modell aus `LIMIT`-Daten würde
nur zwei Feiertage kennen und keine normalen Wochentage, und seine Zahlen würden nicht für den ganzen Monat gelten (Selection Bias).
`LIMIT` ist also keine Stichprobe.

## Run 1 — the current rule

- **Hypothesis:** Die Validation-MAE liegt etwa bei der Lab-2-Zahl (5.06 min), eher etwas darunter: Die erste Februarhälfte liegt
  zeitlich näher am Januar, und schwierige Fahrten wie Negotiated fare (MAE 9.28 min in Lab 2) und Fahrten über 80 mph sind
  jetzt markiert und nicht mehr in der Auswertung. Am schlechtesten ist Staten Island, weil es dort sehr wenige Fahrten gibt.
- Run ID, snapshot ID, git commit: Run 1, liest Snapshot 4, Code `ed8263b` (ohne ungespeicherte Änderungen).
  Train 3,660,533 Fahrten, Validation 1,802,808 Fahrten, davon 4,200 mit Fallback (Zonenpaar nicht in train).
  Aufruf im Lab: `uv run python src/run_rule.py --note "run 1: aktuelle Regel (Zonenpaar-Median, R2)"`;
  gespeichert in `lake.ml.runs` und `lake.ml.run_metrics`.

| Slice | N | MAE (min) | MAE ($) | mittlerer Fehler (min) |
|---|---|---|---|---|
| all validation trips | 1,802,808 | 5.54 | 3.88 | −2.87 |
| N/A (Zone unbekannt) | 121 | 17.78 | 12.44 | −8.61 |
| EWR (Flughafen Newark) | 7 | 17.50 | 12.25 | −16.96 |
| Staten Island | 201 | 13.93 | 9.75 | −9.29 |
| Bronx | 18,902 | 13.32 | 9.33 | −4.01 |
| Queens | 146,938 | 9.98 | 6.98 | −4.97 |
| Unknown (Zone unbekannt) | 2,017 | 9.45 | 6.62 | −4.84 |
| Brooklyn | 82,387 | 9.21 | 6.44 | −4.08 |
| Manhattan | 1,552,235 | 4.83 | 3.38 | −2.59 |
| green | 19,061 | 5.68 | 3.98 | −3.12 |
| yellow | 1,783,747 | 5.54 | 3.88 | −2.87 |
| übrige Fahrten | 1,225,977 | 5.79 | 4.05 | −3.28 |
| Flex Fare | 576,831 | 5.03 | 3.52 | −2.00 |

*MAE = mittlerer absoluter Fehler; MAE ($) = MAE × 0.70 $/min; mittlerer Fehler = Vorhersage − Ist (negativ = Dauer zu kurz geschätzt).
Label: Fahrten ohne `exclusion_reason` (1–180 min, Lab-3-Regeln).*

**Finding:** Die Hypothese stimmt nicht: Die Validation-MAE ist mit 5.54 min höher als die Lab-2-Zahl (5.06 min), obwohl
Negotiated fare und Fahrten über 80 mph jetzt fehlen. Die Regel schätzt die Dauer zu kurz (mittlerer Fehler −2.87 min, in Lab 2
−2.09 min): Die erste Februarhälfte unterscheidet sich also noch stärker vom Januar als der ganze Februar, und die Januar-Mediane
sind für sie zu kurz. Die schlechtesten Slices N/A, EWR und Staten Island haben nur 121, 7 und 201 Fahrten; ihren Zahlen kann man
kaum vertrauen. Unter den Boroughs mit genug Fahrten ist die Bronx am schlechtesten (MAE 13.32 min, 18,902 Fahrten), nicht
Staten Island. Für Flex Fare, also die Fahrten, die QuoteCab verkauft, ist die Regel besser (MAE 5.03 min) als für die übrigen
Fahrten (5.79 min).

## Audit drill (R5)

- **Rule change and reason:** Zeile 5 der Decision table: Die obere Grenze für die Dauer wird von 180 auf 120 Minuten gesenkt
  (`over_180_minutes` → `over_120_minutes`), weil fast alle Fahrten deutlich kürzer sind: 99 % dauern höchstens 72 min,
  99.9 % höchstens 126 min. Code: `sql/20_clean_exclusion_reasons.sql`, `sql/21_clean_trips.sql`.
- **Run 2** (snapshot, overall validation MAE): Run 2 liest Snapshot 6 (Regel > 120 min), Code `5e7d55f`.
  Train 3,657,760 Fahrten, Validation 1,801,028 Fahrten (4,169 mit Fallback). **MAE validation 5.48 min (3.83 $)**.

  | Slice | Run 1: N | Run 1: MAE (min) | Run 2: N | Run 2: MAE (min) |
  |---|---|---|---|---|
  | alle Validation-Fahrten | 1,802,808 | 5.54 | 1,801,028 | 5.48 |
  | Manhattan | 1,552,235 | 4.83 | 1,551,590 | 4.80 |
  | Brooklyn | 82,387 | 9.21 | 81,866 | 8.81 |
  | Queens | 146,938 | 9.98 | 146,573 | 9.82 |
  | Bronx | 18,902 | 13.32 | 18,654 | 12.52 |
  | Staten Island | 201 | 13.93 | 201 | 13.93 |
  | yellow | 1,783,747 | 5.54 | 1,781,999 | 5.48 |
  | green | 19,061 | 5.68 | 19,029 | 5.56 |
  | Flex Fare | 576,831 | 5.03 | 576,808 | 5.01 |
  | übrige Fahrten | 1,225,977 | 5.79 | 1,224,220 | 5.70 |

  *Achtung: Run 1 und Run 2 werten auf verschiedenen Validation-Fahrten aus (Run 2 lässt 1,780 Fahrten über 120 min weg);
  die MAE-Zahlen sind deshalb nicht direkt vergleichbar (Label-Definition, Lab 2 Zeile 14).*
- **Rebuilding run 1** (the query you used): `uv run python src/audit_run.py --run-id 1`. Das Skript benutzt nur den Datensatz
  von Run 1: die Daten aus dessen Snapshot und den SQL-Code aus dessen Git-Commit (`git show ed8263b:sql/30_run_rule_predictions.sql`
  und `…:sql/31_run_metrics.sql`), nicht den heutigen Code mit der 120-Minuten-Regel.

```sql
-- 1. Was hat Run 1 gespeichert?
SELECT snapshot_id, git_commit, split_definition, mae_validation_min
FROM lake.ml.runs
WHERE run_id = 1;                       -- snapshot_id = 4, git_commit = ed8263b…

-- 2. Daten genau aus Snapshot 4 (sql/30_run_rule_predictions.sql aus Commit ed8263b, {version} = 4)
CREATE OR REPLACE TEMP TABLE run_data AS
SELECT t.service_type, t.pickup_location_id, t.dropoff_location_id, t.pickup_datetime, t.duration_min,
       COALESCE(t.pickup_borough, 'unbekannt') AS pickup_borough,
       CASE WHEN t.payment_type = 0 THEN 'Flex Fare' ELSE 'übrige Fahrten' END AS fahrtart,
       s.split
FROM lake.clean.trips AS t AT (VERSION => 4)
JOIN lake.clean.splits AS s AT (VERSION => 4)
  ON t.pickup_datetime >= s.pickup_from AND t.pickup_datetime < s.pickup_to
WHERE t.exclusion_reason IS NULL
  AND s.split IN ('train', 'validation');
-- danach: Median je Zonenpaar auf train, Vorhersage auf validation (Rest von sql/30), MAE (sql/31):
SELECT AVG(ABS(prediction - duration_min)) AS mae_min FROM run_predictions;
```

- Run 1 recorded MAE: 5.544716723393 min · rebuilt MAE: 5.544716723393 min (Train 3,660,533 und Validation 1,802,808 Fahrten
  gleich, Split-Definition gleich; Unterschied in der 14. Nachkommastelle, 1.1e-14 min, durch die Reihenfolge der Gleitkomma-Summe).
  Die Lake war beim Audit schon bei Snapshot 7, mit der neuen 120-Minuten-Regel.
- **Hypothesis and answer: could the Lab 2 warehouse have done this?** Hypothese: Nein, weil es keine Snapshots gab.
  `clean.trips` wurde bei jedem Lauf mit `CREATE OR REPLACE` überschrieben; nach der Regeländerung wären die Daten von
  Run 1 weg gewesen, und kein Run hat gespeichert, welche Daten und welchen Code er benutzt hat.

## Interpretation

What did this lab change about how far you trust your number for the current rule? Use chapter-4 terms
(sampling, selection bias, label quality, lineage, splits, versioning).

- **Label quality:** Wir vertrauen der Zahl mehr, weil Fahrten mit unzuverlässigem Label (Helix mit Dauer 0, unter 1 min,
  sehr lange Fahrten, über 80 mph) jetzt markiert sind. Sie bleiben in `clean.trips`, aber das Modell lernt nicht aus ihnen
  und sie zählen nicht in der MAE.
- **Splits:** Train (Januar) liegt zeitlich vor Validation (1.–14. Februar), so wie QuoteCab mit vergangenen Fahrten künftige
  Fahrten bepreist. Ein zufälliger Split würde eine bessere, aber falsche MAE zeigen: Fahrten aus denselben Februartagen wären
  dann auch im Training, und die Regel würde nicht merken, dass der Februar länger dauert. Die Zeit-Split-Zahl ist ehrlicher.
- **Sampling und Selection Bias:** `LIMIT` liefert nur den 1. und 2. Januar mit einem anderen Borough-Mix; auch eine echte
  Stichprobe ist nur ein Ausschnitt. Deshalb sind alle Zahlen im Report auf den vollen Splits berechnet.
- **Lineage und Versioning:** Run 1 hat Snapshot (4) und Git-Commit (`ed8263b`) gespeichert. Damit konnten wir Run 1 nach der
  Regeländerung genau neu bauen (gleiche MAE). Auf die Frage „Woher kommt diese Zahl?“ können wir jetzt mit Daten und Code antworten.
- **Welche Zahl gilt?** Die drei Zahlen 5.06 (Lab 2), 5.54 (Run 1) und 5.48 (Run 2) sind nicht direkt vergleichbar, weil sie auf
  verschiedenen Fahrten berechnet sind (andere Regeln, andere Zeiträume). Als Baseline nehmen wir jetzt **Run 1: 5.54 min**:
  mit den Lab-3-Regeln, nur auf Validation (Lab 2 hat den ganzen Februar und damit auch den Test-Zeitraum benutzt) und
  reproduzierbar (Audit drill). Spätere Modelle müssen diese Zahl auf denselben Daten schlagen.
