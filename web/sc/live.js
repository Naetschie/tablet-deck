"use strict";
/* Datenschicht der SC-Live-Ansicht: Zustand vom Hub ({"t":"sc"}, docs/star-citizen.md); mit ?demo=<szenario>
   Beispieldaten statt Telemetrie (für Doku-Bilder und zum Ausprobieren ohne Spiel).
   SCLive.on(fn) ruft fn(v, info) bei jeder Änderung; info = {live, status, ctx, auto, pinned, scenario}.
   Kontext: automatisch aus der Telemetrie; eine Wahl von Hand gilt bis zum nächsten automatischen Wechsel. */
(function () {
  var CONTEXTS = [
    { id: "standby", label: T("Bereit") },
    { id: "fuss", label: T("Zu Fuß") },
    { id: "flug", label: T("Flug") },
    { id: "landung", label: T("Start & Landung") },
    { id: "kampf", label: T("Kampf") },
    { id: "geschuetz", label: T("Geschütz") },
    { id: "quantum", label: "Quantum" },
    { id: "industrie", label: T("Industrie") },
    { id: "mining", label: "Mining" },
    { id: "salvage", label: "Salvage" },
    { id: "karte", label: T("Karte") }
  ];
  // vorgemerkt, noch ohne eigene Seite. null = Seite bleibt, wie sie ist (Scannen im Kampf soll nicht
  // auf eine andere Seite springen); sonst die nächstliegende Seite.
  var LATER = { scanning: null, refuel: null, ground: "landung" };
  // Start & Landung in Bodennähe: rein unter LOW_IN, raus erst über LOW_OUT Meter über Grund (sonst springt die
  // Seite an der Grenze hin und her).
  var LOW_IN = 300, LOW_OUT = 600;

  // was = bisherige Seite (für LOW_OUT)
  function detect(v, was) {
    if (v["game.state"] !== "in_game") return "standby";
    if (v["me.move"] === "on_foot" || v["me.move"] === "eva") return "fuss";
    if (v["me.move"] !== "seated") return "standby";
    var op = v["me.op"];
    if (op === "mining" || op === "salvage") return op;   // auch am Boden und am Bedienersitz
    if (v["me.role"] === "gunner") return "geschuetz";
    if (v["ship.type"] === "ground") return LATER.ground;
    if (op === "scanning" || op === "refuel") return LATER[op];
    var qs = v["qt.state"];
    if (op === "quantum_navigation" || qs === "aligning" || qs === "traveling") return "quantum";
    // Gelandet oder Fahrwerk nicht eingefahren: Start & Landung, auch in SCM (das Spiel meldet dort immer "combat")
    var gear = v["flight.gear"];
    if (v["flight.landed"] || gear && gear !== "retracted") return "landung";
    if (op === "combat" || op === "missile" || v["ship.mode"] === "scm") return "kampf";
    var r = v["flight.ralt"];
    return r != null && r < (was === "landung" ? LOW_OUT : LOW_IN) ? "landung" : "flug";
  }

  // ---------- Demo (ohne Spiel): Werte aus einer echten Aufnahme (Constellation, Arena Commander) ----------
  function guns(off, dead) {   // Namen wie aus dem Spiel; off = nicht bereit, dead = ohne Strom
    return ["CF-337 Panther Repeater", "CF-337 Panther Repeater", "M6A Cannon", "M6A Cannon"].map(function (n, i) {
      return [n, i !== dead, i !== off && i !== dead, true]; });
  }
  var BASE = {
    "game.state": "in_game", "game.menu": false, "game.mode": "SC_Default",
    "ship.name": "RSI Constellation Mk V Centaurus", "ship.maker": "RSI",
    "ship.maker_name": "Roberts Space Industries", "ship.type": "spaceship", "ship.health": 1, "ship.lights": false,
    "ship.doors_open": false, "ship.doors_locked": false, "ship.mode": "scm", "ship.spooled": true,
    "pwr.plant": true, "pwr.engines": true, "pwr.weapons": true, "pwr.shields": true, "pwr.emitters": true,
    "pwr.coolers": true, "pwr.life": true, "pwr.gravity": false, "pwr.sensors": true,
    "shield.level": 0.92, "shield.faces": [0.98, 0.9, 0.94, 0.86],
    "warn.pwr": "nominal", "warn.wpn": "nominal", "warn.thr": "nominal", "warn.shld": "nominal", "warn.cool": "nominal",
    "warn.qdrv": "nominal", "warn.radr": "nominal", "warn.prox": "nominal", "warn.hit": "nominal", "warn.misl": "nominal",
    "ifcs.coupled": true, "wpn.lag_pips": false, "ifcs.esp": true, "ifcs.gsafe": true, "ifcs.limiter": true, "ifcs.prox": false,
    "ifcs.gravcomp": true, "ifcs.stability": true, "ifcs.core": true,
    "flight.landed": false, "flight.gear": "retracted", "flight.vtol": "retracted", "flight.speed": 182.4,
    "flight.h2": 0.81, "flight.qf": 0.64, "flight.vs": 0, "flight.heading": 74, "flight.g": 1.2, "flight.boost": 1,
    "flight.boosting": false, "flight.nightvision": false,
    "qt.state": "idle", "qt.spool": 0, "qt.cal": 0,
    "wpn.preset": T("Alle Waffen"), "wpn.gimbals_locked": true, "wpn.ready": 4, "wpn.count": 4, "wpn.list": guns(), "cm.decoy": 48, "cm.noise": 5,
    "me.move": "seated", "me.role": "pilot", "me.op": "flight", "me.health": 1, "me.oxygen": 1, "me.hunger": 0.72,
    "me.thirst": 0.55, "me.pulse": 74, "me.crime": 0, "me.where": ["Stanton", "Crusader", "Orison"],
    "me.armistice": false, "me.law": "Crusader Industries", "env.temp": 21, "env.air": true,
    "contract.title": T("Fracht nach Seraphim Station"), "contract.goal": T("Liefere 12/32 SCU Agricium"),
    "contract.done": 1, "contract.total": 3
  };
  function mix(over) { var o = {}, k; for (k in BASE) o[k] = BASE[k]; for (k in over) o[k] = over[k]; return o; }
  var SCENARIOS = {
    standby: { label: T("Hauptmenü"), v: { "game.state": "front_end", "game.menu": true } },
    fuss: { label: T("Zu Fuß"), v: mix({ "me.earned": 125400, "me.earned_h": 251000, "me.move": "on_foot", "me.role": null, "me.op": null, "me.armistice": true,
      "me.where": ["Stanton", "Crusader", "Orison", "August Dunlow Spaceport"], "me.health": 0.86, "me.oxygen": 1,
      "me.pulse": 92, "me.temp": 36.8, "env.temp": 19, "env.rad": 0.04, "me.drugs": 0 }) },
    flug: { label: T("Reiseflug"), v: mix({ "flight.h2_left": 1080, "flight.qf_jumps": 6, "ship.mode": "navigation", "flight.speed": 642, "flight.alt": 4210,
      "flight.ralt": 3870, "flight.vs": 2.4, "flight.heading": 212, "flight.g": 1 }) },
    mining: { label: "Mining", v: mix({ "ship.mode": "scm", "me.op": "mining", "flight.speed": 12, "flight.alt": 1240,
      "flight.ralt": 38, "flight.vs": 0.2, "flight.heading": 128, "flight.g": 1 }) },
    salvage: { label: "Salvage", v: mix({ "ship.mode": "scm", "me.op": "salvage", "flight.speed": 4, "flight.g": 0 }) },
    landung: { label: T("Landeanflug"), v: mix({ "ship.mode": "navigation", "flight.gear": "deploying", "flight.speed": 34.2,
      "flight.alt": 1420, "flight.ralt": 182, "flight.vs": -6.4, "ship.lights": true, "me.op": "flight" }) },
    kampf: { label: T("Gefecht"), v: mix({ "me.op": "combat", "shield.level": 0.41, "shield.faces": [0.12, 0.66, 0.38, 0.51],
      "ship.health": 0.74, "warn.shld": "major_flashing", "warn.hit": "major_on", "warn.misl": "minor_flashing",
      "warn.wpn": "minor_on", "cm.decoy": 31, "cm.noise": 3, "flight.boost": 0.38, "flight.boosting": true,
      "wpn.ready": 3, "wpn.list": guns(2), "flight.speed": 241.7 }) },
    geschuetz: { label: T("Geschütz"), v: mix({ "me.role": "gunner", "me.op": "combat", "shield.level": 0.41, "shield.faces": [0.12, 0.66, 0.38, 0.51],
      "ship.health": 0.74, "warn.shld": "major_flashing", "warn.hit": "major_on", "wpn.ready": 3, "wpn.list": guns(null, 3),
      "turret.nightvision": false, "flight.speed": 208 }) },
    rundum: { label: T("Rundumschild"), v: mix({ "me.op": "combat", "shield.level": 0.38, "shield.faces": [0.38], "flight.speed": 120 }) },
    quantum: { label: T("Quantumsprung"), v: mix({ "ship.mode": "navigation", "me.op": "quantum_navigation",
      "qt.state": "traveling", "qt.spool": 1, "qt.cal": 1, "qt.dest": "Seraphim Station", "qt.eta": 53,
      "qt.dist": 53 * 334000000, "flight.speed": 334000000,
      "qt.from": "ArcCorp", "qt.total": 42000000000 }) }
  };

  var DEMO = new URLSearchParams(location.search).get("demo") || null;   // "?demo=" ohne Wert = kein Demo
  var state = {}, info = { live: false, status: "off", ctx: "standby", auto: "standby", pinned: null, scenario: DEMO, demo: !!DEMO };
  var subs = [], lastLive = 0;

  // Hersteller-Look: Farben kommen vom Hub (bridge/themes.py MAKERS) über /lib/theme.css?maker=…
  var maker = null, look = 0;
  function loadTheme() {
    var link = document.getElementById("theme"), q = [];
    if (!link) return;
    if (maker) q.push("maker=" + maker);
    if (look) q.push("v=" + look);
    link.onload = emit;   // Hologramm liest die Farbe erst nach dem Laden
    link.href = "/lib/theme.css" + (q.length ? "?" + q.join("&") : "");
  }
  // Der Launcher setzt ein neues Farbschema direkt am Wurzelelement; das ginge dem Hersteller-Look vor.
  window.deckTheme = function () {
    var s = document.documentElement.style;
    ["bg", "s1", "s2", "s3", "line", "tx", "dim", "ac", "acTx", "acSoft", "s1Veil", "bgVeil"].forEach(function (k) { s.removeProperty("--" + k); });
    look++;
    loadTheme();
  };
  function applyMaker(code) {
    if (document.documentElement.getAttribute("data-maker") === "off") return;   // Seite ohne Hersteller-Look
    code = /^[A-Z]{2,5}$/.test(code || "") ? code : null;
    if (code === maker) return;
    maker = code;
    loadTheme();
  }
  var SHIPS = {   // nur fürs Demo: Hersteller zum Durchschalten
    RSI: ["RSI Constellation Mk V Centaurus", "Roberts Space Industries"], DRAK: ["Drake Cutlass Black", "Drake Interplanetary"],
    AEGS: ["Aegis Gladius", "Aegis Dynamics"], ANVL: ["Anvil F7C Hornet Mk II", "Anvil Aerospace"],
    ORIG: ["Origin 400i", "Origin Jumpworks"], CRUS: ["Crusader Mercury Star Runner", "Crusader Industries"],
    MISC: ["MISC Freelancer MAX", "MISC"]
  };
  var demoMaker = (/[?&]maker=([A-Z]{2,5})/.exec(location.search) || [])[1] || "RSI";
  if (!SHIPS[demoMaker]) demoMaker = "RSI";

  function emit() {
    var a = detect(state, info.auto);
    if (a === null) a = /^(fuss|standby|geschuetz)$/.test(info.auto) ? "flug" : info.auto;
    info.auto = a;
    if (info.pinned && info.pinned.from !== info.auto) {   // Kontextwechsel hebt die Handwahl auf
      var fly = /^(flug|quantum)$/;   // die Karte bleibt beim Sprung stehen, dort wandert die Marke
      if (info.pinned.ctx === "karte" && fly.test(info.pinned.from) && fly.test(info.auto)) info.pinned.from = info.auto;
      else info.pinned = null;
    }
    info.ctx = info.pinned ? info.pinned.ctx : info.auto;
    applyMaker(state["ship.name"] && info.ctx !== "fuss" ? state["ship.maker"] : null);
    subs.forEach(function (fn) { fn(state, info); });
  }

  function demo(id) {
    info.live = false; info.status = "demo"; info.scenario = id; info.demo = true;
    state = JSON.parse(JSON.stringify(SCENARIOS[id].v));
    if (state["ship.name"]) {
      state["ship.maker"] = demoMaker; state["ship.name"] = SHIPS[demoMaker][0]; state["ship.maker_name"] = SHIPS[demoMaker][1];
    }
    info.pinned = null;
    emit();
  }

  // Demo lebt: Quantum zählt herunter, Schilde laden nach, Fahrwerk fährt aus
  setInterval(function () {
    if (!DEMO || info.live) return;
    var ch = false;
    if (state["qt.state"] === "traveling" && state["qt.eta"] > 0) {
      state["qt.eta"] = Math.max(0, state["qt.eta"] - 1);
      state["qt.dist"] = state["qt.eta"] * 334000000; ch = true;
      if (!state["qt.eta"]) { state["qt.state"] = "idle"; state["me.op"] = "flight"; state["flight.speed"] = 120;
        state["qt.end"] = "arrived"; state["qt.end_dest"] = state["qt.dest"]; }
    }
    if (state["shield.faces"] && state["pwr.shields"]) {
      state["shield.faces"] = state["shield.faces"].map(function (f) { return Math.min(1, f + 0.004); });
      state["shield.level"] = state["shield.faces"].reduce(function (a, b) { return a + b; }, 0) / state["shield.faces"].length;
      ch = true;
    }
    if (ch) emit();
  }, 1000);

  // Antippen im Demo: so tun, als käme die Rückmeldung aus dem Spiel (mit echter Verzögerung)
  var EFFECTS = {
    v_set_mining_mode: function () { state["me.op"] = "mining"; },
    v_set_salvage_mode: function () { state["me.op"] = "salvage"; },
    v_set_flight_mode: function () { state["me.op"] = "flight"; },
    v_lights: function () { state["ship.lights"] = !state["ship.lights"]; },
    v_power_toggle_shields: function () { state["pwr.shields"] = !state["pwr.shields"]; },
    v_power_toggle_weapons: function () { state["pwr.weapons"] = !state["pwr.weapons"]; },
    v_power_toggle_thrusters: function () { state["pwr.engines"] = !state["pwr.engines"]; },
    v_master_mode_set_nav: function () { state["ship.mode"] = "navigation"; },
    v_master_mode_set_scm: function () { state["ship.mode"] = "scm"; },
    v_weapon_gimbals_state_toggle: function () { state["wpn.gimbals_locked"] = !state["wpn.gimbals_locked"]; },
    v_weapon_pip_toggle_lead_lag: function () { state["wpn.lag_pips"] = !state["wpn.lag_pips"]; },
    v_ifcs_toggle_gforce_safety: function () { state["ifcs.gsafe"] = !state["ifcs.gsafe"]; },
    v_ifcs_vector_decoupling_toggle: function () { state["ifcs.coupled"] = !state["ifcs.coupled"]; },
    v_light_amplification_toggle: function () { state["flight.nightvision"] = !state["flight.nightvision"]; state["turret.nightvision"] = !state["turret.nightvision"]; },
    v_toggle_all_doors: function () { state["ship.doors_open"] = !state["ship.doors_open"]; },
    v_toggle_all_doorlocks: function () { state["ship.doors_locked"] = !state["ship.doors_locked"]; },
    v_weapon_countermeasure_decoy_launch_panic: function () { state["cm.decoy"] = Math.max(0, state["cm.decoy"] - 8); },
    v_shield_raise_level_forward: function () { raise(0); }, v_shield_raise_level_back: function () { raise(1); },
    v_shield_raise_level_left: function () { raise(2); }, v_shield_raise_level_right: function () { raise(3); },
    v_shield_reset_level: function () {
      var f = state["shield.faces"] || [], m = f.reduce(function (a, b) { return a + b; }, 0) / (f.length || 1);
      state["shield.faces"] = f.map(function () { return m; });
    },
    v_toggle_landing_system: function () {
      var up = state["flight.gear"] === "deployed" || state["flight.gear"] === "deploying";
      state["flight.gear"] = up ? "retracting" : "deploying";
      setTimeout(function () { state["flight.gear"] = up ? "retracted" : "deployed"; emit(); }, 5000);
    }
  };

  function raise(i) {   // Demo: eine Seite stärken kostet die anderen etwas
    var f = state["shield.faces"]; if (!f || f[i] == null) return;
    state["shield.faces"] = f.map(function (x, j) { return j === i ? Math.min(1, x + 0.18) : Math.max(0, x - 0.06); });
  }

  function press(action) {
    if (!DEMO || info.live) return;   // nur Beispieldaten: so tun, als käme die Rückmeldung aus dem Spiel
    var fx = EFFECTS[action];
    if (fx) setTimeout(function () { fx(); emit(); }, 350);
  }

  // ---------- Live über den Hub ----------
  // Eine Verbindung für alles: Panel anmelden (vor jeder Taste), Telemetrie abonnieren, Tasten senden.
  var ws = null, panelMsg = null, webVer = null;
  function send(o) {   // true = an den Hub übergeben
    if (!ws || ws.readyState !== 1) return false;
    ws.send(JSON.stringify(o));
    return true;
  }
  var openSubs = [], actSubs = [], dropSubs = [], stickSubs = [], sticks = null, noteSubs = [], mapSubs = [];
  var keepOk = false, byHand = /[?&]tasten=1/.test(location.search);   // keepOk: web/merken/ ist erlaubt; byHand: Cockpit selbst gewählt
  function otherGame(g) {   // anderes Spiel läuft: dessen Seite zeigen (Gemerktes, web/merken/, oder Panel)
    if (!g || g.id === "star-citizen" || !keepOk && !(g.panels && g.panels.length)) return;
    try { localStorage.setItem("game", g.id); } catch (e) {}
    location.href = "/";
  }
  if (!DEMO) Games.start({ send: send, keys: true });       // das Cockpit gehört zu den Tasten-Panels
  function connect() {
    try { ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws"); }
    catch (e) { setTimeout(connect, 3000); return; }
    ws.onopen = function () {
      if (panelMsg) send(panelMsg);
      send({ t: "sc_sub" });
      info.connected = true; emit();
      openSubs.forEach(function (fn) { fn(); });   // z. B. Belegung neu laden (kann sich im Spiel geändert haben)
    };
    ws.onmessage = function (ev) {
      var m = JSON.parse(ev.data);
      if (!DEMO && Games.on(m)) return;
      if (m.t === "released") { dropSubs.forEach(function (fn) { fn(); }); return; }
      if (m.t === "profiles") { openSubs.forEach(function (fn) { fn(); }); return; }   // Belegung im Spiel geändert
      if (m.t === "sc_look") { look++; loadTheme(); return; }   // Hersteller-Look im Editor umgeschaltet
      if (m.t === "sc_sticks") { if (!DEMO) { sticks = m; stickSubs.forEach(function (fn) { fn(m); }); } return; }   // fehlende Joysticks
      if (m.t === "sc_note") { if (!DEMO) noteSubs.forEach(function (fn) { fn(m.id); }); return; }   // Meldung aus Game.log
      if (m.t === "sc_map") { mapSubs.forEach(function (fn) { fn(m); }); return; }   // Systemkarte
      if (m.t === "sc_act") { actSubs.forEach(function (fn) { fn(m.id, m.status); }); return; }
      if (m.t === "hello") {   // Web-Dateien geändert (Update, Hub neu gestartet): neu laden
        if (m.web && webVer && m.web !== webVer) { location.reload(); return; }
        webVer = m.web || webVer;
        if (m.keep != null) keepOk = m.keep;
        info.pc = !!m.pc;                            // Fenster am PC: nur Anzeige, der Hub nimmt keine Taste an
        if (!DEMO) gameNote(m.view ? null : m.game, keepOk);
        otherGame(m.view || m.game || (DEMO || byHand ? null : m.last));   // während einer Trennung gewechselt; ohne Spiel: das zuletzt gespielte
      } else if (m.t === "view") {   // am Tablet gewählt (games.js)
        if (!DEMO) gameNote(m.view ? null : m.game, keepOk);
        otherGame(m.view || m.game || m.last);
      } else if (m.t === "game") {
        if (!DEMO) gameNote(m.game, keepOk);
        otherGame(m.game);
      }
      if (m.t !== "sc" || DEMO) return;   // Demo: Beispieldaten bleiben, auch wenn das Spiel läuft
      info.status = m.status;
      if (m.status === "live") {
        if (!info.live) info.pinned = null;
        info.live = true; state = m.v || {}; emit();
      } else {
        info.live = false;
        if (DEMO) { if (info.status !== "demo") demo(info.scenario); return; }
        state = m.v || {};   // wait/stale/auth/nopass: letzte Werte bleiben, off leert
        emit();
      }
    };
    ws.onclose = function () {
      info.connected = false; info.live = false;
      dropSubs.forEach(function (fn) { fn(); });
      if (!DEMO) info.status = "off";   // nach dem Neuverbinden gilt der alte Stand erst wieder mit neuen Daten
      if (DEMO) demo(info.scenario); else emit();
      setTimeout(connect, 2000);
    };
    ws.onerror = function () { try { ws.close(); } catch (e) {} };
  }

  window.SCLive = {
    contexts: CONTEXTS, scenarios: SCENARIOS,
    on: function (fn) { subs.push(fn); fn(state, info); },
    pin: function (ctx) { info.pinned = ctx === info.auto ? null : { ctx: ctx, from: info.auto }; emit(); },
    demo: demo, press: press, detect: detect, makers: SHIPS, send: send, isDemo: !!DEMO,
    onAct: function (fn) { actSubs.push(fn); },   // Ergebnis einer Aktion über die Schnittstelle des Spiels
    onSticks: function (fn) { stickSubs.push(fn); if (sticks) fn(sticks); },   // Antwort kann vor sc.js da sein
    onNote: function (fn) { noteSubs.push(fn); },
    onMap: function (fn) { mapSubs.push(fn); },
    onDrop: function (fn) { dropSubs.push(fn); },   // Hub hat alle gehaltenen Tasten losgelassen (auch bei Trennung)
    onOpen: function (fn) {   // steht die Verbindung schon (sc.js lud langsamer), sofort: sonst bliebe die Belegung ungeladen
      openSubs.push(fn);
      if (ws && ws.readyState === 1) fn();
    },
    panel: function (game, panel) { panelMsg = { t: "panel", game: game, panel: panel }; send(panelMsg); },
    demoMaker: function (code) { demoMaker = code; if (!info.live) demo(info.scenario); },
    maker: function () { return maker; }
  };
  if (DEMO) demo(SCENARIOS[DEMO] ? DEMO : "kampf"); else emit();
  connect();
})();
