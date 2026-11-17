# Lab 4 – Plan: Features, die es zur Buchungszeit gibt

Anleitung: [labs/lab4.md](../../labs/lab4.md). Evidenz: [notebooks/lab4_features.ipynb](../../notebooks/lab4_features.ipynb).
Report: [reports/lab4.md](../../reports/lab4.md).

Die Buchungszeit ist bei uns die **Pickup-Zeit** (QuoteCab-Fahrgäste buchen wenige Minuten vor dem Pickup).

## Feature-Tabelle (Allow-List)

Diese Tabelle ist die Allow-List: die Feature-Tabelle in der Lake enthält genau diese Features, dazu Label, Split und
Slice-Spalten. Ein Test in `tests/` prüft das.

| Feature | Built from | Known when? | Computed on which rows? | Why it should help |
|---|---|---|---|---|
| `is_rush_hour` | Pickup-Zeit (Stunde, Wochentag), Kalender `federal` aus `raw.holidays` | bei der Buchung | — (pro Zeile) | Die Stunden 15 bis 18 sind an Werktagen die langsamsten und die vollsten Stunden |
| `is_federal_holiday` | Pickup-Datum, Kalender `federal` aus `raw.holidays` (`seeds/holidays.csv`) | bei der Buchung (Feiertage stehen lange vorher fest) | — (pro Zeile) | *(noch offen)* |
| `is_school_break` | Pickup-Datum, Kalender `nyc_schools` aus `raw.holidays` | bei der Buchung (Schulkalender steht vorher fest) | — (pro Zeile) | Das Modell soll wissen, welche Tage Schulferien sind, und den Unterschied lernen können |

*(Weitere Zeilen folgen mit den nächsten Entscheidungen.)*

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
