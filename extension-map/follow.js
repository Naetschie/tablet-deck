"use strict";
// Steuert mapfollow.js auf der Kartenseite, was am Tablet MapFollow.java macht: melden, dass die Karte steht, Position zeigen, einlesen.
(function () {
  var map = window.__tdMap, ready = false, scanning = false, again = false, takes = 0, last = null;
  if (!map) return;
  var MAX_TAKES = 2000;                                    // Einlesen: spätestens nach gut 8 min aufgeben

  function here(url) { try { return new URL(url).pathname.replace(/\/+$/, "") === location.pathname.replace(/\/+$/, ""); } catch (e) { return false; } }
  function say(m) {
    m.url = location.origin + location.pathname;
    postMessage({ fromMap: m }, location.origin);
  }
  function hello() {
    if (!ready) return;
    if (scanning) { again = true; map.abort(); }           // der Hub kennt den Anfang nicht mehr: von vorn
    else say({ t: "map_ready", hidden: document.hidden });
  }

  function take() {
    var s = map.take();
    if (++takes === MAX_TAKES) map.abort();                // räumt auf, danach kommt "done"
    if (s === "done" || takes > MAX_TAKES + 100) {
      scanning = false;
      if (again) { again = false; hello(); }
      return;
    }
    if (s !== "wait") say(JSON.parse(s));
    setTimeout(take, s === "wait" ? 250 : 20);
  }
  function scan(m) {
    if (!ready || scanning || document.hidden || !here(m.url)) return;
    takes = 0;
    scanning = map.scan(String(m.label), Math.max(0, Math.min(2, +m.fine || 0))) === true;
    if (scanning) take();
  }

  addEventListener("message", function (e) {
    var m = e.source === window && e.data && e.data.toMap;
    if (!m) return;
    if (m.t === "hello") hello();
    else if (m.t === "scan") scan(m);
    else if (m.t === "pos" && ready && here(m.url) && m.id !== last) {      // nach einem Neuverbinden nicht noch einmal springen
      last = m.id;
      map.show({ lng: m.lng, lat: m.lat, dir: m.dir, view: m.view, jump: true });
    }
  });
  // Verdeckt zeichnet der Browser die Karte nicht: Einlesen geht nur, solange sie zu sehen ist
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) hello(); else if (scanning) map.abort();
  });
  var wait = setInterval(function () {
    if (document.hidden || !map.ready()) return;
    clearInterval(wait);
    ready = true;
    hello();
  }, 500);
})();
