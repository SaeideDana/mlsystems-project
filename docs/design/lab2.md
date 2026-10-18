
```mermaid
flowchart LR
  B1["Business: R3: All of New York. QuoteCab must serve both taxi types across all five boroughs."] --> Q1["Data: Which columns are NULL together? For which vendors and payment types?"]
  Q1 --> E1["Evidence: NULL percentages by service type, vendorID and payment type"]
  E1 --> D1["Decision: Which NULL values are normal for certain types of trips, and which trips would be lost if we removed all rows containing NULL values?"]
```

```mermaid
flowchart LR
  B1["Business: R2 - Beat the current rule. Duration labels must be reliable to evaluate predictions."] --> Q1["Data: How many trips have durations at or below zero, over 3 hours or over 24 hours, and from which vendors?"]
  Q1 --> E1["Evidence: Duration quantiles, min, max, log-scale histogram and invalid duration counts by vendor"]
  E1 --> D1["Decision: Define a valid duration range and identify trips to exclude."]
```

```mermaid
flowchart LR
  B1["Business: R3 - All of New York. QuoteCab must serve both taxi types without systematic over- or undercharging."] --> Q1["Data: How do Flex Fare trips differ from metered trips in share, pickup borough and median duration?"]
  Q1 --> E1["Evidence: Flex Fare vs. metered trip shares, pickup borough distribution and median duration"]
  E1 --> D1["Decision: Determine which trip types are representative of QuoteCab customers."]
```

```mermaid
flowchart LR
  B1["Business: R2 - Beat the current rule. A new model must outperform the historical zone-pair median."] --> Q1["Data: How well do January zone-pair medians predict February trip durations compared with the global median?"]
  Q1 --> E1["Evidence: MAE overall, by pickup borough and taxi type, in minutes and dollars"]
  E1 --> D1["Decision: Establish baseline performance and identify the worst-performing groups."]
```
