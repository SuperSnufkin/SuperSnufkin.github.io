package org.supersnufkin.puente;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import android.util.Base64;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.Collections;

import javax.net.ssl.HostnameVerifier;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;

/** El canal cifrado con la computadora. Solo confía en el certificado que venía en el código QR. */
final class Red {
    static final int PUERTO = 5077, SEGURO = 5078;
    static final HostnameVerifier CUALQUIERA = new HostnameVerifier() {
        // La computadora se reconoce por su certificado, no por su dirección, que cambia.
        @Override public boolean verify(String h, SSLSession s) { return true; }
    };
    private static SSLSocketFactory fabrica;
    private static String paraHuella;
    private static long ultimaBusqueda;

    private Red() { }

    static SharedPreferences datos(Context c) { return c.getSharedPreferences("puente", Context.MODE_PRIVATE); }
    static boolean unido(Context c) { return datos(c).getString("llave", "").length() > 0; }
    static void olvida(Context c) { datos(c).edit().clear().apply(); }

    /** Lo que vio el último saludo cuando todavía no había huella (código escrito a mano). */
    static final class Vigila implements X509TrustManager {
        final String espero;
        volatile String visto = "";
        Vigila(String h) { espero = h; }
        @Override public void checkClientTrusted(X509Certificate[] c, String t) throws CertificateException { throw new CertificateException(); }
        @Override public void checkServerTrusted(X509Certificate[] c, String t) throws CertificateException {
            try {
                visto = Base64.encodeToString(MessageDigest.getInstance("SHA-256").digest(c[0].getEncoded()), Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP);
            } catch (java.security.NoSuchAlgorithmException e) { throw new CertificateException(e); }
            if (espero.length() > 0 && !MessageDigest.isEqual(espero.getBytes(StandardCharsets.US_ASCII), visto.getBytes(StandardCharsets.US_ASCII)))
                throw new CertificateException("No es tu computadora");
        }
        @Override public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; }
    }

    private static SSLSocketFactory con(Vigila v) throws IOException {
        try {
            SSLContext s = SSLContext.getInstance("TLS");
            s.init(null, new TrustManager[]{v}, null);
            return s.getSocketFactory();
        } catch (java.security.GeneralSecurityException e) { throw new IOException(e); }
    }

    static synchronized SSLSocketFactory fabrica(String huella) throws IOException {
        if (huella.isEmpty()) throw new IOException("sin huella");
        if (fabrica == null || !huella.equals(paraHuella)) { fabrica = con(new Vigila(huella)); paraHuella = huella; }
        return fabrica;
    }

    static HttpsURLConnection abre(Context c, String metodo, String ruta) throws IOException {
        SharedPreferences p = datos(c);
        HttpsURLConnection x = (HttpsURLConnection) new URL("https", p.getString("casa", ""), SEGURO, ruta).openConnection();
        x.setSSLSocketFactory(fabrica(p.getString("huella", "")));
        x.setHostnameVerifier(CUALQUIERA);
        x.setRequestMethod(metodo);
        x.setRequestProperty("Authorization", "Bearer " + p.getString("llave", ""));
        x.setRequestProperty("X-Pachi", "1");
        x.setConnectTimeout(5000);
        x.setReadTimeout(40000);
        x.setUseCaches(false);
        x.setInstanceFollowRedirects(false);
        return x;
    }

    static String lee(HttpsURLConnection x) throws IOException {
        InputStream i = x.getResponseCode() < 400 ? x.getInputStream() : x.getErrorStream();
        if (i == null) return "";
        try {
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] b = new byte[16384];
            for (int n; (n = i.read(b)) > 0; ) o.write(b, 0, n);
            return o.toString("UTF-8");
        } finally { i.close(); }
    }

    /** {estado, texto}. Si la dirección cambió, busca la computadora en el wifi y prueba otra vez. */
    static Object[] pide(Context c, String m, String ruta, String cuerpo) {
        for (int v = 0; ; v++) {
            try {
                HttpsURLConnection x = abre(c, m, ruta);
                if (!cuerpo.isEmpty()) {
                    byte[] b = cuerpo.getBytes(StandardCharsets.UTF_8);
                    x.setDoOutput(true);
                    x.setFixedLengthStreamingMode(b.length);
                    x.getOutputStream().write(b);
                }
                return new Object[]{x.getResponseCode(), lee(x)};
            } catch (IOException e) {
                if (v > 0 || e instanceof SocketTimeoutException && "GET".equals(m) && !(String.valueOf(e.getMessage()).contains("connect")) || !busca(c)) return new Object[]{0, ""};
            }
        }
    }

    static Object[] une(Context c, String casa, String huella, String clave) {
        try {
            Vigila v = new Vigila(huella);
            HttpsURLConnection x = (HttpsURLConnection) new URL("https", casa, SEGURO, "/p/unir").openConnection();
            x.setSSLSocketFactory(con(v));
            x.setHostnameVerifier(CUALQUIERA);
            x.setRequestMethod("POST");
            x.setRequestProperty("X-Pachi", "1");
            x.setConnectTimeout(6000);
            x.setReadTimeout(15000);
            String marca = Build.MANUFACTURER, mod = Build.MODEL;
            if (!mod.toLowerCase().startsWith(marca.toLowerCase())) mod = marca.substring(0, 1).toUpperCase() + marca.substring(1) + " " + mod;
            byte[] b = new JSONObject().put("clave", clave).put("nombre", mod).toString().getBytes(StandardCharsets.UTF_8);
            x.setDoOutput(true);
            x.setFixedLengthStreamingMode(b.length);
            x.getOutputStream().write(b);
            int st = x.getResponseCode();
            String t = lee(x);
            x.disconnect();
            if (st == 200) datos(c).edit().putString("casa", casa).putString("huella", v.visto).putString("llave", new JSONObject(t).getString("llave")).commit();
            return new Object[]{st, t};
        } catch (Exception e) { return new Object[]{0, ""}; }
    }

    /** Pregunta por el wifi quién es la computadora unida. La respuesta solo dice dónde probar: el certificado decide. */
    static synchronized boolean busca(Context c) {
        SharedPreferences p = datos(c);
        String h = p.getString("huella", "");
        if (h.length() < 16 || System.currentTimeMillis() - ultimaBusqueda < 4000) return false;
        ultimaBusqueda = System.currentTimeMillis();
        String yo = h.substring(0, 16);
        try (DatagramSocket s = new DatagramSocket()) {
            s.setBroadcast(true);
            s.setSoTimeout(700);
            byte[] m = ("pachi?" + yo).getBytes(StandardCharsets.US_ASCII);
            for (int v = 0; v < 2; v++) {
                for (NetworkInterface n : Collections.list(NetworkInterface.getNetworkInterfaces()))
                    if (n.isUp() && !n.isLoopback()) for (InterfaceAddress a : n.getInterfaceAddresses())
                        if (a.getBroadcast() != null) try { s.send(new DatagramPacket(m, m.length, a.getBroadcast(), PUERTO)); } catch (IOException e) { /* esa red no deja */ }
                try {
                    DatagramPacket r = new DatagramPacket(new byte[64], 64);
                    s.receive(r);
                    InetAddress d = r.getAddress();
                    if (new String(r.getData(), 0, r.getLength(), StandardCharsets.US_ASCII).equals("pachi!" + yo)) {
                        p.edit().putString("casa", d.getHostAddress()).commit();
                        return true;
                    }
                } catch (SocketTimeoutException e) { /* otra vez */ }
            }
        } catch (IOException e) { /* sin wifi */ }
        return false;
    }

    /** Solo direcciones de una red de casa. */
    static boolean deCasa(String h) {
        if (h == null || !h.matches("\\d{1,3}(\\.\\d{1,3}){3}")) return false;
        String[] s = h.split("\\.");
        int a = Integer.parseInt(s[0]), b = Integer.parseInt(s[1]);
        return a == 10 || a == 192 && b == 168 || a == 172 && b >= 16 && b < 32 || a == 169 && b == 254 || a == 100 && b >= 64 && b < 128;
    }
}
