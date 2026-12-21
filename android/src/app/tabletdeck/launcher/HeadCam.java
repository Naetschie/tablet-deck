package app.tabletdeck.launcher;

import android.annotation.SuppressLint;
import android.content.Context;
import android.graphics.ImageFormat;
import android.graphics.Rect;
import android.graphics.YuvImage;
import android.hardware.camera2.CameraCaptureSession;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraDevice;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.CaptureRequest;
import android.media.Image;
import android.media.ImageReader;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.SystemClock;
import android.util.Log;
import android.util.Range;

import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.util.Collections;

/**
 * Frontkamera fürs Headtracking: 640x480 mit 30 Bildern/s als JPEG an den Rechenprozess am PC
 * (bridge/headtrack/worker.py) über 127.0.0.1 (adb reverse, nur USB). Gespeichert wird nichts.
 * Läuft nur zwischen start() und stop(); HomeActivity startet sie ausschließlich nach einem Tipp in der Leiste.
 */
class HeadCam {
    static final int W = 640, H = 480, QUALITY = 75;
    /** Feste Belichtung: Die Automatik nahm im Dunkeln über 40 ms und bremste auf rund 21 Bilder/s. 20 ms = kein
     *  Flimmern bei 50-Hz-Licht. Helligkeit regelt gain() über die Empfindlichkeit. */
    static final long EXPOSURE_NS = 20_000_000L, FRAME_NS = 33_333_333L;
    static final int BRIGHT = 105;

    interface Listener {
        /** Kamera ist von selbst ausgegangen (Fehler, andere App, PC weg). Kommt auf einem Hilfs-Thread. */
        void onEnded(String why);
    }

    private final Context ctx;
    private final Listener listener;
    private final int port;
    private final String token;
    private final Object lock = new Object();
    private volatile boolean running;
    private volatile boolean opening;   // openCamera läuft: Der Thread muss den Rückruf noch annehmen können
    private HandlerThread thread;
    private Handler handler;
    private CameraDevice camera;
    private CameraCaptureSession session;
    private CaptureRequest.Builder request;
    private ImageReader reader;
    private volatile Socket socket;
    private byte[] next;          // fertiges Bild, das noch gesendet werden muss (unter lock)
    private long nextTime;
    private int rotation, iso, isoMin = 100, isoMax = 800, frames;
    private volatile float rtt = -1;

    HeadCam(Context ctx, int port, String token, Listener listener) {
        this.ctx = ctx;
        this.port = port;
        this.token = token;
        this.listener = listener;
    }

    /** Die Berechtigung hat HomeActivity vorher geprüft. displayRotation: 0..3 wie Display.getRotation(). */
    @SuppressLint("MissingPermission")
    void start(int displayRotation) {
        running = true;
        thread = new HandlerThread("headcam");
        thread.start();
        handler = new Handler(thread.getLooper());
        Thread net = new Thread(this::send, "headcam-net");
        net.setDaemon(true);
        net.start();
        try {
            CameraManager m = ctx.getSystemService(CameraManager.class);
            String id = null;
            CameraCharacteristics ch = null;
            for (String i : m.getCameraIdList()) {
                CameraCharacteristics c = m.getCameraCharacteristics(i);
                Integer facing = c.get(CameraCharacteristics.LENS_FACING);
                if (facing != null && facing == CameraCharacteristics.LENS_FACING_FRONT) {
                    id = i;
                    ch = c;
                    break;
                }
            }
            if (id == null) {
                end("keine Frontkamera");
                return;
            }
            Integer sensor = ch.get(CameraCharacteristics.SENSOR_ORIENTATION);
            rotation = ((sensor == null ? 0 : sensor) + displayRotation * 90) % 360;   // Frontkamera
            Range<Integer> r = ch.get(CameraCharacteristics.SENSOR_INFO_SENSITIVITY_RANGE);
            boolean manual = r != null;
            if (manual) {
                isoMin = r.getLower();
                isoMax = r.getUpper();
            }
            iso = isoMax;
            reader = ImageReader.newInstance(W, H, ImageFormat.YUV_420_888, 3);
            reader.setOnImageAvailableListener(this::frame, handler);
            opening = true;
            m.openCamera(id, new CameraDevice.StateCallback() {
                @Override
                public void onOpened(CameraDevice d) {
                    opening = false;
                    camera = d;
                    if (running) open(d, manual);
                    else release();      // währenddessen ausgeschaltet
                }

                @Override
                public void onDisconnected(CameraDevice d) {
                    lost(d, Txt.t("Kamera von einer anderen App belegt"));
                }

                @Override
                public void onError(CameraDevice d, int error) {
                    lost(d, Txt.t("Kamerafehler {0}", error));
                }
            }, handler);
        } catch (Exception e) {
            opening = false;
            end(Txt.t("Kamera nicht verfügbar ({0})", e.getClass().getSimpleName()));
        }
    }

