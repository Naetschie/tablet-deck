package app.tabletdeck.launcher;

import android.annotation.SuppressLint;
import android.content.ContentResolver;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.os.SystemClock;
import android.provider.Settings;
import android.util.Log;
import android.util.TypedValue;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;

/**
 * Helligkeit des Tablets: ein Regler, geht ohne Hub. Der Hintergrund wird nicht abgedunkelt, sonst ließe sich die
 * Helligkeit schlecht beurteilen. Als Startbildschirm stellt er die Android-Helligkeit (Recht WRITE_SETTINGS, wie die
 * Ausrichtung), im Begleit-Modus oder ohne das Recht nur die des eigenen Fensters.
 */
class BrightPane extends PopPane {
    static final int MIN = 5, MAX = 255;     // Android-Werte; MIN: der Bildschirm wird nie ganz schwarz
    static final float LOW = .02f;           // unteres Ende des Reglers

    final Slider slider;

    BrightPane(HomeActivity a) {
        super(a, 360, 80, 3000, Txt.t("Helligkeit schließen"));
        slider = new Slider();
        LayoutParams lp = new LayoutParams(-1, -1);
        int m = a.dp(12);
        lp.setMargins(m, m, m, m);
        box.addView(slider, lp);
    }

    @Override
    void open() {
        slider.show(fromRaw(read()));
        super.open();
    }

    @Override
    void close() {
        a.closeBright();
    }

    /** Das Auge unterscheidet dunkle Stufen feiner: quadratisch statt linear, sonst läge fast alles ganz links. */
    static int toRaw(float p) {
        return Math.round(MIN + (MAX - MIN) * p * p);
    }

    static float fromRaw(int raw) {
        float p = (float) Math.sqrt(Math.max(0, raw - MIN) / (float) (MAX - MIN));
        return Math.max(LOW, Math.min(1f, p));
    }

    /** Nur das eigene Fenster: Handy oder Tablet, das auch ohne den PC genutzt wird, oder das Recht fehlt. */
    static boolean windowOnly(HomeActivity a) {
        return a.companion || !Settings.System.canWrite(a);
    }

    int read() {
        float w = a.getWindow().getAttributes().screenBrightness;
        if (w >= 0) return Math.round(w * MAX);
        return Settings.System.getInt(a.getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, 128);
    }

    void write(int raw) {
        if (windowOnly(a)) {
            window(a, raw / (float) MAX);
            return;
        }
        release(a);   // das Recht kam erst nach dem letzten Verstellen dazu
        ContentResolver cr = a.getContentResolver();
        try {
            // automatische Helligkeit überginge den Wert
            if (Settings.System.getInt(cr, Settings.System.SCREEN_BRIGHTNESS_MODE, 0) != 0)
                Settings.System.putInt(cr, Settings.System.SCREEN_BRIGHTNESS_MODE, 0);
            Settings.System.putInt(cr, Settings.System.SCREEN_BRIGHTNESS, raw);
        } catch (SecurityException | IllegalArgumentException e) {
            Log.w(HomeActivity.TAG, "Helligkeit nicht setzbar: " + e);
        }
    }

    /** Zurück im Startbildschirm-Modus: Rest aus dem Begleit-Modus weg, es gilt wieder die Android-Helligkeit. */
    static void release(HomeActivity a) {
        if (!windowOnly(a)) window(a, WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE);
    }

    private static void window(HomeActivity a, float v) {
        WindowManager.LayoutParams lp = a.getWindow().getAttributes();
        if (lp.screenBrightness == v) return;
        lp.screenBrightness = v;
        a.getWindow().setAttributes(lp);
    }

    /** Aussehen wie .slider in web/lib/ui.css: getönte Füllung mit Kante, Name links, Prozent rechts. */
    class Slider extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private float p;
        private int finger, sent;
        private long sentAt;

        Slider() {
            super(BrightPane.this.a);
            setBackgroundColor(HomeActivity.S3);
            round(this, a.dp(12));
            setFocusable(false);
            paint.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
            paint.setTextSize(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 15,
                    getResources().getDisplayMetrics()));
        }

        void show(float v) {
            p = v;
            setContentDescription(Txt.t("Helligkeit") + ", " + percent());
            invalidate();
        }

        String percent() {
            return Math.round(p * 100) + " %";
        }

        @Override
        protected void onDraw(Canvas c) {
            int w = getWidth(), h = getHeight(), pad = a.dp(12);
            float x = p * w;
            paint.setColor(HomeActivity.alpha(HomeActivity.ACCENT, 0x4D));
            c.drawRect(0, 0, x, h, paint);
            paint.setColor(HomeActivity.ACCENT);
            c.drawRect(x - a.dp(3), 0, x, h, paint);
            paint.setColor(HomeActivity.TEXT);
            float y = (h - paint.ascent() - paint.descent()) / 2;
            c.drawText(Txt.t("Helligkeit"), pad, y, paint);
            String s = percent();
            c.drawText(s, w - pad - paint.measureText(s), y, paint);
        }

        @SuppressLint("ClickableViewAccessibility")
        @Override
        public boolean onTouchEvent(MotionEvent e) {
            int act = e.getActionMasked();
            if (act == MotionEvent.ACTION_DOWN) {
                finger = e.getPointerId(0);
                sent = -1;
            }
            boolean end = act == MotionEvent.ACTION_UP || act == MotionEvent.ACTION_CANCEL;
            int i = e.findPointerIndex(finger);   // nur der erste Finger zählt
            if (i >= 0 && act != MotionEvent.ACTION_CANCEL && getWidth() > 0)
                show(Math.max(LOW, Math.min(1f, e.getX(i) / getWidth())));
            int raw = toRaw(p);
            long now = SystemClock.uptimeMillis();
            // beim Ziehen höchstens alle 50 ms schreiben, den Endwert immer
            if (raw != sent && (end || now - sentAt >= 50)) {
                write(raw);
                sent = raw;
                sentAt = now;
            }
            return true;
        }
    }
}
