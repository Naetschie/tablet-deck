"use strict";
// Editor am PC im Browser: Verbindung, Spiel-/Panelwahl, Speichern, Dialog „Automatisch erzeugen“ und Reiter.
// Zugang nur mit Token aus dem Taskleisten-Symbol (#k=…). Der Panel-Baukasten selbst liegt in panel.js,
// der Reiter „Dashboards“ in dash.js.
(function () {
  var token = (location.hash.match(/k=([A-Za-z0-9_-]+)/) || [])[1];
  var ws = null, layout = null, saved = "", pendingSave = null, keyNames = [];
  var games = [], cur = { game: null, panel: null };   // Spiel/Panel im Editor
  var isNew = false;   // aktuelles Panel ist ein noch nie gespeicherter Entwurf
  var asking = false, copying = false;   // Rückfrage „Kopie bearbeiten?“ offen / Kopie wird angelegt
  var BUNDLED_PREFIX = "std--";          // wie bridge/profiles.py: mitgelieferte Panels (panels/) sind schreibgeschützt
  var LOCK = "\u{1F512} ";
  var actionsFor = null;   // Spiel, für das die Palette (Spielaktionen) geladen wurde
  var langSwitch = false;   // Sprache wird gerade umgestellt: Neuladen ohne Rückfrage
  var $ = function (id) { return document.getElementById(id); };

  // ---------------------------------------------------------------- Verbindung
  function status(text, cls) { var s = $("status"); s.textContent = text; s.className = cls || ""; }
  function send(o) { if (ws && ws.readyState === 1) ws.send(JSON.stringify(o)); }
  // Das Layout gehört dem Baukasten (er ändert es an Ort und Stelle); hier wird nur getauscht
  function setLayout(l) {
    layout = l;
    if (l) PanelEditor.load(l); else PanelEditor.clear();
  }

  function connect() {
    if (!token) { status(T("Kein Zugangstoken – Editor über das Taskleisten-Symbol öffnen."), "err"); return; }
    ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/edit");
    ws.onopen = function () {
      actionsFor = null;
      ws.send(JSON.stringify({ t: "auth", k: token })); ws.send(JSON.stringify({ t: "games" }));
      DashEditor.onOpen();
      MapsEditor.onOpen();
      MacrosEditor.onOpen();
      LayoutEditor.onOpen();
    };
    ws.onmessage = function (ev) {
      var m = JSON.parse(ev.data);
      if (DashEditor.onMessage(m)) return;      // dash_* und deren Fehler: Reiter „Dashboards“ (dash.js)
      if (MapsEditor.onMessage(m)) return;      // maps_* und deren Fehler: Reiter „Karten“ (maps.js)
      if (LayoutEditor.onMessage(m)) return;    // fields* und deren Fehler: Reiter „Layout“ (layouts.js)
      if (MacrosEditor.onMessage(m)) return;    // macros* und deren Fehler: Reiter „Makros“ (macros.js)
      if (KoopEditor.onMessage(m)) return;      // koop* und deren Fehler: Einstellungen, „Mit Freunden teilen“ (koop.js)
      if (PanelEditor.onMessage(m)) return;     // actions und dessen Fehler: Palette (panel.js)
      if (m.t === "language") { location.reload(); return; }
      if (m.t === "games") {
        games = m.games;
        if (!cur.game) {
          var g = games.filter(function (x) { return x.id === m.current && x.panels.length; })[0] ||
            games.filter(function (x) { return x.panels.length; })[0];
          if (g) cur = { game: g.id, panel: g.panels[0].id };
        }
        renderSelects();
        get();
      } else if (m.t === "layout") {
        keyNames = m.keys;
        PanelEditor.setKeys(m.keys, m.media);
        var dl = $("keyNames"); dl.innerHTML = "";
        keyNames.forEach(function (k) { var o = document.createElement("option"); o.value = k; dl.appendChild(o); });
        var other = m.game !== cur.game || m.panel !== cur.panel;
        if (other && isDirty()) { status(T("Panel nicht gefunden – Änderungen bleiben erhalten, Speichern legt es neu an"), "err"); return; }
        if (!layout || !isDirty() || other) {
          cur = { game: m.game, panel: m.panel }; isNew = false;
          saved = JSON.stringify(m.layout);
          setLayout(m.layout);
          renderSelects(); syncFields(); status(T("Geladen"), "ok");
        }
      } else if (m.t === "created" || m.t === "deleted") {
        copying = false;
        games = m.games;
        if (m.t === "created") cur = { game: m.game, panel: m.panel };
        else { var g2 = games.filter(function (x) { return x.id === cur.game; })[0]; cur.panel = g2 && g2.panels[0] ? g2.panels[0].id : null; }
        saved = ""; setLayout(null); syncFields(); renderSelects();
        if (cur.panel) get(); else status(T("Noch kein Panel – mit „+ Panel“ anlegen"), "");
      } else if (m.t === "templates") {
        genTemplates(m);
      } else if (m.t === "draft") {
        genDraft(m);
      } else if (m.t === "saved") {
        saved = pendingSave; pendingSave = null;
        if (isNew) { isNew = false; send({ t: "games" }); }   // neues Panel in der Auswahl zeigen
        if (isDirty()) changed(); else status(T("Gespeichert – Tablet aktualisiert sich"), "ok");
      } else if (m.t === "devices") {
        devicesShow(m.devices || [], m.themes);
      } else if (m.t === "error" && (m.req === "device_light" || m.req === "device_theme" || m.req === "device_maker")) {
        status(m.msg, "err"); send({ t: "devices" });   // Auswahl wieder auf den echten Stand
      } else if (m.t === "steam_kinds") {
        $("steamKinds").checked = m.on;
        LayoutEditor.refresh();                                      // andere Art, andere Felder
      } else if (m.t === "error" && m.req === "steam_kinds_set") {
        status(m.msg, "err"); send({ t: "steam_kinds" });
      } else if (m.t === "callouts") {
        voiceShow(m);
      } else if (m.t === "error" && (m.req === "callouts_set" || m.req === "callouts_test")) {
        status(m.msg, "err"); send({ t: "callouts" });
      } else if (m.t === "ai_key") {
        aiKeyShow(m);
      } else if (m.t === "bind_status") {
        if (m.game === cur.game) bindStatusShow(m);
      } else if (m.t === "bind_learn") {
        if (m.game === cur.game) learnShow(m);
      } else if (m.t === "web_found") {
        $("genWebAi").disabled = false;
        if (m.game === cur.game) webShow(m);
      } else if (m.t === "web_saved") {
        if (m.game === cur.game) {
          $("genWebOut").innerHTML = "";
          $("genWebOut").appendChild(el("p", { cls: "hint ok", text: T("Als Vorlage gespeichert – jetzt oben auswählen und erzeugen.") }));
          genWantTpl = m.template;
          send({ t: "templates", game: cur.game }); send({ t: "bind_status", game: cur.game });
        }
      } else if (m.t === "ai_prompt") {
        genPromptShow(m);
      } else if (m.t === "error" && /^ai_key_/.test(m.req || "")) {
        aiKeyBusy(false); aiKeyMsg(T("Fehler: {0}", m.msg), "err");
      } else if (m.t === "error" && /^bind_learn/.test(m.req || "")) {
        learnUi("idle"); learnMsg(T("Lernmodus: {0}", m.msg), true);
      } else if (m.t === "error" && /^web_/.test(m.req || "")) {
        $("genWebAi").disabled = false;
        $("genWebOut").innerHTML = ""; $("genWebOut").appendChild(el("p", { cls: "hint warn", text: m.msg }));
      } else if (m.t === "error" && m.req === "language") {
        langSwitch = false; $("langSel").value = T.lang; status(m.msg, "err");
      } else if (m.t === "error" && m.req === "bind_status") {
        $("genBind").textContent = T("Tastenbelegung nicht geprüft: {0}", m.msg); $("genBind").className = "hint warn";
      } else if (m.t === "error" && (m.req === "generate" || m.req === "templates" || m.req === "ai")) {
        if (m.req === "ai") $("genAiRun").disabled = false;
        $("genReport").textContent = T("Fehler: {0}", m.msg);
      } else if (m.t === "error" && m.req === "copy") {
        copying = false;
        if (layout && isBundled()) { setLayout(JSON.parse(saved)); syncFields(); }
        status(T("Kopie nicht angelegt: {0}", m.msg), "err");
      } else if (m.t === "error") {
        pendingSave = null;
        if (m.req === "save" && isNew && m.code === "exists") {
          // Name belegt (z. B. ungültige Datei gleichen Namens): freie id wählen, Entwurf bleibt erhalten
          var taken = {}; taken[cur.panel] = 1;
          (curGame() ? curGame().panels : []).forEach(function (p) { taken[p.id] = 1; });
          cur.panel = uniqueId(cur.panel.slice(0, 36), function (x) { return taken[x]; }).replace(/_/g, "-");
          renderSelects();
          status(T("Name war schon vergeben – als „{0}“ neu benannt. Bitte erneut speichern.", cur.panel), "dirty");
        } else {
          status(T("Nicht gespeichert: {0}", m.msg), "err");
        }
      }
    };
    ws.onclose = function (ev) {
      DashEditor.onClose();
      // laufende KI-Anfrage: Antwort geht verloren - Knopf wieder freigeben
      if ($("genAiRun").disabled) { $("genAiRun").disabled = false; $("genReport").textContent = T("Verbindung unterbrochen – KI-Ergebnis verloren, bitte erneut erzeugen."); }
      if (ev.code === 4001) { status(T("Zugangstoken ungültig (Bridge neu gestartet?) – Editor neu über das Taskleisten-Symbol öffnen."), "err"); return; }
      status(T("Verbindung zur Bridge getrennt – neuer Versuch …"), "err");
      setTimeout(connect, 2000);
    };
  }
  function isDirty() { return layout && JSON.stringify(layout) !== saved; }
  // Mitgelieferte Panels (Präfix std--, nie ein ungespeicherter Entwurf) sind nur ansehbar
  function isBundled() { return !!cur.panel && !isNew && cur.panel.indexOf(BUNDLED_PREFIX) === 0; }
  // Jede Bearbeitung eines mitgelieferten Panels fragt nach einer Kopie (wie im Reiter Dashboards): ja = die Kopie
  // bekommt gleich die Änderung, nein = zurück zum Original. Die Frage läuft verzögert, nicht mitten in einer Mausaktion.
  function askCopy() {
    if (asking || copying) return;
    asking = true;
    setTimeout(function () {
      asking = false;
      if (!layout || !isBundled() || !isDirty()) return;
      if (confirm(T("„{0}“ ist mitgeliefert und schreibgeschützt.\nKopie bearbeiten? (Die Änderung landet in einer eigenen Kopie, das Original bleibt unverändert.)", JSON.parse(saved).title || cur.panel))) {
        copying = true;
        send({ t: "copy", game: cur.game, panel: cur.panel, layout: layout });
        status(T("Lege Kopie an …"), "");
      } else {
        setLayout(JSON.parse(saved)); syncFields(); changed();
      }
    }, 0);
  }
  function changed() {
    if (isBundled()) {
      syncFields();
      if (isDirty()) { status(T("Mitgeliefert – schreibgeschützt"), "dirty"); askCopy(); }
      else status(T("Mitgeliefert – schreibgeschützt"), "");
      return;
    }
    if (document.activeElement !== $("holdMs")) syncFields();
    if (isDirty()) status(T("Ungespeicherte Änderungen"), "dirty"); else status(T("Gespeichert"), "ok");
  }
  // Titel und Haltezeit in der Kopfleiste (nach Laden, Rückgängig usw.)
  function syncFields() {
    $("holdMs").value = layout ? layout.holdMs || 1000 : "";
    $("holdMs").disabled = $("panelTitle").readOnly = isBundled();
    if (document.activeElement !== $("panelTitle")) $("panelTitle").value = layout ? layout.title || "" : "";
  }
  window.addEventListener("beforeunload", function (e) { if (langSwitch) return; if (isDirty() || DashEditor.isDirty() || MapsEditor.isDirty() || MacrosEditor.isDirty()) { e.preventDefault(); e.returnValue = ""; } });

  $("save").onclick = function () {
    if (!layout) return;
    if (isBundled()) { status(T("Mitgeliefert – schreibgeschützt; zum Bearbeiten „Kopie bearbeiten“ wählen"), "err"); return; }
    if (!ws || ws.readyState !== 1) { status(T("Keine Verbindung zur Bridge – nicht gespeichert"), "err"); return; }
    var ph = 0;
    layout.pages.forEach(function (pg) { pg.buttons.forEach(function (b) { if (PanelLib.hasPlaceholder(b)) ph++; }); });
    if (ph && !confirm(T("{0} Taste(n) haben noch Platzhalter-Tasten (Rollen bzw. Bild↑/Bild↓) und senden diese am Tablet wirklich an den PC. Trotzdem speichern?", ph))) return;
    pendingSave = JSON.stringify(layout);   // dieser Stand gilt nach der Bestätigung als gespeichert
    ws.send(JSON.stringify({ t: "save", game: cur.game, panel: cur.panel, layout: layout, new: isNew }));
    status(T("Speichere …"), "");
  };
  $("revert").onclick = function () {
    if (!layout || !saved) return;
    if (isDirty() && !confirm(T("Alle ungespeicherten Änderungen verwerfen?"))) return;
    setLayout(JSON.parse(saved)); syncFields(); changed();
  };
  $("holdMs").onchange = function () { if (!layout) return; layout.holdMs = parseInt(this.value, 10) || 1000; PanelEditor.checkpoint(); changed(); };
  $("panelTitle").oninput = function () { if (!layout) return; layout.title = this.value; changed(); };
  $("panelTitle").onchange = function () { PanelEditor.checkpoint(); };

  // ---------------------------------------------------------------- Spiele und Panels
  function get() { if (cur.game && cur.panel) send({ t: "get", game: cur.game, panel: cur.panel }); }
  function curGame() { return games.filter(function (g) { return g.id === cur.game; })[0]; }
  function leaveOk() { return !isDirty() || confirm(T("Ungespeicherte Änderungen verwerfen?")); }
  function renderSelects() {
    var gs = $("gameSel"), ps = $("panelSel");
    gs.innerHTML = ""; ps.innerHTML = "";
    games.forEach(function (g) {
      gs.appendChild(el("option", { value: g.id, text: g.name + (g.panels.length ? "" : T(" (noch keine Panels)")) }));
    });
    gs.value = cur.game || "";
    var g = curGame();
    (g ? g.panels : []).forEach(function (p) {
      var b = p.origin === "bundled";
      ps.appendChild(el("option", { value: p.id, text: (b ? LOCK : "") + p.title + (b ? T(" (mitgeliefert)") : ""), cls: b ? "bundled" : "" }));
    });
    var panels = (g ? g.panels : []).map(function (p) { return { id: p.id, title: p.title }; });
    if (cur.panel && !(g && g.panels.some(function (p) { return p.id === cur.panel; }))) {
      var t = (layout && layout.title || cur.panel) + T(" (neu, ungespeichert)");
      ps.appendChild(el("option", { value: cur.panel, text: t }));
      panels.push({ id: cur.panel, title: layout && layout.title || cur.panel });
    }
    ps.value = cur.panel || "";
    var bundled = isBundled();
    $("dupPanel").disabled = !cur.panel; $("delPanel").disabled = !cur.panel || bundled;
    $("save").disabled = $("revert").disabled = bundled; $("panelBanner").hidden = !bundled;
    $("dupPanel").textContent = bundled ? T("Kopie bearbeiten") : T("Kopie");
    syncFields();
    PanelEditor.setInfo({ game: g ? g.name : "", panels: panels, panel: cur.panel });
    if (cur.game && cur.game !== actionsFor && ws && ws.readyState === 1) { actionsFor = cur.game; PanelEditor.requestActions(cur.game); }
  }
  $("gameSel").onchange = function () {
    var v = this.value;
    if (!leaveOk()) { this.value = cur.game; return; }
    var g = games.filter(function (x) { return x.id === v; })[0];
    cur = { game: v, panel: g && g.panels[0] ? g.panels[0].id : null };
    saved = ""; setLayout(null); syncFields(); renderSelects();
    if (cur.panel) get(); else status(T("Noch kein Panel – mit „+ Panel“ anlegen"), "");
  };
  $("panelSel").onchange = function () {
    if (!leaveOk()) { this.value = cur.panel; return; }
    cur.panel = this.value; saved = ""; setLayout(null); syncFields(); get();
  };
  function slug(t) {
    return t.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
      .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 36) || "panel";
  }
  function newPanel(copy) {
    if (copy && isBundled()) { copyBundled(); return; }
    if (!cur.game || (copy && !layout) || !leaveOk()) return;
    var title = prompt(copy ? T("Titel der Kopie:") : T("Titel des neuen Panels (z. B. Bergbau):"), copy ? layout.title + " (Kopie)" : "");
    if (!title) return;
    var taken = {}; (curGame() ? curGame().panels : []).forEach(function (p) { taken[p.id] = 1; });
    send({ t: "create", game: cur.game, panel: uniqueId(slug(title), function (x) { return taken[x]; }).replace(/_/g, "-"),
      title: title.slice(0, 40), copy: copy ? cur.game + "/" + cur.panel : null });
  }
  // Kopie eines mitgelieferten Panels: der Hub vergibt den Namen (<name>-eigen); das Original wird nie geändert
  function copyBundled() {
    if (!cur.panel || copying) return;
    copying = true;
    send({ t: "copy", game: cur.game, panel: cur.panel });
    status(T("Lege Kopie an …"), "");
  }
  $("panelBannerCopy").onclick = copyBundled;
  $("newPanel").onclick = function () { newPanel(false); };
  $("dupPanel").onclick = function () { newPanel(true); };
  $("delPanel").onclick = function () {
    if (!cur.panel || isBundled() || !confirm(T("Panel „{0}“ löschen? (landet in profiles/.papierkorb)", layout && layout.title || cur.panel))) return;
    send({ t: "delete", game: cur.game, panel: cur.panel });
  };

  // ---------------------------------------------------------------- Automatisch erzeugen
  var genLast = null, genList = [];
  $("genPanel").onclick = function () {
    if (!cur.game) return;
    $("genReport").innerHTML = ""; $("genTake").disabled = true; genLast = null;
    $("genSource").textContent = T("Vorlagen werden geladen …");
    $("genBind").textContent = T("Tastenbelegung wird gesucht …"); $("genBind").className = "hint";
    learnUi("idle"); learnMsg("", false);
    send({ t: "templates", game: cur.game });
    send({ t: "bind_status", game: cur.game });
    send({ t: "ai_key_status" });
    send({ t: "ai_prompt" });
    $("genDlg").showModal();
  };
  $("genClose").onclick = function () { $("genDlg").close(); };

  // ---------------------------------------------------------------- Einstellungen: KI-Schlüssel
  // Der Schlüssel geht nur zum Hub (Datei secrets/anthropic.key); zurück kommt nur „hinterlegt ja/nein“.
  var aiKeySet = null, aiProvTouched = false;
  function aiProv() { return $("aiProv").value || "anthropic"; }
  // Anbieter wechseln = als aktiv speichern; Schlüsselzustand des gewählten Anbieters zeigen
  $("aiProv").onchange = function () {
    aiProvTouched = true; aiKeyMsg(T("Wird geladen …"));
    send({ t: "ai_settings_set", provider: aiProv() });
  };
  $("aiModel").onchange = function () { send({ t: "ai_settings_set", provider: aiProv(), openai_model: $("aiModel").value.trim() }); };
  function aiKeyMsg(text, cls) { var e = $("aiKeyState"); e.textContent = text; e.className = "hint " + (cls || ""); }
  function aiKeyBusy(b) { ["aiKeySave", "aiKeyCheck", "aiKeyDel"].forEach(function (id) { $(id).disabled = b; }); if (!b) aiKeyButtons(); }
  function aiKeyButtons() { $("aiKeyCheck").disabled = !aiKeySet; $("aiKeyDel").disabled = !aiKeySet; }
  function aiKeyShow(m) {
    // verspätete Antwort für einen anderen Anbieter (schneller Wechsel): nur den Hinweis im Dialog „Automatisch“ nutzen
    // (nur bei offenem Dialog; das Ergebnis eines „Prüfen“ für den vorigen Anbieter geht dabei bewusst verloren)
    var stale = $("setDlg").open && aiProvTouched && m.provider && m.provider !== aiProv();
    var activeSet0 = m.active_set !== undefined ? !!m.active_set : !!m.set;
    if (stale) { $("genAiNoKey").hidden = activeSet0; return; }
    aiKeySet = !!m.set;
    if (m.active) {
      if (!$("setDlg").open || !aiProvTouched) $("aiProv").value = m.provider || m.active;
      if (document.activeElement !== $("aiModel")) $("aiModel").value = m.openai_model || "";
      $("aiModelLab").hidden = $("aiProv").value !== "openai";
      $("aiKeyIn").placeholder = $("aiProv").value === "openai" ? "sk-…" : "sk-ant-…";
    }
    var activeSet = m.active_set !== undefined ? !!m.active_set : aiKeySet;
    $("genAiNoKey").hidden = activeSet;
    $("genAiRun").title = activeSet ? "" : T("Erst unter ⚙ Einstellungen einen API-Schlüssel eintragen");
    aiKeyBusy(false);
    var base = aiKeySet ? T("Schlüssel hinterlegt.") : T("Kein Schlüssel hinterlegt.");
    if (m.check) aiKeyMsg(T("{0} Prüfung: {1}", base, m.check.msg), m.check.ok ? "ok" : "err");
    else if (m.msg) aiKeyMsg(base + " (" + m.msg + ")", aiKeySet ? "ok" : "");
    else aiKeyMsg(base, aiKeySet ? "ok" : "");
  }
  // ---------------------------------------------------------------- Einstellungen: Ansagen (Star Citizen)
  function voiceShow(m) {
    $("voOut").value = m.output; $("voVol").value = m.volume;
    var off = m.output === "off";
    $("voVol").disabled = $("voTest").disabled = off;
    $("voGroups").querySelectorAll("input").forEach(function (x) { x.checked = m.groups.indexOf(x.value) >= 0; x.disabled = off; });
    $("voState").textContent = m.output === "tablet" && !m.tablet ? T("Tablet nicht erreichbar – die Ansagen bleiben stumm. Ist es verbunden, starte die Tablet-App einmal neu.")
      : m.said === false ? T("Ausgabe nicht möglich.") : "";
  }
  function voiceSet(o) { o.t = "callouts_set"; send(o); }
  $("voOut").onchange = function () { voiceSet({ output: $("voOut").value }); };
  $("voVol").onchange = function () { voiceSet({ volume: +$("voVol").value }); };
  $("voTest").onclick = function () { send({ t: "callouts_test" }); };
  $("voGroups").onchange = function () {
    voiceSet({ groups: Array.prototype.map.call($("voGroups").querySelectorAll("input:checked"), function (x) { return x.value; }) });
  };

  // ---------------------------------------------------------------- Einstellungen: Geräte (Light-Modus, Farbschema)
  // Farbschema: Fläche als Auswahl, Akzent als Farbpunkte; wirkt sofort am Gerät
  var themeFocus = null;   // die Liste wird nach jeder Änderung neu gebaut: Tastaturfokus wiederherstellen
  function themeRow(d, themes) {
    var row = el("div", { cls: "theme" }), th = d.theme || {};
    function set(k, v) {
      var t = { surface: th.surface, accent: th.accent }; t[k] = v;
      themeFocus = { id: d.id, sel: k === "surface" ? "select" : ".accents input:checked" };
      row.querySelectorAll("select, input").forEach(function (x) { x.disabled = true; });
      send({ t: "device_theme", id: d.id, theme: t });
    }
    var sel = document.createElement("select");
    sel.setAttribute("aria-label", T("Fläche"));
    themes.surfaces.forEach(function (s) {
      var o = document.createElement("option"); o.value = s.id; o.textContent = s.label; o.selected = s.id === th.surface;
      sel.appendChild(o);
    });
    sel.onchange = function () { set("surface", sel.value); };
    row.appendChild(sel);
    var surf = themes.surfaces.filter(function (s) { return s.id === th.surface; })[0] || themes.surfaces[0];
    var dots = el("div", { cls: "accents" });
    dots.style.background = surf.bg; dots.style.borderColor = surf.line;
    themes.accents.forEach(function (a) {
      var lab = document.createElement("label"); lab.title = a.label; lab.className = "accent";
      var r = document.createElement("input"); r.type = "radio"; r.name = "accent-" + d.id; r.checked = a.id === th.accent;
      r.setAttribute("aria-label", T("Akzent {0}", a.label));
      r.onchange = function () { set("accent", a.id); };
      var dot = document.createElement("span"); dot.style.background = a.color;
      lab.appendChild(r); lab.appendChild(dot); dots.appendChild(lab);
    });
    row.appendChild(dots);
    var mk = document.createElement("input"), ml = document.createElement("label");
    mk.type = "checkbox"; mk.checked = d.maker !== false; ml.className = "inline maker";
    ml.title = T("Cockpit Live färbt Rahmen, Überschriften und Hologramm wie der Hersteller des Schiffs");
    mk.onchange = function () { themeFocus = { id: d.id, sel: ".maker input" }; mk.disabled = true; send({ t: "device_maker", id: d.id, on: mk.checked }); };
    ml.appendChild(mk); ml.appendChild(document.createTextNode(T(" Star Citizen: Herstellerfarben")));
    row.appendChild(ml);
    return row;
  }

  function devicesShow(list, themes) {
    var ul = $("devList"); while (ul.firstChild) ul.removeChild(ul.firstChild);
    list.forEach(function (d) {
      var cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = !!d.light;
      cb.onchange = function () { cb.disabled = true; send({ t: "device_light", id: d.id, on: cb.checked }); };
      var lab = document.createElement("label"); lab.className = "inline"; lab.title = T("Light-Modus");
      lab.appendChild(cb); lab.appendChild(document.createTextNode(" Light"));
      var name = document.createElement("span"); name.className = "name";
      name.textContent = d.name + (d.model && d.model !== d.name ? " (" + d.model + ")" : "");
      var meta = document.createElement("span"); meta.className = "meta";
      meta.textContent = (d.main ? T("Hauptgerät · ") : "") + (d.connected ? T("verbunden") : T("nicht verbunden"));
      var li = document.createElement("li"); li.appendChild(name); li.appendChild(meta); li.appendChild(lab);
      var row = themes ? themeRow(d, themes) : null;
      if (row) li.appendChild(row);
      ul.appendChild(li);
      var foc = row && themeFocus && themeFocus.id === d.id && row.querySelector(themeFocus.sel);
      if (foc) foc.focus();
    });
    themeFocus = null;
    if (!list.length) {
      var e = document.createElement("li"); e.className = "dim";
      e.textContent = T("Noch kein Gerät gekoppelt (Tablet per USB anstecken)."); ul.appendChild(e);
    }
  }

  function openSettings(ai) {                                    // ai: gleich zum Schlüssel springen
    send({ t: "devices" }); send({ t: "callouts" }); send({ t: "steam_kinds" }); KoopEditor.onOpen();
    $("aiKeyIn").value = ""; aiProvTouched = false; aiKeyMsg(T("Wird geladen …")); send({ t: "ai_key_status" });
    if (!$("setDlg").open) $("setDlg").showModal();
    if (ai) $("aiKeyIn").focus();
  }
  $("setBtn").onclick = function () { openSettings(false); };
  $("setPanels").onclick = function () { $("setDlg").close(); showTab("panels"); };
  $("steamKinds").onchange = function () { send({ t: "steam_kinds_set", on: this.checked }); };
  // Sprache: der Hub merkt sie sich; die Seite lädt danach neu, deshalb vorher nach Ungespeichertem fragen
  $("langSel").value = T.lang;
  $("langSel").onchange = function () {
    if (!ws || ws.readyState !== 1) { status(T("Keine Verbindung zur Bridge – nicht gespeichert"), "err"); $("langSel").value = T.lang; return; }
    if ((isDirty() || DashEditor.isDirty() || MapsEditor.isDirty() || MacrosEditor.isDirty()) && !confirm(T("Ungespeicherte Änderungen verwerfen?"))) { $("langSel").value = T.lang; return; }
    langSwitch = true;
    send({ t: "language", lang: $("langSel").value });
  };
  $("genAiSet").onclick = function () { openSettings(true); };
  $("setClose").onclick = function () { $("aiKeyIn").value = ""; $("setDlg").close(); };
  $("setDlg").addEventListener("close", function () { $("aiKeyIn").value = ""; });
  $("aiKeySave").onclick = function () {
    var k = $("aiKeyIn").value.trim();
    var okFmt = aiProv() === "openai" ? /^sk-[A-Za-z0-9_\-]{20,300}$/.test(k) && !/^sk-ant-/.test(k) : /^sk-ant-[A-Za-z0-9_\-]{20,250}$/.test(k);
    if (!okFmt) { aiKeyMsg(aiProv() === "openai" ? T("Das sieht nicht wie ein OpenAI-Schlüssel aus (beginnt mit sk-).") :
      T("Das sieht nicht wie ein Anthropic-API-Schlüssel aus (beginnt mit sk-ant-)."), "err"); return; }
    if (!ws || ws.readyState !== 1) { aiKeyMsg(T("Keine Verbindung zur Bridge."), "err"); return; }
    aiKeyBusy(true); aiKeyMsg(T("Speichere …"));
    send({ t: "ai_key_set", provider: aiProv(), key: k });
    $("aiKeyIn").value = "";
  };
  $("aiKeyIn").addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); $("aiKeySave").click(); } });
  $("aiKeyCheck").onclick = function () { aiKeyBusy(true); aiKeyMsg(T("Prüfe beim Anbieter …")); send({ t: "ai_key_check", provider: aiProv() }); };
  $("aiKeyDel").onclick = function () {
    if (!confirm(T("API-Schlüssel von diesem PC entfernen? „Mit KI erstellen“ geht danach erst wieder mit neuem Schlüssel."))) return;
    aiKeyBusy(true); send({ t: "ai_key_delete", provider: aiProv() });
  };
  // Prompt der KI: fester Teil nur zur Ansicht, änderbarer Teil wird in diesem Browser gemerkt
  var PROMPT_STORE = "td-ai-style-prompt", promptDefault = "";
  function storeGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function storeSet(k, v) { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) { /* egal */ } }
  function genPromptShow(m) {
    promptDefault = m.style || "";
    $("genPromptFixed").textContent = m.fixed || "";
    $("genPromptStyle").maxLength = m.max_style || 4000;
    var own = storeGet(PROMPT_STORE);
    $("genPromptStyle").value = own !== null ? own : promptDefault;
  }
  $("genPromptStyle").addEventListener("input", function () {
    var v = $("genPromptStyle").value;
    storeSet(PROMPT_STORE, v === promptDefault ? null : v);
  });
  $("genPromptReset").onclick = function () { $("genPromptStyle").value = promptDefault; storeSet(PROMPT_STORE, null); };
  // Woher die Tasten kommen (Adapter oder generische Suche in den Spielordnern) und Lernmodus
  function bindStatusShow(m) {
    var cls = m.state === "read" && m.ok ? "ok" : m.state === "recognized" ? "check" : "warn";
    var txt = m.ok ? T("{0} Aktionen mit Taste – {1}", m.count, m.source)
      : T("Achtung: {0}. Erzeugte Tasten haben dann keine Taste (gestrichelt).", m.source);
    $("genBind").textContent = txt; $("genBind").className = "hint " + cls;
    $("genLearnRow").hidden = !!m.adapter;           // Spiele mit eigenem Adapter (Star Citizen) brauchen das nicht
    $("genLearnForget").hidden = !m.learned;
  }
  function learnMsg(t, warn) { var e = $("genLearnMsg"); e.hidden = !t; e.textContent = t || ""; e.className = "hint" + (warn ? " warn" : ""); }
  function learnUi(step) {
    $("genLearn").hidden = step === "wait"; $("genLearnDone").hidden = step !== "wait"; $("genLearnCancel").hidden = step !== "wait";
  }
  function learnShow(m) {
    if (m.step === "started") {
      learnUi("wait");
      learnMsg(T("Jetzt im Spiel eine Taste ändern und die Einstellungen speichern (gern wieder zurückstellen), dann „Fertig“ klicken. ({0} Dateien beobachtet)", m.files));
    } else if (m.step === "done") {
      learnUi("idle");
      learnMsg(m.msg + (m.changed && m.changed.length ? T(" · geändert: {0}", m.changed.join(", ")) : ""), !m.found);
      send({ t: "bind_status", game: cur.game });
    } else if (m.step === "forgotten") {
      learnMsg(T("Gelernte Datei vergessen – es wird wieder automatisch gesucht."), false);
      send({ t: "bind_status", game: cur.game });
    }
  }
  $("genLearn").onclick = function () { learnMsg(T("Merke den Zustand der Spieldateien …"), false); send({ t: "bind_learn_start", game: cur.game }); };
  $("genLearnDone").onclick = function () { learnMsg(T("Suche geänderte Dateien …"), false); send({ t: "bind_learn_done", game: cur.game }); };
  $("genLearnCancel").onclick = function () { learnUi("idle"); learnMsg("", false); };
  $("genLearnForget").onclick = function () { send({ t: "bind_learn_forget", game: cur.game }); };

  // Standardtasten aus dem Netz: suchen -> Vorschau mit Quelle -> speichern
  var genWantTpl = null;
  function webShow(m) {
    var box = $("genWebOut"); box.innerHTML = "";
    var link = el("a", { text: m.title || m.url });
    link.href = m.url; link.target = "_blank"; link.rel = "noopener noreferrer";
    box.appendChild(el("p", { cls: "hint" }, [document.createTextNode(T("{0}: {1} Tasten – ", m.site, m.count)), link]));
    var tb = el("tbody");
    m.rows.forEach(function (r) { tb.appendChild(el("tr", {}, [el("td", { text: r[0] }), el("td", { text: r[1] }), el("td", { cls: "k", text: r[2] })])); });
    box.appendChild(el("table", { cls: "rep" }, [el("thead", {}, [el("tr", {}, [T("Bereich"), T("Aktion"), T("Taste##key")].map(function (h) { return el("th", { text: h }); }))]), tb]));
    if (m.others && m.others.length) box.appendChild(el("p", { cls: "hint", text: T("Weitere Treffer: {0} – bei Bedarf deren Adresse einfügen.", m.others.map(function (o) { return o.title; }).join(" · ")) }));
    box.appendChild(el("div", { cls: "row end" }, [el("button", { id: "genWebSave", text: T("Als Vorlage speichern") })]));
    $("genWebSave").onclick = function () { send({ t: "web_save", game: cur.game }); };
  }
  $("genWebAi").onclick = function () {
    if (!cur.game) return;
    $("genWebAi").disabled = true;   // kostenpflichtig: nicht doppelt
    $("genWebOut").innerHTML = ""; $("genWebOut").appendChild(el("p", { cls: "hint", text: T("KI sucht und liest Seiten, danach Prüfung … (meist 1–3 Minuten)") }));
    send({ t: "web_find", game: cur.game, ai: true });
  };
  $("genWebFind").onclick = function () {
    if (!cur.game) return;
    $("genWebOut").innerHTML = ""; $("genWebOut").appendChild(el("p", { cls: "hint", text: T("Suche und lese die Seite …") }));
    send({ t: "web_find", game: cur.game, url: $("genWebUrl").value.trim() || null });
  };
  function genTplSource() {
    var t = genList.filter(function (x) { return x.id === $("genTpl").value; })[0], s = t && t.source, box = $("genTplSource");
    box.innerHTML = "";
    if (!s) return;
    box.appendChild(document.createTextNode(T("Tasten der Vorlage aus: {0}", s.site || "?") + (s.note ? " (" + s.note + ")" : "") +
      (s.date ? T(", Stand {0}", s.date) : "") + (s.url ? " – " : "")));
    if (s.url && /^https?:\/\//i.test(s.url)) { var a = el("a", { text: T("Quelle") }); a.href = s.url; a.target = "_blank"; a.rel = "noopener noreferrer"; box.appendChild(a); }
  }

  function genOptions() { return { style: $("genStyle").value, skip_device: $("genSkipDev").checked }; }
  function genStyleHint() {
    var t = genList.filter(function (x) { return x.id === $("genTpl").value; })[0];
    $("genStyleHint").textContent = t && !t.semantic ? T("Diese Vorlage hat feste Seiten – die Darstellung gilt nur für neue Vorlagen und „Mit KI erstellen“.") : "";
  }
  $("genStyle").onchange = function () { $("genReport").innerHTML = ""; $("genTake").disabled = true; };
  $("genSkipDev").onchange = $("genStyle").onchange;

  function genTemplates(m) {
    genList = m.templates;
    var sel = $("genTpl"); sel.innerHTML = "";
    $("genRun").disabled = !genList.length;
    $("genAi").open = !genList.length;
    if (!genList.length) {
      $("genSource").textContent = T("Für dieses Spiel gibt es noch keine Vorlage – unten mit KI erstellen.");
      renderGenPages(); return;
    }
    $("genSource").textContent = T("Tasten kommen aus deiner Belegung im Spiel, sonst aus der Vorlage (Rückfall).");
    genList.forEach(function (t) { sel.appendChild(el("option", { value: t.id, text: t.title })); });
    sel.appendChild(el("option", { value: "", text: T("– keine Vorlage: mit KI neu erstellen –") }));
    if (genWantTpl && genList.some(function (x) { return x.id === genWantTpl; })) { sel.value = genWantTpl; genWantTpl = null; }
    renderGenPages(); genStyleHint(); genTplSource();
  }
  function renderGenPages() {
    var box = $("genPages"); box.innerHTML = "";
    var t = genList.filter(function (x) { return x.id === $("genTpl").value; })[0];
    (t ? t.pages : []).forEach(function (p) {
      var c = el("input", { type: "checkbox", value: p.id }); c.checked = true;
      box.appendChild(el("label", { cls: "check" }, [c, document.createTextNode(p.title)]));
    });
  }
  $("genTpl").onchange = function () {
    var none = !$("genTpl").value;   // ganz neu: nur die KI
    $("genRun").disabled = none; if (none) $("genAi").open = true;
    renderGenPages(); genStyleHint(); genTplSource(); $("genReport").innerHTML = ""; $("genTake").disabled = true;
  };
  $("genAiRun").onclick = function () {
    if (!cur.game) return;
    if (!ws || ws.readyState !== 1) { $("genReport").textContent = T("Keine Verbindung zum Hub – bitte erneut versuchen."); return; }
    $("genAiRun").disabled = true;   // kostenpflichtig: nicht doppelt auslösen
    var o = genOptions();
    send({ t: "ai", game: cur.game, hint: $("genHint").value, prompt: $("genPromptStyle").value || null,
      style: o.style, skip_device: o.skip_device });
    $("genReport").textContent = T("KI erstellt die Vorlage … (dauert meist unter einer Minute)");
    $("genTake").disabled = true;
  };
  $("genRun").onclick = function () {
    var tid = $("genTpl").value; if (!tid) return;
    var pages = Array.prototype.filter.call($("genPages").querySelectorAll("input"), function (c) { return c.checked; })
      .map(function (c) { return c.value; });
    if (!pages.length) { $("genReport").textContent = T("Mindestens eine Seite wählen."); return; }
    var o = genOptions();
    send({ t: "generate", game: cur.game, template: tid, pages: pages, style: o.style, skip_device: o.skip_device });
    $("genReport").textContent = T("Erzeuge …");
  };
  function genDraft(m) {
    if (m.template === "ki") $("genAiRun").disabled = false;
    if (m.game !== cur.game || (m.template !== "ki" && m.template !== $("genTpl").value)) return;   // inzwischen andere Vorlage gewählt
    var lay = m.layout, rows = m.report;   // der Hub hat die gewählten Seiten schon gefiltert
    genLast = { layout: lay, template: m.template };
    var ok = rows.filter(function (r) { return r.source === "Belegung"; }).length;
    var miss = rows.filter(function (r) { return r.source === "fehlt"; }).length;
    var gone = rows.filter(function (r) { return r.source === "weggelassen"; }).length;
    rows = rows.filter(function (r) { return r.source !== "weggelassen"; }).concat(
      rows.filter(function (r) { return r.source === "weggelassen"; }));   // Weggelassenes ans Ende
    var box = $("genReport"); box.innerHTML = "";
    box.appendChild(el("p", { cls: "gen-sum", text: T("Quelle: {0} · {1} Tasten: {2} aus deiner Belegung, {3} aus der Vorlage, {4} ohne Taste{5}", m.source, rows.length - gone, ok, rows.length - ok - miss - gone, miss, gone ? T(", {0} weggelassen (Joystick/Gamepad)", gone) : "") }));
    var tb = el("tbody");
    rows.forEach(function (r) {
      var note = r.note || "";
      if (r.source === "fehlt" && r.suggest) note += T("{0}Vorschlag: im Spiel auf {1} legen", note ? " – " : "", r.suggest);
      tb.appendChild(el("tr", { cls: r.source === "fehlt" ? "fehlt" : r.source === "weggelassen" ? "weg" : "" }, [
        el("td", { text: r.page }), el("td", { text: r.label }), el("td", { cls: "k", text: r.key || "–" }),
        el("td", { text: T(r.source) }), el("td", { text: note })]));
    });
    var head = el("tr", {}, [T("Seite"), T("Taste"), T("Kürzel"), T("Quelle"), T("Hinweis")].map(function (h) { return el("th", { text: h }); }));
    box.appendChild(el("table", { cls: "rep" }, [el("thead", {}, [head]), tb]));
    $("genTake").disabled = !lay.pages.length;
  }
  $("genTake").onclick = function () {
    if (!genLast || !leaveOk()) return;
    var panels = curGame() ? curGame().panels : [], taken = {}, titles = {};
    panels.forEach(function (p) { taken[p.id] = 1; titles[p.title] = 1; });
    var base = (genLast.layout.title || (genLast.template === "ki" ? T("KI-Panel") : genLast.template)).slice(0, 36);
    var id = uniqueId(slug(base), function (x) { return taken[x]; }).replace(/_/g, "-");
    var t = base, n = 2;
    while (titles[t]) t = base + " " + (n++);
    genLast.layout.title = t;
    cur.panel = id; saved = ""; isNew = true;
    setLayout(genLast.layout);      // der Entwurf öffnet sich im Baukasten
    $("genDlg").close();
    renderSelects(); syncFields();
    status(T("Entwurf „{0}“ – noch nicht gespeichert. Anpassen, dann Speichern legt das Panel an.", t), "dirty");
  };

  // ---------------------------------------------------------------- Hilfen
  function el(tag, props, children) {
    var e = document.createElement(tag);
    for (var k in props || {}) {
      if (k === "text") e.textContent = props[k];
      else if (k === "cls") e.className = props[k];
      else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), props[k]);
      else e.setAttribute(k, props[k]);
    }
    (children || []).forEach(function (c) { if (c) e.appendChild(c); });
    return e;
  }
  function uniqueId(base, taken) { var i = 1, id = base; while (taken(id)) id = base + "_" + (++i); return id; }

  // ---------------------------------------------------------------- Reiter Panels / Dashboards / Karten / Makros
  // Der Panel-Editor bleibt beim Wechsel unverändert (nur ausgeblendet)
  var tab = "";                                      // noch keiner, sonst bliebe nach F5 der falsche markiert
  function showTab(name) {
    if (name === tab) return;
    if (tab === "dash" && !DashEditor.canLeave()) return;     // ungespeicherte Änderungen: nachfragen
    if (tab === "maps" && !MapsEditor.canLeave()) return;
    if (tab === "macros" && !MacrosEditor.canLeave()) return;
    var dash = name === "dash", maps = name === "maps", macros = name === "macros", lay = name === "layout", panels = !dash && !maps && !macros && !lay;
    tab = panels ? "panels" : name;
    $("viewPanels").hidden = !panels; $("toolbar").hidden = !panels; $("panelTools").hidden = !panels;
    $("viewDash").hidden = !dash; $("dashToolbar").hidden = !dash;
    $("viewMaps").hidden = !maps; $("viewMacros").hidden = !macros; $("viewLayout").hidden = !lay;
    $("tabBtnPanels").hidden = !panels && !isDirty(); $("tabBtnPanels").className = panels ? "on" : "";       // selten gebraucht: über die Einstellungen, in der Leiste nur, solange offen oder ungespeichert
    $("tabBtnDash").className = dash ? "on" : "";
    $("tabBtnMaps").className = maps ? "on" : ""; $("tabBtnMacros").className = macros ? "on" : ""; $("tabBtnLayout").className = lay ? "on" : "";
    document.body.setAttribute("data-tab", tab);   // CSS: Hinweise des Panel-Reiters nur dort zeigen
    try { sessionStorage.setItem("editorTab", tab); } catch (e) { /* ohne Speicher: beim Laden wieder „Layout“ */ }
    PanelEditor.deactivate(); DashEditor.deactivate(); MapsEditor.deactivate(); MacrosEditor.deactivate(); LayoutEditor.deactivate();
    if (dash) DashEditor.activate();
    else if (maps) { status("", ""); MapsEditor.activate(); }
    else if (macros) { status("", ""); MacrosEditor.activate(); }
    else if (lay) { status("", ""); LayoutEditor.activate(); }
    else { PanelEditor.activate(); if (layout) changed(); else status("", ""); }
  }
  Array.prototype.forEach.call($("mainTabs").querySelectorAll("button"), function (bt) {
    bt.onclick = function () { PanelEditor.stopCapture(); showTab(bt.getAttribute("data-tab")); };
  });

  // Strg+S speichert
  document.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key === "s") {
      e.preventDefault();
      if (tab === "dash") DashEditor.save(); else if (tab === "maps") MapsEditor.save();
      else if (tab === "macros") MacrosEditor.save(); else if (tab === "panels") $("save").click();      // „Layout“ speichert von selbst
    }
  });
  PanelEditor.init({ send: send, status: status, changed: changed });
  DashEditor.init({ send: send, status: status, isOpen: function () { return !!ws && ws.readyState === 1; } });
  MapsEditor.init({ send: send, status: status, isOpen: function () { return !!ws && ws.readyState === 1; } });
  MacrosEditor.init({ send: send, status: status, isOpen: function () { return !!ws && ws.readyState === 1; } });
  KoopEditor.init({ send: send, status: status, games: function () { return games; }, game: function () { return cur.game; } });
  LayoutEditor.init({ send: send, status: status, isOpen: function () { return !!ws && ws.readyState === 1; } });
  PanelEditor.activate();
  connect();
  var t0 = "";
  try { t0 = sessionStorage.getItem("editorTab"); } catch (e) { /* egal */ }
  showTab(/^(dash|maps|macros|panels)$/.test(t0) ? t0 : "layout");
  var from = (location.hash.match(/[#&]tab=(macros|layout|panels)\b/) || [])[1];
  if (from) {                                        // vom Tablet aus geöffnet: „+ Neu“ bei Makros, „Am PC einstellen“ beim Layout
    if (from !== "panels") (from === "macros" ? MacrosEditor : LayoutEditor).preset((location.hash.match(/&game=([a-z0-9-]*)/) || [])[1] || "");
    showTab(from);
    history.replaceState(null, "", location.hash.replace(/&tab=.*$/, ""));    // F5 bleibt danach im gewählten Reiter
  }
})();
