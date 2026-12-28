package app.tabletdeck.launcher;

import android.graphics.Outline;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewOutlineProvider;
import android.widget.FrameLayout;

/**
 * Feld, das ein Knopf der Leiste über der aktuellen Ansicht aufklappt (Ton, Helligkeit) - quer neben der Leiste,
 * hochkant als Blatt von unten. Es ist kein Moduswechsel: Der Hub erfährt nichts davon, am Panel gehaltene Tasten
 * bleiben gehalten. Ein Tipp daneben schließt das Feld und kommt nie bei der Ansicht darunter an. Es bekommt keinen
 * Fokus, sonst meldet das Panel "blur" und löst Gehaltenes. Einige Sekunden nach der letzten Berührung schließt es
 * sich selbst; solange ein Finger aufliegt, nicht.
 */
abstract class PopPane extends FrameLayout {
    static final int GAP = 8;

    final HomeActivity a;
    final FrameLayout box;
    private final int width, height;
    private final long idleMs;
    private final Runnable idle = this::onIdle;
    private boolean touching;
    int gen;   // steigt mit jeder Berührung und jedem Neustart der Zeit

    PopPane(HomeActivity a, int width, int height, long idleMs, String closeLabel) {
        super(a);
        this.a = a;
        this.width = width;
        this.height = height;
        this.idleMs = idleMs;
        setContentDescription(closeLabel);
        setOnClickListener(v -> close());   // erst beim Loslassen: die Geste bleibt ganz bei diesem Feld
        box = new FrameLayout(a);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(HomeActivity.PANEL);
        bg.setStroke(1, HomeActivity.LINE);
        bg.setCornerRadius(a.dp(16));
        box.setBackground(bg);
        box.setPadding(1, 1, 1, 1);
        box.setClickable(true);   // Lücken neben dem Inhalt schließen nicht
        round(box, a.dp(16));
        addView(box);
        // klickbar hieße sonst fokussierbar (Tastatur, Tastendruck per ADB) - das Panel bekäme „blur“
        setFocusable(false);
        box.setFocusable(false);
        setDescendantFocusability(FOCUS_BLOCK_DESCENDANTS);
        setVisibility(GONE);
    }

    static void round(View view, int radius) {
        view.setOutlineProvider(new ViewOutlineProvider() {
            @Override
            public void getOutline(View v, Outline o) {
                o.setRoundRect(0, 0, v.getWidth(), v.getHeight(), radius);
            }
        });
        view.setClipToOutline(true);
    }

    /** Größe und Lage des Felds bei jedem Messen neu (Drehen, geänderte Bildschirmgröße bei offenem Feld). */
    @Override
    protected void onMeasure(int ws, int hs) {
        boolean sheet = a.bottomBar;
        int gap = a.dp(GAP), w = MeasureSpec.getSize(ws) - 2 * gap, h = MeasureSpec.getSize(hs) - 2 * gap;
        LayoutParams lp = (LayoutParams) box.getLayoutParams();
        lp.width = Math.max(1, sheet ? w : Math.min(a.dp(width), w));
        lp.height = Math.max(1, Math.min(a.dp(height), h));
        lp.gravity = Gravity.BOTTOM | (sheet ? Gravity.CENTER_HORIZONTAL : Gravity.START);
        lp.setMargins(gap, gap, gap, gap);
        super.onMeasure(ws, hs);
    }

    boolean isOpen() {
        return getVisibility() == VISIBLE;
    }

    void open() {
        setVisibility(VISIBLE);
        arm();
        setAlpha(a.light ? 1f : 0f);
        if (!a.light) animate().alpha(1f).setDuration(150).start();
    }

    void hide() {
        disarm();
        animate().cancel();
        setVisibility(GONE);
    }

    /** Über HomeActivity schließen (dort hängt der Knopf in der Leiste dran). */
    abstract void close();

    /** Zeit ohne Berührung abgelaufen. */
    void onIdle() {
        close();
    }

    void arm() {
        disarm();
        if (isOpen() && !touching) a.ui.postDelayed(idle, idleMs);
    }

    void disarm() {
        gen++;
        a.ui.removeCallbacks(idle);
    }

    @Override
    public boolean dispatchTouchEvent(MotionEvent e) {
        int act = e.getActionMasked();
        if (act == MotionEvent.ACTION_DOWN) {
            touching = true;
            disarm();
        }
        boolean r = super.dispatchTouchEvent(e);
        if (act == MotionEvent.ACTION_UP || act == MotionEvent.ACTION_CANCEL) {
            touching = false;
            arm();
        }
        return r;
    }
}
