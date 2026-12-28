"use strict";
// Panel zum laufenden Spiel: Karte, Bilder, Notizen und Makros (bridge/keep.py). Rahmen und Text entstehen am PC.
// Die Karte zeichnet nicht diese Seite: Sie meldet nur, wo Platz ist (keep_map_box), der Launcher legt dort seine
// Karten-Kachel darüber. Was über der Karte liegen soll, muss deshalb daneben stehen.
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var state = { items: [], notes: [], marks: [], hide: [], macros: { game: [], all: [] } }, tab = "kept", old = false;
  var open = false, far = false, lit = null;  // Karte: Eintrag zum Lesen offen, „Weiter weg“ ausgeklappt, gerade neu
  var placing = null, boxSent = "";           // {kind, id} oder {mark: true}: der nächste Tipp auf die Karte setzt den Ort
  var pick = null, page = 0, known = null;    // gezeigter Eintrag, Seite, schon bekannte Bilder und Notizstände
  var ends = null, saved = null, sure = null, infoTimer = 0;
  var INFO = {
    frame: T("Zieh am PC einen Rahmen um das, was du merken willst"), note: T("Schreib am PC, Enter speichert"),
    error: T("Das hat nicht geklappt"), timer: T("Timer abgelaufen"),
    spot: T("Tipp auf die Karte: genau dort kommt es hin"),
    edit: T("Am PC öffnet sich der Editor, Reiter „Makros“"),
    edit_hint: T("Anlegen am PC: Editor über das Symbol in der Taskleiste, Reiter „Makros“"),
    save_run: T("Sichert …"), saved: T("Gesichert"),
    save_empty: T("Nicht gesichert: Keine Spielstände gefunden"),
    save_big: T("Nicht gesichert: Die Spielstände sind größer als 5 GB"),
    save_changing: T("Nicht gesichert: Die Dateien ändern sich gerade. Versuch es gleich noch einmal."),
    save_error: T("Nicht gesichert: Fehler beim Kopieren (Einzelheiten im Log am PC)")
  };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(text, fn, cls) {
    var b = el("button", "chip " + (cls || ""), text);
    b.addEventListener("click", fn);
    return b;
  }
  function src(f) { return "/gemerkt/" + state.game + "/" + f; }
  // Bilder und Notizen gemeinsam, neueste zuerst
  function entries(done) {
    return state.items.map(function (x) { return { key: "p" + x.id, kind: "item", ms: x.ms, x: x }; })
      .concat(state.notes.map(function (x) { return { key: "n" + x.id, kind: "note", ms: x.id, x: x }; }))
      .filter(function (e) { return !!e.x.done === done; })
      .sort(function (a, b) { return b.ms - a.ms; });
  }
  function current() { return entries(old).filter(function (e) { return e.key === pick; })[0]; }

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

  // ---------------- Anzeige
  function empty(text) {
    img = null;
    fingers = {};
    $("big").textContent = "";
    $("big").appendChild(el("div", "empty", text));
  }
  function drawBig() {
    var e = current(), big = $("big"), acts = $("acts"), pager = $("pager");
    acts.textContent = "";
    pager.textContent = "";
    if (!e) {
      var n = entries(true).length;
      empty(n ? T("Alles erledigt. Die Einträge liegen unter „Älter ({0})“ unten links.", n)
        : T("Öffne im Spiel ein Buch oder ein Rätsel und tippe auf Merken – oder schreib dir eine Notiz."));
      return;
    }
    var x = e.x;
    if (tab === "map") acts.appendChild(button(T("✕ Karte"), function () { open = false; draw(); }));
    if (e.kind === "note") {
      var t = big.querySelector(".text");
      if (!t || t.dataset.key !== e.key || t.textContent !== x.text) {      // sonst bleibt die Leseposition
        img = null;
        fingers = {};
        big.textContent = "";
        t = el("div", "text", x.text);
        t.dataset.key = e.key;
        big.appendChild(t);
      }
      if (!old) acts.appendChild(button(T("Ändern"), function () { Hub.send({ t: "keep_note", id: x.id }); }));
      placeButtons(acts, "note", x);
      doneButtons(acts, "note", x);
      return;
    }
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
      pager.appendChild(button("‹", function () { turn(-1); }));
      pager.appendChild(el("span", "", T("Seite {0}/{1}", page + 1, x.files.length)));
      pager.appendChild(button("›", function () { turn(1); }));
    }
    if (!old) acts.appendChild(button(T("+ Seite"), function () { Hub.send({ t: "keep_shot", id: x.id }); }));
    placeButtons(acts, "item", x);
    doneButtons(acts, "item", x);
  }
  function placeButtons(to, kind, x) {
    if (!state.map) return;
    if (x.at) to.appendChild(button(T("Zum Ort"), function () {
      toMap();
      Hub.send({ t: "keep_map", id: x.id });
    }));
    if (!old) to.appendChild(button(x.at ? T("Ort ändern") : T("Ort setzen"), function () { toMap(); place1({ kind: kind, id: x.id }); }));
  }
  function toMap() { show("map"); open = false; old = false; draw(); }
  function place1(what) {                             // null = abbrechen
    placing = what;
    $("mark").classList.toggle("on", !!(what && what.mark));
    info(what ? "spot" : "");
    box();
  }
  // Erledigt bzw. Zurückholen und Löschen (zweiter Tipp bestätigt)
  function doneButtons(to, kind, x) {
    if (!old) {
      to.appendChild(button(T("Erledigt"), function (e) {
        e.stopPropagation();
        Hub.send({ t: "keep_done", kind: kind, id: x.id, on: true });
      }));
      return;
    }
    to.appendChild(button(T("Zurückholen"), function () { Hub.send({ t: "keep_done", kind: kind, id: x.id, on: false }); }));
    var del = button(T("Löschen"), function () {
      if (sure === x.id) { sure = null; Hub.send({ t: "keep_del", kind: kind, id: x.id }); return; }
      sure = x.id;
      ask();
      setTimeout(function () { if (sure === x.id) { sure = null; draw(); } }, 4000);
    });
    function ask() { del.textContent = T("Wirklich löschen?"); del.classList.add("bad"); }
    if (sure === x.id) ask();      // neu gezeichnet, während die Rückfrage offen ist
    to.appendChild(del);
  }
  // ---------------- Karte: Einträge daneben, Nahes zuerst
  function when(ms) {
    var d = new Date(ms), day = new Date(), time = ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
    if (d.toDateString() === day.toDateString()) return T("heute {0}", time);
    day.setDate(day.getDate() - 1);
    return d.toDateString() === day.toDateString() ? T("gestern {0}", time) : d.toLocaleDateString(T.lang);
  }
  function row(e) {
    var x = e.x, r = el("div", "row" + (e.key === lit || open && e.key === pick ? " on" : "")), b = el("button", "what"), t;
    if (e.kind === "item") {
      t = el("img");
      t.loading = "lazy";
      t.alt = "";
      t.src = src(x.files[0]);
      b.appendChild(t);
      b.appendChild(el("p", "", when(e.ms) + (x.files.length > 1 ? "\n" + T("{0} Seiten", x.files.length) : "")));
    } else b.appendChild(el("p", "", "✎ " + x.text.slice(0, 120)));
    if (x.n) b.appendChild(el("span", "num", x.n));
    b.addEventListener("click", function () {
      if (pick !== e.key) page = 0;
      pick = e.key;
      open = true;
      lit = null;
      draw();
    });
    var ok = el("button", "tick", "✓");
    ok.setAttribute("aria-label", T("Erledigt"));
    ok.addEventListener("click", function () { Hub.send({ t: "keep_done", kind: e.kind, id: x.id, on: true }); });
    r.appendChild(b);
    r.appendChild(ok);
    return r;
  }
  function drawNear() {
    var list = $("list"), all = entries(false), at = list.scrollTop;
    list.textContent = "";
    function part(title, rows) {
      list.appendChild(el("h2", "label", title));
      rows.forEach(function (e) { list.appendChild(row(e)); });
    }
    var close = all.filter(function (e) { return e.x.near != null; }).sort(function (a, b) { return a.x.near - b.x.near; });
    var none = all.filter(function (e) { return !e.x.at; });
    var rest = all.filter(function (e) { return e.x.at && e.x.near == null; });
    if (!all.length) list.appendChild(el("p", "hint", T("Noch nichts gemerkt. Öffne im Spiel ein Buch oder ein Rätsel und tippe auf Merken.")));
    else if (!state.here) part(T("Gemerkt"), all);
    else {
      part(T("In der Nähe"), close);
      if (!close.length) list.appendChild(el("p", "hint", T("Hier ist nichts gemerkt.")));
      if (none.length) part(T("Ohne Ort"), none);
      if (rest.length) {
        var more = button(T("Weiter weg ({0})", rest.length), function () { far = !far; draw(); }, far ? "on" : "");
        list.appendChild(more);
        if (far) rest.forEach(function (e) { list.appendChild(row(e)); });
      }
    }
    var names = labels();
    if (names.length) {
      list.appendChild(el("h2", "label", T("Marken")));
      var box1 = el("div", "marks");
      names.forEach(function (n) {
        var off = state.hide.indexOf(n.label) >= 0;
        box1.appendChild(button(n.label + "  " + n.count, function () {
          Hub.send({ t: "keep_hide", label: n.label, on: !off });
        }, off ? "off" : "on"));
      });
      list.appendChild(box1);
    }
    list.scrollTop = at;
  }
  function labels() {                                 // Namen der Marken, häufigste zuerst
    var by = {};
    state.marks.forEach(function (m) { by["$" + m.label] = (by["$" + m.label] || 0) + 1; });
    return Object.keys(by).map(function (k) { return { label: k.slice(1), count: by[k] }; })
      .sort(function (a, b) { return b.count - a.count || (a.label < b.label ? -1 : 1); });
  }
  // Platz für die Karte an den Launcher melden, sobald sich etwas ändert
  function box() {
    var r = $("mapbox").getBoundingClientRect(), w = window.innerWidth, h = window.innerHeight, b = null;
    if (tab === "map" && !open && state.map && r.width && w && h)
      b = [r.left / w, r.top / h, r.width / w, r.height / h].map(function (v) { return Math.min(1, Math.max(0, +v.toFixed(5))); });
    var m = { t: "keep_map_box", box: b, set: !!placing }, key = JSON.stringify([m, state.game]);
    if (!Hub.connected || key === boxSent) return;
    boxSent = key;
    Hub.send(m);
  }
  window.addEventListener("resize", box);

  function drawList() {
    var list = $("list"), older = entries(true).length;
    if (tab === "map") {
      $("oldHead").hidden = $("old").hidden = true;
      $("side").hidden = false;
      drawNear();
      return;
    }
    list.textContent = "";
    entries(old).forEach(function (e) {
      var x = e.x, b = el("button", "thumb" + (e.kind === "note" ? " memo" : "") + (e.key === pick ? " on" : ""));
      if (e.kind === "note") b.appendChild(el("p", "", "✎ " + x.text.slice(0, 120)));
      else {
        var t = el("img");
        t.loading = "lazy";
        t.alt = "";
        t.src = src(x.files[0]);
        b.appendChild(t);
        if (x.files.length > 1) b.appendChild(el("span", "pages", T("{0} S.", x.files.length)));
      }
      b.addEventListener("click", function () { if (pick !== e.key) { pick = e.key; page = 0; draw(); } });
      list.appendChild(b);
    });
    $("oldHead").hidden = !old;
    $("old").hidden = !old && !older;
    $("old").classList.toggle("on", old);
    $("old").textContent = old ? T("‹ Zurück") : T("Älter ({0})", older);
    $("side").hidden = !list.children.length && $("old").hidden;
  }
  function drawMacros() {
    var box = $("macros"), m = state.macros, any = m.game.length + m.all.length;
    box.textContent = "";
    if (!any) box.appendChild(el("div", "empty",
      T("Makros sind Tastenfolgen auf einen Tipp – angelegt werden sie am PC im Editor, Reiter „Makros“.")));
    [[T("Für dieses Spiel"), m.game], [T("Für alle Spiele"), m.all]].forEach(function (group) {
      if (!group[1].length) return;
      box.appendChild(el("h2", "label", group[0]));
      var grid = el("div", "grid");
      group[1].forEach(function (x) {
        var b = el("button", "key", x.label);
        b.addEventListener("click", function () { Hub.send({ t: "keep_macro", id: x.id }); });
        grid.appendChild(b);
      });
      box.appendChild(grid);
    });
    box.appendChild(button(T("+ Neu"), function () { Hub.send({ t: "keep_macro_edit" }); }, "new"));
  }
  function show(name) {
    if (tab === "macros" && name !== "macros") Hub.send({ t: "keep_macro_stop" });    // nichts läuft unsichtbar weiter
    if (name !== "map") { open = false; if (placing) place1(null); }
    tab = name;
    $("sheet").hidden = true;
  }
  function draw() {
    if (tab === "map") { old = false; if (open && !current()) open = false; }
    if (old && !entries(true).length) old = false;
    if (!current()) { var first = entries(old)[0]; pick = first ? first.key : null; page = 0; }
    $("game").textContent = state.name || "";
    $("keys").hidden = !state.keys;
    $("kept").hidden = tab === "macros";
    $("kept").classList.toggle("map", tab === "map");
    $("mapbox").hidden = tab !== "map" || open;
    $("view").hidden = tab === "map" && !open;
    $("mark").hidden = tab !== "map";
    document.querySelector("[data-tab=map]").hidden = !state.map;
    $("macros").hidden = tab !== "macros";
    document.querySelectorAll("[data-tab]").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === tab); });
    $("backup").hidden = !state.save;
    drawList();
    drawBig();
    drawMacros();
    place();
    box();
  }
  function info(why) {
    var ring = why === "timer", fail = why === "error" || /^save_(?!run)/.test(why);
    clearTimeout(infoTimer);
    $("info").textContent = INFO[why] || "";
    $("game").hidden = !!INFO[why];
    $("info").classList.toggle("ring", ring);
    $("info").classList.toggle("fail", fail);
    var ms = ring ? 60000 : fail ? 8000 : /^(saved|edit)/.test(why) ? 5000 : 0;
    if (ms) infoTimer = setTimeout(function () { info(""); }, ms);
  }

  // ---------------- Timer
  function age() {
    if (saved == null) return T("noch nie");
    var min = Math.floor((Date.now() - saved) / 60000), h = Math.floor(min / 60), d = Math.floor(h / 24);
    if (min < 1) return T("gerade eben");
    if (h < 1) return T("vor {0} min", min);
    if (d < 1) return T("vor {0} h", h);
    return d === 1 ? T("vor 1 Tag") : T("vor {0} Tagen", d);
  }
  function clock() {
    $("backupAge").textContent = age();
    var left = ends == null ? null : Math.max(0, Math.round((ends - Date.now()) / 1000));
    $("timer").classList.toggle("on", left != null);
    $("timer").textContent = left == null ? T("Timer")
      : Math.floor(left / 60) + ":" + ("0" + left % 60).slice(-2);
  }
  setInterval(clock, 500);
  // Auswahl: neben der Karte über der Liste, sonst unten rechts
  function openSheet(card) {
    var sheet = $("sheet"), side = tab === "map", r = $("side").getBoundingClientRect();
    sheet.textContent = "";
    sheet.appendChild(card);
    sheet.classList.toggle("side", side);
    ["left", "top", "width", "height"].forEach(function (k) { sheet.style[k] = side ? r[k] + "px" : ""; });
    sheet.hidden = false;
  }
  function choice(card, text, fn, cls) {
    var b = el("button", "key " + (cls || ""), text);
    b.addEventListener("click", fn);
    card.appendChild(b);
  }
  function askMark(at) {
    var card = el("div", "card names"), used = labels().map(function (n) { return n.label; });
    var ready = [T("Ressource"), T("Truhe"), T("Gegner"), T("Eingang"), T("Händler"), T("Ziel")];
    card.appendChild(el("h2", "label", T("Was ist hier?")));
    used.concat(ready.filter(function (n) { return used.indexOf(n) < 0; })).slice(0, 12).forEach(function (n) {
      choice(card, n, function () { Hub.send({ t: "keep_mark", label: n, at: at }); });
    });
    choice(card, T("Eigener Name …"), function () { Hub.send({ t: "keep_note", mark: at }); }, "wide");
    choice(card, T("Abbrechen"), function () {}, "wide ghost");
    openSheet(card);
  }
  function showMark(id) {
    var m = state.marks.filter(function (x) { return "m" + x.id === id; })[0], card = el("div", "card names");
    if (!m) return;
    card.appendChild(el("h2", "label", m.label));
    choice(card, T("Marke löschen"), function () { Hub.send({ t: "keep_del", kind: "mark", id: m.id }); }, "wide");
    choice(card, T("Schließen"), function () {}, "wide ghost");
    openSheet(card);
  }
  $("mark").addEventListener("click", function () {
    open = false;
    draw();
    place1(placing && placing.mark ? null : { mark: true });
  });
  $("timer").addEventListener("click", function () {
    var card = el("div", "card");
    var add = function (text, min) {
      choice(card, text, function () { Hub.send({ t: "keep_timer", min: min }); });
    };
    [1, 5, 10, 15, 30, 60].forEach(function (m) { add(T("{0} min", m), m); });
    if (ends != null) add(T("Stopp"), 0);
    openSheet(card);
  });
  $("sheet").addEventListener("click", function () { $("sheet").hidden = true; });

  // ---------------- Bedienung und Hub
  document.querySelectorAll("[data-tab]").forEach(function (b) {
    b.addEventListener("click", function () { show(b.dataset.tab); draw(); });
  });
  $("old").addEventListener("click", function () { old = !old; pick = null; draw(); });
  $("backup").addEventListener("click", function () { Hub.send({ t: "keep_backup" }); });
  $("keys").addEventListener("click", function () {
    try { localStorage.setItem("game", state.game); } catch (e) {}   // auch ohne laufendes Spiel dessen Tasten
    location.replace("/?tasten=1");
  });
  document.querySelectorAll("[data-do]").forEach(function (b) {
    b.addEventListener("click", function () {
      if (placing) place1(null);
      if (tab === "macros") show(state.map ? "map" : "kept");
      old = false;
      draw();
      Hub.send({ t: b.dataset.do });
    });
  });
  $("info").addEventListener("click", function () { if (placing) place1(null); else info(""); });

  // Neues Bild oder neue bzw. geänderte Notiz seit dem letzten Stand: diesen Eintrag zeigen
  function take(m) {
    var same = m.game === state.game, first = !known, marks = {}, fresh = null;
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
    if (!same) {
      pick = lit = placing = null;
      page = 0;
      old = open = far = false;
      $("mark").classList.remove("on");
      info("");
    }
    if (fresh) { lit = pick = fresh.key; page = fresh.page; old = false; }    // auf der Karte bleibt sie sichtbar, die Liste hebt es hervor
    if (!same || first || tab === "map" && !m.map) { state = m; show(m.map ? "map" : "kept"); }
    known = marks;
    state = m;
    ends = m.left == null ? null : Date.now() + m.left * 1000;
    saved = !m.save || m.save.last == null ? null : Date.now() - m.save.last * 1000;
    clock();
    draw();
    var on = fresh && $("list").querySelector(".on");
    if (on) on.scrollIntoView({ block: "nearest" });
  }
  Hub.onStatus(function (ok) { boxSent = ""; if (ok) Hub.send({ t: "keep_sub" }); });
  Hub.on(function (m) {
    if (m.t === "hello" && m.keep === false) location.replace("/");   // im WLAN nur Tasten-Panels
    else if ((m.t === "game" || m.t === "hello") && m.game && m.game.id === "star-citizen") location.replace("/");
    else if (m.t === "game") Hub.send({ t: "keep_sub" });
    else if (m.t === "keep_info") info(m.why);
    else if (m.t === "keep") take(m);
    else if (m.t === "keep_pick" && tab === "map") {              // auf der Karte angetippt
      if (m.key[0] === "m") showMark(m.key);
      else { pick = m.key; page = 0; lit = null; open = true; draw(); }
    } else if (m.t === "keep_spot" && placing && m.game === state.game) {
      var p = placing;
      place1(null);
      if (p.mark) askMark(m.at);
      else Hub.send({ t: "keep_place", kind: p.kind, id: p.id, at: m.at });
    }
  });
  draw();
})();
