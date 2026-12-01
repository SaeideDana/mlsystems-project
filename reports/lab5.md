# Lab 5 report — Choosing, tuning and judging a model

Numbers, tables and queries may be transferred by the agent (ask it to). Findings and decisions are written by you.
Instructions: [labs/lab5.md](../labs/lab5.md) · your design: [docs/design/lab5.md](../docs/design/lab5.md) ·
run A: [reports/lab4.md](lab4.md)

## A second model family (Step 1)

**Hypothesen vor den Runs (geschrieben vor dem Lauf):**
1. H1 wird besser als H0, weil H1 den Median vorhersagt.
2. H0 und H1 werden besser als Run A, weil die Fehler jedes Mal (mit jedem Baum) besser werden. Der Random Forest ist
   bei einer Quote vielleicht schneller, weil er parallel arbeitet.

| Run | Model, settings | Run ID | Validation MAE (min) | Signed error | Manhattan | Brooklyn | Queens | Bronx | Staten Island | Flex Fare / other |
|---|---|---|---|---|---|---|---|---|---|---|
| rule | zone-pair median (Lab 3, Run 2) | 2 | 5.48 | −2.83 | 4.80 | 8.81 | 9.82 | 12.52 | 13.93 | 5.01 / 5.70 |
| A | random forest (Lab 4), 13 Features | 11 (= Run 3/4 aus Lab 4) | 4.61 | −2.77 | 4.15 | 7.36 | 7.25 | 9.68 | 7.24 | 4.25 / 4.78 |
| H0 | gradient boosting, defaults (`loss="squared_error"`, `early_stopping="auto"`) | 12 | **4.59** | −2.74 | 4.13 | 7.41 | 7.27 | 9.60 | 7.38 | 4.25 / 4.76 |
| H1 | gradient boosting, absolute error (`max_iter=300`, `learning_rate=0.1`, `max_leaf_nodes=63`, kein early stopping) | 13 | 4.79 | −3.42 | 4.28 | 7.74 | 7.83 | 9.91 | 7.29 | 4.32 / 5.01 |

| Model | Fit time (s) | Peak memory (MB) | Model file (MB) | One quote, median of 1,000 (ms) |
|---|---|---|---|---|
| random forest (A, Run 11) | 44.3 | 2,176 | 71.0 | 34.76 (95. Perzentil 35.82) |
| H1 (Run 13) | 73.7 | 2,113 | 2.1 | 2.82 (95. Perzentil 2.89) |
| *H0 (Run 12), zum Vergleich* | 21.0 | 2,106 | 0.4 | 1.02 (95. Perzentil 1.04) |

Runs mit `uv run python src/train_model.py --model rf|h0|h1 --features "$A"` (die 13 Features von Run A), alle auf
denselben 1,801,028 validation-Fahrten; Signed error = mittlerer Fehler (Vorhersage − Ist, negativ = zu kurz).
Snapshot der Feature-Tabelle: 16 (die 13 Spalten wie in Lab 4). Run A ist hier neu gelaufen (Run 11), um die Kosten zu
messen: gleiche MAE (4.61) wie Run 3/4 in Lab 4.

Kosten aus `lake.ml.run_costs`: Spitzenspeicher = ganzer Prozess (inkl. Laden von train und validation); Modelldatei =
`joblib`, unkomprimiert; eine Quote = eine validation-Zeile, 1,000-mal vorhergesagt (nur das Modell, 2 Threads).
Im Lab-Container (2 CPUs).

- **Loss** (what does each loss predict?): `squared_error` (H0) sagt den Mittelwert voraus, `absolute_error` (H1) den Median.
- **Early stopping** (which rows does it hold out by default, and why is that a problem?): Mit `early_stopping="auto"`
  (H0) hält scikit-learn zufällig 10 % der Trainingszeilen zurück (`validation_fraction=0.1`, bei mehr als 10,000 Zeilen).
  Das ist ein Problem, weil die Zeiten nicht durcheinandergemischt werden sollten (zufällige 10 % aus dem Januar sind
  Nachbarn der Trainingsfahrten), und weil wir einen Teil der Daten (10 %) für das Lernen verlieren.
