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
  for (const f of ["lib/i18n.js", "sc/live.js"]) vm.runInContext(fs.readFileSync(path.join(__dirname, "../../web", f), "utf8"), box);
  return { live: box.SCLive, ws: socks[0] };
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
