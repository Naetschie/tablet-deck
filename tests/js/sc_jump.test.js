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

// Ende eines Sprungs: legs = [Zustand, frisch], danach v; die Anzeige (p) stand beim Tippen still
function end(legs, v) {
  const a = src.indexOf("    // ohne qt.state (Menü"), z = src.indexOf('    if (v["flight.gear"] !== p', a);
  const b = page(), said = [];
  assert.ok(a > 0 && z > a);
  Object.assign(b, { T: (x, y) => x.replace("{0}", y), F: { dist: (d) => d / 1e9 + " Gm" }, notify: (t, s) => said.push([t, s]), v });
  legs.forEach(([x, fresh]) => b.trackJump(x, fresh !== false));
  b.trackJump(v, true);
  b.p = Object.assign(go(30e9), { "qt.eta": 40 });
  vm.runInContext(src.slice(a, z), b);
  return said;
}
const leg = (dist, eta) => Object.assign(go(dist), { "qt.eta": eta });
const over = { "qt.state": "cooldown" };

test("Ende des Sprungs: angekommen oder abgebrochen", () => {
  assert.deepEqual(end([[leg(12e9, 30)], [leg(1e9, 2)]], over), [["Angekommen", "Crusader"]]);
  assert.deepEqual(end([[leg(12e9, 30)]], over), [["Sprung abgebrochen", "noch 12 Gm"]]);
  // Abbruch: Restzeit und Strecke verschwinden einen Frame vor dem Zustandswechsel
  assert.deepEqual(end([[leg(12e9, 30)], [go(null, null)]], over), [["Sprung abgebrochen", "noch 12 Gm"]]);
});

test("Ende des Sprungs: keine Meldung ohne sicheren Stand", () => {
  assert.deepEqual(end([[leg(12e9, 30)]], {}), []);                             // Spiel beendet
  assert.deepEqual(end([[leg(12e9, 30)], [leg(12e9, 30), false]], over), []);   // Ende lag in der Datenlücke
  assert.deepEqual(end([[go(null)]], over), []);                                // nie eine Restzeit gemeldet
});

test("Datenlücke mitten im Sprung: danach zählt wieder der frische Stand", () => {
  assert.deepEqual(end([[leg(12e9, 30)], [leg(12e9, 30), false], [leg(1e9, 2)]], over), [["Angekommen", "Crusader"]]);
});

test("neuer Sprung übernimmt nichts vom alten, Schwanken am Ziel ist kein neuer Sprung", () => {
  assert.deepEqual(end([[leg(12e9, 30)], [go(5e9, "Hurston")]], over), []);   // anderes Ziel, noch ohne Restzeit
  const b = page();
  b.trackJump(idle, true); b.trackJump(go(40e9), true); b.trackJump(go(100), true); b.trackJump(go(5000), true);
  assert.equal(b.jump.total, 40e9);
});

test("keine Variable heißt wie eine Funktion (sie würde sie überschreiben)", () => {
  // In einem Block ist das ein Syntaxfehler, direkt in einer Funktion nicht: Rumpf der Datei als Block kompilieren
  const check = (code) => new vm.Script("(function () { {" + code + "\n} });");
  assert.throws(() => check("var a = 1,\n  left=2; function left() {}"), SyntaxError);
  const dir = path.join(__dirname, "../../web/sc");
  for (const f of fs.readdirSync(dir).filter((x) => x.endsWith(".js"))) {
    const code = fs.readFileSync(path.join(dir, f), "utf8");
    const a = code.indexOf("(function () {"), z = code.lastIndexOf("})();");
    assert.ok(a >= 0 && z > a, f);
    assert.doesNotThrow(() => check(code.slice(a + 14, z)), f);
  }
});