- **Zone IDs as categories** (the error, and what it means): Fehler (Notebook `notebooks/lab5_models.ipynb`, Zelle K1, alle
  3,657,774 train-Fahrten): `Categorical feature at index 0 is expected to have a cardinality <= 255 but actually has a
  cardinality of 261.` Gradient Boosting nimmt höchstens 255 Kategorien an (jedes Feature wird in höchstens 255
  Bins eingeteilt); train hat 261 Pickup-Zonen.

**Findings (Step 1):**
- **H1 schlechter als H0 (4.79 gegen 4.59 min), Hypothese 1 falsch:** Die Fahrten im Februar sind langsamer als im
  Januar, wir haben eine Verschiebung der Datenverteilung (distribution shift). Dann ist eine größere Zahl besser, und das
  macht der Mittelwert (H0, mittlerer Fehler −2.74 gegen −3.42 bei H1).
- **Eine Quote beim Random Forest langsamer (34.76 gegen 1.02 bzw. 2.82 ms), Hypothese 3 falsch:** Die Bäume im Random
  Forest sind größer (Modelldatei 71.0 MB gegen 0.4 bzw. 2.1 MB), und weil der Forest für jede Quote 2 Threads öffnet,
  wird er langsamer.
- **R4 (300 ms):** Alle Modelle antworten unter 300 ms; am schnellsten ist H0 mit 1.02 ms.

## Tuning (Step 2)

- Search space (or link to `docs/design/lab5.md`), budget, sample size, sampler and seed: Suchraum in
  [docs/design/lab5.md](../docs/design/lab5.md); 30 Trials, einer nach dem anderen; 300,000 train-Fahrten je Trial
  (`reservoir(300000 ROWS) REPEATABLE (42)`), bewertet auf allen 1,801,028 validation-Fahrten; `TPESampler(seed=42)`;
  fest `loss="absolute_error"`, `early_stopping=False`, `random_state=42`. Script: `src/tune_hgb.py`.
- Best trial (number, parameters, validation MAE): Trial 22, MAE 4.7707 min (auf 300,000 train-Fahrten gefittet);
  `learning_rate` 0.1135, `max_iter` 574, `max_leaf_nodes` 29, `min_samples_leaf` 126, `l2_regularization` 0.00625,
  `max_features` 0.706.
- Parameter importances: `max_iter` 0.283, `learning_rate` 0.220, `max_leaf_nodes` 0.179, `l2_regularization` 0.134,
  `max_features` 0.114, `min_samples_leaf` 0.070.
- Rerun of the same study (same result?): Study `lab5_hgb_tpe_rerun` mit demselben Seed: dieselben zehn besten Trials mit
  denselben MAE (bester: Trial 22, 4.7707), dieselben Parameter, dieselben Wichtigkeiten; nur die Fit-Zeiten weichen um
  bis zu 1 s ab.

| Run | Run ID | Validation MAE (best trial, 300k rows) | Validation MAE (refit, all of January) | Gain vs. H1 | Gain vs. A | Seed noise |
|---|---|---|---|---|---|---|
| H2 (tuned) | 14 (seed 0: 15) | 4.7707 (Trial 22) | 4.7782 | −0.0074 (H1 4.7856) | +0.1677 (A 4.6105; H2 schlechter) | 0.0037 (seed 42: 4.7782, seed 0: 4.7819) |

Die zehn besten Trials (Study `lab5_hgb_tpe`, aus `lake.ml.tuning_trials`; die Wiederholung hat dieselben Zahlen):

