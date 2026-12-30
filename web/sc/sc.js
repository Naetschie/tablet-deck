"use strict";
/* SC-Live-Ansicht: feste Reiter (die Telemetrie wählt, die Reihenfolge bleibt), Auftrag und Warnleiste oben,
   links die feste Spalte (column.js), rechts Messleiste und Schalttafel. Tasten: Aktionen aus
   panels/star-citizen/live.json; der Hub setzt die Belegung des Spielers ein (bindings.apply_sc). */
(function () {
  var U = SCUI, F = U.fmt, el = U.el;
  var $ = function (id) { return document.getElementById(id); };

  // Feste Reiter. id = Kontext aus live.js; "quantum" ist die Ansicht des Reiters Flug beim Quantumsprung,
  // "mining" und "salvage" sind die des Reiters Industrie, "geschuetz" ist die des Reiters Kampf am Geschützplatz.
  var TABS = [
    { id: "kampf", label: T("Kampf") },
    { id: "flug", label: T("Flug") },
    { id: "landung", label: T("Start & Landung") },
    { id: "industrie", label: T("Industrie") },
    { id: "fuss", label: T("Zu Fuß") },
    { id: "karte", label: T("Karte") }   // nur von Hand; Inhalt in map.js
  ];
  var TABNAME = {}; TABS.forEach(function (t) { TABNAME[t.id] = t.label; });
  function tabOf(ctx) { return ctx === "quantum" ? "flug" : ctx === "mining" || ctx === "salvage" ? "industrie" : ctx === "geschuetz" ? "kampf" : ctx; }

  var GEAR = { retracted: T("eingefahren"), deployed: T("ausgefahren"), deploying: T("fährt aus"), retracting: T("fährt ein") };
  function onOff(k, on, off) {
    return function (v) { return v[k] == null ? null : v[k] ? ["on", on || T("an")] : ["", off || T("aus")]; };
  }
  // Tastenbereich: beschriftete Gruppen wie auf einer Schalttafel (Aktionen in panels/star-citizen/live.json).
  // Gruppe: g = Titel, at = [Spalte, Breite, Zeile, Höhe] im 12x3-Raster, cols/rows = Raster innen, items.
  // Taste: n, a (Aktion), st(v) -> [Klasse, Zustandstext], big(v) = Wert, c/r = Spalten/Zeilen, hold = Notfall (halten).
  var MODE = { mode: true, c: 2 };
  // Entriegelte Gimbals folgen dem Blick (Headtracking, Tobii, TrackIR) oder dem Zeiger; den Stand meldet das Spiel nicht
  var AIM = { n: T("Gimbal-Ziel"), a: "v_weapon_gimbals_unlocked_cycle_source" };
  function GEARST(v) {
    var g = v["flight.gear"]; if (!g) return null;
    return [g === "deploying" || g === "retracting" ? "busy" : g === "deployed" ? "on" : "", GEAR[g]];
  }
  function VTOLST(v) { return v["flight.vtol"] == null ? null : v["flight.vtol"] === "deployed" ? ["on", T("an")] : ["", T("aus")]; }
  function DECOUPLED(v) { return v["ifcs.coupled"] == null ? null : v["ifcs.coupled"] ? ["", T("aus")] : ["on", T("an")]; }
  var DOORS = { g: T("Türen"), cols: 1, rows: 2, items: [
    { n: T("Türen"), a: "v_toggle_all_doors", st: onOff("ship.doors_open", T("offen"), T("zu")) },
    { n: T("Verriegelung"), a: "v_toggle_all_doorlocks", st: onOff("ship.doors_locked", T("verriegelt"), T("offen")) } ] };
  function sos(at) { return { g: T("Notfall"), at: at, cols: 2, rows: 2, items: [
    { n: T("Notausstieg"), a: "v_emergency_exit", hold: true }, { n: T("Schleuder­sitz"), a: "v_eject", hold: true },
    { n: T("Selbstzerstörung"), a: "v_self_destruct", hold: true, c: 2 } ] }; }
  var HELMET = { n: T("Helm"), a: "toggleEquipHelmet", st: function (v) {
    return v["env.air"] == null ? null : v["env.air"] ? ["", T("nicht nötig")] : ["hot", T("aufsetzen!")]; } };
  // Industrie: die v_set-Aktionen schalten nur ein, zurück geht es mit v_set_flight_mode. Energie, Scannen und Laderaum liegen in allen drei Ansichten an derselben Stelle
  function opMode(op, name, act) { return { n: name, a: act, c: 2, st: function (v) {
    return v["me.op"] == null ? null : v["me.op"] === op ? ["on", T("an")] : ["", T("aus")]; } }; }
  var MINING = opMode("mining", T("Mining-Modus"), "v_set_mining_mode"), SALVAGE = opMode("salvage", T("Salvage-Modus"), "v_set_salvage_mode");
  var ENERGY = { g: T("Energieverteilung"), at: [1, 7, 1, 2], kind: "energy" };
  var SCAN = { g: T("Scannen"), at: [1, 7, 3, 1], cols: 3, rows: 2, items: [
    { n: "Ping", a: "v_invoke_ping" }, { n: T("Fokus eng"), a: "v_inc_scan_focus_level" }, { n: T("Kontakt zurück"), a: "v_ui_prev_contact" },
    { n: T("Scan-Modus"), a: "v_toggle_scan_mode", st: function (v) { return v["me.op"] == null ? null : v["me.op"] === "scanning" ? ["on", T("an")] : ["", T("aus")]; } },
    { n: T("Fokus weit"), a: "v_dec_scan_focus_level" }, { n: T("Kontakt vor"), a: "v_ui_next_contact" } ] };
  var CARGO = [{ n: T("Türen"), a: "v_toggle_all_doors", st: onOff("ship.doors_open", T("offen"), T("zu")) },
    { n: T("Verriegelung"), a: "v_toggle_all_doorlocks", st: onOff("ship.doors_locked", T("verriegelt"), T("offen")) }];
  function at(g, pos) { var o = {}, k; for (k in g) o[k] = g[k]; o.at = pos; return o; }

  var PAGES = {
    karte: [],
    kampf: [
      { g: T("Energieverteilung"), at: [1, 7, 1, 2], kind: "energy" },
      { g: T("Schildverteilung"), at: [8, 5, 1, 2], kind: "square" },
      { g: T("Abwehr & Systeme"), at: [1, 7, 3, 1], cols: 4, rows: 2, items: [
        { n: T("Köder · Panik"), a: "v_weapon_countermeasure_decoy_launch_panic", c: 2, big: function (v) { return F.num(v["cm.decoy"]); },
          st: function (v) { return v["cm.decoy"] != null && v["cm.decoy"] < 10 ? ["hot", T("fast leer")] : null; } },
        { n: T("Störsender"), a: "v_weapon_countermeasure_noise_launch", c: 2, big: function (v) { return F.num(v["cm.noise"]); } },
        { n: T("Köder · Salve"), a: "v_weapon_countermeasure_decoy_launch" },
        { n: T("G-Schutz"), a: "v_ifcs_toggle_gforce_safety", st: onOff("ifcs.gsafe") },
        { n: T("Entkoppeln"), a: "v_ifcs_vector_decoupling_toggle", st: DECOUPLED },
        { n: T("Nachtsicht"), a: "v_light_amplification_toggle", st: onOff("flight.nightvision") } ] },
      { g: T("Modus & Zielen"), at: [8, 5, 3, 1], cols: 4, rows: 2, items: [
        MODE, { n: "Ping", a: "v_invoke_ping" }, { n: T("Scan-Modus"), a: "v_toggle_scan_mode" },
        { n: T("Vorhalt"), a: "v_weapon_pip_toggle_lead_lag", st: function (v) {
          return v["wpn.lag_pips"] == null ? null : ["", v["wpn.lag_pips"] ? "Lag" : "Lead"]; } },
        { n: "Gimbal", a: "v_weapon_gimbals_state_toggle", st: onOff("wpn.gimbals_locked", T("fest"), T("frei")) }, AIM,
        { n: T("Blick mittig"), a: "headtrack_recenter_device" } ] }
    ],
    // Geschützplatz: Drehwinkel und Ziel meldet das Spiel nicht
    geschuetz: [
      { g: T("Waffen"), at: [1, 7, 1, 2], kind: "guns" },
      { g: T("Schilde"), at: [1, 7, 3, 1], kind: "faces" },
      { g: T("Geschütz"), at: [8, 5, 1, 2], cols: 2, rows: 4, items: [
        { n: T("Voriges Geschütz"), a: "turret_remote_cycle_prev" }, { n: T("Nächstes Geschütz"), a: "turret_remote_cycle_next" },
        { n: T("Platz wechseln"), a: "turret_change_position" }, { n: T("Zentrieren"), a: "turret_recenter" },
        { n: T("Kreisel"), a: "turret_gyromode" }, { n: T("Mausmodus"), a: "turret_mouse_mode_cycle" },
        { n: T("Nachtsicht"), a: "v_light_amplification_toggle", c: 2, st: onOff("turret.nightvision") } ] },
      // Aussteigen verlangt im Spiel gehaltenes Y, das Profil nennt keine Dauer: press_ms in live.json
      { g: T("Verlassen"), at: [8, 5, 3, 1], cols: 1, rows: 1, items: [
        { n: T("Geschütz verlassen"), a: "turret_remote_exit", hold: true } ] }
    ],
    flug: [   // Energie an derselben Stelle wie bei Kampf
      { g: T("Energieverteilung"), at: [1, 7, 1, 2], kind: "energy" },
      { g: T("Schalter"), at: [8, 5, 1, 2], cols: 2, rows: 4, items: [
        { n: T("Lichter"), a: "v_lights", st: onOff("ship.lights") },
        { n: T("Nachtsicht"), a: "v_light_amplification_toggle", st: onOff("flight.nightvision") },
        { n: T("Fahrwerk"), a: "v_toggle_landing_system", st: GEARST }, { n: "VTOL", a: "v_vtol_toggle", st: VTOLST },
        { n: T("Entkoppeln"), a: "v_ifcs_vector_decoupling_toggle", st: DECOUPLED },
        { n: T("G-Schutz"), a: "v_ifcs_toggle_gforce_safety", st: onOff("ifcs.gsafe") },
        { n: T("Quantum-Modus"), a: "v_toggle_quantum_mode", c: 2, st: function (v) {
          return v["me.op"] == null ? null : v["me.op"] === "quantum_navigation" ? ["on", T("an")] : ["", T("aus")]; } } ] },
      { g: T("Treibstoff"), at: [1, 7, 3, 1], kind: "fuel" },
      { g: T("Flug"), at: [8, 5, 3, 1], cols: 2, rows: 2, items: [
        MODE, { n: T("Sternkarte"), a: "v_starmap" }, { n: T("Lande­erlaubnis"), a: "v_atc_request" } ] }
    ],
    landung: [
      { g: T("Startbereit"), at: [1, 5, 1, 2], kind: "check" },
      { g: T("Landung"), at: [6, 7, 1, 1], cols: 4, rows: 2, items: [
        { n: T("Fahrwerk"), a: "v_toggle_landing_system", c: 2, r: 2, st: GEARST },
        { n: T("Lande­erlaubnis"), a: "v_atc_request" }, { n: T("Autolandung"), a: "v_autoland" },
        { n: "VTOL", a: "v_vtol_toggle", st: VTOLST }, { n: T("Ladebereich anfragen"), a: "v_atc_loading_area_request" } ] },
      { g: T("Andocken & Service"), at: [6, 7, 2, 1], cols: 4, rows: 1, items: [
        { n: T("Andocken"), a: "v_toggle_docking_request" }, { n: T("Andock­ansicht"), a: "v_dock_toggle_view" },
        { n: T("Andock­klammern"), a: "v_toggle_all_portlocks" }, { n: T("Betanken"), a: "v_toggle_refuel_mode" } ] },
      { g: T("Licht & Sicht"), at: [1, 5, 3, 1], cols: 2, rows: 2, items: [
        { n: T("Lichter"), a: "v_lights", st: onOff("ship.lights") },
        { n: T("Nachtsicht"), a: "v_light_amplification_toggle", st: onOff("flight.nightvision") },
        { n: T("Kabine"), a: "v_toggle_cabin_lights" }, { n: T("Positions­lichter"), a: "v_toggle_running_lights" } ] },
      at(DOORS, [6, 3, 3, 1]),
      sos([9, 4, 3, 1])
    ],
    quantum: [
      { g: T("Quantumsprung"), at: [1, 7, 1, 2], kind: "qt" },
      { g: T("Treibstoff"), at: [8, 5, 1, 1], kind: "fuel" },
      { g: T("Flug"), at: [8, 5, 2, 1], cols: 2, rows: 2, items: [
        MODE, { n: T("Lichter"), a: "v_lights", st: onOff("ship.lights") },
        { n: T("Nachtsicht"), a: "v_light_amplification_toggle", st: onOff("flight.nightvision") } ] },
      { g: T("Ankunft vorbereiten"), at: [1, 7, 3, 1], cols: 4, rows: 2, items: [
        { n: T("Lande­erlaubnis"), a: "v_atc_request" }, { n: T("Andocken"), a: "v_toggle_docking_request" },
        { n: T("Fahrwerk"), a: "v_toggle_landing_system", st: function (v) {
          var s = GEARST(v); return s && [s[0], { retracted: T("oben"), deployed: T("unten") }[v["flight.gear"]] || s[1]]; } },
        { n: T("Türen"), a: "v_toggle_all_doors", st: onOff("ship.doors_open", T("offen"), T("zu")) },
        { n: T("Autolandung"), a: "v_autoland" }, { n: T("Ladebereich anfragen"), a: "v_atc_loading_area_request" },
        { n: "VTOL", a: "v_vtol_toggle", st: VTOLST },
        { n: T("Verriegelung"), a: "v_toggle_all_doorlocks", st: onOff("ship.doors_locked", T("verriegelt"), T("offen")) } ] },
      { g: T("Planung"), at: [8, 5, 3, 1], cols: 1, rows: 2, items: [
        { n: T("Sternkarte · Route"), a: "v_starmap" }, { n: "mobiGlas", a: "mobiglas" } ] }
    ],
    industrie: [
      ENERGY,
      { g: T("Modus wählen"), at: [8, 5, 1, 2], cols: 2, rows: 3, items: [ MINING, SALVAGE,
        { n: T("Betanken"), a: "v_toggle_refuel_mode" }, { n: T("Andock­klammern"), a: "v_toggle_all_portlocks" } ] },
      SCAN,
      { g: T("Laderaum"), at: [8, 5, 3, 1], cols: 2, rows: 1, items: CARGO }
    ],
    mining: [
      ENERGY,
      { g: "Mining", at: [8, 5, 1, 2], cols: 6, rows: 4, items: [ { n: T("Zurück zum Flug"), a: "v_set_flight_mode", c: 6 },
        { n: T("Fraktur / Extraktion"), a: "v_toggle_mining_laser_type", c: 6 },
        { n: T("Modul 1"), a: "v_mining_use_consumable1", c: 2 }, { n: T("Modul 2"), a: "v_mining_use_consumable2", c: 2 },
        { n: T("Modul 3"), a: "v_mining_use_consumable3", c: 2 }, { n: T("Dauer-Modul"), a: "v_mining_use_permanent_modifier", c: 6 } ] },
      SCAN,
      { g: T("Laderaum"), at: [8, 5, 3, 1], cols: 2, rows: 2, items: [
        { n: T("Ladung abwerfen"), a: "v_jettison_volatile_cargo", hold: true, c: 2 }].concat(CARGO) }
    ],
    salvage: [
      ENERGY,
      { g: "Salvage", at: [8, 5, 1, 2], cols: 2, rows: 4, items: [ { n: T("Zurück zum Flug"), a: "v_set_flight_mode", c: 2 },
        { n: "Gimbal", a: "v_salvage_toggle_gimbal_mode" }, { n: T("Gimbal zurück"), a: "v_salvage_reset_gimbal" },
        { n: T("Abstand-Achse"), a: "v_salvage_toggle_beam_spacing_axis" }, { n: T("Modifikator"), a: "v_salvage_cycle_modifiers_focused" },
        { n: "Ping", a: "v_invoke_ping" }, { n: T("Scan-Modus"), a: "v_toggle_scan_mode" } ] },
      { g: T("Köpfe an/aus"), at: [1, 7, 3, 1], cols: 2, rows: 2, items: [
        { n: T("Links"), a: "v_salvage_toggle_fire_left" }, { n: T("Rechts"), a: "v_salvage_toggle_fire_right" },
        { n: T("Fraktur"), a: "v_salvage_toggle_fire_fracture" }, { n: T("Zerlegen"), a: "v_salvage_toggle_fire_disintegrate" } ] },
      { g: T("Fokus"), at: [8, 5, 3, 1], cols: 6, rows: 2, items: [
        { n: T("Links"), a: "v_salvage_focus_left", c: 2 }, { n: T("Rechts"), a: "v_salvage_focus_right", c: 2 },
        { n: T("Fraktur"), a: "v_salvage_focus_fracture", c: 2 }, { n: T("Alle"), a: "v_salvage_focus_all_heads", c: 3 },
        { n: T("Zerlegen"), a: "v_salvage_focus_disintegrate", c: 3 } ] }
    ],
    fuss: [
      { g: T("Körper & Umgebung"), at: [1, 7, 1, 2], kind: "body" },
      { g: T("Helm & Visier"), at: [8, 5, 1, 1], cols: 2, rows: 2, items: [
        HELMET, { n: T("Lampe"), a: "toggle_flashlight" }, { n: T("Visier wischen"), a: "visor_wipe", c: 2 } ] },
      { g: T("Wege"), at: [8, 5, 2, 1], cols: 2, rows: 2, items: [   // „Schiff rufen“ steht in der Ich-Spalte
        { n: T("Sternkarte"), a: "v_starmap", c: 2 },
        { n: "mobiGlas", a: "mobiglas" }, { n: T("Inventar"), a: "pc_pit_inventory" } ] },
      { g: T("Sprache in der Nähe"), at: [1, 7, 3, 1], cols: 1, rows: 1, items: [   // Gesten liegen am Handy
        { n: "VoIP", a: "foip_pushtotalk_proximity", latch: true } ] },
      { g: T("Notfall"), at: [8, 5, 3, 1], cols: 1, rows: 2, items: [
        { n: T("Wiederbelebung anfordern"), a: "downedRevivalRequest" }, { n: "Respawn", a: "force_respawn", hold: true } ] }
    ]
  };

  // Handy am Throttle (Hochformat): im Schiff eine feste Seite (zu Fuß PAGES.handyfuss), jede Taste bleibt an ihrem Platz (blind greifbar).
  // Nur Cockpit-Funktionen, die am X-56 fehlen oder ungünstig liegen (Auswahl des Nutzers nach seiner
  // actionmaps.xml, docs/star-citizen.md); Fahrwerk, VTOL, Ping und Master-Mode bleiben am HOTAS.
  // Raster 4 Spalten; at = [Spalte, Breite, Zeile, Höhe].
  PAGES.handy = [
    { g: T("Schildverteilung"), at: [1, 4, 1, 1], kind: "shields" },
    { g: T("Energie"), at: [1, 4, 2, 1], cols: 4, rows: 2, items: [
      { n: T("Waffen +"), a: "v_engineering_assignment_weapons_increase" },
      { n: T("Antrieb +"), a: "v_engineering_assignment_engine_increase" },
      { n: T("Schilde +"), a: "v_engineering_assignment_shields_increase" },
      { n: T("Gleich verteilen"), a: "v_engineering_assignment_reset", r: 2 },
      { n: T("Waffen −"), a: "v_engineering_assignment_weapons_decrease" },
      { n: T("Antrieb −"), a: "v_engineering_assignment_engine_decrease" },
      { n: T("Schilde −"), a: "v_engineering_assignment_shields_decrease" } ] },
    { g: T("Abwehr"), at: [1, 4, 3, 1], cols: 3, rows: 1, items: [
      { n: T("Köder · Panik"), a: "v_weapon_countermeasure_decoy_launch_panic", big: function (v) { return F.num(v["cm.decoy"]); },
        st: function (v) { return v["cm.decoy"] != null && v["cm.decoy"] < 10 ? ["hot", T("fast leer")] : null; } },
      { n: T("Köder · Salve"), a: "v_weapon_countermeasure_decoy_launch" },
      { n: T("Störsender"), a: "v_weapon_countermeasure_noise_launch", big: function (v) { return F.num(v["cm.noise"]); } } ] },
    { g: T("Flug & Waffen"), at: [1, 4, 4, 1], cols: 4, rows: 2, items: [
      { n: T("Entkop­peln"), a: "v_ifcs_vector_decoupling_toggle", st: DECOUPLED },
      { n: T("G-Schutz"), a: "v_ifcs_toggle_gforce_safety", st: onOff("ifcs.gsafe") },
      { n: "ESP", a: "v_ifcs_toggle_esp", st: onOff("ifcs.esp") },
      { n: T("Scan-Modus"), a: "v_toggle_scan_mode" },
      { n: "Gimbal", a: "v_weapon_gimbals_state_toggle", st: onOff("wpn.gimbals_locked", T("fest"), T("frei")) }, AIM,
      { n: T("Vorhalt"), a: "v_weapon_pip_toggle_lead_lag", st: function (v) {
        return v["wpn.lag_pips"] == null ? null : ["", v["wpn.lag_pips"] ? "Lag" : "Lead"]; } },
      { n: "Quantum", a: "v_toggle_quantum_mode", st: function (v) {
        return v["me.op"] == null ? null : v["me.op"] === "quantum_navigation" ? ["on", T("an")] : ["", T("aus")]; } } ] },
    { g: T("Landung & Schiff"), at: [1, 4, 5, 1], cols: 4, rows: 2, items: [
      { n: T("Lande­erlaubnis"), a: "v_atc_request" }, { n: "Flight Ready", a: "v_flightready", ready: true },
      { n: T("Auto­landung"), a: "v_autoland" }, { n: T("Andocken"), a: "v_toggle_docking_request" },
      { n: T("Lichter"), a: "v_lights", st: onOff("ship.lights") },
      { n: T("Nacht­sicht"), a: "v_light_amplification_toggle", st: onOff("flight.nightvision") },
      { n: T("Türen"), a: "v_toggle_all_doors", st: onOff("ship.doors_open", T("offen"), T("zu")) },
      { n: T("Verriege­lung"), a: "v_toggle_all_doorlocks", st: onOff("ship.doors_locked", T("zu"), T("offen")) } ] }
  ];
  // Handy zu Fuß: Gesten und Kleinkram, den das Tablet nicht (Gesten) oder nur abseits zeigt
  PAGES.handyfuss = [
    { g: T("Gesten"), at: [1, 4, 1, 2], cols: 2, rows: 4, items: [
      { n: T("Gruß"), a: "emote_greet" }, { n: T("Salut"), a: "emote_salute" }, { n: T("Ja"), a: "emote_agree" }, { n: T("Nein"), a: "emote_disagree" },
      { n: T("Komm her"), a: "emote_come" }, { n: T("Stopp"), a: "emote_cs_stop" }, { n: T("Zeigen"), a: "emote_point" }, { n: T("Jubeln"), a: "emote_cheer" } ] },
    { g: T("Helm & Visier"), at: [1, 4, 3, 1], cols: 3, rows: 1, items: [ HELMET,
      { n: T("Lampe"), a: "toggle_flashlight" }, { n: T("Visier wischen"), a: "visor_wipe" } ] },
    { g: T("Wege"), at: [1, 4, 4, 1], cols: 3, rows: 1, items: [
      { n: T("Sternkarte"), a: "v_starmap" }, { n: "mobiGlas", a: "mobiglas" }, { n: T("Inventar"), a: "pc_pit_inventory" } ] },
    { g: T("Notfall"), at: [1, 4, 5, 1], cols: 2, rows: 1, items: [
      { n: T("Wieder­belebung"), a: "downedRevivalRequest" }, { n: "Respawn", a: "force_respawn", hold: true } ] }
  ];
  // Hochformat = Handy-Seite (gilt fürs Gerät, nicht für ein gedrehtes Tablet im Querformat)
  function isHandy() { return innerWidth < innerHeight; }

  // Symbole direkt als Pfad (wie in /lib/icons.svg): ein <use> auf die externe Datei flackert in der
  // Tablet-WebView bei jedem Neuaufbau
  var ICONS = { plus: "M5 12h14M12 5v14", minus: "M5 12h14" };
  function icon(id) {
    var s = U.svg("svg", { "class": "ic", viewBox: "0 0 24 24", "aria-hidden": "true" });
    s.appendChild(U.svg("path", { d: ICONS[id] || "" }));
    return s;
  }
  // Tasten: Aktion -> Tasten-id im Panel live.json; unbelegte meldet der Hub in "unmapped"
  var GAME = "star-citizen", PANEL = "std--live", PKEY = GAME + "/" + PANEL;
  var ACT = {}, LABEL = {}, KEY = {}, HELD = {}, UNMAPPED = {}, layoutOk = false, loading = false, stale = false, again = 0;
  function loadLayout() {   // eine einzige Abruf-Kette, auch bei mehreren Neuverbindungen
    clearTimeout(again);
    if (loading) { stale = true; return; }   // Belegung hat sich während des Abrufs geändert: danach noch einmal
    loading = true; stale = false;
    var limit, late = new Promise(function (_, no) { limit = setTimeout(no, 8000); });   // hängender Abruf (Hub-Neustart)
    Promise.race([late, fetch("/profiles/" + PKEY + ".json", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    })]).then(function (l) {
      ACT = {}; HELD = {}; UNMAPPED = {};
      l.pages.forEach(function (p) {
        p.buttons.forEach(function (b) {
          if (!b.sc) return;
          ACT[b.sc] = b.id; LABEL[b.id] = b.label; KEY[b.id] = b.key || "";
          if (b.hold && !b.press_ms) HELD[b.id] = 1;   // Spiel wertet Halten: kurz gedrückt lassen
        });
      });
      (l.unmapped || []).forEach(function (id) { UNMAPPED[id] = 1; });
      setNoKey(l.bindings || {});
      clearTimeout(limit);
      layoutOk = true;
      loading = false;
      countPanels();
      if (stale) loadLayout();
    }).catch(function () { clearTimeout(limit); loading = false; again = setTimeout(loadLayout, 3000); });
  }
  // Schalter „Panels“ nur, wenn es für das Spiel noch andere gibt (selbst gebaute)
  var morePanels = false;
  function countPanels() {
    fetch("/api/games", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
      var g = d.games.filter(function (x) { return x.id === GAME; })[0], m = !!g && g.panels.length > 1;
      if (m === morePanels) return;
      morePanels = m;
      if (lastState) { pending = lastState; schedule(); }
    }).catch(function () {});   // nur ein Zusatz: bei der nächsten Verbindung wieder
  }
  // Tasten ohne Belegung: grau auf der Seite, Liste hinter dem Knopf oben
  var noKey = { list: [], hint: "" };
  function setNoKey(info) {
    var list = Object.keys(UNMAPPED).map(function (id) { return LABEL[id] || id; });
    var hint = !info.defaults ? T("Die Standardbelegung des Spiels fehlt. Am PC install.ps1 -StarCitizen ausführen.") :
      info.auto ? T("Der PC belegt sie von selbst, sobald Star Citizen beendet ist. Danach gelten sie ab dem nächsten Spielstart.") :
        T("Im Spiel unter Optionen > Tastenbelegung eine Taste vergeben, das Panel übernimmt sie von selbst.");
    if (JSON.stringify(list) === JSON.stringify(noKey.list) && hint === noKey.hint) return;
    noKey = { list: list, hint: hint };
    keysSig = "";
    if (lastState) { pending = lastState; schedule(); }
  }
  function keyless(action) { var id = ACT[action]; return !!id && !!UNMAPPED[id]; }
  // Antwort des Spiels auf Aktionen ohne Taste: nur Ablehnungen zeigen
  var WHY = { map_inactive: T("hier nicht möglich"), unknown_action: T("kennt das Spiel nicht"), filtered: T("gerade gesperrt"), rate_limited: T("zu schnell"), unavailable: T("Spiel nicht erreichbar"),
    nopass: T("Telemetrie im Spiel aus"), unauthenticated: T("Telemetrie abgelehnt"), deadline_exceeded: T("keine Antwort vom Spiel") };
  SCLive.onAct(function (id, status) {
    if (status !== "ok") for (var a in ACT) if (ACT[a] === id) { U.sent(LABEL[id] || a, WHY[status] || T("vom Spiel abgelehnt ({0})", status)); return; }
  });
  SCLive.panel(GAME, PANEL);
  SCLive.onOpen(loadLayout);   // bei jeder (Wieder-)Verbindung: Belegung und unbelegte Tasten frisch
  // Einrast-Taste (VoIP): Tipp drückt, nächster Tipp lässt los. Der Hub lässt selbst los, wenn die Seite wegfällt, die
  // Ansicht am Tablet wechselt, das Spiel endet oder der Hub stoppt; dann kommt onDrop. Den Zustand kennt nur die
  // Seite, das Spiel meldet ihn nicht.
  var latched = null;   // {label, id}
  function setLatch(x) {
    latched = x;
    if (B) B.voip.hidden = !x;   // sofort: das übrige Bild wartet, solange ein Finger liegt
    if (lastState) { pending = lastState; schedule(); }
  }
  function unlatch() {
    if (!latched) return;
    if (!SCLive.isDemo) SCLive.send({ t: "up", id: latched.id, panel: PKEY });
    U.sent(latched.label, T("aus"));
    setLatch(null);
  }
  function seeOnly() {                               // Grund, warum hier keine Taste geht
    return Games.locked ? T("nur ansehen") : lastState && lastState[1].pc ? T("am PC nur Anzeige") : "";
  }
  function latch(label, action) {
    if (latched) { unlatch(); return; }
    var id = ACT[action];
    if (!SCLive.isDemo) {
      if (seeOnly()) { U.sent(label, seeOnly()); return; }
      if (!layoutOk) { U.sent(label, T("Panel lädt noch")); return; }
      if (!id || UNMAPPED[id]) { U.sent(label, T("keine Taste belegt")); return; }
      // Reagiert das Spiel auf den Tastendruck statt aufs Halten, stimmt die Anzeige nicht mit dem Mikrofon überein
      if (!HELD[id]) { U.sent(label, T("im Spiel auf „Halten“ stellen")); return; }
      // Dauerhaft gedrücktes Alt/Strg/Shift würde alle anderen Tasten verändern (N -> ALT+N)
      if (/(ALT|CTRL|SHIFT|WIN)/.test(KEY[id])) { U.sent(label, T("im Spiel auf eine einzelne Taste legen (jetzt {0})", KEY[id])); return; }
      if (!SCLive.send({ t: "down", id: id, panel: PKEY })) { U.sent(label, T("keine Verbindung zum PC")); return; }
    }
    U.sent(label, T("an – noch ein Tipp schaltet aus"));
    setLatch({ label: label, id: id });
  }
  SCLive.onDrop(function () { if (latched && !SCLive.isDemo) setLatch(null); });
  function fire(label, action) {
    if (SCLive.isDemo) { SCLive.press(action); U.sent(label, T("Beispiel, nichts gesendet")); return true; }
    var id = ACT[action];
    if (seeOnly()) { U.sent(label, seeOnly()); return; }
    if (!layoutOk) { U.sent(label, T("Panel lädt noch")); return; }
    if (!id || UNMAPPED[id]) { U.sent(label, T("keine Taste belegt")); return; }
    // Ein Tipp = Drücken und Loslassen; Mindestdruck (press_ms) hält der Hub selbst.
    // Bricht die Verbindung zwischen down und up ab, lässt der Hub die Taste selbst los.
    if (!SCLive.send({ t: "down", id: id, panel: PKEY })) { U.sent(label, T("keine Verbindung zum PC")); return; }
    if (HELD[id]) setTimeout(function () { SCLive.send({ t: "up", id: id, panel: PKEY }); }, 300);
    else SCLive.send({ t: "up", id: id, panel: PKEY });
    U.sent(label, T("gesendet"));
    return true;
  }
  // Notfall: 1 s halten; löst nur aus, solange der Finger noch auf der Taste liegt.
  // Ein gemeinsamer Abbruch für Loslassen irgendwo (Tasten werden neu gebaut, keine Listener je Taste am Dokument).
  var arming = null, armId = null;
  function disarm(e) {
    if (!arming || (e && e.pointerId !== armId)) return;
    var f = arming; arming = null; f();
  }
  document.addEventListener("pointerup", disarm, true);
  document.addEventListener("pointercancel", disarm, true);
  function holdable(b, label, action, hint) {
    var t = 0, down = false;
    function stop() {
      if (down) U.sent(label, hint || T("zu kurz gehalten"));
      down = false; clearTimeout(t); b.classList.remove("arming");
    }
    b.addEventListener("pointerdown", function (e) {
      disarm();
      // Touch hält den Zeiger sonst an der Taste fest - dann käme pointerleave erst beim Loslassen
      try { b.releasePointerCapture(e.pointerId); } catch (x) {}
      arming = stop; armId = e.pointerId;
      down = true;
      b.classList.add("arming");
      t = setTimeout(function () {
        var ok = down && b.isConnected;
        down = false; stop();
        if (ok) fire(label, action);
      }, 1000);
    });
    b.addEventListener("pointerleave", stop);
  }
  // Stromschalter: Einschalten per Tipp, Ausschalten nur durch Halten (sonst sind im Kampf die Schilde weg)
  // Ohne Meldung vom Spiel (null) ebenfalls halten. Nach dem Einschalten kurz gesperrt: Bis das Spiel den neuen Stand
  // meldet, würde ein zweiter Tipp sonst wieder ausschalten.
  // Länger als ein stehender Stand noch als "live" gilt (STALE_S = 3 s in bridge/sctelemetry/client.py).
  var poweredAt = {}, LOCK_MS = 4000;
  function power(b, label, action, on) {
    if (on !== false && !keyless(action)) { holdable(b, label, action, on ? T("zum Ausschalten halten") : T("eine Sekunde halten")); return; }
    U.tap(b, function () {
      var now = performance.now();
      if (now - (poweredAt[action] || -1e9) < LOCK_MS) { U.sent(label, T("schon gesendet")); return; }
      if (fire(label, action)) poweredAt[action] = now;
    });
  }
  // Flight Ready wirkt im Spiel nur bei ausgeschaltetem Strom (am Spiel geprüft, 5.0.205; auch per HOTAS). Ist der
  // Strom schon an, fehlen höchstens die Triebwerke: dann deren Schalter nehmen. Ohne Meldung vom Spiel: das Original.
  function readyAction(v) {
    if (v["pwr.plant"] !== true || v["pwr.engines"] == null) return "v_flightready";
    return v["pwr.engines"] ? null : "v_power_toggle_thrusters";
  }
  function readyState() {   // nur ein frischer Stand zählt: mit einem alten könnte der Umschalter ausschalten
    var info = lastState && lastState[1];
    return info && (info.live || info.demo) ? lastState[0] : {};
  }
  function flightReady() {
    var act = readyAction(readyState());
    if (!act) { U.sent("Flight Ready", T("läuft schon")); return; }
    var now = performance.now();
    var sent = Math.max(poweredAt[act] || -1e9, act === "v_flightready" && poweredAt.v_power_toggle || -1e9);
    if (now - sent < LOCK_MS) { U.sent("Flight Ready", T("schon gesendet")); return; }
    if (!fire("Flight Ready", act)) return;
    // Bis das Spiel den neuen Stand meldet, würden die Einzelschalter wieder ausschalten: mit sperren
    poweredAt[act] = poweredAt.v_power_toggle_thrusters = now;
    if (act === "v_flightready") poweredAt.v_power_toggle = now;
  }
  function key(k, v) {
    if (k.mode) {
      var s = el("div", "rocker");
      s.style.gridColumn = "span " + (k.c || 1);
      [["NAV", "v_master_mode_set_nav", "navigation"], ["SCM", "v_master_mode_set_scm", "scm"]].forEach(function (p) {
        var b = el("button", v["ship.mode"] === p[2] ? "on" : "", p[0]);
        b.type = "button";
        U.tap(b, function () { fire(T("Master-Mode {0}", p[0]), p[1]); });
        s.appendChild(b);
      });
      return s;
    }
    var st = k.st ? k.st(v) : null;
    var b = el("button", "k " + (st ? st[0] : "") + (k.hold ? " danger" : ""));
    b.type = "button";
    if (k.c) b.style.gridColumn = "span " + k.c;
    if (k.r) b.style.gridRow = "span " + k.r;
    b.appendChild(el("span", "n", k.n));
    var foot = el("span", "f");
    if (k.latch) { st = latched ? ["mic", T("offen – alle in der Nähe hören dich")] : ["", T("aus")]; b.className = "k " + st[0]; }
    if (st || k.hold) { foot.appendChild(el("i", "lamp")); foot.appendChild(el("span", "s", k.hold ? T("halten") : st[1])); }
    if (k.big) foot.appendChild(el("b", "big", k.big(v)));
    b.appendChild(foot);
    if (keyless(k.ready ? readyAction(readyState()) || k.a : k.a)) {   // Tipp erklärt nur, warum nichts passiert
      b.className = "k nokey"; foot.innerHTML = ""; foot.appendChild(el("span", "s", T("keine Taste")));
      U.tap(b, k.ready ? flightReady : function () { fire(k.n, k.a); });
      return b;
    }
    if (k.hold) holdable(b, k.n, k.a);
    else if (k.pw) power(b, k.n, k.a, v[k.pw]);
    else if (k.ready) U.tap(b, flightReady);
    else if (k.latch) U.tap(b, function () { latch(k.n, k.a); });
    else U.tap(b, function () { fire(k.n, k.a); });
    return b;
  }

  // Energieverteilung im Aufbau des Cockpit-MFD: eine Spalte je System (Waffen, Antrieb, Schilde: Max/+/−/Min,
  // defaultProfile). Der Stromschalter sitzt oben im Kopf, nicht zwischen + und −. Stufen meldet die Telemetrie nicht, deshalb gibt es keine erfundene Füllanzeige.
  var POWER = [
    { n: T("Waffen"), p: "pwr.weapons", t: "v_power_toggle_weapons", e: "weapons" },
    { n: T("Antrieb"), p: "pwr.engines", t: "v_power_toggle_thrusters", e: "engine" },
    { n: T("Schilde"), p: "pwr.shields", t: "v_power_toggle_shields", e: "shields" },
  ];   // Kühler und Reaktorleistung bewusst nicht (Wunsch des Nutzers: im Spiel ohne Nutzen)
  function btn(cls, label, action, content) {
    var b = el("button", "k " + cls);
    b.type = "button";
    b.setAttribute("aria-label", label);
    if (typeof content === "string") b.appendChild(el("span", "n", content)); else b.appendChild(content);
    U.tap(b, function () { fire(label, action); });
    return b;
  }
  function energy(box, v) {
    var top = el("div", "reactor");
    // Strom gesamt (v_power_toggle): Lampe = Reaktor läuft
    var rx = el("button", "rx " + (v["pwr.plant"] ? "on" : ""));
    rx.type = "button";
    power(rx, T("Strom gesamt"), "v_power_toggle", v["pwr.plant"]);
    rx.appendChild(el("i", "lamp"));
    rx.appendChild(el("span", "n", T("Strom gesamt")));
    rx.appendChild(el("span", "s", v["pwr.plant"] == null ? "–" : v["pwr.plant"] ? T("an") : T("aus")));
    top.appendChild(rx);
    top.appendChild(btn("tiny wide", T("Energie gleich verteilen"), "v_engineering_assignment_reset", T("Gleich verteilen")));
    box.appendChild(top);

    var cols = el("div", "pcols");
    POWER.forEach(function (s) {
      var c = el("div", "pcol"), on = v[s.p], ea = "v_engineering_assignment_" + s.e;
      var sw = el("button", "rx sw " + (on ? "on" : on === false ? "" : "dis"));
      sw.type = "button";
      power(sw, s.n, s.t, on);
      sw.appendChild(el("i", "lamp"));
      sw.appendChild(el("span", "n", s.n));
      sw.appendChild(el("span", "s", on == null ? "–" : on ? T("an") : T("aus")));
      c.appendChild(sw);
      c.appendChild(btn("tiny", s.n + " Maximum", ea + "_max", "Max"));
      c.appendChild(btn("step", T("{0} mehr", s.n), ea + "_increase", icon("plus")));
      c.appendChild(btn("step", T("{0} weniger", s.n), ea + "_decrease", icon("minus")));
      c.appendChild(btn("tiny", s.n + " Minimum", ea + "_min", "Min"));
      cols.appendChild(c);
    });
    box.appendChild(cols);
  }

  // Schildverteilung am Tablet: Draufsicht in vier Dreiecken, je Seite eine Taste. Mitte nur Symbol, der Ring darum
  // nimmt keinen Tipp an (sonst trifft man beim Zielen die falsche Seite). Gesamt steht klein im Kopf.
  var FACES = [["forward", T("Vorn"), "0,0 200,0 100,100", 100, 30], ["back", T("Hinten"), "200,200 0,200 100,100", 100, 168],
    ["left", T("Links"), "0,200 0,0 100,100", 32, 99], ["right", T("Rechts"), "200,0 200,200 100,100", 168, 99]];
  function square(box, v, head) {
    var f = v["shield.faces"] || [], n = f.length, off = v["pwr.shields"] === false, svg = U.svg;
    if (n === 1) { bubble(box, v, head, f[0], off); return; }
    head.appendChild(el("span", "tot " + (off ? "" : U.lvl(v["shield.level"], .5, .25)),
      T("Gesamt {0}", off ? T("aus") : F.pct(v["shield.level"]))));
    var s = svg("svg", { "class": "sq", viewBox: "-1 -1 202 202" });
    FACES.forEach(function (d, i) {
      var x = f[i], dis = x == null || off;
      var g = svg("g", { "class": "fz " + (off ? "" : U.lvl(x, .5, .25)) + (dis ? " dis" : ""), "aria-label": T("Schild {0} stärken", d[1]) });
      g.appendChild(svg("polygon", { points: d[2] }));
      var a = svg("text", { x: d[3], y: d[4] - 6, "class": "fn" }), b = svg("text", { x: d[3], y: d[4] + 16, "class": "fv" });
      a.textContent = d[1]; b.textContent = x == null ? "–" : off ? T("aus") : Math.round(x * 100) + " %";
      g.appendChild(a); g.appendChild(b);
      if (!dis) {
        g.setAttribute("role", "button");
        U.tap(g, function () { fire(T("Schild {0} stärken", d[1]), "v_shield_raise_level_" + d[0]); });
      }
      s.appendChild(g);
    });
    s.appendChild(svg("circle", { cx: 100, cy: 100, r: 36, "class": "dead" }));
    s.appendChild(svg("path", { d: U.SHIP, transform: "translate(100 100) scale(.2) translate(-300 -193)", "class": "shp" }));
    box.appendChild(s);
    var side = el("div", "sqs");
    side.appendChild(key({ n: T("Gleich verteilen"), a: "v_shield_reset_level" }, v));
    side.appendChild(key({ n: T("Schilde"), a: "v_power_toggle_shields", pw: "pwr.shields", st: onOff("pwr.shields") }, v));
    box.appendChild(side);
  }

  // Rundumschild (z. B. Cutlass Black, Skylark): eine Blase ohne Seiten, also auch keine Tasten zum Verteilen
  function bubble(box, v, head, x, off) {
    var svg = U.svg, lv = off ? "" : U.lvl(x, .5, .25), s = svg("svg", { "class": "sq bub " + lv, viewBox: "0 0 200 200" });
    head.firstChild.textContent = T("Rundumschild");
    box.classList.add("single");
    s.appendChild(svg("circle", { cx: 100, cy: 100, r: 90, "class": "trk" }));
    if (!off && x > 0) s.appendChild(svg("circle", { cx: 100, cy: 100, r: 90, pathLength: 100, "class": "val",
      "stroke-dasharray": Math.min(100, x * 100) + " 100", transform: "rotate(-90 100 100)" }));
    s.appendChild(svg("path", { d: U.SHIP, transform: "translate(100 76) scale(.24) translate(-300 -193)", "class": "shp" }));
    var t = svg("text", { x: 100, y: 156 });
    t.textContent = x == null ? "–" : off ? T("aus") : Math.round(x * 100) + " %";
    s.appendChild(t); box.appendChild(s);
    box.appendChild(el("p", "onenote", T("Keine Schildseiten, nichts zu verteilen")));
    box.appendChild(key({ n: T("Schilde"), a: "v_power_toggle_shields", pw: "pwr.shields", st: onOff("pwr.shields") }, v));
  }

  // Schilde am Geschützplatz: nur ablesen, verteilen kann sie der Pilot
  function faces(box, v) {
    var f = v["shield.faces"] || [], off = v["pwr.shields"] === false;
    var names = f.length === 1 ? [T("Rundumschild")] : f.length === 2 ? [T("Vorn"), T("Hinten")] : [T("Vorn"), T("Hinten"), T("Links"), T("Rechts")];
    if (f.length === 1) box.classList.add("single");
    names.forEach(function (n, i) { box.appendChild(meter(n, off ? null : f[i], .5, .25)); });
  }

  // Schildverteilung am Handy: Seiten mit echtem Füllstand aus der Telemetrie, Mitte = Diagramm + Zurücksetzen.
  function shields(box, v) {
    var f = v["shield.faces"] || [], n = f.length, off = v["pwr.shields"] === false;   // ohne Daten: "–", nicht "aus"
    function total() {
      var tot = el("div", "tot");
      tot.appendChild(el("span", "lbl", T("Gesamt")));
      tot.appendChild(el("b", null, off ? T("aus") : F.pct(v["shield.level"])));
      return tot;
    }
    if (n === 1) {   // Rundumschild (z. B. Cutlass Black, am Spiel gesehen): nichts zu verteilen
      box.classList.add("single");
      box.appendChild(total());
      var one = el("div", "one");
      one.appendChild(U.shield(f, { off: off, shipScale: .9 }));
      one.appendChild(el("p", "onenote", T("Rundumschild · dieses Schiff hat keine Schildseiten zum Verteilen")));
      box.appendChild(one);
      return;
    }
    var IDX = n === 4 ? { forward: 0, back: 1, left: 2, right: 3 } : n === 2 ? { forward: 0, back: 1 } : {};
    function side(id, label, area) {
      var x = IDX[id] != null ? f[IDX[id]] : null;
      var b = el("button", "k face " + (x == null || off ? "dis" : U.level(x)));
      b.type = "button";
      b.style.gridArea = area;
      b.appendChild(el("span", "n", label));
      var ft = el("span", "f"); ft.appendChild(el("i", "lamp"));
      ft.appendChild(el("b", "big", x == null ? "–" : off ? T("aus") : Math.round(x * 100) + " %"));
      b.appendChild(ft);
      if (x == null) b.disabled = true;
      U.tap(b, function () { fire(T("Schild {0} stärken", label), "v_shield_raise_level_" + id); });
      return b;
    }
    box.appendChild(side("forward", T("Vorn"), "f"));
    box.appendChild(side("left", T("Links"), "l"));
    var mid = el("div", "mid");
    mid.appendChild(U.shield(f, { off: off, shipScale: .9 }));
    var rs = el("button", "k reset");
    rs.type = "button";
    rs.appendChild(el("span", "n", T("Zurücksetzen")));
    U.tap(rs, function () { fire(T("Schilde zurücksetzen"), "v_shield_reset_level"); });
    mid.appendChild(rs);
    box.appendChild(mid);
    box.appendChild(side("right", T("Rechts"), "r"));
    box.appendChild(side("back", T("Hinten"), "b"));
    box.appendChild(total());
  }

  // Körper & Umgebung (zu Fuß): nur Ablesewerte, alle aus der Telemetrie (docs/star-citizen.md)
  function bodyPanel(box, v) {
    function cell(label, value, unit, cls, note) {
      var c = el("div", "bcell " + (cls || ""));
      c.appendChild(el("span", "lbl", label));
      var b = el("b", null, value);
      if (unit) b.appendChild(el("small", null, unit));
      c.appendChild(b);
      if (note) c.appendChild(el("span", "bn", note));
      return c;
    }
    var p = v["me.pulse"], t = v["me.temp"], et = v["env.temp"], rad = v["env.rad"], d = v["me.drugs"];
    box.appendChild(cell(T("Puls"), p == null ? "–" : F.num(p), "bpm", p > 150 ? "bad" : p > 120 ? "warn" : "",
      p > 120 ? T("Ausdauer knapp") : T("Ruhe")));
    box.appendChild(cell(T("Körper"), t == null || !t ? "–" : F.num(t, 1), "°C", t && (t < 35 || t > 38.5) ? "warn" : "",
      t && t < 35 ? T("unterkühlt") : t > 38.5 ? T("überhitzt") : "normal"));
    box.appendChild(cell(T("Außen"), et == null ? "–" : F.num(et), "°C", et != null && (et < -20 || et > 45) ? "warn" : "",
      et != null && (et < -20 || et > 45) ? T("Anzug nötig") : T("verträglich")));
    box.appendChild(cell(T("Luft"), v["env.air"] == null ? "–" : v["env.air"] ? T("atembar") : T("keine"), null,
      v["env.air"] === false ? "warn" : "", v["env.air"] === false ? T("Helm aufsetzen") : T("Helm optional")));
    box.appendChild(cell(T("Strahlung"), rad == null ? "–" : F.num(rad, 2), null, rad > 1 ? "bad" : rad > .2 ? "warn" : "",
      rad > .2 ? T("Bereich verlassen") : T("unbedenklich")));
    box.appendChild(cell(T("Drogen im Blut"), d == null ? "–" : String(d), null, d >= 2 ? "bad" : d >= 1 ? "warn" : "",
      d >= 2 ? T("Überdosis droht") : d >= 1 ? T("erhöht") : T("keine")));
  }

  // Startbereit: Checkliste aus der Telemetrie (nur Anzeige), darunter Strom, Triebwerke, Flight Ready
  function airPanel(box, v) {
    var r = v["flight.ralt"], s = U.sink(r, v["flight.vs"]), gear = v["flight.gear"], low = r < 200 && gear === "retracted";
    var big = el("div", "abig " + s[2]);
    big.appendChild(el("span", "lbl", T("Über Grund")));
    var b = el("b", null, F.num(Math.max(0, r))); b.appendChild(el("small", null, "m")); big.appendChild(b);
    box.appendChild(big);
    var sk = el("div", "meter"), h = el("div", "h"), bar = el("div", "bar"), i = el("i", s[2]);
    h.appendChild(el("span", "lbl", T("Sinkrate")));
    h.appendChild(el("b", s[2], s[0] == null ? "–" : !s[0] ? v["flight.vs"] > .5 ? T("steigt") : T("hält Höhe") : T.dec(s[0].toFixed(1)) + " m/s"));
    i.style.width = Math.round(Math.min(1, (s[0] || 0) / 20) * 100) + "%";   // voll bei 20 m/s
    bar.appendChild(i); sk.appendChild(h); sk.appendChild(bar); box.appendChild(sk);
    var list = el("div", "clist");
    [[T("Boden in"), s[1] == null || s[1] > 120 ? "–" : Math.round(s[1]) + " s", s[2] === "bad" ? "no bad" : s[2] ? "no" : ""],
     [T("Fahrwerk"), gear == null ? "–" : low ? T("ist oben") : GEAR[gear] || "–", gear === "deployed" ? "ok" : low || /ing$/.test(gear || "") ? "no" : ""]
    ].forEach(function (x) {
      var it = el("div", "crow " + x[2]);
      it.appendChild(el("i", "lamp")); it.appendChild(el("span", "cn", x[0])); it.appendChild(el("span", "cv", x[1]));
      list.appendChild(it);
    });
    box.appendChild(list);
    var rk = key(MODE, v); rk.style.gridColumn = "";
    box.appendChild(rk);
  }

  function checkPanel(box, v) {
    // [Name, erfüllt (null = unbekannt), Anzeige, Aktion]
    function yes(x, t) { return x == null ? null : t(x); }
    function word(x, on, off) { return x == null ? "–" : x ? on : off; }
    // Liste = nur Anzeige; geschaltet wird mit der Tastenreihe darunter (Türen: Gruppe Türen)
    var rows = [
      [T("Strom"), yes(v["pwr.plant"], Boolean), word(v["pwr.plant"], T("an"), T("aus"))],
      [T("Triebwerke"), yes(v["pwr.engines"], Boolean), word(v["pwr.engines"], T("an"), T("aus"))],
      [T("Hochgefahren"), yes(v["ship.spooled"], Boolean), word(v["ship.spooled"], T("bereit"), T("fährt hoch"))],
      [T("Türen zu"), yes(v["ship.doors_open"], function (x) { return !x; }), word(v["ship.doors_open"], T("offen"), T("zu"))],
      [T("Wasserstoff"), yes(v["flight.h2"], function (x) { return x >= .2; }), F.pct(v["flight.h2"])],
      [T("Quantum-Treibstoff"), yes(v["flight.qf"], function (x) { return x >= .2; }), F.pct(v["flight.qf"])]
    ];
    var list = el("div", "clist");
    rows.forEach(function (r) {
      var it = el("div", "crow " + (r[1] == null ? "" : r[1] ? "ok" : "no"));
      it.appendChild(el("i", "lamp"));
      it.appendChild(el("span", "cn", r[0]));
      it.appendChild(el("span", "cv", r[2]));
      list.appendChild(it);
    });
    box.appendChild(list);
    var ready = rows.every(function (r) { return r[1]; });
    var fr = el("button", "k fready " + (ready ? "on" : ""));   // unbekannt zählt nicht als bereit
    fr.type = "button";
    fr.appendChild(el("span", "n", "Flight Ready"));
    var next = readyAction(readyState()), hint = next && keyless(next) ? T("keine Taste") : ready && !next ? T("alles bereit") :
      !next ? T("läuft schon") : next === "v_flightready" ? T("fährt alles hoch") : T("Antrieb ein");
    var f = el("span", "f"); f.appendChild(el("i", "lamp")); f.appendChild(el("span", "s", hint));
    fr.appendChild(f);
    U.tap(fr, flightReady);
    var krow = el("div", "krow");
    krow.appendChild(key({ n: T("Strom"), a: "v_power_toggle", pw: "pwr.plant", st: onOff("pwr.plant") }, v));
    krow.appendChild(key({ n: T("Triebwerke"), a: "v_power_toggle_thrusters", pw: "pwr.engines", st: onOff("pwr.engines") }, v));
    krow.appendChild(fr);
    box.appendChild(krow);
    var rk = key(MODE, v);
    rk.style.gridColumn = "";   // hier eine Spalte, nicht zwei
    box.appendChild(rk);
  }

  // Unterwegs: Ankunftszeit groß, darunter die Strecke. Tempo und Rest stehen in der Leiste darüber.
  // Startort und Gesamtstrecke merkt sich der Hub (jump.py); hat er den Beginn verpasst, fehlt der Streckenbalken.
  function jumpView(box, v) {
    var w = el("div", "qjump"), eta = v["qt.eta"], total = v["qt.total"], d = v["qt.dist"];
    var f = total && d != null ? Math.max(0, Math.min(1, 1 - d / total)) : null;
    w.appendChild(el("span", "lbl", T("Ankunft in")));
    w.appendChild(el("b", "qeta" + (eta != null && eta <= 10 ? " soon" : eta >= 3600 ? " long" : ""), F.eta(eta)));
    if (f != null) {
      var way = el("div", "qway"), bar = el("div", "bar"), b = el("i"), ends = el("div", "qends");
      b.style.width = Math.round(f * 100) + "%";
      bar.appendChild(b); way.appendChild(bar);
      ends.appendChild(el("span", null, v["qt.from"] || ""));
      ends.appendChild(el("b", null, F.pct(f)));
      ends.appendChild(el("span", null, v["qt.dest"] || ""));
      way.appendChild(ends); w.appendChild(way);
    }
    box.appendChild(w);
  }

  // Quantumsprung: davor die Schritte mit echtem Fortschritt aus der Telemetrie, unterwegs der Countdown
  function qtPanel(box, v) {
    if (v["qt.state"] === "traveling") jumpView(box, v); else jumpSteps(box, v);
    var side = el("div", "qside");
    // Springen selbst liegt im Spiel auf der Feuertaste (Quantum-Modus) - bewusst keine Panel-Taste
    side.appendChild(key({ n: T("Quantum-Modus"), a: "v_toggle_quantum_mode", st: function () {
      return v["me.op"] === "quantum_navigation" ? ["on", T("an")] : ["", T("aus")]; } }, v));
    box.appendChild(side);
  }
  function jumpSteps(box, v) {
    var q = v["qt.state"];
    var steps = [
      [T("Ziel gewählt"), v["qt.dest"] ? 1 : 0, v["qt.dest"] || T("in der Sternkarte wählen")],
      [T("Hochfahren"), v["qt.spool"] || 0, F.pct(v["qt.spool"] || 0)],
      [T("Kalibrierung"), v["qt.cal"] || 0, q === "aligning" ? T("richte das Schiff aus") : F.pct(v["qt.cal"] || 0)],
      [T("Sprung"), 0, q === "cooldown" ? T("kühlt ab") : T("bereit, wenn alles grün")]
    ];
    var seq = el("ol", "qseq");
    steps.forEach(function (st, i) {
      var li = el("li", st[1] >= 1 ? "done" : st[1] > 0 ? "run" : "");
      li.appendChild(el("span", "qi", String(i + 1)));
      var t = el("div", "qt");
      var h = el("div", "qh"); h.appendChild(el("span", "qn", st[0])); h.appendChild(el("span", "qv", st[2]));
      t.appendChild(h);
      var bar = el("div", "bar"), b = el("i");
      b.style.width = Math.round(Math.min(1, st[1]) * 100) + "%";
      bar.appendChild(b); t.appendChild(bar);
      li.appendChild(t);
      seq.appendChild(li);
    });
    box.appendChild(seq);
  }

  function fuelPanel(box, v) {
    box.appendChild(meter(T("Wasserstoff"), v["flight.h2"], .3, .15, U.h2Left(v)));
    box.appendChild(meter("Quantum", v["flight.qf"], .3, .15, U.qfLeft(v)));
  }

  // Tasten nur neu bauen, wenn sich ihre Darstellung ändert (Telemetrie kommt bis zu 5x/s)
  var keysSig = "", keysParts = [];   // Stand der letzten Runde je Gruppe (nicht das DOM: dort setzt z. B. "arming" Klassen)
  function renderKeys(ctx, v) {
    var real = $("keys");
    document.body.classList.toggle("mapview", ctx === "karte");
    if (ctx === "karte") {   // bleibt stehen und ändert sich selbst (Liste behält ihre Stelle)
      if (keysSig !== "karte|") {
        SCMap.show(real, key({ n: T("Sternkarte · Route"), a: "v_starmap" }, v));
        keysSig = "karte|"; keysParts = [];
      }
      SCMap.up(v);
      return;
    }
    var box = document.createElement("div");
    buildKeys(box, ctx, v);
    var sig = ctx + "|" + box.innerHTML;
    if (sig === keysSig) return;
    var fresh = Array.prototype.slice.call(box.childNodes), old = real.childNodes;
    var parts = fresh.map(function (n) { return n.outerHTML; });
    if (keysSig.split("|")[0] !== ctx || old.length !== fresh.length || keysParts.length !== parts.length) {
      real.replaceChildren.apply(real, fresh);   // andere Seite: alles neu
    } else {
      // gleiche Seite: nur Gruppen tauschen, die sich geändert haben (der Rest bleibt stehen, nichts blinkt)
      for (var i = fresh.length - 1; i >= 0; i--) {
        if (keysParts[i] !== parts[i]) real.replaceChild(fresh[i], old[i]);
      }
    }
    keysSig = sig; keysParts = parts;
  }
  function gunsHead(v) {   // „3 / 4 bereit“, dahinter die gewählte Waffengruppe
    var r = v["wpn.ready"], n = v["wpn.count"];
    return el("span", "tot " + (r < n ? "warn" : ""), n ? T("{0} / {1} bereit", r, n) + (v["wpn.preset"] ? " · " + v["wpn.preset"] : "") : "");
  }
  function buildKeys(box, ctx, v) {
    (PAGES[ctx] || []).forEach(function (g) {
      var sec = el("section", "grp cham" + (g.kind ? " " + g.kind : ""));
      sec.style.gridColumn = g.at[0] + " / span " + g.at[1];
      sec.style.gridRow = g.at[2] + " / span " + g.at[3];
      var air = g.kind === "check" && U.near(v);   // in Bodennähe statt der Startliste Höhe und Sinkrate
      if (air) sec.className = "grp cham air";
      var h = el("h3", "lbl", air ? T("Bodennähe") : g.g);
      if (g.kind === "energy") h.appendChild(el("span", "hint", T("Stufen meldet das Spiel nicht")));
      sec.appendChild(h);
      var body = el("div", "body");
      if (g.kind === "energy") energy(body, v);
      else if (g.kind === "shields") shields(body, v);
      else if (g.kind === "square") square(body, v, h);
      else if (g.kind === "body") bodyPanel(body, v);
      else if (g.kind === "guns") { body.appendChild(U.weaponList(v)); h.appendChild(gunsHead(v)); }
      else if (g.kind === "faces") faces(body, v);
      else if (air) airPanel(body, v);
      else if (g.kind === "check") checkPanel(body, v);
      else if (g.kind === "qt") qtPanel(body, v);
      else if (g.kind === "fuel") fuelPanel(body, v);
      else {
        body.style.gridTemplateColumns = "repeat(" + g.cols + ", 1fr)";
        body.style.gridTemplateRows = "repeat(" + g.rows + ", 1fr)";
        g.items.forEach(function (k) { body.appendChild(key(k, v)); });
      }
      sec.appendChild(body);
      box.appendChild(sec);
    });
  }

  // ---------- Messleiste je Seite ----------
  function ro(label, value, unit, cls) {
    var r = el("div", "ro " + (cls || ""));
    r.appendChild(el("span", "lbl", label));
    var b = el("b", null, value);
    if (unit) b.appendChild(el("small", null, unit));
    r.appendChild(b);
    return r;
  }
  function pctCls(x, warn, bad) { return x == null ? "" : x < (bad || .25) ? "bad" : x < (warn || .5) ? "warn" : ""; }
  function renderStrip(ctx, v, info) {
    var s = $("strip");
    if (!handy && SCStrip.render(s, ctx, v)) return;
    s.innerHTML = "";
    s.className = "strip cham";
    if (handy && ctx === "fuss") {
      [[T("Gesundheit"), "me.health"], [T("Sauerstoff"), "me.oxygen"], [T("Durst"), "me.thirst"]].forEach(function (x) {
        s.appendChild(ro(x[0], v[x[1]] == null ? "–" : F.pct(v[x[1]]).replace(" %", ""), v[x[1]] == null ? null : "%", pctCls(v[x[1]], .3, .15)));
      });
      return;
    }
    if (handy) {   // Handy: immer dieselben drei Werte, die Tasten bleiben auch ohne Spiel stehen
      var sh = v["pwr.shields"] === false ? T("aus") : v["shield.level"] == null ? "–" : F.pct(v["shield.level"]).replace(" %", "");
      s.appendChild(ro(T("Schild"), sh, v["pwr.shields"] === false || sh === "–" ? null : "%", v["pwr.shields"] === false ? "bad" : pctCls(v["shield.level"])));
      s.appendChild(ro(T("Rumpf"), v["ship.health"] == null ? "–" : F.pct(v["ship.health"]).replace(" %", ""),
        v["ship.health"] == null ? null : "%", pctCls(v["ship.health"], .6, .3)));
      var q = v["qt.state"];
      // "bereit" nur im Quantum-Modus mit Ziel und fertigem Hochfahren und Kalibrieren (wie die Quantum-Ansicht)
      var qm = v["me.op"] === "quantum_navigation";
      s.appendChild(ro("Quantum", q === "traveling" ? F.eta(v["qt.eta"]) : q === "aligning" ? T("richtet aus") :
        q === "cooldown" ? T("kühlt ab") : !qm ? "–" : !v["qt.dest"] ? T("kein Ziel") :
        v["qt.spool"] >= 1 && v["qt.cal"] >= 1 ? T("bereit") : T("fährt hoch")));
      return;
    }
    s.className = "standby";
    s.appendChild(el("b", null, info.status === "live" ? T("Im Menü") : T("Warte auf Star Citizen")));
    s.appendChild(el("p", null, info.status === "live" || info.status === "demo"
      ? T("Sobald du im Verse bist, wählt das Panel die passende Seite.")
      : T("Im Spiel: Options › Comms, FOIP, VR & Head Tracking › Game Telemetry auf Yes.")));
  }

  // ---------- Auftrag (Leiste oben) ----------
  function meter(label, x, warn, bad, note) {
    var m = el("div", "meter"), h = el("div", "h"), c = pctCls(x, warn, bad);
    h.appendChild(el("span", "lbl", label));
    if (note) h.appendChild(el("span", "mnote", note));
    h.appendChild(el("b", c, F.pct(x)));
    var bar = el("div", "bar"), i = el("i", c);
    i.style.width = Math.round((x || 0) * 100) + "%";
    bar.appendChild(i); m.appendChild(h); m.appendChild(bar);
    return m;
  }
  function left(ms) {   // Restzeit bis zur Frist, aus contract.ends (UTC ms)
    var s = Math.round((ms - Date.now()) / 1000);
    if (s <= 0) return T("abgelaufen");
    var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
    return h ? h + " h " + m + " min" : m + " min";
  }
  function renderQuest(v) {
    var q = $("quest");
    q.innerHTML = "";
    q.appendChild(el("span", "lbl", T("Auftrag")));
    var txt = el("div", "qtext");
    if (!v["contract.title"]) {
      txt.appendChild(el("span", "empty", T("Kein Auftrag verfolgt. Im mobiGlas einen Auftrag auf „Verfolgen“ setzen.")));
    } else {
      txt.appendChild(el("b", "title", v["contract.title"]));
      if (v["contract.goal"]) txt.appendChild(el("span", "goal", v["contract.goal"]));
    }
    q.appendChild(txt);
    if (v["contract.title"]) {
      var pr = el("div", "qprog");
      var segs = el("div", "segs"), n = v["contract.total"] || 0;
      for (var i = 0; i < n; i++) segs.appendChild(el("i", i < (v["contract.done"] || 0) ? "done" : ""));
      pr.appendChild(segs);
      pr.appendChild(el("span", null, T("{0} / {1} Ziele", v["contract.done"] || 0, n)));
      q.appendChild(pr);
      if (v["contract.ends"]) q.appendChild(el("span", "due", T("Frist {0}", left(v["contract.ends"]))));
    }
    var all = el("button", "mini", T("Alle Aufträge"));
    all.type = "button";
    U.tap(all, function () { fire(T("Alle Aufträge (mobiGlas)"), "mobiglas"); });
    q.appendChild(all);
  }
  // ---------- Fehlerspeicher: jede Warnung mit Uhrzeit; bleibt stehen, bis man ihn leert ----------
  var WARN = { pwr: ["PWR", T("Energie")], wpn: ["WPN", T("Waffen")], thr: ["THR", T("Triebwerke")], shld: ["SHLD", T("Schilde")],
    cool: ["COOL", T("Kühlung")], qdrv: ["QDRV", T("Quantum-Antrieb")], radr: ["RADR", "Radar"], prox: ["PROX", T("Annäherung")],
    hit: ["HIT", T("Treffer")], misl: ["MISL", T("Rakete erfasst")] };
  var faults = [], prev = null;
  function sev(s) { return /major/.test(s || "") ? "major" : /minor/.test(s || "") ? "minor" : null; }
  function clock() { var d = new Date(); return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2); }
  function trackFaults(v) {
    Object.keys(WARN).forEach(function (k) {
      var now = sev(v["warn." + k]), was = prev ? sev(prev["warn." + k]) : null;
      var open = faults.filter(function (f) { return f.k === k && f.active; })[0];
      if (now && now !== was) {
        if (open) open.active = false;
        faults.unshift({ k: k, sev: now, t: clock(), active: true });
        if (now === "major") notify(T("{0} kritisch", WARN[k][1]), WARN[k][0], "bad");
      } else if (!now && open) open.active = false;
    });
    if (prev && v["ship.health"] < .5 && !(prev["ship.health"] < .5)) {
      faults.unshift({ k: "hull", sev: "major", t: clock(), active: true });
      notify(T("Rumpf unter 50 %"), "HULL", "bad");
    }
    faults = faults.filter(function (f, i) { return i < 30 || f.k === "joy"; });
  }
  // Joysticks: beim Spielstart fehlt einer oder die Reihenfolge ist anders (der Hub liest es aus Game.log)
  function trackSticks(m) {
    if (!m.checked) return;   // Hub hat noch nicht geprüft (gerade gestartet): nichts ändern
    var now = m.missing.map(function (x) { return { id: x.id, text: T("{0} fehlt", x.name) }; });
    if (m.moved.length) now.push({ id: "", text: T("Reihenfolge der Joysticks geändert – Belegung prüfen") });
    // Erledigtes fällt ganz weg: „fehlt · behoben“ stimmte nach dem Streichen oder dem Spielende nicht
    faults = faults.filter(function (f) { return f.k !== "joy" || now.some(function (x) { return x.id === f.id; }); });
    now.forEach(function (x) {
      if (faults.some(function (f) { return f.k === "joy" && f.id === x.id; })) return;
      faults.unshift({ k: "joy", id: x.id, text: x.text, sev: "minor", t: clock(), active: true });
      if (m.new) notify(T("Joystick: {0}", x.text), "JOY", "bad");
    });
    renderLog(); redraw();
  }
  function faultText(f) { return f.k === "joy" ? f.text : f.k === "hull" ? T("Rumpf unter 50 %") : WARN[f.k][1]; }
  // Warnleiste: Zustand in Worten, zehn Lampen, Knopf für den Fehlerspeicher (öffnet als Fenster)
  var B = null, logOpen = false, logSig = "";
  function buildBand() {
    var w = $("band");
    B = { nom: el("div", "nom"), lamps: el("div", "wls"), chips: el("div", "wls"), voip: el("button", "logbtn mic", T("VoIP offen")), log: el("button", "logbtn"), wl: {} };
    B.voip.type = "button"; B.voip.hidden = true;
    U.tap(B.voip, unlatch);
    B.nom.setAttribute("role", "status");
    Object.keys(WARN).forEach(function (k) {
      var l = el("span", "wl", WARN[k][0]); l.title = WARN[k][1]; B.lamps.appendChild(l); B.wl[k] = l;
    });
    B.log.type = "button";
    B.log.addEventListener("click", function () { logOpen = logOpen === true ? false : true; logSig = ""; renderLog(); });
    [B.nom, B.lamps, B.chips, B.voip, B.log].forEach(function (x) { w.appendChild(x); });
    // Tipp daneben (Waffenliste: auch hinein, sie verdeckt ihre Kachel) schließt nur das Fenster: Drücken und Klick kommen bei keiner Taste an
    // (verfällt nach 600 ms, falls auf das Drücken kein Klick folgt)
    var eat = 0;
    document.addEventListener("pointerdown", function (e) {
      if (!logOpen || logOpen !== "wpn" && $("log").contains(e.target) || e.target === B.log || e.target.classList.contains("nk")) return;
      eat = performance.now() + 600; e.stopPropagation(); logOpen = false; renderLog();
    }, true);
    document.addEventListener("click", function (e) {
      if (performance.now() < eat) { eat = 0; e.stopPropagation(); e.preventDefault(); }
    }, true);
  }
  function setBand(cls, text) {
    if (B.nom.className !== cls) B.nom.className = cls;
    if (B.nom.textContent !== text) B.nom.textContent = text;
  }
  // Zu Fuß: Körper und Umgebung statt Schiffslampen, das Wichtigste zuerst
  function footWarn(v) {
    var w = [], air = v["env.air"] === false, eva = v["me.move"] === "eva";
    if (v["me.oxygen"] != null && v["me.oxygen"] < .3) w.push(["major", T("Sauerstoff {0}{1}", F.pct(v["me.oxygen"]), eva ? T(" – zurück ins Schiff") : "")]);
    if (v["env.rad"] > 1) w.push(["major", T("Strahlung – Bereich verlassen")]);
    if (air && !eva) w.push(["minor", T("Keine Atemluft – Helm auf")]);
    if (v["env.rad"] > .2 && !(v["env.rad"] > 1)) w.push(["minor", T("Strahlung erhöht")]);
    if (v["me.crime"] > 0) w.push(["minor", "CrimeStat " + v["me.crime"]]);
    return w;
  }
  function renderBand(v, info) {
    var foot = info.ctx === "fuss", known = false, major = [], minor = [];
    Object.keys(WARN).forEach(function (k) {
      var raw = v["warn." + k], s = sev(raw);
      if (raw) known = true;
      if (s === "major") major.push(WARN[k][1]); else if (s) minor.push(WARN[k][1]);
      var c = "wl " + (s || (raw === "nominal" ? "ok" : "")) + (/flashing/.test(raw || "") ? " flash" : "");
      if (B.wl[k].className !== c) B.wl[k].className = c;
    });
    B.voip.hidden = !latched;
    B.lamps.hidden = foot; B.chips.hidden = !foot;
    var fw = foot ? footWarn(v) : [];
    if (foot) {
      B.chips.innerHTML = "";
      fw.slice(1).forEach(function (x) { B.chips.appendChild(el("span", "wl " + x[0], x[1])); });
    }
    // Ohne frische Daten nichts behaupten: die letzten Werte stehen noch da, gelten aber nicht mehr
    var fresh = info.demo || info.connected && info.status === "live";
    document.body.classList.toggle("stale", !fresh);
    // Reihenfolge: keine Daten, kritische Warnung, kurze Meldung (z. B. „Quantum bereit“), Warnung, normal
    var joy = faults.filter(function (f) { return f.k === "joy"; })[0];
    if (!fresh && info.connected && joy) setBand("nom minor", T("Joystick: {0}", joy.text));   // Spiel lädt noch
    else if (!fresh) setBand("nom", !info.connected ? T("Keine Verbindung zum PC") : T("Keine Daten aus dem Spiel"));
    else if (!foot && major.length) setBand("nom major", T("{0} kritisch", major.join(" · ")));
    else if (foot && fw[0] && fw[0][0] === "major") setBand("nom major", fw[0][1]);
    else if (msg) setBand("nom " + (msg.cls === "bad" ? "major" : "info"), msg.text);
    else if (foot && fw[0]) setBand("nom minor", fw[0][1]);
    else if (foot) setBand("nom ok", [v["me.armistice"] ? T("Waffenruhe") : "", v["env.air"] == null ? "" :
      v["env.air"] ? T("Luft atembar") : T("keine Atemluft")].filter(Boolean).join(" · ") || T("Zu Fuß"));
    else if (minor.length) setBand("nom minor", T("Warnung: {0}", minor.join(" · ")));
    else if (known) setBand("nom ok", T("Alle Systeme normal"));
    else {
      setBand(joy ? "nom minor" : "nom", joy ? T("Joystick: {0}", joy.text) : T("Im Menü"));
    }
    var n = faults.filter(function (f) { return f.active; }).length;
    B.log.textContent = T("Fehler {0}", faults.length);
    B.log.className = "logbtn" + (n ? " has" : "");
  }
  function renderLog() {
    var b = $("log");
    b.hidden = !logOpen;
    b.classList.toggle("wide", logOpen === "wpn" && !!lastState && lastState[0]["wpn.count"] > 6);   // zweispaltig
    if (!logOpen) { logSig = ""; return; }
    var keys = logOpen === "keys", guns = logOpen === "wpn", sv = lastState ? lastState[0] : {};
    var sig = JSON.stringify(guns ? [sv["wpn.list"], sv["wpn.preset"]] : keys ? noKey : faults);
    if (sig === logSig) return;   // offen und unverändert: Liste bleibt gescrollt
    logSig = sig;
    var top = b.scrollTop;
    b.innerHTML = "";
    var h = el("div", "lh");
    h.appendChild(el("span", "lbl", guns ? T("Waffen") : keys ? T("Aktionen ohne Taste") : T("Fehlerspeicher")));
    if (guns) {
      h.appendChild(gunsHead(sv)); b.appendChild(h); b.appendChild(U.weaponList(sv)); b.scrollTop = top;
      return;
    }
    if (keys) {
      b.appendChild(h);
      if (noKey.list.length) b.appendChild(el("p", "empty", noKey.hint));
      else b.appendChild(el("p", "empty", T("Alle Aktionen haben eine Taste.")));
      var ul = el("ul", "nkl");
      noKey.list.forEach(function (n) { ul.appendChild(el("li", null, n)); });
      b.appendChild(ul);
      b.scrollTop = top;
      return;
    }
    if (faults.length) {
      var c = el("button", "mini", T("Leeren")); c.type = "button";
      c.addEventListener("click", function () {
        faults = faults.filter(function (f) { return f.active; }); renderLog(); redraw();
      });
      h.appendChild(c);
    }
    b.appendChild(h);
    if (!faults.length) { b.appendChild(el("p", "empty", T("Keine Störungen."))); return; }
    var ol = el("ol");
    faults.forEach(function (f) {
      var li = el("li", f.sev + (f.active ? " active" : " gone"));
      li.appendChild(el("time", null, f.t));
      li.appendChild(el("code", null, f.k === "joy" ? "JOY" : f.k === "hull" ? "HULL" : WARN[f.k][0]));
      li.appendChild(el("span", null, faultText(f) + (f.active ? "" : T(" · behoben"))));
      if (f.k === "joy" && f.id) {
        var x = el("button", "mini", T("Benutze ich nicht mehr")); x.type = "button";
        x.addEventListener("click", function () { SCLive.send({ t: "sc_stick_forget", id: f.id }); });
        li.appendChild(x);
      }
      ol.appendChild(li);
    });
    b.appendChild(ol);
    b.scrollTop = top;
  }

  // ---------- Kurze Meldungen: am Tablet in der Warnleiste, am Handy als Einblendung ----------
  var noteT = 0, msg = null, msgT = 0;
  function redraw() { if (lastState) renderBand(lastState[0], lastState[1]); }
  function notify(title, sub, cls) {
    if (!handy) {
      msg = { text: title + (sub && cls !== "bad" ? " · " + sub : ""), cls: cls };
      clearTimeout(msgT);
      msgT = setTimeout(function () { msg = null; redraw(); }, cls === "bad" ? 5000 : 3500);
      return;
    }
    var n = $("note");
    n.innerHTML = "";
    n.className = "note cham " + (cls || "");
    n.appendChild(el("b", null, title));
    if (sub) n.appendChild(el("span", null, sub));
    void n.offsetWidth;
    n.classList.add("on");
    clearTimeout(noteT);
    noteT = setTimeout(function () { n.classList.remove("on"); }, cls === "bad" ? 5000 : 3500);
  }
  function events(v) {
    if (!prev) return;
    var p = prev;
    var ready = function (x) { return x["qt.spool"] >= 1 && x["qt.state"] !== "traveling"; };
    if (ready(v) && !ready(p)) notify(T("Quantum bereit"), v["qt.dest"] || "");
    if (v["qt.end"] && !p["qt.end"]) {   // vom Hub, nur wenn das Ende sicher ist
      if (v["qt.end"] === "aborted") notify(T("Sprung abgebrochen"), v["qt.end_dist"] == null ? "" : T("noch {0}", F.dist(v["qt.end_dist"])));
      else notify(T("Angekommen"), v["qt.end_dest"] || "");
    }
    if (v["flight.gear"] !== p["flight.gear"] && /ed$/.test(v["flight.gear"] || "")) notify(T("Fahrwerk {0}", GEAR[v["flight.gear"]]));
    if (v["me.armistice"] !== p["me.armistice"] && p["me.armistice"] != null)
      notify(v["me.armistice"] ? T("Waffenruhezone betreten") : T("Waffenruhezone verlassen"));
    if (v["contract.title"] && v["contract.title"] !== p["contract.title"]) notify(T("Neuer Auftrag"), v["contract.title"]);
    else if ((v["contract.done"] || 0) > (p["contract.done"] || 0)) notify(T("Ziel erledigt"), v["contract.goal"] || "");
  }

  // ---------- Kopf ----------
  var STATUS = { live: T("Telemetrie live"), off: T("Telemetrie aus"), wait: T("warte auf das Spiel"), nopass: T("Telemetrie: keine Passphrase"),
    auth: T("Telemetrie: Passphrase abgelehnt"), nodep: T("Telemetrie: Python-Pakete fehlen"), stale: T("Telemetrie: keine Daten") };

  // Zurück zu den anderen SC-Panels: Wahl wie im Panel-Client merken (pick:<spiel>), dann dorthin
  function panelMenu() {
    var old = document.getElementById("pmenu");
    if (old) { old.remove(); return; }
    fetch("/api/games", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
      var g = d.games.filter(function (x) { return x.id === GAME; })[0];
      if (!g || g.panels.length < 2) { countPanels(); return; }   // das letzte eigene ist inzwischen gelöscht
      var m = el("div", "pmenu cham"); m.id = "pmenu";
      (g ? g.panels : []).forEach(function (p) {
        var b = el("button", "mini" + (p.id === PANEL ? " on" : ""), p.title);
        b.type = "button";
        b.addEventListener("click", function () {
          if (p.id === PANEL) { m.remove(); return; }
          try { localStorage.setItem("pick:" + GAME, p.id); localStorage.setItem("game", GAME); } catch (e) {}
          location.href = "/?tasten=1";
        });
        m.appendChild(b);
      });
      document.body.appendChild(m);
    });
  }
  var tabs = null, autoCtx = "", linkSig = "";   // Reiter: einmal gebaut (je Bauform), danach nur umgeschaltet
  function buildTabs() {
    var nav = $("tabs");
    nav.innerHTML = "";
    tabs = { handy: handy, all: [] };
    if (handy) { nav.appendChild(el("b", "htitle", "Cockpit")); return; }   // feste Seite: keine Reiter
    TABS.forEach(function (t) {
      var b = el("button", "tab", t.label);
      b.type = "button";
      // Reiter Flug im Quantumsprung: die Quantum-Ansicht, nicht die Fluginstrumente
      U.tap(b, function () { pinNow(t.id === tabOf(autoCtx) ? autoCtx : t.id); });
      nav.appendChild(b);
      tabs.all.push({ id: t.id, b: b, small: null });
    });
  }
  function renderTop(v, info, page) {
    autoCtx = info.auto;
    if (!tabs || tabs.handy !== handy) buildTabs();
    tabs.all.forEach(function (t) {
      var auto = t.id === tabOf(info.auto);
      t.b.classList.toggle("on", t.id === tabOf(page));
      if (auto && !t.small) t.small = t.b.appendChild(el("small", null, T("erkannt")));
      else if (!auto && t.small) { t.small.remove(); t.small = null; }
    });
    var now = JSON.stringify([handy, !!info.pinned, info.auto, info.ctx === "fuss", v["ship.name"], info.live, info.demo, info.connected,
      info.status, noKey.list.length, morePanels, !!info.pc]);
    if (now === linkSig) return;
    linkSig = now;
    var l = $("link");
    l.innerHTML = "";
    if (info.pinned && !handy) {
      var h = el("button", "hand", T("Von Hand · zurück zu {0}", TABNAME[tabOf(info.auto)] || T("Automatik")));
      h.type = "button";
      h.addEventListener("click", function () { pinNow(autoCtx); });   // Knopf verschwindet dabei: erst beim Loslassen
      l.appendChild(h);
    }
    var s = el(info.demo ? "div" : "button", "ship");
    if (!info.demo) {                            // sonst käme man vom Cockpit zu keinem anderen Spiel
      s.type = "button";
      s.setAttribute("aria-label", T("Spiel wählen"));
      s.addEventListener("click", Games.open);
    }
    s.appendChild(el("b", null, v["ship.name"] && info.ctx !== "fuss" ? v["ship.name"] : "Star Citizen"));
    s.appendChild(el("span", "tm " + (info.live || info.demo ? "live" : ""), info.demo ? T("Beispieldaten") :
      !info.connected ? T("keine Verbindung zum PC") : STATUS[info.status] || info.status));
    l.appendChild(s);
    if (noKey.list.length && !handy && !info.pinned && !info.pc) {   // neben „Von Hand“ ist kein Platz
      var nk = el("button", "mini nk", noKey.list.length === 1 ? T("1 Taste fehlt") : T("{0} Tasten fehlen", noKey.list.length));
      nk.type = "button";
      nk.addEventListener("click", function () { logOpen = logOpen === "keys" ? false : "keys"; logSig = ""; renderLog(); });
      l.appendChild(nk);
    }
    if (!morePanels || info.pc) return;             // die anderen Panels bestehen aus Tasten
    var pb = el("button", "mini", "Panels");
    pb.type = "button";
    pb.addEventListener("click", panelMenu);
    l.appendChild(pb);
  }

  // Entwurfsmaß 1152x800 Pixel: auf kleineren Flächen (Tablet-WebView mit Pixeldichte 1,33 = 866x600 CSS-Pixel)
  // wird die ganze Ansicht verkleinert statt umgebrochen - ein Entwurfspixel ist dort ein Gerätepixel.
  // Handy (Hochformat): Entwurfsmaß 360x640, sonst gleiches Verfahren.
  var handy = false, lastState = null;
  function fit() {
    var was = handy;
    handy = isHandy();
    document.body.classList.toggle("handy", handy);
    var W = handy ? 360 : 1152, H = handy ? 640 : 800;
    var z = Math.min(1, innerWidth / W, innerHeight / H), r = document.documentElement;
    if (was !== handy) unlatch();   // die Handy-Seite zeigt weder „VoIP offen“ noch die Taste
    if (handy) logOpen = false;   // das Fenster gibt es nur am Tablet
    if (was !== handy && lastState) { keysSig = ""; pending = lastState; schedule(); }   // gedreht: neu aufbauen
    r.style.zoom = z < 1 ? z : "";
    r.style.setProperty("--fit-w", z < 1 ? innerWidth / z + "px" : "auto");
    r.style.setProperty("--fit-h", z < 1 ? innerHeight / z + "px" : "100vh");
  }
  fit();
  addEventListener("resize", fit);

  // Solange ein Finger liegt und kurz danach (click der Reiter und Menüs folgt dem pointerup), wird nichts neu gebaut -
  // sonst gehen Tipps und Halten verloren. Der neueste Zustand wird danach nachgeholt. Fehlt ein pointerup (Kachel
  // ausgeblendet, Bildschirm aus), verfällt der Finger nach STALE_MS, damit die Ansicht nie einfriert.
  var STALE_MS = 3000, QUIET_MS = 100;   // click kommt am Tablet rund 7 ms nach dem pointerup
  var fingers = {}, quietUntil = 0, pending = null, flushT = 0;
  function busy() {
    var now = performance.now(), any = false;   // monoton: Uhrsprünge am Tablet stören nicht
    for (var id in fingers) { if (now - fingers[id] > STALE_MS) delete fingers[id]; else any = true; }
    return any || now < quietUntil;
  }
  function flush() {
    clearTimeout(flushT);   // auch beim direkten Aufruf: nur eine Kette
    flushT = 0;
    if (!pending) return;
    // liegt noch ein Finger, meldet sich das Loslassen selbst (lift); der Takt fängt nur verlorene Finger ab
    if (busy()) { flushT = setTimeout(flush, Math.max(16, Object.keys(fingers).length ? 120 : quietUntil - performance.now())); return; }
    now();
  }
  function now() {
    clearTimeout(flushT); flushT = 0;
    var p = pending; pending = null;
    update(p[0], p[1]);
  }
  // Seitenwahl von Hand: sofort zeigen. Nur wenn noch ein anderer Finger liegt (gehaltene Taste), wartet sie wie alles andere.
  function pinNow(ctx) {
    SCLive.pin(ctx);
    busy();   // verfallene Finger aussortieren
    if (pending && Object.keys(fingers).length <= 1) now();
  }
  function schedule() { if (!flushT) flushT = setTimeout(flush, 0); }
  document.addEventListener("pointerdown", function (e) { fingers[e.pointerId] = performance.now(); }, true);
  function lift(e) {
    delete fingers[e.pointerId]; quietUntil = performance.now() + QUIET_MS;
    clearTimeout(flushT); flushT = 0; schedule();
  }
  document.addEventListener("pointerup", lift, true);
  document.addEventListener("pointercancel", lift, true);
  function forget() { fingers = {}; disarm(); schedule(); }
  addEventListener("blur", forget);
  addEventListener("pagehide", forget);
  document.addEventListener("visibilitychange", forget);
  document.addEventListener("contextmenu", function (e) { e.preventDefault(); });   // langes Halten: kein Menü

  buildBand();
  SCStrip.open = function (what) { logOpen = what; logSig = ""; renderLog(); };
  SCCol.build($("col"), fire);
  var lastPage = (function () { try { return localStorage.getItem("sc:page"); } catch (e) { return null; } })() || "flug";
  if (!PAGES[lastPage]) lastPage = "flug";
  // Meldungen, die nur im Log des Spiels stehen (bridge/gamelog.py)
  var NOTES = { hangar_ready: [T("Hangar bereit"), ""], hangar_queue: [T("Warteschlange für den Hangar"), ""],
    qt_blocked: [T("Quantum-Ziel verdeckt"), T("erst woandershin springen")] };
  SCLive.onNote(function (id) {
    if (!Object.prototype.hasOwnProperty.call(NOTES, id)) return;
    notify(NOTES[id][0], NOTES[id][1]); redraw();
  });
  SCLive.onSticks(trackSticks);   // kann sofort aufrufen: erst, wenn oben alles angelegt ist
  SCLive.on(function (v, info) {   // immer der neueste Stand; gezeigt wird, sobald niemand tippt
    pending = lastState = [v, info];
    if (busy()) schedule(); else flush();
  });
  function update(v, info) {
    if (info.ctx !== "standby") {
      var was = lastPage;
      lastPage = info.ctx === "geschuetz" ? "kampf" : info.ctx;   // dessen Tasten sind Buchstaben: ohne Spiel nicht stehen lassen
      if (was !== lastPage) try { localStorage.setItem("sc:page", lastPage); } catch (e) {}
    }
    var page = info.ctx === "standby" ? lastPage : info.ctx;
    trackFaults(v);
    events(v);
    renderTop(v, info, page);
    renderQuest(v);
    if (!handy) { SCCol.render(v, info.ctx === "fuss"); renderBand(v, info); renderLog(); }
    renderStrip(info.ctx, v, info);
    renderKeys(!handy ? page : info.ctx === "fuss" ? "handyfuss" : "handy", v);
    prev = JSON.parse(JSON.stringify(v));
  }
  if (SCLive.isDemo) { document.body.classList.add("demo"); U.demoMenu(); }
})();
