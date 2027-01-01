"use strict";
// Panel zum laufenden Spiel: Karte, Bilder, Notizen und Makros (bridge/keep.py). Rahmen und Text entstehen am PC.
// Links steht die Karte, die Reiter wechseln nur die Spalte. Ein angetippter Eintrag öffnet sich als Popup darüber.
// „Übersicht“ und eigene Reiter bestehen aus Feldern mit frei wählbaren Bausteinen, die übrigen vier Reiter haben nur eine Größe
// (Ansicht und Layout: /lib/fields.js, eingestellt im Editor am PC).
// Nur „Rezepte“ und „Kisten“ nehmen auch den Platz der Karte: links Rezepte oder Inhalt, in der Spalte der Bestand oder die Kisten.
// In einer Runde hat „Kisten“ drei Ansichten: Kisten, Rucksäcke (alle nebeneinander) und Tauschen (in der Spalte die Wahl, links die Übergaben).
// Die Karte zeichnet nicht diese Seite: Sie meldet nur, wo Platz ist (keep_map_box), der Launcher legt dort seine
// Karten-Kachel darüber und spart nur die gemeldete Fläche des Popups aus. Auswahl und Meldungen stehen in der Spalte.
(function () {
  var report = false;                       // „Problem melden“ ist am PC eingeschaltet
  var sent = null, sentTimer = 0;           // unterwegs, die Antwort fehlt noch
  function wrote(text, id) {                // Text dazu: bleibt, bis die Meldung sicher liegt, auch beim Wechsel auf die Tasten und zurück. id: genau so abgeschickt
    try {
      if (text !== undefined) { sessionStorage.setItem("meldung", text); sessionStorage.setItem("meldung-id", id || ""); }
      return sessionStorage.getItem("meldung") || "";
    } catch (e) { return ""; }
  }
  var $ = function (id) { return document.getElementById(id); };
  var reading = false, wasReading = false, ending = false, endTimer = 0;               // der Hub liest gerade beim Scrollen mit
  var state = { items: [], notes: [], quests: [], recipes: [], stock: [], marks: [], hide: [], macros: { game: [], all: [] } }, tab = "main";
  var old = false;                            // Liste „Erledigt“ offen: "quests" oder "things"
  var open = false, far = false, lit = null;  // Popup über der Karte offen, „Weiter weg“ ausgeklappt, gerade neu
  var placing = null, boxSent = "";           // {kind, id} oder {mark: Name oder null, n}: Tipps auf die Karte setzen einen Ort
  var pick = null, tapped = null, page = 0, known = null;    // gezeigter Eintrag, Seite, schon bekannte Bilder und Notizstände
  var found = null, craftAt = 0;              // gesuchtes Material {name, n, id: aus diesem Rezept}, Stelle im Reiter „Rezepte“
  var chest = 0, wanted = "", chestAt = 0;     // gezeigte Kiste (0 = alle zusammen), Suchwort, Stelle im Reiter „Kisten“
  var desk = "boxes", who = "";                // Ansicht im Reiter „Kisten“: boxes | bags | trade, gezeigter Rucksack ("" = alle, "own" = deiner)
  var trade = null, deal = null, dealt = "";     // Tauschen: {who: Nummern, null = alle, die da sind, things: gewählte Dinge}, Antwort des Hubs, wofür zuletzt gefragt
  var asked = null;                           // angetipptes Ding: Popup „In welcher Kiste?“
  var shutSecs = {};                          // zugeklappte Bereiche der Übersicht, je Spiel am Tablet gemerkt: {"spiel/quests": 1}
  try { shutSecs = JSON.parse(localStorage.getItem("shut")) || {}; } catch (e) {}
  var missed = null;                          // Spiel, in dem zuletzt kein Rezept zu finden war
  var peek = false;                           // „Zum Ort“: Karte zeigen, obwohl im großen Feld etwas anderes steht
  var ends = null, saved = null, sure = null, sureAt = 0, infoTimer = 0;
  var INFO = {
    shot: T("Nimmt auf …"), kept: T("Gemerkt"),
    frame: T("Zieh am PC einen Rahmen um das, was du merken willst"), note: T("Schreib am PC, Enter speichert"),
    error: T("Das hat nicht geklappt. Versuch es noch einmal."), timer: T("Timer abgelaufen"),
    game_back: T("Das Spiel ließ sich nicht nach vorn holen. Klick kurz hinein und tipp noch einmal."),
    gone: T("Das gibt es nicht mehr"),
    pin_refused: T("Die Runde nahm diese Stelle nicht an. Vielleicht ist sie voll."),
    marks_full: T("Mehr als 500 Markierungen je Spiel gehen nicht"),
    edit: T("Am PC öffnet sich der Editor, Reiter „Makros“"),
    layout: T("Am PC öffnet sich der Editor, Reiter „Layout“"),
    layout_hint: T("Einstellen am PC: Editor über das Symbol in der Taskleiste, Reiter „Layout“"),
    edit_hint: T("Anlegen am PC: Editor über das Symbol in der Taskleiste, Reiter „Makros“"),
    nogame: T("Das geht am PC nur, während das Spiel läuft."),
    look: T("Nur ansehen: Zum Einlesen und für Makros erst zurück zum laufenden Spiel."),
    quests_run: T("Liest die Quests …"),
    quests_more: T("Liest mit"),
    quests_none: T("Keine Quest erkannt. Ist das Tagebuch offen und der Rahmen richtig?"),
    recipe_run: T("Liest das Rezept …"), recipe: T("Rezept gelesen"),
    recipe_none: T("Kein Rezept erkannt. Ist im Spiel eins offen?"),
    recipe_frame: T("Zieh am PC einen Rahmen um das ganze Rezept, mit Überschrift und Mengen"),
    read_off: T("Windows kann hier keinen Text erkennen. Es fehlt ein Sprachpaket mit Texterkennung."),
    quests_lost: T("Die Überschrift war nicht im Bild. Tipp hier die Quest an und lies noch einmal ein."),
    read_stopped: T("Der Hub wurde beendet, bevor alles gelesen war. Lies es noch einmal ein."),
    round: T("Das ging gerade nicht. Schau, ob die Runde noch stimmt, und tipp noch einmal."),
    chest_lost: T("Nicht alles aus der Kiste gelesen. Fahr im Spiel noch einmal über die Dinge ohne Namen."),
    read_busy: T("Liest noch. Tipp gleich noch einmal."),
    hint_busy: T("Es laufen schon drei Suchen. Tipp gleich noch einmal."),
    hint_key: T("Hinweise brauchen einen KI-Schlüssel: am PC im Editor unter Einstellungen"),
    hint_none: T("Zu dieser Quest gibt es nichts Verlässliches"),
    hint_error: T("Die KI antwortet nicht. Internet, Schlüssel und Guthaben prüfen."),
    save_run: T("Kopiert den Spielstand …"), saved: T("Backup vom Spielstand gemacht"),
    save_empty: T("Kein Backup: Keine Spielstände gefunden"),
    save_big: T("Kein Backup: Die Spielstände sind größer als 5 GB"),
    save_changing: T("Kein Backup: Die Dateien ändern sich gerade. Versuch es gleich noch einmal."),
    save_error: T("Kein Backup: Fehler beim Kopieren (Einzelheiten im Log am PC)")
  };

  var calm = Fields.calm;
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(text, fn, cls) {
    var b = el("button", cls == null ? "act" : cls, text);
    b.addEventListener("click", fn);
    return b;
  }
  function icon(id) {
    var ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), u = document.createElementNS(ns, "use");
    s.setAttribute("class", "ic");
    u.setAttribute("href", "/lib/icons.svg#" + id);
    s.appendChild(u);
    return s;
  }
  function src(f) { return "/gemerkt/" + state.game + "/" + f; }
  // ---------------- Layout der Übersicht
  function facts() {
    return { kind: state.kind, pc: !!state.pc, map: !!state.map, chests: chests(), bags: desks(), crafts: crafts(),
      boxes: (state.chests ? state.chests.boxes : []).filter(function (b) { return !b.own; }).map(function (b) { return { id: b.id, title: boxName(b) }; }) };
  }
  function entry(id) { return Fields.view(state.view).tabs.filter(function (t) { return t.id === id; })[0]; }
  function first() { return Fields.shown(Fields.view(state.view), facts())[0].id; }
  function made() { return Fields.free(tab); }                                                              // Reiter aus Feldern
  function chosen() { return Fields.given(state.view, made() ? tab : "main", facts()); }
  function wish() { return Fields.fill(chosen(), facts()); }                                                // wie eingestellt
  function plan() { return Fields.adapt(wish(), window.innerWidth, window.innerHeight); }                  // so passt es hier
  function shows(id) { return made() && plan().fields.indexOf(id) >= 0; }
  // Reiter, in dem dieser Baustein steht: der offene, sonst der eingebaute, ist der ausgeblendet, ein eigener
  function home(id) {
    if (tab === id || shows(id)) return tab;
    var other = entry(id).off && Fields.shown(Fields.view(state.view), facts()).filter(function (t) { return t.layout && t.layout.fields.indexOf(id) >= 0; })[0];
    return other ? other.id : id;
  }
  function front() { return made() ? plan().fields[0] : "map"; }                                    // Baustein im großen Feld
  function mapped() { return !!state.map && !wide() && (front() === "map" || !!found || !!placing || peek); }
  function reader() { return !state.map && !wide() && front() === "map"; }                                  // ohne Karte steht dort der gewählte Eintrag

  // Übersicht: Quests (und Gemerktes, wenn es dort steht). Gemerkt: Bilder und Notizen, neueste zuerst
  function entries(done) {
    if (!made() || done && old === "things") return things(done);
    return !done && shows("kept") ? quests(done).concat(things(done)) : quests(done);
  }
  function things(done) {
    return state.items.map(function (x) { return { key: "p" + x.id, kind: "item", ms: x.ms, x: x }; })
      .concat(state.notes.map(function (x) { return { key: "n" + x.id, kind: "note", ms: x.id, x: x }; }))
      .filter(function (e) { return !!e.x.done === done; })
      .sort(function (a, b) { return b.ms - a.ms; });
  }
  function quests(done) {                             // in der Reihenfolge des Tagebuchs
    return state.quests.filter(function (x) { return !!x.done === done; })
      .map(function (x) { return { key: "q" + x.id, kind: "quest", ms: x.id, x: x }; });
  }
  function current() { return entries(!!old).filter(function (e) { return e.key === pick; })[0]; }

  // ---------------- Bild: zwei Finger zoomen, ein Finger schiebt, Doppeltipp, Wischen blättert
  var img = null, z = { s: 1, x: 0, y: 0 }, fingers = {}, from = null, tapAt = 0;
  function place() {
    if (!img || !img.offsetWidth) return;            // verdeckt: keine Maße, Zoom behalten
    var box = $("big").getBoundingClientRect(), w = img.offsetWidth, h = img.offsetHeight;
    var clamp = function (v, size, off, room) {      // Bild bleibt im Feld: kein leerer Rand, solange es größer ist
      return size * z.s <= room ? (room - size * z.s) / 2 - off : Math.min(-off, Math.max(room - size * z.s - off, v));
    };
    z.x = clamp(z.x, w, img.offsetLeft, box.width);
    z.y = clamp(z.y, h, img.offsetTop, box.height);
    img.style.transform = "translate(" + z.x + "px," + z.y + "px) scale(" + z.s + ")";
  }
  function zoomAt(s, cx, cy) {                        // cx, cy: Stelle im Feld, die unter dem Finger bleibt
    s = Math.max(1, Math.min(6, s));
    var ox = cx - img.offsetLeft, oy = cy - img.offsetTop;
    z.x = ox - (ox - z.x) * s / z.s;
    z.y = oy - (oy - z.y) * s / z.s;
    z.s = s;
    place();
  }
  function grip() {
    var p = Object.keys(fingers).map(function (k) { return fingers[k]; }), b = $("big").getBoundingClientRect();
    if (!p.length) return null;
    var q = p[1] || p[0];
    return { n: p.length, x: (p[0].x + q.x) / 2 - b.left, y: (p[0].y + q.y) / 2 - b.top,
      d: Math.hypot(p[0].x - q.x, p[0].y - q.y) };
  }
  $("big").addEventListener("pointerdown", function (e) {
    if (!img) return;
    fingers[e.pointerId] = { x: e.clientX, y: e.clientY };
    try { $("big").setPointerCapture(e.pointerId); } catch (err) {}
    from = grip();
    if (from.n === 1) from.start = { x: e.clientX, y: e.clientY, t: Date.now() };
  });
  $("big").addEventListener("pointermove", function (e) {
    if (!img || !fingers[e.pointerId]) return;
    fingers[e.pointerId] = { x: e.clientX, y: e.clientY };
    var g = grip();
    if (from && g.n === from.n) {
      z.x += g.x - from.x;
      z.y += g.y - from.y;
      if (g.n === 2 && from.d > 0) zoomAt(z.s * g.d / from.d, g.x, g.y); else place();
      g.start = from.start;
    }
    from = g;
  });
  function lift(e) {
    if (!fingers[e.pointerId]) return;
    var s = from && from.n === 1 && from.start;
    delete fingers[e.pointerId];
    from = grip();
    if (!s || !img || e.type === "pointercancel") return;
    var dx = e.clientX - s.x, dy = e.clientY - s.y, b = $("big").getBoundingClientRect();
    if (z.s === 1 && Math.abs(dx) > 60 && Math.abs(dx) > 2 * Math.abs(dy)) return turn(dx < 0 ? 1 : -1);
    if (Math.abs(dx) + Math.abs(dy) > 16 || Date.now() - s.t > 300) return;
    if (Date.now() - tapAt < 350) { zoomAt(z.s > 1 ? 1 : 2.5, e.clientX - b.left, e.clientY - b.top); tapAt = 0; }
    else tapAt = Date.now();
  }
  $("big").addEventListener("pointerup", lift);
  $("big").addEventListener("pointercancel", lift);
  window.addEventListener("resize", place);

  function turn(by) {
    var e = current();
    if (!e || e.kind !== "item" || page + by < 0 || page + by >= e.x.files.length) return;
    page += by;
    drawBig();
  }

  // ---------------- Bild, Notiz oder Quest: Popup über der Karte, ohne Karte links
  function wide() { return tab === "craft" || tab === "chest"; }                       // Reiter ohne Karte
  function visible() { return !wide() && (open || reader()); }
  function chests() { return !!state.chests && (state.kind === "survival" || !!state.chests.boxes.length || !!state.koop); }
  function crafts() { return state.kind === "survival" || !!state.recipes.length; }    // Reiter „Rezepte“: immer oder sobald eins gelesen ist
  function empty(text) {
    img = null;
    fingers = {};
    $("big").textContent = "";
    $("big").appendChild(el("div", "empty", text));
  }
  function drawBig() {
    var e = current(), big = $("big"), acts = $("acts"), pager = $("pager");
    var read = big.querySelector(".text"), top = read && read.scrollTop, was = read && read.dataset.key;    // vor den Knöpfen: ohne sie ist mehr Platz
    acts.textContent = "";
    pager.textContent = "";
    if (state.maplink && reader()) acts.appendChild(button(T("Karte im Browser öffnen"), function () { (window.parent.openMap || window.open)(state.maplink, "_blank", "noopener"); }));
    if (state.pc && (state.learn || state.relearn) && reader()) acts.appendChild(button(T("Mein Zeichen zeigen"), function () { teach("map", !state.learn); }));      // am Tablet steht das bei der Karte
    if (!e && made() && (shows("quests") || !shows("kept"))) {
      empty(state.quests.length ? T("Alle Quests erledigt.") : T("Hier steht nach dem Einlesen, was im Tagebuch zur Quest steht."));
      return;
    }
    if (!e) {
      empty(entries(true).length ? T("Alles erledigt.") : T("Noch nichts gemerkt."));
      return;
    }
    var x = e.x, shown = visible();
    if (e.kind === "quest") drawQuest(big, e, acts);
    else if (e.kind === "note") {
      var t = big.querySelector(".text");
      if (!t || t.dataset.key !== e.key || t.textContent !== x.text) {      // sonst bleibt die Leseposition
        img = null;
        fingers = {};
        big.textContent = "";
        t = el("div", "text", x.text);
        t.dataset.key = e.key;
        big.appendChild(t);
      }
      if (shown && !old) acts.appendChild(button(T("Ändern"), function () { Hub.send({ t: "keep_note", id: x.id }); }));
    } else {
      page = Math.min(page, x.files.length - 1);
      var url = src(x.files[page]);
      if (!img || img.getAttribute("src") !== url) {     // dasselbe Bild behält seinen Zoom
        big.textContent = "";
        fingers = {};
        z = { s: 1, x: 0, y: 0 };
        img = el("img");
        img.alt = "";
        img.draggable = false;
        img.addEventListener("load", place);
        img.src = url;
        big.appendChild(img);
      }
      if (x.files.length > 1) {
        pager.appendChild(button("‹", function () { turn(-1); }, "")).setAttribute("aria-label", T("Vorige Seite"));
        pager.appendChild(el("span", "", T("Seite {0}/{1}", page + 1, x.files.length)));
        pager.appendChild(button("›", function () { turn(1); }, "")).setAttribute("aria-label", T("Nächste Seite"));
      }
      if (shown && !old) acts.appendChild(button(T("+ Seite"), function () { info("shot"); Hub.send({ t: "keep_shot", id: x.id }); }));
    }
    if (shown) { placeButtons(acts, e.kind, x); doneButtons(acts, e.kind, x); }
    var text = big.querySelector(".text"), fresh = big.querySelector(".fresh");
    if (text && was === e.key) text.scrollTop = top;
    if (fresh) fresh.scrollIntoView({ block: "start" });
  }
  // Quest: Tagebuchtext und freigegebene Hinweise. Je Tipp eine Stufe mehr, die nächste kennt nur der PC.
  var STEPS = [T("Schubs"), T("Deutlich"), T("Lösung")];
  function drawQuest(big, e, acts) {
    var x = e.x, was = big.querySelector(".page"), same = was && was.dataset.key === e.key;
    var had = same ? +was.dataset.n : x.hints.length;                                    // neue Stufe
    var p = el("div", "text page");
    img = null;
    fingers = {};
    big.textContent = "";
    p.dataset.key = e.key;
    p.dataset.n = x.hints.length;
    p.appendChild(el("h1", "", calm(x.title)));
    if (x.by || x.group) p.appendChild(el("p", "by", x.by && x.group && x.by !== x.group ? x.by + " · " + calm(x.group) : x.by || calm(x.group)));
    if (!x.text) p.appendChild(el("p", "hint", T("Tipp auf Einlesen und wähl die Quest im Spiel an, dann steht hier ihr Text.")));
    x.text.split("\n").forEach(function (s) {          // Zeichen vor den Aufgaben setzt der Hub
      var m = /^([☐☑☒•]) (.*)$/.exec(s), state = m && { "☐": "todo", "☑": "todo done", "☒": "todo done", "•": "todo point" }[m[1]];
      if (!s) return;
      var row = el(m ? "div" : "p", state || "");
      if (m) {
        var tick = el("span", "tick");
        if (m[1] !== "•") { tick.setAttribute("role", "img"); tick.setAttribute("aria-label", m[1] === "☑" ? T("Erledigt") : m[1] === "☒" ? T("Gescheitert") : T("Offen")); }
        if (m[1] === "☑" || m[1] === "☒") tick.appendChild(icon(m[1] === "☑" ? "check" : "x"));
        row.appendChild(tick);
      }
      row.appendChild(el("span", "", calm(m ? m[2] : s)));
      p.appendChild(row);
    });
    x.hints.forEach(function (h, i) {
      var b = el("section", "step");
      b.appendChild(el("h2", "", STEPS[i]));
      b.appendChild(el("p", "", h));
      p.appendChild(b);
      if (i === had) b.classList.add("fresh");
    });
    if (x.hints.length) p.appendChild(el("p", "hint", T("Aus dem Netz, zusammengefasst von einer KI: {0}", x.src.join(", "))));
    big.appendChild(p);
    if (old || !visible()) return;
    function step(text, again) {
      var b = button(text, function () { if (Hub.connected) Hub.send({ t: "keep_hint", id: x.id, again: again }); else info("error"); }, "act go");
      b.disabled = !!x.asking;
      acts.insertBefore(b, acts.firstChild);
    }
    if (x.asking) return step(T("Sucht im Netz …"));
    if (x.stale) step(T("Neuer Text im Tagebuch: neu suchen"), true);
    if (x.hints.length < STEPS.length) step([T("Schubs geben"), T("Deutlicher"), T("Lösung zeigen")][x.hints.length], false);
  }
  function readQuests(frame) {                        // ein offener Eintrag bekommt weitergeblätterten Text ohne Überschrift
    var e = made() && visible() && current();
    Hub.send({ t: "keep_quests", frame: frame, id: e && e.kind === "quest" && e.key === tapped ? e.x.id : null });
  }
  function readRecipe(area) { Hub.send({ t: "keep_recipe", frame: !!area, area: area || null }); }     // area: diesen Bereich neu ziehen
  function areas(cls) {                               // Bereiche, in denen ein Rezept steht
    return [["bag", T("Im Inventar")], ["bench", T("An der Werkbank")]].map(function (a) {
      return button(a[1] + ((state.rareas || []).indexOf(a[0]) >= 0 ? " ✓" : ""), function () { closeSheet(); readRecipe(a[0]); }, cls);
    });
  }
  function showArea(to) {                             // nur, wenn der Hub von selbst nichts gefunden hat
    if (missed !== state.game) return;
    var box = el("div", "area"), row = el("div", "row");
    box.appendChild(el("p", "hint", T("Kein Rezept gefunden. Lass es im Spiel offen und zeig einmal am PC, wo es steht:")));
    areas("act").forEach(function (b) { row.appendChild(b); });
    box.appendChild(row);
    to.appendChild(box);
  }
  function doneRecipe(r) {
    return button(T("Fertig##rezept"), function (e) {
      e.stopPropagation();
      if (!Hub.connected) return info("error");
      seek(null);
      Hub.send({ t: "keep_done", kind: "recipe", id: r.id, on: true });
      say(T("Erledigt"), "ok", 6000, function () { Hub.send({ t: "keep_done", kind: "recipe", id: r.id, on: false }); });
    });
  }
  function seek(p, id) {                                  // Karte zeigt nur die Fundorte dieses Materials, null = wieder alles
    if (!p && !found) return;
    found = p ? { name: p.name, n: null, id: id } : null;
    if (!state.map) return;
    Hub.send({ t: "keep_find", name: p ? p.name : null });
    var asked = found;                                // andere Karte offen oder App zu alt: nicht ewig suchen
    if (p) setTimeout(function () { if (found === asked && asked.n == null) { asked.n = 0; draw(); } }, 20000);
  }
  // Reiter „Rezepte“: alle offenen nebeneinander, das zuletzt gelesene zuerst, Fehlendes oben
  function drawCraft() {
    var box = $("craft"), at = box.firstChild ? box.scrollTop : craftAt;
    box.textContent = "";
    if (tab !== "craft") return;
    var check = button(T("Rezept prüfen"), function () { readRecipe(); }, "act check");
    if (!state.recipes.length) {
      var none = el("div", "empty", NO_RECIPE);
      none.appendChild(check);
      showArea(none);
      box.appendChild(none);
      return;
    }
    var head = el("div", "head");
    head.appendChild(el("h1", "", T("Rezepte")));
    head.appendChild(check);
    box.appendChild(head);
    drawCards(box);
    scale(head, box.lastChild);
    box.scrollTop = at;
  }
  function scale(head, body) {                         // feste Reiter: Größe des Inhalts, der Kopf bleibt groß genug zum Tippen
    var z = entry(tab).zoom;
    head.style.zoom = Fields.head(z) / 100;
    body.style.zoom = z / 100;
  }
  var NO_RECIPE = T("Öffne im Spiel ein Rezept und tipp auf „Rezept prüfen“. Dann steht hier, was da ist und was fehlt.");
  function drawCards(to) {
    var cards = el("div", "cards");
    showArea(to);
    if (!state.recipes.length) return to.appendChild(el("p", "hint", NO_RECIPE));
    state.recipes.forEach(function (r) {
      var card = el("section", "card"), top = el("div", "head"), words = el("div", "words");
      var miss = r.parts.filter(lacks), rest = r.parts.filter(function (p) { return !lacks(p); });
      words.appendChild(el("h2", "", calm(r.title)));
      words.appendChild(el("small", "", miss.length ? T("{0} von {1} da", rest.length, r.parts.length) : T("Alles da")));
      top.appendChild(words);
      top.appendChild(doneRecipe(r));
      card.appendChild(top);
      miss.concat(rest).forEach(function (p) { card.appendChild(part(p, r.id)); });
      cards.appendChild(card);
    });
    to.appendChild(cards);
  }
  function lacks(p) { return !p.need || p.have < p.need; }        // 0 = nötige Menge war nicht zu lesen
  function part(p, id) {
    var on = found && found.name === p.name && found.id === id, less = lacks(p), box = el("div", "part" + (on ? " on" : ""));
    var b = el("button", less ? "less" : ""), words = el("span", "words");
    words.appendChild(el("b", "", p.name));
    if (p.from) words.appendChild(el("small", "", p.from));
    if (p.chest) words.appendChild(el("small", "", T("In Kisten: {0}", p.chest)));
    b.appendChild(words);
    b.appendChild(el("span", "count", amount({ n: p.have, more: p.more }) + "/" + (p.need || "?")));
    b.addEventListener("click", function () {
      if (state.map && tab === "craft") show("main");  // die Fundorte stehen auf der Karte
      seek(on ? null : p, id);
      shut();
      var now = document.querySelector(".part.on");       // die Angaben dazu stehen darunter
      if (now) now.scrollIntoView({ block: "nearest" });
    });
    box.appendChild(b);
    if (!on) return box;
    if (state.map && p.english && p.english !== p.name) box.appendChild(el("p", "hint", T("Englisch: {0}", p.english)));
    if (state.map) box.appendChild(el("p", "hint", found.n == null ? T("Sucht auf der Karte …") : found.n
      ? T("{0} Stellen auf der Karte. Noch ein Tipp zeigt wieder alles.", found.n) : T("Auf der Karte steht nichts dazu.")));
    if (p.where) {
      box.appendChild(el("p", p.where.text ? "" : "hint", p.where.text || T("Zu diesem Material gibt es nichts Verlässliches")));
      if (p.where.text) box.appendChild(el("p", "hint", T("Aus dem Netz, zusammengefasst von einer KI: {0}", p.where.src.join(", "))));
    } else if (!state.map || found.n === 0) {
      var ask = button(p.asking ? T("Fragt die KI …") : state.map && !p.english ? T("Unter dem englischen Namen suchen") : T("KI fragen, woher"), function () { Hub.send({ t: "keep_where", name: p.name }); });
      ask.disabled = p.asking;
      box.appendChild(ask);
    }
    return box;
  }
  function drawStock(list, title) {
    var last = Math.max.apply(null, state.stock.map(function (s) { return s.ts; }));
    if (title) list.appendChild(el("h2", "", title));
    list.appendChild(el("p", "hint", state.stock.length ? T("Gelesen {0}", when(last)) : T("Füllt sich mit jedem geprüften Rezept.")));
    state.stock.forEach(function (s) {
      var r = el("div", "stock"), words = el("span", "", s.name);
      if (s.ts !== last) words.appendChild(el("small", "", when(s.ts)));
      r.appendChild(words);
      r.appendChild(el("span", "count", s.n));
      list.appendChild(r);
    });
  }
  // Reiter „Kisten“: links der Inhalt wie ein Inventar, in der Spalte die Auswahl
  function boxName(b) { return bags().indexOf(b) >= 0 ? b.title : Fields.boxName(b, state.chests.boxes.filter(function (x) { return !x.own; })); }
  $("asked").addEventListener("click", function (e) { if (e.target === $("asked")) { asked = null; drawAsked(); } });      // daneben getippt
  function amount(i) { return (i.n || (i.more ? "?" : 0)) + (i.more && i.n ? "+" : ""); }         // + = eine Menge war nicht zu lesen
  function drawAsked() {                              // Popup: in welchen Kisten liegt das Ding, und wie viel?
    var pop = $("asked"), old = pop.querySelector(".places"), at = old ? old.scrollTop : 0, same = function (i) { return i.key === asked.key || i.img === asked.img; };      // das Bild: Eben noch ohne Namen, jetzt hat es einen
    var mine = asked && state.chests && state.chests.all.filter(same)[0], all = mine;
    if (asked && !mine) bags().some(function (b) { all = b.items.filter(same)[0]; return all; });             // hat nur ein Mitspieler dabei
    var here = tab === "chest" || made();
    pop.hidden = !here || !all;
    if (!here || !all) { asked = null; return; }
    asked = all;
    var r = mapped() ? $("side").getBoundingClientRect() : null;
    pop.style.left = r ? r.left + "px" : "";
    pop.style.top = r ? r.top + "px" : "";
    pop.textContent = "";
    var card = el("div", "box"), head = el("div", "head"), im = el("img"), words = el("div", "words");
    card.setAttribute("role", "dialog");
    card.setAttribute("aria-label", all.name || T("Ohne Namen"));
    im.src = src(all.img);
    im.alt = "";
    head.appendChild(im);
    words.appendChild(el("h2", "", all.name || T("Ohne Namen")));
    words.appendChild(el("p", "", mine ? T("Zusammen: {0}", amount(all)) : T("Du hast davon nichts.")));
    head.appendChild(words);
    var close = button("", function () { asked = null; drawAsked(); }, "act");
    close.appendChild(icon("x"));
    close.setAttribute("aria-label", T("Schließen"));
    head.appendChild(close);
    card.appendChild(head);
    var rows = el("div", "places");
    function holding(list) {
      return list.map(function (b) { return { b: b, i: b.items.filter(function (i) { return i.key === all.key; })[0] }; })
        .filter(function (x) { return x.i; }).sort(function (a, b) { return b.i.n - a.i.n; });
    }
    holding(state.chests.boxes).concat(holding(bags())).forEach(function (x) {
        var r = el("button", "row"), bag = bags().indexOf(x.b) >= 0, name = el("b", "", boxName(x.b));
        if (bag) name.appendChild(el("small", "", T("Rucksack, zählt nicht mit")));
        r.appendChild(name);
        r.appendChild(el("span", "count", amount(x.i)));
        r.addEventListener("click", function () { asked = null; show("chest"); desk = bag ? "bags" : "boxes"; if (bag) who = x.b.id; else chest = x.b.id; chestAt = 0; wanted = ""; if ($("wanted")) $("wanted").value = ""; $("chest").scrollTop = 0; draw(); });
        rows.appendChild(r);
      });
    card.appendChild(rows);
    if (all.unsure) card.appendChild(el("p", "", T("Ob das wirklich so heißt, ist nicht sicher: Ihr habt Verschiedenes gelesen, oder ein anderes Ding heißt genauso.")));
    else if (all.lang) card.appendChild(el("p", "", T("In deiner Sprache hat das noch niemand gelesen. Zeig im Spiel kurz mit der Maus darauf.")));
    if (all.things) card.appendChild(button(all.name ? T("Name berichtigen") : T("Name eintragen"), function () { asked = null; drawAsked(); rename(all); }, "act"));
    pop.appendChild(card);
    rows.scrollTop = at;
  }
  function rename(i) {                                // gilt vor dem, was der Hub liest. Derselbe Name an mehreren Symbolen: erst wählen, welches falsch ist
    var ids = Object.keys(i.things), id = ids.length > 1 ? null : ids[0], word = el("input", "wide"), opts = [], go;
    word.type = "text"; word.maxLength = 80; word.value = i.name; word.autocomplete = "off";
    word.setAttribute("aria-label", T("Name"));
    function ready() { go.disabled = id === null || !word.value.trim() || word.value.trim() === i.name; }
    if (ids.length > 1) ids.forEach(function (n, k) {
      var b = button("", function () {
        id = n;
        opts.forEach(function (o) { if (o.dataset.thing) o.setAttribute("aria-pressed", String(o === b)); });
        ready();
      }, "act pic"), im = el("img");
      im.src = src(i.things[n]);
      im.alt = T("Symbol {0}", k + 1);
      b.dataset.thing = n;
      b.setAttribute("aria-pressed", "false");
      b.appendChild(im);
      opts.push(b);
    });
    word.oninput = ready;
    go = button(T("Speichern"), function () {
      if (!Hub.connected) return info("error");
      Hub.send({ t: "keep_thing", id: Number(id), name: word.value.trim() });
      closeSheet();
    }, "act go wide");
    ready();
    openSheet(i.name ? T("Name berichtigen") : T("Name eintragen"), (ids.length > 1 ? T("So heißen {0} verschiedene Symbole. Tipp das an, bei dem der Name falsch ist.", ids.length) + " " : "") +
      T("Schreib ihn genau wie im Spiel, sonst finden ihn die Rezepte nicht."), opts.concat(word, go), T("Abbrechen"));
  }
  function showPast(m) {                              // frühere Stände einer gemeinsamen Kiste
    if (!state.koop || state.koop.active !== m.round) return;
    var opts = [];
    m.past.forEach(function (p) {
      opts.push(el("h3", "", p.by ? T("{0}, von {1}", when(p.ts), p.by) : when(p.ts)));
      opts.push(el("p", "wide", p.items.map(function (i) { return amount(i) + " " + (i.name || T("Ohne Namen")); }).join(", ") || T("Leer.")));
      opts.push(button(T("Diesen Stand zurückholen"), function () { closeSheet(); Hub.send({ t: "keep_round_back", round: m.round, id: m.id, state: p.state }); }, "act wide"));
    });
    openSheet(calm(m.title), m.past.length ? T("Was hier früher lag. Zurückholen gilt für alle in der Runde, im Spiel ändert sich nichts.") : T("Von dieser Kiste gibt es noch keinen früheren Stand."), opts, T("Schließen"));
  }
  function looted() { return state.chests && state.chests.loot || []; }       // unterwegs geöffnet, gehört niemandem
  function bags() { return state.koop && state.koop.active && state.koop.bags || []; }       // Rucksäcke der Mitspieler, zählen nirgends mit
  function boxed() { return state.chests && state.chests.boxes.concat(looted()).filter(function (b) { return b.id === chest; })[0]; }
  function drawChest() {
    var page = $("chest"), at = page.firstChild ? page.scrollTop : chestAt, typing = document.activeElement && document.activeElement.id === "wanted";
    if (tab !== "chest") { page.textContent = ""; return; }
    var now = view(), sack = now === "bags", b = sack ? null : boxed(), items = b ? b.items : state.chests.all, find, head;
    if (page.dataset.desk !== now) { page.textContent = ""; page.dataset.desk = now; at = 0; }
    if (now === "trade") { drawDeal(page); page.scrollTop = at; return; }
    find = $("wanted");
    if (!sack && !state.chests.boxes.length && !looted().length) {
      page.textContent = "";
      page.appendChild(el("div", "empty", T("Öffne im Spiel eine Kiste. Steht ein # in ihrem Namen, etwa „# Holz 1“, bleibt ihr Inhalt von selbst hier. Gib jeder einen eigenen Namen.")));
      return;
    }
    if (!find) {                                      // bleibt stehen: Neues aus dem Spiel darf das Tippen nicht unterbrechen
      page.textContent = "";
      head = el("div", "head");
      var words = el("div", "words");
      words.appendChild(el("h1", ""));
      words.appendChild(el("p", "sub", ""));
      head.appendChild(words);
      find = el("input");
      find.id = "wanted";
      find.type = "search";
      find.placeholder = T("Suchen");
      find.setAttribute("aria-label", T("Suchen"));
      find.value = wanted;
      find.addEventListener("input", function () { wanted = find.value; page.scrollTop = 0; drawChest(); });
      head.appendChild(find);
      page.appendChild(head);
      page.appendChild(el("div", sack ? "bags" : "stuff"));
    }
    if (sack) {
      var one = mates().filter(function (x) { return x.id === who; })[0];
      page.querySelector("h1").textContent = one ? one.title : T("Rucksäcke");
      page.querySelector(".sub").textContent = T("In deinen Kisten und Rezepten zählt nur deiner mit");
      page.lastChild.textContent = "";
      drawBags(page.lastChild, one ? [one] : mates(), wanted.trim().toLowerCase());
    } else {
      page.querySelector("h1").textContent = b ? boxName(b) : T("Alles zusammen");
      page.querySelector(".sub").textContent = !b ? T("Neue Kiste? Nenn sie im Spiel etwa „# Holz 1“, jeder Name nur einmal") : looted().indexOf(b) >= 0 ? T("Zählt nicht mit, bis du sie behältst") : "";
      drawThings(page.lastChild, items, wanted.trim().toLowerCase());
    }
    scale(page.firstChild, page.lastChild);
    if (typing) find.focus();
    page.scrollTop = at;
  }
  function drawThings(grid, items, word, foreign) {     // foreign: Rucksack eines anderen, dort kann man nichts benennen
    var nameless = 0;
    grid.textContent = "";
    items.forEach(function (i) {
      if (!i.name) nameless++;
      if (word && i.name.toLowerCase().indexOf(word) < 0) return;
      var cell = el("button", "thing"), pic = el("div", "pic"), im = el("img");
      im.src = src(i.img);
      im.alt = "";
      pic.appendChild(im);
      pic.appendChild(el("b", "", amount(i)));
      cell.appendChild(pic);
      cell.appendChild(el("span", i.name ? "" : "none", i.name || T("Ohne Namen")));
      if (i.unsure || i.lang) cell.appendChild(el("small", "", i.unsure ? T("unsicher") : i.lang.toUpperCase()));
      cell.addEventListener("click", function () { asked = i; drawAsked(); });
      grid.appendChild(cell);
    });
    if (!grid.firstChild) grid.appendChild(el("p", "hint", word ? T("Nichts gefunden.") : T("Leer.")));
    else if (nameless && !word && !foreign) grid.appendChild(el("p", "hint", T("{0} ohne Namen. Zeig im Spiel kurz mit der Maus darauf, dann steht der Name hier.", nameless)));
  }
  function keepBox(x) {                               // eine nur geöffnete Kiste: behalten, oder ist es eine bekannte mit neuem Inhalt?
    var acts = el("div", "keep"), send = function (same) { return function () {
      Hub.send({ t: "keep_chest_own", id: x.id, same: same });
      chest = same || x.id;
    }; };
    if (x.like) {
      acts.appendChild(el("p", "hint", T("Ist das deine Kiste „{0}“ mit neuem Inhalt?", boxName(state.chests.boxes.filter(function (b) { return b.id === x.like.id; })[0] || x.like))));
      acts.appendChild(button(T("Ja, ersetzen"), send(x.like.id), "act"));
    }
    acts.appendChild(button(x.like ? T("Nein, neue Kiste") : T("Behalten"), send(null), x.like ? "act" : "act go"));
    return acts;
  }
  var saidAt = 0;
  // ---------------- Ansichten des Reiters „Kisten“ in einer Runde
  function desks() { var k = state.koop; return !!k && !!k.active && (k.can.indexOf("bags") >= 0 || !!bags().length); }
  function view() { return desks() ? desk : "boxes"; }
  function mates() {                                  // dein Rucksack zuerst, dann die der Mitspieler
    var own = state.chests.boxes.filter(function (b) { return b.own; })[0];
    return [{ id: "own", title: T("Du"), own: true, ts: own ? own.ts : null, items: own ? own.items : [] }].concat(bags());
  }
  function drawDesks(list) {
    var bar = el("nav", "desks"), z = entry(tab).zoom;
    bar.style.zoom = Math.max(100, z) / z;           // schrumpft nicht mit: Hier wird getippt
    [["boxes", T("Kisten")], ["bags", T("Rucksäcke")], ["trade", T("Tauschen")]].forEach(function (d) {
      var b = button(d[1], function () {
        if (desk === d[0] && !who && desk !== "trade") return;
        desk = d[0]; who = ""; asked = sure = null;
        dealt = "";                                   // „Tauschen“ fragt bei jedem Antippen neu
        $("list").scrollTop = $("chest").scrollTop = chestAt = 0;
        draw();
      }, "");
      b.setAttribute("aria-pressed", String(view() === d[0]));
      bar.appendChild(b);
    });
    list.appendChild(bar);
  }
  function drawBags(to, all, word, apart) {           // je Rucksack Name, Alter und Inhalt. apart: dazwischen steht, dass fremde nicht mitzählen
    all.forEach(function (x, n) {
      if (apart && n === 1) to.appendChild(el("p", "hint apart", T("Von den anderen, zählen bei dir nicht mit:")));
      var s = el("section", "sack"), h = el("h2", "", x.title), grid = el("div", "stuff");
      if (x.ts != null) h.appendChild(el("small", "", when(x.ts)));
      s.appendChild(h);
      if (x.ts == null) noBag(s);
      else { drawThings(grid, x.items, word, !x.own); s.appendChild(grid); }
      to.appendChild(s);
    });
    if (!bags().length) to.appendChild(el("p", "hint", T("Von den anderen zeigt noch niemand seinen Rucksack.")));
  }
  function drawSacks(list) {                          // Spalte zu „Rucksäcke“
    var k = state.koop, all = mates(), line = el("div", k.bag ? "keep line" : "keep"), names = bags().map(function (b) { return b.title; });
    var none = k.with.filter(function (n) { return names.indexOf(n) < 0; });
    if (who && !all.some(function (x) { return x.id === who; })) who = "";
    function pick(id, name, note, items) { boxRow(list, { name: name, note: note, items: items, sum: items ? items.length : all.length, on: who === id, all: !id }, function () { who = id; $("chest").scrollTop = chestAt = 0; draw(); }); }
    pick("", T("Alle Rucksäcke"), "");
    all.forEach(function (x) {
      pick(x.id, x.title, x.ts == null ? T("Noch nicht gelesen") : when(x.ts), x.items);
      if (!x.own || k.can.indexOf("bags") < 0) return;
      line.appendChild(el("p", "hint", k.bag ? T("Deinen sehen die anderen, sobald du dein Inventar öffnest.") : T("Deinen sehen die anderen nicht.")));
      line.appendChild(button(k.bag ? T("Nicht mehr zeigen") : T("Den anderen zeigen"), function () { Hub.send({ t: "keep_round_bag", round: k.active, on: !k.bag }); }, k.bag ? "quiet" : "act"));
      list.appendChild(line);
    });
    if (none.length) list.appendChild(el("p", "hint", T("Zeigt seinen noch nicht: {0}", none.join(", "))));
  }
  function boxRow(list, x, fn) {
    var r = el("button", "row box" + (x.all ? " all" : "") + (x.on ? " on" : "")), words = el("span", "words");
    words.appendChild(el("b", "", x.name));
    if (x.note) words.appendChild(el("small", "", x.note));
    r.appendChild(words);
    (x.items || []).slice(0, 3).forEach(function (i) {
      var im = el("img", "mini");
      im.src = src(i.img);
      im.alt = "";
      r.appendChild(im);
    });
    r.appendChild(el("span", "sum", x.sum));
    r.addEventListener("click", fn);
    list.appendChild(r);
  }

  // ---------------- Tauschen: Der Hub rechnet, hier wird nur gewählt und gezeigt
  function askTrade() {
    if (!Hub.connected) return info("error");
    Hub.send({ t: "keep_round_trade", round: state.koop.active, who: trade.who, things: trade.things });
  }
  function freshTrade() {                             // beim Öffnen und sobald jemand etwas anderes dabei hat
    if (tab !== "chest" || view() !== "trade" || !Hub.connected) return;
    var k = state.koop, key = JSON.stringify([state.game, k.active, k.with, k.hold, k.odd, k.seen, mates().map(function (x) { return [x.id, x.title, x.ts]; })]);
    if (key === dealt) return;
    dealt = key;
    trade = trade || { who: null, things: [] };
    askTrade();
  }
  function onTrade(m) {
    if (!state.koop || state.koop.active !== m.round) return;
    deal = m;
    if (tab !== "chest" || view() !== "trade") return;
    drawList();
    drawChest();
  }
  function among() { return deal.people.filter(function (p) { return p.ts != null && (trade.who || deal.who).indexOf(p.id) >= 0; }).map(function (p) { return p.id; }); }
  function wares() { return deal.things.filter(function (x) { return !x.more && trade.things.indexOf(x.key) >= 0; }).map(function (x) { return x.key; }); }
  function equal(a, b) { return a.length === b.length && a.every(function (x) { return b.indexOf(x) >= 0; }); }
  function flip(all, x) { return all.indexOf(x) >= 0 ? all.filter(function (y) { return y !== x; }) : all.concat([x]); }
  function drawChoice(list) {                         // Spalte zu „Tauschen“: wer und was
    if (!deal || !trade) return list.appendChild(el("p", "hint", T("Moment …")));
    var on = among(), goods = wares();
    function pick(text, note, img, set, fn, off) {
      var b = button("", function () { if (!Hub.connected) return info("error"); fn(); askTrade(); draw(); }, "row box choice"), tick = el("span", "tick"), words = el("span", "words"), im;
      if (set) tick.appendChild(icon("check"));
      b.appendChild(tick);
      if (img) {
        im = el("img", "mini");
        im.src = src(img);
        im.alt = "";
        b.appendChild(im);
      }
      words.appendChild(el("b", "", text));
      words.appendChild(el("small", "", note));
      b.appendChild(words);
      b.setAttribute("aria-pressed", String(set));
      b.disabled = !!off;
      list.appendChild(b);
    }
    list.appendChild(el("h2", "", T("Wer ist dabei?")));
    deal.people.forEach(function (p) {
      var set = on.indexOf(p.id) >= 0;
      pick(p.name || T("Du"), p.ts == null ? T("Erst Inventar öffnen") : p.old ? T("{0}, länger her", when(p.ts)) : when(p.ts), "", set,
        function () { trade.who = flip(on, p.id); }, p.ts == null || !set && on.length >= deal.most[0]);
    });
    if (!deal.things.length) return;
    list.appendChild(el("h2", "", T("Was wird verteilt?")));
    deal.things.forEach(function (x) {
      var set = goods.indexOf(x.key) >= 0;
      pick(x.name, x.more ? T("Menge nicht lesbar") : T("zusammen {0}", x.n), x.img, set, function () { trade.things = flip(goods, x.key); }, x.more || !set && goods.length >= deal.most[1]);
    });
  }
  function drawDeal(page) {                           // links: wer trifft wen, und was geht dabei über den Tisch
    var head = el("div", "head"), words = el("div", "words"), body = el("div", "deal"), names = {};
    page.textContent = "";
    words.appendChild(el("h1", "", T("Gleichmäßig verteilen")));
    words.appendChild(el("p", "sub", T("Öffnet vorher alle einmal euer Inventar, dann stimmen die Mengen.")));
    head.appendChild(words);
    page.appendChild(head);
    page.appendChild(body);
    function say(text, more) {
      var e = el("div", "empty", text);
      if (more) e.appendChild(el("p", "", more));
      body.appendChild(e);
    }
    function gives(from, all) {
      if (!all.length) return null;
      var row = el("div", "gives");
      row.appendChild(el("span", "from", from === deal.people[0].id ? T("Du gibst") : T("{0} gibt", names[from])));
      all.forEach(function (i) {
        var one = el("span", "good"), im = el("img");
        im.src = src(i.img);
        im.alt = "";
        one.appendChild(im);
        one.appendChild(el("b", "", i.n));
        one.appendChild(el("span", "", i.name));
        row.appendChild(one);
      });
      return row;
    }
    if (!deal || !trade || !equal(deal.picked, wares()) || !equal(deal.who, among())) say(T("Moment …"));
    else if (deal.who.length < 2) say(T("Dafür braucht es mindestens zwei."), T("Die anderen müssen ihren Rucksack zeigen, und jeder muss einmal sein Inventar geöffnet haben."));
    else if (!deal.things.length) say(T("Keiner hat etwas Stapelbares dabei."));
    else if (!deal.picked.length) say(T("Wähl aus, was ihr aufteilen wollt. Hier steht dann, wer wem was gibt."));
    else if (!deal.steps.length) say(T("Alle haben schon gleich viel."));
    else {
      deal.people.forEach(function (p) { names[p.id] = p.name || T("Du"); });
      var list = el("ol");
      body.appendChild(el("p", "hint", deal.steps.length === 1 ? T("Eine Übergabe") : T("{0} Übergaben, der Reihe nach", deal.steps.length)));
      deal.steps.forEach(function (s, n) {
        var li = el("li");
        li.appendChild(el("h2", "", (n + 1) + ". " + T("{0} und {1}", names[s.a], names[s.b])));
        [gives(s.a, s.give), gives(s.b, s.take)].forEach(function (row) { if (row) li.appendChild(row); });
        list.appendChild(li);
      });
      body.appendChild(list);
    }
    scale(head, body);
  }
  // brief: in den anderen Ansichten nur, was dort stört
  function drawRound(list, brief) {                   // gemeinsame Kisten: mit welcher Runde, und was der Hub dazu wissen muss
    var k = state.koop, now = k && k.active, acts, say = function (t, more) { return function () {
      if (Date.now() - saidAt < 500) return;          // Doppeltipp: An derselben Stelle steht vielleicht schon die nächste Frage
      saidAt = Date.now();
      Hub.send(Object.assign({ t: t, round: now }, more));
    }; };
    if (!k) return;
    function part(text) { acts = el("div", "keep"); acts.appendChild(el("p", "hint", text)); list.appendChild(acts); }
    if (!brief || k.state !== "on") part(!now ? T("Nur deine eigenen Kisten") : k.state === "off" ? (k.heard ? T("Runde gerade nicht erreichbar, letzter Stand: {0}. Neues wird nachgereicht.", when(k.heard)) : T("Runde gerade nicht erreichbar. Neues wird nachgereicht.")) :
      k.state === "wait" ? T("Verbindet mit der Runde …") : k.state === "rest" ? T("Gerade läuft ein anderes Spiel. Danach geht es hier weiter.") :
      k.with.length ? T("Gemeinsame Kisten, gerade dabei: {0}", k.with.join(", ")) : T("Gemeinsame Kisten, sonst ist gerade niemand da"));
    if (!brief) [{ id: null, name: T("Allein") }].concat(k.rounds).forEach(function (r) {
      var b = button(r.name || T("Runde"), say("keep_round", { round: r.id }), "act" + (r.id === now ? " go" : ""));
      b.setAttribute("aria-pressed", r.id === now);
      acts.appendChild(b);
    });
    if (!now) return;
    if (k.full && !brief) part(T("Kein Platz mehr: Nicht alles von dir kommt in der Runde an. Entfernt Kisten, die es nicht mehr gibt, oder legt eine neue Runde an."));
    if (k.hold || k.odd.length) {
      part(k.hold ? T("In mehreren Kisten liegt etwas ganz anderes als in der Runde, der Hub schickt gerade nichts. Bist du in der gemeinsamen Welt? Dann tipp auf Ja und wiederhole, was du zuletzt geöffnet oder entfernt hast.") :
        T("In „{0}“ liegt etwas ganz anderes als in der Runde, sie bleibt erst einmal bei dir. Bist du gerade in der gemeinsamen Welt? Dann tipp auf Ja und öffne sie noch einmal.", k.odd.map(calm).join(", ")));
      acts.appendChild(button(T("Ja, dieselbe Welt"), say("keep_round_world"), "act"));
      acts.appendChild(button(T("Nein, ich spiele allein"), say("keep_round", { round: null }), "act"));
    } else if (brief) return;
    else if (k.asks.length) {
      var q = k.asks[0];
      part(T("Ist das dasselbe?"));
      q.pics.forEach(function (p, n) {
        var one = el("span", "same"), im = el("img");
        im.src = src(p);
        im.alt = "";
        one.appendChild(im);
        one.appendChild(el("small", "", q.names[n] || T("Ohne Namen")));
        acts.appendChild(one);
      });
      acts.appendChild(button(T("Ja"), say("keep_round_same", { a: q.a, b: q.b, yes: true }), "act"));
      acts.appendChild(button(T("Nein"), say("keep_round_same", { a: q.a, b: q.b }), "act"));
    } else if (k.offer.length && !k.still) {
      part(T("Von früher und nur bei dir: {0}. Gehören sie zu dieser Welt?", k.offer.map(calm).join(", ")));
      acts.appendChild(button(T("Alle teilen"), say("keep_round_give", { titles: k.offer }), "act"));
      acts.appendChild(button(T("Nicht mehr fragen"), say("keep_round_rest"), "act"));
    }
  }
  function drawBoxes(list) {
    var now = view(), gone = state.koop && state.koop.state === "on" && state.koop.gone || [];
    if (desks()) drawDesks(list);
    drawRound(list, now !== "boxes");
    if (now === "bags") return drawSacks(list);
    if (state.learnbag) noBag(list);
    if (now === "trade") return drawChoice(list);
    if (!state.chests.boxes.length && !looted().length && !gone.length) return;
    var pickBox = function (id, name, note, items) {
      boxRow(list, { name: name, note: note, items: items, sum: id ? items.length : state.chests.all.length, on: chest === id, all: !id },
        function () { chest = id; chestAt = $("chest").scrollTop = 0; sure = null; draw(); });
    };
    if (chest && !boxed()) chest = 0;
    pickBox(0, T("Alles zusammen"), "");
    var b = boxed(), loot = looted();
    if (!b) {
      var all = el("div", "keep line"), empty = button(T("Alle leeren"), function () {
        twice("chests", empty, function () { Hub.send({ t: "keep_chest_clear" }); });
      }, "quiet");
      all.appendChild(el("p", "hint", state.koop && state.koop.active ? T("Andere Figur? Leert deine Liste, Rucksack und Bestand. Die Kisten der Runde bleiben.") : T("Andere Figur? Leert Kisten, Rucksack und Bestand, gelernte Namen bleiben.")));
      if (sure === "chests") ask(empty);              // neu gezeichnet, während die Rückfrage offen ist
      all.appendChild(empty);
      list.appendChild(all);
    }
    state.chests.boxes.forEach(function (x) {
      pickBox(x.id, boxName(x), x.twice ? T("Name doppelt vergeben") : x.by ? T("von {0}", x.by) : "", x.items);
      if (x !== b) return;
      var more = el("div", "keep line");
      more.appendChild(el("p", "hint", T("Geändert {0}", when(x.ts))));
      if (!x.own || x.taught) {                       // der Rucksack nur, wenn der Nutzer ihn gezeigt hat: Vielleicht war es das falsche Fenster
        var del = button(T("Entfernen"), function () {
          twice("k" + x.id, del, function () { Hub.send({ t: "keep_chest", id: x.id }); chest = 0; }, x.all);
        }, "quiet");
        if (sure === "k" + x.id) ask(del, x.all);
        if (x.all && state.koop && state.koop.state === "on") more.appendChild(button(T("Früher"), function () { Hub.send({ t: "keep_round_past", round: state.koop.active, id: x.id }); }, "quiet"));
        more.appendChild(del);
      }
      list.appendChild(more);
      if (state.koop && state.koop.active && state.koop.offer.indexOf(x.title) >= 0) {
        var mine = el("div", "keep line");
        mine.appendChild(el("p", "hint", T("Nur bei dir")));
        mine.appendChild(button(T("Teilen"), function () { Hub.send({ t: "keep_round_give", round: state.koop.active, titles: [x.title] }); }, "quiet"));
        list.appendChild(mine);
      }
      if (x.twice) list.appendChild(el("p", "hint", T("Mehrere Kisten heißen „{0}“. Der Hub erkennt sie am Namen: Gib jeder einen eigenen, etwa „# Holz 1“ und „# Holz 2“.", calm(x.title))));
    });
    if (gone.length) list.appendChild(el("h2", "", T("Für alle entfernt")));
    gone.forEach(function (x) {
      var line = el("div", "keep line");
      line.appendChild(el("p", "hint", calm(x.title) + " · " + (x.by ? T("{0}, von {1}", when(x.ts), x.by) : when(x.ts))));
      line.appendChild(button(T("Zurückholen"), function () { Hub.send({ t: "keep_round_back", round: state.koop.active, id: x.id }); }, "quiet"));
      list.appendChild(line);
    });
    if (loot.length) list.appendChild(el("h2", "", T("Zuletzt geöffnet")));
    loot.forEach(function (x) {
      pickBox(x.id, calm(x.title), when(x.ts), x.items);
      if (x === b) list.appendChild(keepBox(x));
    });
  }
  function shares() { var k = state.koop; return k && k.active && k.can.indexOf("pins") >= 0; }
  function shareButton(kind, x, cls) {                // Marke oder Notiz mit Ort: für die Runde sichtbar machen
    return button(x.shared ? T("Nicht mehr teilen") : T("Mit der Runde teilen"), function () {
      if (!Hub.connected) return info("error");
      Hub.send({ t: "keep_share", kind: kind, id: x.id, on: !x.shared });
      closeSheet();
    }, cls);
  }
  function friendName(x) { return x.label || x.text.split("\n")[0] || T("Notiz"); }
  function friendWho(x) { return (x.mine ? T("von dir") : x.who ? T("von {0}", x.who) : T("von einem früheren Mitspieler")) + " · " + when(x.ts); }
  function drawFriends(box) {                         // Stellen der Mitspieler, nahe zuerst
    var all = (state.friends || []).slice().sort(function (a, b) { return (a.near == null ? 1e9 : a.near) - (b.near == null ? 1e9 : b.near) || b.ts - a.ts; });
    if (!all.length) return;
    box.appendChild(el("h2", "", T("Von Mitspielern")));
    all.forEach(function (x) {
      var r = el("button", "row box"), words = el("span", "words");
      words.appendChild(el("b", "", friendName(x)));
      words.appendChild(el("small", "", friendWho(x)));
      r.appendChild(words);
      r.addEventListener("click", function () { showFriend("f" + x.id); });
      box.appendChild(r);
    });
  }
  function showFriend(key) {
    var x = (state.friends || []).filter(function (f) { return "f" + f.id === key; })[0], opts = [];
    if (!x) return;
    if (x.text) opts.push(el("p", "wide text", x.text));
    if (state.map) opts.push(button(T("Zum Ort"), function () {
      peek = front() !== "map";
      closeSheet();
      shut();
      Hub.send({ t: "keep_map", id: x.id });
    }, "act wide"));
    if (x.mine || state.koop && state.koop.lead) {
      var del = button(T("Entfernen"), function () {
        twice(key, del, function () { Hub.send({ t: "keep_round_unpin", round: state.koop.active, id: x.id }); closeSheet(); }, true);
      }, "act wide");
      opts.push(del);
    }
    openSheet(x.label || T("Notiz"), friendWho(x), opts, T("Schließen"));
  }
  function placeButtons(to, kind, x) {
    if (kind === "note" && x.at && !old && shares()) to.appendChild(shareButton(kind, x));
    if (!state.map) return;
    if (x.at) to.appendChild(button(T("Zum Ort"), function () {
      peek = front() !== "map";
      shut();
      Hub.send({ t: "keep_map", id: x.id });
    }));
    if (!old) to.appendChild(button(x.at ? T("Ort ändern") : T("Ort setzen"), function () { shut(); place1({ kind: kind, id: x.id }); }));
  }
  function shut() { open = false; draw(); }           // Popup zu, die Karte liegt frei
  // Erledigt (mit Rückgängig) bzw. Zurückholen und Löschen (zweiter Tipp bestätigt)
  function doneButtons(to, kind, x) {
    if (!old) {
      to.appendChild(button(T("Erledigt"), function (e) {
        e.stopPropagation();
        if (!Hub.connected) return info("error");
        open = false;
        Hub.send({ t: "keep_done", kind: kind, id: x.id, on: true });
        say(T("Erledigt"), "ok", 6000, function () { Hub.send({ t: "keep_done", kind: kind, id: x.id, on: false }); });
      }));
      return;
    }
    to.appendChild(button(T("Zurückholen"), function () { Hub.send({ t: "keep_done", kind: kind, id: x.id, on: false }); }));
    var del = button(T("Löschen"), function () { twice(x.id, del, function () { Hub.send({ t: "keep_del", kind: kind, id: x.id }); }); });
    if (sure === x.id) ask(del);      // neu gezeichnet, während die Rückfrage offen ist
    to.appendChild(del);
  }
  function ask(b, all) { b.textContent = all ? T("Für alle löschen?") : T("Wirklich löschen?"); b.classList.add("bad"); }
  function twice(id, b, fn, all) {
    if (sure === id) {
      if (Date.now() - sureAt < 500) return;          // Doppeltipp: Die Rückfrage hat noch niemand gelesen
      sure = null;
      return fn();
    }
    var text = b.textContent;
    sure = id;
    sureAt = Date.now();
    ask(b, all);
    setTimeout(function () {
      if (sure !== id) return;
      sure = null;
      b.textContent = text;
      b.classList.remove("bad");
      draw();
    }, 4000);
  }
  function drawMacros(box) {
    var m = state.macros;
    if (!m.game.length && !m.all.length) box.appendChild(el("p", "hint",
      T("Makros sind Tastenfolgen auf einen Tipp – angelegt werden sie am PC im Editor, Reiter „Makros“.")));
    [[state.name || T("Für dieses Spiel"), m.game], [T("Für alle Spiele"), m.all]].forEach(function (group) {
      if (!group[1].length) return;
      box.appendChild(el("h2", "", group[0]));
      var grid = el("div", "grid");
      group[1].forEach(function (x) {
        grid.appendChild(button(x.label, function () { Hub.send({ t: "keep_macro", id: x.id }); }, "key"));
      });
      box.appendChild(grid);
    });
    box.appendChild(button(T("Am PC anlegen"), function () { Hub.send({ t: "keep_macro_edit" }); }, "act solo"));
  }

  // ---------------- Rechts: Liste, Nahes zuerst
  function when(ms) {
    var d = new Date(ms), day = new Date(), time = ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
    if (d.toDateString() === day.toDateString()) return T("heute {0}", time);
    day.setDate(day.getDate() - 1);
    return d.toDateString() === day.toDateString() ? T("gestern {0}", time) : d.toLocaleDateString(T.lang);
  }
  function row(e) {
    var x = e.x, shown = e.key === pick && visible();
    var r = el("button", "row " + e.kind + (e.key === lit || shown ? " on" : "")), words = el("span", "words"), t;
    if (e.kind === "item") {
      t = el("img", "pic");
      t.loading = "lazy";
      t.alt = "";
      t.src = src(x.files[0]);
      words.appendChild(el("b", "", x.title || T("Bild")));
      words.appendChild(el("small", "", when(e.ms) + (x.files.length > 1 ? " · " + T("{0} Seiten", x.files.length) : "")));
    } else if (e.kind === "quest") {
      words.appendChild(el("b", "", calm(x.title)));
      if (x.by) words.appendChild(el("small", "", x.by));
    } else {
      t = el("span", "pic");
      t.appendChild(icon("pencil"));
      words.appendChild(el("b", "", x.text.slice(0, 120)));
      words.appendChild(el("small", "", when(e.ms)));
    }
    if (t) r.appendChild(t);
    r.appendChild(words);
    var todo = e.kind === "quest" ? (x.text || "").match(/^[☐☑]/gm) || [] : [];       // so viele Aufgaben sind erledigt
    if (todo.length > 1) r.appendChild(el("span", "sum", todo.filter(function (c) { return c === "☑"; }).length + "/" + todo.length));
    if (x.n) r.appendChild(el("span", "num", x.n));
    r.addEventListener("click", function () {
      if (pick !== e.key) page = 0;
      if (!x.done) old = false;                       // im großen Feld stehen offene Einträge auch neben „Erledigt“
      open = !(open && pick === e.key);               // noch ein Tipp schließt das Popup
      pick = tapped = e.key;
      lit = null;
      draw();
    });
    return r;
  }
  function fold(to, text, fn) { to.appendChild(button(text, fn, "fold")); }
  function rows(to, title, all) {
    if (title) to.appendChild(el("h2", "", title));
    all.forEach(function (e) { to.appendChild(row(e)); });
  }
  function doneFold(to, done, what) {
    if (done.length) fold(to, "▸ " + T("Erledigt ({0})", done.length), function () { old = what; open = false; pick = null; draw(); });
  }
  function drawList() {
    var list = $("list"), big = $("field"), at = {};
    function scrollers() { return [list].concat([].slice.call(document.querySelectorAll("#list .body, #field .body"))); }
    scrollers().forEach(function (s) { at[s.dataset.sec || ""] = s.scrollTop; });
    list.textContent = big.textContent = "";
    if (!big.hidden) drawField(big, 0, front());
    list.classList.toggle("split", made() && !old);
    var z = made() ? 100 : entry(tab).zoom;
    list.style.zoom = z / 100;
    list.style.setProperty("--zoom", z / 100);
    if (tab === "macros") drawMacros(list);
    else if (tab === "craft") drawStock(list, T("Bestand"));
    else if (tab === "chest") drawBoxes(list);
    else if (old) {
      fold(list, T("‹ Zurück"), function () { old = open = false; pick = null; draw(); });
      rows(list, T("Erledigt"), entries(true));
    } else if (made()) drawMain(list);
    else drawKept(list);
    fit();
    scrollers().forEach(function (s) { s.scrollTop = at[s.dataset.sec || ""] || 0; });
  }
  function drawKept(list) {
    var all = things(false);
    if (!all.length) list.appendChild(el("p", "hint", T("Noch nichts gemerkt. Unten: „Merken“ nimmt ein Buch oder Rätsel vom Bildschirm auf, der Stift schreibt eine Notiz.")));
    else if (!state.here) rows(list, state.name, all);
    else {
      var close = all.filter(function (e) { return e.x.near != null; }).sort(function (a, b) { return a.x.near - b.x.near; });
      var none = all.filter(function (e) { return !e.x.at; });
      var rest = all.filter(function (e) { return e.x.at && e.x.near == null; });
      rows(list, T("In der Nähe"), close);
      if (!close.length) list.appendChild(el("p", "hint", T("Hier ist nichts gemerkt.")));
      if (none.length) rows(list, T("Ohne Ort"), none);
      if (rest.length) {
        fold(list, (far ? "▾ " : "▸ ") + T("Weiter weg ({0})", rest.length), function () { far = !far; draw(); });
        if (far) rows(list, "", rest);
      }
    }
    drawFriends(list);                                // auch Markierungen: Deren Feld zeigt nicht jedes Layout, am PC gibt es keines
    doneFold(list, things(true), "things");
  }
  // Übersicht: je Feld ein Bereich, darüber das gesuchte Material. share: Anteil, wenn der Platz nicht reicht
  // field: Nummer des Feldes, sonst null. Ein Tipp auf seinen Titel wechselt den Baustein, der Pfeil davor klappt ein Feld der Spalte zu
  function section(list, name, title, share, act, fn, n, field) {
    var s = el("section", "sec"), head = el("div", "head"), body = el("div", "body");
    s.dataset.share = share;
    body.dataset.sec = name;
    var h = el("h2", "", field == null ? title : ""), slot = state.game + "/" + name;
    if (field != null) s.dataset.field = field;
    if (field) {
      var b = button("", function () {
        if (shutSecs[slot]) delete shutSecs[slot]; else shutSecs[slot] = 1;
        try { localStorage.setItem("shut", JSON.stringify(shutSecs)); } catch (e) {}
        draw();
      }, "flip");
      b.appendChild(icon("chevron-down"));
      b.setAttribute("aria-label", shutSecs[slot] ? T("Aufklappen") : T("Zuklappen"));
      b.setAttribute("aria-expanded", String(!shutSecs[slot]));
      head.appendChild(b);
      body.hidden = !!shutSecs[slot];
    }
    if (field != null) {
      var pickOne = button("", function () { shut(); askField(field); }, "name");
      pickOne.appendChild(el("span", "", title));
      if (n) pickOne.appendChild(el("small", "", n));
      pickOne.appendChild(icon("swap"));
      h.appendChild(pickOne);
    }
    head.appendChild(h);
    if (typeof act === "string") head.appendChild(button(act, fn));
    else if (act) { act.addEventListener("click", fn); head.appendChild(act); }
    s.appendChild(head);
    s.appendChild(body);
    list.appendChild(s);
    return body;
  }
  function drawMain(list) {
    var l = plan(), box;
    if (found && state.map && l.fields.indexOf("craft") < 1) {      // aus „Rezepte“ angetippt: Die Karte zeigt nur dieses Material
      var named = function (r) { return r.parts.filter(function (x) { return x.name === found.name; })[0]; };
      var having = state.recipes.filter(named), r = having.filter(function (x) { return x.id === found.id; })[0] || having[0];
      if (r) {
        found.id = r.id;
        box = section(list, "found", T("Fundorte"), 3, T("Zum Rezept"), function () {
          if (home("craft") === tab) seek(null);        // steht im großen Feld, gerade unter der Karte
          show(home("craft"));
          draw();
        });
        box.appendChild(part(named(r), r.id));
      }
    }
    l.fields.slice(1).forEach(function (id, i) { drawField(list, i + 1, id); });
  }
  // Ein Baustein in seinem Feld: Kopf mit Titel, Anzahl und Knopf, darunter der Inhalt
  function drawField(to, i, id) {
    var title = Fields.label(id, facts()), kind = id.split(":")[0], act = null, fn = null, n = 0, share = kind === "marks" ? 2 : 3, box, b;
    if (kind === "quests") {
      n = quests(false).length;
      act = button(!reading ? T("Einlesen") : ending ? T("Moment …") : T("Fertig##lesen"), null);
      act.disabled = reading && ending;
      fn = tapRead;
    } else if (kind === "marks") {
      n = state.marks.length;
      act = button("", null);
      act.setAttribute("aria-label", T("Markierung setzen"));
      act.appendChild(icon("plus"));
      fn = function () { shut(); askMark(); };
    } else if (kind === "craft") {
      n = state.recipes.length;
      act = T("Prüfen");
      fn = function () { readRecipe(); };
    } else if (kind === "kept") n = things(false).length;
    else if (kind === "bag" || kind === "box") {
      b = state.chests.boxes.filter(function (x) { return kind === "bag" ? x.own : "box:" + x.id === id; })[0];
      n = b ? b.items.length : 0;
    } else if (kind === "all") n = state.chests.all.length;
    else if (kind === "bags") n = bags().length + 1;
    box = section(to, id, title, share, act, fn, n, i);
    var z = plan().zoom[i];                             // Symbole, Text und Abstände zusammen: kleiner heißt auch mehr je Reihe
    box.style.zoom = z / 100;
    box.parentNode.firstChild.style.zoom = Fields.head(z) / 100;
    if (kind === "quests") drawQuests(box);
    else if (kind === "marks") drawMarks(box);
    else if (kind === "craft") drawCards(box);
    else if (kind === "stock") drawStock(box);
    else if (kind === "macros") drawMacros(box);
    else if (kind === "kept") drawKept(box);
    else if (kind === "bags") drawBags(box, mates(), "", true);
    else if (kind === "all" || b) {
      var grid = el("div", "stuff");
      drawThings(grid, b ? b.items : state.chests.all, "");
      box.appendChild(grid);
    } else if (kind === "bag") noBag(box);
    else box.appendChild(el("p", "hint", T("Diese Kiste gibt es nicht mehr. Tipp oben auf den Titel und wähl etwas anderes.")));
  }
  function tapRead() {
    if (!reading) return readQuests(false);
    ending = true;                                     // was schon aufgenommen ist, liest der Hub noch
    clearTimeout(endTimer);
    endTimer = setTimeout(function () { if (ending) { ending = false; draw(); } }, 15000);      // Hub weg: nicht gesperrt bleiben
    Hub.send({ t: "keep_quests", stop: true });
    draw();
    say(T("Liest noch den Rest …"));
  }
  function drawQuests(box) {
    var all = quests(false), groups = [];
    if (!state.quests.length) box.appendChild(el("p", "hint", T("Öffne im Spiel das Tagebuch und tipp auf Einlesen. Beim ersten Mal ziehst du am PC einen Rahmen darum.")));
    all.forEach(function (e) { if (groups.indexOf(e.x.group) < 0) groups.push(e.x.group); });
    groups.forEach(function (g) { rows(box, calm(g), all.filter(function (e) { return e.x.group === g; })); });
    doneFold(box, quests(true), "quests");
    if (reading) return;
    if (state.framed) {
      var again = el("div", "keep line");
      again.appendChild(el("p", "hint", T("Fehlen Quests oder steht hier Falsches? Zieh den Rahmen am PC neu: um Liste und Text, sonst nichts.")));
      again.appendChild(button(T("Neuer Rahmen"), function () { readQuests(true); }, "quiet"));
      box.appendChild(again);
    }
    if (!state.quests.length) return;
    var line = el("div", "keep line"), del = button(T("Alle löschen"), function () {
      twice("quests", del, function () { Hub.send({ t: "keep_quests_clear" }); });
    }, "quiet");
    line.appendChild(el("p", "hint", T("Andere Figur? Löscht alle Quests, auch erledigte.")));
    if (sure === "quests") ask(del);
    line.appendChild(del);
    box.appendChild(line);
  }
  function drawMarks(box) {
    var names = labels(), chips = el("div", "marks");
    if (!names.length) return;
    names.forEach(function (n) {
      var off = state.hide.indexOf(n.label) >= 0, b = markName(n, "button");
      b.setAttribute("aria-pressed", String(!off));
      b.classList.toggle("off", off);
      b.appendChild(el("small", "", n.count));
      b.addEventListener("click", function () { shut(); Hub.send({ t: "keep_hide", label: n.label, on: !off }); });
      chips.appendChild(b);
    });
    box.appendChild(chips);
  }
  // Jeder Bereich so hoch wie sein Inhalt. Reicht der Platz nicht, teilen sich nur die zu großen den Rest nach share.
  // Mit fester Höhe im Layout gilt stattdessen dessen Verhältnis, solange beide Felder offen sind.
  function fit() {
    var todo = [].slice.call($("list").querySelectorAll(".sec")), rest = $("list").clientHeight;
    var at = todo.map(function (s) { return s.lastChild.scrollTop; }), all = todo;
    todo.forEach(function (s) { s.style.height = ""; });
    todo = todo.map(function (s) { return { s: s, need: s.offsetHeight, share: +s.dataset.share }; });
    var l = plan(), two = todo.filter(function (x) { return x.s.dataset.field && !x.s.lastChild.hidden; });
    if (l.split === "A" && l.height !== "auto" && two.length === 2) {
      todo.forEach(function (x) {
        if (two.indexOf(x) >= 0) return;
        var h = Math.min(x.need, Math.floor(rest * .4));
        x.s.style.height = h + "px";
        rest -= h;
      });
      two[0].s.style.height = Math.floor(rest * Fields.PART[l.height]) + "px";
      two[1].s.style.height = Math.floor(rest * (1 - Fields.PART[l.height])) + "px";
      todo = [];
    }
    while (todo.length) {
      var sum = todo.reduce(function (n, x) { return n + x.share; }, 0);
      var part = function (x) { return rest * x.share / sum; }, least = function (x) { return Math.min(x.need, 116); };    // Kopf und eine Zeile
      var set = todo.filter(function (x) { return part(x) < least(x); }), size = least;
      if (!set.length) { set = todo.filter(function (x) { return x.need <= part(x); }); size = function (x) { return x.need; }; }
      if (!set.length) { set = todo; size = part; }
      var sizes = set.map(size);
      set.forEach(function (x, i) { x.s.style.height = Math.floor(sizes[i]) + "px"; rest -= sizes[i]; });
      todo = todo.filter(function (x) { return set.indexOf(x) < 0; });
    }
    all.forEach(function (s, i) { s.lastChild.scrollTop = at[i]; });
  }
  new ResizeObserver(fit).observe($("list"));
  if (document.fonts) document.fonts.ready.then(fit);       // mit der Ersatzschrift gemessen, brechen Zeilen anders um
  function labels() {                                 // Namen der Marken, häufigste zuerst
    var by = {};
    state.marks.forEach(function (m) {
      var n = by["$" + m.label] = by["$" + m.label] || { label: m.label, color: m.color, count: 0 };
      n.count++;
    });
    return Object.keys(by).map(function (k) { return by[k]; })
      .sort(function (a, b) { return b.count - a.count || (a.label < b.label ? -1 : 1); });
  }
  function markName(n, tag) {
    var e = el(tag, "mark"), dot = el("i");
    if (n.color) dot.style.setProperty("--c", n.color);
    e.appendChild(dot);
    e.appendChild(el("span", "", n.label));
    return e;
  }

  // ---------------- Karte
  // Platz für die Karte an den Launcher melden, sobald sich etwas ändert
  function area(id) {
    var r = $(id).getBoundingClientRect(), w = window.innerWidth, h = window.innerHeight;
    return !state.map || Games.isOpen || !r.width || !r.height || !w || !h ? null
      : [r.left / w, r.top / h, r.width / w, r.height / h].map(function (v) { return Math.min(1, Math.max(0, +v.toFixed(5))); });
  }
  function box() {
    var m = { t: "keep_map_box", box: area("mapbox"), pop: area("view"), set: !!placing, mark: !!state.relearn && !state.learn && !placing }, key = JSON.stringify([m, state.game]);
    if (!Hub.connected || key === boxSent) return;
    boxSent = key;
    Hub.send(m);
  }
  window.addEventListener("resize", box);
  new ResizeObserver(box).observe($("view"));         // Text im Popup wird länger oder kürzer
  new ResizeObserver(box).observe($("mapbox"));       // Spalte wird zur Leiste und zurück
  function place1(what) {                             // null = fertig oder abbrechen
    placing = what;
    if (!what) closeSheet();
    else if ("mark" in what) {
      openSheet(T("Tipp auf die Karte"), what.mark == null ? T("Danach schreibst du am PC den Namen.")
        : what.n ? T("„{0}“: {1} gesetzt. Tipp weiter oder auf Fertig.", what.mark, what.n)
          : T("Jeder Tipp setzt eine Markierung „{0}“.", what.mark), [], what.n ? T("Fertig##marke") : T("Abbrechen"));
    } else openSheet(T("Tipp auf die Karte"), T("Genau dort bekommt der Eintrag seine Nummer."), [], T("Abbrechen"));
    if (front() !== "map") draw(); else box();          // die Karte erscheint nur zum Antippen
  }

  // ---------------- Eigenes Zeichen zeigen, nur wenn der Hub es auf der Karte im Spiel nicht findet
  // und auf dieselbe Art die Überschrift des Rucksacks. {what: "map" oder "bag", tab, id, size: [Breite, Höhe] des Standbilds, at: Mitte der Vergrößerung oder null,
  // tap: letzter Tipp, skip: so viele abgelehnt, mark: [x, y, Radius], beim Rucksack [links, oben, rechts, unten], oder null, nr: der Suche, title: Überschrift}
  var lesson = null, ASK = {
    map: [T("Tipp ungefähr auf dein Zeichen"), T("Jetzt genau auf dein Zeichen"), T("Ist das dein Zeichen?"), T("Dort ist nichts eindeutig. Tipp genau auf dein Zeichen."),
      T("Gemerkt. Öffne die Karte im Spiel noch einmal."), T("Das Bild ist nicht mehr da. Öffne die Karte im Spiel noch einmal.")],
    bag: [T("Tipp ungefähr auf die Überschrift deines Rucksacks"), T("Jetzt genau auf die Überschrift"), T("Ist „{0}“ dein Rucksack?"),
      T("Dort ist keine Überschrift über Feldern zu lesen. Tipp genau auf den Namen deines Rucksacks."),
      T("Gemerkt. Öffne dein Inventar im Spiel noch einmal."), T("Das Bild ist nicht mehr da. Öffne dein Inventar im Spiel noch einmal.")]
  };
  function lessonScale() {                            // erst das ganze Bild, nach dem ersten Tipp ein Drittel der Höhe
    var p = $("still"), w = lesson.size[0], h = lesson.size[1], W = p.clientWidth, H = p.clientHeight, s = Math.min(W / w, H / h);
    if (lesson.at) s = Math.max(s, H / (h * (lesson.what === "bag" ? .5 : .3)));
    var m = lesson.what === "bag" && lesson.mark;       // das ganze Fenster zeigen
    if (m) return seen(Math.min(s, .9 * W / ((m[2] - m[0]) * w), .9 * H / ((m[3] - m[1]) * h)), [(m[0] + m[2]) / 2, (m[1] + m[3]) / 2]);
    return seen(s, lesson.at || [.5, .5]);
  }
  function seen(s, mid) {
    var w = lesson.size[0], h = lesson.size[1], W = $("still").clientWidth, H = $("still").clientHeight;
    var put = function (at, size, room) { return size * s <= room ? (room - size * s) / 2 : Math.min(0, Math.max(room - size * s, room / 2 - at * size * s)); };
    return { s: s, x: put(mid[0], w, W), y: put(mid[1], h, H) };
  }
  function drawLesson() {
    var to = $("teach"), p = $("still"), acts = $("teachacts");
    to.hidden = !lesson;
    if (!lesson) { p.textContent = ""; return; }
    var ask = ASK[lesson.what];
    var pic = p.querySelector("img");
    if (!pic || pic.dataset.id !== lesson.what + lesson.id) {
      p.textContent = "";
      pic = el("img");
      pic.dataset.id = lesson.what + lesson.id;
      pic.alt = "";
      pic.draggable = false;
      pic.src = src(lesson.what + "-" + lesson.id + ".jpg");
      p.appendChild(pic);
      p.appendChild(el("i"));
    }
    $("teachtext").textContent = lesson.wait ? T("Sucht …") : lesson.mark ? ask[2].replace("{0}", lesson.title) : ask[lesson.none ? 3 : lesson.at ? 1 : 0];
    acts.textContent = "";
    if (lesson.mark && !lesson.wait) {
      acts.appendChild(button(T("Stimmt"), function () {
        if (Hub.connected) Hub.send({ t: "keep_learn", what: lesson.what, id: lesson.id, ok: lesson.nr }); else info("error");
      }, "act go"));
      acts.appendChild(button(T("Nein, anderes"), function () { if (Hub.connected) lesson.skip++; askLesson(); }));
    }
    if (lesson.at) acts.appendChild(button(T("Ganzes Bild"), function () { lesson.at = lesson.mark = lesson.wait = lesson.none = null; drawLesson(); }));
    acts.appendChild(button(T("Abbrechen"), function () { lesson = null; draw(); }));
    // Erst jetzt messen: Text und Knöpfe nehmen dem Bild Platz weg
    var z = lessonScale(), ring = p.querySelector("i"), m = lesson.mark, w = lesson.size[0] * z.s, h = lesson.size[1] * z.s;
    pic.style.width = w + "px";
    pic.style.height = h + "px";
    pic.style.left = z.x + "px";
    pic.style.top = z.y + "px";
    ring.hidden = !m;
    ring.className = lesson.what;
    if (m && lesson.what === "bag") {
      ring.style.left = z.x + m[0] * w - 6 + "px";
      ring.style.top = z.y + m[1] * h - 6 + "px";
      ring.style.width = (m[2] - m[0]) * w + 12 + "px";
      ring.style.height = (m[3] - m[1]) * h + 12 + "px";
    } else if (m) {
      var r = Math.max(m[2] * h + 8, 16);
      ring.style.left = z.x + m[0] * w - r + "px";
      ring.style.top = z.y + m[1] * h - r + "px";
      ring.style.width = ring.style.height = 2 * r + "px";
    }
  }
  function askLesson() {
    if (!Hub.connected) return info("error");
    lesson.mark = null;
    lesson.none = false;
    lesson.wait = true;
    Hub.send({ t: "keep_learn", what: lesson.what, id: lesson.id, at: lesson.tap, skip: lesson.skip });
    drawLesson();
  }
  $("still").addEventListener("click", function (e) {
    if (!lesson || lesson.wait) return;
    var z = lessonScale(), b = $("still").getBoundingClientRect();
    var at = [(e.clientX - b.left - z.x) / (lesson.size[0] * z.s), (e.clientY - b.top - z.y) / (lesson.size[1] * z.s)];
    if (at[0] < 0 || at[0] > 1 || at[1] < 0 || at[1] > 1) return;
    if (!lesson.at) { lesson.at = at; return drawLesson(); }
    lesson.tap = at;
    lesson.skip = 0;
    askLesson();
  });
  $("learn").firstChild.textContent = T("Deine Position fehlt hier.");
  $("teachgo").textContent = T("Mein Zeichen zeigen");
  function teach(what, again) { if (Hub.connected) { shut(); Hub.send({ t: "keep_learn", what: what, again: !!again }); } else info("error"); }
  window.deckTeach = function () { teach("map", !state.learn); };         // Fadenkreuz auf der Karte (Launcher, am PC im Kartenfenster): Vielleicht ist das Gefundene falsch
  function tellPc(url) { if (window.parent !== window && window.parent.deckMark) window.parent.deckMark(url); }
  window.addEventListener("pagehide", function () { tellPc(null); });
  $("teachgo").addEventListener("click", function () { teach("map"); });
  function noBag(to) {                                // Rucksack fehlt: wie er kommt, und wenn der Hub ihn nicht erkennt, der Knopf zum Zeigen
    to.appendChild(el("p", "hint", state.learnbag ? T("Der Hub erkennt deinen Rucksack nicht. Lass dein Inventar im Spiel offen und tipp hier.") : T("Öffne im Spiel dein Inventar, dann steht hier, was darin ist.")));
    if (state.learnbag) to.appendChild(button(T("Rucksack zeigen"), function () { teach("bag"); }, "act solo"));
  }
  new ResizeObserver(function () { if (lesson) drawLesson(); }).observe($("still"));
  function onLesson(m) {
    if (m.game !== state.game) return;
    if (m.why === "error") return info("error");      // nicht gespeichert: „Stimmt“ geht noch einmal
    if (m.why) {
      lesson = null;
      draw();
      return m.why === "learned" ? say(ASK[m.what][4], "ok", 8000) : say(ASK[m.what][5], "", 8000);
    }
    if (m.size) lesson = { what: m.what, again: m.again, tab: tab, id: m.id, size: m.size, at: null, tap: null, skip: 0, mark: null };
    else if (!lesson || lesson.what !== m.what || lesson.id !== m.id || !lesson.wait) return;
    else {
      lesson.wait = false;
      lesson.mark = m.mark;
      lesson.nr = m.nr;
      lesson.title = m.title;
      lesson.none = !m.mark;
    }
    draw();
  }

  // ---------------- Auswahl an Stelle der Liste
  function openSheet(title, text, opts, close, cols) {
    var s = $("sheet"), grid = el("div", "opts" + (cols || ""));
    s.textContent = "";
    s.appendChild(el("h2", "", title));
    if (text) s.appendChild(el("p", "", text));
    opts.forEach(function (o) { grid.appendChild(o); });
    s.appendChild(grid);
    s.appendChild(button(close, function () { if (placing) place1(null); else closeSheet(); }, "act go"));
    s.hidden = false;
    $("list").hidden = true;
    bar();
  }
  function closeSheet() {
    if (sure != null) { sure = null; drawBig(); }
    $("sheet").hidden = true;
    $("list").hidden = false;
    bar();
  }
  function store(what) {                               // dieser Reiter auf diesem Tablet: {layout} oder {zoom}, leer = wieder wie am PC
    closeSheet();
    draw();
    if (Hub.connected) Hub.send(Object.assign({ t: "keep_layout", tab: tab }, what)); else info("error");
  }
  function sizes(now, fn) {
    var to = el("div", "sizes wide");
    Fields.ZOOMS.forEach(function (z) {
      var b = button(z + " %", function () { fn(z); });
      b.setAttribute("aria-pressed", String(now === z));
      to.appendChild(b);
    });
    return to;
  }
  function backToPc() { return button(T("Wieder wie am PC eingestellt"), function () { store({}); }, "act wide"); }
  function changed() { return (state.swapped || []).indexOf(tab) >= 0; }
  function askField(i) {
    var f = facts(), l = wish(), was = chosen();                                 // passt die Höhe nicht, verteilt plan() sie hier neu
    var opts = Fields.options(f).filter(function (id) { return !i || id !== "map"; }).map(function (id) {
      var next = Fields.put(l, i, id, f), b = button(Fields.label(id, f), function () { store({ layout: Fields.keep(was, l, next) }); });
      b.setAttribute("aria-pressed", String(l.fields[i] === id));
      return b;
    });
    if (l.fields[i] !== "map") {                        // die Karte zoomt man mit zwei Fingern
      opts.unshift(sizes(l.zoom[i], function (z) { store({ layout: Fields.keep(was, l, Fields.size(l, i, z)) }); }), el("h3", "", T("Inhalt")));
      opts.unshift(el("h3", "", T("Größe")));
    }
    if (changed()) opts.push(backToPc());
    openSheet(i ? T("Was steht in diesem Feld?") : T("Was steht im großen Feld?"), state.pc ? T("Gilt nur in diesem Fenster.") : T("Gilt nur auf diesem Tablet."), opts, T("Schließen"));
  }
  function askMark() {
    var used = labels(), have = used.map(function (n) { return n.label; });
    var ready = [T("Ressource"), T("Truhe"), T("Gegner"), T("Eingang"), T("Händler"), T("Ziel")]
      .filter(function (n) { return have.indexOf(n) < 0; }).map(function (n) { return { label: n }; });
    var opts = used.concat(ready).slice(0, Math.max(12, used.length)).map(function (n) {
      var b = button("", function () { place1({ mark: n.label, n: 0 }); });
      b.appendChild(markName(n, "span"));
      return b;
    });
    opts.push(button(T("Eigener Name …"), function () { place1({ mark: null, n: 0 }); }, "act wide"));
    openSheet(T("Was markierst du?"), "", opts, T("Abbrechen"));
  }
  function showMark(id) {
    var m = state.marks.filter(function (x) { return "m" + x.id === id; })[0];
    if (!m) return;
    var del = button(T("Markierung löschen"), function () {
      twice(id, del, function () { Hub.send({ t: "keep_del", kind: "mark", id: m.id }); closeSheet(); });
    }, "act wide");
    openSheet(m.label, "", shares() ? [shareButton("mark", m, "act wide"), del] : [del], T("Schließen"));
  }
  function askTimer() {
    var opts = [];
    [1, 5, 10, 15, 30, 60].forEach(function (m) {
      opts.push(button(T("{0} min", m), function () { Hub.send({ t: "keep_timer", min: m }); closeSheet(); }));
    });
    if (ends != null) opts.push(button(T("Timer stoppen"), function () { Hub.send({ t: "keep_timer", min: 0 }); closeSheet(); }, "act wide"));
    openSheet(T("Timer"), "", opts, T("Schließen"), " three");
  }
  function askMore() {
    var opts = [button(T("Spiel wählen"), function () { closeSheet(); Games.open(); }, "act wide")];
    if (state.keys) opts.push(button(T("Tasten-Panel öffnen"), openKeys, "act wide"));
    if (state.map && plan().fields.indexOf("marks") < 0) opts.push(button(T("Markierung setzen"), function () { closeSheet(); askMark(); }, "act wide"));
    opts.push(el("h3", "", T("Reiter „{0}“", Fields.tabName(entry(tab)))));
    if (made()) opts.push(button(T("Großes Feld: {0}", Fields.label(wish().fields[0], facts())), function () { askField(0); }, "act wide"));
    else {
      opts.push(sizes(entry(tab).zoom, function (z) { store({ zoom: z }); }));
      if (changed()) opts.push(backToPc());
    }
    opts.push(button(T("Am PC einstellen"), function () { closeSheet(); Hub.send({ t: "keep_layout_edit" }); }, "act wide"));
    if (state.save) {
      var b = button(T("Backup vom Spielstand"), function () { Hub.send({ t: "keep_backup" }); closeSheet(); }, "act wide");
      b.appendChild(el("small", "", T("Letztes: {0}", age())));
      opts.push(el("h3", "", T("Kopiert deine gespeicherten Spielstände am PC")), b);
    }
    opts.push(el("h3", "", T("Neuer Rahmen")));
    opts.push(button(T("Quests"), function () { show(made() ? tab : "main"); draw(); readQuests(true); }, "act wide"));
    opts.push(button(T("Merken"), function () { closeSheet(); Hub.send({ t: "keep_frame" }); }, "act wide"));
    var kinds = el("div", "grid wide");
    opts.push(el("h3", "", T("Art des Spiels")), kinds);
    [["rpg", T("Rollenspiel")], ["survival", T("Survival")]].forEach(function (k) {
      var b = button(k[1], function () { Hub.send({ t: "keep_kind", kind: k[0] }); closeSheet(); }, "act");
      b.setAttribute("aria-pressed", String(state.kind === k[0]));
      kinds.appendChild(b);
    });
    opts.push(el("h3", "", T("Rezept: Was fehlt, und wo gibt es das?")),
      button(T("Rezept prüfen"), function () { closeSheet(); readRecipe(); }, "act wide"));
    if (state.rframed || missed === state.game) {
      var spots = el("div", "grid wide");
      areas("act").forEach(function (b) { spots.appendChild(b); });
      opts.push(el("h3", "", T("Bereich mit dem Rezept am PC neu ziehen")), spots);
    }
    if (report) opts.push(el("h3", "", T("Etwas geht nicht?")), button(T("Problem melden"), function () {
      if (!Hub.connected) { info("error"); return; }
      closeSheet(); say(T("Stellt die Meldung zusammen …"), "", 30000); Hub.send({ t: "report_open" });
    }, "act wide"));
    openSheet(state.name || T("Mehr"), "", opts, T("Schließen"), " three");
  }
  // Vorschau: Gesendet wird genau das, was hier steht. Der Hub hält es so lange fest
  function askReport(m) {
    var words = el("textarea", "wide"), pic = null, opts = [words];
    words.maxLength = 2000; words.rows = 3; words.value = wrote();
    words.oninput = function () { wrote(words.value); };
    words.placeholder = T("Was hast du gemacht, und was ist schiefgegangen?");
    words.setAttribute("aria-label", words.placeholder);
    if (m.picture) {
      var img = el("img", "wide");
      img.src = "data:image/jpeg;base64," + m.picture;
      img.alt = T("Bild vom Spiel"); img.hidden = true;
      pic = button(T("Bild vom Spiel mitschicken"), function () {
        img.hidden = !img.hidden;
        pic.setAttribute("aria-pressed", String(!img.hidden));
      }, "act wide");
      pic.setAttribute("aria-pressed", "false");
      opts.push(pic, img);
    }
    opts.push(button(m.server ? T("Senden") : T("Als ZIP speichern"), function () {
      if (!Hub.connected) { say(T("Keine Verbindung zum PC"), "fail", 6000); return; }
      closeSheet(); say(m.server ? T("Sendet …") : T("Speichert …"));
      wrote(words.value, m.id);
      sent = { t: "report_send", id: m.id, text: words.value, picture: !!pic && !img.hidden };
      clearTimeout(sentTimer);
      sentTimer = setTimeout(function () { reported({ why: "late", id: m.id }); }, 120000);
      Hub.send(sent);
    }, "act go wide"), el("h3", "", T("Das wird gesendet. Dein Name, deine Geräte und Adressen sind ersetzt, Namen aus dem Spiel bleiben. Tippen zeigt den Text")));
    m.files.forEach(function (f) {
      var text = el("pre", "wide"), b = button(f.name, function () {
        if (!text.textContent) text.textContent = f.text;
        text.hidden = !text.hidden;
        b.setAttribute("aria-expanded", String(!text.hidden));
      }, "act wide");
      b.appendChild(el("small", "", T("{0} KB", Math.max(1, Math.round(f.text.length / 1000)))));
      b.setAttribute("aria-expanded", "false");
      text.hidden = true;
      opts.push(b, text);
    });
    say("");
    openSheet(T("Problem melden"), m.server ? T("Geht an den Betreiber deines Koop-Servers. Er löscht die Meldung nach 30 Tagen.")
      : T("Du bist mit keinem Koop-Server verbunden. Die Meldung wird am PC gespeichert, schick sie dann selbst weiter."), opts, T("Abbrechen"), " long");
  }
  function reported(m) {
    try {
      if ((m.number || m.file) && m.id && m.id === sessionStorage.getItem("meldung-id")) wrote("");      // nicht, was schon für die nächste getippt ist
    } catch (e) { /* kein Speicher: dann ist auch kein Text da */ }
    if (sent && m.id === sent.id) { clearTimeout(sentTimer); sent = null; }
    if (m.number) say(T("Danke! Deine Meldung hat die Nummer {0}.", m.number), "ok", 12000);
    else if (m.file) say((m.msg ? m.msg + " " : "") + T("Am PC gespeichert: {0}", m.file), m.msg ? "fail" : "ok", 20000);
    else say(m.why === "old" ? T("Diese Vorschau ist abgelaufen, öffne „Problem melden“ noch einmal.") + (wrote() ? " " + T("Dein Text ist noch da.") : "")
      : m.why === "late" ? T("Keine Antwort vom PC. Sieh dort im Ordner „meldungen“ nach, bevor du es noch einmal versuchst.") : T("Das hat nicht geklappt. Näheres steht am PC in bridge.log."), "fail", 12000);
  }

  function show(name) {
    if (name !== tab && name !== "macros" && (tab === "macros" || shows("macros"))) Hub.send({ t: "keep_macro_stop" });    // nichts läuft unsichtbar weiter
    if (state.map && (name !== tab || !made())) seek(null);
    if (tab === "craft" && name !== "craft") craftAt = $("craft").scrollTop;
    if (tab === "chest" && name !== "chest") { chestAt = $("chest").scrollTop; dealt = ""; }
    if (name !== tab) old = open = false;
    peek = false;
    tab = name;
    if (placing) place1(null); else closeSheet();
  }
  var strip = "";
  function drawTabs() {                                // nur neu bauen, wenn sich etwas geändert hat: Ein Tipp geht sonst ins Leere
    var all = Fields.shown(Fields.view(state.view), facts()), key = JSON.stringify(all.map(function (t) { return [t.id, Fields.tabName(t), Fields.tabIcon(t)]; }));
    if (key !== strip) {
      strip = key;
      $("tabs").textContent = "";
      all.forEach(function (t) {
        var b = button("", function () { show(t.id); draw(); }, "");
        b.dataset.tab = t.id;
        b.appendChild(icon(Fields.tabIcon(t)));
        b.appendChild(el("span", "", Fields.tabName(t)));
        $("tabs").appendChild(b);
      });
    }
    [].forEach.call($("tabs").children, function (b) { b.classList.toggle("on", b.dataset.tab === tab); });
  }
  // Ein Feld über die ganze Breite: Die Spalte wird zur Leiste oben. Was Platz in der Spalte braucht, holt sie so lange zurück.
  function bar() { document.body.classList.toggle("one", made() && plan().split === "C" && !old && !(found && state.map) && $("sheet").hidden); }
  function draw() {
    if (!entry(tab) || tab === "craft" && !crafts() || tab === "chest" && !chests()) show(first());      // weg, während er offen war
    if (old && !entries(true).length) old = false;
    if (open && !current()) open = false;
    if (!wide() && !current()) { var top = entries(!!old)[0]; pick = top ? top.key : null; page = 0; }
    if (found && !state.recipes.some(function (r) { return r.parts.some(function (p) { return p.name === found.name; }); })) seek(null);
    var e = current(), l = plan();
    document.body.style.setProperty("--side", Fields.side(window.innerWidth, l.width) + "px");
    if (lesson && (lesson.tab !== tab || lesson.what === "map" && !mapped() && !state.pc)) lesson = null;            // anderer Reiter
    $("mapbox").hidden = !mapped() || !!lesson;
    $("learn").hidden = !mapped() || !!lesson || !state.learn || !!placing;
    document.querySelector("main").className = lesson ? "teach" : $("learn").hidden ? "" : "short";
    drawLesson();
    $("field").hidden = !made() || front() === "map" || mapped();
    $("chest").hidden = tab !== "chest";
    $("craft").hidden = tab !== "craft";
    drawTabs();
    bar();
    $("view").hidden = !visible();
    $("view").className = reader() ? "" : e && e.kind === "item" ? "pop pic" : "pop";
    drawList();
    drawCraft();
    drawChest();
    drawAsked();
    drawBig();
    place();
    box();
    freshTrade();
  }

  // ---------------- Meldungen und Timer
  function say(text, cls, ms, undo) {
    clearTimeout(infoTimer);
    $("info").textContent = "";
    $("info").className = cls || "";
    if (!text) return;
    $("info").appendChild(el("span", "", text));
    if (undo) $("info").appendChild(button(T("Rückgängig"), function (e) { e.stopPropagation(); say(""); undo(); }, ""));
    if (ms) infoTimer = setTimeout(function () { say(""); }, ms);
  }
  function info(why, m) {
    if (why === "recipe" || why === "recipe_none") { missed = why === "recipe" ? null : state.game; draw(); }
    if (/^quests_(run|more)/.test(why)) reading = true;
    else if (/^(quests|read_off|read_stopped|error|game_back)/.test(why)) reading = false;
    if (!reading) ending = false;
    if (reading !== wasReading) { wasReading = reading; draw(); }
    if (ending) return say(T("Liest noch den Rest …"));
    if (why === "quests_rest" && !m.n) return say(T("Der Rest läuft im Hintergrund, du kannst weiterspielen."));
    if (why === "quests_rest") return say(T("{0} Quests gelesen. Der Rest läuft im Hintergrund, du kannst weiterspielen.", m.n));
    if (why === "quests_more") return say(T("{0} Quests gelesen. Scroll im Spiel weiter oder wähl Quests an, ich lese mit.", m.n));
    if (why === "quests") {
      var n = [m.new ? T("{0} neu", m.new) : "", m.changed ? T("Text ergänzt") : "", m.lost ? T("{0} Bilder nicht lesbar, lies sie am besten noch einmal ein", m.lost) : "",
        m.untitled ? T("bei einem Text fehlte die Überschrift") : "", m.weak ? T("ungenauer als sonst, RapidOCR lief nicht") : ""].filter(Boolean).join(" · "), gone = m.gone || [];
      if (gone.length) return say((n ? n + " · " : "") + T("{0} nicht mehr im Tagebuch, liegt unter Erledigt", gone.length), "ok", 12000, function () {
        gone.forEach(function (id) { Hub.send({ t: "keep_done", kind: "quest", id: id, on: false }); });
      });
      return say(n ? T("Eingelesen: {0}", n) : T("Eingelesen, nichts Neues"), m.lost || m.weak ? "" : "ok", m.lost || m.weak ? 15000 : 4000);
    }
    var ring = why === "timer", fail = why === "error" || why === "game_back" || why === "marks_full" || why === "pin_refused" || why === "look" || why === "nogame" || /^(save|quests|hint|recipe|read|chest)_(?!run)/.test(why), good = why === "kept" || why === "recipe" || why === "saved";
    say(INFO[why] || "", ring ? "ring" : fail ? "fail" : good ? "ok" : "",
      ring ? 60000 : fail || why === "shot" ? 8000 : /^(saved|edit|layout)/.test(why) ? 5000 : good ? 2500 : 0);
  }
  function age() {
    if (saved == null) return T("noch nie");
    var min = Math.floor((Date.now() - saved) / 60000), h = Math.floor(min / 60), d = Math.floor(h / 24);
    if (min < 1) return T("gerade eben");
    if (h < 1) return T("vor {0} min", min);
    if (d < 1) return T("vor {0} h", h);
    return d === 1 ? T("vor 1 Tag") : T("vor {0} Tagen", d);
  }
  function clock() {
    var left = ends == null ? null : Math.max(0, Math.round((ends - Date.now()) / 1000));
    $("clock").classList.toggle("run", left != null);
    $("clock").querySelector("b").textContent = left == null ? "" : Math.floor(left / 60) + ":" + ("0" + left % 60).slice(-2);
  }
  setInterval(clock, 500);

  // ---------------- Bedienung und Hub
  function openKeys() {
    try { localStorage.setItem("game", state.game); } catch (e) {}   // auch ohne laufendes Spiel dessen Tasten
    location.replace("/?tasten=1");
  }
  document.querySelectorAll("[data-do]").forEach(function (b) {
    b.addEventListener("click", function () {
      show(tab);                                      // bleibt im Reiter, nur eine offene Auswahl geht zu
      if (old === "things") old = false;
      draw();
      if (b.dataset.do === "keep_shot") info("shot");
      Hub.send({ t: b.dataset.do });
    });
  });
  $("more").addEventListener("click", function () { if (placing) place1(null); askMore(); });
  $("clock").addEventListener("click", function () { if (placing) place1(null); askTimer(); });
  $("info").addEventListener("click", function () { say(""); });
  $("close").addEventListener("click", shut);

  // Neues Bild oder neue bzw. geänderte Notiz seit dem letzten Stand: diesen Eintrag zeigen
  function take(m) {
    var same = m.game === state.game, start = !known, marks = {}, fresh = null, ran = shows("macros"), round = state.koop && state.koop.active;
    m.items.forEach(function (i) {
      i.files.forEach(function (f, n) {
        marks[f] = true;
        if (same && known && !known[f]) fresh = { key: "p" + i.id, page: n };
      });
    });
    m.notes.forEach(function (n) {
      var mark = n.id + " " + n.text;
      marks[mark] = true;
      if (same && known && !known[mark]) fresh = { key: "n" + n.id, page: 0 };
    });
    m.quests.forEach(function (q) {                   // gerade eingelesene Quest mit Text gleich zeigen
      var mark = "q" + q.id + q.text;
      marks[mark] = true;
      if (same && known && !known[mark] && q.text && made()) { pick = "q" + q.id; old = false; open = !placing; }
    });
    var newest = m.recipes[0], had = state.recipes[0];         // gerade gelesenes Rezept gleich zeigen
    if (same && known && newest && (!had || newest.ts > had.ts)) {
      seek(null);
      open = old = false;
      fresh = null;
      state = m;
      if (!shows("craft")) show(home("craft"));
      $("craft").scrollTop = craftAt = 0;
    }
    if (!same) {
      found = lesson = null;
      pick = lit = null;
      page = 0;
      old = open = far = false;
      if (placing) place1(null);
      say("");
    }
    if (fresh) lit = fresh.key;                       // in „Gemerkt“ hervorgehoben, sonst sagt es nur die Meldung
    if (fresh && !m.map && tab !== "macros") { state = m; show(home("kept")); }  // ohne Karte ist links Platz dafür
    if (fresh && (tab === "kept" || !m.map && shows("kept"))) { pick = fresh.key; page = fresh.page; old = false; }
    var was = same && entry(tab);
    if (!same || start) { state = m; show(first()); }
    if (!same) { chest = chestAt = 0; wanted = ""; asked = null; $("chest").textContent = ""; }
    if (!same || round !== (m.koop && m.koop.active)) { desk = "boxes"; who = dealt = ""; trade = deal = null; }      // andere Runde
    if (!same) craftAt = 0;                           // erst nach show(), das merkt sich die Stelle vom vorigen Spiel
    known = marks;
    state = m;
    if (m.pc) tellPc(m.learn || m.relearn ? m.maplink || null : null);
    if (lesson && !(lesson.again ? m.relearn : lesson.what === "bag" ? m.learnbag : m.learn)) lesson = null;                      // inzwischen von selbst gefunden, oder am anderen Tablet gezeigt
    if (was && !was.off && entry(tab) && entry(tab).off) show(first());                       // gerade am PC ausgeblendet
    if (ran && made() && !shows("macros")) Hub.send({ t: "keep_macro_stop" });      // Baustein ersetzt
    ends = m.left == null ? null : Date.now() + m.left * 1000;
    saved = !m.save || m.save.last == null ? null : Date.now() - m.save.last * 1000;
    clock();
    draw();
    if (fresh) info("kept");
    var on = fresh && $("list").querySelector(".on");
    if (on) on.scrollIntoView({ block: "nearest" });
  }
  Hub.onStatus(function (ok) { boxSent = dealt = ""; found = null; if (lesson && lesson.wait) { lesson.wait = false; drawLesson(); } if (ok) sub(); });
  // Fläche der Seite für die Vorschau im Editor. Beim Tippen verkleinert die Bildschirmtastatur sie, das zählt nicht.
  function size() { return /^(INPUT|TEXTAREA)$/.test((document.activeElement || {}).tagName) ? null : [window.innerWidth, window.innerHeight]; }
  function sub() { Hub.send({ t: "keep_sub", size: size() }); }
  var sizeTimer = 0;
  window.addEventListener("resize", function () {
    draw();
    clearTimeout(sizeTimer);
    sizeTimer = setTimeout(function () { if (size()) Hub.send({ t: "keep_size", size: size() }); }, 1000);
  });
  Games.start({ send: Hub.send, place: $("look"), toggle: box });     // offen: Die Karte läge sonst darüber
  Hub.on(function (m) {
    if (m.t === "hello") {
      report = m.report === true;
      if (sent) Hub.send(sent);             // die Verbindung war weg: Der Hub sagt, was daraus wurde, und sendet nichts doppelt
    }
    if (Games.on(m)) return;
    var g = m.view || m.game || (m.t === "view" ? m.last : null);
    if (m.t === "hello" && m.keep === false) location.replace("/");   // im WLAN gesperrt: nur Tasten-Panels
    else if (/^(game|hello|view)$/.test(m.t) && g && g.id === "star-citizen") location.replace("/");
    else if (m.t === "game" || m.t === "view") { found = null; sub(); }      // der Hub zeigt auf der Karte wieder alles
    else if (m.t === "keep_info") { if (m.why === "marks_full" && placing) place1(null); info(m.why, m); }
    else if (m.t === "keep") take(m);
    else if (m.t === "report_on") report = m.on;
    else if (m.t === "report") askReport(m);
    else if (m.t === "report_done") { reported(m); Hub.send({ t: "report_seen", id: m.id }); }
    else if (m.t === "keep_lesson") onLesson(m);
    else if (m.t === "keep_past") showPast(m);
    else if (m.t === "keep_trade") onTrade(m);
    else if (m.t === "keep_found" && found && found.name === m.name) { found.n = m.n; draw(); }
    else if (m.t === "keep_pick" && !placing) {      // auf der Karte angetippt
      if (m.key[0] === "m") showMark(m.key);
      else if (m.key[0] === "f") showFriend(m.key);
      else {
        old = false;
        show(m.key[0] !== "q" ? home("kept") : made() ? tab : "main");
        closeSheet(); pick = m.key; page = 0; lit = null; open = true; draw();
      }
    } else if (m.t === "keep_spot" && placing && m.game === state.game) {
      var p = placing;
      if (p.mark != null) {                                          // dieselbe Art gleich noch einmal
        Hub.send({ t: "keep_mark", label: p.mark, at: m.at });
        place1({ mark: p.mark, n: p.n + 1 });
        return;
      }
      place1(null);
      Hub.send("mark" in p ? { t: "keep_note", mark: m.at } : { t: "keep_place", kind: p.kind, id: p.id, at: m.at });
    }
  });
  draw();
})();
