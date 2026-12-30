"use strict";
// Steuert mapfollow.js auf der Kartenseite, was am Tablet MapFollow.java macht: melden, dass die Karte steht, Position zeigen, einlesen.
(function () {
  var map = window.__tdMap, ready = false, scanning = false, again = false, takes = 0, last = null;
  if (!map) return;
  var MAX_TAKES = 2000;                                    // Einlesen: spätestens nach gut 8 min aufgeben

  function here(url) { try { return new URL(url).pathname.replace(/\/+$/, "") === location.pathname.replace(/\/+$/, ""); } catch (e) { return false; } }
  function say(m) { postMessage({ fromMap: m }, location.origin); }      // die Adresse setzt relay.js
  function there() { say({ t: "map_ready", hidden: document.hidden }); }
  function hello() {
    if (!ready) return;
    if (!scanning) return there();
    again = true;                                          // der Hub kennt den Anfang nicht mehr, oder das Fenster ist verdeckt: von vorn
    map.abort();
    if (document.hidden) there();                          // gleich sagen, sonst zählt der Hub es als vergeblichen Versuch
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
    if (!ready || scanning || !here(m.url)) return;
    if (document.hidden) return there();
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
  document.addEventListener("visibilitychange", function () { if (!document.hidden || scanning) hello(); });
  var wait = setInterval(function () {
    if (document.hidden || !map.ready()) return;
    clearInterval(wait);
    ready = true;
    hello();
  }, 500);
})();
