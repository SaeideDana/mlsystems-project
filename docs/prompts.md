# Prompt log

Keep the prompts that shaped your implementation (not every "fix this typo").
For each: block, who prompted, the prompt, and one line on what you had to correct afterwards.

| Block | Prompt (short or full)         | What we had to correct |
|---|------------------------------|---|
| **Block1**| Implement Block 1 of Lab 1 only, following D1 in docs/design/lab1.md.

              Before changing anything, read:
              - AGENTS.md
              - labs/lab1.md
              - docs/design/lab1.md

              Do not implement later blocks.

              For the benchmark:

              - Use the January 2026 yellow taxi Parquet file as the source.
              - Export the same data to CSV, JSON, and Parquet using DuckDB COPY.
              - Verify that all formats contain the same number of rows.

              Benchmark:
              - Q1: read full rows with SELECT * LIMIT 100000
              - Q2: calculate AVG(fare_amount)
              - Q3: count trips for one selected pickup day

              Measurement setup:
              - Warm-up: 1 untimed run before measurement
              - Repetitions: 7 timed runs per query and format
              - Reported value: median execution time
              - Cache: warm-cache benchmark after the warm-up run

              Also:
              - Measure file size on disk.
              - Check whether the original Parquet data is ordered by pickup_datetime.
              - Create a shuffled Parquet copy with the same rows.
              - Compare Q3 on original vs. shuffled Parquet.
              - Keep the benchmark fair between all formats.
              - Add sanity checks, especially row counts.
              - Update docs/architecture.md with the actual implementation and Mermaid diagrams.

              Do not modify my hypothesis in reports/lab1.md.
              Do not continue to Block 2.

              At the end, explain what files you changed and give me the command(s) I should run.
|**Block2b**| Implement Lab 1 Block 2b / design D3 only.

Read AGENTS.md, labs/lab1.md, docs/design/lab1.md and the current
docs/architecture.md first.

1. Inspect the actual schemas of January 2026 yellow and green Parquet files.
2. First try DuckDB read_parquet([yellow, green], union_by_name=true) and report
   which columns remain separate or become NULL.
3. Follow the project ELT rules: load both source files unchanged into the raw
   schema via src/ingest.py if this raw layer does not yet exist.
4. Build the harmonized staging.trips view in SQL with explicit columns:
   map tpep/lpep pickup and dropoff timestamps to common names, add service_type,
   and handle taxi-type-specific columns such as Airport_fee and trip_type with
   explicit NULLs.
5. Use UNION ALL, not positional UNION, and do not silently drop, filter or cast rows.
6. Add row-count/schema sanity checks.
7. Update docs/architecture.md from the actual implementation, including every
   mapping and any dropped column, with affected row counts.
8. Do not implement later blocks.

At the end report the files changed, observed schema differences, row counts,
and deviations from D3.

In `notebooks/lab2_eda.ipynb`, run `SUMMARIZE` on `staging.trips` separately for yellow and green taxis.

Show the column name, NULL percentage, minimum and maximum values for each service type.

Use the existing read-only `q()` helper. Do not clean, filter out, or modify any records. Return only the small aggregated results.

|**Block 3**| Implement Lab 1 Block 3 / design D4 only.

Read AGENTS.md, labs/lab1.md, docs/design/lab1.md and docs/architecture.md first.

Build the SQLite-vs-DuckDB benchmark from D4:
- use the same taxi data in both systems
- create a surrogate trip ID with row_number()
- benchmark 10,000 single-row inserts with one transaction per insert
- benchmark 1,000 point lookups by ID
- benchmark the analytical GROUP BY workload from D4
- use repeated timed runs and report median, min and max
- DuckDB connections must use memory_limit='3GB' and threads=2
- do not load the full taxi month into pandas
- add sanity checks so both engines operate on equivalent data
- update docs/architecture.md from the actual implementation

Do not implement later blocks.
Report files changed, benchmark setup, results and deviations from D4.

| **Block 4** | Implement Lab 1 Block 4 / designs D5 and D6 only.

Read AGENTS.md, labs/lab1.md, docs/design/lab1.md and docs/architecture.md first.

D5:
- Build the project ELT pipeline with src/ingest.py.
- Load source data unchanged into the raw schema.
- Put all transformations in numbered sql/*.sql files.
- Build staging views and clean.trips.
- Create clean.dq_report with counts of data-quality problems only; do not fix rows yet.
- Make the pipeline idempotent.

D6:
- Build the small pandas ETL variant from D6.
- Transform before loading and keep only the needed columns in pandas.

Then apply the D6 rule change to both pipelines and document what must change in each.
Do not silently drop or modify rows.
Every DuckDB connection must set memory_limit='3GB' and threads=2.
Update docs/architecture.md from the actual implementation.
Do not implement later blocks. |

| **Labor2** | Start the Lab 2 setup. First inspect the repository instructions, git status, COURSE.md, project-brief.md, AGENTS.md, and the existing Lab 1 files. Follow the repository instructions. If the working tree is clean, run the Lab 2 merge required by COURSE.md; if it is not clean or the merge has conflicts, stop and report that first.

Create notebooks/lab2_eda.ipynb for exploratory analysis only. Do not clean data or train a model. Connect to warehouse.duckdb read-only, using the resource settings in AGENTS.md. Add a helper to save figures in reports/figures/ with a title, axis labels and units, N, and filters. Begin by showing the row count in staging.trips for each service_type, then check that the notebook runs from top to bottom and report the results.

Use DuckDB for aggregations; do not load a full month into pandas or treat LIMIT 100000 as a sample. Do not choose my analysis questions or write my hypotheses, findings, or decisions. Leave those for me.