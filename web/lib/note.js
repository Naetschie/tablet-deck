"use strict";
// Spiel läuft, hat keine Tasten-Panels und die Spiel-Ansicht ist hier gesperrt (WLAN, am PC ausgeschaltet): sagen, warum nichts
// wechselt. gameNote(spiel oder null, freigegeben); „Schließen“ gilt, solange die Seite steht.
window.gameNote = (function () {
  var el = null, off = null;
  return function show(g, ok) {
    var on = !!g && !ok && g.id !== "star-citizen" && !(g.panels || []).length && off !== g.id;
    if (el) el.remove();
    el = null;
    if (!on) return;
    el = document.createElement("div");
    el.id = "gamenote";
    el.setAttribute("role", "status");
    var text = document.createElement("span"), b = document.createElement("button");
    text.textContent = T("{0} läuft. Karte, Quests und Kisten gibt es hier per USB. Fürs WLAN am PC einschalten: Taskleisten-Symbol → „Spiel-Ansicht auch im WLAN“.", g.name);
    b.textContent = T("Schließen");
    b.addEventListener("click", function () { off = g.id; show(null); });
    el.appendChild(text);
    el.appendChild(b);
    document.body.appendChild(el);
  };
})();
