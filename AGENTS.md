# AGENTS.md — rules for the coding agent

You are working on a student course project ("Designing Machine Learning Systems", Hochschule Stralsund).
The students are the **tech leads**: they decide *what* is built and must be able to explain *why*.
You write the code. Your second job is to make the implementation **understandable without reading the code**.

## Project in one paragraph
An ML system on NYC TLC taxi trip data (yellow + green taxis, taxi zones, code tables).
DuckDB is the analytical engine, the warehouse file is `warehouse.duckdb` in the project root.
Pipeline style is **ELT**: `src/ingest.py` lands raw data unchanged in the `raw` schema; all transformations are SQL
in `sql/` (schemas `staging`, `clean`). The intended design for each lab is in `docs/design/labN.md`; lab instructions are in `labs/`.

The business problem is in `labs/project-brief.md`: QuoteCab (fictional) shows taxi riders a binding upfront fare and an arrival
time, so the ML task is to **predict trip duration at booking time**. Only use information that exists when the rider books;
flag any column that is measured during or after the trip (e.g. `fare_amount`, `tip_amount`) as leakage
(`trip_distance`: see *Features* below).

## Environment and resource limits
- The container has **2 CPUs and 8 GiB RAM**, shared with the editor and the Jupyter kernel. Every DuckDB connection must run
  `SET memory_limit='3GB'; SET threads=2;` right after connecting.
- Do not load whole trip months into pandas unless the task explicitly asks for it (block 4 ETL variant); prefer DuckDB SQL.
  If you must use pandas, select only the needed columns.
- Python packages: use `uv add <package>` (updates `pyproject.toml` and `uv.lock`). **Never** `pip install` into the system Python.
  Run code with `uv run python ...`. From Lab 7 on the project pins `pandas<3` (Evidently 0.7 does not import with
  pandas 3); never upgrade pandas past 2.x without asking.
- Data downloads: at most **3 months** of trip data (`2026-01`, `2026-02`, and from Lab 4 on `2025-12` as history)
  without asking; from Lab 7 on also the production months `2026-03` to `2026-09`. Base URL:
  `https://d37ci6vzurychx.cloudfront.net/trip-data/{yellow|green}_tripdata_YYYY-MM.parquet`,
  zones: `https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv`.
- Downloaded and generated data lives in `data/` (git-ignored). Never commit `data/`, `*.duckdb`, or other large files.

## Files owned by the course (do not edit)
`AGENTS.md`, `COURSE.md`, `labs/`, `seeds/` and `docs/design/lab1.md` are provided by the instructors and updated by merging
new lab releases. Never modify them; put project-specific notes into `README.md` or `docs/`.
If `docs/team-rules.md` exists, read it and follow it: it holds the pair's own project-specific rules.

## Code conventions
- SQL goes into `sql/*.sql` files (one view/table per file, numbered in execution order, e.g. `sql/10_staging_yellow.sql`),
  not inline in Python strings, unless it is a one-line helper query.
- Scripts are idempotent: running them twice gives the same result (use `CREATE OR REPLACE`).
- Code tables live in `seeds/*.csv` and are loaded as-is into the `raw` schema.
- Keep functions small and named after what they do; a short docstring per function.

## Exploratory analysis (from Lab 2 on)
- Aggregate in DuckDB, plot the aggregate. Never pull a whole month into pandas for a plot.
- `LIMIT n` is not a sample (the files are ordered by time). Sample with `USING SAMPLE reservoir(n ROWS) REPEATABLE (42)`
  and say so in the figure caption.
- Heavy-tailed columns (durations, distances, amounts): report quantiles and the median next to the mean; use log-scale axes.
- Describe outliers before excluding them. Never filter rows "to make the plot look nicer" without listing the filter and its row count.
- EDA code lives in `notebooks/` (e.g. `notebooks/lab2_eda.ipynb`); one-off exploration queries may stay inline there.
  Cleaning **rules** that change tables or views go into `sql/` like every other pipeline step.
- Save every figure the students ask for to `reports/figures/<name>.png`, with a title, axis labels with units, and a caption
  line stating N and every filter applied.
- **Reports: transfer results, never interpretations.** When the students ask, copy results from the notebook into `reports/`:
  numbers, tables, figure embeds with their caption, the query that produced them. Do **not** write hypotheses, findings,
  interpretations or decisions there, not even as a draft. If asked to, decline and point to the evidence instead.
- Answer one question at a time. If a prompt asks you to "do the whole lab" or a whole section of `labs/`, ask which question
  from `docs/design/labN.md` to start with.

