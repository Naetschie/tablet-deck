"use strict";
// Layout der Übersicht (web/lib/fields.js): Vorlagen, Tauschen, Anpassen an kleine Tablets
const test = require("node:test"), assert = require("node:assert");
globalThis.T = (t, ...a) => t.replace(/\{(\d)\}/g, (m, i) => a[i]);
const F = require("../../web/lib/fields.js");

const CRAFT = { kind: "survival", map: true, chests: true, crafts: true, boxes: [{ id: 4, title: "Holz 1" }] };
const RPG = { kind: "rpg", map: true, chests: false, crafts: false, boxes: [] };
const LENOVO = [866, 602], BIG = [1180, 800], PHONE = [400, 800];
const make = (fields, more) => Object.assign({ split: " CBA"[fields.length], width: "s", height: "auto", fields, zoom: fields.map(() => 100) }, more);

test("Vorlagen je Spielart, ohne Karte und ohne Kisten", () => {
  assert.deepEqual(F.template(CRAFT).fields, ["map", "bag", "quests"]);
  assert.deepEqual(F.template(RPG).fields, ["map", "quests", "marks"]);
  assert.deepEqual(F.template({ ...CRAFT, chests: false }).fields, ["map", "marks", "quests"]);
  assert.deepEqual(F.template({ ...RPG, map: false }), make(["map", "quests"]));
});

test("Vorlagen bestehen nur aus Bausteinen, die es gibt, und passen überall", () => {
  for (const kind of ["rpg", "survival"]) for (const map of [true, false]) for (const chests of [true, false]) {
    const f = { kind, map, chests, crafts: kind === "survival", boxes: [] }, t = F.template(f);
    assert.deepEqual(F.fill(t, f), t);
    for (const s of [LENOVO, BIG, PHONE]) assert.deepEqual(F.adapt(t, ...s), t);
  }
});

test("Fehlende Bausteine weichen, eine verschwundene Kiste bleibt stehen", () => {
  assert.deepEqual(F.fill(make(["craft", "bag", "quests"]), RPG).fields, ["map", "marks", "quests"]);
  assert.deepEqual(F.fill(make(["map", "box:9", "quests"]), CRAFT).fields, ["map", "box:9", "quests"]);
  assert.deepEqual(F.fill(make(["map", "box:9", "quests"]), RPG).fields, ["map", "marks", "quests"]);
});

test("Einzelne Kisten stehen nicht zur Wahl, alle Rucksäcke nur in einer Runde", () => {
  assert.ok(F.options(CRAFT).every(id => !/^box/.test(id)) && !F.options(CRAFT).includes("bags"));
  assert.ok(F.options({ ...CRAFT, bags: true }).includes("bags"));
  assert.ok(!F.options({ ...RPG, bags: true }).includes("bags"));
  const saved = make(["map", "bags", "quests"]), shown = F.fill(saved, CRAFT);           // Runde gerade aus: Ersatz, gespeichert bleibt es
  assert.deepEqual(shown.fields, ["map", "marks", "quests"]);
  assert.deepEqual(F.keep(saved, shown, F.change(shown, { width: "m" })).fields, saved.fields);
  assert.deepEqual(F.fill(saved, { ...CRAFT, bags: true }), saved);
});

test("Setzen tauscht, die Karte kommt nie in ein kleines Feld", () => {
  const l = make(["map", "bag", "quests"]);
  assert.deepEqual(F.put(l, 1, "quests", CRAFT).fields, ["map", "quests", "bag"]);
  assert.deepEqual(F.put(l, 1, "craft", CRAFT).fields, ["map", "craft", "quests"]);
  assert.equal(F.put(l, 1, "map", CRAFT), l);
  assert.deepEqual(F.put(l, 0, "bag", CRAFT).fields, ["bag", "marks", "quests"]);
  assert.deepEqual(l.fields, ["map", "bag", "quests"]);              // das alte bleibt unverändert
  for (const f of [CRAFT, RPG]) for (const id of F.options(f)) for (const i of [0, 1, 2]) {
    const out = F.put(F.template(f), i, id, f).fields;
    assert.equal(new Set(out).size, 3);
    assert.ok(out.indexOf("map") < 1 && out.every(Boolean), out.join());
  }
});

test("Aufteilung wechseln füllt das dritte Feld", () => {
  assert.deepEqual(F.split(make(["map", "bag", "quests"]), "B", CRAFT), make(["map", "bag"]));
  assert.deepEqual(F.split(make(["map", "quests"]), "A", CRAFT).fields, ["map", "quests", "marks"]);
  assert.equal(F.split(make(["map", "craft", "quests"], { height: "2" }), "B", CRAFT).height, "auto");      // sonst wäre der Rückweg gesperrt
  assert.equal(F.split(make(["map", "craft", "quests"], { height: "2" }), "A", CRAFT).height, "2");
});

