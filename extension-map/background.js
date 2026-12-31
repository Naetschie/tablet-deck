"use strict";
// Karte am PC: verbindet das Fenster (/pc/, web/pc/pc.js) mit dem Kartenfenster (Map Genie). Zum Hub hat die Erweiterung keine eigene
// Verbindung. mapfollow.js legt bridge/pcview.py beim Öffnen dazu, es ist dasselbe Skript wie am Tablet.
// Der Browser beendet dieses Skript bei Ruhe jederzeit: Es merkt sich nichts und sucht das Kartenfenster jedes Mal neu.
const MAPS = "https://mapgenie.io/", HERE = "http://127.0.0.1/pc/*";
const path = (url) => { try { return new URL(url).pathname.replace(/\/+$/, ""); } catch { return ""; } };
const isMap = (url) => /^\/[^/]+\/maps\/[^/]+$/.test(path(url));

// Das Kartenfenster hat keine Tableiste. Tabs, in denen jemand selbst bei Map Genie liest, bleiben unberührt
async function mapTab() {
  const all = await chrome.windows.getAll({ populate: true, windowTypes: ["popup"] });
  // pendingUrl: Seite, die gerade erst lädt. Sonst öffnete ein zweiter Klick ein zweites Fenster
  return all.flatMap((w) => w.tabs).map((t) => ({ id: t.id, windowId: t.windowId, url: t.pendingUrl || t.url || "" })).find((t) => t.url.startsWith(MAPS));
}
const send = (tab, m) => { if (tab) chrome.tabs.sendMessage(tab.id, m).catch(() => {}); };       // Seite lädt gerade
async function toWindow(m) {
  for (const t of await chrome.tabs.query({ url: HERE })) send(t, m);
}

// Beim Start lädt Edge die Übersicht oft, bevor es die Erweiterung kennt, window.js fehlt dort also. Nachtragen, beim Start und nach jedem
// Laden: Beim Start hat ihr Tab manchmal noch keine Adresse. window.js prüft selbst, ob es schon läuft
async function attach() {
  for (const t of await chrome.tabs.query({ url: HERE })) chrome.scripting.executeScript({ target: { tabId: t.id }, files: ["window.js"] }).catch(() => {});
}
attach();

// Klick: Fenster öffnen oder nach vorn holen. Zeigt es dieses Spiel schon, bleibt die Karte: Vielleicht hat man dort weitergeblättert
async function open(url) {
  const tab = await mapTab();
  if (!tab) return chrome.windows.create({ url, type: "popup", width: 1200, height: 760 });
  const game = path(url).split("/")[1];
  if (game && path(tab.url).split("/")[1] !== game) await chrome.tabs.update(tab.id, { url });
  await chrome.windows.update(tab.windowId, { focused: true });
}
// Position: nie ein Fenster öffnen oder nach vorn holen, das nähme dem Spiel den Fokus. Eine Anmeldeseite bleibt stehen
async function position(m) {
  const tab = await mapTab();
  if (!tab || !isMap(tab.url)) return;
  if (path(tab.url) !== path(m.url)) await chrome.tabs.update(tab.id, { url: m.url });       // die neue Karte fragt den Hub selbst nach der Position
  else send(tab, m);
}
// Fadenkreuz auf der Karte: Das Standbild erscheint in der Übersicht, sie kommt dafür nach vorn. Ist sie zu, verschwindet das Fadenkreuz
const NO_MARK = { t: "mark", on: false };
async function teach(m, map) {
  const [t] = await chrome.tabs.query({ url: HERE });
  if (!t) return send(map, NO_MARK);
  send(t, m);
  await chrome.windows.update(t.windowId, { focused: true });
  if ((await chrome.windows.get(t.windowId)).state === "minimized") await chrome.windows.update(t.windowId, { state: "normal", focused: true });
}

chrome.runtime.onMessage.addListener(async (m, sender) => {
  if (sender.origin === "https://mapgenie.io") {
    const tab = await mapTab();
    if (tab && sender.tab && sender.tab.id === tab.id) m.t === "map_mark" ? teach(m, tab) : toWindow(m);
    return;
  }
  if (m.url) m.url = String(m.url).replace(/^https:\/\/www\./, "https://");
  if (m.t === "hello") send(await mapTab(), m);
  else if (!String(m.url).startsWith(MAPS)) return;
  else if (m.t === "open") open(m.url);
  else if (m.t === "pos") position(m);
  else send(await mapTab(), m);
});

// Fenster zu oder auf einer anderen Seite: Der Hub muss die Kartentaste nicht mehr beobachten
async function closed() {
  const tab = await mapTab();
  if (!tab || !isMap(tab.url)) toWindow({ t: "map_closed" });
  else if (!(await chrome.tabs.query({ url: HERE })).length) send(tab, NO_MARK);       // Übersicht zu: Das Fadenkreuz hätte keine Wirkung mehr
}
chrome.tabs.onRemoved.addListener(closed);
chrome.tabs.onUpdated.addListener((id, change) => { if (change.status === "complete") { attach(); closed(); } });
