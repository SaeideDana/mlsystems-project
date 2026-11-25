# Lab 4 – Plan: Features, die es zur Buchungszeit gibt

Anleitung: [labs/lab4.md](../../labs/lab4.md). Evidenz: [notebooks/lab4_features.ipynb](../../notebooks/lab4_features.ipynb).
Report: [reports/lab4.md](../../reports/lab4.md).

Die Buchungszeit ist bei uns die **Pickup-Zeit** (QuoteCab-Fahrgäste buchen wenige Minuten vor dem Pickup).

## Feature-Tabelle (Allow-List)

Diese Tabelle ist die Allow-List: die Feature-Tabelle in der Lake enthält genau diese Features, dazu Label, Split und
Slice-Spalten. Ein Test in `tests/` prüft das.

| Feature | Built from | Known when? | Computed on which rows? | Why it should help |
|---|---|---|---|---|
| `hour_of_day` | Pickup-Zeit (Stunde 0–23, Ortszeit) | bei der Buchung | — (pro Zeile) | Daran sieht man die Rush hour |
| `day_of_week` | Pickup-Zeit (ISO-Wochentag, Mo = 1 … So = 7) | bei der Buchung | — (pro Zeile) | Daran sieht man Mo–Fr und die freien Tage |
| `is_rush_hour` | Pickup-Zeit (Stunde, Wochentag), Kalender `federal` aus `raw.holidays` | bei der Buchung | — (pro Zeile) | Die Stunden 15 bis 18 sind an Werktagen die langsamsten und die vollsten Stunden |
| `is_federal_holiday` | Pickup-Datum, Kalender `federal` aus `raw.holidays` (`seeds/holidays.csv`) | bei der Buchung (Feiertage stehen lange vorher fest) | — (pro Zeile) | Das Modell weiß, warum die Straßen leer sind |
| `zone_pair_median` | Dauer (`duration_min`) früherer Modell-Fahrten mit demselben Paar (`pickup_location_id`, `dropoff_location_id`); Fallback: Borough-Paar, dann alle Fahrten | bei der Buchung | Kalendermonat vor dem Pickup-Monat (Dezember für Januar, Januar für Februar), nur Fahrten, die vor dem 1. des Pickup-Monats geendet haben | Es ist die aktuelle Regel |
| `trip_distance` | Distanz des Taxameters (Meilen), **Stellvertreter** für die Route, die QuoteCabs Kartendienst bei der Buchung plant (Annahme, siehe Entscheidung 4) | bei der Buchung (Annahme: geplante Route) | — (pro Zeile) | `trip_distance` sagt, wie lang die Fahrt genau ist |
| `is_flex_fare` | `payment_type = 0` (nur dieses Flag, **nicht** die Spalte `payment_type`) | bei der Buchung (Flex Fare = Festpreis, in der App vor der Fahrt angenommen) | — (pro Zeile) | Wir wollen mit Flex Fare arbeiten |
| `is_school_break` | Pickup-Datum, Kalender `nyc_schools` aus `raw.holidays` | bei der Buchung (Schulkalender steht vorher fest) | — (pro Zeile) | Das Modell soll wissen, welche Tage Schulferien sind, und den Unterschied lernen können |
| `forecast_temperature_2m` | Temperatur in 2 m Höhe (°C) aus `staging.weather_hourly` mit `source = 'forecast'` (Historical Forecast API), Stunde = Pickup-Stunde (Ortszeit) | bei der Buchung (Vorhersage für die Pickup-Stunde) | — (pro Zeile, Join über die Pickup-Stunde) | Das Wetter ändert die Geschwindigkeit und die Zahl der Autos; das Modell kann beides lernen |
| `forecast_precipitation` | Niederschlag (mm, Regen + Schnee als Wasser) aus `staging.weather_hourly` mit `source = 'forecast'` (Historical Forecast API), Stunde = Pickup-Stunde (Ortszeit) | bei der Buchung (Vorhersage für die Pickup-Stunde) | — (pro Zeile, Join über die Pickup-Stunde) | Das Wetter ändert die Geschwindigkeit und die Zahl der Autos; das Modell kann beides lernen |
| `forecast_rain` | Regen (mm) aus `staging.weather_hourly` mit `source = 'forecast'` (Historical Forecast API), Stunde = Pickup-Stunde (Ortszeit) | bei der Buchung (Vorhersage für die Pickup-Stunde) | — (pro Zeile, Join über die Pickup-Stunde) | Das Wetter ändert die Geschwindigkeit und die Zahl der Autos; das Modell kann beides lernen |
| `forecast_snowfall` | Schneefall (cm) aus `staging.weather_hourly` mit `source = 'forecast'` (Historical Forecast API), Stunde = Pickup-Stunde (Ortszeit) | bei der Buchung (Vorhersage für die Pickup-Stunde) | — (pro Zeile, Join über die Pickup-Stunde) | Das Wetter ändert die Geschwindigkeit und die Zahl der Autos; das Modell kann beides lernen |
| `forecast_wind_speed_10m` | Wind in 10 m Höhe (km/h) aus `staging.weather_hourly` mit `source = 'forecast'` (Historical Forecast API), Stunde = Pickup-Stunde (Ortszeit) | bei der Buchung (Vorhersage für die Pickup-Stunde) | — (pro Zeile, Join über die Pickup-Stunde) | Das Wetter ändert die Geschwindigkeit und die Zahl der Autos; das Modell kann beides lernen |


