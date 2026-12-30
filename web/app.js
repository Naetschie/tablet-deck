"use strict";
(function () {
  var layout = null, ws = null, connected = false, unmapped = {};
  var active = {};        // pointerId -> { el, id, hold, timer, fired }
  var pageId = null;
  var games = [], gameId = null, panelId = null;   // aktuelles Spiel/Panel (vom Hub: /api/games)

  var $ = function (s) { return document.querySelector(s); };
  var tabsEl = $("#tabs"), sectionsEl = $("#sections"), pageEl = $("#page"), connEl = $("#conn"), lastEl = $("#last");
  var gameEl = $("#game"), panelsEl = $("#panels");
  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function unstore(k) { try { localStorage.removeItem(k); } catch (e) {} }
  function stored(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }

  // ---------------- Verbindung ----------------
  function send(o) { if (ws && ws.readyState === 1) ws.send(JSON.stringify(o)); }

  function setConn(ok) {
    connected = ok;
    connEl.className = ok ? "" : "off";
    document.body.classList.toggle("offline", !ok);
  }

  // Andere Spiele beginnen mit Bildern und Notizen (web/merken/), ohne laufendes Spiel gilt das zuletzt gespielte. ?tasten=1: von dort zu den Tasten gewechselt
  var wantKeys = /[?&]tasten=1/.test(location.search), keepOk = false;   // keepOk: Spiel-Ansicht erlaubt (USB, im WLAN solange am PC nicht ausgeschaltet)
  function toKeep(g) {
    if (!keepOk || !g || g.id === "star-citizen" || wantKeys && g.panels.length) return false;
    location.replace("/merken/");
    return true;
  }

  // Fenster am PC (bridge/pcview.py): keine Tasten. Star Citizen zeigt Cockpit Live, alles andere die Spiel-Ansicht, ohne Spiel nur die Auswahl
  var onPc = false;
  function toPc(g) {
    if (g && g.id === "star-citizen") { location.replace("/sc/"); return; }
    if (toKeep(g)) return;
    gameEl.querySelector(".gn").textContent = T("Spiel wählen");
    gameEl.querySelector(".cv").textContent = "–";
    tabsEl.style.display = "none";
    pageEl.textContent = "";
    pageEl.appendChild(h("div", "nothing", T("Starte ein Spiel oder wähl oben eins aus. Tasten gibt es in diesem Fenster nicht.")));
  }

  function route(m) {
    if (onPc) { toPc(m.view || m.game || m.last); return; }
    var g = m.view || m.game || (m.t === "view" ? m.last : null);
    if (toKeep(g) || !g && !wantKeys && toKeep(m.last)) return;
    gameNote(m.view ? null : m.game, keepOk);
    loadGames(g && g.panels.length ? g.id : null);
  }

  var webVer = null;   // Stand der Web-Dateien beim ersten "hello"
  function connect() {
    ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ws");
    ws.onopen = function () {
      lastPong = Date.now(); setConn(true);
      if (gameId && panelId) send({ t: "panel", game: gameId, panel: panelId });   // vor allen Tasten
    };
    ws.onmessage = function (ev) {
      lastPong = Date.now();
      var m = JSON.parse(ev.data);
      if (Games.on(m)) return;
      if (m.t === "hello") {
        // Web-Dateien seit dem Laden geändert (Update, Hub neu gestartet): Seite neu laden
        if (m.web && webVer && m.web !== webVer) { location.reload(); return; }
        webVer = m.web || webVer;
        if (m.keep != null) keepOk = m.keep;
        if (m.pc) { onPc = true; wantKeys = false; }
        // (Neu-)Verbindung: Bridge evtl. mit geänderten Profilen neu gestartet; gewähltes und laufendes Spiel bevorzugen
        route(m);
      } else if (m.t === "view") {
        cancelAll();
        route(m);
      } else if (onPc) {
        if (m.t === "game" && m.game) toPc(m.game);
      } else if (m.t === "profiles") {
        loadGames(null);
      } else if (m.t === "game") {
        if (m.game) wantKeys = false;
        if (toKeep(m.game)) return;
        gameNote(m.game, keepOk);
        // Spiel gestartet: dessen Panel zeigen (Wahl von Hand gilt bis zum nächsten Spielwechsel)
        if (m.game && m.game.panels.length && m.game.id !== gameId) loadGames(m.game.id);
      } else if (m.t === "released") {
        cancelAll();   // Hub hat gehaltene Tasten freigegeben (Ansicht gewechselt); "up" ignoriert er
      }
    };
    ws.onclose = function () {
      setConn(false);
      cancelAll();
      setTimeout(connect, 1000);
    };
    ws.onerror = function () { try { ws.close(); } catch (e) {} };
  }
  // Watchdog: tote Verbindung erkennen (z. B. USB abgezogen)
  var lastPong = Date.now();
  setInterval(function () {
    if (!ws || ws.readyState !== 1) return;
    send({ t: "ping" });
    if (window === window.top && Date.now() - lastPong > 6000) { lastPong = Date.now(); ws.close(); }
  }, 2000);

  // ---------------- Tasten ----------------
  function btnById(id) {
    if (!layout) return null;
    for (var i = 0; i < layout.pages.length; i++) {
      var b = layout.pages[i].buttons;
      for (var j = 0; j < b.length; j++) if (b[j].id === id) return b[j];
    }
  }

  var fsTried = false;  // true nach Fehlschlag - sonst wäre danach jeder Tipp verschluckt
  var inLauncher = /TabletDeck\//.test(navigator.userAgent);  // Launcher-App ist schon Vollbild
  function needFullscreen() {
    return !inLauncher && window === window.top && !fsTried && !document.fullscreenElement && document.documentElement.requestFullscreen &&
      !window.matchMedia("(display-mode: fullscreen)").matches &&
      !window.matchMedia("(display-mode: standalone)").matches;
  }

  function onDown(ev) {
    // Erster Tipp schaltet nur auf Vollbild, damit sich das Layout nicht unter dem Finger verschiebt
    if (needFullscreen()) { ev.preventDefault(); fsPending = true; return; }
    var el = ev.target.closest("[data-id]");
    if (!el) return;
    var id = el.getAttribute("data-id"), b = btnById(id);
    if (!b || (!connected && !b.page)) return;   // Seiten-Links wirken nur lokal - auch ohne Verbindung
    ev.preventDefault();
    if (el.setPointerCapture) { try { el.setPointerCapture(ev.pointerId); } catch (e) {} }
    if (b.page) { showPage(b.page); return; }
    if (Games.locked) return;   // „nur ansehen“: Der Hub nimmt die Taste nicht an
    var st = active[ev.pointerId] = { el: el, id: id, fired: false, panel: gameId + "/" + panelId };
    if (b.slider) {   // Regler: Ziehen ändert die Stufe, jede überschrittene Stufe sendet einen Tipp
      st.slider = b.slider;
      st.startX = ev.clientX; st.moved = false;   // reiner Tipp ändert nichts
      return;
    }
    if (b.segment) {   // Auswahlleiste: der berührte Teil sendet seine eigene Taste
      var part = ev.target.closest("[data-seg]");
      if (!part || !el.contains(part)) { delete active[ev.pointerId]; return; }
      st.part = part; st.fired = true;
      part.classList.add("down");
      send({ t: "down", id: id, panel: st.panel, seg: parseInt(part.getAttribute("data-seg"), 10) });
      showLast({ label: (b.label ? b.label + ": " : "") + part.getAttribute("data-label") });
      return;
    }
    if (b.mode === "double") {   // gesichert: erst der zweite Tipp innerhalb DOUBLE_MS löst aus (entscheidet das Tablet)
      var now = Date.now(), first = dbl[id];
      if (!first || now - first.t > DOUBLE_MS) {
        clearDouble(id);
        el.classList.add("armed");
        dbl[id] = { t: now, el: el, timer: setTimeout(function () { clearDouble(id); }, DOUBLE_MS) };
        return;   // fired bleibt false: kein "up", nichts geht an den PC
      }
      clearDouble(id);
    }
    el.classList.add("down");
    if (b.mode === "hold-confirm") {
      el.classList.remove("down");
      el.classList.add("arming");
      st.timer = setTimeout(function () {
        st.fired = true;
        el.classList.remove("arming");
        el.classList.add("down");
        send({ t: "down", id: id, panel: st.panel });
        showLast(b);
      }, layout.holdMs || 1000);
    } else {
      st.fired = true;
      if (b.states) {
        var ni = (statePos(id, b.states.length) + 1) % b.states.length;
        store("state:" + id, String(ni));
        showState(el, ni);
        send({ t: "down", id: id, panel: st.panel, state: ni });
      } else send({ t: "down", id: id, panel: st.panel });
      showLast(b);
      if (b.mode === "toggle") setToggle(el, id, !el.classList.contains("on"));
    }
  }

  // Doppeltipp-Sicherung (mode double): merkt den ersten Tipp je Taste kurz
  var DOUBLE_MS = 400;
  var dbl = {};   // id -> { t, el, timer }
  function clearDouble(id) {
    var d = dbl[id];
    if (!d) return;
    clearTimeout(d.timer);
    d.el.classList.remove("armed");
    delete dbl[id];
  }

  // Mehrfach-Schalter: Tipp schaltet reihum; der neue Zustand geht mit (state: Index)
  function statePos(id, n) {
    var v = parseInt(stored("state:" + id), 10);
    return v >= 0 && v < n ? v : 0;
  }
  function showState(el, i) {
    Array.prototype.forEach.call(el.querySelectorAll(".st"), function (x, j) { x.classList.toggle("on", j === i); });
  }

  // Regler: Position (Stufe 0..steps) lokal merken, Anzeige als Füllung + Wert
  var SLIDER_STEP_MS = 115;
  var sliderMem = {}, sliderTarget = {}, sliderRaf = 0;   // Merker falls localStorage fehlt; Ziel-Stufe je Regler
  function sliderPos(id, steps) {
    var v = parseInt(stored("slider:" + id), 10);
    if (!(v >= 0)) v = sliderMem[id] >= 0 ? sliderMem[id] : 0;
    return Math.min(v, steps);   // weniger Stufen als gespeichert: begrenzen statt zurücksetzen
  }
  function showSlider(el, pos, steps) {
    var f = el.querySelector(".fill"), v = el.querySelector(".val");
    if (f) f.style.width = (pos / steps * 100) + "%";
    if (v) v.textContent = pos + " / " + steps;
  }
  function moveSlider(st, x) {
    if (!connected) return;
    if (!st.moved) {
      if (Math.abs(x - st.startX) < 8) return;
      st.moved = true;
    }
    var r = st.el.getBoundingClientRect(), steps = st.slider.steps;
    var frac = r.width > 0 ? (x - r.left) / r.width : 0;
    var target = Math.max(0, Math.min(steps, Math.round(frac * steps)));
    if (sliderTarget[st.id]) sliderTarget[st.id].target = target;   // Zeitmerker der Drosselung behalten
    else sliderTarget[st.id] = { st: st, target: target };
    if (!sliderRaf) sliderRaf = requestAnimationFrame(sliderFrame);
  }
  // höchstens eine Stufe pro Frame und Regler; Zwischenstufen werden nacheinander abgearbeitet
  function sliderFrame() {
    sliderRaf = 0;
    var again = false;
    for (var id in sliderTarget) {
      var t = sliderTarget[id], st = t.st, steps = st.slider.steps;
      if (!connected) { delete sliderTarget[id]; continue; }
      var cur = sliderPos(id, steps);
      if (cur === t.target) { delete sliderTarget[id]; continue; }
      // nicht schneller als der Hub die Impulse ausgibt (80 ms + 30 ms Pause), sonst verwirft er sie
      var now = Date.now();
      if (t.last && now - t.last < SLIDER_STEP_MS) { again = true; continue; }
      t.last = now;
      var dir = t.target > cur ? "up" : "down";
      cur += dir === "up" ? 1 : -1;
      send({ t: "down", id: id, panel: st.panel, dir: dir });
      send({ t: "up", id: id, panel: st.panel, dir: dir });
      sliderMem[id] = cur;
      store("slider:" + id, String(cur));
      showSlider(st.el, cur, steps);
      if (cur === t.target) delete sliderTarget[id]; else again = true;
    }
    if (again) sliderRaf = requestAnimationFrame(sliderFrame);
  }
  document.addEventListener("pointermove", function (ev) {
    var st = active[ev.pointerId];
    if (st && st.slider) moveSlider(st, ev.clientX);
  });

  // Schalter: merkt sich den (vermuteten) Zustand im Spiel - Star Citizen meldet nichts zurück
  function setToggle(el, id, on) {
    el.classList.toggle("on", on);
    try { localStorage.setItem("toggle:" + id, on ? "1" : ""); } catch (e) {}
  }

  function onUp(ev) {
    var st = active[ev.pointerId];
    if (!st) return;
    delete active[ev.pointerId];
    clearTimeout(st.timer);
    var tgt = st.part || st.el;   // Auswahlleiste: nur der berührte Teil leuchtet
    tgt.classList.remove("down", "arming");
    if (st.fired) send(st.part ? { t: "up", id: st.id, panel: st.panel, seg: parseInt(st.part.getAttribute("data-seg"), 10) }
                               : { t: "up", id: st.id, panel: st.panel });
    // gleiche Taste noch von anderem Finger gehalten? Dann Markierung wieder setzen
    for (var k in active) if ((active[k].part || active[k].el) === tgt && active[k].fired) tgt.classList.add("down");
  }

  function cancelAll() {
    for (var k in active) onUp({ pointerId: k });
    for (var d in dbl) clearDouble(d);   // halbe Doppeltipps verfallen mit Seiten-/Panelwechsel
    sliderTarget = {};   // ausstehende Regler-Stufen nicht nach Seiten-/Panelwechsel weiter senden
  }

  function showLast(b) {
    var d = new Date();
    lastEl.textContent = b.label + "  " + ("0" + d.getHours()).slice(-2) + ":" +
      ("0" + d.getMinutes()).slice(-2) + ":" + ("0" + d.getSeconds()).slice(-2);
  }

  document.addEventListener("pointerdown", onDown);
  document.addEventListener("pointerup", onUp);
  document.addEventListener("pointercancel", onUp);
  document.addEventListener("contextmenu", function (e) { e.preventDefault(); });
  document.addEventListener("visibilitychange", function () { if (document.hidden) cancelAll(); });
  window.addEventListener("blur", cancelAll);

  // ---------------- Rendering ----------------
  function h(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  // Symbole (eigener Strich-Stil, 24er-Raster wie icons.svg); Pfeile zeigen nach oben und werden gedreht
  var ICON_PATHS = {
    chev: ["M6 15l6-6 6 6"],
    chev2: ["M6 12l6-6 6 6", "M6 19l6-6 6 6"],
    lock: ["M5 11h14v10H5z", "M8 11V8a4 4 0 0 1 8 0v3"]
  };
  var ARROW_ROT = { up: 0, up2: 0, right: 90, down: 180, down2: 180, left: 270 };
  function icon(name, cls, rot) {
    var s = svg("svg", { viewBox: "0 0 24 24", "class": "ic " + (cls || ""), "aria-hidden": "true" });
    ICON_PATHS[name].forEach(function (d) { s.appendChild(svg("path", { d: d })); });
    if (rot) s.style.transform = "rotate(" + rot + "deg)";
    return s;
  }

  function makeBtn(b, extra) {
    if (b.slider) return makeSlider(b, extra);
    if (b.segment) return makeSegment(b, extra);
    var guarded = b.style === "danger" && (b.mode === "hold-confirm" || b.mode === "double");
    var e = h("div", "key btn " + (b.style || "") + " " + (extra || "") + (b.wide ? " wide" : "") +
      (b.look ? " look-" + b.look : "") + (guarded ? " guarded" : ""));
    e.setAttribute("data-id", b.id);
    if (b.look === "arrow") {
      e.appendChild(icon(b.dir === "up2" || b.dir === "down2" ? "chev2" : "chev", "arrow", ARROW_ROT[b.dir] || 0));
    }
    if (b.label || b.look !== "arrow") e.appendChild(h("span", "lbl", b.label));
    if (b.states) {
      var row = h("span", "sub states");
      b.states.forEach(function (s) { row.appendChild(h("span", "st", s.label)); });
      e.appendChild(row);
      showState(e, statePos(b.id, b.states.length));
    } else if (b.key) e.appendChild(h("span", "sub kc", keyText(b.key)));
    else if (b.page) e.appendChild(h("span", "sub", T("→ Seite")));
    if (b.mode === "hold-confirm") {
      e.appendChild(h("span", "hint", T("HALTEN")));
      e.appendChild(h("span", "bar"));
    }
    if (b.mode === "double") {
      e.appendChild(h("span", "hint", T("2× TIPPEN")));
      e.appendChild(h("span", "again", T("Nochmal tippen")));
    }
    if (guarded) e.appendChild(icon("lock", "lockic"));
    if (b.mode === "toggle") {
      e.appendChild(h("span", "lamp"));
      var on = false;
      try { on = localStorage.getItem("toggle:" + b.id) === "1"; } catch (err) {}
      e.classList.toggle("on", on);
    }
    return e;
  }

  // Auswahlleiste: Teile nebeneinander, jeder sendet seine Taste (kein Zustand)
  function makeSegment(b, extra) {
    var e = h("div", "seg " + (b.style || "") + " " + (extra || "") + (b.wide ? " wide" : ""));
    e.setAttribute("data-id", b.id);
    if (b.label) e.appendChild(h("span", "seglbl", b.label));
    var row = h("div", "segrow");
    b.segment.forEach(function (s, i) {
      var part = h("div", "segp");
      part.setAttribute("data-seg", String(i));
      part.setAttribute("data-label", s.label);
      part.appendChild(h("span", "lbl", s.label));
      part.appendChild(h("span", "sub kc", keyText(s.key)));
      row.appendChild(part);
    });
    e.appendChild(row);
    return e;
  }

  function makeSlider(b, extra) {
    var e = h("div", "slider btn-slider " + (b.style || "") + " " + (extra || "") + (b.wide ? " wide" : ""));
    e.setAttribute("data-id", b.id);
    e.appendChild(h("span", "fill"));
    e.appendChild(h("span", "lbl", b.label));
    e.appendChild(h("span", "val"));
    showSlider(e, sliderPos(b.id, b.slider.steps), b.slider.steps);
    return e;
  }

  // Tastenkürzel lesbar: "LALT+NUMPAD8" -> "Alt+Num8"
  var KEYNAMES = { LALT: "Alt", RALT: "AltGr", ALT: "Alt", LCTRL: T("Strg"), RCTRL: T("Strg R"), CTRL: T("Strg"),
    LSHIFT: "Shift", RSHIFT: "Shift R", SHIFT: "Shift", ENTER: "Enter", ESCAPE: "Esc", SPACE: T("Leer"),
    BACKSPACE: T("Rück"), TAB: "Tab", INSERT: T("Einfg"), DELETE: T("Entf"), HOME: T("Pos1"), END: T("Ende"),
    ESC: "Esc", PGUP: T("Bild↑"), PGDN: T("Bild↓"), UP: "↑", DOWN: "↓", LEFT: "←", RIGHT: "→",
    ADD: "Plus", SUBTRACT: "−", MULTIPLY: "×", DIVIDE: "÷", DECIMAL: "," };
  function keyText(k) {
    return String(k).toUpperCase().split("+").map(function (p) {
      p = p.trim();
      if (KEYNAMES[p]) return KEYNAMES[p];
      if (/^(NUMPAD|NP_|KP_)/.test(p)) {
        var r = p.replace(/^(NUMPAD|NP_|KP_)/, "");
        return "Num" + (KEYNAMES[r] || (r.length > 1 ? r.charAt(0) + r.slice(1).toLowerCase() : r));
      }
      return p.length > 1 ? p.charAt(0) + p.slice(1).toLowerCase() : p;
    }).join("+");
  }

  var SVGNS = "http://www.w3.org/2000/svg";
  function svg(tag, attrs) {
    var e = document.createElementNS(SVGNS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }

  function renderShield(p) {
    var root = h("div", "shield");
    var byZone = {};
    p.buttons.forEach(function (b) { byZone[b.zone] = b; });
    root.appendChild(shipSvg(byZone, false));

    var side = h("div", "side");
    ["top", "reset", "bottom"].forEach(function (z) {
      if (byZone[z]) side.appendChild(makeBtn(byZone[z], z === "reset" ? "reset" : ""));
    });
    root.appendChild(side);
    return root;
  }

  // Schiff von oben mit vier Schildzonen; resetOnShip: Zone reset ist das Schiff selbst (shield-Element).
  // aspect (Höhe/Breite des Elements): Zonen füllen die Fläche, das Schiff wächst mit (sonst 600x400 fest).
  function shipSvg(byZone, resetOnShip, aspect) {
    var W = 600, H = aspect ? Math.max(300, Math.min(1200, Math.round(W * aspect))) : 400, cy = H / 2;
    var s = svg("svg", { viewBox: "0 0 " + W + " " + H, preserveAspectRatio: "xMidYMid meet" });
    var zones = {
      front: { pts: "0,0 600,0 300," + cy, lx: 300, ly: 45 },
      back:  { pts: "0," + H + " 600," + H + " 300," + cy, lx: 300, ly: H - 40 },
      left:  { pts: "0,0 0," + H + " 300," + cy, lx: 70, ly: cy },
      right: { pts: "600,0 600," + H + " 300," + cy, lx: 530, ly: cy }
    };
    if (resetOnShip) {   // größeres Schiff: Beschriftungen weiter nach außen
      zones.front.ly = 34; zones.back.ly = H - 32; zones.left.lx = 64; zones.right.lx = 536;
    }
    Object.keys(zones).forEach(function (z) {
      var b = byZone[z]; if (!b) return;
      var poly = svg("polygon", { points: zones[z].pts, "class": "zone", "data-id": b.id });
      s.appendChild(poly);
      var t = svg("text", { x: zones[z].lx, y: zones[z].ly, "class": "zlabel" });
      t.textContent = b.label;
      s.appendChild(t);
    });
    // Schiff von oben (Spitze nach vorn)
    var ship = svg("path", { "class": "ship", d:
      "M300,85 L318,140 L322,175 L395,215 L398,240 L325,232 L320,262 L345,290 L345,302 " +
      "L300,296 L255,302 L255,290 L280,262 L275,232 L202,240 L205,215 L278,175 L282,140 Z" });
    s.appendChild(ship);
    if (resetOnShip) {   // im Element: Schiff größer, Beschriftungen kräftiger (Fläche ist viel kleiner)
      s.classList.add("compact");
      // höhere Fläche: Schiff mitwachsen lassen, aber Platz für „Links“/„Rechts“ lassen
      var k = 1.3 * Math.min(1.35, Math.max(1, H / 400));
      ship.setAttribute("transform", "translate(300 " + cy + ") scale(" + k + ") translate(-300 -193)");
    }
    if (resetOnShip && byZone.reset) {
      ship.setAttribute("class", "ship hit");
      ship.setAttribute("data-id", byZone.reset.id);
      var rl = svg("text", { x: 300, y: cy + 24, "class": "zlabel slabel" });
      rl.textContent = byZone.reset.label;
      s.appendChild(rl);
    }
    return s;
  }

  function renderGrid(p) {
    var root = h("div");
    var groups = [], map = {};
    p.buttons.forEach(function (b) {
      var g = b.group || "";
      if (!map[g]) { map[g] = []; groups.push(g); }
      map[g].push(b);
    });
    groups.forEach(function (g) {
      var sec = h("section", "group");
      if (g) sec.appendChild(h("h2", null, g));
      var grid = h("div", "grid");
      map[g].forEach(function (b) {
        var e = makeBtn(b);
        if (b.slider || b.segment) e.classList.add("wide");
        grid.appendChild(e);
      });
      sec.appendChild(grid);
      root.appendChild(sec);
    });
    return root;
  }

  // Freie Seite: Raster cols x rows, jede Taste über x, y, w, h (füllt die ganze Fläche)
  function renderFree(p) {
    var cols = p.cols || 12, rows = p.rows || 8;
    var root = h("div", "free" + (cols > 12 || rows > 8 ? " dense" : ""));   // feines Raster: engere Abstände
    root.style.gridTemplateColumns = "repeat(" + cols + ", minmax(0, 1fr))";
    root.style.gridTemplateRows = "repeat(" + rows + ", minmax(0, 1fr))";
    function place(e, b) {
      e.style.gridColumn = (b.x + 1) + " / span " + b.w;
      e.style.gridRow = (b.y + 1) + " / span " + b.h;
      root.appendChild(e);
    }
    // Bereich (frame) einer Taste: liegt sie ganz darin, bekommt sie dessen id und ihre Größe
    // (fitKeys: gleich große Tasten eines Bereichs bekommen dieselbe Schrift)
    var frames = p.buttons.filter(function (b) { return b.kind === "frame"; });
    function frameOf(b) {
      for (var i = 0; i < frames.length; i++) {
        var f = frames[i];
        if (b.x >= f.x && b.y >= f.y && b.x + b.w <= f.x + f.w && b.y + b.h <= f.y + f.h) return f.id || "f" + i;
      }
      return null;
    }
    // Bereiche und Beschriftungen zuerst: sie liegen hinter den Tasten
    p.buttons.forEach(function (b) {
      if (b.kind === "frame") {
        var f = h("div", "frame");
        if (b.label) f.appendChild(h("span", "ftitle", b.label));
        place(f, b);
      }
    });
    p.buttons.forEach(function (b) {
      if (b.kind === "shield") {
        var byZone = {};
        p.buttons.forEach(function (z) { if (z.zone && !z.kind) byZone[z.zone] = z; });
        var sh = h("div", "fshield");
        sh.appendChild(shipSvg(byZone, true));
        place(sh, b);
        fitShield(sh, byZone);
      }
    });
    p.buttons.forEach(function (b) {
      if (b.kind === "text") {
        var t = h("div", "ftext s-" + (b.size || "m") + " a-" + (b.align || "left"));
        t.appendChild(h("span", null, b.label));
        place(t, b);
      }
    });
    p.buttons.forEach(function (b) {
      if (b.kind || b.zone) return;
      var e = makeBtn(b), fr = frameOf(b);
      if (fr) e.setAttribute("data-frame", fr + ":" + b.w + "x" + b.h + ":" + (b.look || ""));
      place(e, b);
    });
    return root;
  }

  // Dichte Raster: passt der Inhalt nicht in die Taste, stufenweise kompakter (fit1 enger, fit2 ohne
  // Tastenname, fit3 kleinere Schrift, fit4 Trennung mitten im Wort) - sonst wäre Text abgeschnitten
  var FIT_SKIP = ["hint", "bar", "lockic", "again", "lamp"];   // liegen absolut, zählen nicht
  function overflows(e) {
    var r = e.getBoundingClientRect(), top = Infinity, bottom = -Infinity, wide = false;
    Array.prototype.forEach.call(e.children, function (c) {
      if (c.offsetParent === null || FIT_SKIP.some(function (k) { return c.classList.contains(k); })) return;
      var q = c.getBoundingClientRect();
      top = Math.min(top, q.top); bottom = Math.max(bottom, q.bottom);
      if (c.scrollWidth > c.clientWidth || q.left < r.left - 1 || q.right > r.right + 1) wide = true;
    });
    return wide || top < r.top + 1 || bottom > r.bottom - 1 || e.scrollWidth > e.clientWidth + 1;
  }
  function fitKeys() {
    // Stufe für Stufe: erst alle messen, dann allen Überläufern die nächste Klasse geben (wenige Reflows)
    var todo = Array.prototype.slice.call(pageEl.querySelectorAll(".free .key, .free .segp"));
    todo.forEach(function (e) { e.classList.remove("fit1", "fit2", "fit3", "fit4"); });
    for (var i = 1; i <= 4 && todo.length; i++) {
      todo = todo.filter(overflows);
      todo.forEach(function (e) { e.classList.add("fit" + i); });
    }
    // Gleich große Tasten eines Rahmens, eine Schriftgröße: braucht eine die kleinere Schrift (fit3), bekommen
    // sie alle. Sonst steht z. B. „Entkoppeln“ verkleinert direkt neben „Quantum“. Andere Größe oder anderer
    // Look (z. B. großer Hauptknopf) behält die eigene Schrift.
    var small = {};
    var each = function (list, fn) { Array.prototype.forEach.call(list, fn); };
    each(pageEl.querySelectorAll(".free .fit3"), function (e) {
      var k = e.closest("[data-frame]");
      if (k) small[k.getAttribute("data-frame")] = true;
    });
    each(pageEl.querySelectorAll("[data-frame]"), function (k) {
      if (!small[k.getAttribute("data-frame")]) return;
      if (k.classList.contains("key")) k.classList.add("fit3");
      each(k.querySelectorAll(".segp"), function (s) { s.classList.add("fit3"); });
    });
  }
  var fitTimer = 0;
  window.addEventListener("resize", function () { clearTimeout(fitTimer); fitTimer = setTimeout(fitKeys, 100); });

  function showPage(id) {
    cancelAll();
    var p = layout.pages.filter(function (x) { return x.id === id; })[0] || layout.pages[0];
    pageId = p.id;
    store("page:" + gameId + "/" + panelId, p.id);
    var sec = p.section || "";
    lastInSection[sec] = p.id;
    var sectioned = hasSections(), visible = 0;
    Array.prototype.forEach.call(tabsEl.children, function (t) {
      var tp = pageById(t.getAttribute("data-page"));
      var show = !sectioned || (tp && (tp.section || "") === sec);
      t.style.display = show ? "" : "none";
      if (show) visible++;
      t.classList.toggle("on", t.getAttribute("data-page") === p.id);
    });
    tabsEl.style.display = sectioned && visible < 2 ? "none" : "";   // eine Seite im Abschnitt: keine zweite Reihe
    Array.prototype.forEach.call(sectionsEl.children, function (t) {
      t.classList.toggle("on", t.getAttribute("data-sec") === sec);
    });
    pageEl.innerHTML = "";
    pageEl.classList.toggle("fill", p.type === "free" || p.type === "shield");
    pageEl.appendChild(p.type === "shield" ? renderShield(p) : p.type === "free" ? renderFree(p) : renderGrid(p));
    if (p.type === "free") {
      fitKeys();
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(fitKeys);   // Schrift nachgeladen
    }
    markUnmapped();
  }

  // Schildfeld an die echte Fläche anpassen (hochkant viel höher als 600x400); neu bei Größenänderung
  function fitShield(sh, byZone) {
    var last = 0;
    function fit() {
      var r = sh.getBoundingClientRect();
      if (!r.width || !r.height) return;
      var a = Math.round(r.height / r.width * 20) / 20;   // in Schritten, kein Neuzeichnen bei jedem Pixel
      if (a === last) return;
      last = a;
      sh.replaceChild(shipSvg(byZone, true, a), sh.firstChild);
      markUnmapped();
    }
    requestAnimationFrame(fit);
    if (window.ResizeObserver) new ResizeObserver(fit).observe(sh);
  }

  function markUnmapped() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-id]"), function (e) {
      e.classList.toggle("nomap", !!unmapped[e.getAttribute("data-id")]);
    });
  }

  // Seitengruppen: Seiten mit section bilden die obere Reihe; Seiten ohne section stehen unter "Weitere"
  var lastInSection = {};   // Abschnitt -> zuletzt gezeigte Seite
  function pageById(id) { return layout.pages.filter(function (x) { return x.id === id; })[0]; }
  function hasSections() { return layout.pages.some(function (x) { return x.section; }); }

  function renderTabs() {
    tabsEl.innerHTML = "";
    sectionsEl.innerHTML = "";
    lastInSection = {};
    if (hasSections()) {
      var seen = {};
      layout.pages.forEach(function (p) {
        var sec = p.section || "";
        if (seen[sec]) return;
        seen[sec] = true;
        var t = h("button", null, sec || T("Weitere"));
        t.setAttribute("data-sec", sec);
        t.addEventListener("click", function () {
          var target = pageById(lastInSection[sec]) ||
            layout.pages.filter(function (x) { return (x.section || "") === sec; })[0];
          if (target) showPage(target.id);
        });
        sectionsEl.appendChild(t);
      });
    }
    sectionsEl.style.display = sectionsEl.children.length ? "" : "none";
    layout.pages.forEach(function (p) {
      var t = h("button", null, p.title);
      t.setAttribute("data-page", p.id);
      t.addEventListener("click", function () { showPage(p.id); });
      tabsEl.appendChild(t);
    });
  }

  // ---------------- Spiele und Panels ----------------
  function gameById(id) { return games.filter(function (g) { return g.id === id; })[0]; }
  function initials(name) {
    var w = name.replace(/[^A-Za-z0-9 ]/g, " ").split(/\s+/).filter(Boolean);
    return ((w[0] || "?").charAt(0) + (w[1] || "").charAt(0)).toUpperCase();
  }

  // prefer: Spiel, das gezeigt werden soll (z. B. gerade gestartet); sonst das bisherige/gespeicherte
  function loadGames(prefer) {
    fetch("/api/games", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
      games = d.games.filter(function (g) { return g.panels.length; });
      var g = gameById(prefer) || gameById(gameId) || gameById(stored("game")) ||
        gameById((d.default || "").split("/")[0]) || games[0];
      if (!g) return;
      devPanels = d.device || {};
      var keep = g.id === gameId ? panelId : panelFor(g.id);
      var p = g.panels.filter(function (x) { return x.id === keep; })[0] || g.panels[0];
      selectPanel(g.id, p.id);
    }).catch(function () { setTimeout(function () { loadGames(prefer); }, 2000); });
  }

  // Panel eines Spiels: von Hand an diesem Gerät gewählt, sonst Start-Panel des Geräts (devices.json),
  // sonst das zuletzt gezeigte
  var devPanels = {};
  // Nur Panels, die es (noch) gibt: ein gelöschtes fällt auf den nächsten Kandidaten zurück
  function panelFor(g) {
    var gg = gameById(g), ids = gg ? gg.panels.map(function (x) { return x.id; }) : [];
    var c = [stored("pick:" + g), devPanels[g], stored("panel:" + g)];
    for (var i = 0; i < c.length; i++) if (c[i] && ids.indexOf(c[i]) >= 0) return c[i];
    return null;
  }

  function selectPanel(g, p) {
    gameId = g; panelId = p;
    store("game", g); store("panel:" + g, p);
    send({ t: "panel", game: g, panel: p });
    renderHead();
    loadLayout();
  }

  // Coverbild statt Initialen; bei Ladefehler zurück auf Initialen
  function setCover(el, g) {
    el.textContent = g ? initials(g.name) : "–";
    if (!g || !g.cover) return;
    var img = document.createElement("img");
    img.alt = "";
    img.style.cssText = "width:100%;height:100%;object-fit:cover;border-radius:inherit;display:block";
    img.addEventListener("error", function () { el.textContent = initials(g.name); });
    img.src = "/games/" + g.id + "/cover";
    el.textContent = "";
    el.appendChild(img);
  }

  function renderHead() {
    var g = gameById(gameId);
    setCover(gameEl.querySelector(".cv"), g);
    gameEl.querySelector(".gn").textContent = g ? g.name : "";
    panelsEl.innerHTML = "";
    var pics = wantKeys && keepOk && gameId !== "star-citizen";   // zurück zu Bildern und Notizen
    if (pics) {
      var back = h("button", "chip", T("Gemerkt"));
      back.addEventListener("click", function () { cancelAll(); location.replace("/merken/"); });
      panelsEl.appendChild(back);
    }
    (g ? g.panels : []).forEach(function (p) {
      var c = h("button", "chip" + (p.id === panelId ? " on" : ""), p.title);
      c.addEventListener("click", function () {
        if (p.id === panelId) return;
        cancelAll();
        // Start-Panel des Geräts gewählt: Wahl von Hand vergessen (späteres Start-Panel greift wieder)
        if (devPanels[gameId] === p.id) unstore("pick:" + gameId); else store("pick:" + gameId, p.id);
        selectPanel(gameId, p.id);
      });
      panelsEl.appendChild(c);
    });
    panelsEl.style.display = pics || g && g.panels.length > 1 ? "" : "none";
  }

  // Spielwahl von Hand (games.js); dieselbe Seite bleibt nur bei Spielen mit Tasten-Panels
  Games.start({ send: send, keys: true, view: function () { wantKeys = false; } });
  gameEl.addEventListener("click", Games.open);

  function loadLayout() {
    var key = gameId + "/" + panelId;
    fetch("/profiles/" + key + ".json", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    }).then(function (l) {
      if (key !== gameId + "/" + panelId) return;   // inzwischen anderes Panel gewählt
      if (l.view === "sc-live") { location.replace("/sc/" + (wantKeys ? "?tasten=1" : "")); return; }   // eigene Ansicht mit Telemetrie (web/sc/)
      layout = l;
      unmapped = {};
      (l.unmapped || []).forEach(function (id) { unmapped[id] = 1; });
      document.documentElement.style.setProperty("--hold", (l.holdMs || 1000) + "ms");
      renderTabs();
      showPage(stored("page:" + key));
    }).catch(function () { setTimeout(function () { loadGames(null); }, 2000); });
  }

  // ---------------- Bildschirm an / Vollbild ----------------
  var wakeLock = null;
  function keepAwake() {
    if (navigator.wakeLock && !wakeLock) {
      navigator.wakeLock.request("screen").then(function (l) {
        wakeLock = l; l.addEventListener("release", function () { wakeLock = null; });
      }).catch(function () {});
    }
  }
  document.addEventListener("visibilitychange", function () { if (!document.hidden) keepAwake(); });
  var fsPending = false;
  document.addEventListener("pointerup", function () {
    keepAwake();
    if (fsPending) {   // Touch: Vollbild darf erst beim Loslassen angefordert werden
      fsPending = false;
      document.documentElement.requestFullscreen().catch(function () { fsTried = true; });
    }
  });

  // Tastenkürzel unter den Tasten nur auf Wunsch (Adresse mit ?keys=1, bleibt gespeichert; ?keys=0 aus).
  // Das Panel drückt die Taste selbst, beim Spielen ist das Kürzel nur Rauschen; der Editor zeigt es immer.
  var keysParam = /[?&]keys=([01])/.exec(location.search);
  if (keysParam) store("showKeys", keysParam[1]);
  document.body.classList.toggle("no-keys", stored("showKeys") !== "1");

  setConn(false);
  connect();   // "hello" vom Hub lädt Spiele und Panel
})();
