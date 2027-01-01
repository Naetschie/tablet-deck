# KI einrichten

Unter **⚙ Einstellungen** lässt sich ein API-Schlüssel hinterlegen, für **Anthropic (Claude)** oder
**OpenAI**. Er bleibt auf dem PC (`secrets/`), wird nie angezeigt und kostet je Nutzung etwas Guthaben
beim Anbieter.

## Schlüssel eintragen

1. Im Editor oben rechts **⚙ Einstellungen** öffnen und Anbieter wählen, bei OpenAI auch das Modell.
2. Einen eigenen API-Schlüssel eintragen. Bei Anthropic gibt es ihn unter console.anthropic.com → API Keys.
3. **Prüfen** testet ihn kostenlos, **Entfernen** löscht ihn.

Er liegt nur in `secrets/anthropic.key` bzw. `secrets/openai.key`: nicht im Git, nicht im Zip, nie im Log.

## Was die KI macht

- **Mit KI suchen** (bei „Standardtasten aus dem Netz“): Die KI sucht Steuerungs-Seiten im Netz. Jede
  gemeldete Taste prüft der Hub danach selbst auf der Seite nach, nur Bestätigtes kommt in die Vorlage.
- **Mit KI erstellen:** Die KI entwirft für Spiele ohne Vorlage die Seiten und Bereiche. Den änderbaren Teil
  der Anweisung kannst du anpassen, die festen Regeln siehst du unter **Prompt ansehen und anpassen**.
  Tasten erfindet die KI nie: Sie kommen aus deiner Belegung, sonst trägst du sie ein.
- **Hinweise zu Quests** in drei Stufen, siehe [Quests](../games/quests.md).
- **Fundorte von Material**, siehe [Rezepte](../games/recipes.md).

Ohne Schlüssel funktioniert alles andere genauso.