### Eigene Features (Step 5, je ein Run gegen Run A)

| Feature | Built from | Known when? | Computed on which rows? | Why it should help |
|---|---|---|---|---|
| `zone_pair_hour_median` | Dauer früherer Modell-Fahrten mit demselben Zonenpaar **und** derselben Tageszeit-Spanne; Fallback: `zone_pair_median` | bei der Buchung | Kalendermonat vor dem Pickup-Monat, nur Fahrten, die vor dem 1. des Pickup-Monats geendet haben | Weil wir die Uhrzeit brauchen |
| `zone_pair_median_speed` | Median-Geschwindigkeit (`trip_distance` / Dauer) früherer Modell-Fahrten mit demselben Zonenpaar; Fallback: Borough-Paar, dann alle | bei der Buchung | wie oben (Vormonat, vor dem 1. geendet) | Aus Distanz und Ein- und Aussteigezeit der früheren Fahrten kann man die Geschwindigkeit berechnen und für spätere Vorhersagen benutzen |
| `zone_pair_trip_count` | Anzahl früherer Modell-Fahrten mit demselben Zonenpaar (0, wenn keine) | bei der Buchung | wie oben (Vormonat, vor dem 1. geendet) | Die Anzahl hat Einfluss: bei vielen Fahrten ist der Einfluss kleiner, bei wenigen Fahrten sehr groß |

## Entscheidungen

### 1. Rush hour

- **Entscheidung:** Rush hour sind die Pickup-Stunden **15, 16, 17 und 18** (Pickup von 15:00 bis 18:59 Uhr, Ortszeit),
  **nur Montag bis Freitag**. An **bundesweiten Feiertagen** (`federal`) gibt es keine Rush hour (sie werden wie das
  Wochenende behandelt). In den Schulferien (`nyc_schools`) gibt es die Rush hour wie an normalen Werktagen.
- **Begründung:** Weil 15 bis 18 Uhr die langsamsten und gleichzeitig die vollsten Stunden sind.
- **Evidenz:** [reports/figures/lab4_speed_by_hour.png](../../reports/figures/lab4_speed_by_hour.png) und Tabelle R2 im
  Notebook (train, 3,657,774 Fahrten). Mo–Fr, Median-Geschwindigkeit und Fahrten je Stunde:

  | Stunde | 11 | 12 | 13 | 14 | **15** | **16** | **17** | **18** |
  |---|---|---|---|---|---|---|---|---|
  | Median (mph) | 7.49 | 7.64 | 7.76 | 7.70 | **7.50** | **7.39** | **7.26** | **7.48** |
  | Fahrten | 112,133 | 118,866 | 122,264 | 134,762 | **145,675** | **150,013** | **173,597** | **183,572** |

### 2. Feiertage

- **Entscheidung:** zwei getrennte Flags, `is_federal_holiday` (Kalender `federal`) und `is_school_break`
  (Kalender `nyc_schools`). Der Kalender `ny_state` wird kein Feature.
- **Begründung:** Wenn wir die Schulferien nicht beachten, weiß das Modell nicht, welche Tage Schulferien sind, und kann
  den Unterschied nicht lernen.
- **Rush hour und Feiertage:** Die Rush hour fällt nur an `federal`-Feiertagen weg, nicht in den Schulferien, weil die
  Erwachsenen in den Schulferien zur Arbeit fahren. An `federal`-Feiertagen sind die Büros geschlossen, aber Restaurants,
  Einkaufszentren usw. haben geöffnet.
- **Evidenz:** Notebook, Zellen H1 und H2 (train). Feiertage je Split: train 1. und 19. Januar (`federal` und
  `nyc_schools`), 2. Januar (nur `nyc_schools`); validation 12. Februar (nur `ny_state`); test 16. Februar (`federal`)
  und 16. bis 20. Februar (`nyc_schools`). Median-Geschwindigkeit in train: Mo–Fr ohne Feiertag 8.67 mph (15–18 Uhr: 7.38),
  Sa–So ohne Feiertag 10.21 (8.80), 1. Januar 11.34 (9.56), 2. Januar 10.07 (8.30), 19. Januar 10.83 (9.37).

