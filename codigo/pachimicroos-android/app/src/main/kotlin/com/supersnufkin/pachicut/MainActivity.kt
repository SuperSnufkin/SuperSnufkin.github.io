package com.supersnufkin.pachicut

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.*
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.graphics.Color
import android.media.MediaRecorder
import android.net.Uri
import android.os.*
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.util.Base64
import android.view.*
import android.webkit.*
import android.widget.FrameLayout
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.File
import java.util.concurrent.Executors

class MainActivity : Activity() {
    lateinit var web: WebView
    private lateinit var vista: SurfaceView
    lateinit var medios: Medios
    lateinit var motor: Motor
    private val fondo = Executors.newSingleThreadExecutor()
    private val copias = Executors.newSingleThreadExecutor()
    private val ui = Handler(Looper.getMainLooper())
    private var pideTipo = ""
    private var grabador: MediaRecorder? = null
    private var grabaEn: File? = null
    private var exp: Exportador? = null
    private var copiando: Exportador? = null
    private var voz: Voz? = null
    private var srt = ""
    private var lista = false

    override fun dispatchKeyEvent(e: android.view.KeyEvent): Boolean = if (org.supersnufkin.pachimicroos.delSistema(e)) false else super.dispatchKeyEvent(e)
    fun ev(j: JSONObject) { ui.post { if (lista && !isDestroyed) web.evaluateJavascript("ev($j)", null) } }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(b: Bundle?) {
        super.onCreate(b); volumeControlStream = android.media.AudioManager.STREAM_MUSIC
        window.statusBarColor = Color.TRANSPARENT; window.navigationBarColor = Color.TRANSPARENT
        if (Build.VERSION.SDK_INT >= 30) window.setDecorFitsSystemWindows(false)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        medios = Medios(applicationContext) { ev(it) }
        motor = Motor(applicationContext, medios); motor.alAcabar = { ev(JSONObject().put("ev", "fin")) }; motor.start()
        val r = FrameLayout(this); r.setBackgroundColor(0xFF101214.toInt())
        vista = SurfaceView(this)
        vista.holder.addCallback(object : SurfaceHolder.Callback {
            override fun surfaceCreated(h: SurfaceHolder) {}
            override fun surfaceChanged(h: SurfaceHolder, f: Int, w: Int, a: Int) { motor.superficie(h.surface, w, a) }
            override fun surfaceDestroyed(h: SurfaceHolder) { motor.superficie(null, 0, 0) }
        })
        r.addView(vista, FrameLayout.LayoutParams(16, 9))
        web = WebView(this); web.setBackgroundColor(Color.TRANSPARENT); web.overScrollMode = View.OVER_SCROLL_NEVER
        web.settings.javaScriptEnabled = true; web.settings.domStorageEnabled = true; web.settings.textZoom = 100; web.settings.allowFileAccess = false
        web.addJavascriptInterface(Puente(), "N")
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(v: WebView, q: WebResourceRequest): WebResourceResponse? = sirve(q.url)
            override fun shouldOverrideUrlLoading(v: WebView, q: WebResourceRequest): Boolean { if (q.url.host == HOST) return false; try { startActivity(Intent(Intent.ACTION_VIEW, q.url)) } catch (x: Exception) { }; return true }
            override fun onPageFinished(v: WebView, u: String) { lista = true; bordes(); recibe(intent) }
            override fun onRenderProcessGone(v: WebView, d: RenderProcessGoneDetail): Boolean { Registro.anota("La interfaz se cerró"); recreate(); return true }
        }
        web.webChromeClient = object : WebChromeClient() { override fun onConsoleMessage(m: ConsoleMessage): Boolean { if (m.messageLevel() == ConsoleMessage.MessageLevel.ERROR) Registro.anota("JS ${m.message()} ${m.lineNumber()}"); return true } }
        r.addView(web, FrameLayout.LayoutParams(-1, -1)); setContentView(r)
        r.setOnApplyWindowInsetsListener { _, i -> insets = i; bordes(); i }
        web.loadUrl("https://$HOST/ui/index.html")
    }
    private var insets: WindowInsets? = null
    private fun bordes() {
        val i = insets ?: return; val d = resources.displayMetrics.density; val a: Int; val b: Int; val l: Int; val e: Int; var k = 0
        if (Build.VERSION.SDK_INT >= 30) { val s = i.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout()); a = s.top; b = s.bottom; l = s.left; e = s.right; k = i.getInsets(WindowInsets.Type.ime()).bottom }
        else { @Suppress("DEPRECATION") run { a = i.systemWindowInsetTop; b = i.systemWindowInsetBottom; l = i.systemWindowInsetLeft; e = i.systemWindowInsetRight } }
        if (lista) web.evaluateJavascript("bordes(${a / d},${b / d},${l / d},${e / d},${k / d})", null)
    }
    private fun sirve(u: Uri): WebResourceResponse? {
        if (u.host != HOST) return null
        val ruta = (u.path ?: "").removePrefix("/")
        try {
            if (ruta == "mini") { val f = medios.mini(u.getQueryParameter("s")!!, u.getQueryParameter("t")!!.toLong(), u.getQueryParameter("i") == "1") ?: return nada(); return WebResourceResponse("image/jpeg", null, f.inputStream()).also { it.responseHeaders = mapOf("Cache-Control" to "max-age=86400") } }
            if (ruta == "tipo") { val n = u.getQueryParameter("n")!!; val f = File(File(cutDir, "tipos"), File(n).name); return WebResourceResponse("font/ttf", null, if (f.exists()) f.inputStream() else assets.open("cut/fonts/" + File(n).name)) }
            if (ruta == "portada") { val f = File(File(cutDir, "proyectos"), File(u.getQueryParameter("id")!!).name + ".jpg"); return if (f.exists()) WebResourceResponse("image/jpeg", null, f.inputStream()) else nada() }
            val t = when (ruta.substringAfterLast('.')) { "html" -> "text/html"; "js" -> "text/javascript"; "wasm" -> "application/wasm"; "css" -> "text/css"; "ttf" -> "font/ttf"; "png" -> "image/png"; else -> "application/octet-stream" }
            return WebResourceResponse(t, "utf-8", assets.open(if (ruta.startsWith("libs/")) ruta else "cut/$ruta"))
        } catch (x: Exception) { return nada() }
    }
    private val cutDir by lazy { File(applicationContext.filesDir, "cut").also { it.mkdirs() } }
    private fun nada() = WebResourceResponse("text/plain", "utf-8", 404, "No", emptyMap(), ByteArrayInputStream(ByteArray(0)))

    override fun onNewIntent(i: Intent) { super.onNewIntent(i); setIntent(i); if (lista) recibe(i) }
    private fun recibe(i: Intent?) { val u = i?.data ?: return; if (i.action != Intent.ACTION_VIEW) return; setIntent(Intent(this, MainActivity::class.java)); fondo.execute { val j = try { medios.datos(u.toString()) } catch (x: Exception) { JSONObject().put("error", "No se pudo abrir") }; if (!j.has("error") && j.optString("kind") != "image") medios.pide(u.toString()); ui.post { if (!isDestroyed) web.evaluateJavascript("llega(${JSONArray().put(j)})", null) } } }

    override fun onPause() { super.onPause(); motor.descansa(); if (grabador != null) paraGrabar(); web.evaluateJavascript("window.alPausar&&alPausar()", null) }
    override fun onResume() { super.onResume(); motor.refresca() }
    override fun onDestroy() { motor.acaba(); copiando?.cancela = true; voz?.cancela = true; web.destroy(); super.onDestroy() }
    @Deprecated("") override fun onBackPressed() { web.evaluateJavascript("atras()") { if (it != "true") finish() } }

    @Deprecated("") override fun onActivityResult(q: Int, res: Int, d: Intent?) {
        super.onActivityResult(q, res, d)
        if (q == 2) { val u = d?.data; if (res == RESULT_OK && u != null) try { contentResolver.openOutputStream(u)!!.use { it.write(srt.toByteArray()) }; aviso("Subtítulos guardados") } catch (x: Exception) { aviso("No se pudo guardar") }; return }
        if (q != 1) return
        val us = ArrayList<Uri>(); if (res == RESULT_OK && d != null) { val cl = d.clipData; if (cl != null) for (i in 0 until cl.itemCount) us.add(cl.getItemAt(i).uri) else d.data?.let { us.add(it) } }
        val tipo = pideTipo
        if (us.isEmpty()) { ev(JSONObject().put("ev", "elegidos").put("tipo", tipo).put("items", JSONArray())); return }
        fondo.execute {
            val o = JSONArray()
            for (u in us) try {
                if (tipo == "lut" || tipo == "tipo") {
                    var n = "archivo"; contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) n = it.getString(0) }
                    n = n.replace(Regex("[^\\p{L}\\p{N}._ -]"), "_"); val f = File(File(cutDir, if (tipo == "lut") "luts" else "tipos").also { it.mkdirs() }, n)
                    contentResolver.openInputStream(u)!!.use { a -> f.outputStream().use { a.copyTo(it) } }
                    val ok = if (tipo == "lut") f.bufferedReader().use { Render.cube(it.lineSequence()) } != null else android.graphics.Typeface.Builder(f).build() != null
                    if (!ok) { f.delete(); aviso(if (tipo == "lut") "Ese archivo no es un LUT .cube de 3D" else "No se pudo leer esa tipografía") } else o.put(JSONObject().put("name", n))
                } else {
                    try { contentResolver.takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION) } catch (x: Exception) { Registro.anota("Permiso de $u", x) }
                    val j = medios.datos(u.toString()); o.put(j); if (!j.has("error") && j.optString("kind") != "image") medios.pide(u.toString())
                }
            } catch (x: Exception) { Registro.anota("Importar $u", x); aviso("No se pudo importar un archivo") }
            ev(JSONObject().put("ev", "elegidos").put("tipo", tipo).put("items", o))
        }
    }
    private var trasPermiso: (() -> Unit)? = null
    override fun onRequestPermissionsResult(q: Int, p: Array<out String>, g: IntArray) { super.onRequestPermissionsResult(q, p, g); val t = trasPermiso; trasPermiso = null
        if (q == 5) { if (g.isNotEmpty() && g[0] == PackageManager.PERMISSION_GRANTED) t?.invoke() else { aviso("Sin permiso de micrófono no se puede grabar"); ev(JSONObject().put("ev", "grabo")) } } else t?.invoke() }
    fun aviso(s: String) = ev(JSONObject().put("ev", "aviso").put("t", s))

    private fun empiezaGrabar() {
        val f = File(File(cutDir, "propios").also { it.mkdirs() }, "Voz_" + java.text.SimpleDateFormat("ddMM_HHmmss", java.util.Locale.US).format(java.util.Date()) + ".m4a")
        try {
            @Suppress("DEPRECATION") val g = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(this) else MediaRecorder()
            g.setAudioSource(MediaRecorder.AudioSource.MIC); g.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4); g.setAudioEncoder(MediaRecorder.AudioEncoder.AAC); g.setAudioSamplingRate(48000); g.setAudioEncodingBitRate(192000); g.setOutputFile(f.path); g.prepare(); g.start()
            grabador = g; grabaEn = f; ev(JSONObject().put("ev", "grabando"))
        } catch (x: Exception) { Registro.anota("Micrófono", x); aviso("No se pudo usar el micrófono"); ev(JSONObject().put("ev", "grabo")) }
    }
    private fun paraGrabar() {
        val g = grabador ?: return; grabador = null; val f = grabaEn!!; var bien = true
        try { g.stop() } catch (x: Exception) { bien = false }; g.release()
        fondo.execute { if (bien) { val j = medios.datos(f.path); medios.pide(f.path); ev(JSONObject().put("ev", "grabo").put("item", j)) } else { f.delete(); ev(JSONObject().put("ev", "grabo")) } }
    }

    inner class Puente {
        private val pr = File(cutDir, "proyectos").also { it.mkdirs() }
        private fun arch(id: String) = File(pr, id.replace(Regex("[^A-Za-z0-9_-]"), "") + ".json")
        @JavascriptInterface fun lista(): String { val o = JSONArray(); pr.listFiles()?.filter { it.name.endsWith(".json") }?.sortedByDescending { it.lastModified() }?.forEach { try { val j = JSONObject(it.readText()); o.put(JSONObject().put("id", j.getString("id")).put("name", j.optString("name")).put("aspect", j.optString("aspect")).put("dur", j.optDouble("dur", 0.0)).put("mod", it.lastModified())) } catch (x: Exception) { } }; return o.toString() }
        @JavascriptInterface fun abre(id: String): String = try { arch(id).readText() } catch (x: Exception) { "" }
        @JavascriptInterface fun guarda(id: String, s: String) { try { val f = arch(id); val t = File(f.path + ".t"); t.writeText(s); t.renameTo(f) } catch (x: Exception) { Registro.anota("Guardar", x); aviso("No se pudo guardar el proyecto") } }
        @JavascriptInterface fun borra(id: String) { arch(id).delete(); File(arch(id).path.removeSuffix(".json") + ".jpg").delete() }
        @JavascriptInterface fun portada(id: String, src: String, ms: Double, img: Boolean) { fondo.execute { val f = medios.mini(src, ms.toLong(), img); if (f != null) try { f.copyTo(File(arch(id).path.removeSuffix(".json") + ".jpg"), true) } catch (x: Exception) { } } }
        @JavascriptInterface fun proyecto(s: String) { try { motor.proyecto(Proyecto(JSONObject(s))) } catch (x: Exception) { Registro.anota("Proyecto", x) } }
        @JavascriptInterface fun toca() { motor.reproduce() }
        @JavascriptInterface fun pausa() { motor.pausa() }
        @JavascriptInterface fun ve(ms: Double) { motor.ve(us(ms)) }
        @JavascriptInterface fun pos(): Double = motor.pos / 1000.0
        @JavascriptInterface fun marco(x: Double, y: Double, w: Double, h: Double) { ui.post { val d = resources.displayMetrics.density; val l = vista.layoutParams as FrameLayout.LayoutParams; val a = Math.round(w * d).toInt(); val b = Math.round(h * d).toInt(); val i = Math.round(x * d).toInt(); val j = Math.round(y * d).toInt()
            if (w < 2) vista.visibility = View.INVISIBLE else { vista.visibility = View.VISIBLE; if (l.width != a || l.height != b || l.leftMargin != i || l.topMargin != j) { l.width = a; l.height = b; l.leftMargin = i; l.topMargin = j; l.gravity = Gravity.TOP or Gravity.START; vista.layoutParams = l } } } }
        @JavascriptInterface fun horizontal(si: Boolean) { ui.post { requestedOrientation = if (si) ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE else ActivityInfo.SCREEN_ORIENTATION_FULL_USER } }
        @JavascriptInterface fun elige(tipo: String, varios: Boolean) { ui.post { pideTipo = tipo
            val i = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            when (tipo) { "audio" -> { i.type = "*/*"; i.putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("audio/*", "application/ogg", "video/*")) }; "lut", "tipo" -> i.type = "*/*"; else -> { i.type = "*/*"; i.putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("video/*", "image/*")) } }
            i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, varios); i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
            try { @Suppress("DEPRECATION") startActivityForResult(i, 1) } catch (x: Exception) { aviso("No hay un selector de archivos") } } }
        @JavascriptInterface fun picos(src: String): String { val b = medios.picos(src); if (b == null) { medios.pide(src); return "" }; return Base64.encodeToString(b, Base64.NO_WRAP) }
        @JavascriptInterface fun existe(src: String): Boolean = try { if (src.startsWith("/")) File(src).exists() else { contentResolver.openFileDescriptor(Uri.parse(src), "r")?.close(); true } } catch (x: Exception) { false }
        @JavascriptInterface fun ritmo(src: String) { fondo.execute { try { val p = medios.espera(src); val o = JSONArray(); if (p != null) for (t in Analisis.ritmo(p)) o.put(t / 1000); ev(JSONObject().put("ev", "ritmo").put("src", src).put("b", o)) } catch (x: Throwable) { Registro.anota("Ritmo", x); aviso("No se pudo analizar el ritmo") } } }
        @JavascriptInterface fun nivel(src: String, a: Double, b: Double, id: String) { fondo.execute { val p = medios.espera(src); if (p != null) ev(JSONObject().put("ev", "nivel").put("id", id).put("v", Math.round(Analisis.nivel(p, us(a), us(b))))) } }
        @JavascriptInterface fun congela(src: String, ms: Double, id: String) { fondo.execute { val f = medios.congela(src, us(ms)); if (f == null) aviso("No se pudo congelar el cuadro") else ev(JSONObject().put("ev", "congelo").put("id", id).put("item", medios.datos(f))) } }
        @JavascriptInterface fun interno(n: String): String { val f = File(File(cutDir, "snd").also { it.mkdirs() }, File(n).name); if (!f.exists()) assets.open("cut/snd/" + f.name).use { a -> f.outputStream().use { a.copyTo(it) } }; val j = medios.datos(f.path); medios.pide(f.path); return j.toString() }
        @JavascriptInterface fun graba(si: Boolean) { ui.post { if (!si) paraGrabar() else if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) empiezaGrabar() else { trasPermiso = { empiezaGrabar() }; requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 5) } } }
        @JavascriptInterface fun carpeta(n: String): String { val o = JSONArray(); File(cutDir, if (n == "lut") "luts" else "tipos").listFiles()?.sorted()?.forEach { o.put(it.name) }; return o.toString() }
        @JavascriptInterface fun ligera(src: String, w: Int, h: Int, dur: Double) {
            val f = medios.ligera(src); if (f.exists()) return
            copias.execute { if (f.exists() || exp != null || isDestroyed) return@execute
                val t = File(f.path + ".tmp"); try {
                    val p = Proyecto(JSONObject().put("aspect", "$w:$h").put("res", 540).put("fps", 30).put("clips", JSONArray().put(JSONObject().put("id", "l").put("src", src).put("kind", "video").put("in", 0).put("out", dur))))
                    val e = Exportador(applicationContext, medios, p, Opciones(false, 7000000, false, 0.2f)) { q -> ev(JSONObject().put("ev", "ligera").put("src", src).put("p", Math.round(q * 100))) }
                    copiando = e; e.corre(null, t.path); t.renameTo(f); ev(JSONObject().put("ev", "ligera").put("src", src).put("p", 100)); motor.refresca()
                } catch (x: Throwable) { if (x !is Exportador.Cancelado) Registro.anota("Copia ligera", x); t.delete(); ev(JSONObject().put("ev", "ligera").put("src", src).put("p", -1)) } finally { copiando = null } } }
        @JavascriptInterface fun exporta(s: String, op: String) { ui.post {
            fun va() { motor.descansa(); copiando?.cancela = true; val i = Intent(this@MainActivity, ServicioExportar::class.java); try { startForegroundService(i) } catch (x: Exception) { Registro.anota("Servicio", x) }
                Thread({ val t0 = System.currentTimeMillis(); hazExporta(s, op); val q = 3000 - (System.currentTimeMillis() - t0); if (q > 0) Thread.sleep(q); stopService(i) }, "exporta").start() }
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) { trasPermiso = { va() }; requestPermissions(arrayOf("android.permission.POST_NOTIFICATIONS"), 6) } else va() } }
        @JavascriptInterface fun cancela() { exp?.cancela = true; voz?.cancela = true }
        @JavascriptInterface fun comparte(u: String, ver: Boolean) { ui.post { try { val x = Uri.parse(u); startActivity(if (ver) Intent(Intent.ACTION_VIEW).setDataAndType(x, "video/mp4").addFlags(1) else Intent.createChooser(Intent(Intent.ACTION_SEND).setType("video/mp4").putExtra(Intent.EXTRA_STREAM, x).addFlags(1), "Compartir")) } catch (x: Exception) { aviso("No hay una app para eso") } } }
        @JavascriptInterface fun subtitula(s: String, lengua: String, traduce: Boolean, max: Int) { motor.pausa(); Thread({ val v = Voz(applicationContext, medios); voz = v
            try { val o = v.corre(Proyecto(JSONObject(s)), lengua, traduce, max) { t, p -> ev(JSONObject().put("ev", "subs").put("t", t).put("p", p.toDouble())) }; ev(JSONObject().put("ev", "subsfin").put("items", o).put("cancel", v.cancela)) }
            catch (x: Throwable) { Registro.anota("Subtítulos", x); ev(JSONObject().put("ev", "subsfin").put("error", "No se pudo transcribir: " + (x.message ?: x.javaClass.simpleName))) } finally { voz = null } }, "voz").start() }
        @JavascriptInterface fun srt(s: String, n: String) { ui.post { srt = s; try { @Suppress("DEPRECATION") startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/x-subrip").putExtra(Intent.EXTRA_TITLE, n), 2) } catch (x: Exception) { aviso("No se pudo guardar") } } }
        @JavascriptInterface fun vibra() { ui.post { web.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK, 2) } }
        @JavascriptInterface fun registro(): String = Registro.todo()
        @JavascriptInterface fun copia(s: String) { ui.post { getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("PachiCut", s)) } }
        @JavascriptInterface fun peso(): Double = medios.peso() / 1048576.0
        @JavascriptInterface fun limpia() { motor.pausa(); medios.limpia(); motor.refresca() }
    }
    private fun hazExporta(s: String, op: String) {
        val o = JSONObject(op); val j = JSONObject(s); j.put("res", o.optInt("res", 1080)); j.put("fps", o.optInt("fps", 30)); var u: Uri? = null
        try {
            val p = Proyecto(j); val px = p.ancho.toLong() * p.alto * p.fps; val hevc = o.optBoolean("hevc"); val cal = o.optDouble("cal", 1.0)
            val bits = (px * (if (hevc) 0.11 else 0.17) * cal).toLong().coerceIn(2000000L, 160000000L).toInt()
            val n = j.optString("name", "Video").replace(Regex("[^\\p{L}\\p{N} _-]"), "").trim().ifEmpty { "Video" } + java.text.SimpleDateFormat("_yyyyMMdd_HHmmss", java.util.Locale.US).format(java.util.Date()) + ".mp4"
            val v = ContentValues(); v.put(MediaStore.Video.Media.DISPLAY_NAME, n); v.put(MediaStore.Video.Media.MIME_TYPE, "video/mp4"); v.put(MediaStore.Video.Media.RELATIVE_PATH, "Movies/PachiCut"); v.put(MediaStore.Video.Media.IS_PENDING, 1)
            u = contentResolver.insert(MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), v) ?: throw IllegalStateException("No se pudo crear el archivo")
            var ult = -1
            val e = Exportador(applicationContext, medios, p, Opciones(hevc, bits, true, 1f)) { q -> val k = Math.round(q * 100); if (k != ult) { ult = k; ServicioExportar.avanza(applicationContext, k); ev(JSONObject().put("ev", "exp").put("p", k)) } }
            exp = e; val t0 = System.currentTimeMillis()
            contentResolver.openFileDescriptor(u, "rw")!!.use { e.corre(it.fileDescriptor, null) }
            val z = ContentValues(); z.put(MediaStore.Video.Media.IS_PENDING, 0); contentResolver.update(u, z, null, null)
            var peso = 0L; contentResolver.openFileDescriptor(u, "r")?.use { peso = it.statSize }
            Registro.anota("Exportó ${p.ancho}x${p.alto} ${p.dur / 1000} ms en ${System.currentTimeMillis() - t0} ms")
            ev(JSONObject().put("ev", "expfin").put("uri", u.toString()).put("name", n).put("mb", peso / 1048576.0))
        } catch (x: Throwable) {
            u?.let { try { contentResolver.delete(it, null, null) } catch (y: Exception) { } }
            if (x is Exportador.Cancelado) ev(JSONObject().put("ev", "expfin").put("cancel", true)) else { Registro.anota("Exportar", x); ev(JSONObject().put("ev", "expfin").put("error", x.message ?: x.toString())) }
        } finally { exp = null; motor.refresca() }
    }
    companion object { const val HOST = "appassets.androidplatform.net" }
}
