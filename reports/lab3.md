# Lab 3 report — Training data you can trust and rebuild

Numbers, tables and queries may be transferred by the agent (ask it to). Hypotheses, findings and decisions are written by you.
Instructions: [labs/lab3.md](../labs/lab3.md) · your plan: [docs/design/lab3.md](../docs/design/lab3.md) ·
decision table: [reports/lab2.md](lab2.md)

## Rules

| Decision table # | `exclusion_reason` | Condition (short) | Rows expected (Lab 2) | Rows flagged now | Difference explained |
|---|---|---|---|---|---|
| 1 | | | | | |

- `count(clean.trips)` = …, `count(staging.trips)` = …
- **One reason or several, label quality or scope** (your decision and why):

## Snapshots

| Snapshot ID | Commit message | What changed | Rows in `clean.trips_model` |
|---|---|---|---|
| | | | |

- **Hypothesis** (what `clean.trips` looks like at the first snapshot):
- **Check:**

## Splits

| Split | Trips in `clean.trips` | Trips in `clean.trips_model` | yellow | green |
|---|---|---|---|---|
| train | | | | |
| validation | | | | |
| test | | | | |

### Development sample

| Pickup borough | Full train split (%) | Development sample (%) | `LIMIT` (%) |
|---|---|---|---|
| Manhattan | | | |
| ... | | | |

**Finding:**

## Run 1 — the current rule

- **Hypothesis:**
- Run ID, snapshot ID, git commit:

| Slice | N | MAE (min) |
|---|---|---|
| all validation trips | | |
| Manhattan | | |
| ... | | |
| yellow / green | | |
| Flex Fare / other | | |

**Finding:**

## Audit drill (R5)

- **Rule change and reason:**
- **Run 2** (snapshot, overall validation MAE):
- **Rebuilding run 1** (the query you used):

```sql
```

- Run 1 recorded MAE: … · rebuilt MAE: …
- **Hypothesis and answer: could the Lab 2 warehouse have done this?**

## Interpretation

What did this lab change about how far you trust your number for the current rule? Use chapter-4 terms
(sampling, selection bias, label quality, lineage, splits, versioning).
