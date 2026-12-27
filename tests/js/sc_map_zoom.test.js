"use strict";
const test = require("node:test"), assert = require("node:assert"), fs = require("fs"), path = require("path"), vm = require("vm");

const w = { SCUI: {}, SCLive: { onMap() {}, onOpen() {} }, Math };
w.window = w;
vm.createContext(w);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../../web/sc/map.js"), "utf8"), w);
const W = 480, H = 520, all = { z: 1, x: W / 2, y: H / 2 }, zoom = w.SCMap.zoomAt;
const under = (c, p) => [c.x + (p[0] - W / 2) / c.z, c.y + (p[1] - H / 2) / c.z];   // welcher Kartenpunkt liegt unter p
const near = (a, b) => a.forEach((x, i) => assert.ok(Math.abs(x - b[i]) < 1e-6, a + " / " + b));

test("Karte: der Punkt unter dem Finger bleibt beim Zoomen stehen", () => {
  const p = [300, 200], c = zoom(all, 3, p, p);
  assert.equal(c.z, 3);
  near(under(c, p), under(all, p));
  near(under(zoom(c, 1, p, [330, 260]), [330, 260]), under(c, p));   // verschieben: er wandert mit
});

test("Karte: Grenzen von Stufe und Rand", () => {
  const p = [0, 0];
  assert.equal(zoom(all, 100, p, p).z, 12);
  near(under(zoom(all, 4, p, [400, 400]), p), [0, 0]);               // nicht über den Rand hinaus
  const back = zoom(zoom(all, 5, [400, 100], [400, 100]), .01, p, p);
  near([back.z, back.x, back.y], [1, W / 2, H / 2]);
});
