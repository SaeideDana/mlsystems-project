# Lab 2 report — Exploratory data analysis

Evidence and numbers may be transferred by the agent (ask it to). Hypotheses, findings and decisions are written by you.
Instructions: [labs/lab2.md](../labs/lab2.md) · brief: [labs/project-brief.md](../labs/project-brief.md) ·
your plan: [docs/design/lab2.md](../docs/design/lab2.md)

Figures go into `reports/figures/` and are embedded here: `![caption](figures/name.png)`.
Every figure states N and the filters applied.

## ML problem: what changed since Lab 1
In Lab 1 lag der Fokus der README.md auf der Ausführung der Datenpipeline. In Lab 2 wurde das ML-Problem anhand der Anforderungen von QuoteCab zum ersten Mal genauer beschrieben.

- **Label:** jetzt präzise definiert als `trip_duration = dropoff_time − pickup_time` in Minuten.
  Welcher Wertebereich gültig ist, entscheiden wir erst nach der EDA (Theme B).
- **Business objective:** neu ist der Kunde QuoteCab. Die Vorhersage dient einem verbindlichen
  Festpreis (Flex Fare, `payment_type = 0`) und einer Ankunftszeit vor der Fahrt.
  Vorhersagefehler kosten damit direkt Geld.
- **Baseline (R2):** Ein Modell wird nur eingesetzt, wenn es den Median der historischen Dauer
  pro Zonenpaar auf *zukünftigen* Fahrten schlägt (Januar → Februar). In Lab 1 gab es keine Baseline.
- **ML objective (R3):** nicht nur insgesamt genau, sondern ohne systematische Über- oder
  Unterschätzung in einem Borough oder bei einem Taxi-Typ. Wir werten deshalb auch pro Slice aus.
- **Metric:** MAE als Hauptmetrik, weil sie interpretierbar ist (1 Minute ≈ $0.70);
  RMSE ergänzend, um große Ausreißer-Fehler sichtbar zu machen.
- **Inputs (R1):** nur Informationen, die zum Buchungszeitpunkt bekannt sind (Zonen, Datum/Uhrzeit,
  Taxi-Typ). `trip_distance`, `fare_amount` und `tip_amount` sind ausgeschlossen (Leakage).

## Questions

Eine Frage pro Kette aus [docs/design/lab2.md](../docs/design/lab2.md). Evidence = vom Agenten übertragene Zahlen/Abbildungen aus `notebooks/lab2_eda.ipynb` (volle Daten, `staging.trips`, N = 7,202,400).
Hypothesis, Follow-ups, Finding und Decision schreibt ihr selbst.

### Q1 — Which columns are NULL together? For which vendors and payment types?
- **Theme:** A
- **Hypothesis** (written before the first prompt): Wir haben erwartet, dass bestimmte Spalten je nach Taxi-Typ NULL sind,
  z. B. `ehail_fee` bei yellow oder `airport_fee` bei green. Wenn eine Spalte wie `ehail_fee` bei yellow NULL ist,
  dann vermutlich bei einem großen Anteil der Fahrten.
- **Evidence:** Notebook-Tabelle „Theme A – Which columns are NULL together?“ (NULL-Muster je `service_type`, `vendor_id`, `payment_type`).
  - Alle 2,111,375 Flex-Fare-Fahrten (`payment_type = 0`, nur yellow) haben `rate_code_id` = NULL; `passenger_count` ist bei ebenfalls 2,111,375 yellow-Fahrten NULL.
  - Green: je 10,801 Fahrten mit `payment_type`, `rate_code_id` bzw. `passenger_count` = NULL.
  - Jede der 7,202,400 Zeilen hat mindestens eine NULL-Spalte (u. a. `ehail_fee`).
  - NULL-Anteil je Spalte:

    | Spalte | yellow | green |
    |---|---|---|
    | `ehail_fee` | 100 % | 100 % |
    | `airport_fee` | 29.63 % | 100 % |
    | `trip_type` | 100 % | 13.91 % |
    | `passenger_count`, `rate_code_id`, `store_and_fwd_flag`, `congestion_surcharge` | je 29.63 % | je 13.91 % |
    | `payment_type` | 0 % | 13.91 % |

  - Spalten nur in einer Quelldatei: `airport_fee` nur in `raw.yellow_trips`; `ehail_fee` und `trip_type` nur in `raw.green_trips`.
    In `raw.green_trips` ist `ehail_fee` bei 0 von 77,645 Fahrten befüllt.
  - yellow: `passenger_count`, `rate_code_id`, `store_and_fwd_flag`, `congestion_surcharge` und `airport_fee` gleichzeitig NULL
    bei 2,111,375 Fahrten; davon mit `payment_type = 0`: 2,111,375.
  - green: die 10,801 Fahrten mit `payment_type` NULL (13.91 % von 77,645) nach Vendor: 6 Myle 7,519 (alle green-Fahrten von Myle),
    2 Curb 3,132, 1 Creative Mobile 150. Bei yellow sind alle 9,616 Myle-Fahrten Flex Fare (`payment_type = 0`).
    Median `fare_amount` 3.00 $ vs. Median `total_amount` 26.87 $ (übrige green-Fahrten: 13.50 $ / 19.20 $).
- **Follow-ups** (what surprised you, what you asked next): Überrascht hat uns, dass `ehail_fee` auch bei green zu 100 % NULL ist.
  Danach gefragt: Welche Spalten fehlen in welcher Quelldatei? Sind die Spalten mit 29.63 % NULL bei yellow in denselben Fahrten NULL?
