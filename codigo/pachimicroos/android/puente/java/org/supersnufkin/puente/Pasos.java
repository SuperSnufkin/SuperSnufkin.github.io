package org.supersnufkin.puente;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.database.Cursor;
import android.net.Uri;
import android.os.Environment;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.webkit.MimeTypeMap;

import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import javax.net.ssl.HttpsURLConnection;

/** Lleva y trae archivos aunque cierres la pantalla. */
public class Pasos extends Service {
    private final ExecutorService hilo = Executors.newSingleThreadExecutor();
    private final Handler aqui = new Handler(Looper.getMainLooper());
    private int faltan, ultimo;
    private long tAviso;

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(final Intent i, int f, final int id) {
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("pasos", "Archivos en camino", NotificationManager.IMPORTANCE_LOW));
        startForeground(1, aviso("Puente Pachi", 0), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        ultimo = id;
        if (i == null) { stopSelf(); return START_NOT_STICKY; }
        if (i.hasExtra("baja")) pon(new Runnable() { @Override public void run() { baja(i.getStringExtra("baja"), i.getStringExtra("nombre")); } });
        else if (i.getClipData() != null) for (int k = 0; k < i.getClipData().getItemCount(); k++) {
            final Uri u = i.getClipData().getItemAt(k).getUri();
            final String cl = "a" + id + "_" + k;
            if (u != null) pon(new Runnable() { @Override public void run() { sube(u, cl); } });
        }
        if (faltan == 0) stopSelf();
        return START_NOT_STICKY;
    }

    private void pon(final Runnable r) {
        faltan++;
        hilo.execute(new Runnable() { @Override public void run() {
            try { r.run(); } finally {
                aqui.post(new Runnable() { @Override public void run() { if (--faltan == 0) { stopForeground(STOP_FOREGROUND_REMOVE); stopSelf(ultimo); } } });
            }
        } });
    }

    private Notification aviso(String t, int por) {
        return new Notification.Builder(this, "pasos").setSmallIcon(R.drawable.ic_aviso).setContentTitle(t).setProgress(100, por, por == 0).setOngoing(true).setOnlyAlertOnce(true)
            .setContentIntent(PendingIntent.getActivity(this, 0, new Intent(this, Principal.class), PendingIntent.FLAG_IMMUTABLE)).build();
    }

    private void va(String js, String nombre, long a, long t) {
        long h = System.currentTimeMillis();
        if (h - tAviso < 200) return;
        tAviso = h;
        Principal.js(js);
        getSystemService(NotificationManager.class).notify(1, aviso(nombre, t > 0 ? (int) (a * 100 / t) : 0));
    }

    private static String q(String s) { return JSONObject.quote(s == null ? "" : s); }

    private static String error(Exception e) {
        String m = e.getMessage();
        return e instanceof Falla && m != null ? m : e instanceof java.io.FileNotFoundException || e instanceof SecurityException ? "La otra app ya no deja leer el archivo" : "Se cortó la conexión con la computadora";
    }

    static final class Falla extends IOException { Falla(String m) { super(m); } }

    private static Falla deServidor(HttpsURLConnection x) throws IOException {
        String m = "";
        try { m = new JSONObject(Red.lee(x)).optString("error"); } catch (org.json.JSONException e) { /* sin detalle */ }
        return new Falla(m.isEmpty() ? "La computadora no lo aceptó" : m);
    }

