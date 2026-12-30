"use strict";
// Läuft im Fenster am PC (/pc/): reicht Nachrichten zwischen web/pc/pc.js und background.js weiter
document.documentElement.dataset.map = "1";        // pc.js: Karten öffnen als Fenster, das der Position folgt
addEventListener("message", (e) => {
  if (e.source === window && e.data && e.data.toMap) chrome.runtime.sendMessage(e.data.toMap).catch(() => {});
});
chrome.runtime.onMessage.addListener((m) => { postMessage({ fromMap: m }, location.origin); });
