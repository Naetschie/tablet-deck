"use strict";
// Meldung am Ende eines Quantumsprungs (events in web/sc/sc.js); das Ende selbst bestimmt der Hub (test_sc_jump.py).
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "../../web/sc/sc.js"), "utf8").replace(/\r\n/g, "\n");
const from = src.indexOf("  function events(v)"), to = src.indexOf("\n  }\n", from) + 5;

function run(...states) {
  const said = [], box = { prev: null, GEAR: {}, T: (x, y) => x.replace("{0}", y), F: { dist: (d) => d / 1e9 + " Gm" },
    notify: (t, s) => said.push(s ? t + " | " + s : t) };
  vm.createContext(box);
  vm.runInContext(src.slice(from, to), box);
  for (const s of states) { box.events(s); box.prev = s; }
  return said;
}
const fly = { "qt.state": "traveling" };
const end = (kind, o) => Object.assign({ "qt.state": "cooldown", "qt.end": kind, "qt.end_dest": "Crusader", "qt.end_dist": 12e9 }, o);

test("Ende: einmal melden, Text je nach Art", () => {
  assert.deepEqual(run(fly, end("arrived"), end("arrived"), { "qt.state": "idle" }), ["Angekommen | Crusader"]);
  assert.deepEqual(run(fly, end("aborted")), ["Sprung abgebrochen | noch 12 Gm"]);
  assert.deepEqual(run(fly, end("aborted", { "qt.end_dist": undefined })), ["Sprung abgebrochen"]);
});

test("Ende ohne Angabe vom Hub: keine Meldung", () => {
  assert.deepEqual(run(fly, { "qt.state": "cooldown" }), []);
  assert.deepEqual(run(end("arrived")), []);          // erster Stand überhaupt
});
