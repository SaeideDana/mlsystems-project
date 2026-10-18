# Taxi ML — course project

Pair: Saeide Dana, _name 2_

An ML system on NYC TLC taxi data, built across the semester of *Designing Machine Learning Systems*.

- Lab instructions: [labs/](labs/) · designs: [docs/design/](docs/design/) · lab reports: [reports/](reports/)
- Actual implementation (agent-maintained): [docs/architecture.md](docs/architecture.md) · prompt log: [docs/prompts.md](docs/prompts.md)
- Getting new lab material: [COURSE.md](COURSE.md)

> **Start here:** [labs/lab1.md](labs/lab1.md) → Block 0 (setup).

## Coding agent setup (once per semester)

The coding agent (opencode) talks to the course LLM. Connect it once, in the terminal of the lab environment:

```bash
lab-llm-setup          # asks for the endpoint (Enter keeps the default), your personal token, and the model
lab-llm-setup --show   # check: endpoint, model, "token: stored"
```

- The settings persist in your home directory (`~/.config/llm.env`, token in opencode's auth store), so each partner runs this once in their own environment.
- **Change the model:** run `lab-llm-setup` again (keep the token), then restart opencode.
- **Start opencode from the repository root** (editor toolbar icon, or `opencode` in a terminal in this folder). Only there it loads `AGENTS.md`.
- `Could not list models` means the endpoint or the token is wrong: rerun `lab-llm-setup` and replace the token.
- Your token is personal: never paste it into prompts, code or commits.

## Quick start (after Lab 1)

Once you have built the pipeline in Lab 1, Block 4:

```bash
uv sync
uv run python src/ingest.py --months 2026-01 2026-02   # rebuilds warehouse.duckdb from scratch
duckdb warehouse.duckdb                                 # explore
```

## ML problem (chapter 2)

- Task: predict the **trip duration** (regression) when a trip starts
- **Business objective:** QuteCab aims to offer Flex Fare and estimated arrival times for yellow and green taxi rides in NYC.
- **ML objective and metric:** Predict the duration of a taxi trip in minutes at bokking time. This is regression problem. 
The target variable is calculaded as: trip_duration = dropoff_time - pickup_time(in minutes).
- **Metric:** We propose Mean Absolute Error (MAE) as the primary metric because it measures the average prediction error in minutes and is easy to interpret.
An error of one minute corresponds to approximately $0.70 in slow-traffic meter charges.
RMSE can additionally be used to examine the impact of large prediction errors.
- **Inputs available at prediction time:** Pickup zone, dropoff zone, Booking date and time, Taxi type(yellow, green), Weather forcast. 
