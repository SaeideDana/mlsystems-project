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
flag any column that is measured during or after the trip (e.g. `trip_distance`, `fare_amount`, `tip_amount`) as leakage.

## Environment and resource limits
- The container has **2 CPUs and 8 GiB RAM**, shared with the editor and the Jupyter kernel. Every DuckDB connection must run
  `SET memory_limit='3GB'; SET threads=2;` right after connecting.
- Do not load whole trip months into pandas unless the task explicitly asks for it (block 4 ETL variant); prefer DuckDB SQL.
  If you must use pandas, select only the needed columns.
- Python packages: use `uv add <package>` (updates `pyproject.toml` and `uv.lock`). **Never** `pip install` into the system Python.
  Run code with `uv run python ...`.
- Data downloads: at most **2 months** of trip data (default `2026-01`, `2026-02`) without asking. Base URL:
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
- **Fit on train only:** every statistic a model uses (medians, means, encodings) is computed on the train split.
- **Runs record their lineage:** read the current snapshot ID first (`FROM lake.current_snapshot()`), then read all data with
  `AT (VERSION => <that id>)`, and write a run record to the lake with the snapshot ID, the git commit (`git rev-parse HEAD`,
  plus whether the working tree was dirty), the split definition, row counts, and the metrics per slice.
- **Samples:** a development sample is `USING SAMPLE reservoir(n ROWS) REPEATABLE (42)` on the train split, never `LIMIT`.
  Results that go into `reports/` are computed on the full splits, not on the sample.

## Documentation duty (most important rule)
After **every** change that adds or modifies a pipeline step, table, view, benchmark or script:

1. **Update `docs/architecture.md`** with Mermaid diagrams generated from the **current code** (not from the design):
   - `flowchart LR` for data flow: sources → raw → staging → clean → outputs.
     Label every edge with the file or function that performs the step, e.g. `A -->|src/ingest.py: load_raw()| B`.
   - `erDiagram` for table schemas: keys, the most important columns, and cardinalities.
   - `sequenceDiagram` only when the order of operations matters (ingestion runs, benchmarks).
   - Keep Mermaid syntax simple: no styling, no `classDef`, no HTML in labels, quote labels that contain special characters.
     It must render in GitLab and in the VS Code Markdown preview.
2. **Below each diagram, write 3–5 bullets** on design decisions and assumptions, using the vocabulary of
   *Designing ML Systems*, chapter 3: row-major vs. column-major, text vs. binary format, relational vs. document model,
   schema-on-read vs. schema-on-write, OLTP vs. OLAP, ETL vs. ELT, batch vs. stream;
   from Lab 3 on also chapter 4: sampling, selection bias, label quality, data lineage, splits, versioning.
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
