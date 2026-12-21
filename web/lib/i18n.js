"use strict";
// Texte der Oberfläche: Der deutsche Text ist der Schlüssel, /lib/lang.js (vom Hub) liefert dazu das Wörterbuch.
// T("Seite {0} löschen", titel) -> Text in der eingestellten Sprache; ohne Eintrag bleibt er deutsch.
// "##…" am Schlüssel unterscheidet gleich geschriebene Wörter (T("Höhe##size")) und wird nie angezeigt.
(function (root) {
  var data = root.I18N || {}, dict = data.dict || {};
  function T(key) {
    var args = arguments, s = Object.prototype.hasOwnProperty.call(dict, key) ? dict[key] : String(key).replace(/##\w+$/, "");
    return args.length < 2 ? s : s.replace(/\{(\d+)\}/g, function (m, i) { return +i + 1 < args.length ? String(args[+i + 1]) : m; });
  }
  T.lang = data.lang || "de";
  T.locale = T.lang === "de" ? "de-DE" : "en-US";                     // Zahlen
  T.dec = function (s) { return T.lang === "de" ? String(s).replace(".", ",") : String(s); };   // "1.5" -> "1,5"
  root.T = T;
})(typeof window !== "undefined" ? window : globalThis);
