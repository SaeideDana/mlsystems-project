# Lab 2 - EDA plan

Every chain reads: business question -> data question -> evidence -> decision.
All questions from the question bank in labs/lab2.md (themes A-D).

```mermaid
flowchart LR
  subgraph A["A - Missing values and odd records"]
    direction LR
    A1B["Business: R3: All of New York. QuoteCab must serve both taxi types across all five boroughs."] --> A1Q["Data: Which columns are NULL together? For which vendors and payment types?"]
    A1Q --> A1E["Evidence: NULL percentages by service type, vendorID and payment type"]
    A1E --> A1D["Decision: Which NULL values are normal for certain types of trips, and which trips would be lost if we removed all rows containing NULL values?"]
    A2B["Business: R2 - Beat the current rule. The rule uses January trips for February quotes, so every trip must sit in the right month."] --> A2Q["Data: Are there pickups outside the requested months? What do these trips look like?"]
    A2Q --> A2E["Evidence: Count of pickups outside January and February by service type and vendor, plus 10 example rows"]
    A2E --> A2D["Decision: Keep, flag or exclude out-of-month trips, with rows affected"]
  end
  subgraph B["B - The label"]
    direction LR
    B1B["Business: R2 - Beat the current rule. Duration labels must be reliable to evaluate predictions."] --> B1Q["Data: How many trips have durations at or below zero, over 3 hours or over 24 hours, and from which vendors?"]
    B1Q --> B1E["Evidence: Duration quantiles, min, max, log-scale histogram and invalid duration counts by vendor"]
    B1E --> B1D["Decision: Define a valid duration range and identify trips to exclude."]
    B2B["Business: Which records do we trust for the label? A broken record teaches the model a wrong duration."] --> B2Q["Data: Which implied speeds (distance / duration) are impossible in New York?"]
    B2Q --> B2E["Evidence: Implied speed quantiles, log-scale histogram, trips above a plausible maximum speed by vendor"]
    B2E --> B2D["Decision: Plausible speed range; trips outside it get an untrusted label"]
    B3B["Business: Why errors cost money. Do a few huge errors hurt QuoteCab more than many small ones?"] --> B3Q["Data: How heavy is the tail of the duration distribution?"]
    B3Q --> B3E["Evidence: Mean vs. median, share of trips above the 99th percentile, error cost in dollars at 0.70 per minute"]
    B3E --> B3D["Decision: Primary metric MAE or RMSE, with arguments"]
  end
  subgraph C["C - Who is the customer?"]
    direction LR
    C1B["Business: R3 - All of New York. QuoteCab must serve both taxi types without systematic over- or undercharging."] --> C1Q["Data: How do Flex Fare trips differ from metered trips in share, pickup borough and median duration?"]
    C1Q --> C1E["Evidence: Flex Fare vs. metered trip shares, pickup borough distribution and median duration"]
    C1E --> C1D["Decision: Determine which trip types are representative of QuoteCab customers."]
    C2B["Business: Which trips should never get an upfront duration-based fare (airport flat fares, negotiated fares)?"] --> C2Q["Data: How many airport and negotiated-fare trips are there per rate code, and what do their durations look like?"]
    C2Q --> C2E["Evidence: Trip counts and duration quantiles per RatecodeID, with code meanings from seeds/"]
    C2E --> C2D["Decision: Which rate codes are out of scope for QuoteCab (business decision, not cleaning)"]
  end
  subgraph D["D - The rule to beat"]
    direction LR
    D1B["Business: R2 - Beat the current rule. A new model must outperform the historical zone-pair median."] --> D1Q["Data: How well do January zone-pair medians predict February trip durations compared with the global median?"]
    D1Q --> D1E["Evidence: MAE overall, by pickup borough and taxi type, in minutes and dollars"]
    D1E --> D1D["Decision: Establish baseline performance and identify the worst-performing groups."]
    D2B["Business: R3 - All of New York. Outer-borough riders must not be systematically over- or undercharged."] --> D2Q["Data: Which slice (pickup borough, taxi type) does the current rule serve worst?"]
    D2Q --> D2E["Evidence: Rule MAE and N per pickup borough and taxi type, plus mean signed error (over- vs. undercharging)"]
    D2E --> D2D["Decision: Which slices become mandatory evaluation slices for later models"]
    D3B["Business: R2 - Beat the current rule. Results are only comparable if every model uses the same label."] --> D3Q["Data: How does the MAE of the current rule change when the label definition changes?"]
    D3Q --> D3E["Evidence: Rule MAE under two or three label definitions (different valid duration ranges)"]
    D3E --> D3D["Decision: Fix one label definition and report it next to every MAE"]
  end
```

Note: `trip_distance` is used in B2 only as a plausibility check for the label, never as a model input (R1, leakage).
