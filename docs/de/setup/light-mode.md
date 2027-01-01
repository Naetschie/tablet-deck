# Light-Modus für schwache Tablets

Für Tablets mit schwacher Grafik oder wenig Speicher (z. B. 2 GB RAM und Mali-Grafik). Erkennbar daran, dass die
Karten-Kachel bei aufwendigen Karten hängt oder Android „App reagiert nicht“ meldet; die App zeigt dann selbst den
Hinweis „Die Karte bremst dieses Gerät“ mit einem Knopf zum Einschalten. Standard ist aus.

Was er ändert (nur auf diesem Gerät):
- Kartenseiten sehen die Pixeldichte 1: Eine 3D-Karte zeichnet bei Dichte 1,5 nur noch etwa 44 % der Pixel.
- Als schwer markierte Karten (z. B. die Ark Starmap) wählt die Kachel nicht von selbst; auswählen geht weiter.
- Solange die Karte offen ist, werden verdeckte Seiten (Panel, Touchpad) freigegeben, beim Verlassen die Karte
  selbst. Dafür laden sie beim nächsten Öffnen neu.
- Die Hub-Seiten verzichten auf Schatten und Übergänge.

Einschalten:
- beim Einrichten: `.\install.ps1 -Light` (bzw. zusammen mit `-Companion`), für das angesteckte Gerät;
- später: Editor → **⚙ Einstellungen** → Geräte → Haken „Light“ (wirkt sofort);
- von Hand: `devices.json` → `"light": true` beim Gerät, oder in `config.json`
  `"tablet_lights": { "<Seriennummer>": true }` (`devices.json` geht vor).
