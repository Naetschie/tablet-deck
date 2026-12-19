# Zusätzliche Erlaubnis zur GPL (Abschnitt 7) – Star Citizen SDK

Tablet Deck steht unter der GNU General Public License v3.0 (`LICENSE`). Als Urheber von Tablet Deck erteile ich
folgende zusätzliche Erlaubnis nach Abschnitt 7 der GPL:

Tablet Deck darf zusammen mit den Dateien aus dem Star Citizen SDK in `bridge/sctelemetry/proto/` und dem daraus
erzeugten Code (`bridge/sctelemetry/api_pb2.py`, `bridge/sctelemetry/types_pb2.py`) kombiniert, verbreitet und
ausgeführt werden, ohne dass die GPL auf diese Dateien ausgedehnt wird. Für sie gelten ausschließlich die
Star Citizen Developer Terms and Licence (`bridge/sctelemetry/proto/LICENSE`).

Wer Tablet Deck verändert, darf diese Erlaubnis für seine Fassung beibehalten oder streichen (GPL Abschnitt 7).

## In der Praxis
- Der übrige Code von Tablet Deck steht unter der GPL-3.0.
- Die Telemetrie-Anbindung an Star Citizen (`bridge/sctelemetry/`) nutzt Dateien von RSI. Für deren Nutzung gelten
  die Bedingungen von RSI: nur kostenlos, nicht kommerziell und nur für Star Citizen. Die Rechte daran erhält jeder
  Empfänger direkt von RSI. Wer Tablet Deck kommerziell oder außerhalb dieser Bedingungen weitergeben will, muss
  `bridge/sctelemetry/` entfernen oder sich mit RSI einigen.
- Tablet Deck nutzt die Telemetrie-Dateien nur für Star Citizen (Panel Cockpit Live); andere Spiele verwenden sie nicht.
- Tablet Deck ist ein unabhängiges Projekt und wird weder von Cloud Imperium Games noch von RSI unterstützt.
