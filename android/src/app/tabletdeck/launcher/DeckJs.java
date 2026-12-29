package app.tabletdeck.launcher;

import android.webkit.JavascriptInterface;

/**
 * JS-Schnittstelle "Deck" - ausschließlich für die unsichtbare Steuerseite /ctl.html (HomeActivity.ctlView,
 * die nur genau diese Hub-Seite laden kann). Aufrufe kommen auf einem Binder-Thread an und werden auf den
 * UI-Thread umgeleitet.
 */
public class DeckJs {
    private final HomeActivity a;

    DeckJs(HomeActivity a) {
        this.a = a;
    }

    @JavascriptInterface
    public void setMode(String id) {
        a.ui.post(() -> a.setMode(id));
    }

    @JavascriptInterface
    public void setTiles(String json) {
        a.ui.post(() -> a.setTiles(json, true));
    }

    @JavascriptInterface
    public void setStatus(boolean ok) {
        a.ui.post(() -> a.setStatus(ok));
    }

    /** Spiele mit Kartenanbietern und laufendes Spiel (Hub: games.json, Spielerkennung). */
    @JavascriptInterface
    public void setMaps(String json) {
        a.ui.post(() -> a.setMaps(json));
    }

    /** Editor am PC: Karte eines Spiels in der Karten-Kachel zeigen (nur Karten aus der Liste des Hubs). */
    @JavascriptInterface
    public void showMap(String game, String url) {
        a.ui.post(() -> a.showMap(game, url));
    }

    /** Eigene Position aus dem Spiel für die Karten-Kachel (bridge/mapfollow.py). */
    @JavascriptInterface
    public void mapPos(String json) {
        a.ui.post(() -> a.mapPos(json));
    }

    /** Karte in der Karten-Kachel laden, ohne die Kachel nach vorn zu holen. */
    @JavascriptInterface
    public void mapOpen(String game, String url) {
        a.ui.post(() -> a.mapOpen(game, url));
    }

    /** Karte im Panel (/merken/): Platz auf der Seite, siehe HomeActivity.panelMap. */
    @JavascriptInterface
    public void panelMap(String json) {
        a.ui.post(() -> a.panelMap(json));
    }

    /** Nummern und eigene Marken auf der Karte bzw. Karte an eine Stelle setzen. */
    @JavascriptInterface
    public void mapPins(String json) {
        a.ui.post(() -> a.mapPins(json));
    }

    /** Nur die Fundorte eines Materials zeigen {name, from, cats} oder wieder alles ("null"). */
    @JavascriptInterface
    public void mapFind(String json) {
        a.ui.post(() -> a.mapFind(json));
    }

    @JavascriptInterface
    public void mapGo(String json) {
        a.ui.post(() -> a.mapGo(json));
    }

    /** Welchen Spielen Karten für den Abgleich fehlen: {spiel: {have, all, now}}. */
    @JavascriptInterface
    public void mapState(String json) {
        a.ui.post(() -> a.mapState(json));
    }

    /** Karte einmalig für den Abgleich einlesen. */
    @JavascriptInterface
    public void mapScan(String url, double fine) {
        a.ui.post(() -> a.mapScan(url, fine));
    }

    @JavascriptInterface
    public void openUrl(String url) {
        a.ui.post(() -> a.openUrl(url));
    }

    /** Feste Ausrichtung (0..3 wie user_rotation, -1 = nicht anfassen), aus config.json des Hubs. */
    @JavascriptInterface
    public void setRotation(int r) {
        a.ui.post(() -> a.setRotation(r));
    }

    /** Betriebsart aus config.json des Hubs: "home" (Startbildschirm) oder "companion" (normale App). */
    @JavascriptInterface
    public void setTabletMode(String m) {
        a.ui.post(() -> a.setTabletMode(m));
    }

    /** Light-Modus für schwache Geräte (devices.json light am Hub). */
    @JavascriptInterface
    public void setLight(boolean on) {
        a.ui.post(() -> a.setLight(on));
    }

    /** Lautstärke des PCs (0..1) und stumm: Zustand des Ton-Knopfs. */
    @JavascriptInterface
    public void setVolume(double v, boolean mute) {
        a.ui.post(() -> a.setVolume(v, mute));
    }

    /** Headtracking (Kamera): Zustand und Ziel vom Hub. Einschalten kann nur ein Tipp am Tablet (HomeActivity). */
    @JavascriptInterface
    public void setCamera(String json) {
        try {
            org.json.JSONObject o = new org.json.JSONObject(json);
            String token = o.optString("token");
            if (!token.isEmpty() && !token.matches("[A-Za-z0-9_-]{16,64}")) return;
            a.ui.post(() -> a.setCamera(o.optString("state"), o.optInt("port"), token, o.optString("msg")));
        } catch (org.json.JSONException e) {
            android.util.Log.w(HomeActivity.TAG, "Kamera-Nachricht ungültig: " + e);
        }
    }

    /** Sprache der Oberfläche ("en"/"de"), Einstellung am Hub. */
    @JavascriptInterface
    public void setLang(String lang) {
        a.ui.post(() -> a.setLang(lang));
    }

    /** Farbschema des Geräts (bridge/themes.py): {"bg": "#0E1114", …}. */
    @JavascriptInterface
    public void setTheme(String json) {
        a.ui.post(() -> a.setTheme(json));
    }

    /** WLAN-Adressen des Hubs (kommt nur über USB, siehe Bridge ctl_handler). */
    @JavascriptInterface
    public void setWlan(String json) {
        try {
            org.json.JSONObject o = new org.json.JSONObject(json);
            org.json.JSONArray a = o.getJSONArray("hosts");
            java.util.List<String> hosts = new java.util.ArrayList<>();
            for (int i = 0; i < a.length(); i++) hosts.add(a.getString(i));
            if (a.length() > 0) this.a.link.setHosts(hosts, o.getInt("port"));
        } catch (Exception e) {
            android.util.Log.w(HomeActivity.TAG, "WLAN-Adressen ungültig: " + e);
        }
    }

    /** PC fährt herunter / schläft (nur im WLAN, per USB erledigt das adb). */
    @JavascriptInterface
    public void power(String action) {
        a.ui.post(() -> a.requestPower(action));
    }

    @JavascriptInterface
    public void reload() {
        a.ui.post(a::reloadAll);
    }

    @JavascriptInterface
    public void home() {
        a.ui.post(() -> a.startActivity(new android.content.Intent(a, HomeActivity.class)
                .addFlags(android.content.Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
                        | android.content.Intent.FLAG_ACTIVITY_NEW_TASK)));
    }

    @JavascriptInterface
    public String getMode() {
        String app = a.appState;   // andere App vorn (z. B. spacedesk) - auch nach Neuverbinden melden
        return app != null ? app : a.mode == null ? "" : a.mode;
    }
}