test("Speichern behält, was es gerade nicht gibt", () => {
  const saved = make(["map", "craft", "quests"]), shown = F.fill(saved, RPG);        // gerade kein Rezept
  assert.deepEqual(shown.fields, ["map", "marks", "quests"]);
  assert.deepEqual(F.keep(saved, shown, F.change(shown, { width: "m" })), F.change(saved, { width: "m" }));
  assert.deepEqual(F.keep(saved, shown, F.size(shown, 2, 60)).fields, ["map", "craft", "quests"]);
  assert.deepEqual(F.keep(saved, shown, F.put(shown, 1, "kept", RPG)).fields, ["map", "kept", "quests"]);
  assert.deepEqual(F.keep(saved, shown, F.put(shown, 1, "quests", RPG)).fields, ["map", "quests", "marks"]);
  assert.deepEqual(F.keep(saved, shown, F.split(shown, "B", RPG)).fields, ["map", "craft"]);
  assert.deepEqual(F.keep(saved, saved, F.split(saved, "B", CRAFT)).fields, ["map", "craft"]);
});

test("Gleichnamige Kisten bekommen eine Nummer", () => {
  const all = [{ id: 1, title: "HOLZ" }, { id: 2, title: "Erz" }, { id: 3, title: "HOLZ" }];
  assert.deepEqual(all.map(b => F.boxName(b, all)), ["Holz 1", "Erz", "Holz 2"]);
});

test("Größen: was nicht passt, nennt den Grund und wird angepasst", () => {
  assert.equal(F.trouble(make(["map", "bag", "quests"], { height: "1" }), ...LENOVO), null);
  assert.deepEqual(F.trouble(make(["map", "craft", "quests"], { height: "1" }), ...LENOVO), { id: "craft" });
  assert.equal(F.trouble(make(["map", "craft", "quests"], { height: "auto" }), ...LENOVO), null);
  assert.equal(F.trouble(make(["map", "bag", "quests"], { width: "l" }), ...LENOVO), null);
  assert.deepEqual(F.trouble(make(["map", "bag", "quests"], { width: "l" }), 740, 500), { width: true });
  assert.equal(F.adapt(make(["map", "bag", "quests"], { width: "l" }), 740, 500).width, "m");
  assert.equal(F.adapt(make(["map", "bag", "quests"], { width: "l" }), 700, 500).width, "s");
  assert.equal(F.adapt(make(["map", "craft", "quests"], { height: "1" }), ...LENOVO).height, "2");
  assert.equal(F.adapt(make(["map", "bag", "quests"], { height: "3" }), 740, 340).height, "auto");
  assert.equal(F.trouble(make(["map", "bag", "quests"], { width: "l" }), ...PHONE), null);     // hochkant gibt es keine Spaltenbreite
});

test("Größe des Inhalts: je Feld, wandert beim Tauschen mit, die Karte bleibt starr", () => {
  const l = F.size(make(["map", "bag", "quests"]), 1, 60);
  assert.deepEqual(l.zoom, [100, 60, 100]);
  assert.deepEqual(F.size(l, 0, 60).zoom, [100, 60, 100]);
  assert.deepEqual(F.put(l, 1, "quests", CRAFT).zoom, [100, 100, 60]);
  assert.deepEqual(F.put(l, 1, "box:4", CRAFT).zoom, [100, 60, 100]);        // anderer Inhalt, gleiches Feld
  const big = F.size(F.put(l, 0, "stock", CRAFT), 0, 125);
  assert.deepEqual([big.fields, big.zoom], [["stock", "bag", "quests"], [125, 60, 100]]);
  assert.deepEqual(F.put(big, 0, "map", CRAFT).zoom, [100, 60, 100]);
  assert.deepEqual(F.split(l, "B", CRAFT).zoom, [100, 60]);
  assert.deepEqual(F.split(F.split(l, "B", CRAFT), "A", CRAFT).zoom, [100, 60, 100]);
  assert.deepEqual(F.fill({ split: "B", width: "s", height: "auto", fields: ["map", "bag"] }, CRAFT).zoom, [100, 100]);      // ohne Angabe
});

test("Kleinerer Inhalt passt in ein niedrigeres Feld, größerer nicht", () => {
  const l = make(["map", "craft", "quests"], { height: "1" });
  assert.deepEqual(F.trouble(l, ...LENOVO), { id: "craft" });
  assert.equal(F.trouble(F.size(l, 1, 60), ...LENOVO), null);
  assert.deepEqual(F.trouble(F.size(make(["map", "bag", "quests"], { height: "1" }), 1, 125), ...LENOVO), { id: "bag" });
});

test("Angepasstes passt immer", () => {
  for (const w of [360, 620, 740, 866, 1180, 1600]) for (const h of [340, 500, 602, 800, 1200]) for (const width of F.WIDTHS) for (const height of F.HEIGHTS) {
    const l = make(["map", "craft", "bag"], { width, height });
    assert.equal(F.trouble(F.adapt(l, w, h), w, h), null, [w, h, width, height].join());
  }
});