- **Finding:** Die NULLs sind nicht zufällig verteilt, sondern strukturell:
  1. Manche Spalten sind bei einem Taxi-Typ zu 100 % NULL, weil die Quelldatei dieses Typs die Spalte gar nicht hat
     (`ehail_fee` und `trip_type` bei yellow, `airport_fee` bei green). Bei green gibt es `ehail_fee` zwar, die Spalte ist aber nie befüllt.
  2. Bei yellow sind fünf Spalten in genau denselben 2,111,375 Fahrten gleichzeitig NULL, und das sind genau die
     Flex-Fare-Fahrten (`payment_type = 0`). Das passt, weil bei Flex Fare der Preis schon bei der Buchung feststeht
     und es deshalb z. B. keinen Taxameter-Tarif (`rate_code_id`) gibt.
  3. Bei green sind dieselben Spalten plus `payment_type` in denselben 10,801 Fahrten (13.91 %) NULL. Wir vermuten, dass das
     die App- bzw. Flex-Fare-Fahrten von green sind: gleiches Muster wie bei yellow, und alle green-Fahrten von Myle gehören dazu,
     während Myle bei yellow nur Flex-Fare-Fahrten hat.
- **Decision:** Zeile 1 in der Decision table: **keep**. Wir behalten alle Fahrten mit NULLs und füllen die NULLs nicht auf.
  So geht keine Fahrt verloren, und wir erfinden keine Werte für Spalten, die es bei manchen Taxi-Typen gar nicht gibt.
  Ein `DROP rows WITH NULL` würde außerdem alle Flex-Fare-Fahrten entfernen, also genau die Fahrten, die QuoteCab verkauft.
  Keine der Spalten mit NULLs ist ein Modell-Input (R1).

### Q2 — Are there pickups outside the requested months?
- **Theme:** A
- **Hypothesis** (written before the first prompt): Ja, aber sehr wenige. Zum Beispiel Fahrten, die am letzten Tag im Dezember
  (31. Dezember) beginnen und deshalb in der Januar-Datei landen.
- **Evidence:** Notebook-Tabelle „Theme A – Pickups outside January and February 2026“: 17 Fahrten (green 7, yellow 10), alle `vendor_id = 2`; Pickups zwischen 2025-12-27 und 2025-12-31 bzw. am 2026-03-01.

  | Pickup | Fahrten | Details |
  |---|---|---|
  | 2025-12-27 | 2 (green) | Dauer 12.5 und 5.9 min |
  | 2025-12-29 | 1 (green) | Dauer 0.1 min, Distanz 0 |
  | 2025-12-31 22:00 | 1 (green) | Dauer 0.1 min, Distanz 0 |
  | 2025-12-31 23:57–23:59 | 6 (yellow) | 4 enden am 2026-01-01; 2 sind ein Paar mit `total_amount` −71.50 / +71.50 |
  | 2026-03-01 00:00–10:01 | 7 (4 yellow, 3 green) | Dauer 0.0 bis 53.2 min |
- **Follow-ups** (what surprised you, what you asked next): Überrascht haben uns die Fahrten am 1. März.
  Danach gefragt: alle 17 Fahrten mit Pickup, Dropoff und Dauer anzeigen.
- **Finding:** Die Hypothese stimmt nur teilweise: 6 der 17 Fahrten beginnen am 31. Dezember zwischen 23:57 und 23:59,
  4 davon enden am 1. Januar. Die 7 Fahrten am 1. März zwischen 00:00 und 10:01 und die Fahrten am 27. und 29. Dezember
  passen nicht zu unserer Erklärung. Wir vermuten einen Systemfehler bei Datum oder Uhrzeit (alle 17 Fahrten kommen von vendor 2).
  Weil es nur 17 von 7,202,400 Fahrten sind, haben sie vermutlich kaum Einfluss auf die Ergebnisse.
- **Decision:** Zeile 2 in der Decision table: **flag**. Die 17 Fahrten werden nicht gelöscht, sondern markiert.
  So fließen sie nicht in die Mediane und das Modell ein, bleiben aber in den Daten sichtbar und zählbar.
  Das hilft später beim Audit (R5).

### Q3 — How many trips have durations ≤ 0, over 3 hours or over 24 hours, and from which vendors?
- **Theme:** B
- **Hypothesis** (written before the first prompt): Eine typische Taxifahrt in New York dauert etwa 10 bis 20 Minuten.
  Fahrten mit Dauer ≤ 0 gibt es, aber nicht viele. Sehr lange Fahrten (über 3 bzw. 24 Stunden) kann es geben, z. B. wenn das Gerät
  defekt ist oder bei Fahrten über Mitternacht (Einstieg 23:59, Ausstieg 00:15), die das Gerät falsch berechnet.
  Die auffälligen Dauern kommen vermutlich von verschiedenen Vendors.
