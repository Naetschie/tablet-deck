# Handy neben dem HOTAS

<img src="../../bilder/panel-handy.png" alt="Cockpit Live am Handy" width="280">

Cockpit Live hat im Hochformat eine eigene, feste Seite („Cockpit“): Jede Taste bleibt
immer an derselben Stelle, damit man sie neben dem HOTAS ohne Hinschauen trifft. Kein Seitenwechsel, kein Auftrag und
kein Fehlerspeicher (das zeigt das Tablet), oben nur Schild, Rumpf und Quantum; Einblendungen bleiben. Drauf sind nur
Cockpit-Funktionen, die am HOTAS (hier X-56) fehlen oder ungünstig liegen: Schildverteilung, Energie (+/− je System,
gleich verteilen), Abwehr (Köder-Panik, Köder-Salve, Störsender), Entkoppeln, G-Schutz, ESP, Scan-Modus, Gimbal, Gimbal-Ziel,
Vorhalt, Quantum-Modus, Landeerlaubnis, Flight Ready, Autolandung, Andocken, Lichter, Nachtsicht, Türen,
Verriegelung. Fahrwerk, VTOL, Ping und Master-Mode bleiben am HOTAS. Ausgewählt nach der eigenen `actionmaps.xml`
(Joystick-Belegungen `js1_`/`js2_`); wer ein anderes HOTAS hat, ändert `PAGES.handy` in `web/sc/sc.js`.
Einrichten: `devices.json` → `"panel": "star-citizen/std--live"` für das Handy (siehe [Mehrere Geräte](../setup/more-devices.md)); die Ansicht
wählt die Handy-Seite selbst, sobald sie höher als breit ist. Zu Fuß wechselt sie auf eine zweite feste Seite
(`PAGES.handyfuss`): Gesten, Helm & Visier, Wege, Notfall, oben Gesundheit, Sauerstoff und Durst.
