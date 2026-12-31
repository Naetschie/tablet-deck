"use strict";
// Fenster am PC (bridge/pcview.py): Leiste wie am Tablet, die Seiten stehen in Rahmen. window.Deck ist hier, was am Tablet die
// Launcher-App bereitstellt (DeckJs.java). /ctl.js spricht damit unverändert mit dem Hub.
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var ICONS = { "/": "grid", "/stats/": "activity", maps: "map", browser: "globe" };
  var tiles = [], frames = {}, mode = "", colors = "", light = false, maps = { games: [] }, seen = null;
  function stored(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }

  function icon(id) {
    var ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), u = document.createElementNS(ns, "use");
    s.setAttribute("class", "ic");
    u.setAttribute("href", "/lib/icons.svg#" + id);
    s.appendChild(u);
    return s;
  }
  function tile(id) { return tiles.filter(function (t) { return t.id === id; })[0]; }
  function page(t) { return !!t && t.type === "web"; }

  // ---------------- Rahmen. Nur das Panel läuft im Hintergrund weiter, die übrigen Seiten beginnen beim nächsten Mal neu
  function frame(path, title) {
    var f = document.createElement("iframe");
    f.title = title;
    f.addEventListener("load", function () { dress(f); });
    f.src = path;
    return f;
  }
  function all() {
    return Object.keys(frames).map(function (id) { return frames[id]; }).concat([].slice.call($("pop").children));
  }
  function dress(f) { try { f.contentDocument.documentElement.classList.toggle("deck-light", light); } catch (e) {} }
  function drop(id) { frames[id].remove(); delete frames[id]; }

  function show(id) {
    var t = tile(id);
    if (!page(t)) return;
    sound(false);
    Object.keys(frames).forEach(function (k) {
      if (k !== id && tile(k) && tile(k).path === "/") frames[k].classList.add("away"); else if (k !== id) drop(k);
    });
    if (!frames[id]) $("stage").appendChild(frames[id] = frame(t.path, t.title || id));
    frames[id].classList.remove("away");
    var was = mode;
    mode = id;
    store("pc:mode", id);
    mark();
    if (was !== id && window.deckState) window.deckState(id);
  }

  // ---------------- Karten und Web öffnen einen normalen Browser-Tab. Mit der Erweiterung (extension-map/, nur in Edge) bekommt Map Genie
  // ein eigenes Fenster, das der Position im Spiel folgt: Es steht hinter toMap(), was am Tablet MapFollow.java ist
  function follows() { return document.documentElement.dataset.map === "1"; }
  function toMap(m) { if (follows()) window.postMessage({ toMap: m }, location.origin); }
  window.addEventListener("message", function (e) {
    if (e.source !== window || !e.data) return;
    if (e.data.mapHere) { draw(); toMap({ t: "hello" }); }      // Die Erweiterung kommt beim Start erst nach der Seite
    var m = e.data.fromMap;
    if (m && m.t === "map_mark") return teach();
    if (m && m.t === "map_ready") cross();                 // neue Kartenseite: Das Fadenkreuz fehlt dort noch
    if (m && window.deckMap) window.deckMap(JSON.stringify(m));
  });
  // Fadenkreuz im Kartenfenster. own: Karte des Spiels, dessen Zeichen man zeigen kann, meldet web/merken/ aus seinem Rahmen.
  // Vorher sagt dieses Fenster nichts, vielleicht hat ein zweites schon etwas gemeldet
  var own;
  window.deckMark = function (url) { if (url !== own) { own = url; cross(); } };
  function cross() {
    if (own === undefined) return;
    var css = getComputedStyle(document.documentElement);
    toMap({ t: "mark", on: !!own, url: own || "https://mapgenie.io/", label: T("Mein Zeichen zeigen"), back: css.getPropertyValue("--s1"), ink: css.getPropertyValue("--tx") });
  }
  function teach() {
    var t = tiles.filter(function (x) { return x.path === "/"; })[0];
    if (!t) return;
    show(t.id);
    try { frames[t.id].contentWindow.deckTeach(); } catch (e) {}      // lädt gerade oder zeigt Tasten
  }
  window.openMap = function (url) {
    if (follows() && /^https:\/\/(www\.)?mapgenie\.io\//.test(url)) toMap({ t: "open", url: url });
    else window.open(url, "_blank", "noopener");
  };
  function mapUrl() {
    if (seen && seen.game === maps.current) return seen.url;      // Karte, auf der man zuletzt war
    var g = maps.games.filter(function (x) { return x.id === maps.current; })[0];
    return g && g.maps && g.maps[0] ? g.maps[0].url : "https://mapgenie.io/";
  }
  function out(t) { if (t.type === "maps") window.openMap(mapUrl()); else window.open("/start/", "_blank", "noopener"); }

  function mark() {
    [].forEach.call($("tiles").children, function (b) {
      b.classList.toggle("on", b.dataset.id === mode);
      if (b.dataset.id === mode) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
    });
  }
  function draw() {
    $("tiles").textContent = "";
    tiles.forEach(function (t) {
      var b = document.createElement("button"), name = document.createElement("span");
      b.dataset.id = t.id;
      b.appendChild(icon(ICONS[t.path || t.type] || "monitor"));
      name.textContent = t.title || t.id;
      b.appendChild(name);
      if (!page(t)) {
        var o = document.createElement("span");
        o.className = "out";
        o.textContent = "↗";
        o.setAttribute("aria-hidden", "true");
        b.appendChild(o);
        b.title = follows() && t.type === "maps" ? T("Öffnet die Karte in einem eigenen Fenster") : T("Öffnet einen Browser-Tab");
      }
      b.addEventListener("click", function () { if (page(t)) show(t.id); else out(t); });
      $("tiles").appendChild(b);
    });
    mark();
  }

  // ---------------- Ton: kleines Feld über der Leiste
  function sound(on) {
    if (on === !$("pop").hidden) return;
    $("pop").hidden = $("back").hidden = !on;
    $("sound").classList.toggle("on", on);
    $("sound").setAttribute("aria-expanded", String(on));
    $("pop").textContent = "";
    if (on) $("pop").appendChild(frame("/ton/", T("Ton")));
  }
  $("sound").addEventListener("click", function () { sound($("pop").hidden); });
  $("back").addEventListener("click", function () { sound(false); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") sound(false); });

  function nothing() {}
  window.Deck = {
    pc: true,
    getMode: function () { return mode; },
    setStatus: function (ok) {
      $("link").classList.toggle("ok", ok);
      if (ok) toMap({ t: "hello" });                       // der Hub weiß nach einem Neustart nichts mehr von der Karte
      $("link").title = ok ? T("Verbunden") : T("Keine Verbindung zum Hub");
    },
    setTiles: function (json) {
      if (JSON.stringify(tiles) === json) return;            // nach jedem Neuverbinden dieselben
      var was = tiles;
      tiles = JSON.parse(json);
      Object.keys(frames).forEach(function (id) {            // Kachel weg oder zeigt auf etwas anderes
        var old = was.filter(function (t) { return t.id === id; })[0];
        if (!page(tile(id)) || !old || tile(id).path !== old.path) drop(id);
      });
      draw();
      var start = [mode, stored("pc:mode")].concat(tiles.filter(function (t) { return t.start; }).concat(tiles).map(function (t) { return t.id; }));
      show(start.filter(function (id) { return page(tile(id)); })[0]);
      var panel = tiles.filter(function (t) { return t.path === "/"; })[0];
      if (panel && !frames[panel.id]) {                      // läuft immer mit, auch wenn eine andere Seite beginnt: Es meldet das Fadenkreuz für die Karte
        $("stage").appendChild(frames[panel.id] = frame(panel.path, panel.title || panel.id));
        frames[panel.id].classList.add("away");
      }
    },
    setMode: show,
    home: function () { show((tiles.filter(function (t) { return page(t) && t.start; })[0] || tiles.filter(page)[0] || {}).id); },
    setMaps: function (json) { maps = JSON.parse(json); },
    mapPos: function (json) {
      var m = seen = JSON.parse(json);
      toMap({ t: "pos", id: m.id, url: m.url, lng: m.lng, lat: m.lat, dir: m.dir, view: m.view });
    },
    mapScan: function (url, fine) { toMap({ t: "scan", url: url, fine: fine, label: T("Karte wird einmalig eingelesen …") }); },
    setVolume: function (v, mute) {
      $("level").textContent = Math.round(v * 100) + " %";
      $("sound").querySelector("use").setAttribute("href", "/lib/icons.svg#" + (mute ? "mute" : "vol-up"));
    },
    setTheme: function (json) {                              // wie HomeActivity.themePage: offene Seiten umfärben, neue bekommen /lib/theme.css
      var first = !colors;
      if (json === colors) return;
      colors = json;
      var c = JSON.parse(json);
      [window].concat(all().map(function (f) { return f.contentWindow; })).forEach(function (w) {
        try {
          Object.keys(c).forEach(function (k) { if (/^[A-Za-z0-9-]+$/.test(k)) w.document.documentElement.style.setProperty("--" + k, c[k]); });
          if (!first && w !== window && w.deckTheme) w.deckTheme();
        } catch (e) {}
      });
      cross();
    },
    setLight: function (on) {
      light = on;
      document.documentElement.classList.toggle("deck-light", on);
      all().forEach(dress);
    },
    setLang: function (lang) { if (lang !== T.lang) location.reload(); },
    reload: function () { location.reload(); },
    openUrl: nothing, setWlan: nothing, power: nothing                // betreffen nur ein Tablet
  };
})();