- **Evidence:** Notebook B1 und B2.

  | service_type | N | min | p0.1 | p1 | p50 | p99 | p99.9 | max |
  |---|---|---|---|---|---|---|---|---|
  | alle | 7,202,400 | −11.70 | 0.00 | 0.00 | 13.67 | 72.07 | 126.42 | 9,265.15 |
  | green | 77,645 | −10.18 | 0.02 | 0.07 | 13.08 | 82.71 | 1,408.25 | 1,439.80 |
  | yellow | 7,124,755 | −11.70 | 0.00 | 0.00 | 13.68 | 71.98 | 125.38 | 9,265.15 |

  *Dauer in Minuten (dropoff − pickup), alle Zeilen, keine Filter.*

  | service_type | vendor | n_trips | ≤ 0 min | > 3 h | > 24 h |
  |---|---|---|---|---|---|
  | green | 1 Creative Mobile | 7,428 | 17 | 0 | 0 |
  | green | 2 Curb Mobility | 62,698 | 36 | 266 | 0 |
  | green | 6 Myle | 7,519 | 1 | 5 | 0 |
  | yellow | 1 Creative Mobile | 1,348,034 | 651 | 1,818 | 16 |
  | yellow | 2 Curb Mobility | 5,682,159 | 71 | 1,458 | 55 |
  | yellow | 6 Myle | 9,616 | 0 | 7 | 1 |
  | yellow | 7 Helix | 84,946 | 84,946 (100 %) | 0 | 0 |

  *„> 3 h“ enthält „> 24 h“. Summe: ≤ 0 min 85,722; > 3 h 3,554; > 24 h 72.*

  ![Verteilung der Fahrtdauer (log-x), N = 7,116,678; Filter: duration_min > 0, Anteil je service_type normiert](figures/lab2_B1_duration_hist.png)

  Anteil der Fahrten, deren Dropoff-Datum vom Pickup-Datum abweicht (über Mitternacht), alle Zeilen von `staging.trips`:

  | Dauer | Fahrten | über Mitternacht |
  |---|---|---|
  | ≤ 0 min | 85,722 | 0.0 % |
  | > 0 bis 180 min | 7,113,124 | 1.0 % |
  | > 180 bis 1440 min | 3,482 | 42.1 % |
  | > 1440 min | 72 | 100 % |
- **Follow-ups** (what surprised you, what you asked next): Überrascht hat uns, dass alle Fahrten von vendor 7 (Helix) eine Dauer ≤ 0 haben.
  Danach gefragt: Wie viele der auffälligen Fahrten gehen über Mitternacht?
- **Finding:** Der Median von 13.67 min liegt in unserem erwarteten Bereich von 10 bis 20 Minuten. Die Verteilung hat einen langen
  Ausläufer: 99 % der Fahrten dauern höchstens 72 min, die längste 9,265 min (ca. 6.4 Tage).
  Dauern ≤ 0 kommen fast nur von einem Vendor: 84,946 der 85,722 Fahrten stammen von vendor 7 (Helix), und das sind 100 % seiner
  Fahrten. Hier war unsere Hypothese falsch. Fahrten über 3 Stunden (3,554) und über 24 Stunden (72) kommen dagegen von
  verschiedenen Vendors (vor allem 1 und 2); hier stimmte die Hypothese. 42.1 % der Fahrten zwischen 3 und 24 Stunden gehen
  über Mitternacht (normale Fahrten: 1.0 %); das ist ein Hinweis auf unsere Mitternachts-Vermutung, aber kein Beweis,
  weil lange Fahrten ohnehin öfter über Mitternacht gehen.
- **Decision:** Zeilen 3–5 in der Decision table.
  - **Helix (vendor 7): flag** (Label-Qualität). Das Gerät von Helix misst die Dauer bei 100 % der Fahrten falsch (≤ 0 min),
    deshalb vertrauen wir diesem Label nicht. Wir markieren statt zu löschen, damit die Fahrten beim Audit (R5) nachvollziehbar bleiben.
  - **Gültiges Label: 1 bis 180 Minuten.** Fahrten unter 1 Minute sind vermutlich storniert oder das Gerät war defekt.
    Fahrten über 180 Minuten liegen über dem 99.9-%-Quantil (126.42 min) und sind Ausreißer, die die Auswertung verzerren:
    mit Label 1–1440 min steigt die MAE der Zonenpaar-Regel von 5.06 auf 5.44 min. Beide Gruppen werden markiert, nicht gelöscht.

### Q4 — Which implied speeds (distance / duration) are impossible in New York?
- **Theme:** B
- **Hypothesis** (written before the first prompt): Eine normale Taxifahrt in New York hat etwa 20 bis 30 km/h (ca. 12 bis 19 mph).
  Ab etwa 60 km/h (ca. 37 mph) halten wir die Geschwindigkeit für unmöglich. Fahrten mit Distanz 0, aber Dauer > 0 kann es geben,
  z. B. wenn das Gerät defekt ist.
- **Evidence:** Notebook B3 (nur Dauer > 0, N = 7,116,678). `trip_distance` nur als Plausibilitätscheck, nicht als Feature (R1).

  | service_type | N | p0.1 | p1 | p50 | p99 | p99.9 | max |
  |---|---|---|---|---|---|---|---|
  | alle | 7,116,678 | 0.0 | 0.0 | 9.03 | 34.68 | 46.76 | 4,816,614.80 |
  | green | 77,591 | 0.0 | 0.0 | 9.46 | 34.11 | 817.95 | 980,895.93 |
  | yellow | 7,039,087 | 0.0 | 0.0 | 9.02 | 34.68 | 46.48 | 4,816,614.80 |

  *Geschwindigkeit in mph.* `trip_distance = 0` bei Dauer > 0: 249,561 Fahrten (yellow vendor 2: 228,317). Geschwindigkeit > 80 mph (vorläufige Grenze `MAX_SPEED`): 1,931 Fahrten.

  ![Implizite Geschwindigkeit (log-x), N = 6,867,117; Filter: duration_min > 0, speed_mph > 0, Anteil je service_type normiert](figures/lab2_B3_speed_hist.png)

  Fahrten über verschiedenen Geschwindigkeitsgrenzen (Dauer > 0): > 60 km/h (37.28 mph): 44,245; > 80 km/h: 4,724;
  > 100 km/h: 2,486; > 80 mph (≈ 129 km/h): 1,931.

  `trip_distance = 0` bei Dauer > 0, nach Vendor:

  | service_type | vendor | Fahrten | Median-Dauer (min) | davon im Label 1–180 min |
  |---|---|---|---|---|
  | yellow | 2 Curb Mobility | 228,317 | 14.4 | 191,105 |
  | yellow | 1 Creative Mobile | 18,611 | 0.5 | 7,225 |
  | green | 2 Curb Mobility | 2,063 | 0.2 | 704 |
  | green | 1 Creative Mobile | 570 | 9.1 | 490 |
