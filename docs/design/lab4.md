# Lab 4 – Plan: Features, die es zur Buchungszeit gibt

Anleitung: [labs/lab4.md](../../labs/lab4.md). Evidenz: [notebooks/lab4_features.ipynb](../../notebooks/lab4_features.ipynb).
Report: [reports/lab4.md](../../reports/lab4.md).

Die Buchungszeit ist bei uns die **Pickup-Zeit** (QuoteCab-Fahrgäste buchen wenige Minuten vor dem Pickup).

## Feature-Tabelle (Allow-List)

Diese Tabelle ist die Allow-List: die Feature-Tabelle in der Lake enthält genau diese Features, dazu Label, Split und
Slice-Spalten. Ein Test in `tests/` prüft das.

| Feature | Built from | Known when? | Computed on which rows? | Why it should help |
|---|---|---|---|---|
| `is_rush_hour` | Pickup-Zeit (Stunde, Wochentag), Feiertage aus `raw.holidays` | bei der Buchung | — (pro Zeile) | Die Stunden 15 bis 18 sind an Werktagen die langsamsten und die vollsten Stunden |

*(Weitere Zeilen folgen mit den nächsten Entscheidungen.)*

## Entscheidungen

### 1. Rush hour

- **Entscheidung:** Rush hour sind die Pickup-Stunden **15, 16, 17 und 18** (Pickup von 15:00 bis 18:59 Uhr, Ortszeit),
  **nur Montag bis Freitag**. An Feiertagen gibt es keine Rush hour (Feiertage werden wie das Wochenende behandelt;
  welche Feiertags-Kalender: Entscheidung 2).
- **Begründung:** Weil 15 bis 18 Uhr die langsamsten und gleichzeitig die vollsten Stunden sind.
- **Evidenz:** [reports/figures/lab4_speed_by_hour.png](../../reports/figures/lab4_speed_by_hour.png) und Tabelle R2 im
  Notebook (train, 3,657,774 Fahrten). Mo–Fr, Median-Geschwindigkeit und Fahrten je Stunde:

  | Stunde | 11 | 12 | 13 | 14 | **15** | **16** | **17** | **18** |
  |---|---|---|---|---|---|---|---|---|
  | Median (mph) | 7.49 | 7.64 | 7.76 | 7.70 | **7.50** | **7.39** | **7.26** | **7.48** |
  | Fahrten | 112,133 | 118,866 | 122,264 | 134,762 | **145,675** | **150,013** | **173,597** | **183,572** |
