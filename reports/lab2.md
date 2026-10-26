# Lab 2 report — Exploratory data analysis

Evidence and numbers may be transferred by the agent (ask it to). Hypotheses, findings and decisions are written by you.
Instructions: [labs/lab2.md](../labs/lab2.md) · brief: [labs/project-brief.md](../labs/project-brief.md) ·
your plan: [docs/design/lab2.md](../docs/design/lab2.md)

Figures go into `reports/figures/` and are embedded here: `![caption](figures/name.png)`.
Every figure states N and the filters applied.

## ML problem: what changed since Lab 1
In Lab 1 lag der Fokus der README.md auf der Ausführung der Datenpipeline. In Lab 2 wurde das ML-Problem anhand der Anforderungen von QuoteCab zum ersten Mal genauer beschrieben.

- **Label:** jetzt präzise definiert als `trip_duration = dropoff_time − pickup_time` in Minuten.
  Welcher Wertebereich gültig ist, entscheiden wir erst nach der EDA (Theme B).
- **Business objective:** neu ist der Kunde QuoteCab. Die Vorhersage dient einem verbindlichen
  Festpreis (Flex Fare, `payment_type = 0`) und einer Ankunftszeit vor der Fahrt.
  Vorhersagefehler kosten damit direkt Geld.
- **Baseline (R2):** Ein Modell wird nur eingesetzt, wenn es den Median der historischen Dauer
  pro Zonenpaar auf *zukünftigen* Fahrten schlägt (Januar → Februar). In Lab 1 gab es keine Baseline.
- **ML objective (R3):** nicht nur insgesamt genau, sondern ohne systematische Über- oder
  Unterschätzung in einem Borough oder bei einem Taxi-Typ. Wir werten deshalb auch pro Slice aus.
- **Metric:** MAE als Hauptmetrik, weil sie interpretierbar ist (1 Minute ≈ $0.70);
  RMSE ergänzend, um große Ausreißer-Fehler sichtbar zu machen.
- **Inputs (R1):** nur Informationen, die zum Buchungszeitpunkt bekannt sind (Zonen, Datum/Uhrzeit,
  Taxi-Typ). `trip_distance`, `fare_amount` und `tip_amount` sind ausgeschlossen (Leakage).

## Questions

Copy this block once per question from your plan.

### Q1 — _question_
- **Theme:** A / B / C / D
- **Hypothesis** (written before the first prompt):
- **Evidence:** figure or table (agent may transfer)
- **Follow-ups** (what surprised you, what you asked next):
- **Finding:**
- **Decision:** row # in the decision table

## The rule to beat (theme D)

Medians from January, applied to February, with your label definition from theme B. The agent may fill in the numbers.

| Predictor | MAE (min) | MAE ($ at $0.70/min) |
|---|---|---|
| global median | | |
| zone-pair median | | |

| Slice | MAE zone-pair rule (min) | N trips |
|---|---|---|
| Manhattan | | |
| ... | | |

**Interpretation:**

## Decision table

One row per decision. The next lab turns each row into a cleaning rule in the pipeline.

| # | Finding | Evidence (figure or table) | Decision (exclude / flag / fix / keep) | Rows affected | Business reason |
|---|---|---|---|---|---|
| 1 | | | | | |
