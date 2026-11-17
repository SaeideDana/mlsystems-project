# Lab 4 report — Features that exist at booking time

Numbers, tables and queries may be transferred by the agent (ask it to). Findings and decisions are written by you.
Instructions: [labs/lab4.md](../labs/lab4.md) · your feature table: [docs/design/lab4.md](../docs/design/lab4.md) ·
splits and run 1: [reports/lab3.md](lab3.md)

## New data

- **December as history:** rows loaded, rows per split before and after (and how many trips joined train):
  - *Hypothese (vor dem Laden):* train wird größer, weil in den Dezember-Dateien auch einige Fahrten mit Pickup im Januar liegen.

### Weather and holidays

| Source | Hours | Hours with NULLs | First hour | Last hour |
|---|---|---|---|---|
| observed | | | | |
| forecast | | | | |

- **Alignment check** (wettest hour in February vs. the same hour a week earlier: trips, median speed):
- **February 23** (what does the weather say?):
  - *Hypothese (vor dem Blick auf die Daten):* Das Wetter war an diesem Tag sehr schlecht.
- **Why ETL for the weather, not ELT:**

## Feature table

| Split | Rows in `clean.trips_model` | Rows in the feature table |
|---|---|---|
| train | | |
| validation | | |
| test | | |

- NULLs per feature and split (table or link to the query):
- The allow-list test (file, and what it checks):
- **Decisions** (rush hour, holiday calendars, fallback for unseen pairs, Flex Fare, zone IDs per model) and why:

## Runs

| Run | Run ID | Snapshot | Validation MAE (min) | Manhattan | Brooklyn | Queens | Bronx | Staten Island | Flex Fare / other |
|---|---|---|---|---|---|---|---|---|---|
| rule (latest Lab 3 rule run) | | | | | | | | | |
| A | | | | | | | | | |
| B | | | | | | | | | |
| C | | | | | | | | | |
| D | | | | | | | | | |

Permutation importance, runs A and B (top features):

| Run | Feature | Importance |
|---|---|---|
| | | |

**Findings** (every gap compared with run A, overall and per slice, explained; which run would QuoteCab regret in production?):

## Features of your own

| Run | Feature (built from) | Why it should help | Run ID | Validation MAE (min) | Gain vs. A | Slice that gains most |
|---|---|---|---|---|---|---|
| E1 | | | | | | |

**Findings** (why did each feature help or not? which would you keep for QuoteCab?):

## What validation can judge

| | train | validation | test |
|---|---|---|---|
| federal holiday days | | | |
| school break days | | | |
| share of trips on zone pairs without trips in the month before | | | |
| hours with snowfall | | | |

**Finding:**

## Interpretation

Which of your features would you defend in front of the regulator, and which would you drop? Use chapter-5 terms
(booking time, data leakage, point-in-time, statistics from the past only, feature importance, generalization).