| Rang | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Trial | 22 | 19 | 16 | 18 | 15 | 24 | 23 | 9 | 20 | 28 |
| MAE (min) | 4.7707 | 4.7835 | 4.7842 | 4.7864 | 4.7874 | 4.7885 | 4.7892 | 4.7901 | 4.7927 | 4.7947 |
| Fit (s) | 14 | 10 | 13 | 12 | 15 | 14 | 14 | 12 | 10 | 11 |

Abstand bester zu zehntbestem Trial: 0.0240 min; Seed-Rauschen von H2 (random_state 42 gegen 0): 0.0037 min.

*Alle validation-MAE dieses Abschnitts (Trials und H2) sind optimistisch: die Einstellungen wurden nach dem
validation-Score gewählt. Eine ehrliche Zahl gibt erst der test-Split, einmal, im Deployment-Lab (Lab 6).*

H2 = bester Trial der Study `lab5_hgb_tpe`, neu gefittet auf allen 3,657,774 train-Fahrten
(`src/train_model.py --model h2 --study-name lab5_hgb_tpe --features "$A"`), validation 1,801,028 Fahrten.

| Slice | H0 | H1 | H2 (seed 42, Run 14) | H2 (seed 0, Run 15) |
|---|---:|---:|---:|---:|
| alle Validation-Fahrten | 4.59 | 4.79 | 4.78 | 4.78 |
| Manhattan | 4.13 | 4.28 | 4.27 | 4.28 |
| Brooklyn | 7.41 | 7.74 | 7.71 | 7.74 |
| Queens | 7.27 | 7.83 | 7.85 | 7.80 |
| Bronx | 9.60 | 9.91 | 9.94 | 9.88 |
| Staten Island (201) | 7.38 | 7.29 | 7.23 | 7.22 |
| yellow / green | 4.60 / 4.46 | 4.79 / 4.59 | 4.78 / 4.57 | 4.78 / 4.59 |
| Flex Fare / übrige | 4.25 / 4.76 | 4.32 / 5.01 | 4.31 / 5.00 | 4.31 / 5.00 |
| mittlerer Fehler (alle) | −2.74 | −3.42 | −3.37 | −3.40 |

Kosten H2 (Run 14): fit 120.8 s, Spitzenspeicher 2,092 MB, Modelldatei 1.9 MB, eine Quote 5.36 ms (Median von 1,000).

Parameter-Wichtigkeiten (`optuna.importance.get_param_importances`, Study `lab5_hgb_tpe`): `max_iter` 0.283,
`learning_rate` 0.220, `max_leaf_nodes` 0.179, `l2_regularization` 0.134, `max_features` 0.114, `min_samples_leaf` 0.070.
Wiederholung `lab5_hgb_tpe_rerun` (gleicher Seed 42): dieselben Wichtigkeiten.

