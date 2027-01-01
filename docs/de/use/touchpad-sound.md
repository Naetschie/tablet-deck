# Touchpad, Ton und Helligkeit

![Touchpad](../../bilder/tablet-touchpad.png)

- **Fläche:** 1 Finger bewegt, Tipp = Klick; 2 Finger Tipp = Rechtsklick, ziehen = scrollen;
  3 Finger = Mittelklick; Doppeltipp halten = ziehen. Die Hinweise dazu verschwinden nach der ersten Berührung.
- **Textfeld:** tippt Text am PC ein; darunter häufige Kürzel und Pfeiltasten.

## Ton-Feld

![Ton-Feld über dem Panel](../../bilder/tablet-ton.png)

Der **Lautsprecher** unten in der Leiste klappt das Ton-Feld über der aktuellen Ansicht auf (Panel, Karte, Web …).
Noch einmal tippen oder daneben tippen schließt es; dieser Tipp löst nichts aus, gehaltene Tasten bleiben gehalten.
Sonst schließt es sich 6 Sekunden nach der letzten Berührung selbst; bei offener Geräteliste bleibt es stehen.
In der Vollbild-Karte und über anderen Apps (spacedesk) gibt es den Knopf nicht.

- **Lautstärke** des PCs und **Mixer** je Programm, jeweils mit Stumm-Knopf. Ist der PC stumm, ist der Lautsprecher
  in der Leiste rot durchgestrichen.
- **Ausgabe:** Wiedergabegerät wählen.
- **Wiedergabe:** Leiser / Zurück / Abspielen oder Pause / Weiter / Lauter.

Apps mit mehreren Audio-Sitzungen erscheinen im Mixer einmal, Systemklänge als „Systemklänge“. Wer lieber eine Kachel möchte, trägt sie in
[`launcher.json`](../reference/files.md) ein:

```json
{"id": "sound", "title": "Ton", "type": "web", "path": "/ton/"}
```

## Helligkeit

Der **Halbkreis** unten in der Leiste klappt einen Regler für die Helligkeit des Tablets auf, auch ohne Verbindung zum PC.
Er schließt sich 3 Sekunden nach der letzten Berührung selbst, sonst wie das Ton-Feld. Ganz links bleibt der Bildschirm
schwach an. Eine automatische Helligkeit schaltet der Regler aus. Im Begleit-Modus gilt er nur, solange Tablet Deck
vorn ist; die Einstellungen des Geräts (auch die automatische Helligkeit) bleiben unverändert.
