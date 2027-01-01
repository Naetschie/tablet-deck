"use strict";
// Reiter und Felder der Spiel-Ansicht: Bausteine, Vorlagen und was auf welches Tablet passt. Ohne DOM, gemeinsam genutzt von der
// Seite /merken/ und dem Editor-Reiter „Layout“. Aufbau von Ansicht und Layout, Prüfen und Speichern: bridge/fields.py.
// f (Fakten zum Spiel): {kind: rpg | survival, map: Karte vorhanden, chests: Kisten, bags: Rucksäcke einer Runde, crafts: Rezepte, boxes: [{id, title}],
// pc: Fenster am PC, dort gibt es keine Makros}
// Browser: window.Fields, Node: module.exports (Tests: tests/js/fields.test.js)
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Fields = factory();
})(typeof self !== "undefined" ? self : this, function () {
  var COUNT = { A: 3, B: 2, C: 1 }, WIDTHS = ["s", "m", "l"], HEIGHTS = ["auto", "1", "2", "3"], ZOOMS = [60, 75, 100, 125];
  var PART = { "1": 1 / 3, "2": 1 / 2, "3": 2 / 3 };                 // Anteil des oberen Feldes
  // Kleinste brauchbare Höhe eines Feldes in der Spalte: Kopf (56) und eine Zeile Inhalt
  var MIN = { bag: 146, bags: 146, all: 146, box: 146, stock: 116, craft: 220, quests: 116, marks: 104, kept: 116, macros: 136 };
  var LEFT = 380;                                                     // so breit bleibt das große Feld mindestens

  // Reiter: Übersicht und eigene (u1 …) bestehen aus Feldern, die anderen vier sind fest gebaut und haben nur eine Größe
  var TABS = ["main", "craft", "chest", "kept", "macros"], OWN_MAX = 5, SHOWN = 5;     // mehr als fünf passen nicht nebeneinander
  var ICONS = ["quest", "hammer", "chest", "bookmark", "keyboard", "map", "pin", "grid", "star", "heart", "flag", "shield", "home", "zap", "target", "timer", "pencil", "globe"];
  var ICON = { main: "quest", craft: "hammer", chest: "chest", kept: "bookmark", macros: "keyboard" };
  function free(id) { return id === "main" || id[0] === "u"; }
  function view(v) {                                                  // null = Vorlage
    return v || { tabs: TABS.map(function (id) { return free(id) ? { id: id, layout: null } : { id: id, zoom: 100 }; }) };
  }
  function tabName(t) {
    return t.name || { main: T("Übersicht"), craft: T("Rezepte"), chest: T("Kisten"), kept: T("Gemerkt"), macros: T("Makros") }[t.id] || t.id;
  }
  function tabIcon(t) { return t.icon || ICON[t.id] || "star"; }
  function exists(t, f) { return t.id === "craft" ? !!f.crafts : t.id === "chest" ? !!f.chests : t.id === "macros" ? !f.pc : true; }      // Rezepte etwa erst, wenn eins gelesen ist
  function shown(v, f) { return v.tabs.filter(function (t) { return !t.off && exists(t, f); }); }

  // Spiele schreiben Titel gern in Großbuchstaben: hier in normaler Schreibweise, das spart Platz und liest sich leichter
  function calm(text) {
    var big = (text.match(/\p{Lu}/gu) || []).length, small = (text.match(/\p{Ll}/gu) || []).length;
    if (big < 3 || big < 3 * small) return text;
    var n = 0;
    return text.replace(/[\p{L}\p{M}'’]+/gu, function (w) {
      if (n++ && /^(of|the|a|an|and|or|in|on|to|at|for|from|by|with|der|die|das|den|dem|des|ein|eine|einen|einem|einer|und|oder|im|am|zu|zum|zur|von|vom|für|mit|auf|aus|bei|nach)$/i.test(w)) return w.toLowerCase();
      if (/^[IVX]+$/.test(w) && w !== "I") return w;                 // Teil II
      return w[0] + w.slice(1).toLowerCase();
    });
  }
  function boxName(b, boxes) {                                        // gleichnamige Kisten bekommen eine Nummer
    var same = boxes.filter(function (x) { return x.title === b.title; }), n = same.indexOf(b);
    return calm(b.title) + (same.length > 1 && n >= 0 ? " " + (n + 1) : "");
  }
  function sort(id) { return id.split(":")[0]; }
  function label(id, f) {
    if (sort(id) === "box") {
      var b = (f.boxes || []).filter(function (x) { return "box:" + x.id === id; })[0];
      return b ? b.title : T("Kiste");
    }
    return { map: f.map ? T("Karte") : T("Gewählter Eintrag"), bag: T("Rucksack"), bags: T("Alle Rucksäcke"), all: T("Alle Kisten"), stock: T("Bestand"), craft: T("Rezepte"),
      quests: T("Quests"), marks: T("Markierungen"), kept: T("Gemerkt"), macros: T("Makros") }[id];
  }
  // Bausteine, die es bei diesem Spiel gibt. Einzelne Kisten stehen nicht mehr zur Wahl (bei zehn Kisten zehn Knöpfe), eingestellte bleiben
  function options(f) {
    var out = ["map", "quests"];
    if (f.map) out.push("marks");
    if (f.chests) out.push("bag");
    if (f.chests && f.bags) out.push("bags");
    if (f.chests) out.push("all");
    if (f.crafts) out.push("craft", "stock");
    out.push("kept");
    if (!f.pc) out.push("macros");
    return out;
  }
  function template(f) {
    var side = f.kind === "survival" ? (f.chests ? ["bag", "quests"] : f.map ? ["marks", "quests"] : ["quests"])
      : f.map ? ["quests", "marks"] : ["quests"];
    return { split: side.length > 1 ? "A" : "B", width: "s", height: "auto", fields: ["map"].concat(side), zoom: ["map"].concat(side).map(function () { return 100; }) };
  }
  // Reiter um einen Platz nach links (-1) oder rechts (1)
  function moved(v, id, by) {
    var all = view(v).tabs.slice(), at = all.map(function (t) { return t.id; }).indexOf(id);
    if (at < 0 || !all[at + by]) return { tabs: all };
    all.splice(at + by, 0, all.splice(at, 1)[0]);
    return { tabs: all };
  }
  // Layout eines Reiters aus Feldern. Ohne eigenes, und wenn es den Reiter gerade nicht mehr gibt, die Vorlage
  function given(v, id, f) {
    var t = view(v).tabs.filter(function (x) { return x.id === id; })[0];
    return t && t.layout || template(f);
  }
  // Am PC gibt es ohne Karte, Kisten und Makros nur drei Bausteine: Ein Feld, für das keiner übrig ist, fällt weg.
  function trim(l) {
    var on = l.fields.map(function (b, i) { return b || !i; }), pick = function (x, i) { return on[i]; }, fields = l.fields.filter(pick);
    if (fields.length === l.fields.length) return l;
    return with_(l, { split: " CB"[fields.length], height: "auto", fields: fields, zoom: l.zoom.filter(pick) });
  }
  // Was es bei diesem Spiel nicht gibt, weicht dem ersten freien Baustein. Eine verschwundene Kiste bleibt stehen, die Seite sagt es dazu.
  function fill(l, f) {
    var have = options(f), used = l.fields.filter(function (b) { return have.indexOf(b) >= 0; });
    return trim(with_(l, { fields: l.fields.map(function (b, i) {
      if (have.indexOf(b) >= 0 || sort(b) === "box" && f.chests) return b;
      var free = have.filter(function (x) { return used.indexOf(x) < 0 && (!i || x !== "map"); })[0];
      used.push(free);
      return free;
    }) }));
  }
  // l wurde aus der Anzeige shown = fill(saved) geändert: Wo nur der Ersatz stehen blieb, bleibt gespeichert, was der Nutzer wollte.
  // Rezepte etwa kommen so mit dem nächsten Rezept zurück.
  function keep(saved, shown, l) {
    var zoom = with_(l, {}).zoom;
    return with_(l, { fields: l.fields.map(function (b, i) {
      var was = saved.fields[i];
      if (b !== shown.fields[i] || !was || was === b || l.fields.indexOf(was) >= 0) return b;
      if (b === "map") zoom[i] = with_(saved, {}).zoom[i];            // die Karte als Ersatz steht immer auf 100
      return was;
    }), zoom: zoom });
  }
  function with_(l, more) {
    var out = { split: l.split, width: l.width, height: l.height, fields: l.fields.slice() };
    Object.keys(more).forEach(function (k) { out[k] = more[k]; });
    var zoom = more.zoom || l.zoom || [];                            // Größe des Inhalts je Feld in Prozent, die Karte bleibt immer bei 100
    out.zoom = out.fields.map(function (b, i) { return b === "map" ? 100 : zoom[i] || 100; });
    return out;
  }
  // Baustein in ein Feld setzen. Steht er schon woanders, tauschen die beiden samt Größe; die Karte kann aber nur ins große Feld.
  function put(l, i, id, f) {
    var fields = l.fields.slice(), was = fields[i], j = fields.indexOf(id), zoom = with_(l, {}).zoom, z = zoom[i];
    if (j === i || i && id === "map") return l;
    fields[i] = id;
    if (j >= 0) fields[j] = j && was === "map" ? options(f).filter(function (x) { return x !== "map" && fields.indexOf(x) < 0; })[0] : was;
    if (j >= 0) { zoom[i] = zoom[j]; zoom[j] = z; }
    return trim(with_(l, { fields: fields, zoom: zoom }));
  }
  function size(l, i, z) {                                            // Inhalt eines Feldes größer oder kleiner
    var zoom = with_(l, {}).zoom;
    zoom[i] = z;
    return with_(l, { zoom: zoom });
  }
  function head(z) { return Math.max(80, Math.min(100, z)); }         // Der Kopf bleibt groß genug zum Tippen
  function splits(l, f) {                                             // Aufteilungen, für die es genug Bausteine gibt
    return Object.keys(COUNT).filter(function (s) { return COUNT[s] <= options(f).length - (l.fields[0] === "map" ? 0 : 1); });
  }
  // Aufteilung wechseln: Ein drittes Feld bekommt den ersten freien Baustein, die Höhen verteilen sich danach wieder nach Inhalt
  function split(l, to, f) {
    var fields = l.fields.slice(0, COUNT[to]);
    while (fields.length < COUNT[to]) fields.push(options(f).filter(function (x) { return x !== "map" && fields.indexOf(x) < 0; })[0]);
    return with_(l, { split: to, height: to === l.split ? l.height : "auto", fields: fields });
  }

  // ---------------- Maße. w, h: Fläche der Seite, so wie das Tablet sie meldet
  function tall(w, h) { return h > w; }                               // hochkant steht die Spalte unten (merken.css)
  function side(w, width) { return width === "s" ? 312 : Math.round(width === "m" ? Math.max(356, w * .4) : Math.max(412, w * .48)); }
  function room(w, h) { return (tall(w, h) ? h * .52 : h) - 150; }    // Höhe der Felder in der Spalte, ohne Reiter und Werkzeuge
  function parts(l, w, h) {                                           // Höhen der Felder in der Spalte
    var all = room(w, h), p = PART[l.height] || .5;
    if (l.split === "C") return [];
    return l.split === "B" ? [all] : [all * p, all * (1 - p)];
  }
  // Warum das so nicht geht, oder null: {width: true} oder {id: Baustein, dem die Höhe fehlt}
  function trouble(l, w, h) {
    if (l.split === "C") return null;
    if (!tall(w, h) && l.width !== "s" && w - side(w, l.width) < LEFT) return { width: true };
    if (l.split === "B" || l.height === "auto") return null;          // „auto“ verteilt nach Inhalt, jedes Feld scrollt für sich
    var hs = parts(l, w, h), z = with_(l, {}).zoom;
    var bad = l.fields.slice(1).filter(function (b, i) { return hs[i] < (56 * head(z[i + 1]) + (MIN[sort(b)] - 56) * z[i + 1]) / 100; })[0];
    return bad ? { id: bad } : null;
  }
  // Nächste passende Größe für dieses Tablet
  function adapt(l, w, h) {
    var out = with_(l, {});
    while (l.split !== "C" && !tall(w, h) && out.width !== "s" && w - side(w, out.width) < LEFT) out.width = WIDTHS[WIDTHS.indexOf(out.width) - 1];
    if (trouble(out, w, h)) out.height = trouble(with_(out, { height: "2" }), w, h) ? "auto" : "2";
    return out;
  }

  return { TABS: TABS, ICONS: ICONS, OWN_MAX: OWN_MAX, SHOWN: SHOWN, free: free, view: view, given: given, moved: moved, tabName: tabName, tabIcon: tabIcon, exists: exists, shown: shown, COUNT: COUNT, WIDTHS: WIDTHS, HEIGHTS: HEIGHTS, ZOOMS: ZOOMS, PART: PART, label: label, options: options, template: template, fill: fill, keep: keep, calm: calm, boxName: boxName, put: put, size: size, head: head, split: split, splits: splits,
    change: with_, tall: tall, side: side, room: room, parts: parts, trouble: trouble, adapt: adapt };
});
