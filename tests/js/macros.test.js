"use strict";
// Reiter „Makros“ im Editor: Speichern mit Stand (rev), zwei Fenster, Weitertippen während des Speicherns
const test = require("node:test"), assert = require("node:assert"), fs = require("node:fs"), path = require("node:path");
const code = fs.readFileSync(path.join(__dirname, "../../web/editor/macros.js"), "utf8");

function open() {
  const ids = {}, sent = [], said = [];
  const node = () => ({ children: [], appendChild(c) { this.children.push(c); }, focus() {}, select() {}, value: "" });
  const win = {}, count = { drawn: 0 };
  const doc = { getElementById: (i) => ids[i] || (ids[i] = node()), createElement: node };
  const panel = { stopCapture() {}, setKeys() {}, macroBuilder() { count.drawn++; } };
  new Function("window", "document", "PanelEditor", "T", "confirm", code)(win, doc, panel, (t) => t, () => true);
  const E = win.MacrosEditor;
  E.init({ send: (m) => sent.push(JSON.parse(JSON.stringify(m))), status: (t, c) => said.push([t, c]), isOpen: () => true });
  E.activate();
  const type = (t) => { ids.macName.value = t; ids.macName.oninput.call(ids.macName); };
  const saves = () => sent.filter((m) => m.t === "macros_save");
  return { E, ids, said, type, saves, count };
}
const list = (label) => [{ id: "m1", game: "", label, macro: [{ wait: 200 }] }];
const state = (rev, label) => ({ t: "macros", rev, macros: list(label), games: [], keys: [], media: [] });

test("Weitertippen während des Speicherns sperrt das Fenster nicht aus", () => {
  const w = open();
  w.E.onMessage(state("r1", "A"));
  w.type("B"); w.E.save();
  w.type("BC"); w.E.save();                                   // Antwort steht noch aus: kein zweites Speichern
  assert.equal(w.saves().length, 1);
  w.E.onMessage({ t: "macros_saved", rev: "r2" });
  assert.ok(w.E.isDirty());
  w.E.save();
  assert.deepEqual([w.saves()[1].rev, w.saves()[1].macros[0].label], ["r2", "BC"]);
});

test("Gleicher Stand zeichnet nichts neu und löscht die Meldung nicht", () => {
  const w = open();
  w.E.onMessage(state("r1", "A"));
  w.type("B"); w.E.save();
  w.E.onMessage({ t: "macros_saved", rev: "r2" });
  const drawn = w.count.drawn;
  w.E.onMessage(state("r2", "B"));
  assert.equal(w.count.drawn, drawn);
  assert.equal(w.said.at(-1)[1], "ok");
});

test("Anderes Fenster hat gespeichert: nichts geht still verloren, Verwerfen lädt den neuen Stand", () => {
  const w = open();
  w.E.onMessage(state("r1", "A"));
  w.type("meins");
  w.E.onMessage(state("r9", "anderes"));
  assert.ok(w.E.isDirty());
  w.E.save();
  assert.equal(w.saves()[0].rev, "r1");                       // der Hub lehnt das ab
  w.E.onMessage({ t: "error", req: "macros_save", msg: "x" });
  w.ids.macRevert.onclick();
  assert.equal(w.E.isDirty(), false);
  w.type("neu"); w.E.save();
  assert.equal(w.saves()[1].rev, "r9");
});

test("Verbindung weg während des Speicherns: danach geht es weiter", () => {
  const w = open();
  w.E.onMessage(state("r1", "A"));
  w.type("B"); w.E.save();
  w.E.onOpen();
  w.E.onMessage(state("r2", "B"));                            // war doch angekommen
  assert.equal(w.E.isDirty(), false);
  w.type("C"); w.E.save();
  assert.equal(w.saves()[1].rev, "r2");
});
