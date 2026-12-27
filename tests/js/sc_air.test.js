"use strict";
// Bodennähe und Sinkrate (web/sc/ui.js)
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const box = { window: {}, T: (x) => x, document: {} };
vm.createContext(box);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../web/sc/ui.js"), "utf8"), box);
const { near, sink } = box.window.SCUI;
const air = (o) => Object.assign({ "ship.type": "spaceship", "flight.landed": false, "flight.ralt": 180 }, o);

test("Bodennähe: nur in der Luft mit brauchbarer Höhe", () => {
  assert.equal(near(air()), true);
  assert.equal(near(air({ "flight.ralt": 0 })), true);
  for (const o of [{ "flight.landed": true }, { "flight.landed": undefined }, { "flight.ralt": null }, { "flight.ralt": 5.9e10 },
    { "ship.type": "ground" }, { "ship.type": "gravlev" }, { "pwr.plant": false }, { "pwr.engines": false }]) assert.equal(near(air(o)), false, JSON.stringify(o));
});

test("Sinkrate: Zeit bis zum Boden entscheidet", () => {
  const lvl = (r, vs) => sink(r, vs)[2];
  assert.equal(lvl(182, -6.4), "");        // 28 s
  assert.equal(lvl(60, -10), "warn");      // 6 s
  assert.equal(lvl(30, -10), "bad");       // 3 s
  assert.equal(lvl(3, -2), "");            // sanftes Aufsetzen
  assert.equal(lvl(3, 5), "");             // steigt
  assert.equal(lvl(-1, -8), "bad");        // Messpunkt schon unter dem Boden
  assert.deepEqual(Array.from(sink(100, 0.2)), [0, null, ""]);
  assert.deepEqual(Array.from(sink(100, null)), [null, null, ""]);
  assert.equal(Math.round(sink(182, -6.4)[1]), 28);
});
