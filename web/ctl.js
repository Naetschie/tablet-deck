"use strict";
(function () {
  var Deck = window.Deck, ws = null, lastPong = 0, webVer = null;
  if (!Deck) { document.body.textContent = T("Nur im Tablet-Launcher sinnvoll."); return; }

  function send(o) { if (ws && ws.readyState === 1) ws.send(JSON.stringify(o)); }

  // vom Launcher aufgerufen, wenn sich der Modus ändert
  window.deckState = function (mode) { send({ t: "state", mode: mode, say: true }); };
  // vom Launcher: Light-Modus aus dem Hinweis der Karten-Kachel für dieses Gerät merken lassen
  window.deckLight = function (on) { send({ t: "light_set", on: !!on }); };
  // vom Launcher: Web-Kachel hat eine Seite geladen (Verlauf am PC)
  window.deckVisited = function (url, title) { send({ t: "visited", url: String(url), title: String(title || "") }); };

  // vom Launcher: Karte bereit bzw. Vergleichsbild (Text der fremden Seite - der Hub prüft ihn)
  window.deckMap = function (json) {
    var m;
    try { m = JSON.parse(json); } catch (e) { return; }
    if (m && /^map_(ready|shot|scanned|missing|pick|found|closed)$/.test(m.t)) send(m);
  };

  // vom Launcher: Kamera-Knopf in der Leiste (Headtracking)
  window.deckCamera = function (on) { send({ t: "camera", on: !!on }); };

  // Ansagen von Cockpit Live (bridge/voice.py): eine neue unterbricht die laufende
  var voice = null;
  function say(id, gain) {
    if (voice) voice.pause();
    voice = new Audio("/sc/voice/" + id + ".wav");
    voice.volume = Math.max(0, Math.min(1, +gain || 0));
    var p = voice.play();
    if (p && p.catch) p.catch(function () {});   // unterbrochen, bevor sie anlief
  }

  function connect() {
    ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/ctl");
    ws.onopen = function () { lastPong = Date.now(); Deck.setStatus(true); send({ t: "state", mode: Deck.getMode(), say: true }); };
    ws.onmessage = function (ev) {
      lastPong = Date.now();
      var m;
      try { m = JSON.parse(ev.data); } catch (e) { return; }
      if (m.t === "tiles" && Array.isArray(m.tiles)) Deck.setTiles(JSON.stringify(m.tiles));
      else if (m.t === "mode" && typeof m.mode === "string") Deck.setMode(m.mode);
      else if (m.t === "open" && typeof m.url === "string") Deck.openUrl(m.url);
      else if (m.t === "maps" && Array.isArray(m.games) && Deck.setMaps) Deck.setMaps(JSON.stringify(m));
      else if (m.t === "map_state" && m.games && Deck.mapState) Deck.mapState(JSON.stringify(m.games));
      else if (m.t === "map_show" && typeof m.game === "string" && typeof m.url === "string" && Deck.showMap) Deck.showMap(m.game, m.url);
      else if (m.t === "map_pos" && typeof m.url === "string" && Deck.mapPos) Deck.mapPos(JSON.stringify(m));
      else if (m.t === "panel_map" && Deck.panelMap) Deck.panelMap(JSON.stringify(m));
      else if (m.t === "map_pins" && Array.isArray(m.pins) && Deck.mapPins) Deck.mapPins(JSON.stringify(m));
      else if (m.t === "map_find" && Deck.mapFind) Deck.mapFind(JSON.stringify(m.find || null));
      else if (m.t === "map_go" && typeof m.url === "string" && Deck.mapGo) Deck.mapGo(JSON.stringify(m));
      else if (m.t === "map_open" && typeof m.game === "string" && typeof m.url === "string" && Deck.mapOpen) Deck.mapOpen(m.game, m.url);
      else if (m.t === "map_scan" && typeof m.url === "string" && Deck.mapScan) Deck.mapScan(m.url, +m.fine || 0);
      else if (m.t === "wlan" && Array.isArray(m.hosts)) Deck.setWlan(JSON.stringify(m));
      else if (m.t === "power" && typeof m.action === "string") Deck.power(m.action);
      else if (m.t === "tablet_mode" && typeof m.mode === "string" && Deck.setTabletMode) Deck.setTabletMode(m.mode);
      else if (m.t === "rotation" && typeof m.r === "number" && Deck.setRotation) Deck.setRotation(m.r);
      else if (m.t === "light" && typeof m.on === "boolean" && Deck.setLight) Deck.setLight(m.on);
      else if (m.t === "volume" && typeof m.v === "number" && Deck.setVolume) Deck.setVolume(m.v, !!m.mute);
      else if (m.t === "theme" && m.colors && Deck.setTheme) Deck.setTheme(JSON.stringify(m.colors));
      else if (m.t === "camera" && typeof m.state === "string" && Deck.setCamera) Deck.setCamera(JSON.stringify(m));
      else if (m.t === "lang" && typeof m.lang === "string" && Deck.setLang) Deck.setLang(m.lang);
      else if (m.t === "web") { if (webVer && m.v !== webVer) location.reload(); webVer = m.v; }
      else if (m.t === "say" && /^[a-z]+(\.\d+)?$/.test(m.id)) say(m.id, m.gain);
      else if (m.t === "reload") Deck.reload();
      else if (m.t === "home") Deck.home();
    };
    ws.onclose = function () { Deck.setStatus(false); setTimeout(connect, 1000); };
    ws.onerror = function () { try { ws.close(); } catch (e) {} };
  }
  // tote Verbindung erkennen (Kabel ab, Bridge weg)
  setInterval(function () {
    if (!ws || ws.readyState !== 1) return;
    send({ t: "ping" });
    if (!Deck.pc && Date.now() - lastPong > 6000) ws.close();      // am PC (web/pc/) bremst der Browser verdeckte Fenster, dafür kann dort kein Kabel abgehen
  }, 2000);
  connect();
})();