test("Größe bleibt, wenn die Karte einen Baustein vertritt", () => {
  const saved = make(["craft", "quests", "marks"], { zoom: [75, 100, 100] }), shown = F.fill(saved, RPG);       // gerade kein Rezept
  assert.equal(shown.fields[0], "map");
  assert.deepEqual(F.keep(saved, shown, F.change(shown, { width: "m" })), F.change(saved, { width: "m" }));
});

test("Ein Feld: ganze Breite, keine Spalte, passt immer", () => {
  const one = F.split(make(["map", "bag", "quests"], { width: "l" }), "C", CRAFT);
  assert.deepEqual(one, make(["map"], { width: "l" }));
  assert.deepEqual(F.parts(one, ...LENOVO), []);
  for (const s of [LENOVO, [500, 300], PHONE]) { assert.equal(F.trouble(one, ...s), null); assert.deepEqual(F.adapt(one, ...s), one); }
  assert.deepEqual(F.split(one, "A", CRAFT).fields, ["map", "quests", "marks"]);
  assert.deepEqual(F.put(one, 0, "bag", CRAFT).fields, ["bag"]);
});

test("Reiter: Vorlage, Namen und was gerade zu sehen ist", () => {
  const v = F.view(null), ids = (f) => F.shown(v, f).map((t) => t.id);
  assert.deepEqual(v.tabs.map((t) => t.id), F.TABS);
  assert.deepEqual(v.tabs.map((t) => t.zoom), [undefined, 100, 100, 100, 100]);
  assert.deepEqual(ids(CRAFT), F.TABS);
  assert.deepEqual(ids(RPG), ["main", "kept", "macros"]);
  v.tabs[3].off = true;
  assert.deepEqual(ids(RPG), ["main", "macros"]);
  assert.equal(F.view(v), v);
  assert.deepEqual([F.tabName({ id: "craft" }), F.tabIcon({ id: "craft" }), F.tabName({ id: "u1", name: "Farmen" }), F.tabIcon({ id: "main", icon: "star" })], ["Rezepte", "hammer", "Farmen", "star"]);
  assert.deepEqual(["main", "u3", "craft", "macros"].map(F.free), [true, true, false, false]);
});

test("Layout eines Reiters: eigenes, sonst die Vorlage, auch wenn es den Reiter nicht mehr gibt", () => {
  const own = make(["bag", "quests"]), v = { tabs: [{ id: "main", layout: null }, { id: "u1", layout: own }] };
  assert.equal(F.given(v, "u1", CRAFT), own);
  for (const id of ["main", "u2"]) assert.deepEqual(F.given(v, id, RPG), F.template(RPG));
  assert.deepEqual(F.given(null, "u1", RPG), F.template(RPG));
});

test("Reiter verschieben, auch solange nichts gespeichert ist", () => {
  const ids = (v) => v.tabs.map((t) => t.id).join();
  assert.equal(ids(F.moved(null, "main", 1)), "craft,main,chest,kept,macros");
  assert.equal(ids(F.moved(null, "macros", -1)), "main,craft,chest,macros,kept");
  assert.equal(ids(F.moved(F.moved(null, "craft", 1), "craft", -1)), ids(F.view(null)));
  for (const [id, by] of [["main", -1], ["macros", 1], ["u9", 1]]) assert.equal(ids(F.moved(null, id, by)), ids(F.view(null)));
});

test("Fenster am PC: keine Makros, und jedes Layout bleibt gültig", () => {
  const pc = { ...RPG, map: false, pc: true }, all = F.view(null);
  assert.deepEqual(F.options(pc), ["map", "quests", "kept"]);
  assert.deepEqual(F.shown(all, pc).map(t => t.id), ["main", "kept"]);
  assert.deepEqual(F.fill(make(["map", "quests", "marks"]), pc).fields, ["map", "quests", "kept"]);
  assert.deepEqual(F.fill(make(["quests", "macros", "kept"]), pc), make(["quests", "kept"]));        // kein Baustein übrig: ein Feld weniger
  assert.deepEqual(F.splits(make(["map", "quests"]), pc), ["A", "B", "C"]);
  assert.deepEqual(F.splits(make(["quests", "kept"]), pc), ["B", "C"]);
  assert.deepEqual(F.put(make(["map", "quests", "kept"]), 0, "quests", pc), make(["quests", "kept"]));
  for (const f of [pc, { ...CRAFT, map: false, pc: true }]) for (const id of F.options(f)) for (const l of [make(["map", "quests", "kept"]), make(["map", "kept"]), make(["quests"])])
    for (let i = 0; i < l.fields.length; i++) {
      const n = F.put(l, i, id, f);
      assert.equal(n.fields.length, F.COUNT[n.split]);
      assert.equal(n.zoom.length, n.fields.length);
      assert.ok(n.fields.every(Boolean) && n.fields.indexOf("map") <= 0 && new Set(n.fields).size === n.fields.length, JSON.stringify([l.fields, i, id, n]));
    }
});
