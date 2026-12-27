"use strict";
// Ansagen von Cockpit Live: Ausgabeort umschalten. Lautstärke, Gruppen und Test stehen im Editor.
(function () {
  var box = document.getElementById("talk"), chips = box.querySelectorAll("[data-out]");
  Hub.on(function (m) {
    if (m.t === "hello" || m.t === "game") {
      box.hidden = !(m.game && m.game.id === "star-citizen");
      if (!box.hidden) Hub.send({ t: "callouts" });
    } else if (m.t === "callouts") {
      document.getElementById("talkNote").hidden = m.output !== "tablet" || m.tablet;   // bleibt stumm
      chips.forEach(function (c) {
        var on = c.getAttribute("data-out") === m.output;
        c.classList.toggle("on", on);
        c.setAttribute("aria-pressed", on);
      });
    }
  });
  chips.forEach(function (c) {
    c.addEventListener("pointerdown", function (e) {
      e.preventDefault();
      Hub.send({ t: "callouts_set", output: c.getAttribute("data-out") });
    });
  });
})();