    @SuppressWarnings("deprecation")   // SessionConfiguration gibt es erst ab API 28, minSdk 26
    private void open(CameraDevice d, boolean manual) {
        try {
            d.createCaptureSession(Collections.singletonList(reader.getSurface()), new CameraCaptureSession.StateCallback() {
                @Override
                public void onConfigured(CameraCaptureSession s) {
                    if (!running) return;
                    try {
                        CaptureRequest.Builder q = d.createCaptureRequest(CameraDevice.TEMPLATE_RECORD);
                        q.addTarget(reader.getSurface());
                        if (manual) {
                            q.set(CaptureRequest.CONTROL_AE_MODE, CaptureRequest.CONTROL_AE_MODE_OFF);
                            q.set(CaptureRequest.SENSOR_EXPOSURE_TIME, EXPOSURE_NS);
                            q.set(CaptureRequest.SENSOR_FRAME_DURATION, FRAME_NS);
                            q.set(CaptureRequest.SENSOR_SENSITIVITY, iso);
                        } else {
                            q.set(CaptureRequest.CONTROL_AE_TARGET_FPS_RANGE, new Range<>(30, 30));
                        }
                        session = s;
                        request = manual ? q : null;
                        s.setRepeatingRequest(q.build(), null, handler);
                    } catch (Exception e) {
                        end(Txt.t("Kamera startet nicht ({0})", e.getClass().getSimpleName()));
                    }
                }

                @Override
                public void onConfigureFailed(CameraCaptureSession s) {
                    end(Txt.t("Kamera lässt sich nicht einrichten"));
                }
            }, handler);
        } catch (Exception e) {
            end(Txt.t("Kamera startet nicht ({0})", e.getClass().getSimpleName()));
        }
    }

    /** Neues Bild: nur umwandeln, wenn das vorige schon gesendet ist (sonst staut sich Verzögerung an). */
    private void frame(ImageReader r) {
        try (Image img = r.acquireLatestImage()) {
            if (img == null || !running) return;
            long t = SystemClock.elapsedRealtimeNanos();
            synchronized (lock) {
                if (next != null) return;
            }
            byte[] n = nv21(img);
            if (++frames % 10 == 0) gain(n);
            ByteArrayOutputStream out = new ByteArrayOutputStream(60_000);
            new YuvImage(n, ImageFormat.NV21, W, H, null).compressToJpeg(new Rect(0, 0, W, H), QUALITY, out);
            synchronized (lock) {
                next = out.toByteArray();
                nextTime = t;
                lock.notifyAll();
            }
        } catch (IllegalStateException e) {
            // Leser beim Ausschalten schon geschlossen
        }
    }

    private static byte[] nv21(Image img) {
        byte[] n = new byte[W * H * 3 / 2];
        Image.Plane[] p = img.getPlanes();
        ByteBuffer y = p[0].getBuffer();
        for (int k = 0; k < H; k++) {
            y.position(k * p[0].getRowStride());
            y.get(n, k * W, W);
        }
        byte[] u = new byte[p[1].getBuffer().remaining()], v = new byte[p[2].getBuffer().remaining()];
        p[1].getBuffer().get(u);
        p[2].getBuffer().get(v);
        int row = p[1].getRowStride(), px = p[1].getPixelStride(), o = W * H;
        for (int k = 0; k < H / 2; k++) {
            for (int x = 0; x < W / 2; x++) {
                int a = k * row + x * px;
                n[o++] = v[a];
                n[o++] = u[a];
            }
        }
        return n;
    }