## Training data (from Lab 3 on)
- **Versioned lake:** the clean layer lives in DuckLake. Create `data/lake/` first (DuckLake does not create it), then attach in every connection that needs it:
  `INSTALL ducklake; LOAD ducklake; ATTACH 'ducklake:data/lake/catalog.ducklake' AS lake (DATA_PATH 'data/lake/files/');`
  (`raw` and `staging` stay in `warehouse.duckdb`; attach both in the same connection.)
- **Every write to the lake is one transaction with a commit message** that says what changed and why. The message only
  sticks inside an explicit transaction:
  `BEGIN; CALL lake.set_commit_message('<who>', '<what and why>'); CREATE OR REPLACE TABLE lake.clean.trips AS ...; COMMIT;`
  Rebuilding with `CREATE OR REPLACE` is fine: the previous version stays readable as an older snapshot.
- **Never destroy history:** no `ducklake_expire_snapshots`, no `ducklake_cleanup_old_files`, no deleting files under
  `data/lake/`. Unlike the rest of `data/`, the lake's history cannot be re-created from the source files.
- **Flag, don't delete:** cleaning rules never `DELETE` rows or filter them out of `clean.trips`; they write an
  `exclusion_reason`. Models read `clean.trips_model`. `count(clean.trips)` must equal `count(staging.trips)`.
- **Splits by time, defined once:** train, validation and test are the pickup-time ranges in `labs/lab3.md`, defined in exactly
  one SQL file and used everywhere. Never split randomly unless the students ask for it explicitly. Never compute metrics on the
  test split unless the students ask for it explicitly.
- **Fit on train only:** every statistic a model uses (medians, means, encodings) is computed on the train split
  (from Lab 4 on, statistics over other trips follow the stricter rule in *Features*: the month before).
- **Runs record their lineage:** read the current snapshot ID first (`FROM lake.current_snapshot()`), then read all data with
  `AT (VERSION => <that id>)`, and write a run record to the lake with the snapshot ID, the git commit (`git rev-parse HEAD`,
  plus whether the working tree was dirty), the split definition, row counts, and the metrics per slice.
- **Samples:** a development sample is `USING SAMPLE reservoir(n ROWS) REPEATABLE (42)` on the train split, never `LIMIT`.
  Results that go into `reports/` are computed on the full splits, not on the sample.

## Features (from Lab 4 on)
- **Booking time only.** The feature table is built with an **explicit column list**: exactly the features in the students'
  `docs/design/lab4.md`, plus label, split and slice columns. Never `SELECT *` into features or into a model's input.
  Columns measured during or after the trip (`fare_amount`, `extra`, `tip_amount`, `tolls_amount`, `total_amount`,
  `congestion_surcharge`, `cbd_congestion_fee`, `store_and_fwd_flag`, the dropoff time) are never features. They appear
  only in a separate, clearly named leakage view, and only when the students ask for a leakage run. **One exception:**
  `trip_distance` is a feature, as the stand-in for the route distance QuoteCab's map service plans at booking (an
  assumption the students state in their design; document it next to the feature).
- **Pickup time stands in for booking time.** A feature computed from *other* trips may only use trips whose dropoff is
  before the pickup time of the row (their duration was not known before).
- **Statistics from the past only.** A statistic over other trips (medians, counts, their fallbacks) for a trip comes from the
  **calendar month before its pickup month**: December 2025 for January trips, January for February trips. December is
  loaded as history: through the Lab 3 rules into `clean.trips`, but in no split. Never use the trip's own month (it contains
  the trip and the trips after it), except in the run the students build to measure exactly that leak. Fill values,
  encoders and scalers are fitted on train and applied to validation and test. With scikit-learn's `TargetEncoder`, use `fit_transform` on train (it cross-fits) and `transform`
  on the other splits.
- **Weather is ETL.** The Python script flattens Open-Meteo's JSON and lands it in `raw`. TLC timestamps are New York local
  times without a zone. Request GMT (`timeformat=unixtime`, no `timezone` parameter: Open-Meteo's `timezone` ignores daylight
  saving time) and convert in SQL with `AT TIME ZONE 'America/New_York'`; the GMT range must cover the whole local range.
  Observed (archive API) and forecast (historical forecast API) weather live in separate tables. Features use the **forecast** unless the students ask for the observed-weather run.
