"use strict";
/* Bausteine der SC-Live-Ansicht: Formatierung, Schild-Diagramm, Demo-Menü (nur ?demo), Tipp-Rückmeldung. */
(function () {
  var NS = "http://www.w3.org/2000/svg";
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function svg(tag, attrs) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }
  // Werte nur schreiben, wenn sie sich ändern; Segmentbalken
  function txt(n, t) { if (n.textContent !== t) n.textContent = t; }
  function cls(n, c) { if (n.getAttribute("class") !== c) n.setAttribute("class", c); }
  function lvl(f, w, b) { return f == null ? "" : f < b ? "bad" : f < w ? "warn" : ""; }
  function seg(n) { var s = el("div", "seg"); for (var i = 0; i < n; i++) s.appendChild(el("i")); return s; }
  function setSeg(s, f, c) {
    var on = f == null ? 0 : Math.round(Math.max(0, Math.min(1, f)) * s.children.length);
    for (var i = 0; i < s.children.length; i++) cls(s.children[i], i < on ? "on" : "");
    cls(s, "seg " + (c || ""));
  }
  var numFmt = {};   // je Stellenzahl einmal: toLocaleString richtet sich sonst bei jeder Zahl neu ein (langsam)
  var fmt = {
    pct: function (x) { return x == null ? "–" : Math.round(x * 100) + " %"; },
    num: function (x, d) {
      d = d || 0;
      return x == null ? "–" : (numFmt[d] || (numFmt[d] = new Intl.NumberFormat(T.locale, { maximumFractionDigits: d }))).format(x);
    },
    eta: function (s) {
      if (s == null) return "–";
      s = Math.max(0, Math.round(s));
      var m = Math.floor(s / 60), r = s % 60;
      return (m >= 60 ? Math.floor(m / 60) + ":" + ("0" + m % 60).slice(-2) : m) + ":" + ("0" + r).slice(-2);
    },
    dist: function (m) {
      if (m == null) return "–";
      if (m >= 1e9) return fmt.num(m / 1e9, 1) + " Gm";
      if (m >= 1e6) return fmt.num(m / 1e6, 1) + " Mm";
      if (m >= 1e4) return fmt.num(m / 1e3, 0) + " km";
      return fmt.num(m, 0) + " m";
    },
    speed: function (v) { return v == null ? "–" : v > 1e5 ? fmt.num(v / 299792458, 2) + " c" : fmt.num(v, 0) + " m/s"; }
  };

  // Schiff von oben mit Schildbögen je Seite. faces: [vorn, hinten, links, rechts] (1, 2 oder 4 Werte, 0..1).
  var SHIP = "M300,85 L318,140 L322,175 L395,215 L398,240 L325,232 L320,262 L345,290 L345,302 L300,296 " +
             "L255,302 L255,290 L280,262 L275,232 L202,240 L205,215 L278,175 L282,140 Z";
  function arc(cx, cy, r, a0, a1) {
    var p = function (a) { var t = (a - 90) * Math.PI / 180; return [cx + r * Math.cos(t), cy + r * Math.sin(t)]; };
    var s = p(a0), e = p(a1);
    return "M" + s[0].toFixed(1) + "," + s[1].toFixed(1) + " A" + r + "," + r + " 0 " + (a1 - a0 > 180 ? 1 : 0) +
      " 1 " + e[0].toFixed(1) + "," + e[1].toFixed(1);
  }
  function level(f) { return f == null ? "off" : f < 0.25 ? "bad" : f < 0.5 ? "warn" : "ok"; }
  function shield(faces, opt) {
    opt = opt || {};
    var s = svg("svg", { viewBox: "120 0 360 360", "class": "shieldsvg" + (opt.off ? " off" : "") });
    var cx = 300, cy = 190, r = 150;
    var segs = !faces || !faces.length ? [] : faces.length === 1 ? [[faces[0], -178, 178]] :
      faces.length === 2 ? [[faces[0], -88, 88], [faces[1], 92, 268]] :
      [[faces[0], -40, 40], [faces[1], 140, 220], [faces[2], 230, 310], [faces[3], 50, 130]];
    segs.forEach(function (sg) {
      s.appendChild(svg("path", { d: arc(cx, cy, r, sg[1], sg[2]), "class": "track" }));
      var span = (sg[2] - sg[1]) * Math.max(0, Math.min(1, sg[0] || 0));
      var mid = (sg[1] + sg[2]) / 2;
      if (span > 0.5) s.appendChild(svg("path", { d: arc(cx, cy, r, mid - span / 2, mid + span / 2),
        "class": "fill " + (opt.off ? "off" : level(sg[0])) }));
      if (opt.labels) {
        var t = (mid - 90) * Math.PI / 180, lr = r + (faces.length === 4 && (sg === segs[2] || sg === segs[3]) ? 0 : 0);
        var tx = svg("text", { x: (cx + (lr - 34) * Math.cos(t)).toFixed(1), y: (cy + (lr - 34) * Math.sin(t) + 6).toFixed(1),
          "class": "flabel" });
        tx.textContent = opt.off ? T("aus") : Math.round(sg[0] * 100);
        s.appendChild(tx);
      }
    });
    var ship = svg("path", { d: SHIP, "class": "ship" });
    ship.setAttribute("transform", "translate(300 " + cy + ") scale(" + (opt.shipScale || 0.78) + ") translate(-300 -193)");
    s.appendChild(ship);
    return s;
  }

  // Landen: in der Luft und Boden in Reichweite? Weit draußen meldet das Spiel keine oder unsinnig große Höhen.
  // Ohne Strom oder Antrieb nicht: dann zählt die Startliste mit ihren Einschalttasten mehr als die Höhe.
  var NEAR_M = 5000;
  function near(v) {
    var r = v["flight.ralt"];
    return v["flight.landed"] === false && !/^(ground|gravlev|boat)$/.test(v["ship.type"]) &&
      v["pwr.plant"] !== false && v["pwr.engines"] !== false && r != null && r < NEAR_M;
  }
  // Sinkrate bewerten: nicht die Geschwindigkeit allein zählt, sondern die Zeit bis zum Boden. Bis SOFT m/s ist
  // Aufsetzen unkritisch. Grenzen sind Startwerte, am Spiel einzustellen.
  var SOFT = 3, WARN_S = 8, BAD_S = 4;
  function sink(ralt, vs) {   // -> [Sinkrate m/s (0 = steigt oder hält), Sekunden bis Boden oder null, "" | "warn" | "bad"]
    var s = vs == null ? null : Math.max(0, -vs);
    if (!s || s < .5 || ralt == null) return [s == null ? null : s < .5 ? 0 : s, null, ""];
    var t = Math.max(0, ralt) / s;
    return [s, t, s <= SOFT ? "" : t < BAD_S ? "bad" : t < WARN_S ? "warn" : ""];
  }

  // Reichweite, vom Hub aus dem Verbrauch geschätzt; ohne genug Daten leer
  function h2Left(v) {
    var s = v["flight.h2_left"];
    return s == null ? "" : s < 120 ? T("noch etwa {0} s", s) : T("noch etwa {0} min", Math.round(s / 60));
  }
  function qfLeft(v) {
    var n = v["flight.qf_jumps"];
    return n == null ? "" : n === 1 ? T("noch etwa 1 Sprung") : T("noch etwa {0} Sprünge", n);
  }

  // Waffen einzeln: [Name, Zustandstext, Klasse, in der gewählten Gruppe]
  function weapons(v) {
    return (v["wpn.list"] || []).map(function (w) {
      return [w[0] || T("Waffe"), !w[1] ? T("kein Strom") : w[2] ? T("bereit") : T("nicht bereit"), !w[1] ? "no bad" : w[2] ? "ok" : "no", !!w[3]];
    });
  }
  // Kurzfassung für die Kachel: Name der Waffe, die nicht bereit ist; leer, wenn alle bereit sind
  function weaponsOut(v) {
    var all = weapons(v), out = all.filter(function (w) { return w[2] !== "ok"; });
    if (!out.length) return "";
    if (out.length === all.length && all.length > 1) return T("keine bereit");
    return out[0][0] + (out.length > 1 ? " +" + (out.length - 1) : "");
  }
  function weaponList(v) {
    var all = weapons(v), list = el("div", "clist wpl" + (all.length > 6 ? " two" : ""));
    all.forEach(function (w) {
      var it = el("div", "crow " + w[2] + (w[3] ? "" : " other"));
      it.appendChild(el("i", "lamp")); it.appendChild(el("span", "cn", w[0])); it.appendChild(el("span", "cv", w[1]));
      list.appendChild(it);
    });
    return all.length ? list : el("p", "empty", T("Das Spiel meldet hier keine Waffen."));
  }

  // Tipp-Rückmeldung: welche Aktion ausgelöst wurde und ob eine Taste ankam
  var toast = null, toastT = 0;
  function sent(label, action) {
    if (!toast) { toast = el("div", "mk-toast"); toast.setAttribute("role", "status"); document.body.appendChild(toast); }
    toast.textContent = label + " · " + action;
    toast.classList.add("on");
    clearTimeout(toastT);
    toastT = setTimeout(function () { toast.classList.remove("on"); }, 1600);
  }

  // Spieltaste: löst beim Berühren aus wie im normalen Panel. "click" käme erst beim Loslassen, fiele weg, sobald der
  // Finger beim Tippen etwas rutscht, und käme nur vom ersten Finger auf dem Glas. Klick ohne Zeiger = Tastatur.
  function tap(b, fn) {
    b.addEventListener("pointerdown", function (e) { if (!e.button && !b.disabled) fn(); });
    b.addEventListener("click", function (e) { if (!e.detail) fn(); });
  }

  // Demo-Menü: Szenario und Hersteller durchschalten (nur ohne Live-Daten)
  function demoMenu() {
    var btn = el("button", "mk-demo-btn", "Demo"), sheet = el("div", "mk-demo");
    btn.type = "button";
    btn.setAttribute("aria-expanded", "false");
    function row(title, items, pick, cur) {
      var r = el("div", "mk-row");
      r.appendChild(el("span", "mk-rt", title));
      items.forEach(function (it) {
        var b = el("button", "mk-chip" + (it.id === cur() ? " on" : ""), it.label);
        b.type = "button";
        b.addEventListener("click", function () {
          pick(it.id);
          Array.prototype.forEach.call(r.querySelectorAll(".mk-chip"), function (c) { c.classList.toggle("on", c === b); });
        });
        r.appendChild(b);
      });
      sheet.appendChild(r);
    }
    var curScen = "kampf", curMaker = "RSI";
    SCLive.on(function (v, info) { curScen = info.scenario; btn.textContent = info.live ? "Live" : "Demo";
      btn.classList.toggle("live", info.live); });
    row(T("Szenario"), Object.keys(SCLive.scenarios).map(function (k) { return { id: k, label: SCLive.scenarios[k].label }; }),
      function (id) { SCLive.demo(id); }, function () { return curScen; });
    if (document.documentElement.getAttribute("data-maker") !== "off") row(T("Hersteller"), Object.keys(SCLive.makers).map(function (k) { return { id: k, label: k }; }),
      function (id) { curMaker = id; SCLive.demoMaker(id); }, function () { return curMaker; });
    sheet.appendChild(el("p", "mk-note", T("Beispieldaten: Tipps senden nichts an das Spiel.")));
    btn.addEventListener("click", function () {
      var open = sheet.classList.toggle("on");
      btn.setAttribute("aria-expanded", String(open));
    });
    document.body.appendChild(sheet);
    document.body.appendChild(btn);
  }

  window.SCUI = { weapons: weapons, weaponsOut: weaponsOut, weaponList: weaponList, h2Left: h2Left, qfLeft: qfLeft, near: near, sink: sink, txt: txt, cls: cls, lvl: lvl, seg: seg, setSeg: setSeg, SHIP: SHIP, el: el, svg: svg, fmt: fmt, shield: shield, level: level, sent: sent, tap: tap, demoMenu: demoMenu };
})();
