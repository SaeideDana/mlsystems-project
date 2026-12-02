# Lab 7 — QuoteCab, seven months later

**Goal:** watch your deployed model in production for seven months, without retraining it. By the end:

1. every new monthly file has been **checked before loading**, and you know how many things actually changed,
2. the service's **batch features are refreshed** every month, and you know what happens if nobody does it,
3. QuoteCab's bookings from **March 1 to September 30, 2026** have been quoted by your frozen model and logged,
4. the quotes have their **labels** (the actual durations), with daily metrics next to the rule on the same quotes,
5. you can tell from the numbers whether **the model got worse or the city did** (R6),
6. you have **drift results without labels** (Evidently) and know which of them to trust,
7. you have an **alert policy**, replayed over the seven months, with its false and missed alerts.

**Read first:** chapter 8 (lecture slides), requirement R6 in [project-brief.md](project-brief.md), your
`reports/lab6.md` (your serving model, its validation and test numbers, your quote log).

Merge the lab material first (see [COURSE.md](../COURSE.md)): `git fetch upstream --tags && git merge lab7`.
New package: `uv add "evidently~=0.7.23" "pandas<3"`. Evidently 0.7 does not import with pandas 3 yet; your Lab 1–6
code gives the same results with pandas 2.3 (we checked on the reference solution). Check that yours does too: rerun
your skew test after the change.

---

## Why this lab

Until now every number came from data the model was built around: January to learn, February to choose and to test.
In production the data keeps coming, and the model does not change unless someone changes it. Chapter 8's question:
how do you notice that it has stopped being good enough, and how do you tell that apart from a city that simply got
slower for everybody?

Scenario: QuoteCab runs the model you registered in Lab 6 from **March 1 to September 30, 2026**. Nobody retrains it
(that is the next lab). What changes every month are the batch features the service needs: the statistics of the
month before and the weather forecast. TLC has published the trips up to September 2026, so we can replay those seven
months and see what QuoteCab would have seen.

Labels: the label of a quote is the actual duration of the trip, known at dropoff. For QuoteCab's own trips that is
minutes after the quote; for us it is in the TLC file of that month.

## Who does what

As before: the agent writes the code, runs it, and may copy results into `reports/lab7.md`. You decide the reference,
the thresholds and the alert policy, read the results, and write every finding. `AGENTS.md` has a new section
*Monitoring*: read it once.

---

## Step 1 — New data, checked before loading

Have the agent download yellow and green trips for **2026-03 to 2026-09** and write `src/check_raw.py`: it compares
every new monthly file with the file of **January 2026** (the month your model learned from) **before** anything is
loaded, and writes one row per (file, check) into a lake table `monitoring.raw_checks` with a status `ok` / `warn` /
`fail`:

- columns and their types (new, missing, changed),
- the row count,
- the share of missing values per column,
- a few value checks of your choice (e.g. zero distance, pickups outside the file's month, unknown zones, the Flex
  Fare share),
- new values in the code columns (`VendorID`, `RatecodeID`, `payment_type`).

Decide the thresholds yourself and write them into your design. Then load the months with your pipeline: add a
`production` split (`2026-03-01` to `2026-10-01`) to your split definition, extend whatever ends in February (calendar,
weather), and ingest.

- How many warnings did your checks produce? How many **different things** happened? If the two numbers differ a lot,
  which columns move together, and how would you change your checks?
- Did your pipeline notice anything about the new files on its own? What happened to columns it did not know?
- Your staging reads the raw files schema-on-read (chapter 3). Try it on two small Parquet files: which schema
  changes does it report **loudly**, which pass **silently** (a new column, a renamed column, a type change, a new
  code value)? Which of the silent ones would reach the model as a missing value? Does your raw check catch them?
- Rebuild your features. Are the **train and validation** features identical to the Lab 6 snapshot? Did the **test**
  split change? Why, and is your Lab 6 test number still reproducible?

## Step 2 — Refresh the batch features

Your service from Lab 6 loads its batch feature tables at startup from a lake snapshot written in the registry.

- Which snapshot is that, and what does it contain? What would the service use as "statistics of the month before"
  for a booking on May 12, and as its weather forecast?

Give the service (and the replay in step 3) a way to load the batch features of a **newer** snapshot, the one your
monthly refresh job writes, without changing the model or its registry row. Write in your design which snapshot pins
what: the model, the training data, the serving features.

## Step 3 — Replay the production period

