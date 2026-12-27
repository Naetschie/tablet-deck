"use strict";
/* Systemkarte (Reiter „Karte“): Orte und Entfernungen vom Hub (bridge/sctelemetry/starmap.py, Daten von UEX).
   SCMap.show(ziel, taste) baut die Seite, SCMap.up(v) aktualisiert sie. Drehung und Spiegelung der Karte sind frei
   gewählt, der Bereich nahe am Stern ist vergrößert gezeichnet; die Zahlen in der Liste stimmen.
   Zoom: zwei Finger, Mausrad oder Tasten; Punkte und Schrift bleiben gleich groß, deshalb passen mehr Namen hinein. */
(function () {
  var U = SCUI, el = U.el, svg = U.svg;
  var W = 480, H = 520, R = 222, BEND = .7;      // Zeichenfläche; BEND < 1 vergrößert innen
  var ZMAX = 12, MOVE = 8;                        // stärkster Zoom; ab so viel Weg ist es kein Tipp mehr
  var cam = { z: 1, x: W / 2, y: H / 2 }, camOf = null;   // Ausschnitt: Stufe und Mitte (Koordinaten bei Stufe 1)
  var data = null, root = null, sig = "", sel = null, view = null, last = {}, seen = null;
  var asked = 0, ASK_MS = 3600000;
  var home = null;                                // ohne bekannten Ort: zuletzt gewähltes System
  try { home = localStorage.getItem("sc:map"); } catch (e) {}
  var P = {};                                     // Teile der Seite

  function sys() {
    var all = data && data.systems || [], cur = null;
    function by(n) { return all.filter(function (s) { return same(s.name, n); })[0]; }
    cur = by(last["map.sys"]);
    if (cur && seen !== cur.name) { seen = cur.name; view = null; }   // System gewechselt: wieder das eigene zeigen
    return view && by(view) || cur || by(home) || by("Stanton") || all[0] || null;
  }
  function same(a, b) { return String(a || "").toLowerCase() === String(b || "").toLowerCase(); }
  function find(s, id) { return s.places.filter(function (p) { return p.id === id; })[0] || null; }
  function gap(s, a, b) {
    var d = s.dist[Math.min(a, b) + "-" + Math.max(a, b)];
    return d == null ? null : d;
  }
  function base(s, p) {   // Lage bei Stufe 1
    var max = s.places.reduce(function (m, q) { return Math.max(m, q.r); }, 1), r = Math.hypot(p.x, p.y) || 1;
    var k = R * Math.pow(r / max, BEND) / r;
    return [W / 2 + p.x * k, H / 2 - p.y * k];
  }
  function toView(b) { return [(b[0] - cam.x) * cam.z + W / 2, (b[1] - cam.y) * cam.z + H / 2]; }
  function pos(s, p) { return toView(base(s, p)); }
  function look(z, x, y) {   // Ausschnitt setzen, ohne über den Rand der ganzen Karte zu schieben
    z = Math.max(1, Math.min(ZMAX, z));
    var fx = W / 2 * (1 - 1 / z), fy = H / 2 * (1 - 1 / z);
    return { z: z, x: Math.max(W / 2 - fx, Math.min(W / 2 + fx, x)), y: Math.max(H / 2 - fy, Math.min(H / 2 + fy, y)) };
  }
  // um den Faktor f zoomen; der Ort unter p kommt unter q (p = q: er bleibt stehen)
  function zoomAt(c, f, p, q) {
    var z = Math.max(1, Math.min(ZMAX, c.z * f));
    return look(z, c.x + (p[0] - W / 2) / c.z - (q[0] - W / 2) / z, c.y + (p[1] - H / 2) / c.z - (q[1] - H / 2) / z);
  }
  // geschätzte Flugzeit aus eigenen Sprüngen: [Anlauf s, s je Gm, von Gm, bis Gm] (pace.py)
  function time(x) {
    var f = last["map.pace"];
    return f && x != null && x >= f[2] && x <= f[3] ? "≈ " + U.fmt.eta(f[0] + f[1] * x) : "";
  }
  function gm(x) { return x == null ? "–" : x < 1 ? T("unter 1 Gm") : x + " Gm"; }

  function show(ziel, taste) {
    root = ziel;
    if (P.map) {   // schon gebaut: samt Auswahl, Ausschnitt und Listenstelle wieder einhängen
      P.key.replaceChildren(taste);
      root.replaceChildren(P.map, P.side, P.key);
      P.sb.scrollTop = P.top || 0;
      ask();
      return;
    }
    P.map = el("section", "grp cham map"); P.side = el("section", "grp cham mlist");
    P.mh = el("h3", "lbl"); P.mb = el("div", "body"); P.sh = el("h3", "lbl"); P.sb = el("div", "body mrows");
    P.map.appendChild(P.mh); P.map.appendChild(P.mb); P.side.appendChild(P.sh); P.side.appendChild(P.sb);
    P.box = el("div", "mbox"); P.frame = el("div", "mframe"); P.frame.appendChild(P.box);
    gestures(P.box); P.frame.appendChild(zoomKeys());
    P.key = el("section", "mkey"); P.key.appendChild(taste);
    P.sb.addEventListener("scroll", function () { if (P.sb.isConnected) P.top = P.sb.scrollTop; });   // ausgehängt vergisst sie der Browser
    root.replaceChildren(P.map, P.side, P.key);
    ask();
  }
  // Änderungen schickt der Hub von selbst; nachfragen nur ohne Karte, nach neuer Verbindung und ab und zu (er prüft dann das Alter)
  function ask() {
    if (data && data.on && !data.failed && asked && Date.now() - asked < ASK_MS) return;
    asked = Date.now();
    SCLive.send({ t: "sc_map" });
  }

  function zoomKeys() {
    var g = el("div", "mzoom");
    function k(text, name, fn) {
      var b = el("button", "mini", text); b.type = "button"; b.setAttribute("aria-label", name);
      b.addEventListener("click", function () { fn(); paint(); });
      g.appendChild(b); return b;
    }
    k("+", T("Vergrößern"), function () {
      var s = P.now && P.now.s, p = s && cam.z === 1 && (find(s, sel) || P.now.at), b = p && base(s, p);   // zuerst dorthin, worum es geht
      cam = b ? look(2, b[0], b[1]) : look(cam.z * 2, cam.x, cam.y);
    });
    P.out = k("−", T("Verkleinern"), function () { cam = look(cam.z / 2, cam.x, cam.y); });
    P.all = k(T("Ganz"), T("Ganze Karte zeigen"), function () { cam = look(1, 0, 0); });
    return g;
  }

  // Finger auf der Karte. Das Ziel bleibt stehen, nur das Bild darin wird neu gezeichnet - sonst risse die Geste ab.
  function gestures(box) {
    var on = {}, start = null, tap = false, wait = 0;
    function at(e) {   // Bildschirm -> Zeichenfläche
      var m = box.firstChild && box.firstChild.getScreenCTM();
      return m ? [(e.clientX - m.e) / m.a, (e.clientY - m.f) / m.d] : null;
    }
    function mid() {
      var p = Object.keys(on).map(function (k) { return on[k]; });
      return p.length < 2 ? { p: p[0], d: 0 } : { p: [(p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2], d: Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]) };
    }
    function redraw() { if (!wait) wait = requestAnimationFrame(function () { wait = 0; paint(); }); }
    box.addEventListener("pointerdown", function (e) {
      if (e.isPrimary) on = {};   // erster Finger: ein verlorenes Loslassen (Kachel weg, Bildschirm aus) zählt nicht weiter
      var p = at(e), n = Object.keys(on).length;
      if (!p || e.button || n > 1) return;
      try { box.setPointerCapture(e.pointerId); } catch (x) {}
      on[e.pointerId] = p; tap = !n; start = [e.clientX, e.clientY];
    });
    box.addEventListener("pointermove", function (e) {
      if (!on[e.pointerId]) return;
      if (tap && Math.hypot(e.clientX - start[0], e.clientY - start[1]) < MOVE) return;
      var p = at(e), a = mid(); if (!p) return;
      tap = false; on[e.pointerId] = p;
      var b = mid();
      cam = zoomAt(cam, a.d > 5 && b.d > 5 ? b.d / a.d : 1, a.p, b.p);
      redraw();
    });
    box.addEventListener("pointerup", function (e) {
      var p = on[e.pointerId]; delete on[e.pointerId];
      if (p && tap) { tap = false; touch(p); }
    });
    ["pointercancel", "lostpointercapture"].forEach(function (n) { box.addEventListener(n, function (e) { delete on[e.pointerId]; }); });
    box.addEventListener("wheel", function (e) {
      var p = at(e); if (!p) return;
      e.preventDefault(); cam = zoomAt(cam, Math.pow(1.0015, -e.deltaY), p, p); redraw();
    }, { passive: false });
  }

  function touch(p) {   // nächster Ort am Finger
    var best = null, d = 34;
    (P.spots || []).forEach(function (q) { var k = Math.hypot(q.x - p[0], q.y - p[1]); if (k < d) { d = k; best = q.p.id; } });
    pick(best === sel ? null : best, true);
  }

  function hint(title, text, button, on) {
    P.mb.innerHTML = ""; P.mh.textContent = T("Systemkarte"); P.sh.textContent = ""; P.sb.innerHTML = "";
    var b = el("div", "mhint");
    b.appendChild(el("b", null, title));
    if (text) b.appendChild(el("p", "empty", text));
    if (button) {
      var k = el("button", "mini", button); k.type = "button";
      k.addEventListener("click", function () { SCLive.send({ t: "sc_map_on", on: on }); });
      b.appendChild(k);
    }
    P.mb.appendChild(b);
  }

  // Beschriftung neben den Punkt, wo noch Platz ist; keine Stelle frei = weglassen (steht in der Liste)
  function label(g, taken, x, y, text, cls, must) {
    var big = /big|me|to|sel/.test(cls), w = text.length * (big ? 7.6 : 6.2) + 4, h = big ? 15 : 12;
    var spots = [[8, h / 2 - 3], [-8 - w, h / 2 - 3], [-w / 2, -9], [-w / 2, h + 8], [7, -7], [-7 - w, -7], [7, h + 4], [-7 - w, h + 4]];
    for (var i = 0; i < spots.length; i++) {
      var bx = [x + spots[i][0], y + spots[i][1] - h, w, h + 2];
      var free = bx[0] > 0 && bx[0] + w < W && bx[1] > 0 && bx[1] + h < H && !taken.some(function (t) {
        return bx[0] < t[0] + t[2] && bx[0] + bx[2] > t[0] && bx[1] < t[1] + t[3] && bx[1] + bx[3] > t[1]; });
      if (!free && !(must && i === spots.length - 1)) continue;
      if (!free) bx = [Math.max(2, Math.min(W - w, x + 8)), y - 6, w, h];
      taken.push(bx);
      var t = svg("text", { x: bx[0], y: bx[1] + h - 1, "class": "ml " + cls });
      t.textContent = text; g.appendChild(t);
      return;
    }
  }

  function draw(s, at, to) {
    var g = svg("svg", { "class": "msvg", viewBox: "0 0 " + W + " " + H, "aria-label": T("Karte von {0}", s.name) });
    var c = toView([W / 2, H / 2]), taken = [[c[0] - 10, c[1] - 10, 20, 20]], rings = {};
    s.places.forEach(function (p) {
      if (p.kind !== "planet" || rings[p.r]) return;
      rings[p.r] = 1; var q = pos(s, p);
      g.appendChild(svg("circle", { cx: c[0], cy: c[1], r: Math.hypot(q[0] - c[0], q[1] - c[1]).toFixed(1), "class": "ring" }));
    });
    g.appendChild(svg("circle", { cx: c[0], cy: c[1], r: 7, "class": "sun" }));
    var a = at && pos(s, at), b = to && pos(s, to);
    if (a && b) g.appendChild(svg("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], "class": "way" }));
    var spots = s.places.map(function (p) {
      var q = pos(s, p), cls = "mp " + p.kind + (p.id === sel ? " sel" : "") + (to && p.id === to.id ? " to" : "");
      g.appendChild(p.kind === "gate" ? svg("rect", { x: q[0] - 4, y: q[1] - 4, width: 8, height: 8, transform: "rotate(45 " + q[0] + " " + q[1] + ")", "class": cls })
        : svg("circle", { cx: q[0], cy: q[1], r: p.kind === "planet" ? 6 : 2.6, "class": cls }));
      taken.push([q[0] - 3, q[1] - 3, 6, 6]);
      return { p: p, x: q[0], y: q[1] };
    });
    P.spots = spots; P.me = null;
    if (a) {
      P.me = svg("g", { "class": "mme" + (last["map.last"] ? " old" : "") });
      P.me.appendChild(svg("circle", { r: 11, "class": "halo" })); P.me.appendChild(svg("circle", { r: 4.5, "class": "dot" }));
      g.appendChild(P.me);
    }
    function rank(q) { var p = q.p; return at && p.id === at.id ? 0 : to && p.id === to.id ? 1 : p.id === sel ? 2 : p.kind === "planet" ? 3 : p.kind === "gate" ? 4 : 5; }
    spots.filter(function (q) { return q.x > 0 && q.x < W && q.y > 0 && q.y < H; }).sort(function (x, y) { return rank(x) - rank(y); }).forEach(function (q) {
      var r = rank(q);
      label(g, taken, q.x, q.y, q.p.name, ["me", "to", "sel", "big", "gate", "small"][r], r < 3);
    });
    return g;
  }

  function paint() {   // nur das Bild (beim Zoomen und Schieben), Liste und Köpfe bleiben
    var n = P.now; if (!n) return;
    P.box.replaceChildren(draw(n.s, n.at, n.to));
    P.out.disabled = P.all.disabled = cam.z === 1;
    mark();
  }
  function mark() {   // eigener Ort; unterwegs wandert die Marke
    if (!P.me) return;
    var n = P.now, a = pos(n.s, n.at), b = n.to && pos(n.s, n.to), f = 0;
    if (b && last["qt.state"] === "traveling" && last["qt.total"] && last["qt.dist"] != null)
      f = Math.max(0, Math.min(1, 1 - last["qt.dist"] / last["qt.total"]));
    var t = "translate(" + (a[0] + (b ? (b[0] - a[0]) * f : 0)).toFixed(1) + " " + (a[1] + (b ? (b[1] - a[1]) * f : 0)).toFixed(1) + ")";
    if (P.me.getAttribute("transform") !== t) P.me.setAttribute("transform", t);
  }

  function pick(id, scroll) {
    sel = id; sig = "";
    var s = P.now && P.now.s, p = s && id != null && find(s, id), b = p && !scroll && cam.z > 1 && base(s, p);
    if (b) cam = look(cam.z, b[0], b[1]);   // aus der Liste gewählt: dorthin schieben
    up(last);
    var on = scroll && P.sb.querySelector(".on");
    if (on) P.sb.scrollTop = on.offsetTop - P.sb.offsetTop - 40;
  }

  function rows(s, at) {
    var top = P.sb.scrollTop;
    P.sb.innerHTML = "";
    s.places.filter(function (p) { return !at || p.id !== at.id; }).map(function (p) { return [p, at ? gap(s, at.id, p.id) : p.r]; })
      .sort(function (x, y) { return (x[1] == null) - (y[1] == null) || x[1] - y[1] || (x[0].name < y[0].name ? -1 : 1); })
      .forEach(function (x) {
        var b = el("button", "mrow " + x[0].kind + (x[0].id === sel ? " on" : "") + (x[0].id === last["map.to"] ? " to" : "") + (at && last["map.pace"] ? " timed" : "")); b.type = "button";
        b.appendChild(el("i")); b.appendChild(el("span", "cn", x[0].name)); b.appendChild(el("b", null, gm(x[1])));
        if (at && last["map.pace"]) b.insertBefore(el("span", "mt", time(x[1])), b.lastChild);
        if (x[0].id === sel && x[0].near.length) b.appendChild(el("span", "near", x[0].near.join(" · ")));
        b.addEventListener("click", function () { pick(x[0].id === sel ? null : x[0].id); });   // nicht tap(): Liste scrollt
        P.sb.appendChild(b);
      });
    P.sb.scrollTop = top;
  }

  function up(v) {
    last = v || {};
    if (!root || !P.map || P.map.parentNode !== root) return;
    var s = data && data.on ? sys() : null, now;
    if (!s) {
      now = JSON.stringify(data && [data.on, data.busy, data.failed]);
      if (now === sig) return;
      sig = now; P.now = P.me = null;
      if (!data) hint(T("Karte wird geladen …"));
      else if (!data.on) hint(T("Die Karte ist aus"), T("Zum Einschalten lädt der PC Orte und Entfernungen von uexcorp.space (Adresse api.uexcorp.uk, etwa einmal pro Woche). Über dich oder dein Spiel wird nichts gesendet."), T("Karte einschalten"), true);
      else if (data.busy) hint(T("Karte wird geladen …"));
      else hint(T("Karte nicht geladen"), T("Der PC konnte die Daten von uexcorp.space nicht laden."), T("Erneut versuchen"), true);
      return;
    }
    var mine = same(s.name, last["map.sys"]), at = mine ? find(s, last["map.at"]) : null, to = mine ? find(s, last["map.to"]) : null;
    now = [s.name, last["map.sys"], at && at.id, last["map.last"], to && to.id, sel, data.rev, last["map.pace"]].join("|");
    if (now !== sig) {
      sig = now;
      if (camOf !== s.name) { camOf = s.name; cam = look(1, 0, 0); }
      P.now = { s: s, at: at, to: to };
      P.mh.innerHTML = "";
      data.systems.forEach(function (x) {
        var b = el("button", "mini" + (x === s ? " on" : ""), x.name); b.type = "button";
        b.addEventListener("click", function () { view = home = x.name; sel = null; try { localStorage.setItem("sc:map", home); } catch (e) {} P.sb.scrollTop = 0; up(last); });
        P.mh.appendChild(b);
      });
      if (P.frame.parentNode !== P.mb) { P.mb.innerHTML = ""; P.mb.appendChild(P.frame); }
      else P.mb.removeChild(P.mb.lastChild);   // die Zeile darunter
      paint();
      var foot = el("div", "mfoot"), off = el("button", "mini", T("Karte ausschalten")); off.type = "button";
      off.addEventListener("click", function () { SCLive.send({ t: "sc_map_on", on: false }); });
      foot.appendChild(el("span", null, T("Daten: {0}", data.source) + (at && last["map.pace"] ? " · " + T("Zeiten aus deinen Sprüngen") : ""))); foot.appendChild(off); P.mb.appendChild(foot);
      P.sh.textContent = !at ? T("Abstand zum Stern") : last["map.last"] ? T("Von {0} (zuletzt)", at.name) : T("Von {0}", at.name);
      rows(s, at);
    }
    mark();
  }

  var rev = 0;
  SCLive.onMap(function (m) { data = m; data.rev = ++rev; up(last); });
  SCLive.onOpen(function () { asked = 0; if (P.map && P.map.isConnected) ask(); });
  window.SCMap = { show: show, up: up, zoomAt: zoomAt };
})();
