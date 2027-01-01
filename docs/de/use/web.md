# Webseiten am Tablet

![Web-Kachel mit Lesezeichen, gesendeten Seiten und Verlauf (Beispiele)](../../bilder/tablet-web.png)

Die Startseite zeigt Lesezeichen, vom PC gesendete Seiten und den Verlauf. Ein Tipp auf ☆ macht einen Eintrag zum
Lesezeichen, **Alles löschen** leert den Verlauf nach 1 Sekunde Halten. Oben lässt sich eine Adresse eingeben.

## Webseiten ans Tablet schicken

- Taskleisten-Symbol → „URL aus Zwischenablage ans Tablet“
- Kommandozeile: `python -m bridge.send https://…`
- Browser-Erweiterung (Chrome, Edge, Firefox): Rechtsklick → „Seite/Link/Bild ans Tablet senden“ oder das
  Symbol in der Leiste. Einrichten:
  1. Chrome/Edge: `chrome://extensions` bzw. `edge://extensions` → Entwicklermodus an → „Entpackte
     Erweiterung laden“ → Ordner `extension`. Firefox: `about:debugging` → „Temporäres Add-on laden“ →
     `extension\manifest.json` (bleibt nur bis zum Neustart von Firefox).
  2. Taskleisten-Symbol → „Schlüssel für Browser-Erweiterung kopieren“, in den Optionen der Erweiterung
     einfügen. Der Schlüssel (`send.key`) erlaubt nur das Senden von Webseiten, keine Tasten oder Maus.

Das Tablet wechselt dann in die Kachel „Web“. Dort lässt sich auch direkt eine Adresse eintippen.
