"use strict";
// Flight Ready (web/sc/sc.js): im Spiel nur bei Strom aus wirksam, sonst schaltet der Knopf die Triebwerke ein - nie aus.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "../../web/sc/sc.js"), "utf8").replace(/\r\n/g, "\n");
const from = src.indexOf("  function readyAction"), to = src.indexOf("  function key(k, v)", from);

function page(v, info) {
  const box = { sent: [], said: [], now: 10000, poweredAt: {}, LOCK_MS: 4000, lastState: v && [v, info || { live: true }], T: (x) => x };
  box.performance = { now: () => box.now };
  box.U = { sent: (label, text) => box.said.push(text) };
  box.fire = (label, act) => { if (box.offline) return; box.sent.push(act); return true; };
  vm.createContext(box);
  vm.runInContext(src.slice(from, to), box);
  return box;
}
const st = (plant, engines) => ({ "pwr.plant": plant, "pwr.engines": engines });

test("Strom aus: echtes Flight Ready, danach Einzelschalter gesperrt", () => {
  const b = page(st(false, false));
  b.flightReady();
  assert.deepEqual(b.sent, ["v_flightready"]);
  assert.equal(b.poweredAt.v_power_toggle, 10000);
  assert.equal(b.poweredAt.v_power_toggle_thrusters, 10000);
});

test("Strom an, Triebwerke aus: Triebwerke, Doppeltipp schaltet nicht wieder aus", () => {
  const b = page(st(true, false));
  b.flightReady(); b.now += 3500; b.flightReady();   // Stand steht bis zu 3 s still und gilt noch als live
  assert.deepEqual(b.sent, ["v_power_toggle_thrusters"]);
  assert.deepEqual(b.said, ["schon gesendet"]);
});

test("alles an: nichts senden", () => {
  const b = page(st(true, true));
  b.flightReady();
  assert.deepEqual(b.sent, []);
  assert.deepEqual(b.said, ["läuft schon"]);
});

test("Zustand unbekannt oder veraltet: echtes Flight Ready", () => {
  for (const b of [page(null), page({}), page(st(true, false), { live: false })]) {
    b.flightReady();
    assert.deepEqual(b.sent, ["v_flightready"]);
  }
});

test("Einzelschalter gerade benutzt: nichts nachschieben", () => {
  const b = page(st(true, false)), c = page(st(false, false));
  b.poweredAt.v_power_toggle_thrusters = c.poweredAt.v_power_toggle = 9000;
  b.flightReady(); c.flightReady();
  assert.deepEqual([b.sent, c.sent], [[], []]);
});

test("Anzeige und Aktion nehmen denselben Stand", () => {
  assert.equal((src.match(/readyAction\(readyState\(\)\)/g) || []).length, 3);
  assert.equal(page(st(true, false), { live: false }).readyAction({}), "v_flightready");
});

test("nicht gesendet: keine Sperre", () => {
  const b = page(st(true, false));
  b.offline = true; b.flightReady();
  b.offline = false; b.flightReady();
  assert.deepEqual(b.sent, ["v_power_toggle_thrusters"]);
});
