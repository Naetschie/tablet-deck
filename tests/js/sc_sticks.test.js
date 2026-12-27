"use strict";
// Joystick-Hinweise im Fehlerspeicher (trackSticks in web/sc/sc.js); erkannt werden sie im Hub (test_joysticks.py).
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "../../web/sc/sc.js"), "utf8").replace(/\r\n/g, "\n");
const from = src.indexOf("  function trackSticks(m)"), to = src.indexOf("\n  }\n", from) + 5;

test("Joystick fehlt: ein Eintrag, eine Meldung, danach behoben", () => {
  const said = [], box = { faults: [], T: (x, y) => x.replace("{0}", y), clock: () => "12:00", renderLog() {}, redraw() {},
    notify: (t) => said.push(t) };
  vm.createContext(box);
  vm.runInContext(src.slice(from, to), box);
  const stick = { id: "a", name: "Stick", count: 1 };
  box.trackSticks({ new: true, missing: [stick], moved: [] });
  box.trackSticks({ new: false, missing: [stick], moved: [] });          // Seite verbindet sich neu
  assert.equal(box.faults.length, 1);
  assert.deepEqual(said, ["Joystick: Stick fehlt"]);
  box.trackSticks({ new: false, missing: [], moved: [] });
  assert.equal(box.faults[0].active, false);
  box.trackSticks({ new: true, missing: [], moved: ["Stick", "Schubregler"] });
  assert.equal(box.faults.filter((f) => f.active).length, 1);
});
