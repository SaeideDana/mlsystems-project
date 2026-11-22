# Lab 5 report — Choosing, tuning and judging a model

Numbers, tables and queries may be transferred by the agent (ask it to). Findings and decisions are written by you.
Instructions: [labs/lab5.md](../labs/lab5.md) · your design: [docs/design/lab5.md](../docs/design/lab5.md) ·
run A: [reports/lab4.md](lab4.md)

## A second model family

**Hypothesen vor den Runs (geschrieben vor dem Lauf):**
1. H1 wird besser als H0, weil H1 den Median vorhersagt.
2. H0 und H1 werden besser als Run A, weil die Fehler jedes Mal (mit jedem Baum) besser werden. Der Random Forest ist
   bei einer Quote vielleicht schneller, weil er parallel arbeitet.

| Run | Model, settings | Run ID | Validation MAE (min) | Signed error | Manhattan | Brooklyn | Queens | Bronx | Staten Island | Flex Fare / other |
|---|---|---|---|---|---|---|---|---|---|---|
| rule | zone-pair median | | | | | | | | | |
| A | random forest (Lab 4) | | | | | | | | | |
| H0 | gradient boosting, defaults | | | | | | | | | |
| H1 | gradient boosting, absolute error | | | | | | | | | |

| Model | Fit time (s) | Peak memory (MB) | Model file (MB) | One quote, median of 1,000 (ms) |
|---|---|---|---|---|
| random forest (A) | | | | |
| H1 | | | | |

- **Loss** (what does each loss predict?):
- **Early stopping** (which rows does it hold out by default, and why is that a problem?): Mit `early_stopping="auto"`
  (H0) hält scikit-learn zufällig 10 % der Trainingszeilen zurück (`validation_fraction=0.1`, bei mehr als 10,000 Zeilen).
  Das ist ein Problem, weil die Zeiten nicht durcheinandergemischt werden sollten (zufällige 10 % aus dem Januar sind
  Nachbarn der Trainingsfahrten), und weil wir einen Teil der Daten (10 %) für das Lernen verlieren.
- **Zone IDs as categories** (the error, and what it means):

## Tuning

- Search space (or link to `docs/design/lab5.md`), budget, sample size, sampler and seed:
- Best trial (number, parameters, validation MAE):
- Parameter importances:
- Rerun of the same study (same result?):

| Run | Run ID | Validation MAE (best trial, 300k rows) | Validation MAE (refit, all of January) | Gain vs. H1 | Gain vs. A | Seed noise |
|---|---|---|---|---|---|---|
| H2 (tuned) | | | | | | |

- **Your expectation for the test split** (higher or lower than H2's validation MAE, and why):

**Findings** (was the tuning worth it, compared with Lab 4's features and with the seed noise?):

## Learning curve

| Training rows | 50,000 | 100,000 | 200,000 | 500,000 | 1,000,000 | 2,000,000 | all |
|---|---|---|---|---|---|---|---|
| Validation MAE | | | | | | | |

**Finding** (more data or better features?):

## Behavioural tests

| Test | Measured effect | Passes? |
|---|---|---|
| +1 mile of `trip_distance` | | |
| ±10 % noise on `trip_distance` | | |
| taxi type swapped | | |
| if a test failed: the fix you tried (e.g. `monotonic_cst`) and its MAE | | |

**Finding** (is the taxi-type effect fair?):

## Recommendation

Which model goes into deployment, and why? Use chapter-6 terms (baseline, model selection, tuning, experiment tracking,
learning curve, perturbation / directional tests, slices). What does the validation split not tell you
about it?
