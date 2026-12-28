package app.tabletdeck.launcher;

import android.webkit.WebView;

/** Ton-Feld (Lautstärke, Mixer, Wiedergabe, Ausgabe): Inhalt ist die Hub-Seite /ton/. */
class SoundPane extends PopPane {
    static final String PATH = "/ton/";

    WebView web;
    long openedAt;

    SoundPane(HomeActivity a) {
        super(a, 360, 540, 6000, Txt.t("Ton schließen"));
        setBackgroundColor(0x66000000);
    }

    @Override
    void open() {
        ensureWeb();
        super.open();
    }

    @Override
    void close() {
        a.closeSound();
    }

    /** Die Seite bleibt noch eine Weile geladen: beim nächsten Öffnen wieder mit den Reglern statt der Geräteliste. */
    @Override
    void hide() {
        super.hide();
        if (web != null) web.evaluateJavascript(
                "document.querySelectorAll('.mixer.pick').forEach(function(e){e.classList.remove('pick')})", null);
    }

    /** Offene Geräteliste: wer dort liest, soll sie nicht verlieren - dann beginnt die Zeit von vorn. */
    @Override
    void onIdle() {
        if (web == null) {
            close();
            return;
        }
        int g = gen;
        web.evaluateJavascript("!!document.querySelector('.mixer.pick')", r -> {
            if (!isOpen() || g != gen) return;   // inzwischen berührt oder geschlossen
            if ("true".equals(r)) arm();
            else close();
        });
    }

    void ensureWeb() {
        if (web != null) return;
        openedAt = android.os.SystemClock.uptimeMillis();   // nur beim Laden messen
        web = a.newHubWebView(null, HomeActivity.HUB_PORT);
        web.setBackgroundColor(HomeActivity.PANEL);
        web.setFocusable(false);
        web.setFocusableInTouchMode(false);
        box.addView(web, new LayoutParams(-1, -1));
        web.loadUrl(a.hub() + PATH);
    }

    /** Seite verwerfen (Renderer weg, Hub-Wechsel, Speicher); ensureWeb lädt sie neu. */
    void drop() {
        if (web == null) return;
        box.removeView(web);
        web.destroy();
        web = null;
    }
}
