package org.supersnufkin.pachinotas

import android.Manifest
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.provider.Settings
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputConnection
import android.view.inputmethod.InputMethodManager
import android.webkit.JavascriptInterface
import android.webkit.WebResourceResponse
import android.webkit.WebView
import org.json.JSONArray
import org.json.JSONObject
import org.supersnufkin.pachi.comun.Base
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.nio.ByteBuffer

class Principal : Base() {
    private val b get() = (application as App).boveda
    private val abiertas by lazy { Caja(File(filesDir, "notas"), null) }
    private val candado by lazy { Caja(b.dir, b) }
    private fun caja(c: Boolean) = if (c) candado else abiertas
    private val huella by lazy { Huella(this) }
    private val voz by lazy { Grabadora(this) }
    private val oir by lazy { Reproductor(this) { avisar("mensaje", "No se pudo reproducir") } }
    private val h = Handler(Looper.getMainLooper())
    @Volatile private var secreto = false
    private var notaVoz: Pair<String, Boolean>? = null // a qué nota va lo que se está grabando
    private var destino = ""                            // a qué nota va la imagen que se está eligiendo
    private var destinoC = false
    private var guardarAdj = ""
    /** Android va a mostrar un permiso o un selector: se espera antes de cerrar el candado. */
    private var esperando = false
    private var visible = false
    private val porCerrar = Runnable { if (!visible) salir() }

    override fun puente() = Mio()

