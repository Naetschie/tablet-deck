"use strict";
// Einstellungen, Abschnitt „Mit Freunden teilen“: Anmelden mit Discord, Runden anlegen, beitreten, verwalten (bridge/koop.py).
// Namen von Runden und Spielern kommen von anderen Leuten: nur als textContent, nie als HTML.
(function () {
  var drawn = "", drawnGames = "";                            // was gerade gezeichnet ist
  var api = null, now = null, open = null, invite = null;    // open: Runde, deren Verwaltung aufgeklappt ist; invite: {text, round}
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(key, text, fn, label) {                      // key: findet den Knopf nach dem Neuzeichnen wieder (Tastaturfokus)
    var b = el("button", "ghost", text);
    b.type = "button"; b.dataset.key = key;
    if (label) b.setAttribute("aria-label", label);
    b.onclick = function () { b.disabled = true; fn(b); };
    return b;
  }
  function send(o) { $("koErr").textContent = ""; api.send(o); }
  function redraw() { drawn = ""; render(); }                 // gesperrte Knöpfe und Auswahl wieder auf den echten Stand
  function ask(what, o, sure) {
    if (sure && !confirm(sure)) { redraw(); return; }
    o = o || {}; o.t = "koop_do"; o.do = what;
    send(o);
  }
  function gameName(id) { return api.games().filter(function (g) { return g.id === id; }).map(function (g) { return g.name; })[0] || id; }
  function lastSeen(p) {
    if (p.on) return T("online");
    var min = Math.round(p.age / 60000);
    return min < 2 ? T("gerade eben") : min < 60 ? T("vor {0} Min.", min) : min < 2880 ? T("vor {0} Std.", Math.round(min / 60)) : T("vor {0} Tagen", Math.round(min / 1440));
  }

  function manage(r, me) {
    var box = el("div", "manage");
    r.players.forEach(function (p) {
      var row = el("div", "row");
      row.appendChild(el("span", "name", p.name));
      row.appendChild(el("span", "meta", p.id === me ? T("du") : lastSeen(p)));
      if (r.lead && p.id !== me) row.appendChild(button(r.id + "-kick-" + p.id, T("Entfernen"), function () {
        ask("kick", { round: r.id, person: p.id }, T("{0} aus „{1}“ entfernen?\nDie bisherige Einladung gilt danach nicht mehr.", p.name, r.name));
      }, T("{0} entfernen", p.name)));
      box.appendChild(row);
    });
    var acts = el("div", "row");
    if (r.lead) {
      acts.appendChild(button(r.id + "-invite", T("Neue Einladung"), function () { ask("invite", { round: r.id }); }));
      acts.appendChild(button(r.id + "-rename", T("Umbenennen"), function () {
        var name = prompt(T("Neuer Name der Runde"), r.name);
        if (name && name.trim() && name.trim() !== r.name) ask("rename", { round: r.id, name: name.trim() }); else redraw();
      }));
      acts.appendChild(button(r.id + "-delete", T("Runde löschen"), function () {
        ask("delete", { round: r.id }, T("„{0}“ für alle löschen?\nDas lässt sich nicht rückgängig machen.", r.name));
      }));
    } else acts.appendChild(button(r.id + "-leave", T("Verlassen"), function () { ask("leave", { round: r.id }, T("„{0}“ verlassen?\nZurück kommst du nur mit einer Einladung.", r.name)); }));
    box.appendChild(acts);
    return box;
  }

  function choice(game, r) {                                   // eine Zeile zum Auswählen, r fehlt: keine Runde
    var li = el("li"), lab = el("label", "inline"), radio = document.createElement("input");
    radio.type = "radio"; radio.name = "koop-" + game; radio.checked = (now.active[game] || "") === (r ? r.id : "");
    radio.dataset.key = game + "-" + (r ? r.id : "");
    radio.onchange = function () { send({ t: "koop_active", game: game, round: r ? r.id : null }); };
    lab.appendChild(radio); lab.appendChild(el("span", "name", r ? r.name : T("keine")));
    li.appendChild(lab);
    if (!r) return li;
    var on = r.players.filter(function (p) { return p.on; }).length;
    li.appendChild(el("span", "meta", r.players.length === 1 ? T("nur du") : T("{0} Spieler, {1} online", r.players.length, on)));
    var b = button(r.id + "-open", r.lead ? T("Verwalten") : T("Ansehen"), function () { open = open === r.id ? null : r.id; redraw(); });
    b.setAttribute("aria-expanded", String(open === r.id));
    li.appendChild(b);
    if (open === r.id) li.appendChild(manage(r, now.account.person));
    return li;
  }

  function render() {
    if (!now) return;
    var acc = now.account, st = now.state;
    $("koOn").checked = now.on;
    $("koReport").checked = now.report;
    $("koCrash").checked = now.crash;
    $("koBody").hidden = !now.on;
    if (document.activeElement !== $("koServer")) $("koServer").value = now.server;
    $("koState").textContent = now.why || (st === "connecting" ? T("Verbinde …") : "");
    $("koLogin").hidden = !!acc || st === "login" || st === "connecting";
    $("koWait").hidden = st !== "login";
    $("koCode").textContent = now.code || "…";
    $("koLink").hidden = !now.url;
    if (now.url) $("koLink").href = now.url; else $("koLink").removeAttribute("href");
    $("koIn").hidden = !acc;
    $("koJoinRow").hidden = st === "login";
    var to = invite && acc && acc.rounds.filter(function (r) { return r.id === invite.round; })[0];
    $("koInvite").hidden = !to;
    if (to) {
      $("koInviteFor").textContent = T("Einladung zu „{0}“ für deine Freunde. Wer sie hat, kann beitreten:", to.name);
      $("koInviteOut").value = invite.text;
    }
    if (!acc) return;
    $("koWho").textContent = T("Angemeldet als {0}", acc.name);
    $("koOthers").hidden = acc.devices < 2;
    $("koOwn").textContent = T("{0} von {1} eigenen Runden", acc.own, acc.limit);
    $("koNew").disabled = acc.own >= acc.limit;
    drawGames();
    drawRounds(acc);
  }

  function drawRounds(acc) {                                   // nur bei Änderungen, und der Tastaturfokus bleibt, wo er war
    var what = JSON.stringify([acc.rounds, acc.person, now.active, open]);
    if (what === drawn) return;
    drawn = what;
    var list = $("koRounds"), had = list.contains(document.activeElement) ? document.activeElement.dataset.key : null, games = [];
    list.textContent = "";
    acc.rounds.forEach(function (r) { if (games.indexOf(r.game) < 0) games.push(r.game); });
    games.forEach(function (g) {
      list.appendChild(el("h4", "", gameName(g)));
      var ul = el("ul"); ul.setAttribute("aria-label", gameName(g));
      acc.rounds.filter(function (r) { return r.game === g; }).forEach(function (r) { ul.appendChild(choice(g, r)); });
      ul.appendChild(choice(g, null));
      list.appendChild(ul);
    });
    if (!games.length) list.appendChild(el("p", "hint", T("Noch keine Runde. Leg eine an oder füge die Einladung eines Freundes ein.")));
    list.querySelectorAll("[data-key]").forEach(function (x) { if (x.dataset.key === had) x.focus(); });
  }

  function drawGames() {
    var games = api.games(), what = JSON.stringify(games.map(function (g) { return [g.id, g.name]; }));
    if (what === drawnGames) return;
    drawnGames = what;
    var sel = $("koGame"), was = sel.value;
    sel.textContent = "";
    games.forEach(function (g) { var o = el("option", "", g.name); o.value = g.id; sel.appendChild(o); });
    sel.value = was || api.game() || "";
    if (!sel.value && sel.options.length) sel.selectedIndex = 0;
  }

  function copy() {
    var out = $("koInviteOut");
    out.select();
    var done = function () { api.status(T("Einladung kopiert"), "ok"); };
    if (navigator.clipboard) navigator.clipboard.writeText(out.value).then(done, function () { document.execCommand("copy"); done(); });
    else { document.execCommand("copy"); done(); }
  }

  function onMessage(m) {
    if (m.t === "koop") { now = m; render(); return true; }
    if (m.t === "koop_done") {
      if (m.invite) invite = { text: m.invite, round: m.round };
      if (m.do === "create") $("koName").value = "";
      if (m.do === "join") $("koJoinIn").value = "";
      redraw();
      return true;
    }
    if (m.t === "error" && typeof m.req === "string" && m.req.slice(0, 4) === "koop") {
      redraw();
      $("koErr").textContent = m.msg;                         // bleibt bis zur nächsten Aktion stehen
      return true;
    }
    return false;
  }

  function init(a) {
    api = a;
    $("koOn").onchange = function () { send({ t: "koop_set", on: this.checked }); };
    $("koCrash").onchange = function () { send({ t: "koop_crash", on: this.checked }); };
    $("koReport").onchange = function () { send({ t: "koop_report", on: this.checked }); };
    $("koServer").onchange = function () { send({ t: "koop_set", server: this.value }); };
    $("koLogin").onclick = function () { send({ t: "koop_login" }); };
    $("koCancel").onclick = function () { send({ t: "koop_set" }); };
    $("koLogout").onclick = function () { ask("logout"); };
    $("koOthers").onclick = function () { ask("logout_others", {}, T("Alle anderen PCs abmelden, die mit deinem Konto verbunden sind?")); };
    $("koForget").onclick = function () {
      ask("forget_me", {}, T("Dein Konto auf dem Koop-Server löschen?\nDeine eigenen Runden verschwinden für alle Mitspieler. Das lässt sich nicht rückgängig machen."));
    };
    $("koJoin").onclick = function () { ask("join", { invite: $("koJoinIn").value }); };
    $("koNew").onclick = function () { ask("create", { name: $("koName").value.trim(), game: $("koGame").value }); };
    $("koCopy").onclick = copy;
  }
  function onOpen() { invite = null; open = null; drawn = drawnGames = ""; send({ t: "koop" }); }

  window.KoopEditor = { init: init, onOpen: onOpen, onMessage: onMessage };
})();
