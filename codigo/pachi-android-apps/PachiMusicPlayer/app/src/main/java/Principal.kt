package org.supersnufkin.pachimusicplayer

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.database.ContentObserver
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.provider.Settings
import android.webkit.JavascriptInterface
import android.webkit.WebResourceResponse
import org.json.JSONArray
import org.json.JSONObject
import org.supersnufkin.pachi.comun.Base
import java.io.ByteArrayInputStream
import java.util.concurrent.FutureTask

class Principal : Base() {
    private val app get() = application as App
    private val m get() = app.motor
    private val h = Handler(Looper.getMainLooper())
    private val releer = Runnable { leer(false) }
    private val ojo = object : ContentObserver(h) { override fun onChange(s: Boolean) { h.removeCallbacks(releer); h.postDelayed(releer, 2500) } } // llegó música nueva
    private var letraDe = -1L

    override fun puente() = Mio()
    override fun onCreate(b: Bundle?) { super.onCreate(b); letraDe = b?.getLong("letraDe", -1) ?: -1; contentResolver.registerContentObserver(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, true, ojo) }
    override fun onSaveInstanceState(b: Bundle) { super.onSaveInstanceState(b); b.putLong("letraDe", letraDe) }
    override fun onStart() { super.onStart(); if (lista) leer(false) }
    override fun onStop() { m.guardar(); super.onStop() }
    override fun onDestroy() { contentResolver.unregisterContentObserver(ojo); h.removeCallbacksAndMessages(null); super.onDestroy() }
    override fun alCargar() { leer(true); hilo.execute { app.letras.buscar() } }

    private fun leer(siempre: Boolean) { if (!isDestroyed) hilo.execute { val r = Biblioteca.leer(this); if (r == true) Biblioteca.olvidarPortadas(); if (siempre || r == true) avisar("biblioteca", if (Biblioteca.permiso(this)) (if (r == null) "falla" else "si") else "no") } }

    override fun servir(u: Uri): WebResourceResponse? {
        val x = try { Biblioteca.portada(this, u.getQueryParameter("al")!!.toLong(), u.getQueryParameter("id")!!.toLong(), u.getQueryParameter("w")!!.toInt().coerceIn(64, 1200)) } catch (e: Throwable) { null } ?: ByteArray(0)
        return WebResourceResponse("image/webp", null, if (x.isEmpty()) 404 else 200, if (x.isEmpty()) "No" else "OK", mapOf("Cache-Control" to "max-age=600"), ByteArrayInputStream(x))
    }
    override fun onRequestPermissionsResult(q: Int, p: Array<out String>, r: IntArray) {
        super.onRequestPermissionsResult(q, p, r)
        if (q == 1) { if (Biblioteca.permiso(this)) leer(true) else avisar("biblioteca", if (shouldShowRequestPermissionRationale(Biblioteca.PERMISO)) "no" else "nunca") }
    }
    @Suppress("DEPRECATION")
    private fun lanzar(i: Intent, q: Int) { try { startActivityForResult(i, q) } catch (e: Exception) { avisar("mensaje", "No hay una app para elegir archivos") } }
    @Deprecated("Deprecated in Java")
    override fun onActivityResult(q: Int, r: Int, d: Intent?) {
        super.onActivityResult(q, r, d); val u = d?.data; if (r != RESULT_OK || u == null) return
        if (q == 90) { val id = letraDe; hilo.execute { if (Biblioteca.todas.isEmpty()) Biblioteca.leer(this); val si = app.letras.elegir(id, u); if (!si) avisar("mensaje", "Ese archivo no tiene una letra que se pueda leer"); avisar("letra", id.toString()) } }
        if (q == 91) hilo.execute { try { app.letras.ponerCarpeta(u); val n = app.letras.buscar(); avisar("mensaje", if (n == 0) "No hay archivos .lrc en esa carpeta" else if (n == 1) "Se encontró 1 letra" else "Se encontraron $n letras") } catch (e: Exception) { avisar("mensaje", "No se pudo usar esa carpeta") }; avisar("carpeta", null) }
    }
    /** Pregunta algo al hilo principal, donde vive el motor, y espera la respuesta. */
    private fun <T> pedir(x: () -> T): T { val f = FutureTask(x); h.post(f); return f.get() }
    private fun pistas(s: String): List<Pista> { val a = JSONArray(s); return (0 until a.length()).mapNotNull { Biblioteca.de(a.getLong(it)) }.map { Pista(it.id, it.t, it.a, it.al, it.ai, it.d, m.cola.nuevoU()) } }