    /** Helligkeit über die Empfindlichkeit nachregeln, in kleinen Schritten. */
    private void gain(byte[] n) {
        if (request == null || session == null) return;
        long sum = 0;
        int c = 0;
        for (int k = 0; k < W * H; k += 97) {
            sum += n[k] & 255;
            c++;
        }
        float step = Math.max(.7f, Math.min(1.4f, BRIGHT / Math.max(sum / (float) c, 1f)));
        int want = Math.max(isoMin, Math.min(isoMax, Math.round(iso * step)));
        if (Math.abs(want - iso) < iso * .08f) return;
        iso = want;
        try {
            request.set(CaptureRequest.SENSOR_SENSITIVITY, iso);
            session.setRepeatingRequest(request.build(), null, handler);
        } catch (Exception e) {
            // Kamera geht gerade aus
        }
    }

    /** Sende-Thread: verbinden, Token, dann Bild für Bild. Reißt die Verbindung ab, ein paar Sekunden neu versuchen. */
    private void send() {
        long lost = SystemClock.elapsedRealtime();
        while (running && SystemClock.elapsedRealtime() - lost < 10_000) {
            try (Socket s = new Socket()) {
                socket = s;
                s.connect(new InetSocketAddress("127.0.0.1", port), 1500);
                s.setTcpNoDelay(true);
                DataOutputStream o = new DataOutputStream(new BufferedOutputStream(s.getOutputStream(), 1 << 16));
                DataInputStream in = new DataInputStream(s.getInputStream());
                o.write((token + "\n").getBytes("UTF-8"));
                Thread back = new Thread(() -> {
                    try {
                        while (true) rtt = (SystemClock.elapsedRealtimeNanos() - in.readLong()) / 1e6f;
                    } catch (IOException e) {
                        // Verbindung zu
                    }
                }, "headcam-rtt");
                back.setDaemon(true);
                back.start();
                while (running) {
                    byte[] d;
                    long t;
                    synchronized (lock) {
                        while (next == null && running) lock.wait(500);
                        if (!running) break;
                        d = next;
                        t = nextTime;
                    }
                    o.writeInt(d.length);
                    o.writeInt(rotation);
                    o.writeLong(t);
                    o.writeFloat(rtt);
                    o.write(d);
                    o.flush();
                    lost = SystemClock.elapsedRealtime();
                    synchronized (lock) {
                        next = null;
                    }
                }
            } catch (InterruptedException e) {
                return;
            } catch (IOException e) {
                if (running) SystemClock.sleep(500);
            }
        }
        if (running) end("PC nicht erreichbar");
    }

    private void end(String why) {
        synchronized (this) {         // Sende- und Kamera-Thread können gleichzeitig kommen: nur einer meldet
            if (!running) return;
            stop();
        }
        Log.i(HomeActivity.TAG, "Kamera beendet: " + why);
        listener.onEnded(why);
    }

    synchronized void stop() {
        if (!running) return;
        running = false;
        synchronized (lock) {
            next = null;
            lock.notifyAll();
        }
        try {
            if (socket != null) socket.close();
        } catch (IOException e) {
            // schon zu
        }
        // Kamera auf ihrem eigenen Thread schließen: kein Bild und kein Rückruf läuft dann noch
        handler.post(this::release);
    }

    private void lost(CameraDevice d, String why) {
        opening = false;
        camera = d;
        if (running) end(why);
        else release();
    }

    /** Auf dem Kamera-Thread. Wird die Kamera gerade erst geöffnet, räumt der Rückruf auf - sonst bliebe sie offen. */
    private void release() {
        if (opening) return;
        if (camera != null) camera.close();
        if (reader != null) reader.close();
        thread.quitSafely();
    }
}
