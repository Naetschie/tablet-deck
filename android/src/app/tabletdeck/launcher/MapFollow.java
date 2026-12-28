package app.tabletdeck.launcher;

import android.net.Uri;
import android.util.Log;
import android.webkit.WebView;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;

/**
 * "Tablet springt mit" (Karten-Kachel, Map Genie): Der Hub erkennt die im Spiel geöffnete Karte und schickt die eigene
 * Position. Diese Klasse fügt res/raw/mapfollow.js in die Kartenseite ein, nimmt auf Wunsch des Hubs einmal je Karte
 * das Vergleichsbild auf und zeigt die Position. Die Seite selbst bekommt keine Schnittstelle zur App: Alles läuft
 * über evaluateJavascript, Ergebnisse gehen als Text an den Hub und werden erst dort geprüft.
 */
class MapFollow {
    static final long READY_MS = 500, TAKE_MS = 250;
    static final int READY_TRIES = 120, MAX_TAKES = 2000;   // Einlesen: spätestens nach gut 8 min aufgeben
    static final long KEEP_MS = 6 * 3600_000L;              // so lange gilt die letzte Position nach einem Neuladen

    final HomeActivity a;
    final MapPane pane;
    String js;
    String readyUrl;      // Karte steht und nimmt Befehle an
    JSONObject pos;       // letzte Position (auch, wenn die Karte noch lädt)
    int gen;              // Seitenaufbau: ältere Abfragen enden
    boolean scanning;
    boolean again;        // nach dem Abbruch des Einlesens neu melden
    int takes;
    long posAt;
    boolean applied;      // pos auf dieser Seite schon gezeigt (nach einem Neuverbinden nicht noch einmal springen)

    MapFollow(HomeActivity a, MapPane pane) {
        this.a = a;
        this.pane = pane;
    }

    static boolean isMapGenie(String url) {
        String h = url == null ? null : Uri.parse(url).getHost();
        return h != null && (h.equals("mapgenie.io") || h.endsWith(".mapgenie.io"));
    }

    /** Neue Seite: alles Bisherige gilt nicht mehr. */
    void pageStarted() {
        gen++;
        readyUrl = null;
        scanning = false;
        again = false;
        applied = false;
    }

    /** Seite geladen: Hilfen einfügen und warten, bis die Karte gezeichnet ist. */
    void pageFinished(WebView w, String url) {
        if (!isMapGenie(url)) return;
        if (js == null) js = read();
        w.evaluateJavascript(js, null);
        waitReady(w, url, ++gen, 0);
    }

    void waitReady(WebView w, String url, int g, int n) {
        if (g != gen || w != pane.browser.web || n > READY_TRIES) return;
        w.evaluateJavascript("!!(window.__tdMap&&__tdMap.ready())", r -> {
            if (g != gen) return;
            if (!"true".equals(r)) {
                a.ui.postDelayed(() -> waitReady(w, url, g, n + 1), READY_MS);
                return;
            }
            readyUrl = url;
            apply();
            hello();
        });
    }

    /** Dem Hub die gezeigte Karte melden - auch nach jedem Neuverbinden (Hub-Neustart, Wechsel USB/WLAN). */
    void hello() {
        if (readyUrl == null) return;
        if (scanning) {          // der Hub kennt den Anfang nicht mehr: abbrechen und von vorn
            again = true;
            abort();
        } else if (pane.visible) send("map_ready", new JSONObject());
    }

    void abort() {
        if (pane.browser.web != null) pane.browser.web.evaluateJavascript("window.__tdMap&&__tdMap.abort()", null);
    }

    /** Kachel sichtbar: Verdeckt zeichnet die WebView nicht - Warten auf die Karte und Einlesen beginnen erst jetzt. */
    void shown() {
        WebView w = pane.browser.web;
        if (w == null) return;
        if (readyUrl != null) hello();
        else if (isMapGenie(w.getUrl())) pageFinished(w, w.getUrl());
    }

    void hidden() {
        if (scanning) abort();
    }