### 3. Zonenpaare ohne Fahrten im Vormonat (Fallback)

- **Entscheidung:** gestaffelter Fallback (Option d): Median des Zonenpaars → wenn das Paar im Vormonat keine Fahrt hat,
  Median des **Borough-Paars** (Pickup-Borough → Dropoff-Borough) → wenn auch das fehlt, **Median aller Fahrten**.
  Alle drei Stufen kommen aus demselben Vormonat (Dezember für Januar, Januar für Februar).
- **Begründung:** Wenn es das Zonenpaar nicht gibt, ist das Borough-Paar besser als der Median aller Fahrten.
- **Evidenz:** Notebook, Zellen Z1 und Z2. Paar ungesehen: train 7,503 von 3,657,774 Fahrten (0.21 %), validation 4,177
  von 1,801,028 (0.23 %); für alle 4,177 validation-Fahrten ist das Borough-Paar im Vormonat gesehen (train: 7,494 von
  7,503). Anteil ungesehen in validation nach Pickup-Borough: EWR 57 % (4 von 7), Staten Island 42 %, Bronx 4.6 %,
  Brooklyn 1.3 %, Queens 0.9 %, Manhattan 0.05 %.

### 4. Distanz

- **Annahme:** `trip_distance` wird während der Fahrt vom Taxameter gemessen. Wir benutzen es als Stellvertreter für die
  Routendistanz, die QuoteCabs Kartendienst bei der Buchung plant (die es in unseren Daten nicht gibt).
- **In welche Richtung ist der Stellvertreter optimistisch?** Unser Modell kennt die Distanz schon vorher (die wirklich
  gefahrene, z. B. mit einem Umweg). Dadurch wird die MAE auf validation **besser** (optimistisch) als bei QuoteCab im
  Betrieb, wo nur die geplante Route bekannt ist.

### 5. Flex Fare

- **Entscheidung:** `is_flex_fare` (1 wenn `payment_type = 0`, sonst 0) wird ein Feature (Option A). Nur das Flag: die
  übrigen Werte von `payment_type` (Kreditkarte, bar, keine Gebühr, Streitfall) werden erst bei der Bezahlung erfasst und
  sind darum kein Feature. Die Slice-Spalte "Flex Fare / übrige Fahrten" bleibt zusätzlich in der Feature-Tabelle.
- **Begründung:** Weil wir mit Flex Fare arbeiten wollen.
- **Evidenz:** Lab 2 (Q5): Flex Fare ist der Festpreis, den QuoteCab verkauft (rund 30 % der yellow-Fahrten). Lab 3,
  Run 1: MAE Flex Fare 5.03 min, übrige Fahrten 5.79 min.

### 6. Zeit- und Wetter-Features

- **Entscheidung:** `hour_of_day` und `day_of_week` aus der Pickup-Zeit; alle fünf Wetter-Variablen als **Vorhersage**
  (`forecast_temperature_2m`, `forecast_precipitation`, `forecast_rain`, `forecast_snowfall`, `forecast_wind_speed_10m`)
  für die Pickup-Stunde. Das gemessene Wetter (observed) ist kein Feature; es wird nur im Leakage-Run D benutzt.
- **Begründung Wetter:** Weil das Wetter sowohl die Geschwindigkeit als auch die Zahl der Autos ändert
  (Step 1: in der nassesten Stunde, 23. Februar 08:00, 394 Fahrten mit Median-Geschwindigkeit 11.37 mph; am 9. Februar
  08:00, kein Feiertag, 6,893 Fahrten mit 8.19 mph; am 16. Februar 08:00, Feiertag, 2,503 Fahrten mit 11.65 mph.
  Der 9. Februar wurde später ergänzt, die Entscheidung ist unverändert).

### 7. Zonen-IDs im Modell (Step 3)

- **Entscheidung:** `pickup_location_id` und `dropoff_location_id` gehen **nicht** als eigene Spalten ins Modell; die Zonen
  kommen nur über `zone_pair_median` ins Modell.
- **Begründung:** Weil One-hot nicht möglich ist (2 × 260 Spalten über 3.6 Millionen Zeilen passen nicht in den Speicher).
  Als Zahlen geben wir sie auch nicht: die Zonennummer ist ein Name, kein Wert (Zone 132 ist nicht "größer" als Zone 131).
  Die nützliche Information über die Zonen (die übliche Dauer zwischen zwei Zonen) steckt schon in `zone_pair_median`.
