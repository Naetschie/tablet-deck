"use strict";
// „Spiel wählen“ (web/lib/games.js): Ein Tipp im Reiter „Tasten-Panels“ öffnet die Tasten, sobald der Hub umgestellt hat.
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const DAYZ = { id: "dayz", name: "DayZ" }, ANNO = { id: "anno", name: "Anno" };
function load(side, lists) {
  const el = () => ({ kids: [], on: {}, style: {}, set textContent(t) { this.kids = []; this.text = t; }, get textContent() { return this.text; }, setAttribute() {}, remove() {},
    appendChild(k) { this.kids.push(k); }, addEventListener(n, f) { this.on[n] = f; } });
  const sent = [], went = [], body = el();
  const box = { console, JSON, location: { replace(u) { went.push(u); } }, localStorage: { getItem() { return null; }, setItem() {} },
    document: { documentElement: { getAttribute() { return "de"; } }, createElement: el, body }, T: (s) => s };
  box.window = box;
  vm.createContext(box);
  vm.runInContext(fs.readFileSync(path.join(__dirname, "../../web/lib/games.js"), "utf8"), box);
  let views = 0;
  box.Games.start({ send: (m) => sent.push(m), keys: side === "keys", view() { views++; } });
  box.Games.open();
  box.Games.on(Object.assign({ t: "view_list", now: "anno", running: null, keys: [DAYZ], saved: [ANNO, DAYZ], more: [], own: [], program: null }, lists));
  const grids = () => body.kids[0].kids.filter((k) => k.className === "games");
  const names = () => grids().map((g) => g.kids.map((b) => b.kids[1].text).join());
  const tabs = () => (body.kids[0].kids[0].kids.filter((k) => k.className === "sides")[0] || { kids: [] }).kids;
  const tap = (name) => grids()[0].kids.filter((b) => b.kids[1].text === name)[0].on.click();
  return { games: box.Games, sent, went, names, tabs, tap, body, views: () => views };
}

test("Zwei Reiter, offen ist der, aus dem man kommt", () => {
  const { names, tabs } = load("view");
  assert.deepEqual(tabs().map((b) => [b.text, b.className || ""]), [["Tasten-Panels", ""], ["Funktions-Panels", "on"]]);
  assert.deepEqual(names(), ["Anno,DayZ"]);
  tabs()[0].on.click();
  assert.deepEqual(names(), ["DayZ"]);
  assert.deepEqual(load("keys").names(), ["DayZ"]);
});

test("Gibt es nur eine Art, fallen die Reiter weg", () => {
  const wlan = load("view", { saved: [] }), plain = load("keys", { keys: [] });
  assert.deepEqual([wlan.tabs().length, wlan.names(), plain.tabs().length, plain.names()], [0, ["DayZ"], 0, ["Anno,DayZ"]]);
});

test("Tasten-Panels: erst umstellen, dann öffnen", () => {
  const { games, sent, went, tap, views } = load("keys");
  tap("DayZ");
  assert.equal(JSON.stringify(sent.at(-1)), '{"t":"view_set","game":"dayz"}');
  assert.deepEqual(went, []);
  assert.equal(games.on({ t: "view", view: DAYZ, game: null }), true);
  assert.deepEqual([went, views()], [["/?tasten=1"], 0]);
});

test("Funktions-Panels: dasselbe Spiel öffnet die Spiel-Ansicht", () => {
  const { games, went, tap, views } = load("view");
  tap("DayZ");
  assert.ok(!games.on({ t: "view", view: DAYZ, game: null }));
  assert.deepEqual([went, views()], [[], 1]);
});

test("Zuordnen: Spiele, die der Hub nicht erkennen kann, stehen nicht zur Wahl", () => {
  const { names, body } = load("view", { program: "x.exe", keys: [DAYZ, { id: "alt", name: "Alt", bare: true }], saved: [ANNO] });
  body.kids[0].kids.filter((k) => k.className === "row")[0].kids[1].on.click();
  assert.deepEqual(names(), ["Anno", "DayZ"]);
});

test("Neu verbunden oder Spiel gestartet: kein später Sprung", () => {
  for (const m of [{ t: "hello", view: null, game: null }, { t: "game", game: ANNO }]) {
    const { games, went, tap } = load("keys");
    tap("DayZ");
    games.on(m);
    assert.ok(!games.on({ t: "view", view: DAYZ, game: null }));
    assert.deepEqual(went, []);
  }
});
