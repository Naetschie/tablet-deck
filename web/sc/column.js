"use strict";
/* Feste linke Spalte von Cockpit Live: im Schiff das Schiff (Schildring, Rumpf, Schild, Köder), zu Fuß die eigene Figur.
   Die Elemente bleiben stehen, nur Werte ändern sich. SCCol.build(ziel, fire), SCCol.render(v, zuFuss). */
(function () {
  var U = SCUI, F = U.fmt, el = U.el, svg = U.svg;
  var txt = U.txt, cls = U.cls, lvl = U.lvl, seg = U.seg, setSeg = U.setSeg;
  var MODE = { navigation: "NAV", scm: "SCM", stealth: "Stealth" };
  var S = {}, M = {}, box = null;

  // Zeile mit Wert und Segmentbalken; ok = Grün, solange der Wert in Ordnung ist
  function bar(parent, label, warn, bad, ok) {
    var row = el("div", "crowv"), v = el("b"), s = seg(16);
    row.appendChild(el("span", "lbl", label)); row.appendChild(v);
    parent.appendChild(row); parent.appendChild(s);
    return function (x, off) {
      txt(v, off ? T("aus") : F.pct(x));
      setSeg(s, off ? 0 : x, lvl(x, warn, bad) || (ok ? "ok" : ""));
    };
  }

  // Schildring: Bögen vorn, hinten, links, rechts (Reihenfolge wie shield.faces)
  var ARCS = [[-38, 38, 136, 14], [142, 218, 136, 206], [222, 318, 14, 110], [42, 138, 258, 110]];
  function ring(parent) {
    var r = svg("svg", { "class": "ring", viewBox: "0 0 272 210", preserveAspectRatio: "none" });
    S.faces = ARCS.map(function (d) {
      var p = function (a) { var t = (a - 90) * Math.PI / 180; return (136 + 118 * Math.cos(t)).toFixed(1) + "," + (105 + 92 * Math.sin(t)).toFixed(1); };
      var path = "M" + p(d[0]) + " A118,92 0 0 1 " + p(d[1]);
      r.appendChild(svg("path", { d: path, "class": "trk" }));
      var v = svg("path", { d: path, "class": "val", pathLength: 100, "stroke-dasharray": "100 100" }); r.appendChild(v);
      var t = svg("text", { x: d[2], y: d[3] + 4 }); r.appendChild(t);
      return { v: v, t: t };
    });
    parent.appendChild(r);
  }

  function buildShip(c) {
    c.appendChild(el("span", "lbl", T("Aktives Schiff")));
    S.name = el("div", "cname"); S.maker = el("div", "csub"); c.appendChild(S.name); c.appendChild(S.maker);
    var ch = el("div", "chips");
    ["mode", "door", "gear"].forEach(function (k) { S[k] = el("span", "chip"); ch.appendChild(S[k]); });
    c.appendChild(ch);
    var h = S.box = el("div", "holo"), cv = el("canvas");
    h.appendChild(cv); S.holo = SCHolo.create(cv);
    var pic = svg("svg", { "class": "sil", viewBox: "195 80 210 230", "aria-hidden": "true" });
    pic.appendChild(svg("path", { d: U.SHIP }));
    h.appendChild(pic);
    ring(h);
    S.note = el("div", "hnote"); h.appendChild(S.note);
    c.appendChild(h);
    S.hull = bar(c, T("Rumpf"), .5, .25, true); S.shield = bar(c, T("Schild"), .5, .25);
    var cm = el("div", "cm");
    [[T("Köder"), "decoy"], [T("Störsender"), "noise"]].forEach(function (x) {
      var d = el("div"); d.appendChild(el("span", "lbl", x[0])); S[x[1]] = el("b"); d.appendChild(S[x[1]]); cm.appendChild(d);
    });
    c.appendChild(cm);
    c.appendChild(el("hr"));
    S.me = bar(c, T("Ich"), .6, .3, true); S.hunger = bar(c, "Hunger", .3, .15); S.thirst = bar(c, T("Durst"), .3, .15);
  }
  // Hologramm: der Hub meldet mit ship.holo die Spielversion des Modells, sobald es eines gibt. Bis dahin Silhouette.
  var model = "", retry = 0, fails = 0, ship3 = "", hull = null, hullOf = "";   // nach drei Ladefehlern bis zum nächsten Schiff nicht mehr versuchen
  SCLive.onOpen(function () { retry = fails = 0; });   // neu verbunden: wieder versuchen
  function hologram(v) {
    var c = v["ship.class"], id = c + v["ship.holo"];
    if (id !== ship3) { ship3 = id; retry = fails = 0; }
    var want = S.holo && c && v["ship.holo"] && Date.now() > retry ? "/holo/" + c + ".bin?v=" + v["ship.holo"] : "";
    if (want !== model) {
      model = want; S.box.classList.remove("m3");
      if (want) S.holo.load(want).then(function () { if (model === want) S.box.classList.add("m3"); })
        .catch(function () { if (model === want) { model = ""; retry = ++fails < 3 ? Date.now() + 10000 : Infinity; } });   // Silhouette bleibt, später noch einmal
    }
    txt(S.note, v["ship.holo_busy"] ? T("Hologramm wird erstellt") : "");
    if (!want) { hull = null; if (S.holo) S.holo.set("--mk", 0); return; }   // auch das Flackern beenden
    var h = v["ship.health"];
    if (h != null && hullOf === c && hull != null && h < hull - .002) S.holo.hit();   // Treffer am Rumpf
    if (h != null) { hull = h; hullOf = c; }
    S.holo.set(h != null && h < .25 ? "--bad" : h != null && h < .5 ? "--warn" : "--mk", h != null && h < .25 ? 2 : h != null && h < .5 ? 1 : 0);
  }
  function renderShip(v) {
    hologram(v);
    txt(S.name, v["ship.name"] || T("Kein Schiff")); txt(S.maker, v["ship.maker_name"] || "");
    txt(S.mode, MODE[v["ship.mode"]] || "–"); cls(S.mode, "chip" + (v["ship.mode"] === "scm" ? " on" : ""));
    txt(S.door, v["ship.doors_open"] == null ? "" : v["ship.doors_locked"] ? T("Verriegelt") : v["ship.doors_open"] ? T("Türen offen") : T("Türen zu"));
    var g = v["flight.gear"];
    txt(S.gear, v["flight.landed"] ? T("Gelandet") : g === "deployed" ? T("Fahrwerk unten") : g === "deploying" || g === "retracting" ? T("Fahrwerk fährt") : "");
    // 1 Wert = Rundumschild (alle Bögen gleich, Zahl nur vorn), 2 = vorn und hinten
    var f = v["shield.faces"] || [], off = v["pwr.shields"] === false;
    S.faces.forEach(function (x, i) {
      var val = f.length === 1 ? f[0] : f[i];
      if (val == null) val = null;
      x.v.setAttribute("stroke-dashoffset", String(100 - Math.round((off || val == null ? 0 : val) * 100)));
      cls(x.v, "val " + lvl(val, .5, .25));
      var t = val == null || f.length === 1 && i ? "" : off ? T("aus") : String(Math.round(val * 100));
      txt(x.t, t);
    });
    S.hull(v["ship.health"]); S.shield(v["shield.level"], off);
    txt(S.decoy, F.num(v["cm.decoy"])); cls(S.decoy, v["cm.decoy"] != null && v["cm.decoy"] < 10 ? "warn" : "");
    txt(S.noise, F.num(v["cm.noise"])); cls(S.noise, v["cm.noise"] != null && v["cm.noise"] < 2 ? "warn" : "");
    S.me(v["me.health"]); S.hunger(v["me.hunger"]); S.thirst(v["me.thirst"]);
  }

  function buildMe(c, fire) {
    c.appendChild(el("span", "lbl", T("Ich")));
    M.name = el("div", "cname"); M.sub = el("div", "csub"); c.appendChild(M.name); c.appendChild(M.sub);
    M.health = bar(c, T("Gesundheit"), .6, .3, true); M.oxygen = bar(c, T("Sauerstoff"), .5, .2, true);
    M.hunger = bar(c, "Hunger", .3, .15); M.thirst = bar(c, T("Durst"), .3, .15);
    M.earn = el("div", "earn"); M.earned = el("b"); M.hour = el("div", "csub");
    M.earn.appendChild(el("span", "lbl", T("Seit Spielstart"))); M.earn.appendChild(M.earned); M.earn.appendChild(M.hour);
    c.appendChild(M.earn);
    var last = el("div", "last"), b = el("button", "k");
    last.appendChild(el("span", "lbl", T("Letztes Schiff"))); M.ship = el("b"); last.appendChild(M.ship);
    b.type = "button"; b.appendChild(el("span", "n", T("Schiff rufen")));
    U.tap(b, function () { fire(T("Schiff rufen"), "ship_recall"); });
    last.appendChild(b); c.appendChild(last);
  }
  // Zu Fuß meldet das Spiel kein Schiff: das zuletzt gesehene merken
  var KEY = "sc:ship", ship = null;
  function lastShip(v) {
    if (v["ship.name"] && v["ship.name"] !== ship) {
      ship = v["ship.name"];
      if (!SCLive.isDemo) try { localStorage.setItem(KEY, ship); } catch (e) {}
    }
    if (ship === null) { try { ship = localStorage.getItem(KEY) || ""; } catch (e) { ship = ""; } }
    return ship;
  }
  function signed(x) { return (x > 0 ? "+" : x < 0 ? "−" : "") + F.num(Math.abs(x)); }
  function renderMe(v) {
    var where = v["me.move"] === "eva" ? T("Im All (EVA)") : T("Zu Fuß");
    txt(M.name, v["me.name"] || where); txt(M.sub, v["me.name"] ? where : "");
    // Kontostand seit Spielstart, vom Hub gerechnet (trends.py); Ausgaben zählen mit
    var e = v["me.earned"], h = v["me.earned_h"];
    M.earn.hidden = e == null;
    if (e != null) {
      txt(M.earned, signed(e) + " aUEC"); cls(M.earned, e < 0 ? "warn" : "");
      txt(M.hour, h == null ? "" : T("{0} je Stunde", signed(h)));
    }
    M.health(v["me.health"]); M.oxygen(v["me.oxygen"]); M.hunger(v["me.hunger"]); M.thirst(v["me.thirst"]);
  }

  window.SCCol = {
    build: function (target, fire) {
      box = target;
      var a = el("div", "cship"), b = el("div", "cme");
      buildShip(a); buildMe(b, fire);
      box.appendChild(a); box.appendChild(b);
    },
    render: function (v, foot) {
      var name = lastShip(v);
      box.classList.toggle("me", foot);
      if (foot) { hull = null; renderMe(v); txt(M.ship, name || "–"); } else renderShip(v);
    }
  };
})();