- **Follow-ups** (what surprised you, what you asked next): Überrascht hat uns, dass die Fahrten mit Distanz 0 je nach Vendor
  sehr unterschiedlich lang sind. Danach gefragt: Median-Dauer der Fahrten mit Distanz 0 nach Vendor; Anzahl Fahrten über 60, 80 und 100 km/h.
- **Finding:** Die typische Geschwindigkeit ist niedriger als erwartet: Median ca. 14.5 km/h (9.03 mph) statt 20 bis 30 km/h.
  Unsere Grenze von 60 km/h ist zu streng: 44,245 Fahrten sind schneller, und das 99-%-Quantil liegt schon bei ca. 56 km/h.
  Auf Highways (z. B. zum Flughafen) sind höhere Geschwindigkeiten möglich. Unmöglich sind dagegen Werte wie das Maximum von
  4.8 Mio. mph. Bei Distanz 0 gibt es zwei Arten von Fahrten: bei yellow vendor 1 (Median 0.5 min) sehen sie aus wie stornierte
  Fahrten, bei yellow vendor 2 (Median 14.4 min) wie echte Fahrten, bei denen nur die Distanz nicht gespeichert wurde.
- **Decision:** Zeilen 6 und 7 in der Decision table.
  - **Geschwindigkeit > 80 mph (≈ 129 km/h): flag** (Label-Qualität). Diese Grenze ist ganz sicher unmöglich;
    sie wurde auch im Notebook vorläufig verwendet.
  - **Distanz 0: keep.** Die Distanz ist kein Modell-Input (das wäre Leakage), eine fehlende Distanz schadet dem Label also nicht.
    Die kurzen Fahrten mit Distanz 0 (z. B. yellow vendor 1, Median 0.5 min) werden ohnehin von der Regel „unter 1 min“ (Zeile 4) markiert.

### Q5 — How do Flex Fare trips differ from metered trips in share, pickup borough and median duration?
- **Theme:** C
- **Hypothesis** (written before the first prompt): Wir haben erwartet, dass etwa 60 % der yellow-Fahrten Flex Fare sind.
  Auf einer ähnlichen Strecke dauern Flex-Fare- und Taxameter-Fahrten gleich lang. Die Gebiete kennen wir nicht genau;
  wenn Manhattan ein gutes Gebiet ist, erwarten wir dort mehr Flex-Fare-Fahrten.
- **Evidence:** Notebook C1.

  | service_type | Fahrtart | n | % des service_type | Median-Dauer (min) |
  |---|---|---|---|---|
  | green | Taxameter | 66,844 | 86.09 | 12.17 |
  | green | unbekannt (`payment_type` NULL) | 10,801 | 13.91 | 26.12 |
  | yellow | Flex Fare | 2,111,375 | 29.63 | 16.22 |
  | yellow | Taxameter | 5,013,380 | 70.37 | 12.62 |

  | Pickup-Borough | Flex Fare: % | Flex Fare: Median (min) | Taxameter: % | Taxameter: Median (min) |
  |---|---|---|---|---|
  | Manhattan | 82.04 | 15.50 | 86.61 | 11.43 |
  | Brooklyn | 9.91 | 21.55 | 2.06 | 34.38 |
  | Queens | 6.28 | 19.37 | 10.40 | 31.65 |
  | Bronx | 1.72 | 17.97 | 0.71 | 46.06 |
  | Staten Island | 0.03 | 23.78 | 0.00 | 14.47 |

  ![Pickup-Borough: Flex Fare vs. Taxameter, N = 7,202,400; Filter: alle Zeilen von staging.trips](figures/lab2_C1_flex_vs_meter_borough.png)

  Vergleich auf derselben Strecke (Notebook C1b; yellow, ohne Helix, Label 1–180 min):

  | | Wert |
  |---|---|
  | Median-Dauer Flex Fare, alle Strecken (N = 2,105,542) | 16.25 min |
  | Median-Dauer Taxameter, alle Strecken (N = 4,858,578) | 12.77 min |
  | Zonenpaare mit je mind. 30 Flex-Fare- und 30 Taxameter-Fahrten | 4,774 (1,699,255 Flex-Fare-, 4,209,944 Taxameter-Fahrten) |
  | Median der Differenz Flex − Taxameter je Zonenpaar | −0.47 min |
  | Mittel der Differenz, gewichtet mit Flex-Fare-Fahrten | −0.36 min |
  | Zonenpaare, in denen Flex Fare länger dauert | 39.72 % |
- **Follow-ups** (what surprised you, what you asked next): Überrascht hat uns, dass Flex Fare insgesamt länger dauert.
  Danach gefragt: Dauern Flex Fare und Taxameter auf derselben Strecke (gleiches Zonenpaar) gleich lang?
- **Finding:** Unsere Schätzung war falsch: Nur 29.63 % der yellow-Fahrten sind Flex Fare, 70.37 % sind Taxameter-Fahrten;
  bei green gibt es keine Flex-Fare-Fahrten. Insgesamt dauern Flex-Fare-Fahrten länger (Median 16.25 vs. 12.77 min).
  Auf derselben Strecke dauern sie aber etwa gleich lang (Median der Differenz −0.47 min), wie in unserer Hypothese.
  Der Unterschied kommt also daher, dass Flex-Fare-Fahrten andere, längere Strecken fahren. Bei beiden Fahrtarten liegt der
  größte Teil der Pickups in Manhattan (Taxameter 86.61 %, Flex Fare 82.04 %). In Brooklyn ist der Anteil bei Flex Fare
  aber viel höher (9.91 % vs. 2.06 %), ebenso in der Bronx (1.72 % vs. 0.71 %). Die Fahrten, die QuoteCab verkauft,
  sehen also anders aus als der Durchschnitt aller Fahrten.
