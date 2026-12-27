"use strict";
// Waffen einzeln (web/sc/ui.js): Zustand je Waffe und Kurzfassung für die Kachel „Waffen bereit“
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "../../web/sc/ui.js"), "utf8").replace(/\r\n/g, "\n");
const from = src.indexOf("  function weapons("), to = src.indexOf("  function weaponList(", from);
const box = { T: (s) => s };
vm.createContext(box);
vm.runInContext(src.slice(from, to), box);
const v = (...l) => ({ "wpn.list": l });

test("Zustand: kein Strom geht vor, Gruppe wird weitergegeben", () => {
  const r = JSON.parse(JSON.stringify(box.weapons(v(["A", true, true, true], ["B", true, false, false], ["", false, true, true]))));
  assert.deepEqual(r, [["A", "bereit", "ok", true], ["B", "nicht bereit", "no", false], ["Waffe", "kein Strom", "no bad", true]]);
});

test("Kachel in der Leiste zeigt die ausgefallene Waffe, sonst den Gimbal", () => {
  const strip = fs.readFileSync(path.join(__dirname, "../../web/sc/strip.js"), "utf8");
  const sub = /tap: "wpn", sub: (function \(v\) \{.*?\}) \}/.exec(strip)[1];
  const fn = vm.runInContext("(function (U) { return " + sub + "; })", box)({ weaponsOut: box.weaponsOut });
  assert.equal(fn({ "wpn.gimbals_locked": true, "wpn.list": [["A", true, true, true], ["B", true, false, true]] }), "B");
  assert.equal(fn({ "wpn.gimbals_locked": true, "wpn.list": [["A", true, true, true]] }), "Gimbal fest");
  assert.equal(fn({}), "");
});

test("Kachel: leer, eine, mehrere, alle, keine Daten", () => {
  const on = (n) => [n, true, true, true], off = (n) => [n, true, false, true];
  assert.equal(box.weaponsOut(v(on("A"), on("B"))), "");
  assert.equal(box.weaponsOut(v(on("A"), off("B"))), "B");
  assert.equal(box.weaponsOut(v(off("A"), on("B"), off("C"))), "A +1");
  assert.equal(box.weaponsOut(v(off("A"), off("B"))), "keine bereit");
  assert.equal(box.weaponsOut(v(off("A"))), "A");
  assert.equal(box.weaponsOut({}), "");
});
