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

- **Task:** at booking time, predict the **trip duration in minutes** (regression).
  Label: `trip_duration = dropoff_time - pickup_time` (in minutes).
- **Business objective:** QuoteCab (fictional e-hail app, partner of yellow and green taxi fleets in NYC) shows riders
  a **binding upfront fare** ("Flex Fare", `payment_type = 0`) and an **arrival time** before the ride.
  Both depend on the predicted duration: the pricing team turns duration + route distance into the fare.
  A model only ships if it **beats the current rule (R2)**: the median duration of past trips between the same two zones, on future trips.
- **ML objective:** predict the duration of future trips as accurately as possible, without systematic over- or
  undercharging in any borough or for either taxi type (R3).
- **Metric:** We propose **Mean Absolute Error (MAE)** as the primary metric because it measures the average prediction
  error in minutes and is easy to interpret. An error of one minute corresponds to approximately **$0.70** in slow-traffic
  meter charges. RMSE can additionally be used to examine the impact of large prediction errors.
- **Inputs available at booking time (R1):** pickup zone, dropoff zone, booking date and time, taxi type (yellow, green),
  later the weather forecast. Nothing measured during or after the trip (e.g. `trip_distance`, `fare_amount`, `tip_amount`) = leakage.
