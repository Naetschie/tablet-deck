"use strict";
// Reiter „Layout“: Reiter der Spiel-Ansicht und ihre Felder, je Spiel und auf Wunsch je Tablet. Jede Änderung wird sofort gespeichert und
// erscheint am Tablet. Regeln und Maße: /lib/fields.js, Speichern: bridge/fields.py.
(function () {
  var api = null, active = false, info = null, game = "", dev = "", wanted = null;      // dev "" = alle Tablets
  var cur = "main", asked = [], back = {};                           // gewählter Reiter, noch unbestätigte Änderungen, Schritte zum Rückgängigmachen
  var more = {};                                                     // Felder merken, die eine kleinere Aufteilung weglässt: {"spiel/gerät/reiter": {fields, zoom, height}}
  var STANDARD = [866, 602];                                         // solange kein Tablet seine Größe gemeldet hat
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function option(value, text) { var o = el("option", "", text); o.value = value; return o; }
  function device(id) { return info.devices.filter(function (d) { return d.id === id; })[0]; }
  function facts() {                                                 // am PC gibt es weder Karte noch Makros (bridge/pcview.py)
    var d = dev && device(dev);
    return d && d.pc ? Object.assign({}, info.facts, { map: false, pc: true }) : info.facts;
  }
  function raw() { return dev ? device(dev).view : info.all; }        // was für „Alle Tablets“ oder dieses Tablet selbst gespeichert ist, sonst null
  function view() { return Fields.view(raw() || info.all); }
  function entry() { return view().tabs.filter(function (t) { return t.id === cur; })[0]; }
  function saved() { return entry().layout || Fields.template(facts()); }
  function layout() { return Fields.fill(saved(), facts()); }     // was es gerade nicht gibt, zeigt einen Ersatz
  function own() { return !!raw(); }
  function spot() { return game + "/" + dev; }
  // Vorschau: gewähltes Tablet, bei „alle“ das Hauptgerät, sonst das erste Tablet mit bekannter Größe
  function preview() {
    var known = info.devices.filter(function (d) { return d.size; });
    return dev ? device(dev) : known.filter(function (d) { return d.main; })[0] || known.filter(function (d) { return !d.pc; })[0] || null;
  }
  function size() { var d = preview(); return d && d.size || STANDARD; }

  var count = 0;                                                     // laufende Nummer der Schritte
  function steps(at) { return back[at] = back[at] || []; }
  // undo: Schritt, der zurückgenommen wird
  function store(v, undo) {
    if (!api.isOpen()) { api.status(T("Keine Verbindung zur Bridge – nicht gespeichert"), "err"); return; }
    var step = undo || { was: raw(), n: ++count }, list = steps(spot());
    if (undo) list.splice(list.indexOf(undo), 1); else list.push(step);
    asked.push({ spot: spot(), step: step, undo: !!undo });
    if (dev) device(dev).view = v; else info.all = v;                // gleich übernehmen: Der nächste Klick baut darauf auf, auch vor der Antwort
    api.send({ t: "fields_save", game: game, dev: dev || null, view: v, undo: !!undo });
  }
  function failed(a) {                                               // nicht gespeichert: Der Schritt zählt nicht, ein zurückgenommener gilt wieder
    var list = steps(a.spot).filter(function (s) { return s !== a.step; });
    if (!a.undo) a.step.bad = true;
    if (!a.step.bad) list.push(a.step);
    back[a.spot] = list.sort(function (x, y) { return x.n - y.n; });
  }
  function change(what) {                                            // Angaben des gewählten Reiters, null löscht eine
    store({ tabs: view().tabs.map(function (t) {
      if (t.id !== cur) return t;
      var out = Object.assign({}, t, what);
      Object.keys(out).forEach(function (k) { if (out[k] === null && k !== "layout") delete out[k]; });
      return out;
    }) });
  }
  function save(l) { change({ layout: Fields.keep(saved(), layout(), l) }); }
  // Grund, warum es auf diesem Tablet nicht passt. Passt schon das jetzige nicht, ist nichts gesperrt: Sonst käme man nicht mehr heraus.
  function why(l) {
    var bad = !Fields.trouble(layout(), size()[0], size()[1]) && Fields.trouble(l, size()[0], size()[1]);
    return !bad ? "" : bad.width ? T("Das große Feld würde zu schmal") : T("{0}: braucht mehr Höhe", Fields.label(bad.id, facts()));
  }

  // Angedeuteter Inhalt im Maßstab der Vorschau: So viele Symbole passen in eine Reihe, so hoch sind die Zeilen (Maße: .thing und .row in merken.css)
  function mock(id, z, i) {
    var things = /^(bag|all|box)/.test(id), m = el("div", things ? "mock things" : "mock"), n;
    if (things) m.style.gridTemplateColumns = "repeat(auto-fill, minmax(" + (i ? 66 : 76) * z + "px, 1fr))";
    m.style.gap = (things ? 20 : 34) * z + "px " + 8 * z + "px";
    for (n = 0; n < (things ? 120 : 24); n++) {
      var x = el("i");
      if (!things) { x.style.height = 13 * z + "px"; x.style.width = [72, 55, 84, 63][n % 4] + "%"; }
      m.appendChild(x);
    }
    return m;
  }
  // Kleines Bild einer Aufteilung im Seitenverhältnis des Tablets. names: mit den Bausteinen beschriftet
  function draw(l, width, names, texts) {
    var s = size(), k = width / s[0], up = Fields.tall(s[0], s[1]), box = el("div", "lay" + (names ? " big" : "")), sum = Fields.room(s[0], s[1]);
    var side = up ? .52 : Fields.side(s[0], l.width) / s[0], hs = Fields.parts(l, s[0], s[1]), bar = (up ? 126 : 74) / s[1];
    box.style.width = width + "px";
    box.style.height = Math.round(s[1] * k) + "px";
    function cell(x, y, w, h, i) {
      var c = el("div", "f" + (i === 0 ? " main" : ""));
      c.style.left = x * 100 + "%"; c.style.top = y * 100 + "%"; c.style.width = w * 100 + "%"; c.style.height = h * 100 + "%";
      if (names) {
        c.appendChild(el("span", "", (texts ? texts[i] : Fields.label(l.fields[i], facts())) + (l.zoom[i] === 100 ? "" : " · " + l.zoom[i] + " %")));
        if (l.fields[i] !== "map") c.appendChild(mock(l.fields[i], k * l.zoom[i] / 100, i));
      }
      box.appendChild(c);
    }
    if (l.split === "C") {                                           // Reiter und Werkzeuge als Leiste, hochkant unten
      var strip = el("div", "strip", names ? T("Reiter und Werkzeuge") : "");
      strip.style.height = bar * 100 + "%";
      strip.style[up ? "bottom" : "top"] = "0";
      box.appendChild(strip);
      cell(0, up ? 0 : bar, 1, 1 - bar, 0);
      return box;
    }
    cell(0, 0, up ? 1 : 1 - side, up ? 1 - side : 1, 0);
    var y = up ? 1 - side : 0, all = up ? side : 1;
    hs.forEach(function (h, i) {
      cell(up ? 0 : 1 - side, y, up ? 1 : side, all * h / sum, i + 1);
      y += all * h / sum;
    });
    return box;
  }
  function choices(id, list, make, text, on) {
    var to = $(id);
    to.textContent = "";
    list.forEach(function (v) {
      var l = make(v), b = el("button", "pickl" + (on === v ? " on" : "")), bad = why(l);
      b.type = "button";
      b.appendChild(draw(l, 84, false));
      b.appendChild(el("span", "", text[v]));
      if (bad && on !== v) { b.disabled = true; b.appendChild(el("small", "", bad)); }
      b.setAttribute("aria-pressed", String(on === v));
      b.onclick = function () { if (on !== v) save(l); };
      to.appendChild(b);
    });
  }

  function icon(id) {
    var ns = "http://www.w3.org/2000/svg", v = document.createElementNS(ns, "svg"), u = document.createElementNS(ns, "use");
    u.setAttribute("href", "/lib/icons.svg#" + id);
    v.appendChild(u);
    return v;
  }
  function pick(id) { cur = id; api.status("", ""); render(); }
  function mine(t) { return Fields.TABS.indexOf(t.id) < 0; }
  // Leiste der Reiter, darunter Name, Symbol und Platz des gewählten
  function tabs(f) {
    var to = $("layTabs"), v = view(), t = entry(), count = Fields.shown(v, f).length, at = v.tabs.map(function (x) { return x.id; }).indexOf(cur), full = count >= Fields.SHOWN;
    to.textContent = "";
    v.tabs.forEach(function (x) {
      var b = el("button", (x.id === cur ? "on" : "") + (x.off || !Fields.exists(x, f) ? " off" : "")), note = x.off ? T("ausgeblendet")
        : Fields.exists(x, f) ? "" : x.id === "macros" ? T("nicht am PC") : x.id === "craft" ? T("ab dem ersten Rezept") : T("ab der ersten Kiste");
      b.type = "button";
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", String(x.id === cur));
      b.dataset.id = x.id;
      b.appendChild(icon(Fields.tabIcon(x)));
      b.appendChild(el("span", "", Fields.tabName(x)));
      if (note) b.appendChild(el("small", "", note));
      b.onclick = function () { pick(x.id); };
      to.appendChild(b);
    });
    var add = el("button", "", "+");
    add.id = "layAdd";
    add.type = "button";
    add.title = T("Neuer Reiter");
    add.setAttribute("aria-label", T("Neuer Reiter"));
    add.disabled = full || v.tabs.filter(mine).length >= Fields.OWN_MAX;
    // In allen Knöpfen gilt der Stand beim Klick, nicht der beim Zeichnen: Dazwischen kann noch ein Name gespeichert worden sein
    add.onclick = function () {
      var v = view();
      for (var n = 1; v.tabs.some(function (x) { return x.id === "u" + n; });) n++;
      var used = (v.tabs.filter(function (x) { return x.id === "main"; })[0].layout || Fields.template(f)).fields;
      var next = Fields.options(f).filter(function (o) { return o !== "map" && used.indexOf(o) < 0; })[0] || "quests";
      cur = "u" + n;
      naming = true;
      store({ tabs: v.tabs.concat({ id: cur, name: T("Reiter {0}", n), icon: "star", layout: { split: "B", width: "s", height: "auto", fields: ["map", next], zoom: [100, 100] } }) });
    };
    to.appendChild(add);
    $("layFull").hidden = !full;

    var name = $("layName");
    if (document.activeElement !== name || naming || named !== spot() + "/" + cur) name.value = Fields.tabName(t);
    named = spot() + "/" + cur;
    name.onchange = function () {
      var text = name.value.trim(), plain = Fields.tabName({ id: cur });
      var t = entry();
      if (!text && mine(t)) { name.value = t.name; return; }
      if (text !== Fields.tabName(t)) change({ name: !mine(t) && (!text || text === plain) ? null : text });
      if (!text) name.value = plain;
    };
    if (naming && info.mine) { naming = false; name.focus(); name.select(); }
    var is = $("layIcons");
    is.textContent = "";
    Fields.ICONS.forEach(function (id) {
      var on = Fields.tabIcon(t) === id, b = el("button", on ? "on" : "");
      b.type = "button";
      b.setAttribute("aria-label", id);
      b.setAttribute("aria-pressed", String(on));
      b.appendChild(icon(id));
      b.onclick = function () { if (!on) change({ icon: !mine(t) && id === Fields.tabIcon({ id: cur }) ? null : id }); };
      is.appendChild(b);
    });
    $("layLeft").disabled = !at;
    $("layRight").disabled = at === v.tabs.length - 1;
    $("layLeft").onclick = function () { store(Fields.moved(view(), cur, -1)); };
    $("layRight").onclick = function () { store(Fields.moved(view(), cur, 1)); };
    var off = $("layOff");
    off.textContent = t.off ? T("Einblenden") : T("Ausblenden");
    off.disabled = cur === "main" || !!t.off && full && Fields.exists(t, f);
    off.title = cur === "main" ? T("Die Übersicht bleibt immer sichtbar: Quests und Fundorte öffnen sich dort.") : "";
    off.onclick = function () { change({ off: t.off ? null : true }); };
    $("layDel").hidden = !mine(t);
    $("layDel").onclick = function () {
      var id = cur;
      cur = "main";
      store({ tabs: view().tabs.filter(function (x) { return x.id !== id; }) });
    };
  }
  var named = "";                                                    // Reiter, dessen Name im Eingabefeld steht
  var naming = false;                                                // neuer Reiter: Der Name lässt sich gleich eintippen
  // Vorschau eines festen Reiters: welche Inhalte dort stehen und wie sie heißen
  function fixed(z) {
    var on = { craft: ["craft", "stock"], chest: ["all", "kept"], kept: ["map", "kept"], macros: ["map", "macros"] }[cur], f = facts();
    var main = view().tabs.filter(function (t) { return t.id === "main"; })[0].layout;
    return { l: { split: "B", width: main ? main.width : "s", height: "auto", fields: on, zoom: on.map(function (b) { return b === "map" ? 100 : z; }) },
      texts: cur === "chest" ? [T("Alles zusammen"), T("Kisten")] : on.map(function (b) { return Fields.label(b, f); }) };
  }

  // Während eines Klicks nicht neu zeichnen: Verlässt der Klick das Namensfeld, wird gespeichert, und der angeklickte Knopf wäre sonst schon ersetzt
  var held = false, late = false;
  document.addEventListener("pointerdown", function () { held = true; }, true);
  ["pointerup", "pointercancel"].forEach(function (n) {
    document.addEventListener(n, function () { setTimeout(function () { held = false; if (late && active) render(); }, 0); }, true);
  });
  function render() {
    late = held;
    if (!info || held) return;
    if (!entry()) cur = "main";
    var gs = $("layGame"), ds = $("layDev"), f = facts(), t = entry(), free = Fields.free(cur), s = size(), d = preview();
    var show = free ? { l: layout() } : fixed(t.zoom), l = show.l;
    gs.textContent = ds.textContent = "";
    info.games.forEach(function (g) { gs.appendChild(option(g.id, g.name)); });
    gs.value = game;
    ds.appendChild(option("", T("Alle Tablets")));
    info.devices.forEach(function (x) {
      ds.appendChild(option(x.id, x.name + (x.size ? " · " + x.size.join(" × ") : "") + " · " + (x.connected ? T("verbunden") : T("getrennt"))));
    });
    ds.value = dev;

    tabs(f);
    $("layFree").hidden = !free;
    $("layFixed").hidden = free;
    $("layWhat").textContent = free ? T("Inhalt") : T("Größe");
    if (free) picks(l, f, s); else {
      $("layFields").textContent = "";
      $("layFields").appendChild(sizes(t.zoom, function (z) { change({ zoom: z }); }));
    }

    var up = Fields.tall(s[0], s[1]), pv = $("layPreview");
    pv.textContent = "";
    pv.appendChild(draw(Fields.adapt(l, s[0], s[1]), up ? 340 : 560, true, show.texts));
    $("layInfo").textContent = d && d.size ? T("Vorschau: {0}, nutzbare Fläche {1} × {2}", d.name, s[0], s[1])
      : T("Dieses Tablet hat seine Größe noch nicht gemeldet. Öffne dort einmal die Kachel „Panel“.");

    var notes = $("layNotes"), lines = [];
    notes.textContent = "";
    info.devices.forEach(function (x) {
      if (dev && x.id !== dev) return;
      if (!dev && x.view) return lines.push(T("{0} hat ein eigenes Layout, Änderungen hier gelten dort nicht.", x.name));
      if (x.swapped.indexOf(cur) >= 0) lines.push(T("{0}: Dort wurde dieser Reiter am Tablet umgestellt. Die nächste Änderung hier gilt wieder auch dort.", x.name));
      var a = free && l.split !== "C" && x.size && Fields.adapt(l, x.size[0], x.size[1]);
      if (a && (a.width !== l.width || a.height !== l.height)) lines.push(T("{0} ist kleiner und nimmt von selbst die nächste passende Größe.", x.name));
    });
    if (Fields.shown(view(), f).length > Fields.SHOWN) lines.push(T("Mehr als fünf Reiter sind sichtbar, ihre Namen werden am Tablet abgeschnitten."));
    lines.forEach(function (t) { notes.appendChild(el("p", "hint", t)); });

    $("layUndo").disabled = !(back[spot()] || []).length;
    $("layReset").disabled = !own();
    $("layReset").textContent = dev ? T("Wieder das Layout für alle Tablets") : T("Zurück zur Vorlage");
    $("layOwn").hidden = !dev || own();
    $("layState").textContent = dev ? own() ? T("Eigenes Layout für dieses Tablet") : T("Hier gilt das Layout für alle Tablets. Eine Änderung legt ein eigenes an.")
      : own() ? T("Eigenes Layout für dieses Spiel") : f.kind === "survival" ? T("Vorlage „Survival“") : T("Vorlage „Rollenspiel“");
  }
  function sizes(now, fn, bad) {
    var row = el("div", "sizes");
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", T("Größe"));
    Fields.ZOOMS.forEach(function (z) {
      var no = bad && now !== z ? bad(z) : "", b = el("button", "small" + (now === z ? " on" : " ghost"), z + " %");
      b.type = "button";
      b.disabled = !!no;
      b.title = no;
      b.setAttribute("aria-pressed", String(now === z));
      b.onclick = function () { if (now !== z) fn(z); };
      row.appendChild(b);
    });
    return row;
  }
  function there(id, f) { return Fields.options(f).indexOf(id) >= 0 || (f.boxes || []).some(function (b) { return "box:" + b.id === id; }); }      // einzelne Kisten stehen nicht mehr zur Wahl, eingestellte gelten weiter
  // Aufteilung, Breite, Höhe und Inhalte eines Reiters aus Feldern
  function picks(l, f, s) {
    var key = spot() + "/" + cur, was = more[key] = more[key] || { fields: [], zoom: [], height: "auto" };
    choices("laySplit", Fields.splits(l, f), function (v) {
      var n = Fields.split(l, v, f);
      for (var i = Fields.COUNT[l.split]; i < Fields.COUNT[v]; i++) {
        var id = was.fields[i];
        if (id && l.fields.indexOf(id) < 0 && there(id, f)) n = Fields.size(Fields.put(n, i, id, f), i, was.zoom[i]);
      }
      var same = Fields.change(n, { height: was.height });
      return v !== "A" || l.split === "A" || why(same) ? n : same;
    }, { A: T("Drei Felder"), B: T("Zwei Felder"), C: T("Ein Feld") }, l.split);
    l.fields.forEach(function (id, i) { was.fields[i] = id; was.zoom[i] = l.zoom[i]; });
    if (l.split === "A") was.height = l.height;
    var up = Fields.tall(s[0], s[1]);
    $("layWidthRow").hidden = up || l.split === "C";
    choices("layWidth", Fields.WIDTHS, function (v) { return Fields.change(l, { width: v }); }, { s: T("Schmal"), m: T("Mittel"), l: T("Breit") }, l.width);
    $("layHeightRow").hidden = l.split !== "A";
    choices("layHeight", Fields.HEIGHTS, function (v) { return Fields.change(l, { height: v }); },
      { auto: T("Automatisch"), "1": "1/3 : 2/3", "2": T("Halb : halb"), "3": "2/3 : 1/3" }, l.height);

    var fs = $("layFields");
    fs.textContent = "";
    l.fields.forEach(function (id, i) {
      var lab = el("label", "", l.split === "C" ? T("Feld") : i === 0 ? T("Großes Feld") : l.split === "B" ? T("Daneben") : i === 1 ? T("Oben") : T("Unten")), sel = el("select");
      Fields.options(f).forEach(function (o) {
        if (i && o === "map") return;                                // die Karte braucht das große Feld
        var bad = o === id ? "" : why(Fields.put(l, i, o, f)), x = option(o, Fields.label(o, f) + (bad ? " – " + bad : ""));
        x.disabled = !!bad;
        sel.appendChild(x);
      });
      if (Fields.options(f).indexOf(id) < 0) sel.appendChild(option(id, there(id, f) ? Fields.label(id, f) : T("Kiste, die es nicht mehr gibt")));
      sel.value = id;
      sel.onchange = function () { save(Fields.put(l, i, sel.value, f)); };
      lab.appendChild(sel);
      fs.appendChild(lab);
      if (id === "map") return;                                      // die Karte hat keine Größe
      fs.appendChild(sizes(l.zoom[i], function (z) { save(Fields.size(l, i, z)); }, function (z) { return why(Fields.size(l, i, z)); }));
    });
  }
  function ask() { if (api.isOpen()) api.send({ t: "fields_get", game: wanted || game }); }
  function onMessage(m) {
    if (m.t === "fields") {
      if (m.saved && m.game !== game) return true;                   // in einem anderen Fenster gespeichert, hier steht ein anderes Spiel
      if (m.mine) asked.shift();
      if (m.mine && asked.length) return true;                       // die nächste Antwort ist schon unterwegs und neuer
      info = m;
      m.facts.boxes = m.facts.boxes.map(function (b, i, all) { return { id: b.id, title: Fields.boxName(b, all) }; });
      game = m.game;
      wanted = null;
      if (dev && !device(dev)) dev = "";
      if (active) render();
      if (active && m.mine) api.status(T("Gespeichert – Tablet aktualisiert sich"), "ok");
      return true;
    }
    if (m.t === "error" && /^fields_/.test(m.req || "")) {
      var save = m.req === "fields_save";
      api.status(save ? T("Nicht gespeichert: {0}", m.msg) : m.msg, "err");
      if (save) { if (asked.length) failed(asked.shift()); naming = false; }
      if (save) ask();                                               // Auswahl zeigt wieder, was gilt
      return true;
    }
    return false;
  }
  function init(a) {
    api = a;
    $("layGame").onchange = function () { wanted = this.value; api.status("", ""); ask(); };
    $("layDev").onchange = function () { dev = this.value; api.status("", ""); render(); };
    $("layReset").onclick = function () { store(null); };
    $("layOwn").onclick = function () { store(view()); };
    $("layUndo").onclick = function () {
      var step = steps(spot()).slice(-1)[0];
      if (step) store(step.was, step);
    };
    $("layName").onkeydown = function (e) { if (e.key === "Enter") this.blur(); };
  }
  function activate() { active = true; ask(); render(); }
  function deactivate() { active = false; }
  function preset(g) { wanted = g; }                                 // vom Tablet geöffnet
  function onOpen() { while (asked.length) failed(asked.pop()); if (active) ask(); }

  window.LayoutEditor = { init: init, onOpen: onOpen, onMessage: onMessage, activate: activate, deactivate: deactivate, preset: preset, refresh: function () { if (active) ask(); } };
})();
