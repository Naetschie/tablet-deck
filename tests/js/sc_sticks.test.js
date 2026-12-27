"use strict";
// Joystick-Hinweise im Fehlerspeicher (trackSticks in web/sc/sc.js); erkannt werden sie im Hub (test_joysticks.py).
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const src = fs.readFileSync(path.join(__dirname, "../../web/sc/sc.js"), "utf8").replace(/\r\n/g, "\n");
const from = src.indexOf("  function trackSticks(m)"), to = src.indexOf("\n  }\n", from) + 5;

test("Joystick fehlt: ein Eintrag, eine Meldung, danach weg", () => {
  const said = [], box = { faults: [], T: (x, y) => x.replace("{0}", y), clock: () => "12:00", renderLog() {}, redraw() {},
    notify: (t) => said.push(t) };
  vm.createContext(box);
  vm.runInContext(src.slice(from, to), box);
  const stick = { id: "a", name: "Stick", count: 1 };
  const got = (o) => box.trackSticks(Object.assign({ checked: true, new: false, missing: [], moved: [] }, o));
  got({ new: true, missing: [stick] });
  got({ missing: [stick] });          // Seite verbindet sich neu
  got({ checked: false });            // Hub neu gestartet, noch nicht geprüft
  assert.equal(box.faults.length, 1);
  assert.deepEqual(said, ["Joystick: Stick fehlt"]);
  got({});
  assert.equal(box.faults.length, 0);
  got({ new: true, moved: ["Stick", "Schubregler"] });
  assert.equal(box.faults.length, 1);
});

test("angemeldet wird erst, wenn alles angelegt ist (die Antwort kann sofort kommen)", () => {
  const at = src.indexOf("SCLive.onSticks(trackSticks)");
  for (const s of ["var faults =", "\n  buildBand();", "SCCol.build("]) assert.ok(src.indexOf(s) > 0 && src.indexOf(s) < at, s);
});
