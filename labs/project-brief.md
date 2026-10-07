# Project brief — upfront fares for NYC taxis

This brief is the business problem behind the whole semester project. Every lab adds one part of the system it describes.
The company is fictional. The regulation and the data are real.

---

## The situation

Riders in New York compare yellow and green taxis with ride-hail apps. The apps show a **fixed price before the ride**.
A taxi has always shown a meter, and the price is only known at the end. In traffic, that uncertainty costs taxis customers.

Since September 2024 the NYC Taxi & Limousine Commission (TLC) allows licensed e-hail apps to offer yellow and green taxi
riders a **binding upfront fare** ("Flex Fare"). The driver gets the offer with the fare already fixed and can accept or decline.
The meter does not set the price. You can see these trips in our data: `payment_type = 0` ("Flex Fare trip").

## The client: QuoteCab (fictional)

QuoteCab is a small e-hail app that partners with yellow and green taxi fleets. When a rider enters a pickup and a destination,
the app shows two numbers:

1. **an upfront fare**, binding for both rider and driver
2. **an arrival time** ("you arrive at about 14:32")

Both depend on how long the trip will take. QuoteCab's pricing team turns the predicted duration and the route distance from a
map service into a fare. **Your job is the duration.**

> **ML task (fixed for all pairs):** at booking time, predict the duration of a taxi trip in minutes.

## Why errors cost money

In slow traffic the TLC meter charges $0.70 per minute. That is a rough exchange rate between duration error and price error.

| The prediction is … | What happens |
|---|---|
| too **short** | The fare is lower than the meter would have paid. Drivers learn that QuoteCab offers underpay and decline them. Riders wait longer for a car. |
| too **long** | The fare is higher than the meter and higher than competitors. Riders do not book. The arrival time looks bad. |
| right on average, but **wildly wrong** for some trips | Complaints, refunds, and questions from the regulator. Do a few huge errors hurt more than many small ones? You decide, and give arguments. |

Choosing a metric means deciding which of these rows hurts QuoteCab most (chapter 2).

## Requirements

| # | Requirement | Where we work on it |
|---|---|---|
| R1 | **Booking time.** Only use information that exists when the rider taps "book": pickup and dropoff zone, time, taxi type, later the weather forecast. Nothing measured during or after the trip. | Features (ch. 5) |
| R2 | **Beat the current rule.** Today QuoteCab quotes the *median duration of past trips between the same two zones*. A model must beat that rule on future trips, or it does not ship. | EDA lab (compute the rule), model development (ch. 6) |
| R3 | **All of New York.** The service runs in all five boroughs and for both taxi types. Riders in the outer boroughs, where green taxis operate, must not be systematically over- or undercharged. | Evaluation slices (ch. 6), responsible ML (ch. 11) |
| R4 | **Fast.** The quote appears less than 300 ms after the rider enters the destination. | Deployment (ch. 7) |
| R5 | **Auditable.** The regulator or the finance team can ask: *which model and which training data produced the quotes on date X?* We must be able to answer it and rebuild that training set. | Training data (ch. 4, DuckLake snapshots), deployment |
| R6 | **The city changes.** Seasons, holidays, events, construction, congestion pricing. The model must notice when it gets worse and be retrained. | Monitoring (ch. 8), continual learning (ch. 9) |
| R7 | **Privacy.** Nothing that identifies riders. | Data engineering (ch. 3), responsible ML (ch. 11) |

## Open questions (the data has to answer them)

- Is the history representative of the trips QuoteCab will quote? App-booked Flex Fare trips and street hails may be different populations.
- Which trips should never get an upfront duration-based fare (airport flat fares, negotiated fares, ...)?
- Which records do we trust for the label? Which do we not, and why?
- How good is the current rule (R2), and where is it worst?

The EDA lab ([lab2.md](lab2.md)) starts on these questions.
