"use strict";
// Läuft bei Map Genie, getrennt von der Seite: reicht Nachrichten zwischen follow.js und background.js weiter. Was hier ankommt, könnte
// auch die Seite selbst geschickt haben. Deshalb steht die Adresse erst hier fest: Mehr als Kartenbilder melden kann sie nicht, und die prüft der Hub.
addEventListener("message", (e) => {
  const m = e.source === window && e.data && e.data.fromMap;
  if (m && /^map_(ready|shot|scanned)$/.test(m.t)) chrome.runtime.sendMessage({ ...m, url: location.origin + location.pathname }).catch(() => {});
});
chrome.runtime.onMessage.addListener((m) => { postMessage({ toMap: m }, location.origin); });
