"use strict";
// Tests für die Seitenwahl von Cockpit Live (web/sc/live.js, SCLive.detect)
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function load() {   // live.js im Demo-Modus, ohne Browser und ohne Verbindung
  const w = { location: { search: "?demo=kampf", protocol: "http:", host: "x" }, URLSearchParams, JSON, Math,
    document: { documentElement: { getAttribute: () => "off" } },
    setInterval() {}, setTimeout() {}, WebSocket: function () {} };
  w.window = w;
  vm.createContext(w);
  vm.runInContext(fs.readFileSync(path.join(__dirname, "../../web/lib/i18n.js"), "utf8"), w);
  vm.runInContext(fs.readFileSync(path.join(__dirname, "../../web/sc/live.js"), "utf8"), w);
  return w.SCLive;
}
const S = load();
const nav = (o) => Object.assign({ "game.state": "in_game", "me.move": "seated", "me.role": "pilot", "me.op": "flight",
  "ship.type": "spaceship", "ship.mode": "navigation", "flight.gear": "retracted", "flight.landed": false }, o);

test("Flug und Start & Landung: Höhe mit Abstand zwischen Rein und Raus", () => {
  assert.equal(S.detect(nav({ "flight.ralt": 5000 }), "flug"), "flug");
  assert.equal(S.detect(nav({}), "landung"), "flug");                       // im All: kein Wert
  assert.equal(S.detect(nav({ "flight.ralt": 299 }), "flug"), "landung");
  assert.equal(S.detect(nav({ "flight.ralt": 450 }), "flug"), "flug");
  assert.equal(S.detect(nav({ "flight.ralt": 450 }), "landung"), "landung");
  assert.equal(S.detect(nav({ "flight.ralt": 601 }), "landung"), "flug");
});

test("Fahrwerk und gelandet gehen vor Kampf, tief fliegen in SCM nicht", () => {
  const scm = (o) => nav(Object.assign({ "ship.mode": "scm", "me.op": "combat" }, o));
  assert.equal(S.detect(scm({ "flight.ralt": 50 }), "kampf"), "kampf");
  assert.equal(S.detect(scm({ "flight.gear": "deploying" }), "kampf"), "landung");
  assert.equal(S.detect(scm({ "flight.landed": true }), "kampf"), "landung");
  assert.equal(S.detect(scm({ "flight.gear": undefined }), "kampf"), "kampf");   // Schiff ohne Fahrwerk
});

test("Quantum, zu Fuß, Geschütz, Bodenfahrzeug, Modi ohne eigene Seite", () => {
  assert.equal(S.detect(nav({ "me.op": "quantum_navigation" })), "quantum");
  assert.equal(S.detect(nav({ "qt.state": "traveling", "flight.ralt": 100 })), "quantum");
  assert.equal(S.detect(nav({ "me.move": "eva" })), "fuss");
  assert.equal(S.detect(nav({ "me.role": "gunner" })), "geschuetz");
  assert.equal(S.detect(nav({ "me.role": "gunner", "flight.gear": "deployed" })), "geschuetz");
  assert.equal(S.detect(nav({ "ship.type": "ground" })), "landung");
  assert.equal(S.detect(nav({ "me.op": "scanning" })), null);
  assert.equal(S.detect(nav({ "me.op": "mining" })), "mining");
  assert.equal(S.detect(nav({ "me.op": "salvage", "flight.landed": true })), "salvage");
  assert.equal(S.detect(nav({ "me.op": "mining", "ship.type": "ground" })), "mining");
  assert.equal(S.detect(nav({ "me.op": "mining", "me.role": "gunner" })), "mining");
  assert.equal(S.detect({ "game.state": "front_end" }), "standby");
});