- **Decision:** Zeile 8 in der Decision table: **keep** und Flex Fare als eigenen Auswertungs-Slice berichten.
  Das Modell lernt aus allen Fahrten, aber die MAE wird zusätzlich getrennt für Flex Fare (`payment_type = 0`) und die übrigen
  Fahrten angegeben. Nur mit Flex-Fare-Fahrten zu trainieren würde viele Daten verlieren, und für green gäbe es gar keine Daten.
  Nur eine Gesamt-MAE würde vor allem die Taxameter-Fahrten zeigen; wir brauchen aber auch die Qualität für Flex Fare.

### Q6 — How many airport and negotiated-fare trips are there, and what do their durations look like?
- **Theme:** C
- **Hypothesis** (written before the first prompt): Die meisten Fahrten haben den Standardtarif, danach kommen Flughafenfahrten,
  dann Negotiated fare und zuletzt Fahrten außerhalb der Stadt (Nassau/Westchester). Flughafenfahrten dauern länger als normale
  Fahrten, weil Flughäfen meist außerhalb der Stadt liegen. Negotiated-fare-Fahrten können lang sein, etwa 20 Minuten bis 1 Stunde.
  Für Negotiated fare kann QuoteCab vermutlich keinen festen Preis nach Dauer anbieten, weil jemand das Taxi z. B. für eine
  Rundfahrt mit mehreren Stopps an verschiedenen Orten mieten kann.
- **Evidence:** Notebook C2 (Quantile nur über Dauer > 0).

  | rate_code_id | Bedeutung | service_type | n | % | p10 (min) | Median (min) | p90 (min) |
  |---|---|---|---|---|---|---|---|
  | 1 | Standard rate | green | 63,252 | 81.46 | 5.28 | 12.28 | 25.53 |
  | 1 | Standard rate | yellow | 4,553,135 | 63.91 | 4.62 | 11.78 | 26.98 |
  | 2 | JFK | green | 178 | 0.23 | 0.10 | 35.93 | 62.60 |
  | 2 | JFK | yellow | 153,679 | 2.16 | 29.13 | 46.12 | 69.53 |
  | 3 | Newark | green | 38 | 0.05 | 0.09 | 39.17 | 55.61 |
  | 3 | Newark | yellow | 21,415 | 0.30 | 3.32 | 30.92 | 54.61 |
  | 4 | Nassau or Westchester | green | 71 | 0.09 | 22.82 | 33.17 | 52.50 |
  | 4 | Nassau or Westchester | yellow | 15,494 | 0.22 | 18.52 | 36.05 | 68.04 |
  | 5 | Negotiated fare | green | 3,303 | 4.25 | 0.05 | 2.17 | 29.20 |
  | 5 | Negotiated fare | yellow | 57,891 | 0.81 | 0.07 | 1.63 | 43.34 |
  | 6 | Group ride | yellow | 7 | 0.00 | 0.13 | 0.23 | 2.72 |
  | 99 | Null/unknown | green | 2 | 0.00 | – | – | – |
  | 99 | Null/unknown | yellow | 211,759 | 2.97 | 20.50 | 46.52 | 91.07 |
  | NULL | – | green | 10,801 | 13.91 | siehe Notebook | | |
  | NULL | – | yellow | 2,111,375 | 29.63 | siehe Notebook | | |

  *Die 2,111,375 yellow-Fahrten mit `rate_code_id` NULL sind genau die Flex-Fare-Fahrten (siehe Q1).*

  Wie viele Fahrten je Rate Code noch im Label 1–180 min liegen (ohne Helix), green und yellow zusammen (Notebook C2b):

  | rate_code_id | Fahrten | davon im Label 1–180 min, ohne Helix | davon Dauer < 1 min | davon Helix |
  |---|---|---|---|---|
  | 2 JFK | 153,857 | 146,129 | 7,637 | 1,451 |
  | 3 Newark | 21,453 | 19,598 | 1,835 | 139 |
  | 5 Negotiated fare | 61,194 | 30,895 | 30,229 | 1,031 |
  | 99 Null/unknown | 211,761 | 209,569 | 444 | 0 |
- **Follow-ups** (what surprised you, what you asked next): Überrascht hat uns die sehr kurze Median-Dauer bei Negotiated fare
  (1.63 min bei yellow). Danach gefragt: Wie viele Fahrten je Rate Code liegen noch im Label 1–180 min?
- **Finding:** Die Reihenfolge stimmt wie erwartet: Standardtarif (64.1 % aller Fahrten), dann Flughafen (JFK und Newark zusammen
  175,310 Fahrten, 2.4 %), dann Negotiated fare (61,194, 0.8 %) und zuletzt Nassau/Westchester (15,565, 0.2 %).
  Flughafenfahrten dauern deutlich länger als Standardfahrten (Median yellow: JFK 46.1 min, Newark 30.9 min, Standard 11.8 min),
  weil die Flughäfen außerhalb der Stadt liegen. Bei Negotiated fare liegt der Median nur bei 1.6 min, aber p10 (0.07 min) und
  p90 (43.3 min) liegen weit auseinander; wir vermuten zwei verschiedene Arten von Fahrten: sehr kurze (die Hälfte dauert unter
  1 min) und echte lange Fahrten. Rate Code 99 (211,761 Fahrten, „unbekannt“) sieht mit Median 46.5 min ähnlich aus wie JFK.