    /** Hub: Vergleichsbild dieser Karte aufnehmen. */
    void scan(String url) {
        WebView w = pane.browser.web;
        if (w == null || scanning || !pane.visible || readyUrl == null || !samePage(url, readyUrl)) return;
        int g = gen;
        scanning = true;
        takes = 0;
        w.evaluateJavascript("__tdMap.scan(" + JSONObject.quote(Txt.t("Karte wird einmalig eingelesen …")) + ")", r -> {
            if ("true".equals(r)) take(w, g);
            else scanning = false;
        });
    }

    void take(WebView w, int g) {
        if (g != gen || w != pane.browser.web) return;
        w.evaluateJavascript("__tdMap.take()", r -> {
            if (g != gen) return;
            String s = unquote(r);
            if (++takes == MAX_TAKES) abort();   // räumt in der Seite auf; danach kommt "done"
            if (s == null || s.equals("done") || takes > MAX_TAKES + 100) {
                scanning = false;
                if (again) {
                    again = false;
                    hello();
                }
                return;
            }
            boolean wait = s.equals("wait");
            if (!wait) try {
                JSONObject o = new JSONObject(s);
                String t = o.optString("t");
                if (t.equals("map_shot") || t.equals("map_scanned")) send(t, o);
            } catch (JSONException e) {
                Log.w(HomeActivity.TAG, "Karte: Antwort ungültig");
            }
            a.ui.postDelayed(() -> take(w, g), wait ? TAKE_MS : 20);
        });
    }

    /** Hub: eigene Position {game, url, lng, lat, dir?, view?}. Zeigt die Kachel gerade eine andere Karte, wechselt sie. */
    void show(JSONObject o) {
        if (applied && pos != null && pos.optLong("id") == o.optLong("id")) return;
        pos = o;
        posAt = android.os.SystemClock.elapsedRealtime();
        String url = o.optString("url");
        if (readyUrl != null && samePage(url, readyUrl)) apply();
        else pane.follow(o.optString("game"), url);   // apply() folgt, sobald die Karte steht
    }

    void apply() {
        WebView w = pane.browser.web;
        if (pos == null || w == null || android.os.SystemClock.elapsedRealtime() - posAt > KEEP_MS || readyUrl == null || !samePage(pos.optString("url"), readyUrl)) return;
        try {
            JSONObject o = new JSONObject().put("lng", pos.getDouble("lng")).put("lat", pos.getDouble("lat")).put("jump", true);
            if (pos.optBoolean("view")) o.put("view", true);
            if (pos.has("dir")) o.put("dir", pos.getDouble("dir"));
            applied = true;
            w.evaluateJavascript("window.__tdMap&&__tdMap.show(" + o + ")", null);
        } catch (JSONException e) {
            Log.w(HomeActivity.TAG, "Karte: Position ungültig");
        }
    }

    void send(String t, JSONObject o) {
        try {
            a.reportMap(o.put("t", t).put("url", readyUrl));
        } catch (JSONException ignored) {
        }
    }

    /** Gleiche Karte? Nur Host und Pfad zählen (?locationIds=… bleibt außen vor). */
    static boolean samePage(String x, String y) {
        Uri u = Uri.parse(x), v = Uri.parse(y);
        return u.getHost() != null && u.getHost().equals(v.getHost()) && u.getPath() != null
                && u.getPath().replaceAll("/+$", "").equals(v.getPath() == null ? "" : v.getPath().replaceAll("/+$", ""));
    }

    /** evaluateJavascript liefert Text als JSON-Zeichenkette. */
    static String unquote(String r) {
        try {
            Object o = new org.json.JSONTokener(r == null ? "null" : r).nextValue();
            return o instanceof String ? (String) o : null;
        } catch (JSONException e) {
            return null;
        }
    }

    String read() {
        try (InputStream in = a.getResources().openRawResource(R.raw.mapfollow)) {
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            for (int n; (n = in.read(buf)) > 0; ) b.write(buf, 0, n);
            return b.toString("UTF-8");
        } catch (java.io.IOException e) {
            Log.e(HomeActivity.TAG, "Karte: Hilfsskript fehlt: " + e);
            return "";
        }
    }
}
