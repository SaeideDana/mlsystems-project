# Lab 4 — Features that exist at booking time

**Goal:** give the model information it may use when the rider taps "book", and nothing else. By the end:

1. **weather and holidays** are in your warehouse, aligned to the pickup hour: the weather loaded by a Python ETL step, once as
   it was *measured* and once as it was *forecast*,
2. a **feature table** in the lake holds only booking-time features, and for every feature you can say when it becomes known
   and on which rows it was computed,
3. **a random forest with fixed settings** has been trained once on these features and recorded as a run, next to the current
   rule from Lab 3,
4. you have run a **leakage experiment**: run A and three runs that each add one leak, and you can explain every gap,
5. you have built **features of your own**, each tested against run A as its own run,
6. you know which of your features the validation split **cannot** judge.

**Read first:** chapter 5 (lecture slides), requirement R1 in [project-brief.md](project-brief.md), your `reports/lab3.md`
(splits, run 1).

Merge the lab material first (see [COURSE.md](../COURSE.md)): `git fetch upstream --tags && git merge lab4`.
One new package: `uv add scikit-learn`.

---

## Why this lab

Requirement R1 says: only information that exists at booking time. In Lab 2 you saw that a trip row does not say when each of
its values became known: `fare_amount` sits next to `PULocationID`, but one is computed when the meter stops and the other
is known before the trip. A model does not care. It uses whatever makes its error small, and a feature from the future makes
the error very small, until the model is in production.

Two questions guide the whole lab:

- **When is this value known?** If the answer is "after the rider tapped book", it is not a feature.
- **On which rows was this statistic computed, as of when?** If the answer includes the trip itself or anything after it,
  the validation number is too good.

Our data has no booking time. We use the **pickup time as the booking time**: QuoteCab's riders book a few minutes before
pickup, so the difference is small, but say so wherever it matters.

## Who does what

As before: the agent writes the SQL and Python, runs it, and may copy results into `reports/lab4.md`. You write the
findings and every decision. `AGENTS.md` has a new section *Features*: read it once, so you can tell when the agent breaks it.

---

## Step 1 — New data: December, weather, holidays

**December as history.** Every statistic over other trips comes from the calendar month *before* the trip (step 2), so the
January trips need December 2025. Load it like your other months (yellow and green, same TLC download URLs as in Lab 1),
through your Lab 3 rules, into `clean.trips`, but in no split. Check that train, validation and test keep their row counts
(a handful of trips with a January pickup arrive in the December file and join train: say how many).