- **Decision:** Zeilen 9–11 in der Decision table.
  - **Negotiated fare (Rate Code 5): flag** (Scope). Der Fahrpreis wird hier nicht nach der Zeit berechnet,
    QuoteCab braucht aber die Zeit für seinen Preis.
  - **Flughafen (JFK, Newark): keep.** QuoteCab zeigt auch die Ankunftszeit, und dafür braucht man die Dauer auch bei Flughafenfahrten.
  - **Rate Code 99: keep.** Die Dauern sehen normal aus, und `rate_code_id` ist kein Modell-Input.

### Q7 — How good is the current rule (R2), and where is it worst?
- **Theme:** D
- **Hypothesis** (written before the first prompt): Die MAE der Regel liegt bei etwa 2.5 Minuten. Der Zonenpaar-Median ist
  vermutlich besser als ein einziger globaler Median. Am schlechtesten ist die Regel bei Negotiated fare, weil dort die Zeit
  nicht festgelegt ist (zu den Boroughs hatten wir keine Erwartung). Die Regel funktioniert nicht immer gut, weil sich die
  Dauern mit der Jahreszeit ändern: z. B. im Dezember vor Neujahr volle Straßen und mehr Verkehr, ähnlich im Sommer,
  im Oktober und November eher kürzere Dauern. Ein Median aus dem Vormonat kann deshalb danebenliegen.
- **Evidence:** Notebook D1–D3, Tabellen in „The rule to beat“ unten, Abbildung `lab2_D2_rule_mae_by_borough.png`.

  Zonenpaar-Regel nach Rate-Code-Gruppe und Fahrtart (Notebook D2b; Februar, Label 1–180 min):

  | Slice | Fahrten (Feb.) | MAE Zonenpaar (min) | MAE ($) | mittlerer Fehler (min) | MAE globaler Median (min) |
  |---|---|---|---|---|---|
  | 99 unbekannt | 99,914 | 18.16 | 12.71 | −13.09 | 37.29 |
  | 4 Nassau/Westchester | 7,091 | 15.22 | 10.66 | −6.93 | 26.62 |
  | 2/3 Flughafen (JFK, Newark) | 75,473 | 11.58 | 8.10 | −5.36 | 35.51 |
  | 5 Negotiated fare | 13,620 | 9.28 | 6.49 | −2.06 | 18.38 |
  | leer (Flex Fare, green App-Fahrten) | 1,025,989 | 4.71 | 3.30 | −1.39 | 8.05 |
  | 1 Standard | 2,138,698 | 4.33 | 3.03 | −1.79 | 7.39 |
  | **Flex Fare** | 1,020,617 | 4.68 | 3.28 | −1.37 | 7.99 |
  | **übrige Fahrten** | 2,340,168 | 5.23 | 3.66 | −2.41 | 9.72 |

  Januar vs. Februar (Notebook D2c; Label 1–180 min):

  | Pickup-Monat | Fahrten | Median Dauer (min) | Mittelwert Dauer (min) |
  |---|---|---|---|
  | 2026-01 | 3,678,288 | 13.62 | 17.20 |
  | 2026-02 | 3,360,785 | 14.28 | 17.86 |

  Auf denselben Zonenpaaren (7,250 Paare mit je mind. 30 Fahrten pro Monat): Februar-Median minus Januar-Median,
  gewichtet mit den Februar-Fahrten: +0.84 min; in 80.91 % der Zonenpaare dauert der Februar länger.
- **Follow-ups** (what surprised you, what you asked next): Danach gefragt: Wie gut ist die Regel bei Negotiated fare und den
  anderen Rate Codes? Dauern die Fahrten im Februar länger als im Januar?
- **Finding:** Die Regel ist schlechter als erwartet: Die MAE des Zonenpaar-Medians liegt bei 5.06 min (3.54 $), nicht bei 2.5 min.
  Sie ist aber deutlich besser als ein einziger globaler Median (9.20 min). Negotiated fare ist nicht der schlechteste Slice
  (MAE 9.28 min); am schlechtesten ist Rate Code 99 „unbekannt“ (18.16 min). Bei den Boroughs ist Staten Island am schlechtesten
  (13.74 min), aber mit nur 414 Fahrten; die Bronx (12.72 min, 35,075 Fahrten) ist das verlässlichere Beispiel. Manhattan ist am
  besten (4.37 min). Unsere Vermutung, dass sich die Dauern mit der Zeit ändern, stimmt: Auf denselben Zonenpaaren dauern
  Februar-Fahrten im Mittel 0.84 min länger als Januar-Fahrten. Deshalb schätzt die Regel mit dem Januar-Median die Dauer im
  Februar zu kurz (mittlerer Fehler in allen Boroughs negativ). Für QuoteCab heißt das: zu niedrige Preise, und Fahrer lehnen ab.
- **Decision:** Zeilen 12–14 in der Decision table.
  - **Baseline:** Jedes spätere Modell muss die Zonenpaar-Regel schlagen: MAE 5.06 min (3.54 $) auf Februar, Label 1–180 min.
  - **Pflicht-Slices:** Jedes Modell wird zusätzlich nach Pickup-Borough, nach Taxi-Typ und nach Flex Fare / übrige Fahrten
    ausgewertet. Borough: R3 verlangt, dass in keinem Borough systematisch zu viel oder zu wenig berechnet wird, und die Bronx ist
    fast dreimal so schlecht wie Manhattan. Taxi-Typ: R3 verlangt guten Service für yellow und green, und green hat viel weniger Fahrten.
    Flex Fare: das sind genau die Fahrten, die QuoteCab verkauft (Q5).
  - **Label-Definition:** Wir bleiben bei 1–180 min und schreiben die Definition neben jede MAE, weil sich die MAE mit der
    Definition ändert (5.06 / 5.44 / 5.46 min).