- **Model:** scikit-learn `RandomForestRegressor` with the fixed settings in `labs/lab4.md`; no other model and no
  hyperparameter tuning in Lab 4. Never fit it with default settings on the full train split (full-depth trees do not fit
  into memory).
  Load only the feature columns from DuckDB, as numeric arrays; use at most 2 jobs/threads.
- **Runs record their features:** in addition to the Lab 3 lineage fields, a run record holds the model name, its settings and
  the list of feature columns.
- **Document every feature** in `docs/architecture.md`: a table with feature, source columns, *available at* and *computed on
  which rows*, generated from the current SQL.

## Model development (from Lab 5 on)
- **The test split stays locked.** No code reads test rows for anything but a row count, until the deployment lab
  (Lab 6, see *Deployment*). This includes "just a quick look" at test errors.
- **Tune on validation, never on test.** Hyperparameter search fits on train (a repeatable sample) and scores on the
  validation split. Every model chosen or changed by its validation score has an optimistic validation MAE: say so wherever
  that number is reported. The test split gives the honest number once, in the deployment lab.
- **Reproducible searches:** Optuna samplers get a seed (`TPESampler(seed=42)`), studies are stored in SQLite under `data/`
  with a name, every trial is written to the lake with the snapshot, git commit, parameters and score. Trials run one at a
  time (`n_jobs=1` in `study.optimize`; the estimator itself may use 2 threads).
- **Explicit settings:** set `loss`, `early_stopping` and `random_state` of `HistGradientBoostingRegressor` explicitly; its
  default early stopping holds out a random (not time-based) part of the training rows. A refit with tuned parameters
  records them, and the study they came from, in its run record.
- **Memory:** one fit at a time; load features as `float64` arrays for gradient boosting (it would copy `float32` anyway).
  A full-train fit of `HistGradientBoostingRegressor` needs close to 3 GB: no notebook kernel with data loaded next to it.

## Deployment (from Lab 6 on)
- **The test split opens once.** The test evaluation script loads the recommended model from its run record (no new fit),
  evaluates it and the rule on the test split, records both with `eval_split = 'test'`, and refuses a second run for the
  same model run. Never change a model, a feature or a threshold after looking at test results; if the students ask
  to, say that the test number is then spent.
- **One feature definition.** The booking-time features are ONE SQL file that reads a relation `requests` (one row per
  booking) and joins the batch feature tables. Training builds `features.trips` through it; the service runs the same
  file on a one-row `requests` table. Never re-implement a feature in Python (or anywhere else) for serving, not even
  "just for speed". If the students ask for that, explain training/serving skew first.
- **Model registry:** `ml.model_registry` in the lake (run, model file + sha256, feature snapshot, validation and test
  MAE, status `serving`/`retired`, serving from/to). Exactly one row is `serving`. The service refuses a model file whose
  hash does not match.
- **The service** (`src/serve.py`, FastAPI, started with `uv run uvicorn serve:app --app-dir src --port 8000`) loads the
  model and copies the batch feature tables of the registered snapshot into an in-memory DuckDB **once at startup**.
  No request attaches or reads the lake (the lake lock would also block training runs). Each request uses its own
  DuckDB cursor. Inputs are validated (pydantic); every response names the model that made it.
- **Threads:** run the service with `OMP_NUM_THREADS=1`; load tests state the concurrency and where the client runs.
  Measure the service as it is: no load optimization (workers, caching, batching) unless the students ask for it.
- **Skew test:** `tests/test_skew.py` compares served and batch predictions for the same test trips; it passes only on
  identical results (< 1e-9 min). Requests the service refuses are counted and reported, never silently skipped.
- **Quote log:** every quote (inputs, features as the model saw them, prediction, model id, latency) goes to
  `data/quotes.duckdb`.
- **Latency is the whole request**, measured by the client over HTTP, reported as p50/p95/p99/max with the setup
  (number of requests, concurrency, warm-up excluded and reported separately).

## Monitoring (from Lab 7 on)
- **The model stays frozen.** No refit, no new hyperparameters, no change to the registered model or its features in
  this lab; retraining is the next lab. If the students ask to retrain, say so and record the question.
- **Check raw files before loading them.** `src/check_raw.py` compares each new monthly file with January 2026 (the
  month the model learned from): columns and types, row count, missing shares, value checks, new codes. Results go to
  `lake.monitoring.raw_checks` with a status. The checks report; they do not silently fix, drop or cast anything.
  Columns the pipeline does not know are reported, never quietly added to staging.
- **Serving features have their own snapshot.** The registry pins the model and its training snapshot. The batch
  features the service loads come from the latest monthly refresh, and every quote records the snapshot it used.
  Never let the service fall back to the training snapshot silently.
