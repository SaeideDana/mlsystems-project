# Lab 6 report — QuoteCab goes live

Numbers, tables and queries may be transferred by the agent (ask it to). Findings and decisions are written by you.
Instructions: [labs/lab6.md](../labs/lab6.md) · your design: [docs/design/lab6.md](../docs/design/lab6.md) ·
your recommendation: [reports/lab5.md](lab5.md)

## The test split, once

| | Run ID | Validation MAE | Test MAE | Signed error (test) | Manhattan | Brooklyn | Queens | Bronx | Staten Island | Flex Fare / other |
|---|---|---|---|---|---|---|---|---|---|---|
| your model (Lab 5) | | | | | | | | | | |
| random forest, run A (untuned) | | | | | | | | | | |
| rule | | | | | | | | | | |
| gain over the rule: your model | | | | | | | | | | |
| gain over the rule: forest | | | | | | | | | | |

- Your expectation from Lab 5 (copy it here):

**Findings** (higher or lower than expected, and why; what the rule's change tells you; is the split spent now?):

## Registry and R5

- Registry row of the serving model (run, file hash, feature snapshot, status, since):
- The query that answers "which model and which training data produced the quote for booking X on February 20?":

## One feature definition

- Feature SQL file and what `requests` contains:
- Check: `features.trips` rebuilt through `requests`, identical to the previous snapshot? (rows compared, differences):

## Skew test

| Sample trips | Refused by the service (why) | Max difference served vs. batch (min) | Passes? |
|---|---|---|---|
| | | | |

| Bug introduced on purpose | Skew test | Test MAE with the bug |
|---|---|---|
| | | |

**Finding** (could the MAE have shown you the bug?):

## Latency (R4)

Setup: number of requests, concurrency, where the client runs.

| Concurrency | quotes/s | p50 (ms) | p95 (ms) | p99 (ms) | max (ms) | features p50 | predict p50 | log p50 |
|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | |
| 8 | | | | | | | | |
| 32 | | | | | | | | |

- Busiest hour of the test period (bookings per hour, per second), and your headroom:

**Findings** (where the milliseconds go, what happens under load, up to how many waiting riders R4 holds):

## Quote log

- Cost per request (log, one at a time):
- The column the monitoring lab will miss:

## What is deployed now

Which model serves, on which data, how fast, and what do you **not** know about it yet? Use chapter-7 terms (online vs.
batch prediction, batch features, training/serving skew, inference latency, model registry, logging).