## The rule to beat (theme D)

Medians from January, applied to February, with your label definition from theme B. The agent may fill in the numbers.

*Label (vorläufig, im Notebook `LABEL_MIN`/`LABEL_MAX`): 1 ≤ Dauer ≤ 180 min. Median pro (pickup_location_id, dropoff_location_id) aus Januar 2026, getestet auf Februar 2026 (N = 3,360,785). Unbekannte Zonenpaare → globaler Januar-Median: 7,898 Fahrten (0.24 %).*

| Predictor | MAE (min) | MAE ($ at $0.70/min) |
|---|---|---|
| global median | 9.20 | 6.44 |
| zone-pair median | 5.06 | 3.54 |

| Slice | MAE zone-pair rule (min) | MAE ($) | Mean signed error (min) | N trips |
|---|---|---|---|---|
| Manhattan | 4.37 | 3.06 | −1.85 | 2,871,632 |
| Brooklyn | 8.65 | 6.06 | −3.08 | 153,447 |
| Queens | 8.93 | 6.25 | −3.81 | 296,107 |
| Unknown | 9.26 | 6.48 | −4.53 | 3,564 |
| Bronx | 12.72 | 8.90 | −2.74 | 35,075 |
| N/A | 13.01 | 9.11 | −4.55 | 515 |
| EWR | 13.73 | 9.61 | −10.52 | 31 |
| Staten Island | 13.74 | 9.61 | −9.14 | 414 |
| **yellow** | 5.06 | 3.54 | −2.09 | 3,324,719 |
| **green** | 5.27 | 3.69 | −2.35 | 36,066 |

*Slice = Pickup-Borough bzw. Taxi-Typ. Mean signed error = Vorhersage − Ist (negativ = Regel unterschätzt die Dauer).*

![Zonenpaar-Regel: MAE pro Pickup-Borough (Feb.), N = 3,360,785; Filter: Label 1–180 min, Medians aus Jan. 2026, getestet auf Feb. 2026](figures/lab2_D2_rule_mae_by_borough.png)

Label-Definition vs. MAE (Notebook D3):

| Label-Definition | N (Feb.) | MAE global median (min) | MAE zone-pair (min) | MAE zone-pair ($) |
|---|---|---|---|---|
| 1–180 min | 3,360,785 | 9.20 | 5.06 | 3.54 |
| 1–1440 min | 3,362,411 | 9.57 | 5.44 | 3.81 |
| alles > 0 min | 3,396,609 | 9.64 | 5.46 | 3.82 |

**Interpretation:** Die Zonenpaar-Regel halbiert den Fehler gegenüber dem globalen Median (5.06 statt 9.20 min), ist aber
in den Außenbezirken viel schlechter als in Manhattan (Bronx 12.72 vs. 4.37 min) und schätzt überall zu kurz, weil Februar-Fahrten
länger dauern als Januar-Fahrten. Die Zahl hängt von der Label-Definition ab; deshalb gilt für alle Vergleiche Label 1–180 min
(Details: Q7, Finding und Decision).

## Decision table

One row per decision. The next lab turns each row into a cleaning rule in the pipeline.