- **Your expectation for the test split** (higher or lower than H2's validation MAE, and why): Höher: Der test-Split
  sind neue Daten. Im test-Zeitraum gibt es Schnee und Feiertage, in validation nicht, also hat das Modell das nicht
  gelernt. Und train ist weiterhin der Januar, der schneller war als der Februar. (Auch in docs/design/lab5.md.)

**Findings** (was the tuning worth it, compared with Lab 4's features and with the seed noise?):

1. **Das Tuning hat sich nicht gelohnt:** H2 (4.7782) ist nicht besser als H0 (4.5946), und der Unterschied zu H1 (4.7856)
   ist klein (0.0074 min, etwa das Doppelte des Seed-Rauschens). Ein besseres Feature hilft mehr (Lab 4: E2, −0.08 min).
2. **Bester gegen zehntbesten Trial:** Der Abstand (0.0240 min) ist etwa 6.5-mal so groß wie das Seed-Rauschen
   (0.0037 min); wir denken, dass es ein echter Unterschied ist.
3. **Wiederholung der Study:** gleiche Ergebnisse, weil wir genau dieselben Bedingungen benutzt haben (TPE-Seed 42,
   dasselbe Sample mit `REPEATABLE (42)`, `random_state=42`), und wir haben Zugriff auf alles, was wir für ein Audit
   brauchen (R5).
4. **Warum ist H2s validation-MAE optimistisch?** Das Tuning kann eine gute Kombination auswählen, aber das beweist nicht,
   dass diese Kombination auch auf neuen Daten gut ist, weil auch Zufall (Glück auf dem 1.–14. Februar) darin stecken kann.

## Learning curve (Step 3)

| Training rows | 50,000 | 100,000 | 200,000 | 500,000 | 1,000,000 | 2,000,000 | all |
|---|---|---|---|---|---|---|---|
| Validation MAE | 4.8601 | 4.8458 | 4.8221 | 4.7956 | **4.7656** | 4.7908 | 4.7782 |
| Fit (s) | 4 | 5 | 11 | 20 | 35 | 68 | 122 |

Learning curve: `uv run python src/learning_curve.py --study-name lab5_hgb_tpe` (Snapshot 84, Code `fea6736`):
H2-Einstellungen (bester Trial 22), gefittet auf `reservoir(n ROWS) REPEATABLE (42)` aus train (letzter Punkt: alle
3,657,774 Fahrten), bewertet auf allen 1,801,028 validation-Fahrten; alle Punkte in `lake.ml.learning_curve`.
Die validation-MAE ist optimistisch (Einstellungen auf validation gewählt).

![Learning curve: validation-MAE über Trainingsfahrten (log-Skala), N validation = 1,801,028, train als Reservoir-Sample REPEATABLE (42)](figures/lab5_learning_curve.png)

*Hypothese (abgegeben, als das Ergebnis schon lief):* Kurve B (flach): bessere Features helfen mehr.

**Finding** (more data or better features?):
1. Die Kurve fällt bei 3.6 Millionen Fahrten nicht mehr: von 50,000 bis 1,000,000 sinkt die MAE (4.8601 → 4.7656),
   danach bleibt sie flach (4.7908 bei 2,000,000, 4.7782 bei allen). Die Hypothese (Kurve B) war richtig.
2. Ein weiterer Monat Daten bringt nichts; ein besseres Feature hilft mehr (Lab 4, E2: −0.08 min).
3. Dass 1,000,000 Fahrten etwas besser sind als alle: `min_samples_leaf` (126) ist für 3.6 Millionen Fahrten klein
   (die Einstellungen wurden auf 300,000 Fahrten getunt).


## Behavioural tests (Step 4)

**Hypothesen vor den Tests:** (1) Der directional-Test schlägt fehl. (2) Das Rauschen auf `trip_distance` macht die MAE
nur wenig schlechter. (3) Der Taxi-Typ ändert die Quote nicht, weil `service_type` kein Feature des Modells ist.

| Test | Measured effect | Passes? |
|---|---|---|
| +1 mile of `trip_distance` | H2 (Run 14): Quote im Mittel +2.643 min, Median +2.528 min; kürzer bei 13.10 % der Fahrten; kürzeste Änderung −14.808 min | **nein** (erlaubt ≤ 5 %) |
| ±10 % noise on `trip_distance` | H2: MAE 4.7844 → 4.7938 min (+0.0094); erlaubt < 0.1398 (= (5.4774 − 4.7782) / 5) | ja |
| taxi type swapped | H2: 0.000 min für jede Fahrt (`service_type` ist kein Feature); MAE je Taxi-Typ auf dem Ausschnitt: yellow 17,833 Fahrten 4.777 min (mittlerer Fehler −3.379), green 178 Fahrten 5.488 min (−3.201) | (nur berichtet) |
| if a test failed: the fix you tried (e.g. `monotonic_cst`) and its MAE | H2m (Run 16, H2 + `monotonic_cst` +1 für `trip_distance`): MAE 4.8261 statt 4.7782 (+0.0479 min); +1 Meile: im Mittel +2.793 min, Median +2.501 min, kürzer bei 3.02 % der Fahrten, kürzeste Änderung −8.051 min; Rauschen ±10 %: MAE 4.8298 → 4.8382 (+0.0084, erlaubt < 0.1302); Taxi-Typ: 0.000 min | ja (alle 3 Tests bestanden) |

Tests: `uv run pytest tests/test_behaviour.py -s -v` auf 18,011 validation-Fahrten (`trip_id % 100 = 0`, Feature-Tabelle
mit `trip_id`); H2m mit `LAB5_MODEL_RUN=16`. Run H2m (`src/train_model.py --model h2 --study-name lab5_hgb_tpe --monotonic
trip_distance`) auf allen validation-Fahrten: MAE 4.83 min; Manhattan 4.31, Brooklyn 7.98, Queens 7.82, Bronx 9.99,
Staten Island 7.43 (201 Fahrten), yellow 4.83 / green 4.66, Flex Fare 4.36 / übrige 5.05, mittlerer Fehler −3.41 min.
Die validation-MAE von H2 und H2m ist optimistisch (die H2-Einstellungen wurden auf validation gewählt).
H2m auf dem 1 %-Ausschnitt je Taxi-Typ: yellow 17,833 Fahrten, MAE 4.824, mittlerer Fehler −3.403 min; green 178 Fahrten,
MAE 5.454, mittlerer Fehler −3.412 min.

Dieselben Tests auf H0 (Run 12) und Random Forest A (Run 11), für die Empfehlung (`LAB5_MODEL_RUN=12` bzw. `=11`):

| Test | A (Run 11) | H0 (Run 12) |
|---|---|---|
| +1 Meile | im Mittel +2.717 min, kürzer bei **7.66 %** (kürzeste −7.273 min): **nicht bestanden** | im Mittel +2.823 min, kürzer bei **5.74 %** (kürzeste −7.988 min): **nicht bestanden** |
| ±10 % Rauschen | MAE 4.5965 → 4.6113 (+0.0148), erlaubt < 0.1734: bestanden | MAE 4.5766 → 4.5929 (+0.0163), erlaubt < 0.1765: bestanden |
| Taxi-Typ | 0.000 min; yellow MAE 4.589 (mittlerer Fehler −2.772), green 5.341 (−2.369) | 0.000 min; yellow MAE 4.570 (−2.747), green 5.227 (−2.321) |

**Finding** (is the taxi-type effect fair?):
1. **Directional (H2 fällt durch, 13.10 %):** weil wir das Modell nicht gezwungen haben, dass eine größere Distanz eine
   längere Fahrt bedeutet.
2. **`monotonic_cst` (H2m):** H2m (MAE 4.8261) ist immer noch nicht besser als H0 (4.5946) und hat eine größere MAE als H2
   ohne Bedingung (4.7782), ist also nicht genauer. Das Rauschen kostet mit Bedingung nur 0.0084 min (Grenze < 0.13),
   also sehr wenig.
3. **Taxi-Typ (R3):** Ja, das ist fair, weil der mittlere Fehler bei beiden fast gleich ist (yellow −3.379, green −3.201 min
   auf dem 1 %-Ausschnitt): keine Gruppe wird systematisch mehr oder weniger zu kurz geschätzt.


## Recommendation (Step 5)

Which model goes into deployment, and why? Use chapter-6 terms (baseline, model selection, tuning, experiment tracking,
learning curve, perturbation / directional tests, slices). What does the validation split not tell you
about it?

Zusätzlicher Run H0m (Run 17, `src/train_model.py --model h0 --monotonic trip_distance`): H0 mit `monotonic_cst` +1 für
`trip_distance`, sonst gleich (`loss="squared_error"`, `early_stopping="auto"`, 100 Iterationen). validation-MAE
4.67 min (H0: 4.59, also +0.08); Manhattan 4.20, Brooklyn 7.56, Queens 7.37, Bronx 9.67, Staten Island 7.45 (201
Fahrten), yellow 4.67 / green 4.53, Flex Fare 4.35 / übrige 4.82, mittlerer Fehler −2.89 min. Kosten: fit 22.5 s,
Spitzenspeicher 2,054 MB, Modelldatei 0.4 MB, eine Quote 1.23 ms. Diese MAE ist optimistisch (das Modell wurde nach
dem Blick auf validation dazugenommen).

Tests auf H0m (Run 17, `LAB5_MODEL_RUN=17`): +1 Meile im Mittel +2.862 min, Median +2.754 min, kürzer bei **0.00 %**
der Fahrten (kürzeste Änderung +0.000 min): **bestanden**; ±10 % Rauschen: MAE 4.6563 → 4.6693 (+0.0130), erlaubt
< 0.1614: bestanden; Taxi-Typ: 0.000 min, yellow 17,833 Fahrten MAE 4.650 (mittlerer Fehler −2.885), green 178 Fahrten
MAE 5.262 (−2.528).

Zuerst hatten wir H0 gewählt (genaueste validation-MAE 4.5946, kürzeste Fit-Zeit 21.0 s, kleinste Modelldatei 0.4 MB,
kürzeste Quote 1.02 ms); H0 besteht aber den directional-Test nicht (5.74 %).

**Empfehlung: H0m** (Run 17: HistGradientBoostingRegressor mit den Voreinstellungen und `monotonic_cst` +1 für
`trip_distance`), weil H0m nie eine kürzere Quote für eine längere Fahrt gibt (directional-Test: 0.00 %). Dafür ist die
validation-MAE 0.08 min größer als bei H0 (4.67 gegen 4.59 min).

- **R2 (besser als die Regel):** ja (4.67 gegen 5.48 min, Baseline).
- **R3 (alle Boroughs, beide Taxi-Typen):** Slices Manhattan 4.20, Brooklyn 7.56, Queens 7.37, Bronx 9.67, Staten Island
  7.45; yellow 4.67, green 4.53; mittlerer Fehler auf dem 1 %-Ausschnitt yellow −2.885, green −2.528 min.
- **R4 (300 ms):** ja (1.23 ms für das Modell).
- **Tests:** alle drei bestanden (directional 0.00 %, Rauschen +0.0130, Taxi-Typ 0.000 min).
- **R5 (Rebuild aus dem Run-Datensatz):** Run 17: Snapshot, git commit, Einstellungen (mit `monotonic_cst`), Features und
  Modelldatei in `lake.ml.runs` und `lake.ml.run_costs`.
  Neu gebaut mit `uv run python src/rebuild_run.py --run-id 17` (nur aus dem Datensatz; Lake heute bei Snapshot 93):
  Features aus Snapshot 87, train ganz (3,657,774 Fahrten), validation 1,801,028 Fahrten, Einstellungen
  `{'loss': 'squared_error', 'early_stopping': 'auto', 'random_state': 42, 'monotonic_cst': +1 für trip_distance}`;
  validation-MAE gespeichert 4.670268319919, neu gebaut 4.670268319919 min (Unterschied 3.7e-14 min, Rundung der
  Gleitkomma-Summe); Vorhersagen gegen die gespeicherte Modelldatei `data/models/run_17.joblib`: größter Unterschied
  0.000e+00 min. Code des Runs: Commit `9907286` (nicht dirty); der Trainings-Code hat sich seitdem geändert, das
  Ergebnis nicht. Fit-Zeit beim Neubau 20.4 s (beim ursprünglichen Run 22.5 s; die Zeit schwankt mit der Last im Container).
- **Early stopping (`early_stopping="auto"`, zufällige 10 % von train, siehe Step 1):** Trotzdem war H0 auf validation,
  das nach der Zeit getrennt ist, am besten; in der Praxis funktioniert es also.
- **Was validation nicht sagt:** In validation gibt es keinen Schnee und keine Feiertage, also lernt (und prüft) das
  Modell das nicht. Die validation-MAE von H0m ist optimistisch: H0m wurde nach dem Blick auf validation ausgewählt; die
  ehrliche Zahl gibt der test-Split einmal in Lab 6.
