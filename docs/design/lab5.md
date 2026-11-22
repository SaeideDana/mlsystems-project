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

*(noch offen: vor dem Öffnen des test-Splits in Lab 6 aufschreiben)*

## Empfehlung (Step 5)

*(noch offen)*
