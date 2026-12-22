"use strict";
// Spieltasten von Cockpit Live (web/sc/ui.js, tap): beim Berühren auslösen, genau einmal je Tipp, mit jedem Finger.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const read = (f) => fs.readFileSync(path.join(__dirname, "../../web/sc", f), "utf8").replace(/\r\n/g, "\n");
const src = read("ui.js");
const from = src.indexOf("  function tap("), to = src.indexOf("  // Demo-Menü", from);
const box = {};
vm.createContext(box);
vm.runInContext(src.slice(from, to), box);

function button() {
  const on = {}, b = { n: 0, addEventListener: (t, f) => { on[t] = f; }, fire: (t, e) => on[t] && on[t](e) };
  box.tap(b, () => { b.n++; });
  return b;
}

test("löst beim Berühren aus, der folgende Klick nicht noch einmal", () => {
  const b = button();
  b.fire("pointerdown", { button: 0 });
  assert.equal(b.n, 1);
  b.fire("click", { detail: 1 });
  assert.equal(b.n, 1);
});

test("zweiter Finger löst auch aus (für ihn gibt es keinen Klick)", () => {
  const b = button();
  b.fire("pointerdown", { button: 0, isPrimary: false });
  assert.equal(b.n, 1);
});

test("Tastatur (Klick ohne Zeiger) ja; rechte Maustaste und gesperrte Taste nein", () => {
  const b = button();
  b.fire("click", { detail: 0 });
  assert.equal(b.n, 1);
  b.fire("pointerdown", { button: 2 });
  b.disabled = true;
  b.fire("pointerdown", { button: 0 });
  assert.equal(b.n, 1);
});

function clicks(code) {   // vollständige Klick-Listener, auch mehrzeilige (bis zur schließenden Klammer)
  return code.split('addEventListener("click",').slice(1).map((rest) => {
    let depth = 1, i = 0;
    for (; depth && i < rest.length; i++) depth += rest[i] === "(" ? 1 : rest[i] === ")" ? -1 : 0;
    return rest.slice(0, i);
  });
}
const PLAYS = /\b(fire|latch|unlatch|flightReady)\b/;

test("keine Spieltaste hängt am Klick", () => {
  assert.ok(PLAYS.test(clicks('b.addEventListener("click", function () {\n  if (x()) return;\n  fire(a);\n});')[0]), "mehrzeilig erkannt");
  for (const f of ["sc.js", "column.js", "strip.js"])
    for (const c of clicks(read(f))) assert.doesNotMatch(c, PLAYS, f);
});
