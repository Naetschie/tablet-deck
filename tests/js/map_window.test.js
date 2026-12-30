"use strict";
// Kartenfenster am PC (extension-map/): follow.js in der Kartenseite, background.js dazwischen.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const read = (f) => fs.readFileSync(path.join(__dirname, "../../extension-map", f), "utf8");
const U = "https://mapgenie.io/spiel/maps/";
const tick = () => new Promise((r) => setTimeout(r, 5));

function page() {
  const on = {}, timers = [], out = [], log = [], doc = { hidden: false, addEventListener: (t, f) => { on[t] = f; } };
  const map = { ready: () => true, abort: () => log.push("abort"), scan: () => { log.push("scan"); return true; }, take: () => "wait", show: (o) => log.push(o) };
  const box = { __tdMap: map, document: doc, URL, location: new URL(U + "a"), postMessage: (m) => out.push(m.fromMap), addEventListener: (t, f) => { on[t] = f; },
    setInterval: (f) => { timers.push(f); }, clearInterval() {}, setTimeout: (f) => { timers.push(f); } };
  box.window = box;
  vm.runInNewContext(read("follow.js"), box);
  const source = vm.runInContext("window", box);
  return { out, log, map, doc, tell: (m) => on.message({ source, data: { toMap: m } }), run: () => timers.splice(0).forEach((f) => f()),
    hide: (h) => { doc.hidden = h; on.visibilitychange(); } };
}

test("Position nur für diese Karte und jede nur einmal", () => {
  const p = page();
  p.run();
  assert.deepEqual(p.out.map((m) => [m.t, m.hidden]), [["map_ready", false]]);
  [[1, "a"], [1, "a"], [2, "b"], [3, "a"]].forEach(([id, k]) => p.tell({ t: "pos", id, url: U + k, lng: id, lat: 0 }));
  assert.deepEqual(p.log.map((o) => o.lng), [1, 3]);
});

test("beim Einlesen verdeckt: sofort melden, danach von vorn", () => {
  const p = page();
  p.run();
  p.tell({ t: "scan", url: U + "a", label: "x" });
  p.hide(true);
  assert.deepEqual(p.log, ["scan", "abort"]);
  assert.deepEqual(p.out.map((m) => m.hidden), [false, true]);
  p.map.take = () => "done";
  p.run();
  p.hide(false);
  assert.equal(p.out.at(-1).hidden, false);
});

test("verdeckt liest sie nichts ein und sagt es", () => {
  const p = page();
  p.run();
  p.doc.hidden = true;
  p.tell({ t: "scan", url: U + "a", label: "x" });
  assert.deepEqual(p.log, []);
  assert.equal(p.out.at(-1).hidden, true);
});

// popup: Adresse des Kartenfensters (null: keins); tab 1 ist die Übersicht, 7 das Kartenfenster
function back(popup, pending) {
  const did = [], injected = [], on = {}, ev = (n) => ({ addListener: (f) => { on[n] = f; } });
  vm.runInNewContext(read("background.js"), { URL, chrome: {
    runtime: { onMessage: ev("message") }, scripting: { executeScript: async (o) => { injected.push([o.target.tabId, ...o.files]); } },
    windows: { getAll: async () => (popup ? [{ tabs: [{ id: 7, windowId: 3, url: popup, pendingUrl: pending }] }] : []), create: async (o) => { did.push(["create", o.url]); }, update: async (id) => { did.push(["focus", id]); } },
    tabs: { onRemoved: ev("removed"), onUpdated: ev("updated"), query: async () => [{ id: 1 }], update: async (id, o) => { did.push(["go", id, o.url]); }, sendMessage: async (id, m) => { did.push(["send", id, m.t]); } } } });
  return { did, injected, pc: async (m) => { on.message(m, { origin: "http://127.0.0.1:8765", tab: { id: 1 } }); await tick(); return did; },
    map: async (m, id) => { on.message(m, { origin: "https://mapgenie.io", tab: { id } }); await tick(); return did; }, gone: async () => { on.removed(); await tick(); return did; },
    loaded: async (status) => { on.updated(5, { status }); await tick(); return did; } };
}

test("die Übersicht war vor der Erweiterung da: window.js wird nachgetragen und läuft nur einmal", async () => {
  const b = back(null);
  await tick();
  assert.deepEqual(b.injected, [[1, "window.js"]]);
  await b.loaded("loading");
  assert.equal(b.injected.length, 1);
  await b.loaded("complete");                              // beim Start hatte der Tab vielleicht noch keine Adresse
  assert.equal(b.injected.length, 2);
  const said = [], on = [], box = { document: { documentElement: { dataset: {} } }, location: { origin: "x" }, postMessage: (m) => said.push(m),
    addEventListener: () => on.push("page"), chrome: { runtime: { onMessage: { addListener: () => on.push("ext") } } } };
  vm.createContext(box);
  vm.runInContext(read("window.js"), box);
  vm.runInContext(read("window.js"), box);
  assert.equal(box.document.documentElement.dataset.map, "1");
  assert.deepEqual(on, ["page", "ext"]);
  assert.equal(JSON.stringify(said), '[{"mapHere":true}]');
});

test("Position öffnet nichts, holt nichts nach vorn und stört keine Anmeldung", async () => {
  const pos = { t: "pos", url: U + "a" };
  assert.deepEqual(await back(null).pc(pos), []);
  assert.deepEqual(await back("https://mapgenie.io/login").pc(pos), []);
  assert.deepEqual(await back(U + "a").pc(pos), [["send", 7, "pos"]]);
  assert.deepEqual(await back(U + "b").pc(pos), [["go", 7, U + "a"]]);
});

test("Klick öffnet oder holt nach vorn, nur Map Genie", async () => {
  assert.deepEqual(await back(null).pc({ t: "open", url: "https://www.mapgenie.io/spiel/maps/a" }), [["create", U + "a"]]);
  assert.deepEqual(await back(U + "b").pc({ t: "open", url: U + "a" }), [["focus", 3]]);
  assert.deepEqual(await back("https://mapgenie.io/anderes/maps/x").pc({ t: "open", url: U + "a" }), [["go", 7, U + "a"], ["focus", 3]]);
  assert.deepEqual(await back(null).pc({ t: "open", url: "https://example.com/" }), []);
});

test("eine Karte, die noch lädt, zählt schon", async () => {
  assert.deepEqual(await back("about:blank", U + "a").pc({ t: "open", url: U + "a" }), [["focus", 3]]);
  assert.deepEqual(await back("about:blank", U + "a").loaded("complete"), []);
  assert.deepEqual(await back("https://mapgenie.io/login").loaded("loading"), []);
  assert.deepEqual(await back("https://mapgenie.io/login").loaded("complete"), [["send", 1, "map_closed"]]);
});

test("nur das Kartenfenster meldet sich beim Hub, zu heißt zu", async () => {
  assert.deepEqual(await back(U + "a").map({ t: "map_ready" }, 9), []);
  assert.deepEqual(await back(U + "a").map({ t: "map_ready" }, 7), [["send", 1, "map_ready"]]);
  assert.deepEqual(await back(U + "a").gone(), []);
  assert.deepEqual(await back(null).gone(), [["send", 1, "map_closed"]]);
  assert.deepEqual(await back("https://mapgenie.io/login").gone(), [["send", 1, "map_closed"]]);
});