    private void sube(Uri u, String cl) {
        ContentResolver cr = getContentResolver();
        String nombre = "archivo";
        long n = -1;
        File tmp = null;
        try {
            if (!"content".equals(u.getScheme())) throw new Falla("Esa app no compartió un archivo");
            try (Cursor c = cr.query(u, null, null, null, null)) {
                if (c != null && c.moveToFirst()) {
                    int a = c.getColumnIndex(OpenableColumns.DISPLAY_NAME), b = c.getColumnIndex(OpenableColumns.SIZE);
                    if (a >= 0 && c.getString(a) != null) nombre = c.getString(a);
                    if (b >= 0 && !c.isNull(b)) n = c.getLong(b);
                }
            } catch (RuntimeException e) { /* hay apps que no dicen el nombre */ }
            if (nombre.indexOf('.') < 0) {
                String e = MimeTypeMap.getSingleton().getExtensionFromMimeType(cr.getType(u));
                if (e != null) nombre += "." + e;
            }
            Principal.js("_sube(" + q(cl) + "," + q(nombre) + ",0," + Math.max(n, 0) + ",'')");
            if (n <= 0) { // no dice cuánto mide: se copia antes
                tmp = File.createTempFile("paso", null, getCacheDir());
                try (InputStream i = cr.openInputStream(u); OutputStream o = new FileOutputStream(tmp)) { copia(i, o, Long.MAX_VALUE, null, null, 0, 0); }
                n = tmp.length();
            }
            for (int v = 0; ; v++) try {
                HttpsURLConnection x = Red.abre(this, "PUT", "/p/sube?nombre=" + Uri.encode(nombre));
                x.setDoOutput(true);
                x.setFixedLengthStreamingMode(n);
                x.setReadTimeout(120000);
                OutputStream o = x.getOutputStream();
                try (InputStream i = tmp != null ? new FileInputStream(tmp) : cr.openInputStream(u)) {
                    if (i == null) throw new Falla("No se pudo leer");
                    copia(i, o, n, "_sube(" + q(cl) + "," + q(nombre) + ",", nombre, n, 0);
                }
                o.close();
                if (x.getResponseCode() != 200) throw deServidor(x);
                Red.lee(x);
                break;
            } catch (Falla | SecurityException e) { throw e; } catch (IOException e) { if (v > 0 || !Red.busca(this)) throw e; }
            Principal.js("_sube(" + q(cl) + "," + q(nombre) + "," + n + "," + n + ",'ok')");
        } catch (Exception e) {
            Principal.js("_sube(" + q(cl) + "," + q(nombre) + ",0," + Math.max(n, 0) + "," + q(error(e)) + ")");
        } finally { if (tmp != null) tmp.delete(); }
    }

    /** Copia como mucho n bytes y cuenta cómo va. */
    private long copia(InputStream i, OutputStream o, long n, String js, String nombre, long total, long ya) throws IOException {
        byte[] b = new byte[1 << 17];
        long a = ya;
        while (a < n) {
            int k = i.read(b, 0, (int) Math.min(b.length, n - a));
            if (k < 0) break;
            o.write(b, 0, k);
            a += k;
            if (js != null) va(js + a + "," + total + ",'')", nombre, a, total);
        }
        return a;
    }

    private void baja(String id, String nombre) {
        ContentResolver cr = getContentResolver();
        Uri u = null;
        String js = "_baja(" + q(id) + ",";
        long n = 0;
        try {
            int p = nombre.lastIndexOf('.');
            String m = p < 0 ? null : MimeTypeMap.getSingleton().getMimeTypeFromExtension(nombre.substring(p + 1).toLowerCase());
            ContentValues v = new ContentValues();
            v.put(MediaStore.Downloads.DISPLAY_NAME, nombre);
            v.put(MediaStore.Downloads.MIME_TYPE, m == null ? "application/octet-stream" : m);
            v.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Puente");
            v.put(MediaStore.Downloads.IS_PENDING, 1);
            u = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
            if (u == null) throw new Falla("No se pudo guardar en Descargas");
            try (OutputStream o = cr.openOutputStream(u)) {
                long a = 0;
                for (int k = 0; ; k++) try { // si el wifi parpadea, sigue donde iba
                    HttpsURLConnection x = Red.abre(this, "GET", "/p/baja/" + Uri.encode(id));
                    if (a > 0) x.setRequestProperty("Range", "bytes=" + a + "-");
                    int st = x.getResponseCode();
                    if (st != (a > 0 ? 206 : 200)) throw deServidor(x);
                    n = a + x.getContentLengthLong();
                    Contador c = new Contador(o);
                    try (InputStream i = x.getInputStream()) { copia(i, c, n, js, nombre, n, a); } finally { a += c.van; }
                    if (a < n) throw new IOException("incompleto");
                    break;
                } catch (Falla e) { throw e; } catch (IOException e) {
                    if (k >= 4) throw e;
                    Red.busca(this);
                    try { Thread.sleep(1500); } catch (InterruptedException z) { throw e; }
                }
            }
            v.clear();
            v.put(MediaStore.Downloads.IS_PENDING, 0);
            cr.update(u, v, null, null);
            Red.datos(this).edit().putString("uri_" + id, u.toString()).apply();
            Principal.js(js + n + "," + n + ",'ok')");
        } catch (Exception e) {
            if (u != null) cr.delete(u, null, null);
            Principal.js(js + "0," + n + "," + q(error(e)) + ")");
        }
    }

    private static final class Contador extends OutputStream {
        final OutputStream o;
        long van;
        Contador(OutputStream x) { o = x; }
        @Override public void write(int b) throws IOException { o.write(b); van++; }
        @Override public void write(byte[] b, int i, int n) throws IOException { o.write(b, i, n); van += n; }
    }

    @Override public void onDestroy() { hilo.shutdown(); super.onDestroy(); }
}
