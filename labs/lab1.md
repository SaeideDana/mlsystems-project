# Lab 1 — Data Engineering Fundamentals (DMLS, chapter 3)

**Goal:** start the semester project. By the end, you have an ELT pipeline that turns raw NYC taxi data into a clean
DuckDB warehouse, and you can explain *why* it is built this way, using the concepts of chapter 3.

**Work in pairs.** One repository per pair (a fork of the course template), both partners are members.
New lab material arrives by merging the next release of the template, see [COURSE.md](../COURSE.md).

---

## How we work: you are the tech lead

You may let the coding agent (opencode) write **all** of the code. What you cannot delegate is **understanding**.
In the oral check-off you explain your system from the diagrams, without looking at the code.

Every block follows the same loop:

```mermaid
flowchart LR
    A["1 Read the design<br/>docs/design/lab1.md"] --> B["2 Hypothesis<br/>reports/lab1.md: we expect ... because ..."]
    B --> C["3 Instruct the agent<br/>log key prompts in docs/prompts.md"]
    C --> D["4 Agent documents<br/>docs/architecture.md"]
    D --> E["5 Compare design vs. architecture<br/>note deviations"]
    E --> F["6 Interpret results<br/>vs. hypothesis, in ch. 3 terms"]
    F -->|next block| A
```

- In Lab 1 we **give you** the design diagrams (`docs/design/lab1.md`). From Lab 2 on, you draw them yourselves in a planning session (`docs/design/lab2.md`, ...).
- `AGENTS.md` tells the agent to keep `docs/architecture.md` up to date with Mermaid diagrams of the **actual** code.
  Open it with the Markdown preview (`Ctrl+Shift+V`) to see the diagrams.
- The agent will make mistakes: unfair benchmarks, silently dropped rows, too much memory. Finding them is part of the lab.
- Your token is personal: never paste it into prompts, code or commits.

---

## Block 0 — Setup (15 min)

1. One partner forks the template on GitLab and adds the other as a *Maintainer*. Both clone it into the lab environment
   and add the template as `upstream` (commands in [COURSE.md](../COURSE.md)).
2. In the terminal: `uv sync`.
3. Connect the coding agent to the course LLM, once per semester (settings persist in your home directory):
   run `lab-llm-setup` in the terminal, paste your personal access token, and pick the model we announce.
   Check with `lab-llm-setup --show`. Details and troubleshooting: *Coding agent setup* in [README.md](../README.md).
4. Open opencode (icon in the editor toolbar, or `opencode` in the terminal **from the repository root**; it only picks
   up `AGENTS.md` there). First prompt:
   *"Read labs/lab1.md and docs/design/lab1.md and explain in 5 bullets what we are going to build.
   Which rules from AGENTS.md apply to you?"*
   Check: does the summary match your understanding? If the agent does not mention keeping `docs/architecture.md`
   up to date, it has not loaded `AGENTS.md`: restart opencode in the repository root.
5. Fill in the **ML problem** section of `README.md` (from chapter 2). The task is fixed: predict the *trip duration*
   when a trip starts. What is the business objective, which ML objective and metric fit it, and which inputs are
   available at prediction time?

## Block 1 — Data formats (35 min) · design D1

Instruct the agent to build the file-format benchmark from D1.

You decide: number of rows, repetitions, cold vs. warm cache. Write your hypothesis first: ranking of CSV / JSON / Parquet
for Q1 (full rows), Q2 (one column), Q3 (filter on one day of pickups), and file size.

**Audit the benchmark.** Before you trust the numbers: is the same number of rows read in every format? Is the first run
(cold cache) mixed with the others? Is the query actually executed, or only planned?

**For Q3, look inside the Parquet file:** `SELECT row_group_id, stats_min, stats_max FROM parquet_metadata('trips.parquet')
WHERE path_in_schema = 'tpep_pickup_datetime'` shows the min/max per row group. Then let the agent write a second copy
with shuffled rows (`ORDER BY random()`) and run Q3 on both.

You must be able to explain:
- Why is a single-column aggregate cheap in Parquet but not in CSV? (row- vs. column-major)
- Why can Parquet skip most of the file for Q3, and why does that depend on the row order? (row groups, predicate pushdown)
- Why are the text formats bigger? What does JSON store that CSV does not?
- When would you still choose CSV or JSON?

## Block 2 — Data models (35 min) · design D2

Instruct the agent to load the zone lookup and the `seeds/` code tables and build the joins of the star schema in D2.
Then let it produce the **document** version: one JSON document per pickup zone with nested aggregates.
Finally, let it write the same query once as SQL and once as pandas.

You must be able to explain:
- What is the *grain* of the trips table? What are the keys, and what are the cardinalities in the ER diagram?
- Why normalize the code tables instead of storing `"Credit card"` in every trip row?
- For which access pattern is the JSON document better, and for which is it worse?
- Declarative vs. imperative: who decides *how* the SQL query is executed?

## Block 2b — Two taxi types, one schema (20 min) · design D3

Let the agent first try `read_parquet([yellow, green], union_by_name = true)` and show you the result. Then instruct it to
build the harmonized `staging.trips` view of D3.

You must be able to explain:
- Which columns differ and why a naive union fails or produces misleading NULLs.
- Every mapping or drop decision in your architecture diagram.
- Is `staging.trips` schema-on-read or schema-on-write? What about the Parquet files?

## Block 3 — OLTP vs. OLAP (30 min) · design D4

Instruct the agent to build the SQLite vs. DuckDB benchmark from D4. Hypothesis first!

You must be able to explain:
- Why the ranking reverses between workloads, using the storage layout, not "DuckDB is newer".
- Which workload your ML system has during *training data preparation*, and which one an app that books taxi rides has.

## Block 4 — ETL vs. ELT (40 min) · designs D5 and D6

1. Instruct the agent to build the project pipeline of D5: `src/ingest.py` and the SQL files in `sql/`.
   It must be idempotent and create `clean.dq_report` (counts only, no fixing yet).
2. Instruct it to build the small ETL variant of D6.
3. Apply the **rule change** from D6 to both pipelines and note in `reports/lab1.md` what had to change in each.

You must be able to explain:
- Walk through D5 from source to `clean.trips`: what happens at each edge, and where does the raw data survive?
- Why was the rule change easy in one pipeline and hard in the other?
- Name one situation where ETL is the *better* choice (hint: privacy, volume, latency).
- What does each row of `clean.dq_report` mean, and how many rows does it affect?

## Block 5 — Outlook: batch vs. stream (optional, 10 min)

Let the agent write a generator `src/replay.py` that yields trips in pickup-time order in small batches, as if they arrived live.
We will reuse it in the monitoring and continual-learning labs.

---

## Deliverables (for the oral check-off)

- [ ] `uv run python src/ingest.py --months 2026-01 2026-02` rebuilds the warehouse from scratch
- [ ] `docs/architecture.md`: current, agent-generated, matches the code
- [ ] `README.md`: the ML problem
- [ ] `reports/lab1.md`: for each block the hypothesis, results (tables), interpretation, and deviations from the design
- [ ] `docs/prompts.md`: your key prompts
- [ ] Everything committed and pushed (without `data/` and `*.duckdb`)

## Oral check-off (~5 min per pair)

We open your `docs/architecture.md`, point at a node or an edge, and ask *what happens here, why, and what breaks if …*.
**We choose which partner answers**, so both of you need to understand the whole system. No looking at the code.