    // Pide al teclado que no aprenda de lo que se escribe con candado.
    override fun crearWeb(): WebView = object : WebView(this) {
        override fun onCreateInputConnection(o: EditorInfo): InputConnection? {
            val c = super.onCreateInputConnection(o)
            if (secreto) o.imeOptions = o.imeOptions or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
            return c
        }
    }

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        destino = s?.getString("destino") ?: ""; destinoC = s?.getBoolean("destinoC") ?: false; guardarAdj = s?.getString("guardarAdj") ?: ""
        voz.temporal.delete()
        if (s == null) recibir(intent)
    }
    override fun onSaveInstanceState(s: Bundle) { super.onSaveInstanceState(s); s.putString("destino", destino); s.putBoolean("destinoC", destinoC); s.putString("guardarAdj", guardarAdj) }
    override fun onNewIntent(i: Intent) { super.onNewIntent(i); recibir(i) }

    /** Lo que otra app comparte: texto, enlaces, imágenes o audio. Siempre llega a una nota nueva sin candado. */
    private fun recibir(i: Intent?) {
        if (i == null || i.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY != 0) return
        if (i.action != Intent.ACTION_SEND && i.action != Intent.ACTION_SEND_MULTIPLE) return
        val u = ArrayList<Uri>()
        @Suppress("DEPRECATION")
        try { if (i.action == Intent.ACTION_SEND) i.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)?.let { u.add(it) } else i.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM)?.let { u.addAll(it) } } catch (e: Exception) {}
        val j = JSONObject().put("q", "compartido").put("t", (i.getStringExtra(Intent.EXTRA_SUBJECT) ?: "").take(200)).put("x", (i.getCharSequenceExtra(Intent.EXTRA_TEXT) ?: "").toString().take(200_000))
        hilo.execute { j.put("a", copiar(u, abiertas)); App.pedido = j.toString(); avisar("pedido", null) }
    }

    override fun onStart() { super.onStart(); visible = true; esperando = false; h.removeCallbacks(porCerrar) }
    override fun onResume() { super.onResume(); esperando = false }
    override fun onStop() {
        super.onStop(); visible = false
        if (isChangingConfigurations) return
        if (esperando) h.postDelayed(porCerrar, 120_000) else salir()
    }
    /** Al dejar de verse: guarda lo que falte, termina la grabación y cierra el candado. */
    private fun salir() {
        oir.soltar()
        terminarVoz(true) {
            var hecho = false; val fin = Runnable { if (!hecho) { hecho = true; cerrar() } }
            if (lista && !isDestroyed) web.evaluateJavascript("window.guardarYa&&guardarYa()") { fin.run() }
            h.postDelayed(fin, 2500) // si la interfaz no responde, se cierra igual
        }
    }
    private fun cerrar() { if (b.abierta) { b.cerrar(); avisar("cerrado", null) } }
    override fun onDestroy() { if (isFinishing || !isChangingConfigurations) b.cerrar(); oir.soltar(); if (voz.activa) voz.terminar(); h.removeCallbacksAndMessages(null); super.onDestroy() }

    // ---------- imágenes y archivos ----------
    override fun servir(u: Uri): WebResourceResponse? {
        val c = u.getQueryParameter("c") == "1"
        val x = try { imagen(caja(c).bytesDe(u.getQueryParameter("id") ?: ""), (u.getQueryParameter("w") ?: "").toIntOrNull()?.coerceIn(100, 2600) ?: 800) } catch (e: Throwable) { ByteArray(0) }
        return WebResourceResponse("image/webp", null, if (x.isEmpty()) 404 else 200, if (x.isEmpty()) "No" else "OK", mapOf("Cache-Control" to "no-store"), ByteArrayInputStream(x))
    }
    private fun imagen(d: ByteArray, w: Int): ByteArray {
        val m = ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(d))) { q, i, _ ->
            q.allocator = ImageDecoder.ALLOCATOR_SOFTWARE; val e = maxOf(i.size.width, i.size.height).toDouble() / w
            if (e > 1) q.setTargetSize(maxOf(1, (i.size.width / e).toInt()), maxOf(1, (i.size.height / e).toInt()))
        }
        @Suppress("DEPRECATION") return ByteArrayOutputStream().also { m.compress(Bitmap.CompressFormat.WEBP, 86, it); m.recycle() }.toByteArray()
    }
    private fun nombre(u: Uri): String = try { contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null } } catch (e: Exception) { null } ?: ""

    /** Copia a la nota lo que se eligió. Devuelve las fichas de lo que sí se pudo guardar. */
    private fun copiar(l: List<Uri>, k: Caja): JSONArray {
        val r = JSONArray(); var mal: String? = null
        for (u in l.take(30)) try {
            if (u.scheme != "content" || u.authority?.startsWith(packageName) == true) throw IOException("No se pudo abrir ese archivo")
            val tipo = contentResolver.getType(u) ?: ""; val s = ByteArrayOutputStream()
            contentResolver.openInputStream(u)!!.use { e -> val x = ByteArray(65536); while (true) { val n = e.read(x); if (n < 0) break; s.write(x, 0, n); if (s.size() > 80_000_000) throw IOException("Ese archivo pesa más de 80 MB") } }
            val d = s.toByteArray(); val j = JSONObject().put("n", nombre(u)).put("b", d.size)
            if (tipo.startsWith("audio/")) {
                val m = MediaMetadataRetriever(); val ms = try { m.setDataSource(this, u); m.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() } finally { m.release() }
                j.put("t", "voz").put("d", ms ?: throw IOException("Ese audio no se puede leer")).put("m", tipo)
            } else {
                var w = 0; var a = 0
                try { ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(d))) { q, i, _ -> w = i.size.width; a = i.size.height; q.allocator = ImageDecoder.ALLOCATOR_SOFTWARE; q.setTargetSize(maxOf(1, 64 * w / maxOf(w, a)), maxOf(1, 64 * a / maxOf(w, a))) }.recycle() } catch (e: Exception) { throw IOException("Ese archivo no es una imagen que se pueda mostrar") }
                j.put("t", "img").put("w", w).put("h", a).put("m", if (tipo.startsWith("image/")) tipo else "image/*")
            }
            r.put(j.put("id", k.adjuntar(d.inputStream(), d.size.toLong())))
        } catch (e: Throwable) { mal = motivo(e, "No se pudo agregar el archivo") }
        if (l.size > 30) mal = "Se agregaron las primeras 30"
        mal?.let { avisar("mensaje", it) }
        return r
    }
    private fun motivo(e: Throwable, otro: String) = when { e is Boveda.Mala -> "El candado se cerró. Ábrelo e intenta de nuevo."; e is OutOfMemoryError -> "El archivo es demasiado grande"; e is IOException && e.message?.contains("/") == false -> e.message!!; else -> otro }

    @Suppress("DEPRECATION")
    private fun lanzar(i: Intent, q: Int, otro: Intent? = null) {
        esperando = true
        try { startActivityForResult(i, q) } catch (e: Exception) { try { startActivityForResult(otro ?: throw e, q) } catch (x: Exception) { esperando = false; avisar("mensaje", "No hay una app para hacer eso") } }
    }
    private fun crearDoc(n: String, tipo: String) = Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(tipo).putExtra(Intent.EXTRA_TITLE, n)

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(q: Int, r: Int, d: Intent?) {
        super.onActivityResult(q, r, d); if (q < 90 || r != RESULT_OK || d == null) return
        val u = d.data
        if (q == 90) {
            val l = ArrayList<Uri>(); d.clipData?.let { for (i in 0 until it.itemCount) it.getItemAt(i).uri?.let(l::add) }; if (l.isEmpty() && u != null) l.add(u)
            val n = destino; val c = destinoC; hilo.execute { val a = copiar(l, caja(c)); if (a.length() > 0) agregar(n, c, a) }
        }
        if (u == null) return
        if (q == 91) { val id = guardarAdj; val c = destinoC; hilo.execute { avisar("mensaje", try { contentResolver.openOutputStream(u, "wt")!!.use { caja(c).pasar(id, it) }; "Copia guardada" } catch (e: Exception) { motivo(e, "No se pudo guardar la copia") }) } }
        if (q == 92) hilo.execute { avisar("mensaje", try { contentResolver.openOutputStream(u, "wt")!!.use { Respaldo(abiertas.dir, b.dir).hacer(it) }; "Respaldo guardado" } catch (e: Exception) { try { android.provider.DocumentsContract.deleteDocument(contentResolver, u) } catch (x: Exception) {}; motivo(e, "No se pudo hacer el respaldo") }) }
        if (q == 93) hilo.execute {
            val m = try {
                val x = contentResolver.openInputStream(u)!!.use { Respaldo(abiertas.dir, b.dir).restaurar(it, File(filesDir, "restaurando")) }; val n = x.nuevas + x.conCandado
                (if (n == 0) "No había nada nuevo que agregar" else if (n == 1) "Se agregó 1 nota" else "Se agregaron $n notas") + if (x.otroCandado) ". Lo del candado no: ese respaldo es de otro candado." else ""
            } catch (e: Exception) { motivo(e, "Ese archivo no es un respaldo de PachiNotas") }
            avisar("cambio", null); avisar("mensaje", m)
        }
    }
    /** La interfaz los agrega a la nota y la guarda, aunque ya no esté abierta. */
    private fun agregar(nota: String, c: Boolean, a: JSONArray, n: Int = 0) { // si Android recargó la app mientras se elegía, espera a la interfaz
        if (!lista && n < 40) h.postDelayed({ agregar(nota, c, a, n + 1) }, 250) else avisar("adjuntos", JSONObject().put("nota", nota).put("c", c).put("a", a))
    }

    // ---------- voz ----------
    override fun onRequestPermissionsResult(q: Int, p: Array<out String>, r: IntArray) {
        super.onRequestPermissionsResult(q, p, r); esperando = false
        if (q == 1) { if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) empezarVoz() else { notaVoz = null; avisar("sinMicro", !shouldShowRequestPermissionRationale(Manifest.permission.RECORD_AUDIO)) } }
        if (q == 2 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) { Avisos.poner(this, null); avisar("sinAvisos", null) }
    }
    private fun empezarVoz() {
        oir.soltar()
        try { voz.empezar(); window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) } catch (e: Exception) { notaVoz = null; avisar("mensaje", if (e is IllegalStateException && e.message?.startsWith("Queda") == true) e.message else "No se pudo abrir el micrófono. Quizá otra app lo está usando.") }
        avisar("grabando", voz.activa)
    }
    private fun terminarVoz(guardar: Boolean, luego: () -> Unit) {
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val n = notaVoz; val x = voz.terminar(); notaVoz = null
        if (x == null || n == null || !guardar) { val habia = x != null || n != null; voz.temporal.delete(); if (habia) avisar("grabando", false); if (guardar && n != null && x == null) avisar("mensaje", "La grabación fue muy corta"); luego(); return }
        hilo.execute {
            try {
                val f = voz.temporal; val id = f.inputStream().use { caja(n.second).adjuntar(it, f.length()) }
                agregar(n.first, n.second, JSONArray().put(JSONObject().put("id", id).put("t", "voz").put("n", "").put("d", x.first).put("o", JSONArray(x.second)).put("b", f.length()).put("m", "audio/mp4")))
            } catch (e: Exception) { avisar("mensaje", motivo(e, "No se pudo guardar la grabación")) } finally { voz.temporal.delete() }
            avisar("grabando", false); runOnUiThread { luego() }
        }
    }

    private fun intentar(x: () -> Unit): Boolean {
        val p = getSharedPreferences("intentos", MODE_PRIVATE)
        if (p.getLong("hasta", 0) > System.currentTimeMillis()) return false
        return try { x(); p.edit().clear().commit(); true } catch (e: Boveda.Mala) { val n = p.getInt("n", 0) + 1; p.edit().putInt("n", n).putLong("hasta", if (n >= 5) System.currentTimeMillis() + (30_000L shl minOf(n - 5, 7)) else 0).commit(); false }
    }

    inner class Mio : Puente() {
        // ---------- notas ----------
        @JavascriptInterface fun notas(c: Boolean): String = try { val x = caja(c).todas(System.currentTimeMillis()); JSONObject().put("l", x.lista).put("malas", x.malas).toString() } catch (e: Exception) { "{\"l\":[],\"malas\":0}" }
        @JavascriptInterface fun guardar(j: String, c: Boolean): Boolean = try { val o = JSONObject(j); caja(c).guardar(o); if (c && o.optString("d").isNotEmpty()) Avisos.escribio(this@Principal, o.getString("d")); true } catch (e: Exception) { false }
        @JavascriptInterface fun quitar(id: String, c: Boolean): Boolean = try { caja(c).quitar(id); true } catch (e: Exception) { false }
        @JavascriptInterface fun mover(id: String, aCandado: Boolean) = hilo.execute {
            try { caja(!aCandado).mover(id, caja(aCandado)); avisar("movida", JSONObject().put("id", id).put("c", aCandado)) } catch (e: Throwable) { avisar("mensaje", motivo(e, "No se pudo mover. La nota sigue donde estaba.")) }
        }
        @JavascriptInterface fun pedido(): String? { val p = App.pedido; App.pedido = null; return p }
        @JavascriptInterface fun secreto(s: Boolean) { secreto = s; runOnUiThread { if (s) window.addFlags(WindowManager.LayoutParams.FLAG_SECURE) else window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE) } }
        @JavascriptInterface fun teclado() = runOnUiThread { web.requestFocus(); web.postDelayed({ getSystemService(InputMethodManager::class.java).showSoftInput(web, 0) }, 120) }

        // ---------- adjuntos ----------
        @JavascriptInterface fun elegirImagen(nota: String, c: Boolean) = runOnUiThread {
            destino = nota; destinoC = c; val doc = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
            if (Build.VERSION.SDK_INT >= 33) lanzar(Intent("android.provider.action.PICK_IMAGES").setType("image/*").putExtra("android.provider.extra.PICK_IMAGES_MAX", 20), 90, doc) else lanzar(doc, 90)
        }
        @JavascriptInterface fun guardarCopia(id: String, c: Boolean, n: String, tipo: String) = runOnUiThread { guardarAdj = id; destinoC = c; lanzar(crearDoc(n, tipo), 91) }
        @JavascriptInterface fun grabar(nota: String, c: Boolean) = runOnUiThread {
            if (voz.activa) return@runOnUiThread; notaVoz = nota to c
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) empezarVoz() else { esperando = true; requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1) }
        }
        @JavascriptInterface fun terminarGrabacion(guardar: Boolean) = runOnUiThread { terminarVoz(guardar) {} }
        @JavascriptInterface fun tocar(id: String, c: Boolean, desde: Int, vel: String) = runOnUiThread { if (!voz.activa) oir.tocar(caja(c), id, c, desde, vel.toFloatOrNull() ?: 1f) }
        @JavascriptInterface fun velocidad(v: String) = runOnUiThread { oir.velocidad(v.toFloatOrNull() ?: 1f) }
        @JavascriptInterface fun callar() = runOnUiThread { oir.soltar() }
        @JavascriptInterface fun estadoVoz(): String = JSONObject().put("g", voz.activa).put("ms", voz.ms).put("nivel", voz.nivel()).put("id", oir.id ?: "").put("suena", oir.suena).put("pos", oir.pos).toString()
        @JavascriptInterface fun abrirEnlace(u: String) = runOnUiThread {
            val x = Uri.parse(u); if (x.scheme?.lowercase() == "http" || x.scheme?.lowercase() == "https") try { startActivity(Intent(Intent.ACTION_VIEW, x).addCategory(Intent.CATEGORY_BROWSABLE)) } catch (e: Exception) { avisar("mensaje", "No hay un navegador para abrirlo") }
        }
        @JavascriptInterface fun compartir(t: String, x: String) = runOnUiThread { esperando = true; try { startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_SUBJECT, t).putExtra(Intent.EXTRA_TEXT, x), "Compartir nota")) } catch (e: Exception) { esperando = false; avisar("mensaje", "La nota es demasiado larga para compartirla") } }

        // ---------- candado ----------
        @JavascriptInterface fun estadoCandado(): String { val p = getSharedPreferences("intentos", MODE_PRIVATE); return JSONObject().put("existe", b.existe).put("abierto", b.abierta).put("espera", maxOf(0L, p.getLong("hasta", 0) - System.currentTimeMillis())).put("huella", b.existe && huella.puesta).put("hay", huella.hay()).toString() }
        @JavascriptInterface fun crearCandado(c: String) = hilo.execute { avisar("creado", try { huella.quitar(); b.crear(c) } catch (e: Exception) { null }) }
        @JavascriptInterface fun abrirCandado(c: String) = hilo.execute { avisar("candado", try { intentar { b.abrir(c) } } catch (e: Exception) { avisar("mensaje", "El candado está dañado. Restaura un respaldo si tienes uno."); false }) }
        @JavascriptInterface fun recuperarCandado(r: String, c: String) = hilo.execute { var n: String? = null; val si = try { intentar { n = b.recuperar(r, c) } } catch (e: Exception) { false }; if (si) avisar("creado", n) else avisar("candado", false) }
        @JavascriptInterface fun cambiarClave(a: String, n: String) = hilo.execute { avisar("mensaje", if (try { intentar { b.cambiar(a, n) } } catch (e: Exception) { false }) "Contraseña cambiada" else "La contraseña actual no es correcta") }
        @JavascriptInterface fun cerrarCandado() = runOnUiThread { oir.soltar(); cerrar() }
        @JavascriptInterface fun destruirCandado() = hilo.execute { huella.quitar(); b.destruir(); getSharedPreferences("intentos", MODE_PRIVATE).edit().clear().commit(); avisar("cerrado", null) }
        @JavascriptInterface fun ponerHuella(si: Boolean) = runOnUiThread { val m = b.llave; if (!si) { huella.quitar(); avisar("huella", null) } else if (m != null) huella.poner(this@Principal, m) { e -> avisar("huella", e ?: "Listo, ya puedes abrir con tu huella") } }
        @JavascriptInterface fun abrirConHuella() = runOnUiThread { huella.abrir(this@Principal) { m, e -> hilo.execute { val si = m != null && try { b.abrirCon(m); true } catch (x: Exception) { false }; if (e != null) avisar("mensaje", e); if (si) avisar("candado", true) else avisar("sinHuella", null) } } }

        // ---------- respaldo y avisos ----------
        @JavascriptInterface fun respaldar(n: String) = runOnUiThread { lanzar(crearDoc(n, "application/zip"), 92) }
        @JavascriptInterface fun restaurar() = runOnUiThread { lanzar(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 93) }
        @JavascriptInterface fun recordatorio(): String = Avisos.hora(this@Principal) ?: ""
        @JavascriptInterface fun ponerRecordatorio(x: String) = runOnUiThread {
            Avisos.poner(this@Principal, x.ifEmpty { null })
            if (x.isNotEmpty() && Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) { esperando = true; requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2) }
        }
        @JavascriptInterface fun agregarWidget() = runOnUiThread {
            val m = AppWidgetManager.getInstance(this@Principal)
            if (!m.isRequestPinAppWidgetSupported || !m.requestPinAppWidget(ComponentName(this@Principal, Widget::class.java), null, null)) avisar("mensaje", "Mantén presionada tu pantalla de inicio, toca Widgets y busca PachiNotas")
        }
        @JavascriptInterface fun ajustesApp() = runOnUiThread { startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null))) }
    }
}
