"use strict";
// Reiter „Layout“: Felder der Übersicht in der Spiel-Ansicht, je Spiel und auf Wunsch je Tablet. Jede Änderung wird sofort gespeichert und
// erscheint am Tablet. Regeln und Maße: /lib/fields.js, Speichern: bridge/fields.py.
(function () {
  var api = null, active = false, info = null, game = "", dev = "", wanted = null;      // dev "" = alle Tablets
  var third = {};                                                    // drittes Feld merken, solange B gewählt ist: {"spiel/gerät": [Baustein, Größe, Höhe]}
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
  function shared() { return info.all || Fields.template(info.facts); }
  function saved() { var d = dev && device(dev); return d && d.layout || shared(); }
  function layout() { return Fields.fill(saved(), info.facts); }     // was es gerade nicht gibt, zeigt einen Ersatz
  function own() { var d = dev && device(dev); return !!(d ? d.layout : info.all); }
  // Vorschau: gewähltes Tablet, bei „alle“ das Hauptgerät, sonst das erste mit bekannter Größe
  function preview() {
    var known = info.devices.filter(function (d) { return d.size; });
    return dev ? device(dev) : known.filter(function (d) { return d.main; })[0] || known[0] || null;
  }
  function size() { var d = preview(); return d && d.size || STANDARD; }

  function save(l) {
    if (!api.isOpen()) { api.status(T("Keine Verbindung zur Bridge – nicht gespeichert"), "err"); return; }
    api.send({ t: "fields_save", game: game, dev: dev || null, layout: l && Fields.keep(saved(), layout(), l) });
  }
  // Grund, warum es auf diesem Tablet nicht passt. Passt schon das jetzige nicht, ist nichts gesperrt: Sonst käme man nicht mehr heraus.
  function why(l) {
    var bad = !Fields.trouble(layout(), size()[0], size()[1]) && Fields.trouble(l, size()[0], size()[1]);
    return !bad ? "" : bad.width ? T("Das große Feld würde zu schmal") : T("{0}: braucht mehr Höhe", Fields.label(bad.id, info.facts));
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
  function draw(l, width, names) {
    var s = size(), k = width / s[0], up = Fields.tall(s[0], s[1]), box = el("div", "lay" + (names ? " big" : "")), sum = Fields.room(s[0], s[1]);
    var side = up ? .52 : Fields.side(s[0], l.width) / s[0], hs = Fields.parts(l, s[0], s[1]);
    box.style.width = width + "px";
    box.style.height = Math.round(s[1] * k) + "px";
    function cell(x, y, w, h, i) {
      var c = el("div", "f" + (i === 0 ? " main" : ""));
      c.style.left = x * 100 + "%"; c.style.top = y * 100 + "%"; c.style.width = w * 100 + "%"; c.style.height = h * 100 + "%";
      if (names) {
        c.appendChild(el("span", "", Fields.label(l.fields[i], info.facts) + (l.zoom[i] === 100 ? "" : " · " + l.zoom[i] + " %")));
        if (l.fields[i] !== "map") c.appendChild(mock(l.fields[i], k * l.zoom[i] / 100, i));
      }
      box.appendChild(c);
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

  function render() {
    if (!info) return;
    var gs = $("layGame"), ds = $("layDev"), f = info.facts, l = layout(), s = size(), d = preview();
    gs.textContent = ds.textContent = "";
    info.games.forEach(function (g) { gs.appendChild(option(g.id, g.name)); });
    gs.value = game;
    ds.appendChild(option("", T("Alle Tablets")));
    info.devices.forEach(function (x) {
      ds.appendChild(option(x.id, x.name + (x.size ? " · " + x.size.join(" × ") : "") + " · " + (x.connected ? T("verbunden") : T("getrennt"))));
    });
    ds.value = dev;

    choices("laySplit", ["A", "B"], function (v) {
      var n = Fields.split(l, v, f), was = third[game + "/" + dev];
      if (v !== "A" || l.split !== "B" || !was || l.fields.indexOf(was[0]) >= 0 || Fields.options(f).indexOf(was[0]) < 0) return n;
      n = Fields.size(Fields.put(n, 2, was[0], f), 2, was[1]);
      var same = Fields.change(n, { height: was[2] });
      return why(same) ? n : same;
    }, { A: T("Drei Felder"), B: T("Zwei Felder") }, l.split);
    if (l.split === "A") third[game + "/" + dev] = [l.fields[2], l.zoom[2], l.height];
    var up = Fields.tall(s[0], s[1]);
    $("layWidthRow").hidden = up;
    choices("layWidth", Fields.WIDTHS, function (v) { return Fields.change(l, { width: v }); }, { s: T("Schmal"), m: T("Mittel"), l: T("Breit") }, l.width);
    $("layHeightRow").hidden = l.split === "B";
    choices("layHeight", Fields.HEIGHTS, function (v) { return Fields.change(l, { height: v }); },
      { auto: T("Automatisch"), "1": "1/3 : 2/3", "2": T("Halb : halb"), "3": "2/3 : 1/3" }, l.height);

    var fs = $("layFields");
    fs.textContent = "";
    l.fields.forEach(function (id, i) {
      var lab = el("label", "", i === 0 ? T("Großes Feld") : l.split === "B" ? T("Daneben") : i === 1 ? T("Oben") : T("Unten")), sel = el("select");
      Fields.options(f).forEach(function (o) {
        if (i && o === "map") return;                                // die Karte braucht das große Feld
        var bad = o === id ? "" : why(Fields.put(l, i, o, f)), x = option(o, Fields.label(o, f) + (bad ? " – " + bad : ""));
        x.disabled = !!bad;
        sel.appendChild(x);
      });
      if (Fields.options(f).indexOf(id) < 0) sel.appendChild(option(id, T("Kiste, die es nicht mehr gibt")));
      sel.value = id;
      sel.onchange = function () { save(Fields.put(l, i, sel.value, f)); };
      lab.appendChild(sel);
      fs.appendChild(lab);
      if (id === "map") return;                                      // die Karte hat keine Größe
      var row = el("div", "sizes");
      row.setAttribute("role", "group");
      row.setAttribute("aria-label", T("Größe"));
      Fields.ZOOMS.forEach(function (z) {
        var next = Fields.size(l, i, z), b = el("button", "small" + (l.zoom[i] === z ? " on" : " ghost"), z + " %"), bad = l.zoom[i] === z ? "" : why(next);
        b.type = "button";
        b.disabled = !!bad;
        b.title = bad;
        b.setAttribute("aria-pressed", String(l.zoom[i] === z));
        b.onclick = function () { if (l.zoom[i] !== z) save(next); };
        row.appendChild(b);
      });
      fs.appendChild(row);
    });

    var pv = $("layPreview");
    pv.textContent = "";
    pv.appendChild(draw(Fields.adapt(l, s[0], s[1]), up ? 340 : 560, true));
    $("layInfo").textContent = d && d.size ? T("Vorschau: {0}, nutzbare Fläche {1} × {2}", d.name, s[0], s[1])
      : T("Dieses Tablet hat seine Größe noch nicht gemeldet. Öffne dort einmal die Kachel „Panel“.");

    var notes = $("layNotes"), lines = [];
    notes.textContent = "";
    info.devices.forEach(function (x) {
      if (dev && x.id !== dev) return;
      if (!dev && x.layout) return lines.push(T("{0} hat ein eigenes Layout, Änderungen hier gelten dort nicht.", x.name));
      if (x.swapped) lines.push(T("{0}: Dort wurde am Tablet ein Feld umgestellt. Die nächste Änderung hier gilt wieder auch dort.", x.name));
      var a = x.size && Fields.adapt(l, x.size[0], x.size[1]);
      if (a && (a.width !== l.width || a.height !== l.height)) lines.push(T("{0} ist kleiner und nimmt von selbst die nächste passende Größe.", x.name));
    });
    lines.forEach(function (t) { notes.appendChild(el("p", "hint", t)); });

    $("layReset").disabled = !own();
    $("layReset").textContent = dev ? T("Wieder das Layout für alle Tablets") : T("Zurück zur Vorlage");
    $("layOwn").hidden = !dev || own();
    $("layState").textContent = dev ? own() ? T("Eigenes Layout für dieses Tablet") : T("Hier gilt das Layout für alle Tablets. Eine Änderung legt ein eigenes an.")
      : own() ? T("Eigenes Layout für dieses Spiel") : f.kind === "survival" ? T("Vorlage „Survival“") : T("Vorlage „Rollenspiel“");
  }

  function ask() { if (api.isOpen()) api.send({ t: "fields_get", game: wanted || game }); }
  function onMessage(m) {
    if (m.t === "fields") {
      if (m.saved && m.game !== game) return true;                   // in einem anderen Fenster gespeichert, hier steht ein anderes Spiel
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
      if (save) ask();                                               // Auswahl zeigt wieder, was gilt
      return true;
    }
    return false;
  }
  function init(a) {
    api = a;
    $("layGame").onchange = function () { wanted = this.value; api.status("", ""); ask(); };
    $("layDev").onchange = function () { dev = this.value; api.status("", ""); render(); };
    $("layReset").onclick = function () { save(null); };
    $("layOwn").onclick = function () { save(layout()); };
  }
  function activate() { active = true; ask(); render(); }
  function deactivate() { active = false; }
  function preset(g) { wanted = g; }                                 // vom Tablet geöffnet
  function onOpen() { if (active) ask(); }

  window.LayoutEditor = { init: init, onOpen: onOpen, onMessage: onMessage, activate: activate, deactivate: deactivate, preset: preset };
})();
