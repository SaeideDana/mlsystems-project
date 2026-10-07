# Lab 2 — Know your data: exploratory data analysis

**Goal:** before you clean anything or train anything, find out what the data actually says and what it means for the business.
By the end, you have evidence-backed decisions on (1) which trips and which label values you trust, (2) which trips are in
scope for QuoteCab, and (3) how good the current rule is that a model has to beat. You implement these decisions as
cleaning rules at the start of the next lab. Today you only look and decide.

**Read first:** [project-brief.md](project-brief.md). From now on every decision is argued with the client: *what does this mean for QuoteCab?*

Merge the lab material first (see [COURSE.md](../COURSE.md)): `git fetch upstream --tags && git merge lab2`.

---

## Why EDA comes before cleaning

In Lab 1 `clean.dq_report` only **counted** problems: negative fares, zero distances, dropoff before pickup, ...
A count does not tell you what to do. A trip with zero minutes can be a cancelled ride, a broken clock in one vendor's
meters, or a refund booking. Each of these needs a different decision. Deleting all of them "because they look wrong" can
remove a whole vendor, a whole borough, or the very trips your client cares about.
Look first, then decide, then write the rule (next lab), with a reason for every row you remove.

## Who does what

| The agent | You |
|---|---|
| writes the queries and the notebook | choose the questions (your plan) |
| produces tables and figures | write a hypothesis *before* you see them |
| answers follow-up requests | read every table and figure yourself: is it fair, what is N? |
| copies results into `reports/lab2.md` when you ask (numbers, tables, figures) | write hypotheses, findings and decisions into `reports/lab2.md` |

`AGENTS.md` lets the agent transfer results into the report, but not write hypotheses, findings or decisions. That part is yours,
and it is what we ask about in the check-off.

**Do not paste this sheet into the agent.** Prompt with *your* questions, one at a time. The interesting findings
almost never come from the first plot; they come from the second and third prompt, when you ask *"why does this look like that?"*

---

## Step 1 — Brief and plan

1. Read the brief. Update the **ML problem** section of your `README.md` (business objective, ML objective, metric,
   inputs at booking time) and note in `reports/lab2.md` what changed compared to your Lab 1 answer.
