"use strict";
// Gemerkt: Bilder und Notizen zum laufenden Spiel (bridge/keep.py). Der Rahmen und der Text entstehen am PC.
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var state = { items: [], notes: [] }, tab = "pics", old = false;
  var pick = null, page = 0, newest = null;   // gezeigter Eintrag, Seite, jüngstes bekanntes Bild
  var ends = null, sure = null, infoTimer = 0;
  var INFO = {
    frame: T("Zieh am PC einen Rahmen um das, was du merken willst"), note: T("Schreib am PC, Enter speichert"),
    error: T("Das hat nicht geklappt"), timer: T("Timer abgelaufen")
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
  function shown(list) { return list.filter(function (x) { return !!x.done === old; }); }
  function current() { return shown(state.items).filter(function (i) { return i.id === pick; })[0]; }

  // ---------------- Bild: zwei Finger zoomen, ein Finger schiebt, Doppeltipp, Wischen blättert
  var img = null, z = { s: 1, x: 0, y: 0 }, fingers = {}, from = null, tapAt = 0;
  function place() {
    if (!img) return;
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
    var i = current();
    if (!i || page + by < 0 || page + by >= i.files.length) return;
    page += by;
    drawBig();
  }

  // ---------------- Anzeige
  function drawBig() {
    var i = current(), big = $("big"), acts = $("acts");
    acts.textContent = "";
    if (!i) {
      big.textContent = "";
      img = null;
      fingers = {};
      big.appendChild(el("div", "empty", old ? T("Das Archiv ist leer")
        : T("Öffne im Spiel ein Buch oder ein Rätsel und tippe auf Merken")));
      return;
    }
    page = Math.min(page, i.files.length - 1);
    var url = src(i.files[page]);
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
    var nav = el("div", "page");
    if (i.files.length > 1) {
      nav.appendChild(button("‹", function () { turn(-1); }));
      nav.appendChild(el("span", "", (page + 1) + " / " + i.files.length));
      nav.appendChild(button("›", function () { turn(1); }));
    }
    acts.appendChild(nav);
    if (!old) acts.appendChild(button(T("+ Seite"), function () { Hub.send({ t: "keep_shot", id: i.id }); }));
    if (i.at) acts.appendChild(button(T("Karte"), function () { Hub.send({ t: "keep_map", id: i.id }); }));
    doneButtons(acts, "item", i);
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
    var list = $("list");
    list.textContent = "";
    shown(state.items).forEach(function (i) {
      var b = el("button", "thumb" + (i.id === pick ? " on" : "")), t = el("img");
      t.loading = "lazy";
      t.alt = "";
      t.src = src(i.files[0]);
      b.appendChild(t);
      if (i.files.length > 1) b.appendChild(el("span", "", String(i.files.length)));
      b.addEventListener("click", function () { if (pick !== i.id) { pick = i.id; page = 0; draw(); } });
      list.appendChild(b);
    });
    list.hidden = !list.children.length;
  }
  function drawNotes() {
    var box = $("notes"), notes = shown(state.notes);
    box.textContent = "";
    notes.forEach(function (n) {
      var c = el("div", "card note");
      c.appendChild(el("p", "", n.text));
      if (!old) c.addEventListener("click", function () { Hub.send({ t: "keep_note", id: n.id }); });
      doneButtons(c, "note", n);
      box.appendChild(c);
    });
    if (!notes.length) box.appendChild(el("div", "empty", old ? T("Das Archiv ist leer")
      : T("Tippe auf Notiz und schreib am PC. Zum Ändern tippst du die Notiz an.")));
  }
  function draw() {
    if (!current()) { var first = shown(state.items)[0]; pick = first ? first.id : null; page = 0; }
    $("game").textContent = state.name || "";
    $("keys").hidden = !state.keys;
    $("old").classList.toggle("on", old);
    $("pics").hidden = tab !== "pics";
    $("notes").hidden = tab !== "notes";
    document.querySelectorAll("[data-tab]").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === tab); });
    drawList();
    drawBig();
    drawNotes();
  }
  function info(why) {
    var ring = why === "timer";
    clearTimeout(infoTimer);
    $("info").textContent = INFO[why] || "";
    $("info").classList.toggle("ring", ring);
    if (why && (ring || why === "error")) infoTimer = setTimeout(function () { info(""); }, ring ? 60000 : 5000);
    place();
  }

  // ---------------- Timer
  function clock() {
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
    b.addEventListener("click", function () { tab = b.dataset.tab; draw(); });
  });
  $("old").addEventListener("click", function () { old = !old; draw(); });
  $("keys").addEventListener("click", function () { 
    try { localStorage.setItem("game", state.game); } catch (e) {}   // auch ohne laufendes Spiel dessen Tasten
    location.replace("/?tasten=1");
  });
  document.querySelectorAll("[data-do]").forEach(function (b) {
    b.addEventListener("click", function () {
      tab = b.dataset.do === "keep_note" ? "notes" : "pics";
      old = false;
      draw();
      Hub.send({ t: b.dataset.do });
    });
  });
  $("info").addEventListener("click", function () { info(""); });

  Hub.onStatus(function (ok) { if (ok) Hub.send({ t: "keep_sub" }); });
  Hub.on(function (m) {
    if (m.t === "hello" && m.keep === false) location.replace("/");   // im WLAN nur Tasten-Panels
    else if ((m.t === "game" || m.t === "hello") && m.game && m.game.id === "star-citizen") location.replace("/");
    else if (m.t === "game") Hub.send({ t: "keep_sub" });
    else if (m.t === "keep_info") info(m.why);
    else if (m.t === "keep") {
      var all = [];
      m.items.forEach(function (i) { i.files.forEach(function (f, n) { all.push({ f: f, id: i.id, n: n }); }); });
      all.sort(function (a, b) { return a.f < b.f ? 1 : -1; });
      var top = all[0];
      if (m.game === state.game && top && (!newest || top.f > newest)) { pick = top.id; page = top.n; }   // neues Bild zeigen
      if (m.game !== state.game) { pick = null; page = 0; }
      newest = top ? top.f : null;
      state = m;
      ends = m.left == null ? null : Date.now() + m.left * 1000;
      clock();
      draw();
    }
  });
  draw();
})();
