package app.tabletdeck.launcher;

import android.content.Context;

import java.util.HashMap;
import java.util.Map;

/**
 * Texte der Launcher-App. Wie im Hub (bridge/i18n.py) ist der deutsche Text der Schlüssel; ohne Eintrag bleibt er deutsch.
 * Die Sprache gibt der Hub vor (/ctl "lang"), bis zur ersten Verbindung gilt Englisch.
 */
final class Txt {
    private static final Map<String, String> EN = new HashMap<>();
    static volatile String lang = "en";

    private Txt() {}

    static void load(Context c) {
        lang = c.getSharedPreferences("deck", Context.MODE_PRIVATE).getString("lang", "en");
    }

    /** true, wenn sich die Sprache geändert hat (gemerkt für den nächsten Start). */
    static boolean set(Context c, String l) {
        if (!("en".equals(l) || "de".equals(l)) || l.equals(lang)) return false;
        lang = l;
        c.getSharedPreferences("deck", Context.MODE_PRIVATE).edit().putString("lang", l).apply();
        return true;
    }

    /** Text in der eingestellten Sprache; {0}, {1} … werden durch args ersetzt. */
    static String t(String de, Object... args) {
        String s = "de".equals(lang) ? de : EN.getOrDefault(de, de);
        for (int i = 0; i < args.length; i++) s = s.replace("{" + i + "}", String.valueOf(args[i]));
        return s;
    }

    static {
        EN.put("Adresse eingeben oder vom PC senden", "Enter an address or send one from the PC");
        EN.put("Kamera von einer anderen App belegt", "Camera is in use by another app");
        EN.put("Kamerafehler {0}", "Camera error {0}");
        EN.put("Kamera nicht verfügbar ({0})", "Camera not available ({0})");
        EN.put("Kamera startet nicht ({0})", "Camera does not start ({0})");
        EN.put("Kamera lässt sich nicht einrichten", "Camera cannot be set up");
        EN.put("Ton", "Sound");
        EN.put(", stumm", ", muted");
        EN.put("Kamera", "Camera");
        EN.put(", aus", ", off");
        EN.put(", startet", ", starting");
        EN.put(", an", ", on");
        EN.put(", an, kein Gesicht", ", on, no face");
        EN.put("SPIEL", "GAME");
        EN.put("ANBIETER", "PROVIDER");
        EN.put("Noch kein Spiel mit Karten - Kartenanbieter stehen in games.json am PC (Feld maps).",
                "No game with maps yet - map providers are set in games.json on the PC (field maps).");
        EN.put("Kamera geht nur mit dem PC per USB", "The camera only works with the PC via USB");
        EN.put("Ohne Kamera-Berechtigung kein Headtracking", "No head tracking without camera permission");
        EN.put("Headtracking am PC antwortet nicht", "Head tracking on the PC does not respond");
        EN.put("Kamera aus", "Camera off");
        EN.put("Kamera aus: Verbindung zum PC getrennt", "Camera off: disconnected from the PC");
        EN.put("Offen lassen", "Keep open");
        EN.put("Keine Verbindung zum PC – die App schließt sich in {0} s", "No connection to the PC – the app closes in {0} s");
        EN.put("Neu laden", "Reload");
        EN.put("Karte wird einmalig eingelesen …", "Reading the map once …");
        EN.put("{0}: {1} von {2} Karten eingelesen", "{0}: {1} of {2} maps read");
        EN.put("Liest {0} … {1} von {2}", "Reading {0} … {1} of {2}");
        EN.put("Fehlende jetzt einlesen", "Read missing maps now");
        EN.put("Die Karte blättert dabei von selbst. Lass sie so lange offen.", "The map switches by itself. Keep it open until it is done.");
        EN.put("Nur eingelesene Karten springen mit, wenn du im Spiel das Gebiet wechselst.", "Only maps that have been read follow you when you change areas in the game.");
        EN.put("Vollbild", "Full screen");
        EN.put("Große Karte", "Large map");
        EN.put("Mein Zeichen zeigen", "Show my marker");
        EN.put("Die Karte bremst dieses Gerät.", "The map slows down this device.");
        EN.put("Der Light-Modus zeichnet Karten in geringerer Auflösung und gibt verdeckte Seiten frei.",
                "Light mode draws maps at a lower resolution and releases hidden pages.");
        EN.put("Nicht jetzt", "Not now");
        EN.put("Light-Modus einschalten", "Turn on light mode");
        EN.put("Keine Karte", "No map");
        EN.put("Warte auf den PC …", "Waiting for the PC …");
        EN.put("Spiel wählen", "Choose game");
        EN.put("Schließen", "Close");
        EN.put("  · läuft", "  · running");
        EN.put("Für dieses Spiel ist noch kein Kartenanbieter hinterlegt (games.json am PC, Feld maps).",
                "No map provider is set for this game yet (games.json on the PC, field maps).");
        EN.put("Rücksprung-Griff", "Return handle");
        EN.put("Griff am linken Rand führt zurück", "The handle on the left edge takes you back");
        EN.put("Ton schließen", "Close sound");
        EN.put("Helligkeit", "Brightness");
        EN.put("Helligkeit schließen", "Close brightness");
    }
}