2. Pick questions from the [question bank](#question-bank) below (at least one per theme, A–D) and add your own.
   Write them into `docs/design/lab2.md` as chains *business question → data question → evidence → decision*,
   drawn as one Mermaid `flowchart LR`:

   ```mermaid
   flowchart LR
       B1["R2: quotes must beat the current rule"] --> Q1["How noisy is the duration label?"]
       Q1 --> E1["quantiles and log-scale histogram, by vendor"]
       E1 --> D1["valid label range, rows excluded"]
   ```

   The *evidence* nodes become your prompts in step 3.

## Step 2 — Set up the notebook

One prompt, for example:

> *Create `notebooks/lab2_eda.ipynb` for the exploratory analysis in labs/lab2.md. First cell: connect to warehouse.duckdb
> read-only with the resource settings from AGENTS.md. Add a helper that saves a matplotlib figure to reports/figures/
> with a caption line for N and filters. Then show the row count of staging.trips per service_type.*

Check: does the notebook run, and do the row counts match what you remember from Lab 1?

## Step 3 — Work through your questions

For every question in your plan:

```mermaid
flowchart LR
    H["write the hypothesis<br/>reports/lab2.md"] --> P["prompt: the evidence<br/>from your plan"]
    P --> R["read the result<br/>fair? N? filters?"]
    R -->|"surprising"| F["follow-up prompt<br/>drill down"]
    F --> R
    R -->|"understood"| W["write finding +<br/>decision row"]
```

**Worked example** (theme A, the first question; the rest is yours):

| | |
|---|---|
| Question | Which trips have missing values, and can we just drop them? |
| Hypothesis (you) | *"A few percent of rows have NULLs, scattered randomly. Dropping them is harmless."* |
| Prompt 1 | *Run SUMMARIZE on staging.trips per service_type and show column, null_percentage, min, max.* |
| You see | Several columns have the **same** NULL share. That smells like one group of trips, not random gaps. |
| Prompt 2 | *For the columns with NULLs, count the NULLs broken down by VendorID and payment_type. Sort by count.* |
| You see | (find out) |
| Prompt 3 | *Show 10 example rows of the group with the most NULLs, and look up the meaning of its codes in seeds/.* |
| Prompt 4 | *Copy the NULL breakdown table into reports/lab2.md under Q1 → Evidence.* |
| You write | the finding, and a row in the decision table: *keep / flag / exclude*, rows affected, business reason. |

Keep the prompts that mattered in `docs/prompts.md`.

---

## Question bank

### A — Missing values and odd records

Work on `staging.trips` (all rows, before any cleaning), split by `service_type`.

- Which columns are NULL *together*? For which vendors and payment types?
- Are there pickups outside the requested months? (Your `dq_report` counted them. Now look at them.)

You must be able to explain:
- Which NULLs belong to a particular kind of trip (the value cannot exist there), and which look like scattered gaps?
- What would `DROP rows WITH NULL` do to your data, and which trips would vanish?

### B — The label

Duration = dropoff time − pickup time, in minutes.

- Quantiles (0.1 %, 1 %, 50 %, 99 %, 99.9 %), min, max, a histogram with a log-scale x axis.
- Durations ≤ 0, over 3 hours, over 24 hours: how many, and **from which vendor**?
- Implied speed = distance / duration. Which speeds are impossible in New York?

You must be able to explain:
- Your label definition: which duration range counts as valid, and why. Argue with the brief: which trips would QuoteCab ever quote?
- What the shape of the distribution means for the metric (MAE or RMSE?). Use the $0.70/min exchange rate from the brief.

### C — Who is the customer?

The model learns from all trips but will quote **app-booked** trips.

- Flex Fare trips (`payment_type = 0`) vs. metered trips: share, pickup borough, median duration.
- Rate codes: how many airport and negotiated-fare trips are there, and what do their durations look like?

You must be able to explain:
- Do all trips in the data look like the trips QuoteCab will quote? Where do they differ?
- Which trips, if any, are out of scope for duration-based quotes. Excluding them is a business decision, not a cleaning step.

### D — The rule to beat

Compute the **current rule from the brief (R2)**: predict the median duration of past trips between the same two zones.

- QuoteCab runs it like this: medians from **last month's** trips (January), used for this month's quotes (February).
  Zone pairs never seen in January fall back to the global median.
- Use your label definition from theme B. Compare with "always predict the global median".
- MAE overall, per pickup borough, and per taxi type, in minutes and dollars.

You must be able to explain:
- Which slice the rule serves worst, and what that means for requirement R3.
- How the number changes if you change your label definition. Why that matters for comparing pairs' results.

---

## Watch the agent

The agent can produce fifty plots in a minute. Only you can say which plot answers which question, and whether it is
misleading. `AGENTS.md` asks the agent to avoid these, but check anyway:

- *"Sample" = `LIMIT 100000`.* The first rows of a file are the first hours of the month, not a sample.
- *Mean of a heavy tail.* One meter left running for five days moves the mean. Look at quantiles.
- *Linear axes.* Durations and distances need a log scale to show anything beyond the bulk.
- *Outliers removed before they were described.* Then the plot hides exactly what you were supposed to find.
- *Pandas on the whole month.* Aggregate in DuckDB, plot the aggregate.

## Deliverables (for the oral check-off)

- [ ] `docs/design/lab2.md`: your analysis plan (Mermaid)
- [ ] `README.md`: ML problem updated from the brief
- [ ] `notebooks/lab2_eda.ipynb`: runs from top to bottom
- [ ] `reports/lab2.md`: per question hypothesis, evidence, finding; the **decision table**; the numbers for the current rule
  (evidence and numbers may be transferred by the agent, hypotheses, findings and decisions are written by you)
- [ ] `reports/figures/`: every figure the report uses, with title, axis units, N and filters
- [ ] `docs/prompts.md`: your key prompts, including the follow-ups
- [ ] Everything committed and pushed (without `data/` and `*.duckdb`)

The decision table is the input for the next lab: there the agent turns each row into a cleaning rule in the pipeline.

## Oral check-off

We open one of your figures and ask: *what does this show, is the plot fair, what did you decide because of it, and what
does that mean for QuoteCab?* Then we point at a row of your decision table and ask how many trips it affects and why.
**We choose which partner answers.**
