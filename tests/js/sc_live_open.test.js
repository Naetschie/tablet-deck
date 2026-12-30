"use strict";
// SCLive.onOpen (web/sc/live.js): Wer sich erst anmeldet, wenn die Verbindung schon steht, wird sofort aufgerufen.
// Sonst lädt sc.js seine Tastenbelegung nie ("Panel lädt noch").
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function load() {
  const socks = [];
  function WebSocket() { this.readyState = 0; this.sent = []; socks.push(this); }
  WebSocket.prototype.send = function (d) { this.sent.push(d); };
  const el = () => ({ style: {}, setAttribute() {}, getAttribute() { return "off"; }, appendChild() {}, classList: { add() {}, remove() {}, toggle() {} } });
  const box = { WebSocket, URLSearchParams, JSON, Math, console, setTimeout() {}, clearTimeout() {}, setInterval() {},
    location: { search: "", protocol: "http:", host: "x" }, localStorage: { getItem() { return null; }, setItem() {} },
    document: { documentElement: el(), head: el(), createElement: el, getElementById: el, querySelector: el, addEventListener() {} } };
  box.window = box;
  vm.createContext(box);
  for (const f of ["lib/i18n.js", "lib/note.js", "lib/games.js", "sc/live.js"]) vm.runInContext(fs.readFileSync(path.join(__dirname, "../../web", f), "utf8"), box);
  return { live: box.SCLive, ws: socks[0], box };
}

test("Anmeldung vor und nach dem Verbinden", () => {
  const { live, ws } = load();
  let early = 0, late = 0;
  live.onOpen(() => early++);
  assert.equal(early, 0);
  ws.readyState = 1;
  ws.onopen();
  assert.equal(early, 1);
  live.onOpen(() => late++);
  assert.equal(late, 1);
});

test("Am Tablet gewähltes Spiel geht vor, auch wenn ein anderes läuft", () => {
  const sc = { id: "star-citizen", name: "Star Citizen", panels: [{}] }, other = { id: "anno", name: "Anno", panels: [] };
  const goes = (m, keep = true) => {
    const { ws, box } = load();
    if (m.t !== "hello") ws.onmessage({ data: JSON.stringify({ t: "hello", keep }) });
    ws.onmessage({ data: JSON.stringify(Object.assign({ keep, game: null, view: null, last: null }, m)) });
    return box.location.href || "bleibt";
  };
  assert.equal(goes({ t: "hello", view: sc, last: other }), "bleibt");
  assert.equal(goes({ t: "hello", last: other }), "/");
  assert.equal(goes({ t: "view", view: other }), "/");
  assert.equal(goes({ t: "view", last: sc }), "bleibt");
  assert.equal(goes({ t: "game", game: other }), "/");
  assert.equal(goes({ t: "view", view: other }, false), "bleibt");           // im WLAN gesperrt: ohne Tasten-Panels gibt es dort nichts
});
