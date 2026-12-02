# Lab 7 report — QuoteCab, seven months later

Numbers, tables and figures may be transferred by the agent (ask it to). Findings and decisions are written by you.
Instructions: [labs/lab7.md](../labs/lab7.md) · your design: [docs/design/lab7.md](../docs/design/lab7.md) ·
your deployment: [reports/lab6.md](lab6.md)

## New data, checked before loading

| File | Warnings | What they say |
|---|---|---|
| | | |

- Warnings in total, and the number of different things that happened:
- What your pipeline did with columns it did not know:
- Schema changes your staging reports loudly / passes silently (your test):
- Train / validation features identical to the Lab 6 snapshot? Test split before → after:

**Findings** (which columns move together; what you changed in your checks):

## Refresh

- Snapshot the Lab 6 service loads, and what it contains for a booking on May 12:
- Which snapshot pins what (model, training data, serving features):

## Production, month by month

| Month | Quotes | MAE | Signed error | Rule MAE | Gain over the rule | No refresh: MAE | Missing features (no refresh) |
|---|---|---|---|---|---|---|---|
| Mar | | | | | | | |
| Apr | | | | | | | |
| May | | | | | | | |
| Jun | | | | | | | |
| Jul | | | | | | | |
| Aug | | | | | | | |
| Sep | | | | | | | |

- Validation / test (Lab 6) for comparison: MAE , gain
- Unlabelled at the end of the day:
- Quotes off by more than 15 min: share , share of the total error ; what they have in common:

**Findings** (is the model getting worse, or the city? what did the missing refresh do?):

## Windows

![MAE per day, 7 days, cumulative](figures/lab7_mae_windows.svg)

![Model vs. rule, gain](figures/lab7_model_vs_rule.svg)

![Refresh vs. no refresh](figures/lab7_refresh.svg)

**Findings** (which weeks the cumulative curve hides; the model's weeks vs. the city's):

## Drift without labels

- Reference (what, how many rows, why):
- Method and threshold Evidently used:

| Column | Weeks drifted | Max score | PSI (one feature, by hand) |
|---|---|---|---|
| | | | |

**Findings** (what drifts and does not matter; what moves before / without / never with the MAE; the run without refresh):

## Alert policy, replayed

| Alert | Labels? | Fired | In weeks the model got worse | Missed such weeks | First |
|---|---|---|---|---|---|
| | | | | | |

**Diagnosis of one alert** (the model or the city; slices; what you would do):

## What you know about the deployed model now

Is it still good enough, how do you know, and how would you notice next time? Use chapter-8 terms (covariate shift,
label shift, concept drift, feature change vs. schema change, edge cases, degenerate feedback loop, two-sample test, reference window,
monitoring vs. observability, alert fatigue).
