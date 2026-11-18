# Lab 6 — QuoteCab goes live

**Goal:** put your recommended model from Lab 5 behind a quote service that QuoteCab's app could call. By the end:

1. the **test split has been opened once**, for your model and the rule, and you can explain how its number compares
   with your written expectation from Lab 5,
2. the model is **registered** with everything needed to answer *which model made the quotes on date X?* (R5),
3. a **quote service** answers `POST /quote` with a duration and an arrival time, computing its features with
   **the same SQL** that built your training features,
4. a **skew test** proves that the service and the training pipeline give identical predictions for the same trips,
5. you know the **latency** of a whole quote, where it goes, and how it behaves under load (R4: < 300 ms),
6. every quote is **logged**, so the next lab can watch the model in production.

**Read first:** chapter 7 (lecture slides), requirements R4 and R5 in [project-brief.md](project-brief.md), your
`reports/lab5.md` (your recommendation and your test-split expectation).

Merge the lab material first (see [COURSE.md](../COURSE.md)): `git fetch upstream --tags && git merge lab6`.
New packages: `uv add fastapi uvicorn httpx`.

---

## Why this lab

Until now every prediction was made in a batch: load a split, predict all rows, compute a metric. QuoteCab needs one
prediction at a time, within 300 ms of a rider entering the destination, for a trip that has not happened. That is
**online prediction**, and the book's three modes help to place it:

| Mode | Our case? |
|---|---|
| batch prediction (batch features) | precomputed quotes per zone pair and hour: but the planned distance and the weather are only known per request |
| **online prediction with batch features** | **this lab:** the month-before medians, the calendar and the weather forecast are prepared in batch; the request brings zones, time, taxi type and distance |
| online prediction with streaming features | later: e.g. "how slow is traffic in the last 15 minutes" (not in our data) |

The book's warning for this setting: **two pipelines, one for training and one for serving, are a common source of
bugs**. A feature computed slightly differently at serving time does not crash anything. The model just quotes worse,
and no metric from Lab 5 can see it. In this lab there is only **one** feature definition, used by both.

Deployment scenario: QuoteCab switches your model on for bookings from **February 15, 2026** (the start of the test
split). The service quotes those bookings with the batch features of the month before (January), exactly as the
training rows of February were built.

## Who does what

As before: the agent writes the code, runs it, and may copy results into `reports/lab6.md`. You decide the request
format, read the results and write every decision. `AGENTS.md` has a new section *Deployment*: read it once.

---

## Step 1 — Open the test split, once

The test split (Feb 15–28) was locked since Lab 3. Now it gives **one** honest number for the model you recommended in
Lab 5, for your **untuned** random forest of Lab 4 (run A: its settings were fixed, never chosen by a score), and for the
rule on the same rows. Have the agent write a script that:

- loads the model of a run from its record (not a fresh fit), with the features of the snapshot that run read,
- evaluates it, and once also the rule (the medians stored with your rule run) on all test rows, overall and per slice,
- records both as runs with `eval_split = 'test'`, and **refuses to run a second time** for the same model run.

Put both next to the validation numbers into the report. Then compare with the expectation you wrote down in Lab 5.

- Is the test MAE higher or lower than validation? Look at the rule before you explain it: the rule was not tuned
  on anything. What does its change tell you about the two periods?
- Which number measures the optimism of tuning on validation better: the model's MAE, or its **gain over the rule**
  on the same rows? Compare the gain of your tuned model with the gain of the untuned forest, on validation and on test.
- If the forest now looks better on test: do you switch? What would that do to the test number?
- After this step the test split is spent too. What would you need for the next honest number?

## Step 2 — Register the model

Write a model registry table in the lake (`ml.model_registry`): the run, the model file and its **sha256**, the lake
snapshot whose batch features the service must load, validation and test MAE, a status (`serving` / `retired`) and
since when. Exactly one row is `serving`. A new deployment retires the previous row and records its end time.

- With the registry, the run records and the quote log (step 6): how do you answer *"which model and which training
  data produced the quote for booking X on February 20?"* (R5) Write the query into the report.

## Step 3 — One feature definition for training and serving

Refactor your Lab 4 feature SQL so that it is a **function of a request table**: a `SELECT` that reads a relation
`requests` (one row per booking: pickup zone, dropoff zone, pickup time, taxi type, planned distance, and an id) and
joins the batch feature tables (month-before statistics and their fallbacks, calendar, weather forecast, zones).

