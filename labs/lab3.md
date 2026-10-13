# Lab 3 — Training data you can trust and rebuild

**Goal:** turn your Lab 2 decisions into training data. By the end:

1. every row of your decision table is a **rule** in the pipeline that *flags* trips instead of deleting them,
2. `clean.trips` is a **versioned** table: every load and every rule change is a snapshot you can go back to,
3. the data is **split by time** into train, validation and test, the same way for all pairs,
4. the current rule from the brief (R2) has been trained and evaluated once as **run 1**, and the run records exactly which
   data it used,
5. you have passed the **audit drill**: after a rule change, you rebuild run 1's training data and reproduce its number (R5).

**Read first:** chapter 4 (lecture slides), your `reports/lab2.md` (the decision table is today's input), requirement R5 in
[project-brief.md](project-brief.md).

Merge the lab material first (see [COURSE.md](../COURSE.md)): `git fetch upstream --tags && git merge lab3`.
No new Python packages: DuckLake is a DuckDB extension (`INSTALL ducklake`), the agent knows the setup from `AGENTS.md`.

---

## Why this lab

In Lab 2 you decided which trips and which labels to trust. Today those decisions become code, and two questions from the
brief become concrete:

- **Requirement R5:** *"Which model and which training data produced the quotes on date X?"* Your current `warehouse.duckdb`
  cannot answer this: every pipeline run replaces `clean.trips`, and last week's version is gone.
- **Requirement R2:** a model must beat the current rule *on future trips*. So we evaluate on trips that come after the training
  data, never on a random mix.

## Who does what

As in Lab 2: the agent writes the SQL and Python, runs it, and may copy results into `reports/lab3.md`.
You write the plan, the hypotheses, the findings and every decision. `AGENTS.md` now has rules for this lab
(section *Training data*): read them once, so you can tell when the agent breaks them.

---

## Step 1 — Plan

Draw your target design in `docs/design/lab3.md` before the first prompt, as one Mermaid `flowchart LR`. It must contain:

- where the rules run, and which tables or views come out (`clean.trips` with an `exclusion_reason` column, a view
  `clean.trips_model` with the rows the model may learn from),
- which tables live in DuckLake (the versioned lake) and which stay in `warehouse.duckdb`,
- the three splits and where they are defined,
- run 1: what it reads, what it computes, and where it writes its record.

A skeleton to start from (replace the `...` nodes, add the rest; label every edge with the file that will do the step):

```mermaid
flowchart LR
    subgraph WH["warehouse.duckdb"]
        STG["staging.trips"]
    end
    subgraph LAKE["DuckLake: data/lake"]
        CT["clean.trips"]
    end
    STG -->|"sql/...: rules"| CT
    CT --> M["..."]
```

Below the diagram, a table: one row per row of your Lab 2 decision table, with the `exclusion_reason` value you will use and
the number of rows you expect (from Lab 2). Fill in the expected rows **before** the first prompt:

| Decision table # | `exclusion_reason` | Condition | Label quality or scope? | Rows expected |
|---|---|---|---|---|

Two decisions to make and justify in the design:

- **One reason or several?** A trip can break two rules (vendor 7 *and* over 3 hours). First match wins, or keep all reasons?
  What does each choice do to the counts per reason?
- **Label quality or scope?** "We do not trust this duration" (vendor 7's clock) is not the same as "QuoteCab would never quote
  this trip" (negotiated fares). Same column, or two?

## Step 2 — Rules: flag, don't delete

Have the agent implement the rules as SQL in `sql/`. `clean.trips` keeps **every** row of `staging.trips`; a rule only writes a
reason. `clean.trips_model` selects the rows without a reason.

Check, and put into the report:

- the number of rows per `exclusion_reason`, next to the number you expected in your design. Explain every difference.
- `count(clean.trips) = count(staging.trips)`. If not, a rule deletes rows.

## Step 3 — Versioning with DuckLake

Move `clean.trips` (and `clean.trips_model`) into DuckLake, so that every pipeline run is a **snapshot** with an ID and a
commit message. Then simulate how data arrives in production:

1. Run the pipeline for **January only**. Commit message e.g. `load 2026-01`.
2. Run it for **January and February**. Commit message e.g. `append 2026-02`.
3. List the snapshots (`FROM lake.snapshots()`) and copy the list into the report.

Hypothesis first: what does `clean.trips` look like at the first snapshot? Then check with
`FROM lake.clean.trips AT (VERSION => <id>)`.

## Step 4 — Splits and a development sample

The splits are **fixed for all pairs**, so that pairs can compare results:

| Split | Pickup time | Used for |
|---|---|---|
| train | 2026-01-01 to 2026-01-31 | fitting (today: the zone-pair medians) |
| validation | 2026-02-01 to 2026-02-14 | comparing models and choices |
| test | 2026-02-15 to 2026-02-28 | **locked**: count rows, compute no metrics until the model lab |

Have the agent define the splits in **one** place in `sql/`. Report the number of trips per split in `clean.trips` and in
`clean.trips_model`, per taxi type.

Then build a **development sample** of the train split for fast experiments, with `USING SAMPLE reservoir(... ROWS) REPEATABLE (42)`.
Compare its borough mix with the full train split, and with what `LIMIT` would have given. Final numbers are never computed on
the development sample.

## Step 5 — Run 1: the current rule, trained and recorded

Implement the current rule from the brief as if it were a model:

- **fit:** median duration per (pickup zone, dropoff zone) on the **train** split; the global train median for pairs never seen,
- **evaluate:** MAE on the **validation** split: overall, per pickup borough, per taxi type, and for Flex Fare trips
  (`payment_type = 0`) vs. the rest.

Every run writes a record into the lake (a table of runs and a table of metrics per slice). It contains at least: run ID, time,
the **snapshot ID it read**, the git commit of the code, the split definition, the number of training and validation rows, and
the metrics.

Hypothesis first: will the validation MAE be closer to your Lab 2 number (January → all of February) or not? Which borough is worst?

## Step 6 — The audit drill (R5)

1. Change one rule. Pick something you would really consider, e.g. a different upper cut-off, or excluding a rate code you
   flagged as out of scope. New snapshot, with a commit message that says what changed and why.
2. Run the rule again: **run 2**. Compare with run 1.
3. *The regulator asks about run 1.* Using only what run 1 recorded, rebuild its training and validation data and recompute its
   overall MAE. It must match exactly. Put the query you used and both numbers into the report.
4. Hypothesis and check: could you have done step 3 with your Lab 2 `warehouse.duckdb`? Why not?

---

## Optional

- **Random vs. time split:** fit the medians on a random half of January and evaluate on the other half. Compare with your
  validation MAE. What would you have promised QuoteCab with the random number?
- **Importance weights:** weight validation trips by pickup borough so that their mix matches the Flex Fare trips (lecture,
  importance sampling). How much does the MAE change?
- **Why does validation differ from Lab 2?** Plot the rule's MAE per day of February. What happens on which days?

## Watch the agent

- **Deleting instead of flagging.** A `WHERE` or `DELETE` in the build of `clean.trips`. Row counts must match staging.
- **Leaking the future.** Medians computed on all trips (including validation), a random split, or `ORDER BY random()`.
- **A run without lineage.** The snapshot ID read *after* the training data, or not at all; a run on uncommitted code.
- **Destroying history.** `ducklake_expire_snapshots`, `ducklake_cleanup_old_files`, or deleting files under `data/lake/`.
  `AGENTS.md` forbids them. History is the point of this lab, and `data/lake/` cannot be re-created from the source files.
- **A peek at test.** Any metric on the test split.
- **`LIMIT` as a sample.** Still not a sample.

## Deliverables (for the oral check-off)

- [ ] `docs/design/lab3.md`: your plan (Mermaid) and the rule table with expected counts
- [ ] `sql/`: rules, splits, run 1 / run 2 queries; `docs/architecture.md` updated by the agent
- [ ] `reports/lab3.md`: rule counts vs. expectations, snapshot list, split counts, development sample check, run 1 and run 2
  metrics, the audit drill with its query; hypotheses, findings and decisions written by you
- [ ] `docs/prompts.md`: your key prompts
- [ ] Everything committed and pushed (without `data/` and `*.duckdb`)

## Oral check-off

We point at an `exclusion_reason` in your report and ask how many trips it flags, which decision it comes from, and why it
flags instead of deleting. Then we pick one of your runs and ask you to **rebuild its training data, live**. Finally: why is
validation after train, and what would a random split have told QuoteCab? **We choose which partner answers.**
