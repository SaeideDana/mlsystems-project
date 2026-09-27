# Taxi ML — course project

Pair: _name 1_, _name 2_

An ML system on NYC TLC taxi data, built across the semester of *Designing Machine Learning Systems*.

- Lab instructions: [labs/](labs/) · designs: [docs/design/](docs/design/) · lab reports: [reports/](reports/)
- Actual implementation (agent-maintained): [docs/architecture.md](docs/architecture.md) · prompt log: [docs/prompts.md](docs/prompts.md)
- Getting new lab material: [COURSE.md](COURSE.md)

## Quick start

```bash
uv sync
uv run python src/ingest.py --months 2026-01 2026-02   # rebuilds warehouse.duckdb from scratch
duckdb warehouse.duckdb                                 # explore
```

## ML problem (chapter 2)

- Task: _trip duration (regression) / tip > 0 (classification)_
- Business objective:
- ML objective and metric:
- Inputs available at prediction time:
