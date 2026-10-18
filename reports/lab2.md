# Lab 2 report — Exploratory data analysis

Evidence and numbers may be transferred by the agent (ask it to). Hypotheses, findings and decisions are written by you.
Instructions: [labs/lab2.md](../labs/lab2.md) · brief: [labs/project-brief.md](../labs/project-brief.md) ·
your plan: [docs/design/lab2.md](../docs/design/lab2.md)

Figures go into `reports/figures/` and are embedded here: `![caption](figures/name.png)`.
Every figure states N and the filters applied.

## ML problem: what changed since Lab 1
In Lab 1 lag der Fokus der README.md auf der Ausführung der Datenpipeline. In Lab 2 wurde das ML-Problem anhand der Anforderungen von QuoteCab zum ersten Mal genauer beschrieben.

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
