"use strict";
// Namen in web/sc/*.js: Eine Variable mit dem Namen einer Funktion überschreibt sie still, der Aufruf bricht dann ab.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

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
