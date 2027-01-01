# Phone next to the HOTAS

<img src="../../bilder/en/panel-handy.png" alt="Cockpit Live on a phone" width="280">

In portrait, Cockpit Live has its own fixed page ("Cockpit"): every button always stays in
the same place, so you can hit it next to the HOTAS without looking. No page switching, no contract and no fault log
(the tablet shows that), only shield, hull and quantum at the top; overlays stay. It only holds cockpit functions that
are missing on the HOTAS (here an X-56) or badly placed: shield distribution, power (+/- per system, balance),
defense (decoy panic, decoy burst, noise), decouple, G-safe, ESP, scan mode, gimbal, gimbal target, pip, quantum mode,
landing request, Flight Ready, autoland, dock, lights, night vision, doors, door locks. Landing gear, VTOL, ping and
master mode stay on the HOTAS. Chosen from your own `actionmaps.xml` (joystick bindings `js1_`/`js2_`); if you have a
different HOTAS, change `PAGES.handy` in `web/sc/sc.js`. Set up: `devices.json` → `"panel": "star-citizen/std--live"`
for the phone (see [Several devices](../setup/more-devices.md)); the view picks the phone page by itself as soon as it is taller
than wide. On foot it switches to a second fixed page (`PAGES.handyfuss`): emotes, helmet & visor, navigation,
emergency, with health, oxygen and thirst at the top.
