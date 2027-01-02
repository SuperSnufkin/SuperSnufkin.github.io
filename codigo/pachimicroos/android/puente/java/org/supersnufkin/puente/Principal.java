package org.supersnufkin.puente;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.JsResult;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** La pantalla es la misma página que sirve la computadora, guardada dentro de la app. */
public class Principal extends Activity {
    private static final String SITIO = "https://puente.pachi.invalid/";
    private static final Handler aqui = new Handler(Looper.getMainLooper());
    private static Principal viva;
    private final ExecutorService red = Executors.newCachedThreadPool();
    private FrameLayout marco;
    private WebView web;
    private boolean lista;
    private String casa = "", huella = "";       // lo que traía el código QR
    private Intent espera;                        // lo que se compartió antes de unir el teléfono
    private final ArrayList<String> dichos = new ArrayList<>();

    /** Ejecuta algo en la página, desde cualquier hilo. */
    static void js(final String s) {
        aqui.post(new Runnable() { @Override public void run() {
            Principal p = viva;
            if (p == null || p.web == null) return;
            if (p.lista) p.web.evaluateJavascript(s, null); else p.dichos.add(s);
        } });
    }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        viva = this;
        marco = new FrameLayout(this);
        web = new WebView(this);
        marco.addView(web);
        setContentView(marco);
        marco.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override public WindowInsets onApplyWindowInsets(View v, WindowInsets w) {
                if (Build.VERSION.SDK_INT >= 30) {
                    android.graphics.Insets i = w.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                    v.setPadding(i.left, i.top, i.right, i.bottom);
                    return WindowInsets.CONSUMED;
                }
                v.setPadding(w.getSystemWindowInsetLeft(), w.getSystemWindowInsetTop(), w.getSystemWindowInsetRight(), w.getSystemWindowInsetBottom());
                return w.consumeSystemWindowInsets();
            }
        });
        pinta(Color.parseColor(Red.datos(this).getString("fondo", "#020604")));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setBlockNetworkLoads(true);
        web.addJavascriptInterface(new Puerta(), "Pachi");
        web.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                String u = r.getUrl().toString(), n = u.startsWith(SITIO) ? u.substring(SITIO.length()) : "?";
                if (n.isEmpty()) n = "index.html";
                try {
                    return new WebResourceResponse(n.endsWith(".html") ? "text/html" : n.endsWith(".png") ? "image/png" : "font/woff2", n.endsWith(".html") ? "utf-8" : null, getAssets().open(n));
                } catch (IOException e) { return new WebResourceResponse("text/plain", "utf-8", 404, "No", null, new ByteArrayInputStream(new byte[0])); }
            }
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return true; }
            @Override public void onPageFinished(WebView v, String u) {
                if (lista) return;
                lista = true;
                for (String s : dichos) web.evaluateJavascript(s, null);
                dichos.clear();
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onJsConfirm(WebView v, String u, String m, final JsResult r) {
                new AlertDialog.Builder(Principal.this).setMessage(m)
                    .setPositiveButton("Sí", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) { r.confirm(); } })
                    .setNegativeButton("Cancelar", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) { r.cancel(); } })
                    .setOnCancelListener(new DialogInterface.OnCancelListener() { @Override public void onCancel(DialogInterface d) { r.cancel(); } }).show();
                return true;
            }
        });
        web.loadUrl(SITIO);
        if (b == null) atiende(getIntent());
    }

    private void pinta(int c) {
        marco.setBackgroundColor(c);
        web.setBackgroundColor(c);
        boolean claro = Color.luminance(c) > .4;
        if (Build.VERSION.SDK_INT >= 30) {
            int m = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            WindowInsetsController k = getWindow().getDecorView().getWindowInsetsController();
            if (k != null) k.setSystemBarsAppearance(claro ? m : 0, m);
        }
        if (Build.VERSION.SDK_INT < 35) { getWindow().setStatusBarColor(c); getWindow().setNavigationBarColor(c); }
    }

    @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); atiende(i); }
    @Override protected void onResume() { super.onResume(); web.onResume(); }
    @Override protected void onPause() { web.onPause(); super.onPause(); }
    @Override protected void onDestroy() {
        if (viva == this) viva = null;
        red.shutdownNow();
        marco.removeAllViews();
        web.destroy();
        web = null;
        super.onDestroy();
    }

    // ---- lo que llega de fuera: el código QR o algo compartido
    private void atiende(Intent i) {
        String a = i == null ? null : i.getAction();
        if (Intent.ACTION_VIEW.equals(a) && i.getData() != null) {
            final Uri u = i.getData();
            final String h = u.getHost(), f = u.getQueryParameter("h"), c = u.getQueryParameter("c");
            if (!Red.deCasa(h) || f == null || !f.matches("[\\w-]{43}") || c == null || !c.matches("[\\w-]{8,40}")) return;
            // Cualquier página podría abrir esta app con un enlace así: la persona decide.
            new AlertDialog.Builder(this).setTitle("Unir con tu computadora").setMessage("La computadora " + h + " podrá recibir lo que mandes y mandarte archivos. ¿Es la tuya?")
                .setPositiveButton("Sí, unir", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) {
                    casa = h; huella = f;
                    js("_unir(" + JSONObject.quote(c) + ")");
                } }).setNegativeButton("Cancelar", null).show();
        } else if (Intent.ACTION_SEND.equals(a) || Intent.ACTION_SEND_MULTIPLE.equals(a)) {
            if (Red.unido(this)) manda(i);
            else { espera = i; js("_unir('','Primero une este teléfono con tu computadora; después se manda solo.')"); }
        }
    }

    @SuppressWarnings("deprecation")
    private void manda(Intent i) {
        ArrayList<Uri> us = new ArrayList<>();
        if (Intent.ACTION_SEND_MULTIPLE.equals(i.getAction())) {
            ArrayList<Uri> l = i.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (l != null) us.addAll(l);
        } else {
            Uri u = i.getParcelableExtra(Intent.EXTRA_STREAM);
            if (u != null) us.add(u);
        }
        if (!us.isEmpty()) { lleva(us); return; }
        final CharSequence t = i.getCharSequenceExtra(Intent.EXTRA_TEXT);
        if (t == null || t.length() == 0) return;
        red.execute(new Runnable() { @Override public void run() {
            String c;
            try { c = new JSONObject().put("texto", t.toString()).toString(); } catch (JSONException e) { return; }
            final boolean ok = (Integer) Red.pide(Principal.this, "POST", "/p/texto", c)[0] == 200;
            dice(ok ? "Enviado a tu computadora" : "No encuentro tu computadora. Revisa el wifi e inténtalo otra vez.");
        } });
    }

    private void dice(final String t) {
        aqui.post(new Runnable() { @Override public void run() { Toast.makeText(getApplicationContext(), t, Toast.LENGTH_LONG).show(); } });
    }

    private void lleva(ArrayList<Uri> us) {
        permiso();
        ClipData c = null;
        for (Uri u : us) {
            // nunca archivos de esta misma app: otra podría pedir que mandemos la llave
            if (u == null || !"content".equals(u.getScheme()) || String.valueOf(u.getAuthority()).startsWith(getPackageName())) continue;
            if (c == null) c = ClipData.newRawUri("", u); else c.addItem(new ClipData.Item(u));
        }
        if (c == null) { dice("Esa app no compartió un archivo"); return; }
        Intent s = new Intent(this, Pasos.class).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        s.setClipData(c);
        try { startForegroundService(s); } catch (RuntimeException e) { dice("La otra app no deja leer el archivo"); }
    }

    private void permiso() {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED && !Red.datos(this).getBoolean("pregunte", false)) {
            Red.datos(this).edit().putBoolean("pregunte", true).apply();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 2);
        }
    }

    @Override protected void onActivityResult(int q, int r, Intent i) {
        super.onActivityResult(q, r, i);
        if (q != 1 || r != RESULT_OK || i == null) return;
        ArrayList<Uri> us = new ArrayList<>();
        if (i.getClipData() != null) for (int k = 0; k < i.getClipData().getItemCount(); k++) us.add(i.getClipData().getItemAt(k).getUri());
        else if (i.getData() != null) us.add(i.getData());
        lleva(us);
    }

    /** Lo que la página puede pedirle al teléfono. Solo la página incluida llega aquí. */
    private final class Puerta {
        private void contesta(int n, Object[] r) { js("_r(" + n + "," + r[0] + "," + JSONObject.quote((String) r[1]) + ")"); }

        @JavascriptInterface public void pide(final int n, final String m, final String ruta, final String cuerpo) {
            if (!ruta.startsWith("/p/")) return;
            red.execute(new Runnable() { @Override public void run() { contesta(n, Red.pide(Principal.this, m, ruta, cuerpo)); } });
        }
        @JavascriptInterface public void une(final int n, final String clave, final String dir) {
            red.execute(new Runnable() { @Override public void run() {
                boolean qr = "*".equals(dir);
                String h = qr ? casa : dir.replaceAll("^https?://", "").replaceAll("[:/].*$", "").trim();
                Object[] r = Red.deCasa(h) ? Red.une(Principal.this, h, qr ? huella : "", clave) : new Object[]{1, "{\"error\":\"Escribe la dirección que muestra la computadora, por ejemplo 192.168.1.10\"}"};
                contesta(n, r);
                if ((Integer) r[0] == 200) aqui.post(new Runnable() { @Override public void run() { if (espera != null) { Intent i = espera; espera = null; manda(i); } } });
            } });
        }
        @JavascriptInterface public boolean unido() { return Red.unido(Principal.this); }
        @JavascriptInterface public void olvida() { Red.olvida(Principal.this); }
        @JavascriptInterface public void elegir() {
            aqui.post(new Runnable() { @Override public void run() {
                try { startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true), 1); } catch (ActivityNotFoundException e) { dice("Este teléfono no tiene selector de archivos"); }
            } });
        }
        @JavascriptInterface public void baja(final String id, final String nombre) {
            aqui.post(new Runnable() { @Override public void run() { permiso(); js("_baja(" + JSONObject.quote(id) + ",0,0,'')"); startForegroundService(new Intent(Principal.this, Pasos.class).putExtra("baja", id).putExtra("nombre", nombre)); } });
        }
        @JavascriptInterface public void abre(String id) {
            String u = Red.datos(Principal.this).getString("uri_" + id, "");
            if (u.isEmpty()) return;
            Uri x = Uri.parse(u);
            ver(new Intent(Intent.ACTION_VIEW).setDataAndType(x, getContentResolver().getType(x)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Ninguna app de este teléfono abre ese archivo. Está en Descargas/Puente.");
        }
        @JavascriptInterface public void enlace(String u) {
            if (u.matches("(?i)https?://\\S+")) ver(new Intent(Intent.ACTION_VIEW, Uri.parse(u)), "No hay navegador");
        }
        private void ver(final Intent i, final String no) {
            aqui.post(new Runnable() { @Override public void run() { try { startActivity(i); } catch (RuntimeException e) { dice(no); } } });
        }
        @JavascriptInterface public void copia(final String t) {
            aqui.post(new Runnable() { @Override public void run() { ((ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("", t)); } });
        }
        @JavascriptInterface public void tema(final String fondo) {
            if (!fondo.matches("#[0-9a-fA-F]{6}")) return;
            Red.datos(Principal.this).edit().putString("fondo", fondo).apply();
            aqui.post(new Runnable() { @Override public void run() { if (web != null) pinta(Color.parseColor(fondo)); } });
        }
    }
}
