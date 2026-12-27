"use strict";
// Quantumsprung (web/sc/sc.js): Streckenanteil nur, wenn die Seite den Beginn des Sprungs gesehen hat.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "../../web/sc/sc.js"), "utf8").replace(/\r\n/g, "\n");
const from = src.indexOf("  var jump = null"), to = src.indexOf("  // Unterwegs: Ankunftszeit", from);
function page() {
  const box = { Infinity, Math };
  vm.createContext(box);
  vm.runInContext(src.slice(from, to), box);
  return box;
}
const idle = { "qt.state": "aligning", "me.where": ["Stanton", "ArcCorp"] };
const go = (dist, dest) => ({ "qt.state": "traveling", "qt.dist": dist, "qt.dest": dest === undefined ? "Crusader" : dest });

test("Beginn gesehen: Anteil und Startort", () => {
  const b = page();
  b.trackJump(idle, true);
  b.trackJump(go(null, null), true);            // erster Frame noch ohne Ziel und Strecke
  assert.equal(b.jumpDone(go(null)), null);
  b.trackJump(go(40e9), true); b.trackJump(go(10e9), true);
  assert.equal(b.jumpDone(go(10e9)), 0.75);
  assert.equal(b.jump.from, "ArcCorp");
});

test("mitten im Sprung geöffnet: kein Anteil", () => {
  const b = page();
  b.trackJump(go(40e9), true); b.trackJump(go(10e9), true);
  assert.equal(b.jumpDone(go(10e9)), null);
});

test("Datenlücke im selben Sprung: Strecke bleibt", () => {
  const b = page();
  b.trackJump(idle, true); b.trackJump(go(40e9), true);
  b.trackJump(go(40e9), false); b.trackJump(go(20e9), true);
  assert.equal(b.jumpDone(go(20e9)), 0.5);
});

test("Datenlücke, danach ein anderer Sprung: kein Anteil", () => {
  for (const next of [go(50e9), go(5e9, "Hurston")]) {
    const b = page();
    b.trackJump(idle, true); b.trackJump(go(40e9), true);
    b.trackJump(go(40e9), false); b.trackJump(next, true);
    assert.equal(b.jumpDone(next), null);
  }
});

test("Strecke aus einem früheren Sprung gilt nicht weiter", () => {
  const b = page();
  b.trackJump(idle, true); b.trackJump(go(40e9), true); b.trackJump(idle, true); b.trackJump(go(8e9), true);
  assert.equal(b.jumpDone(go(4e9)), 0.5);
});

test("Ende des Sprungs: angekommen, abgebrochen oder ohne Meldung", () => {
  const a = src.indexOf("    // ohne qt.state (Menü"), z = src.indexOf('    if (v["flight.gear"] !== p', a);
  const end = (eta, v) => {
    const b = page(), said = [];
    Object.assign(b, { T: (x, y) => x.replace("{0}", y), F: { dist: (d) => d / 1e9 + " Gm" }, notify: (t, s) => said.push([t, s]), v });
    b.trackJump(Object.assign(go(12e9), { "qt.eta": eta }), true);
    b.p = Object.assign(go(30e9), { "qt.eta": 40 });       // Anzeige stand beim Tippen still
    vm.runInContext(src.slice(a, z), b);
    return said;
  };
  assert.deepEqual(end(2, { "qt.state": "cooldown" }), [["Angekommen", "Crusader"]]);
  assert.deepEqual(end(30, { "qt.state": "idle" }), [["Sprung abgebrochen", "noch 12 Gm"]]);
  assert.deepEqual(end(30, {}), []);
});
