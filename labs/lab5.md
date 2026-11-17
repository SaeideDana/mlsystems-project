# Lab 5 — Choosing, tuning and judging a model

**Goal:** turn run A into a model you could defend in front of QuoteCab. By the end:

1. a **second model family**, gradient-boosted trees, has been compared with your random forest on the same features, by
   error *and* by cost (fit time, model size, time for one quote),
2. it has been **tuned with Optuna** on the validation split, every trial recorded, and you can say why its validation
   MAE is now optimistic and what the locked test split will be for,
3. a **learning curve** tells you whether more data or better features is the next step,
4. **behavioural tests** check that the model reacts to its inputs the way a quote should,
5. you can recommend one model to take into deployment, with its slices, and say what you do *not* know yet.

**Read first:** chapter 6 (lecture slides), requirements R2–R5 in [project-brief.md](project-brief.md), your
`reports/lab4.md` (run A and its slices).

Merge the lab material first (see [COURSE.md](../COURSE.md)): `git fetch upstream --tags && git merge lab5`.
One new package: `uv add optuna`.

---

## Why this lab

In Lab 4 the model and its settings were fixed, so every gap between runs had one cause: the features. Now the model
itself becomes a choice, and every choice you make by looking at a score *uses up* the data you looked at. Tune thirty
settings on the validation split, pick the best, and its validation MAE is no longer an estimate of the future: you have
selected it, among other things, for being lucky on Feb 1–14.

That is what the three splits are for:

| Data | Used for | After this lab |
|---|---|---|
| train, January | fitting | |
| validation, Feb 1–14 | tuning and choosing: Optuna's trials, then comparing the finished models | **spent**: its numbers are optimistic for everything you chose by them |
| test, Feb 15–28 | one honest number for the model you deploy | **locked** until the deployment lab |

Nothing in this lab reads the test split, not even to count errors.

## Who does what

As before: the agent writes the code, runs it, and may copy results into `reports/lab5.md`. You choose the search space,
read the results and write every decision. `AGENTS.md` has a new section *Model development*: read it once.

---

## Step 1 — A second model family

Fit scikit-learn's `HistGradientBoostingRegressor` on run A's features, twice:

| Run | Settings |
|---|---|
| H0 | scikit-learn's defaults (only `random_state=42`) |
| H1 | `loss="absolute_error", early_stopping=False, max_iter=300, learning_rate=0.1, max_leaf_nodes=63, random_state=42` |

Record both like every run since Lab 3, and compare them with your random forest run A, overall and per slice.

- Why does the loss matter for an MAE comparison? What does each loss predict: the mean or the median duration?
- Read the documentation of `early_stopping`. With the defaults it is on for our data. Which rows does it hold out, and why is
  that a problem for us?
- Zone IDs go in as numbers (as in Lab 4). Try `categorical_features` for `PULocationID` once and read the error.

**Cost**, for the random forest and H1: fit time, peak memory, model file size, and the time for **one** quote (predict one
row, repeat 1,000 times, report the median). Requirement R4 allows 300 ms for the whole quote, not only the model.

## Step 2 — Tuning with Optuna

Have the agent write a tuning script for `HistGradientBoostingRegressor`:

- **objective:** MAE on all validation rows, fitted on a sample of 300,000 train rows
  (`USING SAMPLE reservoir(300000 ROWS) REPEATABLE (42)`), so one trial takes about a minute on two cores,
- **fixed:** `loss="absolute_error"`, `early_stopping=False`, `random_state=42`,
- **search space:** your choice; a reasonable start:

  | Parameter | Range |
  |---|---|
  | `learning_rate` | 0.02 – 0.3, log scale |
  | `max_iter` | 100 – 600 |
  | `max_leaf_nodes` | 15 – 255, log scale |
  | `min_samples_leaf` | 20 – 2,000, log scale |
  | `l2_regularization` | 0.001 – 10, log scale |
  | `max_features` | 0.3 – 1.0 |

- **budget:** 30 trials, **one at a time** (two in parallel do not fit into the pod),
- **sampler:** `TPESampler(seed=42)`, study stored in SQLite under `data/` so it survives a restart,
- **record:** every trial in a lake table (snapshot, git commit, parameters, validation MAE, fit time).

Then refit the best parameters on **all of January** and evaluate on validation: run H2.

Put into the report: the best trial and its parameters, its validation MAE next to H2's, and the gain over H1 and over
run A. Which parameters mattered (`optuna.importance.get_param_importances`)? Would a rerun of the same study give the
same result? Try it.

- How far apart are the best trials? Is the gain of the best over the tenth-best larger than the seed noise (refit H2 with
  `random_state=0`)?
- Why is H2's validation MAE optimistic? Will its test MAE be higher or lower, and why? Write your expectation down now;
  the deployment lab opens the test split and checks it.

## Step 3 — Learning curve

Fit H2's settings on samples of train (50,000, 100,000, 200,000, 500,000, 1,000,000, 2,000,000 rows and all) and evaluate
each on validation. Plot validation MAE over the number of training rows (log scale).

Is the curve still falling at 3.6 million rows? What would one more month of data buy, compared with your best feature from
Lab 4?

## Step 4 — Behavioural tests

Write tests in `tests/` that load your tuned model (H2) and a fixed 1 % of validation rows (`trip_id % 100 = 0`) and check:

- **directional:** one more mile of `trip_distance` never makes the quote shorter on average, and for at most 5 % of trips,
- **perturbation:** ±10 % noise on `trip_distance` (the planned route will not match the meter) raises the MAE by less
  than a fifth of the model's gain over the rule,
- **taxi type:** how far does the quote move if only the taxi type changes? Report it; decide whether that is fair (R3).

Print the measured effects (`pytest -s`) and put them into the report. A test that fails is a finding, not something
to make green by loosening the threshold: report it and explain it. For the directional test, scikit-learn's boosters
accept `monotonic_cst`, which forbids a shorter quote for a longer route. What does the constraint cost in MAE?

## Step 5 — Your recommendation

One model goes into deployment. Write down which (RF, H0, H1, H2, …) and why: validation MAE overall and per slice against
the rule (R2, R3), cost (R4), what the tests showed, and how you would rebuild it from its record (R5).
What does the validation split **not** tell you about it (weather, holidays, Lab 4 step 6)?

---

## Optional

- **Random vs. TPE:** run a second study with `RandomSampler(seed=42)` and the same budget. Plot both histories.
- **Pruning:** report the validation MAE every 50 iterations (`staged_predict`) and let `MedianPruner` stop bad trials early.
  How much time does it save?

## Deliverables (for the oral check-off)

- [ ] **Architecture:** `docs/architecture.md` with the SVG diagram updated for Lab 5: tuning study and trial
  table, the runs H0–H2, the tests
- [ ] `docs/design/lab5.md`: your search space and why, your test-split expectation, the recommendation
- [ ] `src/`, `sql/`, `tests/`: tuning script, behavioural tests
- [ ] `reports/lab5.md`: runs with slices and cost, tuning result, learning curve, test results;
  findings and decisions written by you
- [ ] `docs/prompts.md`: your key prompts
- [ ] Everything committed and pushed (without `data/` and `*.duckdb`)

## Oral check-off

We point at a node of your architecture diagram and ask what it does. Then: which data did your tuning look at, and what
does that mean for H2's validation MAE? What will the test split be for? Rebuild one run from its record. Which borough does your model serve worst, and why? Which model do you take
into deployment, and what don't you know about it yet?
**We choose which partner answers.**
