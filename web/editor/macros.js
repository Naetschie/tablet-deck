"use strict";
// Reiter „Makros“: die Makros der Seite /merken/ (makros.json). Die Schritte bearbeitet der Makro-Baukasten aus
// panel.js. Gespeichert wird die ganze Liste auf einmal; der Hub prüft sie (bridge/macros.py).
(function () {
  var api = null, list = [], saved = "[]", games = [], sel = null, wanted = null, current = "", loaded = false;
  var pending = null, active = false, rev = "", newer = null;    // newer: Stand aus einem anderen Fenster, hier noch nicht übernommen
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function option(value, text) { var o = el("option", "", text); o.value = value; return o; }
  function isDirty() { return loaded && JSON.stringify(list) !== saved; }
  function selected() { return list.filter(function (m) { return m.id === sel; })[0]; }
  function gameName(id) {
    if (!id) return T("Für alle Spiele");
    return games.filter(function (g) { return g.id === id; }).map(function (g) { return g.name; })[0] || id;
  }

  function renderList() {
    var ul = $("macList");
    ul.textContent = "";
    list.forEach(function (m) {
      var li = el("li", m.id === sel ? "sel" : "");
      li.appendChild(el("span", "name", m.label || "–"));
      li.appendChild(el("span", "meta", gameName(m.game)));
      li.onclick = function () { sel = m.id; render(); };
      ul.appendChild(li);
    });
    if (!list.length) ul.appendChild(el("li", "dim", T("Noch keine Makros.")));
  }
  function state() {
    var d = isDirty();
    $("macSave").disabled = $("macRevert").disabled = !d;
    if (active) api.status(d ? T("Ungespeicherte Änderungen") : "", d ? "dirty" : "");
  }
  // Änderung im Baukasten: nur Liste und Knöpfe, die Eingabefelder bleiben (Fokus)
  function changed() { renderList(); state(); }
  function render() {
    PanelEditor.stopCapture();
    var m = selected();
    $("macEmpty").hidden = !!m;
    $("macEdit").hidden = !m;
    renderList();
    state();
    if (!m) return;
    $("macName").value = m.label;
    var gs = $("macGame");
    gs.textContent = "";
    gs.appendChild(option("", T("Für alle Spiele")));
    games.forEach(function (g) { gs.appendChild(option(g.id, g.name)); });
    gs.value = m.game;
    var box = $("macSteps");
    box.textContent = "";
    PanelEditor.macroBuilder(box, m, { changed: changed, render: render });
  }

  function add() {
    if (!loaded) return;
    var n = 1;
    while (list.some(function (m) { return m.id === "m" + n; })) n++;
    var game = wanted !== null ? wanted : current;
    list.push({ id: "m" + n, game: game || "", label: T("MAKRO"), macro: [{ wait: 200 }] });
    sel = "m" + n;
    render();
    $("macName").focus();
    $("macName").select();
  }
  function save() {
    if (!isDirty() || pending !== null) return;      // läuft schon: erst die Antwort abwarten
    if (!api.isOpen()) { api.status(T("Keine Verbindung zur Bridge – nicht gespeichert"), "err"); return; }
    pending = JSON.stringify(list);
    api.send({ t: "macros_save", macros: list, rev: rev });
  }
  function take(m) { list = m.macros; saved = JSON.stringify(list); rev = m.rev; newer = null; }
  function onMessage(m) {
    if (m.t === "macros") {
      games = m.games;
      current = m.current || "";
      PanelEditor.setKeys(m.keys, m.media);
      var dl = $("keyNames");
      dl.textContent = "";
      m.keys.forEach(function (k) { dl.appendChild(option(k, "")); });
      if (loaded && m.rev === rev) return true;       // nichts Neues: Eingabefelder und Meldung bleiben stehen
      if (isDirty() && JSON.stringify(m.macros) !== JSON.stringify(list)) newer = m; else take(m);
      loaded = true;
      if (!selected()) {
        var first = list.filter(function (x) { return wanted && x.game === wanted; })[0] || list[0];
        sel = first ? first.id : null;
      }
      if (active) render();
      return true;
    }
    if (m.t === "macros_saved") {
      saved = pending;
      pending = null;
      rev = m.rev;
      state();
      if (active && !isDirty()) api.status(T("Gespeichert – Tablet aktualisiert sich"), "ok");
      return true;
    }
    if (m.t === "error" && /^macros_/.test(m.req || "")) {
      pending = null;
      api.status(T("Nicht gespeichert: {0}", m.msg), "err");
      return true;
    }
    return false;
  }

  function init(a) {
    api = a;
    $("macAdd").onclick = add;
    $("macSave").onclick = save;
    $("macRevert").onclick = function () {
      if (!isDirty() || !confirm(T("Alle ungespeicherten Änderungen verwerfen?"))) return;
      if (newer) take(newer); else list = JSON.parse(saved);
      if (!selected()) sel = list[0] ? list[0].id : null;
      render();
    };
    $("macDelete").onclick = function () {
      var m = selected();
      if (!m || !confirm(T("Makro „{0}“ löschen?", m.label))) return;
      list.splice(list.indexOf(m), 1);
      sel = list[0] ? list[0].id : null;
      render();
    };
    $("macName").oninput = function () { var m = selected(); if (m) { m.label = this.value; changed(); } };
    $("macGame").onchange = function () { var m = selected(); if (m) { m.game = this.value; changed(); } };
  }
  function onOpen() { pending = null; api.send({ t: "macros_get" }); }
  function activate() { active = true; if (api.isOpen()) api.send({ t: "macros_get" }); if (loaded) render(); }
  function deactivate() { active = false; PanelEditor.stopCapture(); }
  // Vom Tablet geöffnet („+ Neu“): neue Makros gelten zuerst für dieses Spiel
  function preset(game) { wanted = game; }
  function canLeave() {
    return !isDirty() || confirm(T("Die Makros haben ungespeicherte Änderungen.\nTrotzdem den Reiter wechseln? (Die Änderungen bleiben hier erhalten.)"));
  }

  window.MacrosEditor = { init: init, onOpen: onOpen, onMessage: onMessage, activate: activate, deactivate: deactivate,
    canLeave: canLeave, isDirty: isDirty, save: save, preset: preset };
})();