**Weather.** Have the agent write a Python script that downloads hourly weather for one point in New York, Central Park
(latitude 40.7812, longitude −73.9665), for January and February 2026 from [Open-Meteo](https://open-meteo.com/), from
**two** sources:

| Source | Endpoint | What it is | Documentation |
|---|---|---|---|
| observed | `https://archive-api.open-meteo.com/v1/archive` | the weather as it was measured, known days later | [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) |
| forecast | `https://historical-forecast-api.open-meteo.com/v1/forecast` | the weather as it was forecast at the time | [Historical Forecast API](https://open-meteo.com/en/docs/historical-forecast-api) |

Both are free for non-commercial use and need no API key. One request per source is enough; keep it at that. Both take the
same parameters:

| Parameter | Value | Why |
|---|---|---|
| `latitude`, `longitude` | `40.7812`, `-73.9665` | Central Park; the response tells you the grid point the model actually used |
| `start_date`, `end_date` | `2026-01-01`, `2026-03-01` | dates in GMT; the range must reach into March 1 to cover the local evening of Feb 28 |
| `hourly` | `temperature_2m,precipitation,snowfall` (more if you like, e.g. `rain,wind_speed_10m`) | at least these three |
| `timeformat` | `unixtime` | timestamps as seconds since 1970 in UTC, no time-zone guessing |
| `timezone` | **leave it out** | see below |

The forecast request, for example (paste it into a browser to see the answer):

```
https://historical-forecast-api.open-meteo.com/v1/forecast?latitude=40.7812&longitude=-73.9665&start_date=2026-01-01&end_date=2026-03-01&hourly=temperature_2m,precipitation,snowfall&timeformat=unixtime
```

The answer is nested JSON: `hourly.time` is a list of timestamps, and every variable is a list of the same length
(`hourly.temperature_2m`, …); units are in `hourly_units`. Keep the JSON unchanged under `data/raw/weather/`, flatten it in
Python into one row per hour, and land one table per source in `raw` (ETL: why is that the right choice here, and not ELT?
Chapter 3).

Time zones: TLC timestamps are local New York time without a time zone. Open-Meteo's `timezone=America/New_York` looks like
the fix but is not: it applies the UTC offset of the day you send the request to the whole range and ignores daylight saving
time (see the API docs): requested in summer time, January comes back one hour off; requested in winter, it looks right.
Your result would depend on the day you ran the script. So request GMT as above and convert to New York time in SQL.

Check, and put into the report: the number of hours per source (59 days × 24 = 1,416 local hours), NULLs, and one alignment
check: the hour with the most precipitation in February, and the number of trips and the median speed in that hour and in the
same hour a week earlier.

**Holidays.** Load `seeds/holidays.csv` into `raw` like the other seeds (check that `raw.holidays` exists afterwards: some
pipelines load seeds only in a full run). The school calendar covers January to June 2026 only.

February 23 had about a fifth of a normal day's trips. What does the weather say?

## Step 2 — Features

Write the **feature table** into `docs/design/lab4.md`: one row per feature. It is the allow-list the agent builds from, and
the test below checks the lake against it.

| Feature | Built from | Known when? | Computed on which rows? | Why it should help |
|---|---|---|---|---|
| `hour_of_day` | pickup time | at booking | — (per row) | rush hour is slower |
| `zone_pair_median` | durations of past trips | at booking | the calendar month before the pickup month | it is the current rule |
| `trip_distance` | the meter's distance, standing in for the planned route | at booking (assumption, see below) | — (per row) | longer trips take longer |
| ... | | | | |

Decisions to make and justify, in the same file:

- **Rush hour:** which hours, on which days? Take the edges from a plot of your data (Lab 2: speed by hour), not from the book.
- **Holidays:** `seeds/holidays.csv` has three calendars (`federal`, `ny_state`, `nyc_schools`). Which ones become features,
  as one flag or several?
- **Unseen zone pairs:** the zone-pair median has no value for pairs without trips in the month before. What is the fallback?
- **Distance:** QuoteCab's map service plans the route, so the route distance is known at booking. Our data has only
  `trip_distance`, the distance the meter measured during the trip. We use it as a stand-in for the planned route. Write the
  assumption down: in which direction is the stand-in optimistic?
- **Flex Fare:** is `payment_type = 0` a feature? For QuoteCab's own trips it is known at booking. For the other trips,
  `payment_type` is recorded at payment.

Have the agent build the feature table as SQL in `sql/`, in the lake, with an **explicit column list**: exactly the features
of your table, plus the label, the split and the columns you need for slices (borough, taxi type, Flex Fare). Every
statistic over other trips (the zone-pair median, its fallbacks) comes from the **calendar month before** the trip's pickup
month: December for January trips, January for February trips. Never from the trip's own month: that contains the trip
itself and the trips after it. Fill values and encoders are fitted on train only.

`fare_amount` and the other columns measured during or after the trip do **not** go into the feature table. The leakage run
in step 4 gets `fare_amount` from a separate view. `trip_distance` is the one exception, as the stand-in for the planned
route.

Check, and put into the report:

- the number of rows of the feature table = the number of split rows of `clean.trips_model`, per split,
- NULLs per feature and split,
- a test in `tests/` that fails if the feature table has a column that is not in your feature table in `docs/design/lab4.md`.

## Step 3 — One model, fixed settings

The model and its settings are fixed for all pairs. **No tuning**: that is chapter 6, and tuning on validation would spend the
validation split before we need it. Gradient-boosted trees come with the tuning lab.

| Model (scikit-learn) | Settings |
|---|---|
| `RandomForestRegressor` | `n_estimators=100, max_samples=0.1, min_samples_leaf=50, max_features=0.5, n_jobs=2, random_state=42` |

Fit on train, evaluate on validation, and record every run like run 1 in Lab 3 (snapshot ID read first, git commit, split
definition, row counts, metrics per slice), plus the model, its settings and the feature list. One run needs about 2 GB:
train one run at a time.

Decide how the zone IDs go into the model, and write down why: as numbers, or only through the zone-pair median?
(One-hot is out: two times 260 columns over 3.6 million rows do not fit into the pod's memory.)

Compare with the current rule **on the same rows**: if you changed a rule in the Lab 3 audit drill, that is your latest rule
run (run 2), not run 1. Does the forest beat the rule? Which slice gains most?

## Step 4 — The leakage experiment

Four runs, all with the random forest from step 3: run A, and three runs that each change **one** thing compared with it:

| Run | Features |
|---|---|
| A | your booking-time feature table |
| B | A + `fare_amount` |
| C | A, but the zone-pair median of the trip's **own** period (January for train, Feb 1–14 for validation) instead of the month before |
| D | A, but **observed** weather instead of the forecast |

Put into the report: the validation MAE of every run, and for runs A and B the permutation importance of the features (on a
sample of validation, `USING SAMPLE reservoir(...) REPEATABLE (42)`). Then explain each gap compared with run A, overall
**and per slice**: which run would QuoteCab regret in production, and how much? Which of the leaks would you have noticed
without run A next to it?

## Step 5 — Features of your own

Run A is the honest baseline. Now make it better: find new booking-time features that lower the validation MAE. There is no
list to pick from. Some questions to start from:

- Where is run A worst (look at the slices), and what would QuoteCab know at booking about those trips?
- What does `zone_pair_median` not know about this particular trip?
- Which of the lecture's moves (look up, join, aggregate, cross, put on a circle) have you not used yet?

For each feature, add a row to the feature table (built from, known when, computed on which rows, why it should help), then
train run A + that feature (runs E1, E2, …) with the same model and settings, and compare with run A, overall and per slice.
One feature per run, so every gain has one cause. A feature that does not help is a result too, if you can explain why.

The rules of the lab apply to your features as well: booking time only, statistics from the month before, and the allow-list
test from step 2 must pass with the new columns. A gain that looks too good is a reason to check for leakage first.

## Step 6 — What can validation judge?

For each feature, compare the splits: how many holiday days (per calendar) fall into train, validation and test? Which share of
trips per split is on zone pairs without trips in the month before? Which weather (snow, rain) occurs in which split?

Which of your features can the validation split not judge, and what does that mean for what you tell QuoteCab about them?

---

## Optional

- **A point-in-time feature:** the median duration of trips on the same zone pair in the hour before pickup. Build it twice:
  over trips that *started* in that hour (naive) and over trips that *ended* before pickup (correct). How do the two differ,
  and why? Could QuoteCab compute this feature in production from TLC data?
- **Feature importance, two ways:** for the random forest, compare its built-in importance with permutation importance.

## Deliverables (for the oral check-off)

- [ ] **Architecture:** `docs/architecture.md` with an SVG diagram of your Lab 4 pipeline as built: December as history,
  the weather ETL, the holidays, the feature table(s), the training script and the run records. The agent draws it with a
  script and keeps it up to date (AGENTS.md); you check that it matches the code.
- [ ] `docs/design/lab4.md`: the feature table incl. your own features, and your decisions
- [ ] `src/`, `sql/`, `tests/`: weather ETL, feature table, training script, the allow-list test
- [ ] `reports/lab4.md`: weather and holiday checks, feature table checks, all runs with slices, your own features, the
  coverage table; findings and decisions written by you
- [ ] `docs/prompts.md`: your key prompts
- [ ] Everything committed and pushed (without `data/` and `*.duckdb`)

## Oral check-off

We point at a node of your architecture diagram and at a column of your feature table, and ask what it does, when it is known
and on which rows it was computed. Then: explain the gap between run A and runs B and C, and why your best own feature helps
(or why it did not). Finally: which of your features can your validation split not judge?
**We choose which partner answers.**