- **Replay = the service's code path.** The production replay uses the same feature SQL file and the same model object
  as `src/serve.py`; it processes bookings month by month in time order and logs them in the quote-log format.
- **Labels, metrics, the rule:** monitoring tables (`lake.monitoring.*`) are per day or per week, never one number for the
  whole period. Every MAE is reported next to the rule's MAE **on the same quotes** and the gain over the rule.
- **Evidently 0.7 API:** `from evidently import Report, Dataset, DataDefinition`,
  `from evidently.presets import DataDriftPreset`, `Report([DataDriftPreset()]).run(current, reference)` with
  `Dataset.from_pandas(df, data_definition=DataDefinition(numerical_columns=[...], categorical_columns=[...]))`.
  Do **not** use the pre-0.7 API (`ColumnMapping`, `metric_preset`, `evidently.report`). Declare column types
  explicitly; zone IDs and flags are categorical. Write the method, score and threshold Evidently chose into the table.
  A column that is entirely missing makes Evidently raise: detect it first and record it as drifted.
- **Thresholds come from the validation period** (or January), never from the production months they are tested on.
  The reference sample for drift is stated with its period and size.

## Documentation duty (most important rule)
After **every** change that adds or modifies a pipeline step, table, view, benchmark or script:

1. **Update `docs/architecture.md`** with diagrams of the **current code** (not of the design), as **SVG files**
   (from Lab 4 on; Mermaid diagrams of earlier labs may stay until that part changes):
   - Draw them with a script in `src/` (e.g. `src/figures_lab4.py`), with matplotlib or as plain SVG written from Python;
     no tools outside the project's Python environment. Regenerate after every change, never edit an SVG by hand. Save to
     `docs/figures/<name>.svg` and embed with `![caption](figures/<name>.svg)`.
   - Data flow: sources → raw → staging → clean → features → outputs. Label every arrow with the file or function that
     performs the step, e.g. `src/ingest.py: load_raw()`. Where it helps, read row counts from the warehouse or the lake
     and say which snapshot they come from.
   - Table schemas: keys, the most important columns, and cardinalities.
   - The order of operations only when it matters (ingestion runs, benchmarks).
   - Legible in GitLab and in the VS Code Markdown preview: one standalone `.svg` per diagram, text as SVG text in a common
     sans-serif font, an explicit background (readable in light and dark mode), no text cut off or overlapping (look at
     the rendered file).
2. **Below each diagram, write 3–5 bullets** on design decisions and assumptions, using the vocabulary of
   *Designing ML Systems*, chapter 3: row-major vs. column-major, text vs. binary format, relational vs. document model,
   schema-on-read vs. schema-on-write, OLTP vs. OLAP, ETL vs. ELT, batch vs. stream;
   from Lab 3 on also chapter 4: sampling, selection bias, label quality, data lineage, splits, versioning;
   from Lab 4 on also chapter 5: booking-time features, encoding, feature crossing, data leakage, point-in-time correctness,
   statistics from the past only, feature importance, generalization.
   from Lab 5 on also chapter 6: baselines, model selection, ensembles (bagging, boosting), hyperparameter tuning,
   experiment tracking, learning curve, perturbation / invariance / directional tests, slices.
   from Lab 6 on also chapter 7: online vs. batch prediction, batch / streaming / online features, training/serving
   skew, inference latency (p50/p95), model registry.
   from Lab 7 on also chapter 8: software vs. ML-specific failures, edge cases, degenerate feedback loops, covariate
   shift, label shift, concept drift, feature change, two-sample tests, reference and time-scale windows,
   monitoring vs. observability, alert fatigue.
3. **Never drop, filter, deduplicate or cast data silently.** Every filter is listed in `docs/architecture.md`
   with the number of affected rows (computed, not guessed).
4. **Benchmarks state their setup** next to the results: data size (rows, bytes), cold vs. warm cache, number of repetitions,
   what exactly is timed. Report median and min/max, not a single run.
5. **Deviation from the design:** if a request conflicts with the current `docs/design/labN.md`, say so *before* implementing and explain the trade-off.
   If you deviate anyway, add a line under "Deviations from design" at the end of `docs/architecture.md`.

## How to answer the students
- Explain *what* you did and *why* in plain words first, code details second.
- When a result looks surprising (e.g. CSV faster than Parquet), say so and suggest how to check whether the measurement is fair.
- If a requirement is ambiguous, ask one clarifying question instead of guessing.