| # | Finding | Evidence (figure or table) | Decision (exclude / flag / fix / keep) | Rows affected | Business reason |
|---|---|---|---|---|---|
| 1 | NULLs sind strukturell: Spalten fehlen je nach Taxi-Typ; Flex-Fare-/App-Fahrten haben mehrere Spalten gleichzeitig NULL | Q1, NULL-Tabelle | keep | 7,202,400 Zeilen mit mind. einer NULL; davon Flex Fare yellow 2,111,375, App-Gruppe green 10,801; keine Zeile entfernt | Löschen würde alle Flex-Fare-Fahrten entfernen, also genau die Fahrten, die QuoteCab verkauft; die Spalten sind keine Modell-Inputs (R1) |
| 2 | 17 Fahrten mit Pickup außerhalb Jan.–Feb. 2026 (27.–31.12.2025 und 01.03.2026), alle vendor 2; vermutlich Fehler bei Datum/Uhrzeit | Q2, Tabelle der 17 Fahrten | flag | 17 (green 7, yellow 10) | Fahrten außerhalb der angefragten Monate sollen nicht in Mediane oder Modell einfließen; markieren statt löschen, damit sie beim Audit (R5) nachvollziehbar bleiben |
| 3 | Alle Fahrten von vendor 7 (Helix) haben Dauer ≤ 0 min | Q3, Tabelle nach Vendor | flag (Label-Qualität) | 84,946 (alle yellow) | Defektes Gerät: das Label ist nicht vertrauenswürdig; markieren statt löschen für das Audit (R5) |
| 4 | Dauer unter 1 min (ohne Helix) | Q3, Quantile; Zeilenzahlen unten | flag (Label-Qualität) | 74,815 (Dauer ≤ 0: 776; 0 bis < 1 min: 74,039) | Vermutlich stornierte Fahrten oder defekte Geräte, kein echtes Label für eine Fahrtdauer |
| 5 | Dauer über 180 min | Q3, Quantile und Vendor-Tabelle | flag (Label-Qualität) | 3,554 (green 271, yellow 3,283) | Über dem 99.9-%-Quantil (126.42 min); Ausreißer verzerren die Auswertung (MAE 5.06 → 5.44 min bei Label 1–1440 min) |
| 6 | Implizite Geschwindigkeit über 80 mph (≈ 129 km/h) | Q4, Geschwindigkeits-Quantile | flag (Label-Qualität) | 1,931 (green 295, yellow 1,636); davon nicht schon durch Zeilen 3–5 markiert: 992 | Ganz sicher unmögliche Geschwindigkeit: Distanz oder Zeit ist falsch, dem Label vertrauen wir nicht |
| 7 | `trip_distance = 0` bei Dauer > 0 | Q4, Tabelle Distanz 0 nach Vendor | keep | 249,561; davon im Label 1–180 min: 199,524 | Distanz ist kein Modell-Input (Leakage); kurze Fahrten mit Distanz 0 werden schon durch Zeile 4 markiert |
| 8 | Flex-Fare-Fahrten fahren andere, längere Strecken (mehr Brooklyn und Bronx); auf derselben Strecke gleich lang | Q5, Borough-Tabelle und Vergleich auf derselben Strecke | keep, Flex Fare als eigener Auswertungs-Slice | 2,111,375 Flex-Fare-Fahrten (alle yellow); keine Zeile entfernt | QuoteCab verkauft Flex-Fare-Fahrten; eine Gesamt-MAE zeigt vor allem Taxameter-Fahrten. Nur Flex Fare zum Training würde Daten verlieren und green ganz weglassen |
| 9 | Negotiated fare (Rate Code 5): Median 1.6 min, zwei Arten von Fahrten (sehr kurz und lang) | Q6, Rate-Code-Tabellen | flag (Scope) | 61,194 (green 3,303, yellow 57,891); davon nicht schon durch Zeilen 3–5 markiert: 30,895 | Der Preis wird nicht nach der Zeit berechnet; QuoteCab braucht aber die Zeit für seinen Preis |
| 10 | Flughafenfahrten (JFK, Newark) dauern deutlich länger (Median JFK 46.1 min) | Q6, Rate-Code-Tabellen | keep | 175,310 (green 216, yellow 175,094) | QuoteCab zeigt auch die Ankunftszeit, dafür braucht man die Dauer auch bei Flughafenfahrten |
| 11 | Rate Code 99 („unbekannt“) sieht aus wie JFK (Median 46.5 min) | Q6, Rate-Code-Tabellen | keep | 211,761 (green 2, yellow 211,759) | Die Dauern sehen normal aus; `rate_code_id` ist kein Modell-Input |
| 12 | Zonenpaar-Regel (R2): MAE 5.06 min, globaler Median 9.20 min | Q7, D1 | Baseline festlegen: 5.06 min (3.54 $), Label 1–180 min | 3,360,785 Februar-Fahrten in der Auswertung; keine Zeile entfernt | Ein Modell wird nur eingesetzt, wenn es die aktuelle Regel auf zukünftigen Fahrten schlägt (R2) |
| 13 | MAE je Borough sehr unterschiedlich (Manhattan 4.37, Bronx 12.72 min); Flex Fare 4.68 vs. übrige 5.23 min | Q7, D2 und D2b | Pflicht-Slices: Pickup-Borough, Taxi-Typ, Flex Fare / übrige | alle ausgewerteten Fahrten; keine Zeile entfernt | R3: kein Borough und kein Taxi-Typ darf systematisch zu teuer oder zu billig sein; Flex Fare sind die Fahrten, die QuoteCab verkauft |
| 14 | MAE hängt von der Label-Definition ab (5.06 / 5.44 / 5.46 min) | Q7, D3 | Label 1–180 min festlegen und neben jeder MAE angeben | Fahrten außerhalb des Labels: siehe Zeilen 3–5 | Ergebnisse sind nur vergleichbar, wenn alle Modelle dasselbe Label verwenden |

### Zeilenzahlen als Grundlage (vom Agenten übertragen, alle Zeilen von `staging.trips`, N = 7,202,400)

Nur Zählungen pro Filter – keine Entscheidung. Übernehmt die passende Zahl in „Rows affected“.

| Filter | Evidence | green | yellow | gesamt |
|---|---|---|---|---|
| mindestens eine Spalte NULL (`DROP rows WITH NULL`) | Q1 | 77,645 | 7,124,755 | 7,202,400 |
| `payment_type` IS NULL | Q1, Q5 | 10,801 | 0 | 10,801 |
| `rate_code_id` IS NULL | Q1, Q6 | 10,801 | 2,111,375 | 2,122,176 |
| Pickup außerhalb Jan.–Feb. 2026 | Q2 | 7 | 10 | 17 |
| Dauer ≤ 0 min | Q3 | 54 | 85,668 | 85,722 |
| davon vendor 7 (Helix) | Q3 | 0 | 84,946 | 84,946 |
| 0 < Dauer < 1 min | Q3 | 2,355 | 71,684 | 74,039 |
| Dauer > 180 min | Q3 | 271 | 3,283 | 3,554 |
| Dauer > 1440 min | Q3 | 0 | 72 | 72 |
| außerhalb Label 1–180 min | Q3, D | 2,680 | 160,635 | 163,315 |
| `trip_distance` = 0 bei Dauer > 0 | Q4 | 2,633 | 246,928 | 249,561 |
| Geschwindigkeit > 80 mph | Q4 | 295 | 1,636 | 1,931 |
| Flex Fare (`payment_type` = 0) | Q5 | 0 | 2,111,375 | 2,111,375 |
| Flughafen (`rate_code_id` 2, 3) | Q6 | 216 | 175,094 | 175,310 |
| Negotiated fare (`rate_code_id` 5) | Q6 | 3,303 | 57,891 | 61,194 |
| `rate_code_id` = 99 | Q6 | 2 | 211,759 | 211,761 |
