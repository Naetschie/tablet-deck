"use strict";
// Karte am PC: verbindet das Fenster (/pc/, web/pc/pc.js) mit dem Kartenfenster (Map Genie). Zum Hub hat die Erweiterung keine eigene
// Verbindung. mapfollow.js legt bridge/pcview.py beim Öffnen dazu, es ist dasselbe Skript wie am Tablet.
// Der Browser beendet dieses Skript bei Ruhe jederzeit: Es merkt sich nichts, das Kartenfenster findet es über seine Adresse.
const MAPS = "https://mapgenie.io/*", HERE = "http://127.0.0.1/pc/*";
const path = (url) => { try { return new URL(url).pathname.replace(/\/+$/, ""); } catch { return null; } };

async function toAll(match, m) {
  for (const t of await chrome.tabs.query({ url: match })) chrome.tabs.sendMessage(t.id, m).catch(() => {});   // Seite lädt gerade
}

// focus: nur nach einem Klick. Kommt eine Position, darf das Fenster dem Spiel nicht den Fokus nehmen
async function show(url, focus) {
  url = String(url).replace(/^https:\/\/www\./, "https://");
  if (!url.startsWith("https://mapgenie.io/")) return;
  const [tab] = await chrome.tabs.query({ url: MAPS });
  if (!tab) {
    if (focus) await chrome.windows.create({ url, type: "popup", width: 1200, height: 760 });
    return;
  }
  // Ein Klick holt das Fenster nur nach vorn, wenn es dieses Spiel schon zeigt: Vielleicht hat man dort selbst weitergeblättert
  const game = path(url).split("/")[1], stay = focus && (!game || path(tab.url).split("/")[1] === game);
  if (!stay && path(tab.url) !== path(url)) await chrome.tabs.update(tab.id, { url });
  if (focus) await chrome.windows.update(tab.windowId, { focused: true });
}

chrome.runtime.onMessage.addListener((m, sender) => {
  if (sender.origin === "https://mapgenie.io") { toAll(HERE, m); return; }
  if (m.t === "open") show(m.url, true);
  else {
    if (m.t === "pos") show(m.url, false);
    toAll(MAPS, m);
  }
});

chrome.tabs.onRemoved.addListener(async () => {
  if (!(await chrome.tabs.query({ url: MAPS })).length) toAll(HERE, { t: "map_closed" });
});
