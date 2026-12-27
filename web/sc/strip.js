"use strict";
/* Instrumentenleiste von Cockpit Live (Tablet): je Seite feste Anzeigen. Gebaut wird nur beim Seitenwechsel,
   danach ändern sich nur Werte. SCStrip.render(ziel, seite, v) -> false, wenn die Seite keine Leiste hat. */
(function () {
  var U = SCUI, F = U.fmt, el = U.el, svg = U.svg, txt = U.txt, lvl = U.lvl;
  var MODE = { navigation: "NAV", scm: "SCM", stealth: "Stealth" };
  var GEAR = { retracted: T("eingefahren"), deployed: T("ausgefahren"), deploying: T("fährt aus"), retracting: T("fährt ein") };
  function moving(g) { return g === "deploying" || g === "retracting"; }
  function dec(x) { return T.dec(x.toFixed(1)); }   // immer eine Stelle, sonst springt die Breite
  function m(x) { return x == null ? ["–"] : [F.num(x), "m"]; }
  function pct(x, w, b) { return x == null ? ["–"] : [String(Math.round(x * 100)), "%", lvl(x, w, b)]; }

  // Anzeige: l = Name (Text oder Funktion), val(v) -> [Wert, Einheit, Klasse], sub(v) = Zeile darunter,
  // w = Spalten, t = Text statt Zahl (kleiner), bar = Füllstand (Schlüssel), kind = eigene Bauform
  var SPEED = { l: T("Tempo"), kind: "speed", w: 2 };
  var ALT = { l: T("Höhe"), val: function (v) { return m(v["flight.alt"]); }, sub: function (v) {
    return v["flight.ralt"] != null ? T("Grund {0} m", F.num(v["flight.ralt"])) : ""; } };
  var ALT0 = { l: ALT.l, val: ALT.val };   // ohne die Zeile „Grund“
  var VS = { l: T("Steigrate"), val: function (v) {
    var x = v["flight.vs"];
    return x == null ? ["–"] : [(x > 0 ? "+" : "") + dec(x), "m/s", x != null && x < -10 ? "warn" : ""];
  }, sub: function (v) { var x = v["flight.vs"]; return x == null ? "" : Math.abs(x) < .5 ? T("hält Höhe") : x > 0 ? T("steigt") : T("sinkt"); } };
  var G = { l: T("G-Last"), val: function (v) {
    var x = v["flight.g"]; return x == null ? ["–"] : [dec(x), "G", Math.abs(x) >= 6 ? "warn" : ""];
  }, sub: function (v) { return v["ifcs.gsafe"] == null ? "" : v["ifcs.gsafe"] ? T("G-Schutz an") : T("G-Schutz aus"); } };
  var HDG = { l: T("Kurs"), kind: "tape", val: function (v) {
    var h = v["flight.heading"]; return h == null ? ["–"] : [("00" + Math.round(h) % 360).slice(-3), "°"]; } };
  function fuel(l, k) { return { l: l, bar: k, val: function (v) { return pct(v[k], .3, .15); },
    sub: k === "flight.h2" ? U.h2Left : U.qfLeft }; }
  function MODUS(name, note) { return { l: T("Modus"), t: true, w: 2, val: function () { return [name]; }, sub: function () { return note; } }; }
  // Zwei Anzeigen auf einem Platz: a, wenn when(v), sonst b
  function either(when, a, b) {
    function pick(v) { return when(v) ? a : b; }
    return { l: function (v) { return pick(v).l; }, val: function (v) { return pick(v).val(v); }, sub: function (v) { var d = pick(v); return d.sub ? d.sub(v) : ""; } };
  }
  function flying(v) { return v["qt.state"] === "traveling"; }

  var PAGES = {
    kampf: [SPEED, G,
      { l: T("Waffen bereit"), val: function (v) {
        var r = v["wpn.ready"], n = v["wpn.count"];
        return [(r == null ? "–" : r) + " / " + (n || "–"), "", r != null && r < n ? "warn" : ""];
      }, tap: "wpn", sub: function (v) { return U.weaponsOut(v) || (v["wpn.gimbals_locked"] == null ? "" : v["wpn.gimbals_locked"] ? T("Gimbal fest") : T("Gimbal frei")); } },
      fuel(T("Wasserstoff"), "flight.h2")],
    geschuetz: [SPEED, G, HDG],
    flug: [SPEED, ALT, HDG, VS, G],
    industrie: [SPEED, ALT, fuel(T("Wasserstoff"), "flight.h2"), MODUS(T("keiner"), T("Mining oder Salvage wählen"))],
    mining: [SPEED, ALT, fuel(T("Wasserstoff"), "flight.h2"), MODUS("Mining", T("Gestein zeigt nur das Spiel"))],
    salvage: [SPEED, ALT, fuel(T("Wasserstoff"), "flight.h2"), MODUS("Salvage", T("Wrack zeigt nur das Spiel"))],
    landung: [
      { l: T("Fahrwerk"), t: true, val: function (v) { var g = v["flight.gear"]; return [GEAR[g] || "–", "", moving(g) ? "warn" : ""]; },
        sub: function (v) { return v["flight.landed"] ? T("gelandet") : ""; } },
      // im Anflug stehen Höhe über Grund und Sinkrate groß darunter
      either(U.near, ALT0, { l: T("Über Grund"), val: function (v) {
        var r = v["flight.ralt"], x = m(r); x[2] = r != null && r < 50 && v["flight.gear"] !== "deployed" ? "warn" : ""; return x; },
        sub: function (v) { return v["flight.ralt"] != null && v["flight.ralt"] < 50 && v["flight.gear"] === "retracted" ? T("Fahrwerk ist oben") : ""; } }),
      either(U.near, G, VS), { l: T("Tempo"), val: function (v) { return v["flight.speed"] == null ? ["–"] : [F.num(v["flight.speed"]), "m/s"]; } }, HDG],
    quantum: [
      { l: T("Ziel##dest"), t: true, w: 2, val: function (v) { return [v["qt.dest"] || T("kein Ziel")]; } },
      { l: function (v) { return flying(v) ? T("Tempo") : "Status"; }, val: function (v) {   // Ankunft steht groß darunter
        var s = v["flight.speed"];
        if (flying(v)) return s == null ? ["–"] : s > 3e6 ? [F.num(s / 299792458, 2), "c"] : [F.num(s), "m/s"];
        return [v["qt.state"] === "aligning" ? T("richtet aus") : v["qt.state"] === "cooldown" ? T("kühlt ab") : T("bereit")]; } },
      // vor dem Sprung nennt das Spiel nichts: Strecke aus der Systemkarte, Zeit aus eigenen Sprüngen (pace.py)
      { l: T("Entfernung"), val: function (v) { return [flying(v) ? F.dist(v["qt.dist"]) : v["map.gm"] ? "≈ " + v["map.gm"] + " Gm" : "–"]; },
        sub: function (v) { return !flying(v) && v["map.eta"] ? T("etwa {0} Flug", F.eta(v["map.eta"])) : ""; } }],
    fuss: [
      { l: function (v) { return (v["me.where"] || []).slice(0, -1).join(" › ") || T("Ort"); }, t: true, w: 2,
        val: function (v) { return [(v["me.where"] || []).slice(-1)[0] || "–"]; } },
      { l: "Zone", t: true, val: function (v) { return [v["me.armistice"] ? T("Waffenruhe") : T("frei##zone")]; } },
      { l: "CrimeStat", val: function (v) { return [String(v["me.crime"] || 0), "", v["me.crime"] ? "warn" : ""]; } }]
  };

  // Kursband: einmal gezeichnet, danach nur verschoben (2 Einheiten je Grad)
  var DIR = { 0: "N", 90: "O", 180: "S", 270: "W" };
  function tape() {
    var s = svg("svg", { "class": "tape", viewBox: "0 0 120 30", "aria-hidden": "true" }), g = svg("g", {}), last = null;
    for (var d = -40; d <= 400; d += 5) {
      var n = (d + 360) % 360, big = n % 15 === 0;
      g.appendChild(svg("line", { x1: d * 2, x2: d * 2, y1: big ? 14 : 19, y2: 24, "class": big ? "m" : "" }));
      if (n % 30 === 0) { var t = svg("text", { x: d * 2, y: 10, "class": DIR[n] ? "c" : "" }); t.textContent = DIR[n] || n; g.appendChild(t); }
    }
    s.appendChild(g);
    s.appendChild(svg("path", { d: "M54 30 L60 24 L66 30 Z", "class": "ptr" }));
    return { el: s, up: function (h) {
      if (h === last) return;
      last = h; g.style.display = h == null ? "none" : "";
      if (h != null) g.setAttribute("transform", "translate(" + (60 - h * 2) + " 0)");
    } };
  }
  function val() {
    var b = el("div", "val"), n = el("span"), u = el("small"); b.appendChild(n); b.appendChild(u);
    return { el: b, up: function (r, extra) {
      txt(n, r[0]); txt(u, r[1] || "");
      var c = "val" + (extra || "") + (r[2] ? " " + r[2] : ""); if (b.className !== c) b.className = c;
    } };
  }
  var LEN = 2 * Math.PI * 40, ARC = LEN * .75;
  function speed(t) {   // Tempo groß, daneben Boost-Vorrat als Bogen
    var row = el("div", "spd"), x = val(), sub = el("div", "sub");
    var at = { cx: 52, cy: 46, r: 40, transform: "rotate(135 52 46)", "stroke-dasharray": ARC + " " + LEN };
    var g = svg("svg", { "class": "gauge", viewBox: "0 0 104 92" });
    at["class"] = "trk"; g.appendChild(svg("circle", at));
    at["class"] = "val"; var arc = svg("circle", at); g.appendChild(arc);
    var n = svg("text", { x: 52, y: 52 }), cap = svg("text", { x: 52, y: 88, "class": "s" }); cap.textContent = "BOOST";
    g.appendChild(n); g.appendChild(cap);
    var left = el("div"); left.appendChild(x.el); left.appendChild(sub);
    row.appendChild(left); row.appendChild(g); t.appendChild(row);
    return function (v) {
      var s = v["flight.speed"], c = s > 3e6, b = v["flight.boost"];
      x.up([s == null ? "–" : c ? F.num(s / 299792458, 2) : F.num(s), c ? "c" : "m/s"], " huge");
      var dash = (ARC * (b || 0)).toFixed(1) + " " + LEN;
      if (arc.getAttribute("stroke-dasharray") !== dash) arc.setAttribute("stroke-dasharray", dash);
      var gc = "gauge" + (v["flight.boosting"] ? " burn" : ""); if (g.getAttribute("class") !== gc) g.setAttribute("class", gc);
      txt(n, F.pct(b));
      txt(sub, [MODE[v["ship.mode"]], v["ifcs.coupled"] === false ? T("entkoppelt") : "", v["flight.boosting"] ? T("Boost zündet") : ""]
        .filter(Boolean).join(" · "));
    };
  }
  function tile(d) {
    var t = el("div", "ins cham"), l = el("span", "lbl");
    if (d.w) t.style.gridColumn = "span " + d.w;
    t.appendChild(l);
    if (d.tap) {   // öffnet ein Fenster (sc.js)
      t.classList.add("tapme"); t.setAttribute("role", "button");
      t.addEventListener("click", function () { SCStrip.open(d.tap); });
    }
    var up = d.kind === "speed" ? speed(t) : null;
    if (!up) {
      var x = val(), sub = d.sub ? el("div", "sub") : null, tp = d.kind === "tape" ? tape() : null, s = d.bar ? U.seg(14) : null;
      t.appendChild(x.el);
      [sub, tp && tp.el, s].forEach(function (e) { if (e) t.appendChild(e); });
      up = function (v) {
        x.up(d.val(v), d.t ? " t" : "");
        if (sub) txt(sub, d.sub(v));
        if (tp) tp.up(v["flight.heading"]);
        if (s) U.setSeg(s, v[d.bar], lvl(v[d.bar], .3, .15));
      };
    }
    return { el: t, up: function (v) { txt(l, typeof d.l === "function" ? d.l(v) : d.l); up(v); } };
  }

  var page = null, tiles = [];
  window.SCStrip = {
    open: function () {},   // setzt sc.js
    render: function (box, ctx, v) {
      if (!PAGES[ctx]) return false;
      if (page !== ctx || !tiles.length || tiles[0].el.parentNode !== box) {   // auch nach Standby oder Handy neu bauen
        page = ctx; tiles = PAGES[ctx].map(tile);
        box.className = "inst";
        box.replaceChildren.apply(box, tiles.map(function (t) { return t.el; }));
      }
      tiles.forEach(function (t) { t.up(v); });
      return true;
    }
  };
})();