Write `src/replay_production.py`: it quotes a fixed sample of production bookings (`trip_id % 100 = 0`, the same
`trip_id` numbering as your features) **month by month in time order** with the serving model and **the service's
own feature SQL**, and logs every quote in the format of your Lab 6 quote log, plus the feature snapshot it used.
Use the batch path (one feature-SQL run per month over all requests of the month): your skew test showed it gives the
same answer as the HTTP path.

Run it twice into two log tables: **with** the monthly refresh (run 1, the system as designed), and **without** it
(run 2: the service keeps the tables of its training snapshot). Run 2 is a bug we stage on purpose: no line of code is
wrong, only the monthly job never ran. Nothing in your system will tell you about it on its own; that is the point.

- How many quotes per month? How many have a missing feature, with and without the refresh?

## Step 4 — Labels arrive late

Write `src/monitor_labels.py`: it joins every logged quote with its actual duration and writes, per log and per day, a
lake table `monitoring.daily_metrics` with: number of quotes, MAE, mean signed error, **the rule's MAE on the same
quotes** (the zone-pair median of the month before), the gain over the rule, the share of quotes with a missing
feature, and how many of the day's quotes were still unlabelled at the end of that day.

- Fill the monthly table in the report. Which months are bad for the model? Which are bad for the rule too?
- Compare with your Lab 6 test and validation numbers. Is the model getting worse?
- Edge cases: look at single quotes, not only days. Which share of the quotes is off by more than 15 minutes, and
  how much of the total error do they carry? What do they have in common: unusual inputs (zones 264/265, Unknown
  and Outside of NYC) or ordinary bookings on a bad day? Is the rule just as wrong on them?

## Step 5 — Windows

Have the agent draw (scripted SVG, `src/figures_lab7.py`, into `reports/figures/`): the MAE per day, over the last
7 days and cumulative since March 1; the model's 7-day MAE next to the rule's and the gain; and the refresh vs. no
refresh comparison.

- Which weeks does the cumulative curve hide?
- In which weeks did the model get worse **and** the rule did not? Those are the model's weeks; the others are the city's.

## Step 6 — Drift without labels (Evidently)

Write `src/monitor_drift.py`: per ISO week of the log, compare every model input **and the quote** with a reference
sample, with Evidently's `DataDriftPreset`, and write one row per (log, week, column) into `monitoring.drift`
(method, score, threshold, drifted). Decide the reference and write down why. Compute PSI **by hand** for one numeric
feature and compare it with Evidently's result.

- Which test does Evidently actually use at your sample sizes, and with which threshold? (Hint: it decides by the
  size of the **reference**, not of the week.)
- Which inputs drift almost every week? Is that a problem?
- Which signal moves **before** the MAE does, which moves **without** the MAE moving, which never moves **although**
  the MAE does?
- What does the drift job do on the log without refresh?

## Step 7 — An alert policy, replayed

Write your alert policy into `docs/design/lab7.md`: for each alert the signal, the window, the threshold (taken from
the validation period, never from production), whether it needs labels, who would get it, and the text of the alert.
At least one alert with labels and two without. Then write `src/monitor_alerts.py`, which replays the policy over
the seven months for both logs.

- How many alerts fired, how many in weeks where the model really got worse, how many such weeks did each alert miss,
  and how late was the first one?
- Pick one alert and diagnose it: the model or the city? Which slices? Write what you would do. (Do **not** retrain:
  that decision is the next lab's.)

---

## Deliverables (for the oral check-off)

- [ ] **Architecture:** `docs/architecture.md` with the SVG diagrams updated for Lab 7: the monitoring path (raw
  checks, refresh, replay, labels, drift, alerts) next to the serving path; which snapshot the service loads
- [ ] `docs/design/lab7.md`: raw-check thresholds, the reference for drift, the alert policy with reasons
- [ ] `src/`, `sql/`: raw checks, refresh, replay, labels, drift, alerts, figures
- [ ] `reports/lab7.md`: raw-check summary, monthly table, figures, drift summary, alert replay; findings written by you
- [ ] `docs/prompts.md`: your key prompts
- [ ] Everything committed and pushed (without `data/` and `*.duckdb`)

## Oral check-off

We point at a node of your architecture diagram and ask what it does. Then: how many things happened in your raw files,
and how many warnings did you get? Where does your service get the statistics for a booking in May? Your MAE alert
fired in a week: was the model worse, or the city? Which logged field tells you which tables the service used? Which signal would have caught your worst week without labels?
Evidently says the temperature drifts every week: retrain? **We choose which partner answers.**
