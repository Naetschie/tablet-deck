// "Tablet springt mit": Hilfen für die Kartenseite von Map Genie (MapLibre). Läuft nur in der Karten-Kachel, wird von
// MapFollow.java eingefügt und per evaluateJavascript abgefragt - die fremde Seite bekommt keine Schnittstelle zur App.
(function () {
  "use strict";
  if (!/(^|[.])mapgenie[.]io$/.test(location.hostname) || window.__tdMap) return;
  var map = null, out = [], busy = false, stopped = false, dot = null, at = null;
  var MAX_SHOTS = 40, W = 1152, H = 768;

  // Das Kartenobjekt liegt unter wechselndem Namen an window: am Verhalten erkennen
  function find() {
    if (map) return map;
    Object.getOwnPropertyNames(window).some(function (k) {
      try {
        var v = window[k];
        if (v && v !== window && typeof v === "object" && typeof v.getCenter === "function" &&
            typeof v.project === "function" && typeof v.jumpTo === "function" && typeof v.getCanvas === "function") {
          map = v;
          return true;
        }
      } catch (e) { /* gesperrte Eigenschaft */ }
      return false;
    });
    return map;
  }

  function mercator(lat) { return Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360)) * 180 / Math.PI; }

  function start() {
    var c = (window.mapData && window.mapData.mapConfig) || {};
    var here = map.getCenter();
    return {
      lng: isFinite(parseFloat(c.start_lng)) ? parseFloat(c.start_lng) : here.lng,
      lat: isFinite(parseFloat(c.start_lat)) ? parseFloat(c.start_lat) : here.lat,
      zoom: isFinite(parseFloat(c.initial_zoom)) ? parseFloat(c.initial_zoom) : map.getZoom()
    };
  }

  // Ausschnitt W x H (CSS-Pixel) um die Bildmitte; im selben Takt wie das Zeichnen, sonst ist die Fläche leer
  function shot(done) {
    var over = false;
    function grab() {
      if (over) return;
      over = true;
      try {
        var c = map.getCanvas(), cw = c.clientWidth, ch = c.clientHeight, k = c.width / cw;
        var w = Math.min(W, cw), h = Math.min(H, ch), x = (cw - w) / 2, y = (ch - h) / 2;
        var p = document.createElement("canvas");
        p.width = w; p.height = h;
        var g = p.getContext("2d");
        g.drawImage(c, x * k, y * k, w * k, h * k, 0, 0, w, h);
        var d = g.getImageData(0, 0, w, h).data, lit = 0, all = 0;
        for (var i = 0; i < d.length; i += 4 * 97) { all++; if (d[i] + d[i + 1] + d[i + 2] > 60) lit++; }
        var a = map.unproject([x, y]), b = map.unproject([x + w, y + h]);
        done({ img: p.toDataURL("image/jpeg", 0.8).split(",")[1], lit: lit / all, w: w, h: h,
               x0: a.lng, y0: mercator(a.lat), x1: b.lng, y1: mercator(b.lat) });
      } catch (e) { done({ err: String(e) }); }
    }
    function idle() {
      if (over) return;
      map.once("render", grab);
      map.triggerRepaint();
    }
    map.once("idle", idle);          // alle Kartenbilder sind geladen und gezeichnet
    map.triggerRepaint();
    // Lädt etwas nicht, lieber gar kein Vergleichsbild als eines mit Löchern
    setTimeout(function () { if (!over) { over = true; map.off("idle", idle); done({ err: "keine Zeichnung" }); } }, 15000);
  }

  // Ganze Karte ohne Markierungen aufnehmen: von der Startansicht aus Feld für Feld, solange etwas zu sehen ist.
  // Danach Ausschnitt und Ebenen wie vorher.
  function scan(label) {
    if (busy || !find()) return false;
    busy = true;
    stopped = false;
    out = [];
    var was = { center: map.getCenter(), zoom: map.getZoom(), bearing: map.getBearing(), pitch: map.getPitch() };
    var hidden = [], s = start(), note = document.createElement("div");
    var cover = document.createElement("div");   // hält Finger fern: Drehen oder Schieben verfälscht die Koordinaten
    cover.style.cssText = "position:absolute;inset:0;z-index:98";
    map.getContainer().appendChild(cover);
    note.style.cssText = "position:absolute;left:50%;bottom:24px;transform:translateX(-50%);z-index:99;padding:10px 18px;" +
      "border-radius:14px;background:rgba(14,17,20,.92);color:#e8edf2;font:15px sans-serif;pointer-events:none";
    note.textContent = label;
    map.getContainer().appendChild(note);
    if (dot) dot.style.display = "none";
    var todo = [[0, 0]], seen = { "0,0": 1 }, n = 0, size = null;
    function end(err) {
      hidden.forEach(function (x) { try { map.setLayoutProperty(x[0], "visibility", x[1] || "visible"); } catch (e) { /* Ebene weg */ } });
      map.jumpTo(was);
      note.remove();
      cover.remove();
      if (dot) dot.style.display = "";
      if (stopped) out = [];
      else out.push({ t: "map_scanned", n: n, err: err || "", cut: !err && todo.length > 0 });
      busy = false;
    }
    function next() { try { step(); } catch (e) { end(String(e)); } }
    function step() {
      if (stopped) return end("abgebrochen");
      if (!todo.length || n >= MAX_SHOTS) return end();
      var f = todo.shift();
      map.jumpTo({ center: [s.lng, s.lat], zoom: s.zoom, bearing: 0, pitch: 0 });
      if (size) {
        var c = map.getCanvas();
        map.jumpTo({ center: map.unproject([c.clientWidth / 2 + f[0] * size[0], c.clientHeight / 2 + f[1] * size[1]]) });
      }
      shot(function (r) {
        if (r.err) return end(r.err);
        size = [r.w, r.h];
        if (r.lit < 0.04) return next();
        n++;
        note.textContent = label + " " + n;
        r.t = "map_shot"; r.n = n;
        delete r.lit;
        out.push(r);
        [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) {
          var g = [f[0] + d[0], f[1] + d[1]], k = g.join(",");
          if (!seen[k]) { seen[k] = 1; todo.push(g); }
        });
        next();
      });
    }
    try {
      map.getStyle().layers.forEach(function (l) {
        if (l.type === "raster" || l.type === "background") return;
        hidden.push([l.id, map.getLayoutProperty(l.id, "visibility")]);
        map.setLayoutProperty(l.id, "visibility", "none");
      });
    } catch (e) { end(String(e)); return true; }
    next();
    return true;
  }

  function place() {
    if (!dot || !at) return;
    var p = map.project([at.lng, at.lat]);
    dot.style.transform = "translate(" + p.x + "px," + p.y + "px)";
  }

  // Eigene Position zeigen; jump: Karte dorthin setzen (Zoom bleibt, außer die Karte ist weit herausgezoomt)
  function show(o) {
    if (!find()) return false;
    if (o.view) {                    // nur der Ausschnitt ist bekannt, nicht die eigene Position
      if (dot) dot.style.display = "none";
      at = null;
      if (!busy) map.jumpTo({ center: [+o.lng, +o.lat], zoom: Math.max(map.getZoom(), start().zoom) });
      return true;
    }
    at = { lng: +o.lng, lat: +o.lat };
    if (!dot) {
      dot = document.createElement("div");
      dot.style.cssText = "position:absolute;left:0;top:0;width:0;height:0;z-index:5;pointer-events:none";
      dot.innerHTML = '<svg width="64" height="64" viewBox="-32 -32 64 64" style="position:absolute;left:-32px;top:-32px;overflow:visible">' +
        '<path d="M0 -31 L9 -17 L-9 -17 Z" fill="#ff2bd6" stroke="#fff" stroke-width="2" stroke-linejoin="round"/>' +
        '<circle r="13" fill="#ff2bd6" stroke="#fff" stroke-width="3"/><circle r="4" fill="#fff"/></svg>';
      map.getContainer().appendChild(dot);
      map.on("move", place);
      map.on("resize", place);
    }
    if (!busy) dot.style.display = "";
    var arrow = dot.querySelector("path"), has = typeof o.dir === "number";
    arrow.style.display = has ? "" : "none";
    if (has) arrow.setAttribute("transform", "rotate(" + o.dir + ")");
    if (o.jump && !busy) map.jumpTo({ center: [at.lng, at.lat], zoom: Math.max(map.getZoom(), start().zoom) });
    place();
    return true;
  }

  window.__tdMap = {
    ready: function () { return !!(find() && map.loaded()); },
    scan: scan,
    show: show,
    abort: function () { stopped = true; },
    take: function () { return out.length ? JSON.stringify(out.shift()) : busy ? "wait" : "done"; }
  };
})();
