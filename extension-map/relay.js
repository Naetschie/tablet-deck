"use strict";
// Läuft bei Map Genie, getrennt von der Seite: reicht Nachrichten zwischen follow.js und background.js weiter. Was hier ankommt, könnte
// auch die Seite selbst geschickt haben. Deshalb steht die Adresse erst hier fest: Mehr als Kartenbilder melden kann sie nicht, und die prüft der Hub.
addEventListener("message", (e) => {
  const m = e.source === window && e.data && e.data.fromMap;
  if (m && /^map_(ready|shot|scanned)$/.test(m.t)) chrome.runtime.sendMessage({ ...m, url: location.origin + location.pathname }).catch(() => {});
});
chrome.runtime.onMessage.addListener((m) => { if (m.t === "mark") mark(m); else postMessage({ toMap: m }, location.origin); });

// Fadenkreuz unten links wie am Tablet: das eigene Zeichen zeigen. Es gehört hierher und nicht in follow.js, damit die Seite den Klick nicht auslösen kann
const game = (path) => path.split("/")[1];
let cross = null;
function mark(m) {
  const on = m.on && /^\/[^/]+\/maps\/[^/]+/.test(location.pathname) && game(new URL(m.url).pathname) === game(location.pathname);
  if (cross) cross.remove();
  cross = null;
  if (!on) return;
  cross = document.createElement("div");
  cross.style.cssText = "position:absolute;left:14px;bottom:14px;z-index:2";
  const b = document.createElement("button"), svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS(svg.namespaceURI, "path");
  b.title = m.label;
  b.setAttribute("aria-label", m.label);
  b.style.cssText = "display:grid;place-items:center;width:48px;height:48px;padding:0;border:0;border-radius:14px;cursor:pointer;opacity:.94";
  b.style.background = m.back;
  b.style.color = m.ink;
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.style.cssText = "width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round";
  p.setAttribute("d", "M2 12h3M19 12h3M12 2v3M12 19v3M5 12a7 7 0 1 0 14 0a7 7 0 1 0-14 0M9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0");      // Lucide „locate-fixed“ (ISC)
  svg.append(p);
  b.append(svg);
  for (const t of ["pointerdown", "mousedown", "dblclick"]) cross.addEventListener(t, (e) => e.stopPropagation());      // die Karte darunter bleibt stehen
  b.addEventListener("click", (e) => { e.stopPropagation(); if (e.isTrusted) chrome.runtime.sendMessage({ t: "map_mark" }).catch(() => {}); });
  cross.attachShadow({ mode: "closed" }).append(b);
  (document.querySelector(".mapboxgl-map, .maplibregl-map") || document.body).append(cross);
}
