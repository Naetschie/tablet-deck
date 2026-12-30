"use strict";
// Läuft bei Map Genie, getrennt von der Seite: reicht Nachrichten zwischen follow.js und background.js weiter. Was von hier kommt, könnte
// auch die Seite selbst geschickt haben. Mehr als Kartenbilder melden kann sie damit nicht, und die prüft der Hub wie beim Tablet.
addEventListener("message", (e) => {
  const m = e.source === window && e.data && e.data.fromMap;
  if (m && /^map_(ready|shot|scanned)$/.test(m.t)) chrome.runtime.sendMessage(m).catch(() => {});
});
chrome.runtime.onMessage.addListener((m) => { postMessage({ toMap: m }, location.origin); });