    inner class Mio : Puente() {
        // ---------- biblioteca ----------
        @JavascriptInterface fun biblioteca() = Biblioteca.json()
        @JavascriptInterface fun pedirPermiso() = runOnUiThread { requestPermissions(if (Build.VERSION.SDK_INT >= 33) arrayOf(Biblioteca.PERMISO, Manifest.permission.POST_NOTIFICATIONS) else arrayOf(Biblioteca.PERMISO), 1) }
        @JavascriptInterface fun escanear() = hilo.execute { val r = Biblioteca.leer(this@Principal); Biblioteca.olvidarPortadas(); avisar("biblioteca", if (r == null) "falla" else "si"); avisar("mensaje", if (r == null) "Android no respondió. Intenta de nuevo." else if (r) "Biblioteca actualizada" else "Ya estaba al día") }
        @JavascriptInterface fun ajustesApp() = runOnUiThread { startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null))) }

        // ---------- reproducir ----------
        @JavascriptInterface fun estado(): String = pedir { m.estado().toString() }
        @JavascriptInterface fun cola(): String = pedir { m.cola.json().getJSONArray("l").toString() }
        @JavascriptInterface fun poner(ids: String, desde: Int, azar: Boolean) = runOnUiThread {
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED && !getPreferences(MODE_PRIVATE).getBoolean("avisos", false)) { getPreferences(MODE_PRIVATE).edit().putBoolean("avisos", true).apply(); requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2) }
            m.poner(pistas(ids), desde, azar)
        }
        @JavascriptInterface fun despues(ids: String) = runOnUiThread { val v = m.cola.actual == null; m.cola.despues(pistas(ids)); if (v) m.tocar() else m.colaCambio() }
        @JavascriptInterface fun alFinal(ids: String) = runOnUiThread { val v = m.cola.actual == null; m.cola.alFinal(pistas(ids)); if (v) m.tocar() else m.colaCambio() }
        @JavascriptInterface fun mover(de: Int, a: Int) = runOnUiThread { m.cola.mover(de, a); m.colaCambio() }
        @JavascriptInterface fun quitar(u: String) = runOnUiThread { m.colaCambio(m.cola.quitar(u.toLong())) }
        @JavascriptInterface fun limpiarCola() = runOnUiThread { m.cola.limpiar(); m.colaCambio() }
        @JavascriptInterface fun irA(u: String) = runOnUiThread { m.irA(u.toLong()) }
        @JavascriptInterface fun alternar() = runOnUiThread { m.alternar() }
        @JavascriptInterface fun siguiente() = runOnUiThread { m.siguiente() }
        @JavascriptInterface fun anterior() = runOnUiThread { m.anterior() }
        @JavascriptInterface fun buscar(ms: Int) = runOnUiThread { m.buscar(ms) }
        @JavascriptInterface fun aleatorio() = runOnUiThread { m.aleatorio() }
        @JavascriptInterface fun repetir() = runOnUiThread { m.repetir() }
        @JavascriptInterface fun dormir(min: Int) = runOnUiThread { m.ponerDormir(min) }
        @JavascriptInterface fun ecualizador(): String = pedir { m.ecualizador().toString() }
        @JavascriptInterface fun ponerEcualizador(on: Boolean, db: String) = runOnUiThread { val a = JSONArray(db); m.ponerEq(on, (0 until a.length()).map { a.getDouble(it).toFloat() }) }

        // ---------- letras ----------
        @JavascriptInterface fun pedirLetra(id: String) = hilo.execute {
            val t = try { app.letras.de(id.toLong()) } catch (e: Exception) { null }
            avisar("letraLista", JSONObject().put("id", id.toLong()).put("mia", app.letras.tiene(id.toLong())).put("l", JSONArray((if (t == null) emptyList() else Letra.leer(t)).map { JSONArray().put(it.ms).put(it.x) })))
        }
        @JavascriptInterface fun elegirLetra(id: String) = runOnUiThread { letraDe = id.toLong(); lanzar(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 90) }
        @JavascriptInterface fun quitarLetra(id: String) = hilo.execute { app.letras.quitar(id.toLong()); avisar("letra", id) }
        @JavascriptInterface fun carpetaLetras(): String = app.letras.carpeta ?: ""
        @JavascriptInterface fun elegirCarpeta() = runOnUiThread { lanzar(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), 91) }
        @JavascriptInterface fun quitarCarpeta() = hilo.execute { app.letras.ponerCarpeta(null); avisar("carpeta", null) }
    }
}
