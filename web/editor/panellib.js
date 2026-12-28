"use strict";
// Reine Logik des Panel-Baukastens (ohne DOM): Bausteine, Spielaktionen aus der Palette, Einfügen an Zellen,
// freie Zellen finden, automatische Seite -> freie Seite, Ausrichten in Zellen, gemeinsame Felder bei Mehrfachauswahl.
// Panel-Tasten haben ein Feld `group` (= Überschrift auf automatischen Seiten), KEINE Editor-Gruppe: darum
// rechnet der Kern (core.js) hier nur mit Elementen {id, x, y, w, h} ohne group (toItems/applyItems).
// Browser: window.PanelLib, Node: module.exports (Tests: tests/js/panellib.test.js).
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./core.js"));
  else root.PanelLib = factory(root.EditorCore);
})(typeof self !== "undefined" ? self : this, function (Core) {
  var MAX_COLS = 24, MAX_ROWS = 16, DEF_COLS = 12, DEF_ROWS = 8;   // wie bridge/layout.py (GRID_COLS/ROWS)
  var ZONES = ["front", "back", "left", "right", "top", "bottom", "reset"];
  // Platzhaltertasten der Bausteine (gültig nach layout.py, im Spiel kaum belegt) - der Nutzer trägt die echte ein
  var PLACEHOLDER = { states: "SCROLLLOCK", up: "PGUP", down: "PGDN", open: "https://example.org/" };

  var BLOCKS = [
    { kind: "key", label: T("Taste"), hint: T("Drücken sendet eine Taste"), w: 2, h: 1 },
    { kind: "states", label: T("Mehrfach-Schalter"), hint: T("Jeder Tipp schaltet weiter (2–6 Zustände)"), w: 2, h: 1 },
    { kind: "slider", label: T("Regler"), hint: T("Ziehen sendet mehr / weniger"), w: 4, h: 1 },
    { kind: "page", label: T("Seiten-Link"), hint: T("Wechselt am Tablet die Seite"), w: 2, h: 1 },
    { kind: "macro", label: T("Makro-Taste"), hint: T("Mehrere Schritte nacheinander"), w: 2, h: 1 },
    { kind: "frame", label: T("Bereich (Rahmen)"), hint: T("Rahmen mit Titel hinter Tasten (nur freie Seiten)"), w: 8, h: 6, free: true },
    { kind: "text", label: T("Beschriftung"), hint: T("Text ohne Funktion (nur freie Seiten)"), w: 4, h: 1, free: true }
  ];

  function copy(o) { return JSON.parse(JSON.stringify(o)); }
  function cols(p) { return p.cols || DEF_COLS; }
  function rows(p) { return p.rows || DEF_ROWS; }

  // ---------------------------------------------------------------- IDs
  function allIds(layout) {
    var ids = Object.create(null);
    layout.pages.forEach(function (p) { p.buttons.forEach(function (b) { ids[b.id] = true; }); });
    return ids;
  }
  function uniqueId(base, taken) {
    var id = base, i = 1;
    while (taken[id]) id = base + "_" + (++i);
    return id;
  }
  function uniquePageId(layout, base) {
    var t = Object.create(null);
    layout.pages.forEach(function (p) { t[p.id] = true; });
    return uniqueId(base || "seite", t);
  }

  // ---------------------------------------------------------------- Bausteine und Aktionen
  function blockSize(kind, page) {
    var b = BLOCKS.filter(function (x) { return x.kind === kind; })[0] || BLOCKS[0];
    return { w: Math.min(b.w, cols(page || {})), h: b.h };
  }

  // Neuer Baustein als gültige Taste (nach layout.py). Lage setzt addButton.
  function newBlock(kind, layout, page) {
    var id = uniqueId((page ? page.id : "seite") + "_" + (kind === "key" ? "taste" : kind), allIds(layout));
    var b = { id: id, label: T("NEU"), mode: "tap" };
    if (kind === "frame") return { kind: "frame", id: id, label: T("BEREICH") };
    if (kind === "text") return { kind: "text", id: id, label: "Text", align: "left", size: "m" };
    if (kind === "states") { b.label = T("SCHALTER"); b.key = PLACEHOLDER.states; b.states = [{ label: T("AUS") }, { label: T("AN") }]; }
    else if (kind === "slider") { b.label = T("REGLER"); b.slider = { up: PLACEHOLDER.up, down: PLACEHOLDER.down, steps: 10 }; }
    else if (kind === "page") {
      var other = layout.pages.filter(function (x) { return x !== page; })[0] || page;
      b = { id: id, label: T("SEITE"), page: other ? other.id : "" };
    } else if (kind === "macro") { b.label = T("MAKRO"); b.macro = [{ wait: 200 }]; }
    return b;
  }

  // Taste mit Platzhaltertaste (Baustein noch nicht fertig belegt)
  function hasPlaceholder(b) {
    if (b.open === PLACEHOLDER.open) return true;
    if (b.slider) return b.slider.up === PLACEHOLDER.up && b.slider.down === PLACEHOLDER.down;
    return !!b.states && b.key === PLACEHOLDER.states;
  }

  // Palette-Eintrag (Hub: actions) -> neue Taste mit eindeutiger ID, ohne Lagefelder
  function buttonFromAction(entry, layout, page) {
    var b = copy(entry.button || {});
    ["x", "y", "w", "h", "zone", "wide"].forEach(function (k) { delete b[k]; });
    if (page && page.type === "shield") delete b.group;
    else if (entry.group && !b.group) b.group = entry.group;
    b.id = uniqueId(b.id || "taste", allIds(layout));
    return b;
  }
  function actionName(b) { return b.sc || b.action || ""; }

  // Welche Aktionen/IDs hat das Panel schon? (für die Kennzeichnung in der Palette)
  function presentSet(layout) {
    var s = { actions: Object.create(null), ids: allIds(layout) };
    layout.pages.forEach(function (p) { p.buttons.forEach(function (b) { if (actionName(b)) s.actions[actionName(b)] = true; }); });
    return s;
  }
  function isPresent(entry, present) {
    var a = entry.action || actionName(entry.button || {});
    return a ? !!present.actions[a] : !!present.ids[(entry.button || {}).id];
  }

  // Palette filtern: Suchtext in Beschriftung, Aktion, Taste, Überschrift, Seite. Leere Seiten/Vorlagen entfallen.
  function filterActions(templates, query) {
    var q = String(query || "").trim().toLowerCase();
    if (!q) return templates;
    var out = [];
    templates.forEach(function (t) {
      var pages = [];
      t.pages.forEach(function (p) {
        var acts = p.actions.filter(function (a) {
          return [a.button.label, a.action, a.key, a.group, p.title, t.title].join("\n").toLowerCase().indexOf(q) >= 0;
        });
        if (acts.length) pages.push({ id: p.id, title: p.title, actions: acts });
      });
      if (pages.length) out.push({ id: t.id, title: t.title, pages: pages });
    });
    return out;
  }

  // ---------------------------------------------------------------- Zellen
  function hits(a, x, y, w, h) { return x < a.x + a.w && a.x < x + w && y < a.y + a.h && a.y < y + h; }
  // Hat eine Lage im Raster (Zonen der Schiffsansicht nicht)
  function isPlaced(b) { return typeof b.x === "number" && typeof b.y === "number"; }
  // Belegt Zellen (Rahmen liegen hinter den Tasten und zählen nicht)
  function isSolid(b) { return isPlaced(b) && b.kind !== "frame"; }
  function isDecor(b) { return !!b.kind; }
  // Elemente, die ganz in einem Rahmen liegen (wandern mit, wenn der Rahmen verschoben wird)
  function insideFrame(page, f) {
    return page.buttons.filter(function (b) {
      if (b.id === f.id || !isPlaced(b)) return false;
      if (b.kind === "frame" && b.x === f.x && b.y === f.y && b.w === f.w && b.h === f.h) return false;
      return b.x >= f.x && b.y >= f.y && b.x + b.w <= f.x + f.w && b.y + b.h <= f.y + f.h;
    }).map(function (b) { return b.id; });
  }

  function overlapSet(page) {
    var s = Object.create(null), solid = page.buttons.filter(isSolid);
    solid.forEach(function (a, i) {
      solid.forEach(function (b, j) { if (i < j && hits(a, b.x, b.y, b.w, b.h)) { s[a.id] = true; s[b.id] = true; } });
    });
    return s;
  }

  // Erste freie Stelle (zeilenweise) für w x h; null, wenn nichts frei ist. ignore: ID, die nicht zählt.
  function freeSpot(page, w, h, ignore) {
    var c = cols(page), r = rows(page);
    for (var y = 0; y + h <= r; y++) for (var x = 0; x + w <= c; x++) {
      if (!page.buttons.some(function (b) { return b.id !== ignore && isSolid(b) && hits(b, x, y, w, h); })) return { x: x, y: y };
    }
    return null;
  }

  // Freie Stelle, die der Zielzelle am nächsten liegt; null, wenn nichts frei ist.
  function nearestFree(page, w, h, tx, ty, ignore) {
    var c = cols(page), r = rows(page), best = null, bd = Infinity;
    for (var y = 0; y + h <= r; y++) for (var x = 0; x + w <= c; x++) {
      var d = (x - tx) * (x - tx) + (y - ty) * (y - ty);
      if (d >= bd) continue;
      if (!page.buttons.some(function (b) { return b.id !== ignore && isSolid(b) && hits(b, x, y, w, h); })) { best = { x: x, y: y }; bd = d; }
    }
    return best;
  }

  // Zelle unter einem Punkt. box = {left, top, width, height} der Rasterfläche, gap = Abstand der Zellen (px).
  function cellAt(box, gap, c, r, px, py) {
    var cw = (box.width - gap * (c - 1)) / c + gap, ch = (box.height - gap * (r - 1)) / r + gap;
    return {
      x: Math.max(0, Math.min(c - 1, Math.floor((px - box.left) / cw))),
      y: Math.max(0, Math.min(r - 1, Math.floor((py - box.top) / ch))),
      fx: (px - box.left) / cw, fy: (py - box.top) / ch   // in Zellen, nicht begrenzt (Rahmenauswahl)
    };
  }
  // Zellenbreite/-höhe samt Abstand (Pixel pro Zellschritt)
  function cellStep(box, gap, c, r) {
    return { x: (box.width - gap * (c - 1)) / c + gap, y: (box.height - gap * (r - 1)) / r + gap };
  }

  // ---------------------------------------------------------------- Einfügen
  function unusedZone(page) {
    var used = Object.create(null);
    page.buttons.forEach(function (b) { used[b.zone] = true; });
    return ZONES.filter(function (z) { return !used[z]; })[0] || "front";
  }

  // Taste auf freier Seite platzieren: Zielzelle at {x,y} (nächste freie Stelle) bzw. erste freie Stelle; ist nichts
  // frei, wachsen die Zeilen (bis 12), zuletzt wird überlappend gesetzt. Ergebnis {overlap: bool}.
  function placeFree(page, b, at) {
    var w = Math.max(1, Math.min(b.w || 2, cols(page))), h = Math.max(1, Math.min(b.h || 1, rows(page)));
    if (b.kind === "frame") {
      b.w = w; b.h = h;
      b.x = Math.max(0, Math.min(at ? at.x : 0, cols(page) - w)); b.y = Math.max(0, Math.min(at ? at.y : 0, rows(page) - h));
      return { overlap: false };
    }
    var spot = null;
    for (;;) {
      spot = at ? nearestFree(page, w, h, at.x, at.y) : freeSpot(page, w, h);
      if (spot || rows(page) >= MAX_ROWS) break;
      page.rows = rows(page) + 1; page.cols = cols(page);
    }
    var overlap = !spot;
    if (!spot) spot = at ? { x: Math.max(0, Math.min(at.x, cols(page) - w)), y: Math.max(0, Math.min(at.y, rows(page) - h)) } : { x: 0, y: 0 };
    b.x = spot.x; b.y = spot.y; b.w = w; b.h = h;
    return { overlap: overlap };
  }

  // Taste in eine Seite einfügen. opts: at {x,y} (freie Seite), index (automatische Seite: davor einfügen),
  // group (automatische Seite: Überschrift setzen; "" = ohne), zone (Schild). Gibt {overlap} zurück.
  function addButton(page, b, opts) {
    opts = opts || {};
    var res = { overlap: false };
    if (page.type === "free") {
      var s = BLOCKS.filter(function (x) { return !b.w && x.kind === opts.kind; })[0];
      if (s) { b.w = s.w; b.h = s.h; }
      res = placeFree(page, b, opts.at);
      page.buttons.push(b);
    } else {
      if (page.type === "shield") b.zone = opts.zone || unusedZone(page);
      else if (typeof opts.group === "string") { if (opts.group) b.group = opts.group; else delete b.group; }
      var i = typeof opts.index === "number" && opts.index >= 0 && opts.index <= page.buttons.length ? opts.index : page.buttons.length;
      page.buttons.splice(i, 0, b);
    }
    return res;
  }

  // ---------------------------------------------------------------- Seitentyp
  // Tasten nach Gruppen in Reihen legen (jede Gruppe beginnt eine neue Reihe); passt es nicht: schmaler, dann ohne
  // Gruppenumbruch. false, wenn es auch so nicht in 12 Zeilen passt (Seite bleibt dann unverändert).
  function arrange(p) {
    var c = cols(p), r = rows(p);
    var tries = [[2, true], [1, true], [1, false]];
    for (var t = 0; t < tries.length; t++) {
      var w = tries[t][0], breakGroups = tries[t][1], x = 0, y = 0, last = null, pos = [];
      p.buttons.forEach(function (b) {
        var bw = (b.wide || b.slider) && breakGroups ? c : w;
        if (breakGroups && last !== null && (b.group || "") !== last && x > 0) { x = 0; y++; }
        if (x + bw > c) { x = 0; y++; }
        pos.push([x, y, bw]); x += bw; last = b.group || "";
        if (x >= c) { x = 0; y++; }
      });
      var used = pos.length ? Math.max.apply(null, pos.map(function (q) { return q[1] + 1; })) : 1;
      if (used <= MAX_ROWS) {
        p.buttons.forEach(function (b, i) { b.x = pos[i][0]; b.y = pos[i][1]; b.w = pos[i][2]; b.h = 1; });
        p.rows = Math.min(MAX_ROWS, Math.max(r, used)); p.cols = c;
        return true;
      }
    }
    return false;
  }

  // Automatische (oder Schild-)Seite -> freie Seite, Positionen aus der automatischen Anordnung. Neue Seite oder null.
  function toFree(page) {
    if (page.type === "free") return page;
    var c = copy(page);
    if (!arrange(c)) return null;
    c.type = "free";
    c.buttons.forEach(function (b) { delete b.zone; });
    return c;
  }

  // Seitentyp wechseln (verändert die Seite). Gibt false zurück, wenn es nicht geht (zu viele Tasten).
  function setPageType(p, v) {
    if (v === "free" && p.type !== "free") {
      var f = toFree(p);
      if (!f) return false;
      p.type = "free"; p.cols = f.cols; p.rows = f.rows;
      p.buttons.forEach(function (b, i) { var q = f.buttons[i]; b.x = q.x; b.y = q.y; b.w = q.w; b.h = q.h; delete b.zone; });
      return true;
    }
    if (v !== "free" && p.type === "free") {
      // Rahmen, Beschriftung, Schiffsansicht gibt es nur auf freien Seiten; Zonen nur auf Schild-Seiten
      p.buttons = p.buttons.filter(function (b) { return !isDecor(b); });
      p.buttons.forEach(function (b) { delete b.x; delete b.y; delete b.w; delete b.h; if (v !== "shield") delete b.zone; });
      delete p.cols; delete p.rows;
    }
    p.type = v;
    if (v === "shield") p.buttons.forEach(function (b) { if (ZONES.indexOf(b.zone) < 0) b.zone = "front"; });
    return true;
  }

  // Zeilen/Spalten ändern; Tasten werden ins neue Raster geholt.
  function setGrid(p, c, r) {
    if (!(c >= 2 && c <= MAX_COLS && r >= 2 && r <= MAX_ROWS)) return false;
    p.cols = c; p.rows = r;
    p.buttons.forEach(function (b) {
      if (!isPlaced(b)) return;   // Zonen der Schiffsansicht haben keine Lage
      b.w = Math.min(b.w || 1, c); b.h = Math.min(b.h || 1, r);
      b.x = Math.min(b.x || 0, c - b.w); b.y = Math.min(b.y || 0, r - b.h);
    });
    return true;
  }

  // ---------------------------------------------------------------- Kern-Anbindung (Zellen)
  function toItems(page) {
    return page.buttons.filter(isPlaced).map(function (b) { return { id: b.id, x: b.x, y: b.y, w: b.w, h: b.h }; });
  }
  function applyItems(page, items) {
    var m = Object.create(null);
    items.forEach(function (i) { m[i.id] = i; });
    page.buttons.forEach(function (b) { var i = m[b.id]; if (i) { b.x = i.x; b.y = i.y; b.w = i.w; b.h = i.h; } });
  }
  function area(page) { return { w: cols(page), h: rows(page) }; }

  // ganze Zellen, innerhalb des Rasters
  function toCells(items, ids, a) {
    var s = Object.create(null);
    ids.forEach(function (i) { s[i] = true; });
    return items.map(function (it) {
      if (!s[it.id]) return it;
      var c = { id: it.id };
      c.w = Math.max(1, Math.min(a.w, Math.round(it.w)));
      c.h = Math.max(1, Math.min(a.h, Math.round(it.h)));
      c.x = Math.max(0, Math.min(a.w - c.w, Math.round(it.x)));
      c.y = Math.max(0, Math.min(a.h - c.h, Math.round(it.y)));
      return c;
    });
  }

  // Was geht bei n gewählten Tasten? (ausrichten ab 1 = am Raster, verteilen ab 3, gleiche Größe ab 2)
  function arrangeState(n) { return { align: n >= 1, distribute: n >= 3, sameSize: n >= 2 }; }

  // Aktionen auf einer freien Seite: ändern die Seite und geben true zurück, wenn etwas möglich war.
  function moveBy(page, ids, dx, dy) {
    var a = area(page);
    applyItems(page, Core.move(toItems(page), ids, dx, dy, a, true));
  }
  function alignCells(page, ids, mode) {
    if (!ids.length) return false;
    var a = area(page);
    applyItems(page, toCells(Core.alignUnits(toItems(page), ids, mode, a, true), ids, a));
    return true;
  }
  function distributeCells(page, ids, axis) {
    if (ids.length < 3) return false;
    var a = area(page);
    applyItems(page, toCells(Core.distribute(toItems(page), ids, axis), ids, a));
    return true;
  }
  function sameSizeCells(page, ids, dim) {
    if (ids.length < 2) return false;
    var a = area(page);
    applyItems(page, toCells(Core.sameSize(toItems(page), ids, dim), ids, a));
    return true;
  }
  function resizeCells(page, id, handle, dx, dy) {
    var it = toItems(page).filter(function (x) { return x.id === id; })[0];
    if (!it) return;
    var r = Core.resize(it, handle, dx, dy, { w: 1, h: 1 }, area(page));
    applyItems(page, [r]);
  }
  function selectInRect(page, rect) { return Core.selectInRect(toItems(page), rect); }

  // Duplizieren: Kopien mit neuen IDs an freien Stellen (freie Seite) bzw. hinter dem Original. Gibt die neuen IDs.
  function duplicate(layout, page, ids) {
    var taken = allIds(layout), made = [], sel = Object.create(null);
    ids.forEach(function (i) { sel[i] = true; });
    // Schiffsansicht und ihre Zonen gibt es je Seite nur einmal
    page.buttons.filter(function (b) { return sel[b.id] && b.kind !== "shield" && !(b.zone && page.type === "free" && !isPlaced(b)); })
      .forEach(function (b) {
      var c = copy(b);
      c.id = uniqueId(b.id, taken); taken[c.id] = true;
      if (page.type === "free") placeFree(page, c, { x: Math.min(b.x + 1, cols(page) - 1), y: Math.min(b.y + 1, rows(page) - 1) });
      var at = page.type === "free" ? page.buttons.length : page.buttons.indexOf(b) + 1 + made.length;
      page.buttons.splice(at, 0, c);
      made.push(c.id);
    });
    return made;
  }

  // ---------------------------------------------------------------- Art der Taste (Aktion nach Art zuordnen)
  var ARTS = [
    { id: "press", label: T("Taste drücken"), hint: T("Kurzer Impuls (80 ms) – richtig für die meisten Spielaktionen.") },
    { id: "hold", label: T("Taste halten"), hint: T("Die Taste bleibt gedrückt, solange der Finger liegt (z. B. Ping, Hupe).") },
    { id: "toggle", label: T("Umschalten"), hint: T("Die Tablet-Taste merkt An/Aus und zeigt es an.") },
    { id: "states", label: T("Mehrfach-Schalter"), hint: T("Jeder Tipp schaltet weiter (2–6 Zustände).") },
    { id: "slider", label: T("Regler"), hint: T("Ziehen sendet je Stufe einen Tastendruck für mehr / weniger.") },
    { id: "page", label: T("Seite wechseln"), hint: T("Wechselt am Tablet die Seite, sendet nichts an den PC.") },
    { id: "open", label: T("Programm öffnen"), hint: T("Öffnet am PC eine URL, ein Programm, eine Datei oder einen Ordner.") },
    { id: "macro", label: T("Makro"), hint: T("Mehrere Schritte nacheinander (Taste, Text, Warten, Medien).") },
    { id: "media", label: T("Medien"), hint: T("Wiedergabe, Lautstärke, nächster/voriger Titel.") }
  ];
  var MEDIA_DEFAULT = "playpause";

  // Art aus den vorhandenen Feldern ableiten (Rangfolge: slider, states, page, open, macro, sonst Taste)
  function artOf(b) {
    if (b.slider) return "slider";
    if (b.states) return "states";
    if (b.page !== undefined) return "page";
    if (b.open !== undefined) return "open";
    if (b.macro) return b.macro.length === 1 && b.macro[0] && b.macro[0].media !== undefined ? "media" : "macro";
    if (b.mode === "toggle") return "toggle";
    return b.hold ? "hold" : "press";
  }
  // Alle Tasten, die die Taste kennt (für die Übernahme beim Wechsel der Art)
  function carryKeys(b) {
    var out = [];
    function add(k) { if (typeof k === "string" && k && out.indexOf(k) < 0) out.push(k); }
    add(b.key);
    if (b.states) b.states.forEach(function (s) { add(s && s.key); });
    if (b.slider) { add(b.slider.up); add(b.slider.down); }
    if (b.macro) b.macro.forEach(function (s) { add(s && s.key); });
    return out;
  }
  // Taste auf eine andere Art umbauen (verändert die Taste, gibt sie zurück). Danach gibt es nur Felder dieser Art;
  // id, label, group, style und Lage (zone/x/y/w/h/wide) bleiben. ctx: {page: aktuelle Seite, pages: alle Seiten}.
  // „Erst nach Halten auslösen“ (mode hold-confirm) bleibt bei Arten, bei denen layout.py es erlaubt.
  function convertArt(b, art, ctx) {
    ctx = ctx || {};
    var cur = artOf(b);
    if (cur === art) return b;
    var keys = carryKeys(b), confirm = b.mode === "hold-confirm", twice = b.mode === "double";
    if (art === "slider" || art === "states") { delete b.look; delete b.dir; }   // layout.py: look nicht mit slider/states
    var media = cur === "media" ? b.macro[0].media : MEDIA_DEFAULT;
    var oldStates = b.states, oldMacro = b.macro, sc = b.sc;
    ["key", "macro", "open", "page", "states", "slider", "hold", "mode", "sc"].forEach(function (k) { delete b[k]; });
    // sc (Spielaktion für scripts/sc_bindings.py) bleibt, solange es eine Einzeltaste bleibt
    if (sc !== undefined && (art === "press" || art === "hold" || art === "toggle")) b.sc = sc;
    var mode = confirm ? "hold-confirm" : twice ? "double" : "tap";   // Sicherung bleibt beim Art-Wechsel
    if (art === "press" || art === "hold" || art === "toggle") {
      if (keys[0]) b.key = keys[0];
      if (art === "toggle") b.mode = "toggle";
      else { b.mode = mode; if (art === "hold") b.hold = true; }
    } else if (art === "states") {
      b.mode = "tap";
      b.key = keys[0] || PLACEHOLDER.states;
      b.states = oldStates || [{ label: T("AUS") }, { label: T("AN") }];
    } else if (art === "slider") {
      var up = keys[0] || PLACEHOLDER.up, down = keys[1] || PLACEHOLDER.down;
      if (down === up) down = up === PLACEHOLDER.down ? PLACEHOLDER.up : PLACEHOLDER.down;
      b.mode = "tap";
      b.slider = { up: up, down: down, steps: 10 };
    } else if (art === "page") {
      var pages = ctx.pages || [], other = pages.filter(function (x) { return x !== ctx.page; })[0] || ctx.page || pages[0];
      b.page = other ? other.id : "";
    } else if (art === "open") {
      b.mode = mode;
      b.open = PLACEHOLDER.open;
    } else if (art === "macro") {
      b.mode = mode;
      b.macro = cur === "media" ? oldMacro.concat([{ wait: 200 }]) : [keys[0] ? { key: keys[0] } : { wait: 200 }];   // ein Medien-Schritt allein wäre wieder „Medien“
    } else if (art === "media") {
      b.mode = mode;
      b.macro = [{ media: media }];
    }
    if (b.mode === "tap") delete b.mode;
    return b;
  }

  // ---------------------------------------------------------------- Tasten aufnehmen (KeyboardEvent.code -> Schreibweise von keys.py)
  var CODE = { Escape: "ESC", Enter: "ENTER", Tab: "TAB", Space: "SPACE", Backspace: "BACKSPACE", Delete: "DELETE",
    Insert: "INSERT", Home: "HOME", End: "END", PageUp: "PGUP", PageDown: "PGDN", ArrowUp: "UP", ArrowDown: "DOWN",
    ArrowLeft: "LEFT", ArrowRight: "RIGHT", ShiftLeft: "LSHIFT", ShiftRight: "RSHIFT", ControlLeft: "LCTRL",
    ControlRight: "RCTRL", AltLeft: "LALT", AltRight: "RALT", Minus: "MINUS", Equal: "EQUALS", BracketLeft: "LBRACKET",
    BracketRight: "RBRACKET", Semicolon: "SEMICOLON", Quote: "APOSTROPHE", Backquote: "GRAVE", Backslash: "BACKSLASH",
    Comma: "COMMA", Period: "PERIOD", Slash: "SLASH", CapsLock: "CAPSLOCK", ScrollLock: "SCROLLLOCK",
    NumpadAdd: "NUMPADADD", NumpadSubtract: "NUMPADSUBTRACT", NumpadMultiply: "NUMPADMULTIPLY",
    NumpadDivide: "NUMPADDIVIDE", NumpadDecimal: "NUMPADDECIMAL", NumpadEnter: "NUMPADENTER" };
  var MODS = ["LCTRL", "RCTRL", "LSHIFT", "RSHIFT", "LALT", "RALT"];
  var MEDIA_CODES = { AudioVolumeUp: 1, AudioVolumeDown: 1, AudioVolumeMute: 1, MediaPlayPause: 1, MediaTrackNext: 1,
    MediaTrackPrevious: 1, MediaStop: 1 };
  // KeyboardEvent.code -> Tastenname (keys.py) oder null
  function codeName(code) {
    code = String(code || "");
    if (Object.prototype.hasOwnProperty.call(CODE, code)) return CODE[code];
    var m = code.match(/^Key([A-Z])$/) || code.match(/^Digit([0-9])$/) || code.match(/^(F(?:[1-9]|1[0-2]))$/);
    if (m) return m[1];
    m = code.match(/^Numpad([0-9])$/);
    return m ? "NUMPAD" + m[1] : null;
  }
  function isMod(n) { return MODS.indexOf(n) >= 0; }
  function comboOf(mods, main) {
    return MODS.filter(function (x) { return mods[x]; }).concat(main ? [main] : []).join("+");
  }
  // Zustand einer Aufnahme (rein; die Ereignisse liefert die Oberfläche). ev: {type: "down"|"up", code, altGraph}.
  // Ergebnis: null (weiter warten) | {done: "LALT+F"} | {cancel: true} | {hint: "Text"}.
  // AltGr meldet Windows als Strg-links + Alt-rechts: dann bleibt nur RALT (altGraph = getModifierState("AltGraph")).
  // Esc ohne Zusatztaste bricht ab. Nur Zusatztasten gedrückt und losgelassen: die Zusatztasten allein ("LSHIFT").
  // keyNames (optional): gültige Namen des Hubs; andere Tasten gelten als nicht abbildbar.
  function newCapture() { return { mods: Object.create(null), main: false }; }
  function captureEvent(st, ev, keyNames) {
    var code = ev.code, n = codeName(code);
    if (ev.type === "up") {
      if (n && isMod(n) && !st.main && MODS.some(function (x) { return st.mods[x]; })) {
        var c = comboOf(st.mods);
        st.mods = Object.create(null);
        return { done: c };
      }
      if (n && isMod(n)) delete st.mods[n];
      return null;
    }
    if (/^Meta(Left|Right)$/.test(code) || code === "OSLeft" || code === "OSRight") {
      return { hint: T("Die Windows-Taste kann nicht gesendet werden.") };
    }
    if (MEDIA_CODES[code]) return { hint: T("Medientasten bitte über die Art „Medien“ (oder den Makro-Schritt media) einstellen.") };
    if (n === "ESC" && !MODS.some(function (x) { return st.mods[x]; })) return { cancel: true };
    if (!n || (keyNames && keyNames.length && keyNames.indexOf(n) < 0)) {
      return { hint: T("Diese Taste ({0}) kann der Hub nicht senden.", code || "?") };
    }
    if (ev.altGraph && (n === "RALT" || st.mods.RALT)) delete st.mods.LCTRL;
    if (isMod(n)) { st.mods[n] = true; return null; }
    st.main = true;
    return { done: comboOf(st.mods, n) };
  }

  // ---------------------------------------------------------------- Makro-Baukasten
  // Grenzen wie bridge/layout.py (validate_macro): 1-50 Schritte, wait 0-5000 ms (ganzzahlig), text 1-500 Zeichen.
  var MACRO_MAX = 50, MACRO_WAIT_MAX = 5000, MACRO_TEXT_MAX = 500;
  var REC_MIN_GAP = 50, REC_ROUND = 10;   // Aufnahme: Pausen darunter entfallen, Rest wird auf 10 ms gerundet
  var STEP_KINDS = [
    { kind: "key", label: T("Taste"), add: T("+ Taste"), icon: "⌨", hint: T("Tastendruck oder Kombination") },
    { kind: "text", label: T("Text tippen"), add: "+ Text", icon: "Aa", hint: T("Text wird getippt (1–500 Zeichen)") },
    { kind: "wait", label: T("Warten"), add: "+ Warten", icon: "⏱", hint: T("Pause in Millisekunden (0–5000)") },
    { kind: "media", label: T("Medien"), add: "+ Medien", icon: "♪", hint: T("Medientaste (Wiedergabe, Lautstärke …)") }
  ];
  var MEDIA_FALLBACK = ["playpause", "next", "prev", "stop", "mute", "voldown", "volup"];

  function stepKind(s) {
    if (!s || typeof s !== "object" || Array.isArray(s)) return "";
    var ks = Object.keys(s);
    return ks.length === 1 && STEP_KINDS.some(function (k) { return k.kind === ks[0]; }) ? ks[0] : "";
  }
  // Fehlertext zu einem Schritt ("" = gültig). keyNames/mediaNames: Listen des Hubs (leer = nur Grundprüfung).
  function stepError(s, keyNames, mediaNames) {
    var k = stepKind(s);
    if (!k) return T("Unbekannter Schritt");
    var v = s[k];
    if (k === "key") {
      if (typeof v !== "string" || !v.trim()) return T("Taste fehlt");
      var parts = v.toUpperCase().replace(/\s+/g, "").split("+");
      if (parts.some(function (p) { return !p; })) return T("Taste unvollständig");
      if (keyNames && keyNames.length && parts.some(function (p) { return keyNames.indexOf(ALIAS[p] || p) < 0 && keyNames.indexOf(p) < 0; })) return T("Unbekannter Tastenname");
      return "";
    }
    if (k === "text") return typeof v === "string" && v.length > 0 && Array.from(v).length <= MACRO_TEXT_MAX ? "" : T("Text: 1–{0} Zeichen", MACRO_TEXT_MAX);   // Länge in Zeichen wie in Python
    if (k === "wait") return typeof v === "number" && Number.isInteger(v) && v >= 0 && v <= MACRO_WAIT_MAX ? "" : T("Warten: ganze Zahl 0–{0} ms", MACRO_WAIT_MAX);
    var list = mediaNames && mediaNames.length ? mediaNames : MEDIA_FALLBACK;
    return list.indexOf(v) >= 0 ? "" : T("Unbekannte Medienfunktion");
  }
  // Fehler je Schritt (Feld index + text) für das ganze Makro; [] = gültig
  function macroErrors(m, keyNames, mediaNames) {
    var out = [];
    if (!Array.isArray(m) || !m.length) return [{ index: -1, text: T("Mindestens ein Schritt nötig") }];
    if (m.length > MACRO_MAX) out.push({ index: -1, text: T("Höchstens {0} Schritte", MACRO_MAX) });
    m.forEach(function (s, i) { var e = stepError(s, keyNames, mediaNames); if (e) out.push({ index: i, text: e }); });
    return out;
  }
  // Ein einzelner Medien-Schritt gilt als Art „Medien“ (artOf) – der Baukasten lässt das nicht zu, weil die Tasten-
  // Eigenschaften dann auf die Medien-Auswahl umspringen würden.
  var soloOk = false;      // Reiter „Makros“ kennt die Art „Medien“ nicht: dort darf ein Medien-Schritt allein stehen
  function allowSoloMedia(on) { soloOk = on; }
  function isSoloMedia(m) { return !soloOk && Array.isArray(m) && m.length === 1 && stepKind(m[0]) === "media"; }
  var SOLO_HINT = T("Ein einzelner Medien-Schritt wäre die Art „Medien“ – für ein Makro noch einen Schritt dazu.");
  function newStep(kind, mediaNames) {
    if (kind === "key") return { key: "ENTER" };
    if (kind === "text") return { text: "Text" };
    if (kind === "wait") return { wait: 200 };
    if (kind === "media") return { media: (mediaNames && mediaNames[0]) || MEDIA_FALLBACK[0] };
    return null;
  }
  // Alle folgenden Operationen arbeiten auf einer Kopie und liefern {macro, index} (index = neu gewählter Schritt)
  // oder {err: "Grund"}; das Makro selbst bleibt dann unverändert.
  function macroInsert(m, step, at) {   // hinter Position at (-1 = vorn; undefined = ans Ende)
    if (m.length >= MACRO_MAX) return { err: T("Höchstens {0} Schritte.", MACRO_MAX) };
    var i = at === undefined || at === null ? m.length : Math.max(0, Math.min(m.length, at + 1));
    var out = copy(m); out.splice(i, 0, copy(step));
    return isSoloMedia(out) ? { err: SOLO_HINT } : { macro: out, index: i };
  }
  function macroInsertMany(m, steps, at) {   // mehrere Schritte hinter at einfügen (Aufnahme); passt nur alles oder nichts
    if (!steps.length) return { err: T("Nichts aufgenommen.") };
    if (m.length + steps.length > MACRO_MAX) return { err: T("Höchstens {0} Schritte.", MACRO_MAX) };
    var i = at === undefined || at === null ? m.length : Math.max(0, Math.min(m.length, at + 1));
    var out = copy(m); Array.prototype.splice.apply(out, [i, 0].concat(copy(steps)));
    return { macro: out, index: i + steps.length - 1 };
  }
  function macroDuplicate(m, i) {
    if (!m[i]) return { err: T("Kein Schritt gewählt.") };
    return macroInsert(m, m[i], i);
  }
  function macroRemove(m, i) {
    if (!m[i]) return { err: T("Kein Schritt gewählt.") };
    if (m.length <= 1) return { err: T("Der letzte Schritt bleibt – ein Makro braucht mindestens einen.") };
    var out = copy(m); out.splice(i, 1);
    if (isSoloMedia(out)) return { err: SOLO_HINT };
    return { macro: out, index: Math.min(i, out.length - 1) };
  }
  function macroMove(m, from, to) {
    if (!m[from] || to < 0 || to >= m.length) return { err: T("Nicht verschiebbar.") };
    var out = copy(m); out.splice(to, 0, out.splice(from, 1)[0]);
    return { macro: out, index: to };
  }
  // Art eines Schritts wechseln (Neuer Wert mit Standard der neuen Art)
  function macroSetKind(m, i, kind, mediaNames) {
    if (!m[i]) return { err: T("Kein Schritt gewählt.") };
    var out = copy(m); out[i] = newStep(kind, mediaNames);
    return isSoloMedia(out) ? { err: SOLO_HINT } : { macro: out, index: i };
  }
  // Aufnahme -> Schritte. events: [{t: Millisekunden, key: "LALT+1"}] in zeitlicher Reihenfolge.
  // Zwischen zwei Tasten kommt ein Warten-Schritt, wenn die Pause > minGap ist (auf 10 ms gerundet, höchstens 5000).
  // room: wie viele Schritte noch Platz haben; Ergebnis {steps, cut: true bei Abschneiden}.
  function recordToSteps(events, room, minGap) {
    var gap = minGap === undefined ? REC_MIN_GAP : minGap;
    var steps = [], prev = null, cut = false;
    var limit = room === undefined ? MACRO_MAX : room;
    (events || []).forEach(function (ev) {
      if (cut || !ev || typeof ev.key !== "string" || !ev.key) return;
      var need = 1, w = 0;
      if (prev !== null && steps.length) {
        var d = ev.t - prev;
        if (d > gap) { w = Math.min(MACRO_WAIT_MAX, Math.round(d / REC_ROUND) * REC_ROUND); need = 2; }
      }
      if (steps.length + need > limit) { cut = true; return; }
      if (w) steps.push({ wait: w });
      steps.push({ key: ev.key });
      prev = ev.t;
    });
    return { steps: steps, cut: cut };
  }

  // ---------------------------------------------------------------- Doppelbelegung
  var ALIAS = { CTRL: "LCTRL", SHIFT: "LSHIFT", ALT: "LALT", RETURN: "ENTER", NP_ENTER: "NUMPADENTER" };
  for (var ai = 0; ai < 10; ai++) { ALIAS["NP_" + ai] = "NUMPAD" + ai; ALIAS["KP_" + ai] = "NUMPAD" + ai; }
  // Tastenkombination vergleichbar machen: Großschreibung, Aliase (CTRL, NP_9 ...), Zusatztasten in fester Reihenfolge
  function normKey(text) {
    if (typeof text !== "string" || !text.trim()) return "";
    var parts = text.toUpperCase().replace(/\s+/g, "").split("+").map(function (p) { return ALIAS[p] || p; });
    var mods = parts.filter(isMod).filter(function (p, i, a) { return a.indexOf(p) === i; });
    mods.sort(function (a, b) { return MODS.indexOf(a) - MODS.indexOf(b); });
    return mods.concat(parts.filter(function (p) { return !isMod(p); })).join("+");
  }
  // Tasten, die eine Panel-Taste am PC drückt (Makros zählen nicht: eine Abfolge ist keine Einzeltaste;
  // Platzhalter zählen nicht: noch nicht belegt)
  function sentKeys(b) {
    if (b.page !== undefined || b.open !== undefined || b.macro || hasPlaceholder(b)) return [];
    var out = [];
    function add(k) { var n = normKey(k); if (n && out.indexOf(n) < 0) out.push(n); }
    if (b.slider) { add(b.slider.up); add(b.slider.down); return out; }
    if (b.states) { b.states.forEach(function (s) { add((s && s.key) || b.key); }); return out; }
    add(b.key);
    return out;
  }
  // Doppelbelegung im ganzen Panel (auch über Seiten hinweg: am PC ist es dieselbe Taste).
  // -> {groups: [{key, items: [{id, label, page, pageTitle}]}], byId: {id: [{key, others: [item]}]}, count: Tasten, keys: Kombinationen}
  function duplicates(layout) {
    var map = Object.create(null), order = [];
    layout.pages.forEach(function (p) {
      p.buttons.forEach(function (b) {
        sentKeys(b).forEach(function (k) {
          if (!map[k]) { map[k] = []; order.push(k); }
          map[k].push({ id: b.id, label: b.label || b.id, page: p.id, pageTitle: p.title });
        });
      });
    });
    var groups = [], byId = Object.create(null);
    order.forEach(function (k) {
      var items = map[k];
      if (items.length < 2) return;
      groups.push({ key: k, items: items });
      items.forEach(function (it) {
        (byId[it.id] = byId[it.id] || []).push({ key: k, others: items.filter(function (o) { return o.id !== it.id; }) });
      });
    });
    return { groups: groups, byId: byId, count: Object.keys(byId).length, keys: groups.length };
  }

  // ---------------------------------------------------------------- Beschreibung
  function kindOf(b) {
    return b.slider ? "slider" : b.states ? "states" : b.macro ? "macro" : b.open !== undefined ? "open" : b.page !== undefined ? "page" : "key";
  }
  function isMapped(b) { return isDecor(b) || !!(b.key || b.macro || b.open || b.page || b.slider || b.states); }
  function metaText(b) {
    if (b.kind) return { frame: T("Bereich"), text: T("Beschriftung"), shield: T("Schiffsansicht") }[b.kind] || b.kind;
    if (b.zone && b.x === undefined) b = Object.assign({}, b, { group: T("Schild {0}", b.zone) });
    var m = b.macro ? T("Makro ({0})", b.macro.length) : b.open ? T("öffnet {0}", b.open) : b.page ? T("→ Seite") :
      b.slider ? T("Regler ({0} Stufen)", b.slider.steps) :
      b.states ? T("Mehrfach: {0}", b.states.map(function (x) { return x.label; }).join("/")) : (b.key || "");
    if (b.mode === "hold-confirm") m += T(" · halten");
    if (b.mode === "toggle") m += " · Schalter";
    if (b.group) m = b.group + " · " + m;
    return m;
  }

  // ---------------------------------------------------------------- Gemeinsame Felder (Mehrfachauswahl)
  // Wirkt das Feld bei dieser Taste? (mode/hold nur, wo layout.py sie erlaubt; group nicht auf Schild-Seiten)
  function applies(b, key, pageType) {
    if (b.kind) return false;   // Rahmen, Beschriftung, Schiff: keine Tastenfelder
    if (key === "style") return true;
    if (pageType === "free" && !isPlaced(b) && key === "group") return false;   // Zone der Schiffsansicht
    if (key === "mode") return !b.page && !b.slider && !b.states;
    if (key === "hold") return !b.page && !b.slider;
    if (key === "group") return pageType !== "shield";
    if (key === "zone") return pageType === "shield";
    return false;
  }
  function valueOf(b, key) {
    if (key === "style") return b.style || "";
    if (key === "mode") return b.mode || "tap";
    if (key === "hold") return b.hold ? "1" : "0";
    return b[key] || "";
  }
  // [{key, value, mixed, count}] für Felder, die mindestens eine gewählte Taste hat
  function commonFields(buttons, pageType) {
    var out = [];
    ["style", "mode", "hold", "group", "zone"].forEach(function (key) {
      var list = buttons.filter(function (b) { return applies(b, key, pageType); });
      if (!list.length) return;
      var v = valueOf(list[0], key), mixed = list.some(function (b) { return valueOf(b, key) !== v; });
      out.push({ key: key, value: mixed ? "" : v, mixed: mixed, count: list.length });
    });
    return out;
  }
  // Feld bei allen gewählten Tasten setzen, bei denen es gilt (verändert die Tasten). hold: "1"/"0"/true/false.
  function setShared(buttons, key, value, pageType) {
    buttons.forEach(function (b) {
      if (!applies(b, key, pageType)) return;
      if (key === "hold") { if (value === true || value === "1") b.hold = true; else delete b.hold; }
      else if (key === "mode") b.mode = value || "tap";
      else if (value) b[key] = value;
      else delete b[key];
    });
  }

  return {
    BLOCKS: BLOCKS, ZONES: ZONES, isPlaced: isPlaced, isSolid: isSolid, isDecor: isDecor, insideFrame: insideFrame, PLACEHOLDER: PLACEHOLDER, MAX_ROWS: MAX_ROWS,
    allIds: allIds, uniqueId: uniqueId, uniquePageId: uniquePageId,
    blockSize: blockSize, newBlock: newBlock, hasPlaceholder: hasPlaceholder, buttonFromAction: buttonFromAction,
    actionName: actionName, presentSet: presentSet, isPresent: isPresent, filterActions: filterActions,
    overlapSet: overlapSet, freeSpot: freeSpot, nearestFree: nearestFree, cellAt: cellAt, cellStep: cellStep,
    unusedZone: unusedZone, placeFree: placeFree, addButton: addButton,
    arrange: arrange, toFree: toFree, setPageType: setPageType, setGrid: setGrid,
    toItems: toItems, applyItems: applyItems, area: area, arrangeState: arrangeState,
    moveBy: moveBy, alignCells: alignCells, distributeCells: distributeCells, sameSizeCells: sameSizeCells,
    resizeCells: resizeCells, selectInRect: selectInRect, duplicate: duplicate,
    ARTS: ARTS, artOf: artOf, convertArt: convertArt, carryKeys: carryKeys, codeName: codeName,
    newCapture: newCapture, captureEvent: captureEvent, normKey: normKey, sentKeys: sentKeys, duplicates: duplicates,
    MACRO_MAX: MACRO_MAX, MACRO_WAIT_MAX: MACRO_WAIT_MAX, MACRO_TEXT_MAX: MACRO_TEXT_MAX, STEP_KINDS: STEP_KINDS, SOLO_HINT: SOLO_HINT,
    stepKind: stepKind, stepError: stepError, macroErrors: macroErrors, isSoloMedia: isSoloMedia, allowSoloMedia: allowSoloMedia, newStep: newStep,
    macroInsert: macroInsert, macroInsertMany: macroInsertMany, macroDuplicate: macroDuplicate, macroRemove: macroRemove, macroMove: macroMove,
    macroSetKind: macroSetKind, recordToSteps: recordToSteps,
    kindOf: kindOf, isMapped: isMapped, metaText: metaText,
    applies: applies, commonFields: commonFields, setShared: setShared
  };
});
