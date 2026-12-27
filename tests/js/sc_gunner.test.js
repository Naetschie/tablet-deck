"use strict";
// Vom Geschütz zurück auf den Pilotensitz: Die Geschützseite (Buchstabentasten) darf nicht stehen bleiben.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

test("Geschütz -> Pilot im Scan- oder Tankmodus: Seite Flug; Kampf bleibt beim Scannen Kampf", () => {
  let ws;
  const w = { location: { search: "", protocol: "http:", host: "x" }, URLSearchParams, JSON, Math,
    document: { documentElement: { getAttribute: () => "off" } }, setInterval() {}, setTimeout() {},
    WebSocket: function () { ws = this; this.readyState = 1; this.send = () => {}; } };
  w.window = w;
  vm.createContext(w);
  for (const f of ["lib/i18n.js", "sc/live.js"]) vm.runInContext(fs.readFileSync(path.join(__dirname, "../../web", f), "utf8"), w);
  let ctx;
  w.SCLive.on((v, info) => { ctx = info.ctx; });
  const go = (role, op, more) => { ws.onmessage({ data: JSON.stringify({ t: "sc", status: "live",
    v: Object.assign({ "game.state": "in_game", "me.move": "seated", "me.role": role, "me.op": op }, more) }) }); return ctx; };
  for (const op of ["scanning", "refuel"]) {
    assert.equal(go("gunner", "combat"), "geschuetz");
    assert.equal(go("pilot", op), "flug");
  }
  assert.equal(go("pilot", "combat"), "kampf");
  assert.equal(go("pilot", "scanning"), "kampf");
});
