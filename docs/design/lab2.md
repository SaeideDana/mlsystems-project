
```mermaid
flowchart LR
  B1["Business: Verliert QuoteCab wichtige Fahrten durch das Löschen von NULL-Werten?"] --> Q1["Data: Welche Spalten sind gemeinsam NULL und bei welchen Vendors und Zahlungsarten?"]
  Q1 --> E1["Evidence: NULL-Häufigkeiten nach Service Type, VendorID und Payment Type"]
  E1 --> D1["Decision: Welche Zeilen behalten, markieren oder ausschließen?"]
```