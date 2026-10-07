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

              At the end, explain what files you changed and give me the command(s) I should run.| |
