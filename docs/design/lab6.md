# Lab 6 – Plan: QuoteCab geht live

Anleitung: [labs/lab6.md](../../labs/lab6.md). Report: [reports/lab6.md](../../reports/lab6.md).
Empfehlung aus Lab 5: [docs/design/lab5.md](lab5.md), Step 5.

## Step 1 — Der test-Split, einmal

### Erwartung (geschrieben in Lab 6, vor dem Öffnen des test-Splits, 2026-11-27)

In Lab 5 haben wir die Erwartung nur für H2 geschrieben (test-MAE höher als 4.7782 min, `docs/design/lab5.md`).
Empfohlen ist aber H0m. Darum hier, **bevor** der test-Split geöffnet wird, die Erwartung für alle drei Modelle:

| Modell | Run | validation-MAE (min) | Erwartung test-MAE | Begründung |
|---|---|---:|---|---|
| H0m (unsere Empfehlung) | 17 | 4.67 (optimistisch: nach dem Blick auf validation gewählt) | **höher** | Im test-Zeitraum (15.–28. Februar) gibt es Feiertage und Schnee, in validation nicht. H0m war auf validation nicht das beste Modell, vielleicht ist es auf test auch nicht sehr gut. |
| Random Forest A (ungetunt) | 11 | 4.61 | **höher** | Feiertage und Schnee im test-Zeitraum. |
| Regel (Median je Zonenpaar) | 2 | 5.48 | **höher** | Die Regel wurde nie auf validation eingestellt: Wenn sich auch die Regel ändert, liegt die Änderung am Zeitraum selbst, nicht am Modell. |

- **Welches Modell ändert sich mehr?** H0m, weil es auf validation insgesamt nie besser war.

### Entscheidungen

- **Modelle:** H0m (Run 17) ist das Modell für das Deployment (Empfehlung aus Lab 5). Zum Vergleich der ungetunte
  Random Forest A als **Run 11**: dieselben festen Einstellungen und dieselbe validation-MAE (4.61) wie Run 3/4 aus
  Lab 4, und der einzige Run von A mit gespeicherter Modelldatei (das Lab verlangt das Modell aus dem Run-Datensatz,
  keinen neuen Fit). Die Regel ist **Run 2** (Lab 3, Regel > 120 min).
- **Mediane der Regel:** Run 2 hat seine Mediane nicht gespeichert, nur den Snapshot, den er gelesen hat (6). Die
  Mediane werden darum aus genau diesem Snapshot neu berechnet (`AT (VERSION => 6)`, train-Split, wie
  `sql/30_run_rule_predictions.sql`) und mit dem test-Run in der Lake gespeichert. Vorher prüft das Skript, dass diese
  Mediane auf validation dieselbe MAE geben wie Run 2. (Abweichung vom Lab-Text: siehe `docs/architecture.md`.)
- **Dieselben Fahrten:** Alle drei Modelle werden auf den test-Fahrten derselben Feature-Tabelle ausgewertet; das
  Skript prüft Anzahl, Summe der Dauer und Summe der Distanz.
- **Nur einmal:** Das Skript bricht ab, wenn einer der drei Runs schon eine test-Auswertung hat. Danach ändern wir kein
  Modell, kein Feature und keinen Schwellenwert mehr (sonst ist die test-Zahl verbraucht).
