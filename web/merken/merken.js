"use strict";
// Gemerkt: Bilder, Notizen und Makros zum laufenden Spiel (bridge/keep.py). Rahmen und Text entstehen am PC.
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var state = { items: [], notes: [], macros: { game: [], all: [] } }, tab = "kept", old = false;
  var pick = null, page = 0, known = null;    // gezeigter Eintrag, Seite, schon bekannte Bilder und Notizstände
  var ends = null, saved = null, sure = null, infoTimer = 0;
  var INFO = {
    frame: T("Zieh am PC einen Rahmen um das, was du merken willst"), note: T("Schreib am PC, Enter speichert"),
    error: T("Das hat nicht geklappt"), timer: T("Timer abgelaufen"),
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
    if (!img || !img.offsetWidth) return;            // Reiter verdeckt: keine Maße, Zoom behalten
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
    if (x.at) acts.appendChild(button(T("Karte"), function () { Hub.send({ t: "keep_map", id: x.id }); }));
    doneButtons(acts, "item", x);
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
  function drawList() {
    var list = $("list"), older = entries(true).length;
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
    tab = name;
  }
  function draw() {
    if (old && !entries(true).length) old = false;
    if (!current()) { var first = entries(old)[0]; pick = first ? first.key : null; page = 0; }
    $("game").textContent = state.name || "";
    $("keys").hidden = !state.keys;
    $("kept").hidden = tab !== "kept";
    $("macros").hidden = tab !== "macros";
    document.querySelectorAll("[data-tab]").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === tab); });
    $("backup").hidden = !state.save;
    drawList();
    drawBig();
    drawMacros();
  }
  function info(why) {
    var ring = why === "timer", fail = why === "error" || /^save_(?!run)/.test(why);
    clearTimeout(infoTimer);
    $("info").textContent = INFO[why] || "";
    $("info").classList.toggle("ring", ring);
    $("info").classList.toggle("fail", fail);
    var ms = ring ? 60000 : fail ? 8000 : /^(saved|edit)/.test(why) ? 5000 : 0;
    if (ms) infoTimer = setTimeout(function () { info(""); }, ms);
    place();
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
  $("timer").addEventListener("click", function () {
    var sheet = $("sheet"), card = el("div", "card");
    var add = function (text, min) {
      var b = el("button", "key", text);
      b.addEventListener("click", function () { Hub.send({ t: "keep_timer", min: min }); });
      card.appendChild(b);
    };
    [1, 5, 10, 15, 30, 60].forEach(function (m) { add(T("{0} min", m), m); });
    if (ends != null) add(T("Stopp"), 0);
    sheet.textContent = "";
    sheet.appendChild(card);
    sheet.hidden = false;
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
      show("kept");
      old = false;
      draw();
      Hub.send({ t: b.dataset.do });
    });
  });
  $("info").addEventListener("click", function () { info(""); });

  // Neues Bild oder neue bzw. geänderte Notiz seit dem letzten Stand: diesen Eintrag zeigen
  function take(m) {
    var same = m.game === state.game, marks = {}, fresh = null;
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
    if (!same) { pick = null; page = 0; old = false; }
    if (fresh) { pick = fresh.key; page = fresh.page; old = false; }
    known = marks;
    state = m;
    ends = m.left == null ? null : Date.now() + m.left * 1000;
    saved = !m.save || m.save.last == null ? null : Date.now() - m.save.last * 1000;
    clock();
    draw();
    var on = fresh && $("list").querySelector(".on");
    if (on) on.scrollIntoView({ block: "nearest" });
  }
  Hub.onStatus(function (ok) { if (ok) Hub.send({ t: "keep_sub" }); });
  Hub.on(function (m) {
    if (m.t === "hello" && m.keep === false) location.replace("/");   // im WLAN nur Tasten-Panels
    else if ((m.t === "game" || m.t === "hello") && m.game && m.game.id === "star-citizen") location.replace("/");
    else if (m.t === "game") Hub.send({ t: "keep_sub" });
    else if (m.t === "keep_info") info(m.why);
    else if (m.t === "keep") take(m);
  });
  draw();
})();
