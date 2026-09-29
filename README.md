# Taxi ML — course project

Pair: _name 1_, _name 2_

An ML system on NYC TLC taxi data, built across the semester of *Designing Machine Learning Systems*.

- Lab instructions: [labs/](labs/) · designs: [docs/design/](docs/design/) · lab reports: [reports/](reports/)
- Actual implementation (agent-maintained): [docs/architecture.md](docs/architecture.md) · prompt log: [docs/prompts.md](docs/prompts.md)
- Getting new lab material: [COURSE.md](COURSE.md)

> **Start here:** [labs/lab1.md](labs/lab1.md) → Block 0 (setup).

## Quick start (after Lab 1)

Once you have built the pipeline in Lab 1, Block 4:

```bash
uv sync
uv run python src/ingest.py --months 2026-01 2026-02   # rebuilds warehouse.duckdb from scratch
duckdb warehouse.duckdb                                 # explore
```

## ML problem (chapter 2)

- Task: predict the **trip duration** (regression) when a trip starts
- Business objective:
- ML objective and metric:
- Inputs available at prediction time:
