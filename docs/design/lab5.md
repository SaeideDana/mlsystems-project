# Lab 5 – Plan: ein Modell wählen, tunen und beurteilen

Anleitung: [labs/lab5.md](../../labs/lab5.md). Report: [reports/lab5.md](../../reports/lab5.md).
Features: die 13 Features von Run A aus Lab 4 ([docs/design/lab4.md](lab4.md)), ohne Zonen-IDs (Lab 4, Entscheidung 7).

## Tuning (Step 2)

### Suchraum

| Parameter | Bereich | Skala |
|---|---|---|
| `learning_rate` | 0.02 – 0.3 | log |
| `max_iter` | 100 – 600 | linear (ganzzahlig) |
| `max_leaf_nodes` | 15 – 255 | log (ganzzahlig) |
| `min_samples_leaf` | 20 – 2,000 | log (ganzzahlig) |
| `l2_regularization` | 0.001 – 10 | log |
| `max_features` | 0.3 – 1.0 | linear |

Fest: `loss="absolute_error"`, `early_stopping=False`, `random_state=42` (AGENTS.md "Model development").

- **Begründung:** Wir nehmen diese Bereiche, weil es der Vorschlag des Labs ist.
- **Budget und Ablauf (labs/lab5.md):** 30 Trials, einer nach dem anderen; Sampler `TPESampler(seed=42)`; jeder Trial wird
  auf einem Sample von 300,000 train-Fahrten gefittet (`USING SAMPLE reservoir(300000 ROWS) REPEATABLE (42)`) und mit der
  MAE auf allen validation-Fahrten bewertet. Der beste Trial wird auf allen Januar-Fahrten neu gefittet: Run H2.

### Erwartung für den test-Split

Aufgeschrieben in Lab 5, vor dem Öffnen des test-Splits (Lab 6 prüft sie). H2s validation-MAE: 4.7782 min (optimistisch: die Einstellungen wurden nach dem
validation-Score gewählt).

- **Erwartung:** Die test-MAE von H2 wird **höher** als 4.7782 min.
- **Begründung:** Der test-Split sind neue Daten; das Tuning hat eine Kombination ausgewählt, die auf validation gut war,
  auch durch Zufall. Im test-Zeitraum (15.–28. Februar) gibt es Schnee und Feiertage, in validation nicht, also hat das
  Modell das nicht gelernt. Und train ist weiterhin der Januar, der schneller war als der Februar.

## Empfehlung (Step 5)

- **Modell für das Deployment: H0m** (Run 17: `HistGradientBoostingRegressor` mit den Voreinstellungen und
  `monotonic_cst` +1 für `trip_distance`), weil H0m nie eine kürzere Quote für eine längere Fahrt gibt (directional-Test
  0.00 %); dafür ist die validation-MAE 0.08 min größer als bei H0 (4.67 gegen 4.59 min; beide optimistisch, weil das
  Modell nach dem Blick auf validation gewählt wurde). Zuerst war H0 gewählt; H0
  besteht den directional-Test nicht (5.74 %). Early stopping (zufällige 10 %): trotzdem war H0 auf dem zeitlich
  getrennten validation am besten. Details und Belege: [reports/lab5.md](../../reports/lab5.md), Step 5.
