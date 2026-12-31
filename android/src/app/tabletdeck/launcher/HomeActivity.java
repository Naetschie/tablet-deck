package app.tabletdeck.launcher;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.KeyguardManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * Startbildschirm des Tablets: Moduskacheln unten, darüber je Web-Modus eine WebView, die im Speicher
 * bleibt (sofortiges Umschalten).
 *
 * Sicherheit (Tablet läuft mit SELinux permissive, siehe docs/tablet-setup.md): Web-Kacheln dürfen ausschließlich ihren
 * eigenen Dienst am PC ansprechen (http://localhost:<port>, per adb reverse; Standard: der Hub 8765) -
 * jede andere Anfrage (auch iframes, POST, Unterressourcen) wird in shouldInterceptRequest blockiert.
 * Kacheln enthalten nur Port und Pfad, die URL baut die App selbst. Die JS-Schnittstelle "Deck" bekommt
 * nur die unsichtbare Steuerseite /ctl.html. Fremde Webseiten zeigt nur die Web-Kachel (BrowserPane).
 */
public class HomeActivity extends Activity {
    static final String TAG = "TabletDeck";
    static final String CTL_PATH = "/ctl.html";
    static final int HUB_PORT = 8765;
    static final Pattern PATH_OK = Pattern.compile("^/[A-Za-z0-9/._-]*(\\?[A-Za-z0-9=&._-]*)?$");
    // Farben wie web/lib/tokens.css ("Clean Dark"); Flächen, Text und Akzent ändert das Farbschema (setTheme)
    static int BG = 0xFF0E1114, PANEL = 0xFF161A1F, S2 = 0xFF1E242B, S3 = 0xFF28313B, LINE = 0xFF2B343E,
            TEXT = 0xFFE8ECF0, ACCENT = 0xFF4FB3FF, ACCENT_TX = 0xFF04121D, DIM = 0xFF9AA6B2;
    // Zustände bleiben in jedem Schema gleich
    static final int OK = 0xFF3DDC84, BAD = 0xFFE5484D, WLAN = 0xFF4FB3FF;
    static final Pattern THEME_KEY = Pattern.compile("[a-zA-Z0-9]{1,10}"),
            THEME_VALUE = Pattern.compile("#[0-9A-Fa-f]{6}|rgba\\([0-9., ]{5,30}\\)");
    String theme = "";       // zuletzt angewandtes Farbschema (JSON vom Hub)
    boolean mapsStale;       // Karten-Kachel trägt noch das alte Schema: beim Verlassen neu bauen

    static HomeActivity current;   // für den PairingReceiver
    final Handler ui = new Handler(Looper.getMainLooper());
    final Map<String, WebView> webViews = new LinkedHashMap<>();
    final List<Tile> tiles = new ArrayList<>();
    FrameLayout content;
    LinearLayout bar, root, railTiles;
    View railEdge;
    MapPane maps;
    SoundPane sound;       // Ton-Feld über der aktuellen Ansicht (beim ersten Öffnen gebaut)
    android.widget.ImageView soundIcon;
    View soundButton;
    BrightPane bright;     // Helligkeits-Feld (beim ersten Öffnen gebaut)
    android.widget.ImageView brightIcon;
    View brightButton;
    int volume = -1;       // Lautstärke des PCs in Prozent (-1 = unbekannt)
    boolean muted;
    boolean soundHub;      // der Hub kennt /ton/ (meldet volume oder theme); bei einem älteren bleibt der Knopf weg
    HeadCam cam;           // läuft nur nach einem Tipp auf den Kamera-Knopf (Headtracking, optional)
    boolean camHub;        // Hub bietet Headtracking an (eingerichtet, Hauptgerät, USB); sonst kein Knopf
    int camState = CAM_OFF;
    static final int CAM_OFF = 0, CAM_WAIT = 1, CAM_ON = 2, CAM_NOFACE = 3;
    static final int CAM_REQUEST = 7;
    android.widget.ImageView camIcon;
    View camButton;
    long soundGone;        // letzter Renderer-Absturz der Ton-Seite
    String mapsData;   // letzte Karten-Daten vom Hub (für eine später erzeugte MapPane)
    View statusDot;
    boolean everConnected, autoOffArmed;
    /** Begleit-Modus (ohne Root): normale App statt Startbildschirm, kein Ausschalten, schließt sich ohne PC. */
    boolean companion;
    /** Light-Modus (schwache Geräte, vom Hub pro Gerät): Karte in geringerer Auflösung, verdeckte Seiten freigeben,
     *  Hub-Seiten ohne Effekte. Zuletzt bekannter Stand liegt in den Einstellungen (Start ohne Hub). */
    boolean light;
    static final long NO_HUB_MS = 60_000, NO_HUB_WARN_S = 10;
    View noHubBanner;
    TextView noHubText;
    boolean noHubPending;
    int noHubLeft;
    final Runnable ctlWatchdog = this::checkCtl;
    boolean ctlWatchdogOn;   // läuft (Handler.hasCallbacks gibt es erst ab Android 10)
    int ctlReloads, ctlKills;   // Neuladeversuche / Renderer-Beendigungen seit der letzten Verbindung

    void checkCtl() {
        ctlWatchdogOn = false;   // erst wieder an, wenn neu aufgezogen (auch falls hier etwas wirft)
        if (!connected && ctlView != null && !isDestroyed()) {
            // Hub antwortet, Steuerseite bleibt trotzdem getrennt: WebView-Renderer hängt (z. B. nach Tagen
            // Laufzeit mit vollem Speicher) - Neuladen hilft dann nicht, Renderer beenden; onRenderProcessGone
            // baut die WebViews neu auf
            boolean hubUp = link != null
                    && android.os.SystemClock.elapsedRealtime() - link.hubSeen < 10_000;
            // Android 8/9 kann den Renderer nicht beenden: dort bleibt es beim Neuladen
            android.webkit.WebViewRenderProcess rp = android.os.Build.VERSION.SDK_INT >= 29
                    ? ctlView.getWebViewRenderProcess() : null;
            // höchstens 2-mal je Ausfall: bleibt die Seite aus anderem Grund getrennt (WebSocket abgelehnt), sonst
            // alle 60 s Panel, Karten und Web-Kachel mitgerissen (gemeinsamer Renderer)
            if (hubUp && rp != null && ctlKills < 2 && ++ctlReloads >= 3) {
                ctlReloads = 0;
                ctlKills++;
                Log.w(TAG, "Steuerseite trotz erreichbarem Hub getrennt - Renderer wird beendet");
                if (rp.terminate()) {
                    // onRenderProcessGone -> createCtlView() zieht den Watchdog neu auf; falls der Rückruf
                    // ausbleibt, läuft die Kette trotzdem weiter
                    ctlWatchdogOn = true;
                    ui.postDelayed(ctlWatchdog, 20000);
                    return;
                }
            }
            Log.w(TAG, "Steuerseite seit 20 s getrennt - lade neu (Hub " + (hubUp ? "erreichbar" : "weg")
                    + (ctlKills >= 2 ? ", Beendigungen ausgeschöpft" : ", Versuch " + ctlReloads)
                    + ", Renderer " + (rp != null) + ")");
            ctlView.reload();
            ctlWatchdogOn = true;
            ui.postDelayed(ctlWatchdog, 20000);
        }
    }
    TextView statusText;
    WebView ctlView;
    String mode;
    boolean launchedExternal;
    volatile boolean connected;
    BrowserPane browser;
    HubLink link;   // USB oder WLAN (Basisadresse des Hubs)
    boolean hubTilesSeen;   // erste Kacheln vom Hub: Startkachel anzeigen (statt der eingebauten Standards)

    static class Tile {
        String id, title, type, path, pkg, icon;
        int port;
        boolean start, small;

        /**
         * null, wenn ungültig. Web-Kacheln: Port eines Dienstes am PC (Standard Hub) und Pfad, keine
         * vollständige URL. browser: Web-Kachel für fremde Seiten. start: beim Start angezeigt.
         */
        static Tile of(JSONObject o) {
            Tile t = new Tile();
            t.id = o.optString("id");
            t.title = o.optString("title", t.id);
            t.type = o.optString("type", "web");
            t.path = o.optString("path", "");
            t.pkg = o.optString("pkg", "");
            t.icon = o.optString("icon", "");
            t.port = o.optInt("port", HUB_PORT);
            t.start = o.optBoolean("start", false);
            t.small = o.optBoolean("small", false);   // nur Symbol, unten in der Leiste
            if (t.id.isEmpty()) return null;
            if (t.type.equals("web"))
                return PATH_OK.matcher(t.path).matches() && !t.path.contains("..") && t.port >= 1024
                        && t.port <= 65535 ? t : null;
            if (t.type.equals("app")) return t.pkg.matches("[A-Za-z0-9_.]+") ? t : null;
            if (t.type.equals("browser") || t.type.equals("maps")) return t;
            return null;
        }

        /**
         * Hub-Kacheln über den aktuellen Weg (USB/WLAN). Andere PC-Dienste (z. B. MoBro-Dashboard): per USB
         * über adb reverse (localhost), im WLAN direkt über die LAN-Adresse des PCs - unverschlüsselt, nur
         * Anzeige; das Kopplungs-Cookie ist im WLAN "Secure" und geht nie über diese http-Verbindung.
         */
        String url(String hub) {
            if (port == HUB_PORT) return hub + path;
            return "http://" + serviceHost(hub) + ":" + port + path;
        }
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        Txt.load(this);
        // FLAG_KEEP_SCREEN_ON nur, solange der PC verbunden ist (setStatus). Am USB-Strom hält zusätzlich
        // "svc power stayon true" (Bridge) den Bildschirm an.
        // Panel soll ohne Entsperren bedienbar sein (Sperrbildschirm ist per locksettings ohnehin aus)
        if (android.os.Build.VERSION.SDK_INT >= 27) setShowWhenLocked(true);
        else getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED);
        // Kein setTurnScreenOn: Die Bridge legt das Tablet beim Herunterfahren des PCs schlafen - ein
        // turnScreenOn-Fenster würde es beim nächsten Sichtbarwerden sofort wieder wecken. Aufwecken
        // übernimmt die Bridge beim Verbinden (KEYCODE_WAKEUP).
        // Mit PIN/Muster nicht wegfordern: Android legte sonst die PIN-Abfrage über das Panel. Die App liegt dann
        // vor dem Sperrbildschirm, alles andere am Gerät bleibt gesperrt.
        KeyguardManager km = getSystemService(KeyguardManager.class);
        if (!km.isKeyguardSecure()) km.requestDismissKeyguard(this, null);

        // Handys mit Notch: Inhalt bis in den Kamera-Ausschnitt (sonst bleibt dort ein schwarzer Balken)
        if (android.os.Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams wa = getWindow().getAttributes();
            wa.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            getWindow().setAttributes(wa);
        }
        loadTheme(getSharedPreferences("deck", MODE_PRIVATE).getString("theme", ""));
        soundHub = getSharedPreferences("deck", MODE_PRIVATE).getBoolean("sound_hub", false);
        root = new LinearLayout(this);
        root.setBackgroundColor(BG);
        // Leiste mit den Modi: quer links, hochkant unten (layoutRail); daneben bzw. darüber der Inhalt
        bar = new LinearLayout(this);
        bar.setBackgroundColor(PANEL);
        railEdge = new View(this);
        railEdge.setBackgroundColor(LINE);
        content = new FrameLayout(this);
        bottomBar = isPortrait();
        layoutRail();
        setContentView(root);

        current = this;
        companion = getSharedPreferences("deck", MODE_PRIVATE).getBoolean("companion", false);
        light = getSharedPreferences("deck", MODE_PRIVATE).getBoolean("light", false);
        applyTabletMode();
        // Wecker eines früheren Launcher-Prozesses verwerfen (sonst ginge das Tablet aus, bevor die
        // Verbindung wieder steht)
        AutoOffReceiver.disarm(this);
        link = new HubLink(this, new HubLink.Listener() {
            @Override
            public void onSwitch(String base) {
                ui.post(() -> onHubSwitch(base));
            }

            @Override
            public boolean isConnected() {
                return connected;
            }
        });
        setTiles(defaultTiles(), false);
        hideSystemBars();
        // Steuerseite erst laden, wenn das Kopplungs-Cookie sicher gesetzt ist
        applySecret(this::createCtlView);
        link.start();
        // Liegengebliebene Schlaf-/Aus-Anfrage (hardening war nicht aktiv) nicht nach dem Start ausführen
        new java.io.File(getFilesDir(), "power_request").delete();
    }

    /**
     * Schlafen/Ausschalten auf Wunsch des PCs (WLAN-Betrieb). Der Launcher hat dafür keine Rechte und
     * bekommt auch kein Root: Er legt nur eine Anfrage in seinem privaten Ordner ab, das Root-Modul
     * hardening führt sie aus (prüft alle 2 s, nur "sleep", "shutdown" oder "wake").
     */
    void requestPower(String action) {
        if (companion) {
            Log.i(TAG, "Begleit-Modus: Power-Anfrage '" + action + "' ohne Wirkung (kein Root)");
            return;
        }
        if (!"sleep".equals(action) && !"shutdown".equals(action) && !"wake".equals(action)) return;
        if (!"wake".equals(action)) getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        try (java.io.FileOutputStream f = new java.io.FileOutputStream(new java.io.File(getFilesDir(), "power_request"))) {
            f.write(action.getBytes("UTF-8"));
        } catch (java.io.IOException e) {
            Log.w(TAG, "Power-Anfrage nicht ablegbar: " + e);
        }
    }

    String hub() {
        return link == null ? HubLink.USB : link.base();
    }

    /** Weg zum Hub gewechselt (USB <-> WLAN): Cookie für den neuen Weg, Steuerseite und Hub-Seiten neu laden. */
    int switchGen;   // verwirft Rückrufe veralteter Wechsel (schnelles Hin und Her)

    void onHubSwitch(String base) {
        if (isDestroyed() || current != this) return;
        int gen = ++switchGen;
        applySecret(() -> {
            if (isDestroyed() || gen != switchGen) return;
            if (ctlView != null) {
                root.removeView(ctlView);
                ctlView.destroy();
                ctlView = null;
            }
            createCtlView();
            for (String id : new ArrayList<>(webViews.keySet())) removeWebView(id);   // alle: neue Adressen
            if (browser != null) browser.hubChanged();
            resetSound();
            Tile cur = mode == null ? null : find(mode);
            if (cur != null && cur.type.equals("web")) showWeb(cur);
            setStatus(connected);
        });
    }

    /** Vom PairingReceiver: neues Geheimnis -> Cookie setzen und alle Verbindungen neu aufbauen. */
    void onPaired() {
        applySecret(() -> {
            if (ctlView != null) ctlView.reload();
            reloadAll();
        });
    }

    /**
     * Kopplung mit dem Hub: Das Geheimnis kommt per ADB über den PairingReceiver (nur ADB-Shell darf ihn
     * aufrufen) und liegt in den App-Einstellungen. Hier wird es als HttpOnly-Cookie für den Hub gesetzt -
     * der Hub nimmt /ws und /ctl nur damit an; Seiten-Skripte können es nicht lesen.
     * then: läuft, sobald das Cookie gesetzt ist (oder sofort, wenn noch keine Kopplung besteht).
     */
    void applySecret(Runnable then) {
        String secret = getSharedPreferences("deck", MODE_PRIVATE).getString("secret", null);
        if (secret == null) {
            then.run();
            return;
        }
        android.webkit.CookieManager cm = android.webkit.CookieManager.getInstance();
        String base = hub();
        // Über WLAN nur mit Secure (geht ausschließlich über TLS)
        String attrs = base.startsWith("https:") ? "; Path=/; Secure; HttpOnly; SameSite=Strict"
                : "; Path=/; HttpOnly; SameSite=Strict";
        // Gerätekennung (vom Hub per ADB, siehe PairingReceiver) als zweites Cookie: ordnet auch WLAN-
        // Verbindungen dem Gerät zu (Hauptgerät, Ausrichtung). Ohne Kennung bleibt das Cookie weg.
        String dev = getSharedPreferences("deck", MODE_PRIVATE).getString("device_id", null);
        cm.setCookie(base, "deck=" + secret + attrs, ok -> {
            if (dev == null) {
                cm.flush();
                then.run();
                return;
            }
            cm.setCookie(base, "deckdev=" + dev + attrs, ok2 -> {
                cm.flush();
                then.run();
            });
        });
    }

    static String defaultTiles() {
        return "[{\"id\":\"panel\",\"title\":\"Panel\",\"type\":\"web\",\"path\":\"/\"}," +
                "{\"id\":\"settings\",\"title\":\"Android\",\"type\":\"app\",\"pkg\":\"com.android.settings\"}]";
    }

    /** Unsichtbare Steuerseite: hält den WebSocket /ctl zum Hub und ruft die JS-Schnittstelle auf. */
    @SuppressLint("AddJavascriptInterface")
    void createCtlView() {
        ctlView = newHubWebView(CTL_PATH, HUB_PORT);
        ctlView.addJavascriptInterface(new DeckJs(this), "Deck");
        root.addView(ctlView, new LinearLayout.LayoutParams(1, 1));
        ctlView.loadUrl(hub() + CTL_PATH);
        // Watchdog auch beim ersten Laden (fehlt ctl.js, meldet niemand "getrennt")
        ui.removeCallbacks(ctlWatchdog);
        ctlWatchdogOn = !connected;
        if (ctlWatchdogOn) ui.postDelayed(ctlWatchdog, 20000);
    }

    // ------------------------------------------------------------------ Kacheln / Modi

    /** Kacheln neu setzen (JSON-Array). Startet nie eine App; vorhandene WebViews bleiben erhalten. */
    void setTiles(String json, boolean fromHub) {
        List<Tile> next = new ArrayList<>();
        try {
            JSONArray a = new JSONArray(json);
            for (int i = 0; i < a.length(); i++) {
                Tile t = Tile.of(a.getJSONObject(i));
                if (t == null) Log.w(TAG, "Kachel ungültig, ignoriert: " + a.get(i));
                else next.add(t);
            }
        } catch (Exception e) {
            Log.e(TAG, "Kacheln ungültig", e);
            return;
        }
        Tile firstWeb = null;
        for (Tile t : next) if (t.type.equals("web") && t.start) { firstWeb = t; break; }
        if (firstWeb == null) for (Tile t : next) if (t.type.equals("web")) { firstWeb = t; break; }
        if (firstWeb == null) return;   // ohne Web-Kachel bliebe der Bildschirm leer
        tiles.clear();
        tiles.addAll(next);
        // Ports weiterer PC-Dienste merken: die Tablet-Firewall (hardening) gibt sie im WLAN zum Hub frei.
        // Nur mit den Kacheln vom Hub (die eingebauten Standards beim Start hätten die Freigabe kurz entfernt).
        if (fromHub) {
            StringBuilder ports = new StringBuilder();
            for (Tile t : next)
                if (t.type.equals("web") && t.port != HUB_PORT) ports.append(ports.length() > 0 ? "," : "").append(t.port);
            getSharedPreferences("deck", MODE_PRIVATE).edit().putString("wlan_service_ports", ports.toString()).apply();
        }
        for (String id : new ArrayList<>(webViews.keySet())) {
            Tile t = find(id);
            if (t == null || !t.type.equals("web")) removeWebView(id);
        }
        buildBar();
        Tile cur = mode == null || !hubTilesSeen && fromHub ? null : find(mode);
        if (fromHub) hubTilesSeen = true;
        if (cur != null && cur.type.equals("browser")) showBrowser(cur);
        else if (cur != null && cur.type.equals("maps")) showMaps(cur);
        else showWeb(cur != null && cur.type.equals("web") ? cur : firstWeb);
        if (find("maps") == null && (maps == null || maps.getVisibility() != View.VISIBLE)) dropMaps();   // im Panel darf sie bleiben
        if (browserTile() == null && browser != null) {
            content.removeView(browser);
            browser.destroy();
            browser = null;
        }
    }

    Tile find(String id) {
        for (Tile t : tiles) if (t.id.equals(id)) return t;
        return null;
    }

    /** Ein Hintergrund-Thread für alle Cookie-Sicherungen; überlappende Aufrufe fallen zusammen. */
    private static final java.util.concurrent.ExecutorService COOKIE_IO =
            java.util.concurrent.Executors.newSingleThreadExecutor();
    private static final java.util.concurrent.atomic.AtomicBoolean cookiePending =
            new java.util.concurrent.atomic.AtomicBoolean();

    /** Cookies im Hintergrund sichern (flush blockiert und schreibt auf den langsamen Speicher). */
    static void flushCookies() {
        if (!cookiePending.compareAndSet(false, true)) return;
        COOKIE_IO.execute(() -> {
            cookiePending.set(false);
            try {
                android.webkit.CookieManager.getInstance().flush();
            } catch (RuntimeException e) {
                Log.w(TAG, "Cookies nicht gesichert: " + e);
            }
        });
    }

    /** Kachel aktivieren: Web-Kachel anzeigen oder App starten. */
    void setMode(String id) {
        Tile t = find(id);
        if (t == null) return;
        flushCookies();   // Logins (z. B. Map Genie) sofort sichern
        if (t.type.equals("app")) launchApp(t);
        else if (t.type.equals("browser")) showBrowser(t);
        else if (t.type.equals("maps")) showMaps(t);
        else showWeb(t);
    }

    /** Karten-Kachel: eigene Ansicht, bleibt beim Wechsel erhalten (Position auf der Karte). */
    void showMaps(Tile t) {
        needMaps();
        maps.setBox(null);
        if (!t.id.equals(mode)) maps.backToCurrent();      // nicht, wenn der Hub nur die Kacheln neu schickt
        for (WebView w : webViews.values()) w.setVisibility(View.GONE);
        if (browser != null) browser.setVisibility(View.GONE);
        maps.setVisibility(View.VISIBLE);
        maps.onShown();
        if (light) {
            int n = freeHidden(true);   // Karte offen: Panel, Touchpad usw. brauchen dann keinen Speicher
            if (n > 0) Log.i(TAG, "Light-Modus: " + n + " verdeckte Ansicht(en) freigegeben");
        }
        entered(t);
        ui.post(this::report);
    }

    void needMaps() {
        if (maps != null) return;
        maps = new MapPane(this);
        content.addView(maps, new FrameLayout.LayoutParams(-1, -1));
        if (mapsData != null) maps.setData(mapsData);
        if (mapPins != null) maps.follow.pins(mapPins);
        if (mapFind != null) maps.follow.find(mapFind);
    }

    // ---- Karte im Panel: Die Seite /merken/ meldet über den Hub, wo Platz ist; dort liegt dann dieselbe Karte wie in der
    // Karten-Kachel über der Seite.
    JSONObject panelMap;   // {game, box: [x, y, b, h] als Anteil der Seite, pop: ebenso für das Popup, set: Tipp setzt eine Stelle,
                           // mark: eigenes Zeichen lässt sich neu zeigen} oder null
    String mapPins;        // letzte Marken vom Hub (für eine später erzeugte MapPane)

    void panelMap(String json) {
        try {
            JSONObject o = new JSONObject(json);
            panelMap = o.optJSONArray("box") == null ? null : o;
            placePanelMap();
        } catch (org.json.JSONException e) {
            Log.w(TAG, "Karte im Panel: Nachricht ungültig");
        }
    }

    /** Liegt die Panel-Seite /merken/ vorn? */
    boolean panelFront() {
        Tile t = find(mode);
        WebView w = t == null || !t.type.equals("web") ? null : webViews.get(t.id);
        String url = w == null || w.getVisibility() != View.VISIBLE ? null : w.getUrl();
        return url != null && "/merken/".equals(Uri.parse(url).getPath());
    }

    /** Web-Ansicht vorn: Karte in ihren Platz legen oder verstecken. */
    void placePanelMap() {
        Tile t = find(mode);
        if (t == null || !t.type.equals("web")) return;
        WebView w = webViews.get(t.id);
        String url = w == null ? null : w.getUrl();
        org.json.JSONArray b = panelMap == null ? null : panelMap.optJSONArray("box");
        if (b == null || url == null || !"/merken/".equals(Uri.parse(url).getPath())) {
            hideMaps();
            return;
        }
        int pw = content.getWidth(), ph = content.getHeight();
        if (pw == 0) {
            content.post(this::placePanelMap);
            return;
        }
        android.graphics.Rect r = part(b, pw, ph);
        if (!r.intersect(0, 0, pw, ph) || r.width() < dp(80) || r.height() < dp(80)) {
            hideMaps();
            return;
        }
        needMaps();
        boolean was = maps.getVisibility() == View.VISIBLE;
        maps.setBox(r);
        maps.setMarkable(panelMap.optBoolean("mark"));
        org.json.JSONArray pop = panelMap.optJSONArray("pop");
        maps.setHole(pop == null ? null : part(pop, pw, ph));
        maps.follow.setPlacing(panelMap.optBoolean("set"));
        maps.showGame(panelMap.optString("game"));
        maps.setVisibility(View.VISIBLE);
        maps.bringToFront();
        for (PopPane p : new PopPane[]{sound, bright}) if (p != null && p.isOpen()) raise(p);
        if (noHubBanner != null) noHubBanner.bringToFront();
        if (!was || !maps.visible) maps.onShown();
    }

    /** Knopf auf der Karte: Die Seite darunter öffnet das Standbild, auf dem der Nutzer sein Zeichen zeigt. */
    void teachMark() {
        Tile t = find(mode);
        WebView w = t == null ? null : webViews.get(t.id);
        if (w != null) w.evaluateJavascript("window.deckTeach&&deckTeach()", null);
    }

    static android.graphics.Rect part(org.json.JSONArray b, int w, int h) {
        double x = b.optDouble(0, 0), y = b.optDouble(1, 0);
        return new android.graphics.Rect((int) Math.round(x * w), (int) Math.round(y * h),
                (int) Math.round((x + b.optDouble(2, 0)) * w), (int) Math.round((y + b.optDouble(3, 0)) * h));
    }

    /** Knopf auf der Karte im Panel: dieselbe Karte in der Karten-Kachel. */
    void showBigMap() {
        Tile t = mapsTile();
        if (t == null || maps == null) return;
        String lent = maps.lent;
        maps.lent = null;        // diese Karte groß, nicht die des laufenden Spiels; beim nächsten Mal wieder dieses
        setMode(t.id);
        maps.lent = lent;
    }

    Tile mapsTile() {
        for (Tile x : tiles) if (x.type.equals("maps")) return x;
        return null;
    }

    void mapPins(String json) {
        mapPins = json;
        if (maps != null) maps.follow.pins(json);
    }

    String mapFind;        // Material, dessen Fundorte die Karte im Panel allein zeigt (JSON oder "null")

    void mapFind(String json) {
        mapFind = json;
        if (maps != null) maps.follow.find(json);
    }

    void mapGo(String json) {
        try {
            if (maps != null) maps.follow.go(new JSONObject(json));
        } catch (org.json.JSONException e) {
            Log.w(TAG, "Kartenstelle ungültig");
        }
    }

    /** Editor am PC: „Auf dem Tablet zeigen“ - Karten-Kachel mit dieser Karte nach vorn. */
    void showMap(String game, String url) {
        Tile t = mapsTile();
        if (t == null) return;
        if (maps != null) maps.lent = null;      // sonst lüde erst noch die Karte des laufenden Spiels
        showMaps(t);
        maps.select(game, url);
        if (launchedExternal)
            startActivity(new Intent(this, HomeActivity.class).addFlags(
                    Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_NEW_TASK));
    }

    /** Hub: eigene Position auf der Karte bzw. Vergleichsbild aufnehmen (MapFollow). Ohne offene Karten-Kachel nichts
     *  tun: Der Hub schickt die letzte Position erneut, sobald eine Karte bereit ist. */
    void mapPos(String json) {
        try {
            if (maps != null) maps.follow.show(new JSONObject(json));
        } catch (org.json.JSONException e) {
            Log.w(TAG, "Kartenposition ungültig");
        }
    }

    /** Hub: eine andere Karte des Spiels laden, ohne sie als Wahl zu merken (alle Karten einmal einlesen). */
    void mapOpen(String game, String url) {
        if (maps != null) maps.follow(game, url);
    }

    String mapState = "{}";

    void mapState(String json) {
        mapState = json;
        if (maps != null) maps.setState(json);
    }

    void mapScan(String url, double fine) {
        if (maps != null) maps.follow.scan(url, fine);
    }

    void setMaps(String json) {
        mapsData = json;
        if (maps != null) maps.setData(json);
    }

    /** Leiste unten statt links (Hochformat, z. B. Handy)? */
    boolean bottomBar;

    boolean isPortrait() {
        android.util.DisplayMetrics m = getResources().getDisplayMetrics();
        return m.heightPixels > m.widthPixels;
    }

    /** Leiste, Trennlinie und Inhalt nach Ausrichtung anordnen: quer Leiste links, hochkant unten. */
    void layoutRail() {
        root.removeAllViews();
        if (bottomBar) {
            root.setOrientation(LinearLayout.VERTICAL);
            bar.setOrientation(LinearLayout.HORIZONTAL);
            root.addView(content, new LinearLayout.LayoutParams(-1, 0, 1f));
            root.addView(railEdge, new LinearLayout.LayoutParams(-1, 1));
            root.addView(bar, new LinearLayout.LayoutParams(-1, dp(76)));
        } else {
            root.setOrientation(LinearLayout.HORIZONTAL);
            bar.setOrientation(LinearLayout.VERTICAL);
            root.addView(bar, new LinearLayout.LayoutParams(dp(96), -1));
            root.addView(railEdge, new LinearLayout.LayoutParams(1, -1));
            root.addView(content, new LinearLayout.LayoutParams(0, -1, 1f));
        }
    }

    @Override
    public void onConfigurationChanged(android.content.res.Configuration c) {
        super.onConfigurationChanged(c);
        boolean b = isPortrait();
        if (b != bottomBar) {
            bottomBar = b;
            layoutRail();
        }
        // auch bei gleicher Ausrichtung: Höhe und Aufteilung der Leiste hängen an der Bildschirmgröße
        if (railTiles == null || c.screenWidthDp == barW && c.screenHeightDp == barH) return;
        android.view.ViewGroup.LayoutParams lp = bar.getLayoutParams();   // Anzeigegröße geändert: dp neu umrechnen
        if (bottomBar) lp.height = dp(76);
        else lp.width = dp(96);
        bar.setLayoutParams(lp);
        buildBar();
    }

    /** Leiste ein-/ausblenden (Vollbild der Karte). */
    void setRailVisible(boolean on) {
        bar.setVisibility(on ? View.VISIBLE : View.GONE);
        railEdge.setVisibility(on ? View.VISIBLE : View.GONE);
        if (on) return;   // ohne Leiste keine Knöpfe für die Felder
        closeSound();
        closeBright();
    }

    void hideMaps() {
        if (maps == null) return;
        maps.leave();
        maps.setVisibility(View.GONE);
        // Light-Modus: Karte beim Verlassen freigeben (Auswahl bleibt gemerkt), nicht aber für jeden im Panel gelesenen Eintrag
        if (light && !panelFront() || mapsStale) dropMaps();
    }

    /** Farben aus dem JSON des Hubs übernehmen; ungültige Werte werden übergangen. false = nichts Brauchbares. */
    boolean loadTheme(String json) {
        try {
            JSONObject o = new JSONObject(json);
            BG = themeColor(o, "bg", BG);
            PANEL = themeColor(o, "s1", PANEL);
            S2 = themeColor(o, "s2", S2);
            S3 = themeColor(o, "s3", S3);
            LINE = themeColor(o, "line", LINE);
            TEXT = themeColor(o, "tx", TEXT);
            DIM = themeColor(o, "dim", DIM);
            ACCENT = themeColor(o, "ac", ACCENT);
            ACCENT_TX = themeColor(o, "acTx", ACCENT_TX);
            theme = json;
            return true;
        } catch (org.json.JSONException e) {
            return false;
        }
    }

    static int themeColor(JSONObject o, String k, int old) {
        String v = o.optString(k);
        return v.matches("#[0-9A-Fa-f]{6}") ? 0xFF000000 | Integer.parseInt(v.substring(1), 16) : old;
    }

    static int alpha(int color, int a) {
        return color & 0xFFFFFF | a << 24;
    }

    boolean langPending;   // Sprache geändert, während eine andere App vorn war

    /** Vom Hub (config.json language): Sprache merken; feste Texte entstehen beim Aufbau, daher einmal neu aufbauen -
     *  aber erst, wenn der Launcher vorn ist und die Kamera aus: sonst gingen Rücksprung-Griff und Headtracking verloren. */
    void setLang(String l) {
        if (!Txt.set(this, l)) return;
        Log.i(TAG, "Sprache: " + l);
        langPending = true;
        applyLang();
    }

    void applyLang() {
        if (!langPending || paused || launchedExternal || camState != CAM_OFF || isDestroyed()) return;
        langPending = false;
        recreate();
    }

    /** Vom Hub (devices.json theme): Farbschema sofort anwenden und für den nächsten Start merken. */
    void setTheme(String json) {
        hubHasSound();
        if (json.equals(theme) || !loadTheme(json)) return;
        getSharedPreferences("deck", MODE_PRIVATE).edit().putString("theme", json).apply();
        Log.i(TAG, "Farbschema übernommen");
        root.setBackgroundColor(BG);
        bar.setBackgroundColor(PANEL);
        railEdge.setBackgroundColor(LINE);
        boolean soundOpen = sound != null && sound.isOpen();
        if (sound != null) {
            sound.hide();
            sound.drop();
            content.removeView(sound);
            sound = null;
        }
        if (bright != null) {   // Farben stehen fest im Feld: beim nächsten Tipp neu bauen
            bright.hide();
            content.removeView(bright);
            bright = null;
        }
        buildBar();
        for (WebView w : webViews.values()) themePage(w);
        if (browser != null) browser.restyle();
        if (maps != null) {
            mapsStale = true;
            if (maps.getVisibility() != View.VISIBLE) dropMaps();
        }
        if (soundOpen) toggleSound();
    }

    /** Offene Hub-Seite umfärben, ohne sie neu zu laden (neue Seiten bekommen /lib/theme.css). */
    void themePage(WebView w) {
        w.setBackgroundColor(BG);
        try {
            JSONObject o = new JSONObject(theme);
            StringBuilder js = new StringBuilder("(function(s){");
            for (java.util.Iterator<String> it = o.keys(); it.hasNext(); ) {
                String k = it.next(), v = o.optString(k);
                if (!THEME_KEY.matcher(k).matches() || !THEME_VALUE.matcher(v).matches()) continue;
                js.append("s.setProperty('--").append(k).append("','").append(v).append("');");
            }
            js.append("})(document.documentElement.style);window.deckTheme&&deckTheme();");
            w.evaluateJavascript(js.toString(), null);
        } catch (org.json.JSONException e) {
            Log.w(TAG, "Farbschema ungültig: " + e);
        }
    }

    /** Vom Hub (devices.json light): Light-Modus an/aus. */
    void setLight(boolean on) {
        if (!on && light && lightAsked > 0 && android.os.SystemClock.elapsedRealtime() - lightAsked < 5000)
            android.widget.Toast.makeText(this, "Light-Modus nicht gespeichert – Tablet einmal per USB mit dem PC koppeln",
                    android.widget.Toast.LENGTH_LONG).show();
        lightAsked = 0;   // nur die erste Antwort nach der Bitte zählt
        if (on == light) return;
        light = on;
        getSharedPreferences("deck", MODE_PRIVATE).edit().putBoolean("light", on).apply();
        Log.i(TAG, "Light-Modus " + (on ? "an" : "aus"));
        if (maps != null) maps.setLight(on);
        for (WebView w : webViews.values()) lightClass(w);
        if (sound != null && sound.web != null) lightClass(sound.web);
        if (on && sound != null && !sound.isOpen()) sound.drop();
        if (on && maps != null && maps.getVisibility() == View.VISIBLE) freeHidden(true);
    }

    /** Hinweis in der Karten-Kachel: sofort einschalten und den Hub bitten, es für dieses Gerät zu merken. */
    long lightAsked;   // Zeitpunkt der Bitte an den Hub (lehnt er ab, kommt gleich light:false zurück)

    void requestLight(boolean on) {
        lightAsked = 0;   // eine ältere Bitte zählt nicht mehr
        setLight(on);
        lightAsked = android.os.SystemClock.elapsedRealtime();   // nach setLight: die erste Hub-Antwort zählt
        if (ctlView != null) ctlView.evaluateJavascript("window.deckLight && deckLight(" + on + ")", null);
    }

    /** Hub-Seiten: Klasse deck-light (web/lib/ui.css: ohne Schatten und Übergänge). */
    void lightClass(WebView w) {
        w.evaluateJavascript("document.documentElement&&document.documentElement.classList.toggle('deck-light',"
                + light + ")", null);
    }

    Tile browserTile() {
        for (Tile t : tiles) if (t.type.equals("browser")) return t;
        return null;
    }

    void showBrowser(Tile t) {
        if (browser == null) {
            browser = new BrowserPane(this);
            content.addView(browser, new FrameLayout.LayoutParams(-1, -1));
        }
        for (WebView w : webViews.values()) w.setVisibility(View.GONE);
        hideMaps();
        browser.setVisibility(View.VISIBLE);
        entered(t);
        ui.post(this::report);
    }

    /** Vom PC geschickte Webseite: Web-Kachel zeigen (Launcher ggf. nach vorn holen) und laden. */
    void openUrl(String url) {
        Tile t = browserTile();
        if (t == null || url == null) return;
        showBrowser(t);
        browser.load(url);
        if (launchedExternal)
            startActivity(new Intent(this, HomeActivity.class).addFlags(
                    Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_NEW_TASK));
    }

    void showWeb(Tile t) {
        WebView w = webViews.get(t.id);
        if (w == null || !t.url(hub()).equals(w.getTag())) {
            if (w != null) removeWebView(t.id);
            w = newHubWebView(null, t.port);
            w.setTag(t.url(hub()));
            webViews.put(t.id, w);
            content.addView(w, new FrameLayout.LayoutParams(-1, -1));
            w.loadUrl(t.url(hub()));
        }
        for (Map.Entry<String, WebView> e : webViews.entrySet())
            e.getValue().setVisibility(e.getKey().equals(t.id) ? View.VISIBLE : View.GONE);
        if (browser != null) browser.setVisibility(View.GONE);
        entered(t);
        placePanelMap();   // Karte im Panel zeigen, sonst verstecken
        // verzögert: nach einem Renderer-Absturz erst die übrigen Callbacks laufen lassen (tote ctlView)
        ui.post(this::report);
    }

    /** Ansicht steht: andere Kachel -> Ton-/Helligkeits-Feld zu; dieselbe (neu gebaut) -> es bleibt obenauf. */
    void entered(Tile t) {
        for (PopPane p : new PopPane[]{sound, bright}) {
            if (p == null || !p.isOpen()) continue;
            if (t.id.equals(mode)) raise(p);
            else p.close();
        }
        mode = t.id;
        updateBar();
    }

    void toggleSound() {
        if (sound != null && sound.isOpen()) {
            closeSound();
            return;
        }
        if (sound == null) {
            sound = new SoundPane(this);
            content.addView(sound, new FrameLayout.LayoutParams(-1, -1));
        }
        closeBright();
        ui.removeCallbacks(dropSound);
        raise(sound);
        sound.open();
        updateSound();
    }

    /** Feld nach vorn - der Hinweis „Keine Verbindung“ (Begleit-Modus) bleibt darüber. */
    void raise(PopPane p) {
        p.bringToFront();
        if (noHubBanner != null) noHubBanner.bringToFront();
    }

    void closeSound() {
        if (sound == null || !sound.isOpen()) return;
        sound.hide();
        ui.removeCallbacks(dropSound);
        // Die Seite kostet rund 28 MB und ist in 250 ms neu geladen: nach dem Schließen nicht behalten
        if (light) sound.drop();
        else ui.postDelayed(dropSound, 30_000);
        updateSound();
    }

    final Runnable dropSound = () -> {
        if (sound != null && !sound.isOpen()) sound.drop();
    };

    /** Seite des Ton-Felds verwerfen; ist es offen, gleich neu laden (neue Hub-Adresse, Renderer ersetzt). */
    void resetSound() {
        if (sound == null) return;
        sound.drop();
        if (!sound.isOpen()) return;
        sound.ensureWeb();
        sound.arm();   // eine Rückfrage an die alte Seite bleibt ohne Antwort
    }

    /** Vom Hub: Lautstärke des PCs. Der Knopf zeigt stumm/nicht stumm. */
    void setVolume(double v, boolean mute) {
        volume = (int) Math.round(Math.max(0, Math.min(1, v)) * 100);
        muted = mute;
        hubHasSound();
        updateSound();
    }

    void hubHasSound() {
        if (soundHub) return;
        soundHub = true;
        getSharedPreferences("deck", MODE_PRIVATE).edit().putBoolean("sound_hub", true).apply();
        if (railTiles != null) buildBar();   // Knopf kommt dazu
    }

    void updateSound() {
        if (soundButton == null) return;
        boolean open = sound != null && sound.isOpen();
        soundIcon.setImageResource(muted ? R.drawable.ic_volume_off : R.drawable.ic_volume);
        soundIcon.setImageTintList(android.content.res.ColorStateList.valueOf(muted ? BAD : open ? ACCENT : DIM));
        soundButton.setContentDescription(Txt.t("Ton") + (volume < 0 ? "" : muted ? Txt.t(", stumm") : ", " + volume + " %"));
        soundButton.setBackground(open ? activeBg(true) : null);
    }

    // ------------------------------------------------------------------ Helligkeit des Tablets

    void toggleBright() {
        if (bright != null && bright.isOpen()) {
            closeBright();
            return;
        }
        if (bright == null) {
            bright = new BrightPane(this);
            content.addView(bright, new FrameLayout.LayoutParams(-1, -1));
        }
        closeSound();
        raise(bright);
        bright.open();
        updateBright();
    }

    void closeBright() {
        if (bright == null || !bright.isOpen()) return;
        bright.hide();
        updateBright();
    }

    View buildBrightButton() {
        FrameLayout b = smallButton(Txt.t("Helligkeit"), v -> toggleBright());
        brightIcon = (android.widget.ImageView) b.getChildAt(0);
        brightIcon.setImageResource(R.drawable.ic_contrast);
        brightButton = b;
        updateBright();
        return b;
    }

    void updateBright() {
        if (brightButton == null) return;
        boolean open = bright != null && bright.isOpen();
        brightIcon.setImageTintList(android.content.res.ColorStateList.valueOf(open ? ACCENT : DIM));
        brightButton.setBackground(open ? activeBg(true) : null);
    }

    /** Handys haben keinen Platz in der Leiste (und den Regler in den Schnelleinstellungen). */
    boolean brightFits() {
        return getResources().getConfiguration().smallestScreenWidthDp >= 480;
    }

    // ------------------------------------------------------------------ Kamera (Headtracking)

    /** Tipp auf den Knopf - der einzige Weg, die Kamera einzuschalten. */
    void toggleCamera() {
        if (camState != CAM_OFF) {
            tellCamera(false);
            cameraOff(null);
        } else if (!connected || link == null || link.isWlan()) {
            toast(Txt.t("Kamera geht nur mit dem PC per USB"));
        } else if (checkSelfPermission(android.Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{android.Manifest.permission.CAMERA}, CAM_REQUEST);
        } else {
            cameraWanted();
        }
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] res) {
        super.onRequestPermissionsResult(code, perms, res);
        if (code != CAM_REQUEST) return;
        if (res.length > 0 && res[0] == PackageManager.PERMISSION_GRANTED) cameraWanted();
        else toast(Txt.t("Ohne Kamera-Berechtigung kein Headtracking"));
    }

    void cameraWanted() {
        camState = CAM_WAIT;
        updateCamera();
        tellCamera(true);
        ui.removeCallbacks(camTimeout);
        ui.postDelayed(camTimeout, 60_000);
    }

    final Runnable camTimeout = () -> {
        if (camState != CAM_WAIT) return;
        tellCamera(false);
        cameraOff(Txt.t("Headtracking am PC antwortet nicht"));
    };

    void tellCamera(boolean on) {
        if (ctlView != null) ctlView.evaluateJavascript("window.deckCamera&&deckCamera(" + on + ")", null);
    }

    /** Vom Hub: anbieten (off/none), Ziel für die Bilder (go), Gesicht da/weg, ausschalten. Ohne Tipp startet nichts. */
    void setCamera(String state, int port, String token, String msg) {
        boolean offer = !"none".equals(state);
        if (offer != camHub) {
            camHub = offer;
            if (railTiles != null) buildBar();
        }
        switch (state) {
            case "go":
                if (camState != CAM_WAIT || cam != null || paused || link == null || link.isWlan()
                        || port < 1024 || port > 65535) return;
                ui.removeCallbacks(camTimeout);
                camState = CAM_ON;
                HeadCam[] own = new HeadCam[1];
                own[0] = cam = new HeadCam(getApplicationContext(), port, token, why -> ui.post(() -> {
                    if (cam != own[0]) return;
                    tellCamera(false);
                    cameraOff(why);
                }));
                cam.start(getWindowManager().getDefaultDisplay().getRotation());
                break;
            case "face":
                if (cam != null) camState = CAM_ON;
                break;
            case "noface":
                if (cam != null) camState = CAM_NOFACE;
                break;
            default:   // off, none
                cameraOff(msg == null || msg.isEmpty() ? null : msg);
        }
        updateCamera();
    }

    void cameraOff(String why) {
        ui.removeCallbacks(camTimeout);
        if (cam != null) cam.stop();
        cam = null;
        camState = CAM_OFF;
        updateCamera();
        if (why != null) toast(why);
        ui.post(this::applyLang);   // Sprachwechsel hat auf die Kamera gewartet
    }

    void toast(String s) {
        android.widget.Toast.makeText(this, s, android.widget.Toast.LENGTH_LONG).show();
    }

    View buildCameraButton() {
        FrameLayout b = smallButton(Txt.t("Kamera"), v -> toggleCamera());
        camIcon = (android.widget.ImageView) b.getChildAt(0);
        camIcon.setImageResource(R.drawable.ic_camera);
        camButton = b;
        updateCamera();
        return b;
    }

    /** grau = aus, Akzent = startet, grün = Gesicht erkannt, rot = kein Gesicht. */
    void updateCamera() {
        if (camButton == null) return;
        int c = camState == CAM_ON ? OK : camState == CAM_NOFACE ? BAD : camState == CAM_WAIT ? ACCENT : DIM;
        camIcon.setImageTintList(android.content.res.ColorStateList.valueOf(c));
        camButton.setBackground(camState == CAM_OFF ? null : activeBg(true));
        camButton.setContentDescription(Txt.t("Kamera") + Txt.t(camState == CAM_OFF ? ", aus" : camState == CAM_WAIT ? ", startet"
                : camState == CAM_NOFACE ? ", an, kein Gesicht" : ", an"));
    }

    void removeWebView(String id) {
        WebView w = webViews.remove(id);
        if (w == null) return;
        content.removeView(w);
        w.destroy();
    }

    void launchApp(Tile t) {
        Intent i = getPackageManager().getLaunchIntentForPackage(t.pkg);
        if (i == null) {
            Log.w(TAG, "App nicht installiert: " + t.pkg);
            return;
        }
        launchedExternal = true;
        closeSound();
        if (maps != null && maps.full) maps.setFull(false);   // Leiste nach der Rückkehr wieder da
        startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        // Hub informieren: Ansicht verlassen -> er gibt gehaltene Tasten/Maustasten frei
        reportState("app:" + t.id);
    }

    /** "app:<id>"/"app:extern", solange eine andere App vorn ist - auch nach einem Neuverbinden melden. */
    volatile String appState;

    void reportState(String state) {
        appState = state.startsWith("app:") ? state : null;
        if (ctlView != null)
            ctlView.evaluateJavascript("window.deckState && deckState(" + JSONObject.quote(state) + ")", null);
    }

    /** Web-Kachel hat eine Seite geladen: an den Hub (Verlauf auf der Startseite). */
    void reportVisited(String url, String title) {
        if (ctlView == null) return;
        ctlView.evaluateJavascript("window.deckVisited&&deckVisited(" + org.json.JSONObject.quote(url) + ","
                + org.json.JSONObject.quote(title == null ? "" : title) + ")", null);
    }

    /** Karten-Kachel an den Hub: Karte bereit, Vergleichsbild (MapFollow). */
    void reportMap(JSONObject o) {
        if (ctlView != null)
            ctlView.evaluateJavascript("window.deckMap&&deckMap(" + JSONObject.quote(o.toString()) + ")", null);
    }

    void reloadAll() {
        for (WebView w : webViews.values()) w.reload();
        if (sound != null && sound.web != null) sound.web.reload();
        if (maps != null && maps.browser.web != null) maps.browser.web.reload();
    }

    /** Aktuellen Zustand an den Hub melden (über die Steuerseite). */
    void report() {
        if (mode != null) reportState(mode);
    }

    /** Nach dem Trennen noch so lange anlassen: Der Wechsel USB -> WLAN dauert gut 10 s, ein gesperrtes Gerät
     *  schaltet den Bildschirm aber schon nach 10 s ab. */
    static final long KEEP_ON_MS = 30_000;
    boolean releasePending;
    final Runnable releaseScreen = () -> getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    /** Android 8 beachtet FLAG_KEEP_SCREEN_ON nach dem Aufwecken vor dem Sperrbildschirm erst beim nächsten
     *  Fenster-Layout; ohne Anstoß ging der Bildschirm nach 10 s wieder aus. */
    final Runnable renewKeepOn = () -> {
        if (connected) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    };

    void setStatus(boolean ok) {
        connected = ok;
        if (ok && maps != null) maps.follow.hello();
        // Bildschirm an, solange der PC verbunden ist (unabhängig von stayon/Ladezustand); ohne PC
        // (heruntergefahren, Bridge beendet) greift die normale Zeitsperre.
        // Steuerseite hängt (z. B. halb geladen): nach 20 s ohne Verbindung neu laden
        // ctl.js meldet "getrennt" bei jedem gescheiterten Versuch (jede Sekunde) - Watchdog nicht jedes Mal
        // neu aufziehen, sonst feuert er nie
        if (ok) {
            ui.removeCallbacks(ctlWatchdog);
            ctlWatchdogOn = false;
        } else if (!ctlWatchdogOn) {
            ctlWatchdogOn = true;
            ui.postDelayed(ctlWatchdog, 20000);
        }
        // Rückfall-Abschaltung: erst scharf, wenn seit dem Start schon einmal verbunden
        if (ok) {
            ctlReloads = 0;
            ctlKills = 0;
            everConnected = true;
            AutoOffReceiver.disarm(this);
        } else if (everConnected && !autoOffArmed && !companion) {
            AutoOffReceiver.arm(this);
        }
        autoOffArmed = !ok && everConnected && !companion;
        if (!ok && (volume >= 0 || muted)) {   // Stand des PCs unbekannt
            volume = -1;
            muted = false;
            updateSound();
        }
        updateNoHub();
        // Steuerkanal weg: Der Hub hat die Kamera beendet, ein neuer Start braucht wieder einen Tipp
        if (!ok && camState != CAM_OFF) cameraOff(Txt.t("Kamera aus: Verbindung zum PC getrennt"));
        if (ok) {
            ui.removeCallbacks(releaseScreen);
            releasePending = false;
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        } else if (!releasePending) {   // "getrennt" kommt jede Sekunde: Frist nicht jedes Mal neu beginnen
            releasePending = true;
            ui.postDelayed(releaseScreen, KEEP_ON_MS);
        }
        if (statusDot == null) return;
        GradientDrawable d = new GradientDrawable();
        d.setShape(GradientDrawable.OVAL);
        // grün = USB, blau = WLAN, rot = getrennt
        int c = !ok ? BAD : link != null && link.isWlan() ? WLAN : OK;
        d.setColor(c);
        statusDot.setBackground(d);
        if (statusText != null) statusText.setText(!ok ? "getrennt" : link != null && link.isWlan() ? "WLAN" : "USB");
    }

    // ------------------------------------------------------------------ Oberfläche

    /** Icon je Kachel: Feld "icon" aus launcher.json, sonst nach id; unbekannt = Raster. */
    static int iconFor(Tile t) {
        String k = t.icon.isEmpty() ? t.id : t.icon;
        switch (k) {
            case "screen": case "monitor": return R.drawable.ic_monitor;
            case "web": case "globe": return R.drawable.ic_globe;
            case "touchpad": return R.drawable.ic_touchpad;
            case "maps": case "map": return R.drawable.ic_map;
            case "pcstats": case "activity": return R.drawable.ic_activity;
            case "settings": return R.drawable.ic_settings;
            default: return R.drawable.ic_grid;
        }
    }

    final List<View> tileViews = new ArrayList<>();   // große Kacheln und kleine Symbole, Tag = Kachel-ID
    static final int SMALL = 48;                      // kleine Symbole (dp): Tippfläche, sichtbar hervorgehoben 40

    int barW, barH;   // Bildschirmgröße (dp), für die die Leiste gebaut ist

    void buildBar() {
        barW = getResources().getConfiguration().screenWidthDp;
        barH = getResources().getConfiguration().screenHeightDp;
        bar.removeAllViews();
        tileViews.clear();
        List<Tile> big = new ArrayList<>(), small = new ArrayList<>();
        boolean shrink = !bottomBar || !allFitBelow();
        for (Tile t : tiles) (t.small && shrink ? small : big).add(t);

        // Große Kacheln (scrollbar), darunter bzw. rechts die kleinen Symbole, Ton und Verbindungsanzeige
        railTiles = new LinearLayout(this);
        if (bottomBar) {
            bar.setPadding(dp(8), dp(6), dp(8), dp(6));
            android.widget.HorizontalScrollView sv = new android.widget.HorizontalScrollView(this);
            sv.setHorizontalScrollBarEnabled(false);
            sv.setFillViewport(true);
            railTiles.setOrientation(LinearLayout.HORIZONTAL);
            sv.addView(railTiles, new FrameLayout.LayoutParams(-2, -1));
            bar.addView(sv, new LinearLayout.LayoutParams(0, -1, 1f));
        } else {
            bar.setPadding(0, dp(14), 0, dp(8));   // unten volle Breite: zwei Symbole zu je 48 dp
            android.widget.ScrollView sv = new android.widget.ScrollView(this);
            sv.setVerticalScrollBarEnabled(false);
            railTiles.setOrientation(LinearLayout.VERTICAL);
            railTiles.setPadding(dp(8), 0, dp(8), 0);
            sv.addView(railTiles, new FrameLayout.LayoutParams(-1, -2));
            bar.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1f));
        }

        List<View> tools = new ArrayList<>();
        for (Tile t : small) tools.add(smallTile(t));
        // Ton gehört neben das erste Symbol (Touchpad): beides bedient den PC
        soundButton = null;
        if (soundHub) tools.add(Math.min(1, tools.size()), buildSoundButton());
        camButton = null;
        if (camHub) tools.add(buildCameraButton());
        brightButton = null;
        if (brightFits()) tools.add(buildBrightButton());
        View status = buildStatus();
        int tileH = 68;
        if (bottomBar) {
            for (View v : tools) {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(SMALL), dp(SMALL));
                lp.gravity = Gravity.CENTER_VERTICAL;
                bar.addView(v, lp);
            }
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(64), -1);
            lp.leftMargin = dp(4);
            bar.addView(status, lp);
        } else {
            tools.add(status);
            View line = new View(this);
            line.setBackgroundColor(LINE);
            LinearLayout.LayoutParams dl = new LinearLayout.LayoutParams(-1, 1);
            dl.topMargin = dp(4);
            dl.bottomMargin = dp(8);
            bar.addView(line, dl);
            LinearLayout row = null;
            for (int i = 0; i < tools.size(); i++) {
                if (i % 2 == 0) {
                    row = new LinearLayout(this);
                    row.setGravity(Gravity.CENTER_HORIZONTAL);
                    bar.addView(row, new LinearLayout.LayoutParams(-1, -2));
                }
                row.addView(tools.get(i), new LinearLayout.LayoutParams(dp(SMALL), dp(SMALL)));
            }
            // Platz für alle großen Kacheln ohne Scrollen: bei vielen etwas niedriger, nie unter 62 dp
            int rows = (tools.size() + 1) / 2;
            int free = getResources().getConfiguration().screenHeightDp - 14 - 8 - 13 - rows * SMALL;
            tileH = Math.max(62, Math.min(68, free / Math.max(1, big.size()) - 4));
        }
        for (Tile t : big) railTiles.addView(bigTile(t), bigParams(tileH));
        setStatus(connected);
        updateBar();
    }

    /** Hochkant: passen alle Kacheln groß nebeneinander (wenige Kacheln), bleibt alles groß. */
    boolean allFitBelow() {
        int w = getResources().getConfiguration().screenWidthDp - 16 - (brightFits() ? 2 : 1) * SMALL - 68;
        return tiles.size() * 88 <= w;
    }

    LinearLayout bigTile(Tile t) {
        LinearLayout b = new LinearLayout(this);
        b.setOrientation(LinearLayout.VERTICAL);
        b.setGravity(Gravity.CENTER);
        b.setTag(t.id);
        b.setContentDescription(t.title);
        android.widget.ImageView ic = new android.widget.ImageView(this);
        ic.setImageResource(iconFor(t));
        b.addView(ic, new LinearLayout.LayoutParams(dp(24), dp(24)));
        TextView l = new TextView(this);
        l.setText(t.title);
        l.setGravity(Gravity.CENTER);
        l.setSingleLine(true);
        l.setEllipsize(android.text.TextUtils.TruncateAt.END);
        l.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        l.setTypeface(android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.NORMAL));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.topMargin = dp(5);
        b.addView(l, lp);
        b.setOnClickListener(v -> setMode(t.id));
        tileViews.add(b);
        return b;
    }

    LinearLayout.LayoutParams bigParams(int height) {
        LinearLayout.LayoutParams p;
        if (bottomBar) {
            p = new LinearLayout.LayoutParams(dp(84), -1);
            p.rightMargin = dp(4);
        } else {
            p = new LinearLayout.LayoutParams(-1, dp(height));
            p.bottomMargin = dp(4);
        }
        return p;
    }

    /** Symbol ohne Beschriftung; langes Drücken zeigt den Namen. */
    FrameLayout smallButton(String name, View.OnClickListener l) {
        FrameLayout b = new FrameLayout(this);
        b.setContentDescription(name);
        b.setTooltipText(name);
        b.addView(new android.widget.ImageView(this), new FrameLayout.LayoutParams(dp(22), dp(22), Gravity.CENTER));
        b.setOnClickListener(l);
        return b;
    }

    /** Kachel als kleines Symbol (launcher.json "small": true). */
    FrameLayout smallTile(Tile t) {
        FrameLayout b = smallButton(t.title, v -> setMode(t.id));
        b.setTag(t.id);
        ((android.widget.ImageView) b.getChildAt(0)).setImageResource(iconFor(t));
        tileViews.add(b);
        return b;
    }

    /** Ton: kleiner Knopf statt Kachel, öffnet das Feld über der aktuellen Ansicht. */
    View buildSoundButton() {
        FrameLayout b = smallButton(Txt.t("Ton"), v -> toggleSound());
        soundIcon = (android.widget.ImageView) b.getChildAt(0);
        soundButton = b;
        updateSound();
        return b;
    }

    View buildStatus() {
        LinearLayout st = new LinearLayout(this);
        st.setOrientation(LinearLayout.VERTICAL);
        st.setGravity(Gravity.CENTER);
        statusDot = new View(this);
        st.addView(statusDot, new LinearLayout.LayoutParams(dp(10), dp(10)));
        statusText = new TextView(this);
        statusText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        statusText.setTextColor(DIM);
        statusText.setGravity(Gravity.CENTER);
        statusText.setSingleLine(true);
        LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(-2, -2);
        sp.topMargin = dp(5);
        st.addView(statusText, sp);
        return st;
    }

    /** Hervorhebung der aktiven Kachel; kleine Symbole nur 40 dp groß (Tippfläche bleibt 48). */
    android.graphics.drawable.Drawable activeBg(boolean small) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(S2);
        bg.setCornerRadius(dp(small ? 12 : 14));
        bg.setStroke(1, LINE);
        return small ? new android.graphics.drawable.InsetDrawable(bg, dp(4)) : bg;
    }

    void updateBar() {
        for (View v : tileViews) {
            boolean on = v.getTag().equals(mode), small = v instanceof FrameLayout;
            android.view.ViewGroup b = (android.view.ViewGroup) v;
            ((android.widget.ImageView) b.getChildAt(0)).setImageTintList(
                    android.content.res.ColorStateList.valueOf(on ? ACCENT : DIM));
            if (!small) ((TextView) b.getChildAt(1)).setTextColor(on ? TEXT : DIM);
            v.setBackground(on ? activeBg(small) : null);
        }
    }

    /**
     * WebView, die nur einen Dienst am PC erreicht (localhost:port). onlyPath != null: nur genau dieser Pfad als Seite
     * (Steuerseite). Gibt der Renderer auf (Absturz/Speichermangel), wird die WebView ersetzt statt dass
     * Android den ganzen Launcher beendet.
     */
    @SuppressLint("SetJavaScriptEnabled")
    WebView newHubWebView(String onlyPath, int port) {
        WebView w = new WebView(this);
        w.setBackgroundColor(BG);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setSupportZoom(false);
        s.setSupportMultipleWindows(false);
        s.setUserAgentString(s.getUserAgentString() + " TabletDeck/0.2");
        w.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri u = req.getUrl();
                if (allowed(u, port) && (onlyPath == null || onlyPath.equals(u.getPath()))) return false;
                Log.w(TAG, "Navigation blockiert: " + u);
                return true;
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                if (allowed(req.getUrl(), port)) return null;   // normal laden
                Log.w(TAG, "Anfrage blockiert: " + req.getUrl());
                return new WebResourceResponse("text/plain", "utf-8", 403, "Forbidden",
                        null, new ByteArrayInputStream(new byte[0]));
            }

            @Override
            public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
                // Neue Seite in der vorderen Ansicht: Die Karte darf nicht über ihr liegen bleiben, bis /merken/ wieder Platz meldet
                Tile t = find(mode);
                if (t == null || webViews.get(t.id) != view) return;
                panelMap = null;
                hideMaps();
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                if (onlyPath == null && light) lightClass(view);
                if (isSound(view) && sound.openedAt > 0) {
                    Log.i(TAG, "Ton-Feld geladen, " + (android.os.SystemClock.uptimeMillis() - sound.openedAt) + " ms nach dem Öffnen");
                    sound.openedAt = 0;   // nur einmal je Öffnen (ohne Hub lädt die Seite alle 2 s neu)
                }
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (!req.isForMainFrame()) {
                    // Skript/Stylesheet fehlt (z. B. USB meldet sich gerade neu an): Seite wäre halb geladen,
                    // die Steuerseite ohne ctl.js sogar dauerhaft getrennt - ganze Seite gleich neu laden
                    // nur Skripte/Stylesheets - fehlgeschlagene Datenabfragen (fetch) regeln die Seiten selbst
                    String path = req.getUrl().getPath() == null ? "" : req.getUrl().getPath();
                    if ((path.endsWith(".js") || path.endsWith(".css")) && allowed(req.getUrl(), port)
                            && view.getTag(R.id.retry_pending) == null) {
                        view.setTag(R.id.retry_pending, Boolean.TRUE);
                        ui.postDelayed(() -> {
                            view.setTag(R.id.retry_pending, null);
                            if (view == ctlView || webViews.containsValue(view) || isSound(view)) view.reload();
                        }, 2000);
                    }
                    return;
                }
                // Hub (noch) nicht erreichbar, z. B. Bridge aus oder Kabel ab: in 2 s erneut versuchen
                Uri u = req.getUrl();
                ui.postDelayed(() -> {
                    boolean home = browser != null && view == browser.home;   // Startseite der Web-Kachel
                    if ((view == ctlView || webViews.containsValue(view) || isSound(view) || home) && allowed(u, port))
                        view.loadUrl(u.toString());
                }, 2000);
            }

            @Override
            public void onReceivedSslError(WebView view, android.webkit.SslErrorHandler handler,
                                           android.net.http.SslError error) {
                // Die APK kennt die CA des Hubs nicht (eine APK für alle PCs). Nur für die WLAN-Adresse des Hubs
                // selbst prüfen (HubTrust: Kette bis zur per ADB übertragenen Wurzel, IP im Zertifikat);
                // alles andere bleibt abgelehnt.
                Uri u = Uri.parse(error.getUrl());
                if (link != null && "https".equals(u.getScheme()) && link.isHubAddress(u.getHost(), u.getPort())
                        && HubTrust.verify(HomeActivity.this, error.getCertificate(), u.getHost())) {
                    handler.proceed();
                } else {
                    Log.w(TAG, "TLS-Fehler, abgelehnt: " + u.getHost());
                    handler.cancel();
                }
            }

            @Override
            public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                Log.e(TAG, "WebView-Renderer beendet (Absturz=" + detail.didCrash() + "), wird ersetzt");
                if (view == ctlView) {
                    root.removeView(ctlView);
                    ctlView.destroy();
                    createCtlView();
                } else if (browser != null && view == browser.home) {
                    browser.homeGone();
                } else if (isSound(view)) {
                    long now = android.os.SystemClock.elapsedRealtime();
                    // zum zweiten Mal kurz nacheinander (Speicher knapp): schließen statt endlos neu laden
                    if (now - soundGone < 10_000) closeSound();
                    soundGone = now;
                    resetSound();
                } else {
                    for (Map.Entry<String, WebView> e : new ArrayList<>(webViews.entrySet())) {
                        if (e.getValue() != view) continue;
                        removeWebView(e.getKey());
                        Tile t = find(e.getKey());
                        if (t != null && e.getKey().equals(mode)) showWeb(t);
                    }
                }
                return true;
            }
        });
        return w;
    }

    boolean isSound(WebView w) {
        return sound != null && sound.web != null && sound.web == w;
    }

    /** Host weiterer PC-Dienste: localhost (USB) oder die LAN-Adresse des Hubs (WLAN). */
    static String serviceHost(String hub) {
        return hub.startsWith("https:") ? Uri.parse(hub).getHost() : "localhost";
    }

    /** Hub (Port 8765): genau der aktuelle Weg (USB-localhost oder WLAN-Adresse), sonst der PC-Dienst. */
    boolean allowed(Uri u, int port) {
        if (port != HUB_PORT)
            return u != null && "http".equals(u.getScheme()) && serviceHost(hub()).equals(u.getHost())
                    && u.getPort() == port && u.getUserInfo() == null;
        Uri b = Uri.parse(hub());
        return u != null && b.getScheme().equals(u.getScheme()) && b.getHost().equals(u.getHost())
                && b.getPort() == u.getPort() && u.getUserInfo() == null;
    }

    /** Genau dieser Dienst: http, Host localhost, Port. Uri kommt hier bereits von Chromium normalisiert. */
    static boolean isLocal(Uri u, int port) {
        return u != null && "http".equals(u.getScheme()) && "localhost".equals(u.getHost()) && u.getPort() == port
                && u.getUserInfo() == null;
    }

    @SuppressWarnings("deprecation")
    void hideSystemBars() {
        if (android.os.Build.VERSION.SDK_INT < 30) {
            // Android 8 bis 10 (z. B. Handy als Zusatzgerät): WindowInsetsController gibt es erst ab 11
            getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
            return;
        }
        WindowInsetsController c = getWindow().getInsetsController();
        if (c == null) return;
        c.hide(WindowInsets.Type.systemBars());
        c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
    }

    int dp(int v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics());
    }

    // ------------------------------------------------------------------ Lebenszyklus

    /** Vom Hub über den Steuerkanal (config tablet_mode): "home" (Startbildschirm) oder "companion". Gilt nur,
     *  solange der Hub die Betriebsart nicht per ADB für genau dieses Tablet festgelegt hat (mode_pinned). */
    void setTabletMode(String m) {
        boolean c = "companion".equals(m);
        if (!c && !"home".equals(m)) return;
        if (getSharedPreferences("deck", MODE_PRIVATE).getBoolean("mode_pinned", false)) return;
        getSharedPreferences("deck", MODE_PRIVATE).edit().putBoolean("companion", c).apply();
        applyTabletModeFromPrefs();
    }

    /** Betriebsart aus den Einstellungen anwenden (nach setTabletMode oder dem PairingReceiver). */
    void applyTabletModeFromPrefs() {
        companion = getSharedPreferences("deck", MODE_PRIVATE).getBoolean("companion", false);
        applyTabletMode();
        setStatus(connected);
    }

    /**
     * Begleit-Modus: HOME-Alias abschalten (Android fragt dann nicht mehr nach dem Startbildschirm), kein
     * Rücksprung-Griff, kein Rückfall-Wecker. Startbildschirm-Modus: Alias wieder an.
     */
    void applyTabletMode() {
        try {
            getPackageManager().setComponentEnabledSetting(
                    new android.content.ComponentName(this, "app.tabletdeck.launcher.HomeAlias"),
                    companion ? android.content.pm.PackageManager.COMPONENT_ENABLED_STATE_DISABLED
                            : android.content.pm.PackageManager.COMPONENT_ENABLED_STATE_ENABLED,
                    android.content.pm.PackageManager.DONT_KILL_APP);
        } catch (RuntimeException e) {
            Log.w(TAG, "HomeAlias nicht umschaltbar: " + e);
        }
        BrightPane.release(this);
        if (companion) {
            AutoOffReceiver.disarm(this);   // gestellten Wecker (und gemerktes stayon) löschen
            autoOffArmed = false;
            ui.removeCallbacks(showHandle);
            stopService(new Intent(this, OverlayService.class));
        } else {
            noHubOff();
        }
    }

    /** Begleit-Modus: 60 s ohne Hub-Verbindung -> Hinweis, 10 s später schließt sich die App. */
    void updateNoHub() {
        if (!companion || connected) {
            noHubOff();
            return;
        }
        if (!noHubPending && noHubBanner == null) {
            noHubPending = true;
            ui.postDelayed(noHubWarn, NO_HUB_MS);
        }
    }

    void noHubOff() {
        noHubPending = false;
        ui.removeCallbacks(noHubWarn);
        ui.removeCallbacks(noHubTick);
        if (noHubBanner != null && content != null) content.removeView(noHubBanner);
        noHubBanner = null;
    }

    final Runnable noHubWarn = () -> {
        noHubPending = false;
        if (!companion || connected || isDestroyed()) return;
        LinearLayout b = new LinearLayout(this);
        b.setOrientation(LinearLayout.VERTICAL);
        b.setGravity(Gravity.CENTER_HORIZONTAL);
        b.setPadding(dp(20), dp(16), dp(20), dp(16));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(S2);
        bg.setStroke(dp(1), BAD);
        bg.setCornerRadius(dp(14));
        b.setBackground(bg);
        noHubText = new TextView(this);
        noHubText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        noHubText.setTextColor(TEXT);
        noHubText.setGravity(Gravity.CENTER);
        b.addView(noHubText, new LinearLayout.LayoutParams(-2, -2));
        TextView keep = new TextView(this);
        keep.setText(Txt.t("Offen lassen"));
        keep.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        keep.setTextColor(ACCENT_TX);
        keep.setGravity(Gravity.CENTER);
        keep.setPadding(dp(24), dp(10), dp(24), dp(10));
        GradientDrawable kb = new GradientDrawable();
        kb.setColor(ACCENT);
        kb.setCornerRadius(dp(10));
        keep.setBackground(kb);
        keep.setOnClickListener(v -> {   // Zähler zurücksetzen
            noHubOff();
            updateNoHub();
        });
        LinearLayout.LayoutParams kp = new LinearLayout.LayoutParams(-2, -2);
        kp.topMargin = dp(12);
        b.addView(keep, kp);
        noHubBanner = b;
        content.addView(b, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        noHubLeft = (int) NO_HUB_WARN_S;
        HomeActivity.this.noHubTick.run();
    };

    final Runnable noHubTick = new Runnable() {
        @Override
        public void run() {
            if (!companion || connected || isDestroyed() || noHubBanner == null) return;
            if (noHubLeft <= 0) {
                Log.i(TAG, "Begleit-Modus: keine Verbindung zum PC - App schließt sich");
                finishAndRemoveTask();
                return;
            }
            noHubText.setText(Txt.t("Keine Verbindung zum PC – die App schließt sich in {0} s", noHubLeft));
            noHubLeft--;
            ui.postDelayed(this, 1000);
        }
    };

    /** Vom Hub (config tablet_rotation): merken und sofort anwenden. */
    void setRotation(int r) {
        if (r < -1 || r > 3) return;
        getSharedPreferences("deck", MODE_PRIVATE).edit().putInt("rotation", r).apply();
        holdRotation();
    }

    /**
     * Feste Ausrichtung wiederherstellen. spacedesk schaltet beim Start die automatische Drehung mit
     * Hochformat ein (accelerometer_rotation=1, user_rotation=0); liegt das Tablet flach, bliebe es danach
     * im Hochformat, bis man es anhebt. Der Hub prüft das nur alle 30 s per adb - der Launcher sofort,
     * sobald er wieder vorn ist (auch im WLAN). Vorgabe 1 (Querformat), bis der Hub etwas anderes sagt.
     */
    void holdRotation() {
        int r = getSharedPreferences("deck", MODE_PRIVATE).getInt("rotation", 1);
        if (r < 0) return;
        android.content.ContentResolver cr = getContentResolver();
        try {
            int auto = android.provider.Settings.System.getInt(cr,
                    android.provider.Settings.System.ACCELEROMETER_ROTATION, 0);
            int user = android.provider.Settings.System.getInt(cr, android.provider.Settings.System.USER_ROTATION, 0);
            if (auto == 0 && user == r) return;
            android.provider.Settings.System.putInt(cr, android.provider.Settings.System.ACCELEROMETER_ROTATION, 0);
            android.provider.Settings.System.putInt(cr, android.provider.Settings.System.USER_ROTATION, r);
            Log.i(TAG, "Ausrichtung wiederhergestellt (auto=" + auto + ", user=" + user + " -> " + r + ")");
        } catch (SecurityException | IllegalArgumentException e) {
            // läuft bei jedem onResume/Fokuswechsel - nur einmal pro Prozess melden
            if (!rotationWarned) Log.w(TAG, "Ausrichtung nicht setzbar (WRITE_SETTINGS fehlt - setup-launcher.ps1): " + e);
            rotationWarned = true;
        }
    }

    static boolean rotationWarned;

    @Override
    protected void onResume() {
        super.onResume();
        hideSystemBars();
        holdRotation();
        paused = false;
        for (int ms : new int[]{1000, 4000}) ui.postDelayed(renewKeepOn, ms);
        if (maps != null && maps.getVisibility() == View.VISIBLE) {
            maps.watch(false);   // neu beginnen: die Zeit im Hintergrund ist kein Hänger
            maps.watch(true);
            maps.seen(true);
        }
        ui.removeCallbacks(showHandle);   // noch nicht gestarteten Griff verwerfen
        stopService(new Intent(this, OverlayService.class));
        appState = null;
        if (launchedExternal) report();   // zurück aus einer App: wieder die eigene Ansicht melden
        launchedExternal = false;
        applyLang();
    }

    @Override
    protected void onPause() {
        super.onPause();
        // Cookies sofort sichern (auch Bildschirm aus): sonst schreibt WebView nur alle ~30 s, ein
        // Ausschalten des Tablets verliert dann frische Logins.
        android.webkit.CookieManager.getInstance().flush();
        if (maps != null) {
            maps.watch(false);
            maps.seen(false);   // verdeckt zeichnet die Karte nicht: Einlesen abbrechen, später von vorn
        }
        closeSound();
        closeBright();
        if (camState != CAM_OFF) {   // andere App vorn oder Bildschirm aus: nie unbemerkt weiterfilmen
            tellCamera(false);
            cameraOff(Txt.t("Kamera aus"));
        }
        // Andere App im Vordergrund - über die Kachel ODER von selbst (z. B. spacedesk beim Anstecken
        // per USB-Zubehör): Rücksprung-Griff einblenden und dem Hub melden, damit er gehaltene Tasten
        // freigibt. Die WebViews laufen bewusst weiter (WebSocket bleibt verbunden).
        if (!launchedExternal) reportState("app:extern");
        launchedExternal = true;   // onResume meldet dann wieder den eigenen Modus
        // Verzögert: Bei schnellem Pause/Resume (Systemdialog, kurz Bildschirm aus) würde ein gestarteter
        // Vordergrunddienst sonst gestoppt, bevor er startForeground ruft -> Absturz des Launchers.
        paused = true;
        ui.postDelayed(showHandle, 500);
        if (screenOnReceiver == null) {
            // Kam die fremde App bei ausgeschaltetem Bildschirm nach vorn (spacedesk beim Anstecken),
            // bricht showHandle ab - beim Einschalten nachholen, solange der Launcher pausiert ist.
            screenOnReceiver = new android.content.BroadcastReceiver() {
                @Override
                public void onReceive(android.content.Context c, Intent i) {
                    if (paused) ui.postDelayed(showHandle, 1000);   // länger: der Launcher selbst kommt sonst zuerst
                }
            };
            // RECEIVER_NOT_EXPORTED ist eine API-33-Konstante (als Zahl einkompiliert); Android 8-12
            // ignorieren das Flag - kein Absturz, SCREEN_ON ist dort ohnehin ein reiner System-Broadcast
            registerReceiver(screenOnReceiver, new android.content.IntentFilter(Intent.ACTION_SCREEN_ON),
                    RECEIVER_NOT_EXPORTED);
        }
    }

    boolean paused;
    android.content.BroadcastReceiver screenOnReceiver;

    final Runnable showHandle = () -> {
        boolean screenOn = getSystemService(android.os.PowerManager.class).isInteractive();
        if (companion || !screenOn || !android.provider.Settings.canDrawOverlays(this)) return;
        try {
            startForegroundService(new Intent(this, OverlayService.class));
        } catch (Exception e) {
            Log.w(TAG, "Overlay nicht startbar", e);
        }
    };

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            hideSystemBars();
            holdRotation();   // auch nach Dialogen/Overlays, die keinen onResume auslösen
        }
    }

    /**
     * Speicher knapp: verdeckte Ansichten freigeben, bevor Android den gemeinsamen WebView-Renderer beendet (der
     * nähme Panel, Touchpad und Karte gleichzeitig mit). Die Steuerseite bleibt; was fehlt, wird beim nächsten
     * Anzeigen neu gebaut. BACKGROUND kommt schon beim bloßen Wechsel in eine andere App (spacedesk): dann nur die
     * schweren fremden Seiten (Karte, Web-Kachel), Panel und Touchpad behalten ihren Zustand. Alles Verdeckte erst
     * bei echter Not - ab Android 14 kommen RUNNING_CRITICAL/MODERATE/COMPLETE nicht mehr an, dort zählt die
     * Speichermeldung des Systems (MemoryInfo.lowMemory).
     */
    @Override
    public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (level != TRIM_MEMORY_RUNNING_CRITICAL && level < TRIM_MEMORY_BACKGROUND) return;
        boolean severe = level == TRIM_MEMORY_RUNNING_CRITICAL || level >= TRIM_MEMORY_MODERATE || lowMemory();
        int n = freeHidden(severe);
        if (n > 0) Log.w(TAG, "Speicher knapp (Stufe " + level + "): " + n + " verdeckte Ansicht(en) freigegeben");
    }

    boolean lowMemory() {
        android.app.ActivityManager.MemoryInfo mi = new android.app.ActivityManager.MemoryInfo();
        getSystemService(android.app.ActivityManager.class).getMemoryInfo(mi);
        return mi.lowMemory;
    }

    /** Verdeckte Web-Kachel und Karten-Kachel, mit withHub auch verdeckte Hub-Seiten (Panel, Touchpad …)
     *  freigeben; gibt die Anzahl zurück. Die sichtbare Ansicht bleibt immer. */
    int freeHidden(boolean withHub) {
        int n = 0;
        for (Map.Entry<String, WebView> e : new ArrayList<>(webViews.entrySet())) {
            if (!withHub) break;
            if (e.getValue().getVisibility() == View.VISIBLE) continue;
            removeWebView(e.getKey());
            n++;
        }
        if (withHub && sound != null && sound.web != null && !sound.isOpen()) {
            sound.drop();
            n++;
        }
        if (browser != null && browser.getVisibility() != View.VISIBLE) {
            content.removeView(browser);
            browser.destroy();
            browser = null;
            n++;
        }
        if (maps != null && maps.getVisibility() != View.VISIBLE) {
            dropMaps();
            n++;
        }
        return n;
    }

    /** Karten-Kachel verwerfen (wird bei showMaps mit den letzten Hub-Daten neu gebaut). */
    void dropMaps() {
        if (maps == null) return;
        maps.leave();
        content.removeView(maps);
        maps.destroy();
        maps = null;
        mapsStale = false;
    }

    @Override
    @SuppressWarnings("MissingSuperCall")
    public void onBackPressed() {
        // Startbildschirm-Modus: Zurück-Taste ohne Wirkung. Begleit-Modus (normale App): in den Hintergrund,
        // wie bei jeder App - sonst kommt man ohne Startbildschirm-Geste nicht mehr heraus.
        if (sound != null && sound.isOpen()) closeSound();
        else if (bright != null && bright.isOpen()) closeBright();
        else if (companion) moveTaskToBack(true);
    }

    @Override
    protected void onDestroy() {
        if (current == this) current = null;
        if (link != null) link.stop();
        if (cam != null) cam.stop();
        ui.removeCallbacksAndMessages(null);
        if (screenOnReceiver != null) unregisterReceiver(screenOnReceiver);
        for (String id : new ArrayList<>(webViews.keySet())) removeWebView(id);
        if (browser != null) browser.destroy();
        if (maps != null) maps.destroy();
        if (sound != null) sound.drop();
        if (ctlView != null) {
            root.removeView(ctlView);
            ctlView.destroy();
            ctlView = null;
        }
        super.onDestroy();
    }
}
