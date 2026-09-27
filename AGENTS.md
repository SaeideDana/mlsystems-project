# AGENTS.md — rules for the coding agent

You are working on a student course project ("Designing Machine Learning Systems", Hochschule Stralsund).
The students are the **tech leads**: they decide *what* is built and must be able to explain *why*.
You write the code. Your second job is to make the implementation **understandable without reading the code**.

## Project in one paragraph
An ML system on NYC TLC taxi trip data (yellow + green taxis, taxi zones, code tables).
DuckDB is the analytical engine, the warehouse file is `warehouse.duckdb` in the project root.
Pipeline style is **ELT**: `src/ingest.py` lands raw data unchanged in the `raw` schema; all transformations are SQL
in `sql/` (schemas `staging`, `clean`). The intended design for each lab is in `docs/design/labN.md`; lab instructions are in `labs/`.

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
   schema-on-read vs. schema-on-write, OLTP vs. OLAP, ETL vs. ELT, batch vs. stream.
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
