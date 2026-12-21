"use strict";
// loadLayout (web/sc/sc.js): Ein hängender Abruf der Tastenbelegung wird nach 8 s aufgegeben und wiederholt.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "../../web/sc/sc.js"), "utf8").replace(/\r\n/g, "\n");
const from = src.indexOf("  var ACT = {}, LABEL"), to = src.indexOf("\n  }\n", src.indexOf("function loadLayout", from)) + 5;
const tick = () => new Promise((r) => setImmediate(r));

test("hängender Abruf: Zeitlimit, neuer Versuch, Belegung da", async () => {
  const timers = [], answers = [() => new Promise(() => {}),
    () => Promise.resolve({ ok: true, json: () => ({ pages: [{ buttons: [{ id: "x", sc: "v_x", label: "X" }] }] }) })];
  let calls = 0;
  const box = { Promise, Error, PKEY: "a/b", setNoKey() {}, countPanels() {}, fetch: () => answers[calls++](),
    setTimeout: (fn, ms) => { const t = { fn, ms }; timers.push(t); return t; }, clearTimeout: (t) => { if (t) t.off = true; } };
  vm.createContext(box);
  vm.runInContext(src.slice(from, to), box);
  const fire = (ms) => { const t = timers.find((x) => x.ms === ms && !x.off); t.off = true; t.fn(); };
  box.loadLayout();
  box.loadLayout();                       // während des Abrufs: nur vorgemerkt
  assert.equal(calls, 1);
  fire(8000); await tick();
  assert.equal(box.loading, false);
  fire(3000); await tick();
  assert.equal(calls, 2);
  assert.equal(box.layoutOk, true);
  assert.equal(box.ACT.v_x, "x");
  assert.equal(timers.filter((x) => !x.off).length, 0);
});
