"use strict";
// „Spiel wählen“ (bridge/choice.py): Auswahl über die ganze Seite und der Hinweis „Nur ansehen“, wenn ein anderes Spiel läuft.
// Games.start({send, place, toggle}): place = Element für den Hinweis (sonst unten am Rand), toggle(offen) = Auswahl auf oder zu.
// Games.on(msg) bekommt jede Nachricht des Hubs, vor der Seite; wohin die Seite wechselt, entscheidet sie selbst (hello, game, view).
// Ist das Ergebnis true, wechselt schon Games die Seite (Tasten-Panel gewählt).
window.Games = (function () {
  var api = { isOpen: false, locked: false }, opt = {}, box = null, bar = null, list = null, exe = null, keys = null;   // keys: Spiel, dessen Tasten sich öffnen, sobald der Hub umgestellt hat

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(cls, text, fn) {
    var b = el("button", cls, text);
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  }
  function initials(name) {
    var w = name.replace(/[^A-Za-z0-9 ]/g, " ").split(/\s+/).filter(Boolean);
    return ((w[0] || "?").charAt(0) + (w[1] || "").charAt(0)).toUpperCase();
  }
  function cover(g) {
    var c = el("span", "cv", initials(g.name));
    if (!g.cover) return c;
    var img = el("img");
    img.alt = "";
    img.addEventListener("load", function () { c.textContent = ""; c.appendChild(img); });
    img.src = "/games/" + g.id + "/cover";
    return c;
  }
  function choose(g) {
    if (exe) {                                   // Programm zuordnen: danach zeigt die Liste, was jetzt gilt
      opt.send({ t: "view_assign", exe: exe, game: g.id });
      exe = null;
      return;
    }
    api.close();
    opt.send({ t: "view_set", game: g.id });     // auch das markierte: Ohne Freigabe im WLAN zeigt die Seite womöglich ein anderes
  }
  function chooseKeys(g) {
    api.close();
    keys = g.id;
    opt.send({ t: "view_set", game: g.id });
  }
  function group(title, games, pick) {
    if (!games.length) return;
    box.appendChild(el("h2", "", title));
    var grid = el("div", "games");
    games.forEach(function (g) {
      var b = button("game" + (!exe && !pick && g.id === list.now ? " on" : ""), null, function () { (pick || choose)(g); }), t = el("span", "t", g.name);
      b.appendChild(cover(g));
      if (g.id === list.running) t.appendChild(el("small", "", T("läuft")));
      b.appendChild(t);
      grid.appendChild(b);
    });
    box.appendChild(grid);
  }
  function row(text, label, fn) {
    var r = el("div", "row");
    r.appendChild(el("span", "", text));
    r.appendChild(button("act", label, fn));
    box.appendChild(r);
  }
  function draw() {
    if (!box) return;
    var at = box.scrollTop;
    box.textContent = "";
    var head = el("header"), x = button("x", "×", function () { if (exe) { exe = null; draw(); } else api.close(); });
    x.setAttribute("aria-label", exe ? T("Abbrechen") : T("Schließen"));
    head.appendChild(el("h1", "", exe ? T("Zu welchem Spiel gehört {0}?", exe) : T("Spiel wählen")));
    head.appendChild(x);
    box.appendChild(head);
    if (!list) { box.appendChild(el("p", "", T("Lädt …"))); return; }
    if (!exe && list.program) row(T("Vorn am PC, aber nicht als Spiel erkannt: {0}", list.program), T("Zuordnen …"), function () { exe = list.program; draw(); box.scrollTop = 0; });
    if (!exe) group(T("Tasten-Panels"), list.saved.filter(function (g) { return g.keys; }), chooseKeys);
    group(T("Mit Gespeichertem"), list.saved);
    group(T("Weitere installierte"), list.more);
    if (!list.saved.length && !list.more.length) box.appendChild(el("p", "", T("Keine Spiele gefunden")));
    if (!exe && list.own.length) {
      box.appendChild(el("h2", "", T("Zugeordnete Programme")));
      list.own.forEach(function (o) { row(o.exe + " → " + o.name, T("Lösen"), function () { opt.send({ t: "view_unassign", exe: o.exe }); }); });
    }
    box.scrollTop = at;
  }
  function look(name) {                          // Name des laufenden Spiels, während hier ein anderes gezeigt wird
    if (bar) bar.remove();
    bar = null;
    api.locked = !!name;                         // der Hub nimmt dann keine Tasten an, die Seite soll auch nicht so tun
    if (!name) return;
    bar = el("div", "lookbar" + (opt.place ? "" : " low"));
    bar.setAttribute("role", "status");
    bar.appendChild(el("span", "", T("Nur ansehen – es läuft {0}", name)));
    bar.appendChild(button("act", T("Zurück##spiel"), function () { opt.send({ t: "view_set", game: null }); }));
    (opt.place || document.body).appendChild(bar);
  }

  api.start = function (o) { opt = o; };
  api.open = function () {
    if (box) return;
    list = exe = null;
    box = el("div");
    box.id = "games";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-label", T("Spiel wählen"));
    document.body.appendChild(box);
    api.isOpen = true;
    draw();
    opt.send({ t: "view_list" });
    if (opt.toggle) opt.toggle(true);
  };
  api.close = function () {
    if (!box) return;
    box.remove();
    box = exe = null;
    api.isOpen = false;
    if (opt.toggle) opt.toggle(false);
  };
  api.on = function (m) {
    if (keys && m.t === "view" && (m.view || m.game || {}).id === keys) {
      try { localStorage.setItem("game", keys); } catch (e) {}
      location.replace("/?tasten=1");
      return true;
    }
    if (/^(hello|game|view)$/.test(m.t)) keys = null;
    if (m.t === "view_list") { list = m; draw(); }
    else if (m.t === "hello" || m.t === "view") look(m.view && m.game && m.view.id !== m.game.id ? m.game.name : null);
    else if (m.t === "game") { look(null); if (m.game) api.close(); else if (box) opt.send({ t: "view_list" }); }
  };
  return api;
})();