- In training, `requests` is a view over the booking columns of `clean.trips_model`. Rebuild `features.trips` with it
  and check that **run A's features did not change** (same rows, same values; compare with the previous snapshot).
- In the service, `requests` is a one-row table built from the HTTP request.

Then draw the request path into `docs/architecture.md`: which tables are batch features, which values come with the
request, and where they meet.

## Step 4 — The quote service

Have the agent write `src/serve.py` with FastAPI:

- `POST /quote` with pickup time (New York local time), pickup and dropoff zone, taxi type and planned distance;
  the answer has the duration, the arrival time and the id of the model that made it. Decide which requests the
  service refuses (validation errors), and write the rules into your design.
- **At startup, once:** read the serving row of the registry, check the file's hash, load the model, and copy the
  batch feature tables of the registered snapshot into an in-memory DuckDB. Per request, nothing reads the lake.
- **Per request:** the request becomes `requests`, your feature SQL turns it into the model input (same columns, same
  order as in training), the model predicts.

Start it with `uv run uvicorn serve:app --app-dir src --port 8000` and send a few quotes with `curl` (or FastAPI's page
`/docs`). Look at one of your own trips from the test split: what does the service quote, what did the trip take?

## Step 5 — The skew test

Write `tests/test_skew.py`: take a fixed sample of test trips (`trip_id % 1000 = 0`), send each through the service
(FastAPI's `TestClient`, no server needed), and compare every answer with the **batch** prediction of the same model on
the same trip from `features.trips`. The test passes only if they are **identical** (difference < 1e-9 min), not
"close", and not "the MAE is about the same".

- How many sample trips does your service refuse, and why? What does that say about training data that the service
  would never accept?
- Break it on purpose once: change one feature in the service only (e.g. the weather of the GMT hour, or the
  statistics of the wrong month). Does the test catch it? What does the **MAE on test** do with that bug? Could you
  have found the bug by looking at the MAE?

## Step 6 — Latency against R4

Write `src/load_test.py`: send 1,000 real test-split bookings to the running service, one at a time, 8 at a time and 32
at a time, and report the median, p95, p99 and maximum of the **whole request** measured by the client. Have the service
return its own timings for the parts (features, predict, log) and report those too.

- Where do the milliseconds go? Is the model the expensive part?
- What happens to p95 and to the quotes per second with 8 and with 32 concurrent requests? Up to how many waiting
  riders does R4 hold on your two cores?
- How many quotes per second does QuoteCab need? Estimate it from the data: bookings per hour in the busiest hour of
  the test period, if QuoteCab quoted every taxi trip in New York. How much headroom does your service have?

## Step 7 — Log every quote

Every quote is logged with its inputs, the features the model saw, the prediction, the model id and the latency, in
`data/quotes.duckdb`. Measure what the log costs per request in step 6.

- The next lab watches the model with this log. Which column will it need that you do not have yet? (Hint: what
  is the actual duration of a quoted trip, and when do you learn it?)

---

## Optional

- **Batch prediction as the contrast:** precompute a quote for every zone pair × hour of the week. How many rows? Which
  feature can a precomputed table not have? How much worse is it on test, and would it make a useful fallback?
- **A live quote:** a booking for *now* needs this month's forecast (Open-Meteo's forecast API, at request time) and the
  statistics of last month. What breaks in your service?

## Deliverables (for the oral check-off)

- [ ] **Architecture:** `docs/architecture.md` with the SVG diagrams updated for Lab 6: the request path (request →
  feature SQL → model → response, log) next to the training path, both reading the same feature SQL; the registry
- [ ] `docs/design/lab6.md`: request format and what the service refuses, how R5 is answered, your latency budget
- [ ] `src/`, `sql/`, `tests/`: test evaluation, registry, refactored feature SQL, service, skew test, load test
- [ ] `reports/lab6.md`: test vs. validation for model and rule, the R5 query, skew test result, latency table,
  quote log cost; findings and decisions written by you
- [ ] `docs/prompts.md`: your key prompts
- [ ] Everything committed and pushed (without `data/` and `*.duckdb`)

## Oral check-off

We point at a node of your architecture diagram and ask what it does. Then: was your test-split expectation right, and
what does the rule's test number tell you? Show that your service and your training pipeline compute the same
features. Which bug would your skew test catch that the test MAE would not? Where do the milliseconds of one quote go,
and what happens under load? Which model made the quote for booking X on February 20, and on which data was it trained?
**We choose which partner answers.**
