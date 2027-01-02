// PachiRAW. Copyright (C) 2026 Israel G. Bistrain y Pachi. GPL-3.0-or-later
package com.supersnufkin.pachiraw

import android.annotation.SuppressLint
import android.app.Activity
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.ColorSpace
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.media.ExifInterface
import android.net.Uri
import android.os.Bundle
import android.os.ParcelFileDescriptor
import android.os.Process
import android.provider.MediaStore
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.nio.ByteBuffer
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicReference

class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var vista: FotoView
    private lateinit var bib: Biblioteca
    private val revelado = Executors.newSingleThreadExecutor()
    private val lento = Executors.newSingleThreadExecutor()
    private val candado = Any()               // protege la foto abierta
    @Volatile private var h = 0L
    @Volatile private var idAbierta = ""
    @Volatile private var viva = true
    private val pedido = AtomicReference<Array<Any>?>(null)
    private var ultimas = ArrayList<Uri>()
    private var alEntrar: String? = null
    private var cargada = false

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        bib = Biblioteca(this); vista = FotoView(this); web = WebView(this)
        web.setBackgroundColor(0); web.overScrollMode = WebView.OVER_SCROLL_NEVER; web.isVerticalScrollBarEnabled = false; web.isHapticFeedbackEnabled = true
        web.settings.apply { javaScriptEnabled = true; allowFileAccess = true; allowContentAccess = false; textZoom = 100; setSupportZoom(false) }
        web.addJavascriptInterface(Puente(), "Nativo")
        web.webViewClient = object : WebViewClient() {
            override fun onPageFinished(v: WebView?, u: String?) { cargada = true; alEntrar?.let { js("ui.biblioteca(1)"); alEntrar = null } }
            override fun shouldOverrideUrlLoading(v: WebView?, r: android.webkit.WebResourceRequest?) = true
        }
        val f = FrameLayout(this); f.setBackgroundColor(0xFF1B1B1C.toInt()); f.addView(vista, FrameLayout.LayoutParams(-1, -1)); f.addView(web, FrameLayout.LayoutParams(-1, -1)); setContentView(f)
        web.loadUrl("file:///android_asset/raw/ui/index.html")
        recibe(intent); minis()
    }
    override fun onNewIntent(i: Intent) { super.onNewIntent(i); recibe(i) }
    @Suppress("DEPRECATION")
    private fun recibe(i: Intent?) {
        val u: List<Uri> = when (i?.action) {
            Intent.ACTION_VIEW -> listOfNotNull(i.data)
            Intent.ACTION_SEND -> listOfNotNull(i.getParcelableExtra(Intent.EXTRA_STREAM) as? Uri)
            Intent.ACTION_SEND_MULTIPLE -> i.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM) ?: emptyList()
            else -> emptyList()
        }
        if (u.isEmpty()) return
        i?.action = Intent.ACTION_MAIN
        lento.execute { var n = 0; for (x in u) if (bib.copia(x) != null) n++; val t = n; runOnUiThread { if (cargada) js("ui.biblioteca($t)") else alEntrar = "1" }; minis() }
    }
    private fun js(s: String) { if (viva) runOnUiThread { if (viva) web.evaluateJavascript(s, null) } }
    private fun q(s: String) = JSONObject.quote(s)
    private fun abreFd(u: Uri): ParcelFileDescriptor = if (u.scheme == "file") ParcelFileDescriptor.open(File(u.path!!), ParcelFileDescriptor.MODE_READ_ONLY) else contentResolver.openFileDescriptor(u, "r") ?: throw Exception("No se pudo abrir")

    // ---------- Apertura ----------
    private var falla = ""
    private fun abreFoto(id: String): Long {
        val f = bib.foto(id) ?: return 0; val u = Uri.parse(f.getString("uri")); falla = ""
        try {
            if (!f.optBoolean("jpg")) { val r = abreFd(u).use { Motor.abrir(it.fd, Motor.hilos) }; if (r != 0L) return r; falla = Motor.error() }
            val fu = if (u.scheme == "file") ImageDecoder.createSource(File(u.path!!)) else ImageDecoder.createSource(contentResolver, u)
            if (!f.optBoolean("jpg") && Biblioteca.ext(f.getString("nombre")) in Biblioteca.RAW) return 0 // no abrir la vista previa como si fuera el RAW
            val bm = ImageDecoder.decodeBitmap(fu) { d, i, _ -> d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE; d.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB)); var s = 1; while (i.size.width.toLong() * i.size.height / (s * s) > 64_000_000L) s++; d.setTargetSampleSize(s) }
            val a = if (bm.config == Bitmap.Config.ARGB_8888) bm else bm.copy(Bitmap.Config.ARGB_8888, false)
            val b = ByteBuffer.allocateDirect(a.byteCount); a.copyPixelsToBuffer(b)
            val r = Motor.abrirRgb(b, a.width, a.height, a.rowBytes, Motor.hilos); a.recycle(); if (r != 0L) falla = ""; return r
        } catch (e: SecurityException) { falla = "Android ya no da permiso para leer este archivo. Quítalo y vuelve a agregarlo."
        } catch (e: java.io.FileNotFoundException) { falla = "El archivo ya no está en su lugar."
        } catch (e: OutOfMemoryError) { falla = "No hay memoria suficiente para esta foto."
        } catch (e: Exception) { if (falla.isEmpty()) falla = "No se pudo leer el archivo." }
        return 0
    }
    private fun cierraFoto() { synchronized(candado) { if (h != 0L) { Motor.cerrar(h); h = 0 } } }

    // ---------- Revelado en pantalla: siempre atiende solo al ultimo pedido ----------
    private val buf = arrayOfNulls<ByteBuffer>(2)
    private val bms = Array(2) { arrayOfNulls<Bitmap>(2) }
    private val turno = IntArray(2)
    private val hist = IntArray(1024)
    private fun pinta(k: Int, p: FloatArray, x: Float, y: Float, w: Float, a: Float, W: Int, H: Int, hs: IntArray?): Bitmap? {
        if (W < 1 || H < 1 || W > 6000 || H > 6000) return null
        var b = buf[k]; if (b == null || b.capacity() < W * H * 4) { b = ByteBuffer.allocateDirect(W * H * 4); buf[k] = b }
        if (!Motor.render(h, p, x, y, w, a, W, H, b!!, hs)) return null
        turno[k] = 1 - turno[k]; var bm = bms[k][turno[k]]; if (bm == null || bm.width != W || bm.height != H) { bm = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888); bms[k][turno[k]] = bm }
        b.rewind(); b.limit(W * H * 4); bm!!.copyPixelsFromBuffer(b); b.clear(); return bm
    }
    private fun atiende() {
        val r = pedido.getAndSet(null) ?: return
        try {
            val p = r[0] as FloatArray; val v = r[1] as FloatArray; val bw = v[0].toInt(); val bh = v[1].toInt(); val zoom = v[6] >= 1 && v[7] >= 1
            synchronized(candado) {
                if (h == 0L) return
                var det: Bitmap? = null; if (zoom) det = pinta(1, p, v[2], v[3], v[4], v[5], v[6].toInt(), v[7].toInt(), null)
                if (zoom && det != null) { val d = det; runOnUiThread { vista.ponDetalle(d, v[2], v[3], v[4], v[5]) } }
                if (zoom && pedido.get() != null) return // ya viene otro ajuste
                val b = pinta(0, p, 0f, 0f, 1f, 1f, bw, bh, hist) ?: return
                val s = hist.joinToString(","); runOnUiThread { vista.ponBase(b); if (!zoom) vista.ponDetalle(null, 0f, 0f, 0f, 0f) }
                js("ui.hist('$s');ui.lista()")
            }
        } catch (e: OutOfMemoryError) { }
    }

    // ---------- Miniaturas ----------
    private fun guardaMini(id: String, b: Bitmap) { val k = 512f / maxOf(b.width, b.height, 1); val s = if (k < 1) Bitmap.createScaledBitmap(b, maxOf(1, (b.width * k).toInt()), maxOf(1, (b.height * k).toInt()), true) else b; val f = bib.mini(id); val t = File(f.path + ".tmp"); t.outputStream().use { s.compress(Bitmap.CompressFormat.JPEG, 86, it) }; t.renameTo(f) }
    private fun miniDe(id: String) {
        val f = bib.foto(id) ?: return; var bm: Bitmap? = null; val u = Uri.parse(f.getString("uri"))
        try {
            if (f.optBoolean("jpg")) { val s = if (u.scheme == "file") ImageDecoder.createSource(File(u.path!!)) else ImageDecoder.createSource(contentResolver, u); bm = ImageDecoder.decodeBitmap(s) { d, i, _ -> d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE; d.setTargetSampleSize(maxOf(1, maxOf(i.size.width, i.size.height) / 700)) } }
            else { val m = IntArray(4); val d = abreFd(u).use { Motor.miniatura(it.fd, m) }
                if (d != null && m[0] == 1) { val o = BitmapFactory.Options(); o.inJustDecodeBounds = true; BitmapFactory.decodeByteArray(d, 0, d.size, o); if (maxOf(o.outWidth, o.outHeight) >= 300) { o.inSampleSize = maxOf(1, maxOf(o.outWidth, o.outHeight) / 700); o.inJustDecodeBounds = false; bm = BitmapFactory.decodeByteArray(d, 0, d.size, o) } }
                val g = when (m[3]) { 3 -> 180f; 5 -> 270f; 6 -> 90f; else -> 0f }
                bm?.let { if (g != 0f) { val x = Matrix(); x.postRotate(g); bm = Bitmap.createBitmap(it, 0, 0, it.width, it.height, x, true) } } }
            if (bm == null) { val z = abreFoto(id); if (z != 0L) try { bm = revelaA(z, null, 512) } finally { Motor.cerrar(z) } }
        } catch (e: Exception) { } catch (e: OutOfMemoryError) { }
        bm?.let { guardaMini(id, it); bib.marca(id, null); js("ui.mini(${q(id)},${bib.foto(id)?.optLong("v") ?: 0})") }
    }
    private fun minis() { lento.execute { Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND); for (id in bib.ids()) { if (!viva) return@execute; if (!bib.mini(id).exists()) miniDe(id) }; Process.setThreadPriority(Process.THREAD_PRIORITY_DEFAULT) } }

    // ---------- Marca de agua ----------
    private val dMarca by lazy { File(File(applicationContext.filesDir, "raw").apply { mkdirs() }, "marca").apply { mkdirs() } }
    private val dFuentes by lazy { File(dMarca, "fuentes").apply { mkdirs() } }
    @Volatile private var marcaBm: Bitmap? = null
    /** Reduce a la mitad por pasos para que la letra quede limpia, sin dientes. */
    private fun reduce(b: Bitmap, w: Int, h: Int): Bitmap { var r = b; while (r.width >= w * 2 && r.height >= h * 2 && r.height > 2) { val n = Bitmap.createScaledBitmap(r, maxOf(1, r.width / 2), maxOf(1, r.height / 2), true); if (r !== b) r.recycle(); r = n }; if (r.width == w && r.height == h) return r; val n = Bitmap.createScaledBitmap(r, w, h, true); if (r !== b) r.recycle(); return n }
    private fun lugares(o: JSONObject, W: Int, H: Int) = Lugares(W, H, o.getDouble("esc"), o.getDouble("alto"), o.getDouble("mg"), o.getDouble("ax"), o.getDouble("ay"), o.optInt("rep") == 1)
    private fun nombreDe(u: Uri): String { try { contentResolver.query(u, arrayOf(android.provider.OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0)?.let { n -> return n } } } catch (e: Exception) { }; return "archivo" }
    private fun recibeFuente(u: Uri) { try { val n = nombreDe(u).replace(Regex("[^\\w. ()-]"), "_").take(80); val f = File(dFuentes, n); val b = contentResolver.openInputStream(u)!!.use { it.readBytes() }; if (b.isEmpty() || b.size > 25_000_000) throw Exception(); f.writeBytes(b); js("ui.fuente(${q(n)})") } catch (e: Exception) { js("tosta('No pude leer ese archivo')") } catch (e: OutOfMemoryError) { js("tosta('Ese archivo es demasiado grande')") } }
    private fun recibeSello(u: Uri) {
        try { val svg = contentResolver.getType(u)?.contains("svg") == true || nombreDe(u).endsWith(".svg", true)
            if (svg) { val b = contentResolver.openInputStream(u)!!.use { it.readBytes() }; if (b.size > 5_000_000) throw Exception(); File(dMarca, "sello.png").delete(); File(dMarca, "sello.svg").writeBytes(b) }
            else { val bm = ImageDecoder.decodeBitmap(ImageDecoder.createSource(contentResolver, u)) { d, i, _ -> d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE; val m = maxOf(i.size.width, i.size.height); if (m > 2600) d.setTargetSize(maxOf(1, i.size.width * 2600 / m), maxOf(1, i.size.height * 2600 / m)) }; File(dMarca, "sello.svg").delete(); File(dMarca, "sello.png").outputStream().use { bm.compress(Bitmap.CompressFormat.PNG, 100, it) } }
            js("ui.sello()") } catch (e: Exception) { js("tosta('No pude leer esa imagen')") } catch (e: OutOfMemoryError) { js("tosta('Esa imagen es demasiado grande')") }
    }

    // ---------- Exportar ----------
    private fun porDefecto(): FloatArray { val n = Motor.nombres().split(',').filter { it.isNotEmpty() }; val p = FloatArray(n.size); mapOf("vm" to 50f, "ni" to 40f, "nr" to 1f, "nm" to 10f, "rc" to 25f, "br" to .3f, "bg" to .59f, "bb" to .11f, "cx1" to 1f, "cy1" to 1f).forEach { (k, v) -> val i = n.indexOf(k); if (i >= 0) p[i] = v }; return p }
    /** Revela la foto entera por franjas para no duplicar la memoria. */
    private fun revelaA(z: Long, par: FloatArray?, lado: Int): Bitmap {
        val p = par ?: porDefecto(); val m = Motor.medida(z, p); val k = if (lado > 0) minOf(1f, lado.toFloat() / maxOf(m[0], m[1])) else 1f
        val W = maxOf(1, Math.round(m[0] * k)); val H = maxOf(1, Math.round(m[1] * k)); val F = 512; val r = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888); val c = Canvas(r); val b = ByteBuffer.allocateDirect(W * F * 4); var y = 0
        while (y < H) { val a = minOf(F, H - y); if (!Motor.render(z, p, 0f, y.toFloat() / H, 1f, a.toFloat() / H, W, a, b, null)) throw Exception("render"); val t = Bitmap.createBitmap(W, a, Bitmap.Config.ARGB_8888); b.rewind(); b.limit(W * a * 4); t.copyPixelsFromBuffer(b); b.clear(); c.drawBitmap(t, 0f, y.toFloat(), null); t.recycle(); y += a }
        return r
    }
    private fun exporta1(id: String, p: FloatArray, o: JSONObject): Uri {
        val f = bib.foto(id)!!; val fmt = o.optString("f", "jpg"); val lado = o.optInt("l", 0); val tmp = File(cacheDir, "exportar.$fmt"); tmp.delete()
        val propia = synchronized(candado) { h != 0L && idAbierta == id }; val z = if (propia) h else abreFoto(id); if (z == 0L) throw Exception(falla)
        try {
            val info = JSONObject(Motor.info(z))
            val mk = o.optJSONObject("marca"); val sello = marcaBm
            if (fmt == "tif") { val m = Motor.medida(z, p); val k = if (lado > 0) minOf(1f, lado.toFloat() / maxOf(m[0], m[1])) else 1f; val W = maxOf(1, Math.round(m[0] * k)); val H = maxOf(1, Math.round(m[1] * k)); var mb: ByteBuffer? = null; var l: Lugares? = null
                if (mk != null && sello != null) { l = lugares(mk, W, H); val s = reduce(sello, l.w, l.h); mb = ByteBuffer.allocateDirect(l.w * l.h * 4); s.copyPixelsToBuffer(mb) }
                ParcelFileDescriptor.open(tmp, ParcelFileDescriptor.MODE_READ_WRITE or ParcelFileDescriptor.MODE_CREATE or ParcelFileDescriptor.MODE_TRUNCATE).use { if (!Motor.tiff(z, p, it.fd, W, H, mb, l?.w ?: 0, l?.h ?: 0, l?.xy)) throw Exception("tiff") } }
            else { val b = revelaA(z, p, lado)
                if (mk != null && sello != null) { val l = lugares(mk, b.width, b.height); val s = reduce(sello, l.w, l.h); val c = Canvas(b); for (i in 0 until l.xy.size / 2) c.drawBitmap(s, l.xy[2 * i].toFloat(), l.xy[2 * i + 1].toFloat(), null) }
                tmp.outputStream().use { if (!b.compress(if (fmt == "png") Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG, o.optInt("q", 95), it)) throw Exception("compress") }; b.recycle(); if (fmt == "jpg") exif(tmp, info) }
        } finally { if (!propia) Motor.cerrar(z) }
        val v = ContentValues(); v.put(MediaStore.MediaColumns.DISPLAY_NAME, f.getString("nombre").substringBeforeLast('.') + "_PachiRAW." + fmt); v.put(MediaStore.MediaColumns.MIME_TYPE, when (fmt) { "tif" -> "image/tiff"; "png" -> "image/png"; else -> "image/jpeg" }); v.put(MediaStore.MediaColumns.RELATIVE_PATH, "Pictures/PachiRAW"); v.put(MediaStore.MediaColumns.IS_PENDING, 1)
        val u = contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v) ?: throw Exception("galería")
        try { contentResolver.openOutputStream(u)!!.use { s -> tmp.inputStream().use { it.copyTo(s, 1 shl 17) } }; v.clear(); v.put(MediaStore.MediaColumns.IS_PENDING, 0); contentResolver.update(u, v, null, null) } catch (e: Exception) { contentResolver.delete(u, null, null); throw e } finally { tmp.delete() }
        return u
    }
    private fun exif(f: File, i: JSONObject) {
        try { val e = ExifInterface(f.path); fun s(k: String, v: String?) { if (!v.isNullOrBlank()) e.setAttribute(k, v) }
            s(ExifInterface.TAG_MAKE, i.optString("marca")); s(ExifInterface.TAG_MODEL, i.optString("modelo")); s("LensModel", i.optString("lente")); s(ExifInterface.TAG_SOFTWARE, "PachiRAW " + version()); s(ExifInterface.TAG_ORIENTATION, "1")
            if (i.optDouble("iso", 0.0) > 0) s("PhotographicSensitivity", i.optInt("iso").toString()); if (i.optDouble("obt", 0.0) > 0) s(ExifInterface.TAG_EXPOSURE_TIME, i.optDouble("obt").toString()); if (i.optDouble("f", 0.0) > 0) s(ExifInterface.TAG_F_NUMBER, i.optDouble("f").toString()); if (i.optDouble("mm", 0.0) > 0) s(ExifInterface.TAG_FOCAL_LENGTH, "${(i.optDouble("mm") * 100).toInt()}/100")
            if (i.optLong("fecha") > 0) { val t = SimpleDateFormat("yyyy:MM:dd HH:mm:ss", Locale.US).format(Date(i.optLong("fecha") * 1000)); s(ExifInterface.TAG_DATETIME, t); s(ExifInterface.TAG_DATETIME_ORIGINAL, t) }
            e.saveAttributes() } catch (e: Exception) { }
    }
    private fun version(): String = packageManager.getPackageInfo(packageName, 0).versionName ?: "1.0"
    private fun lee(s: String): FloatArray { val a = s.split(','); return FloatArray(a.size) { a[it].toFloatOrNull() ?: 0f } }
    private fun pref() = getSharedPreferences("pachiraw", Context.MODE_PRIVATE)

    inner class Puente {
        @JavascriptInterface fun nombres() = Motor.nombres()
        @JavascriptInterface fun version() = this@MainActivity.version()
        @JavascriptInterface fun rutaMini() = "file://" + bib.dMini.path + "/"
        @JavascriptInterface fun fotos() = bib.json()
        @JavascriptInterface fun cargar(id: String) = bib.ajustes(id)
        @JavascriptInterface fun guardar(id: String, s: String) { bib.guarda(id, s) }
        @JavascriptInterface fun pref(k: String): String = this@MainActivity.pref().getString(k, "") ?: ""
        @JavascriptInterface fun prefPon(k: String, v: String) { this@MainActivity.pref().edit().putString(k, v).apply() }
        @JavascriptInterface fun quitar(ids: String) { bib.quita(ids.split(',')) }
        @JavascriptInterface fun elegir() { runOnUiThread { lanza(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true), 1) } }
        @JavascriptInterface fun carpeta() { runOnUiThread { lanza(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), 2) } }
        @JavascriptInterface fun abrir(id: String) { idAbierta = id; pedido.set(null)
            revelado.execute { cierraFoto(); if (idAbierta == id) { val z = abreFoto(id); if (z == 0L) { val m = falla; js("ui.fallo(${q(id)},${q(m)})") } else { synchronized(candado) { h = z }; js("ui.abierta(${q(id)},${Motor.info(z)})") } } } }
        @JavascriptInterface fun cerrar(id: String, ed: Boolean) { idAbierta = ""
            revelado.execute { val b = bms[0][turno[0]]; if (h != 0L && b != null && ed != (bib.foto(id)?.optBoolean("ed") ?: false) || h != 0L && b != null && ed) { guardaMini(id, b!!); bib.marca(id, ed); js("ui.mini(${q(id)},${bib.foto(id)?.optLong("v") ?: 0})") }; cierraFoto(); runOnUiThread { if (idAbierta == "") vista.limpia() }; for (x in bms) x.fill(null); js("if(!foto)galeria()") } }
        @JavascriptInterface fun rect(a: Float, b: Float, c: Float, d: Float, e: Float, f: Float, g: Float, i: Float) { val v = floatArrayOf(a, b, c, d, e, f, g, i); runOnUiThread { vista.coloca(v) } }
        @JavascriptInterface fun revelar(p: String, bw: Int, bh: Int, x: Float, y: Float, w: Float, a: Float, pw: Int, ph: Int) { pedido.set(arrayOf(lee(p), floatArrayOf(bw.toFloat(), bh.toFloat(), x, y, w, a, pw.toFloat(), ph.toFloat()))); revelado.execute { atiende() } }
        @JavascriptInterface fun medida(p: String): String = synchronized(candado) { if (h == 0L) "1,1" else Motor.medida(h, lee(p)).joinToString(",") }
        @JavascriptInterface fun auto(p: String): String = synchronized(candado) { if (h == 0L) "0,0,0,0,0,0" else Motor.auto_(h, lee(p)).joinToString(",") }
        @JavascriptInterface fun gotero(p: String, x: Float, y: Float): String = synchronized(candado) { if (h == 0L) "5500,0" else Motor.gotero(h, lee(p), x, y).joinToString(",") }
        @JavascriptInterface fun rehacerMinis(s: String) { val t = JSONArray(s); lento.execute { for (i in 0 until t.length()) { val x = t.getJSONObject(i); val id = x.getString("id"); try { val z = abreFoto(id); if (z != 0L) try { guardaMini(id, revelaA(z, lee(x.getString("p")), 512)); bib.marca(id, true); js("ui.mini(${q(id)},${bib.foto(id)?.optLong("v") ?: 0})") } finally { Motor.cerrar(z) } } catch (e: Exception) { } catch (e: OutOfMemoryError) { } }; js("if(!foto)galeria()") } }
        @JavascriptInterface fun exportar(s: String, op: String) {
            val t = JSONArray(s); val o = JSONObject(op); runOnUiThread { window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) }
            revelado.execute { val l = ArrayList<Uri>(); var mal = 0
                for (i in 0 until t.length()) { val x = t.getJSONObject(i); val id = x.getString("id"); js("ui.progreso(${i + 1},${t.length()},${q(bib.foto(id)?.optString("nombre") ?: "")})"); try { l.add(exporta1(id, lee(x.getString("p")), o)) } catch (e: Exception) { mal++ } catch (e: OutOfMemoryError) { mal++ } }
                ultimas = l; runOnUiThread { window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) }; js("ui.exportado(${l.size},$mal,'')") }
        }
        @JavascriptInterface fun fuentes(): String = JSONArray((dFuentes.list() ?: emptyArray()).sorted()).toString()
        @JavascriptInterface fun leerFuente(a: String): String { val f = File(dFuentes, File(a).name); val b = if (f.isFile) f.readBytes() else assets.open("raw/ui/fuentes/" + File(a).name + ".woff2").use { it.readBytes() }; return android.util.Base64.encodeToString(b, android.util.Base64.NO_WRAP) }
        @JavascriptInterface fun quitarFuente(a: String) { File(dFuentes, File(a).name).delete() }
        @JavascriptInterface fun leerSello(): String { val s = File(dMarca, "sello.svg"); val f = if (s.isFile) s else File(dMarca, "sello.png"); if (!f.isFile) return ""; return "data:image/" + (if (f === s) "svg+xml" else "png") + ";base64," + android.util.Base64.encodeToString(f.readBytes(), android.util.Base64.NO_WRAP) }
        @JavascriptInterface fun marcaPon(s: String) { val b = android.util.Base64.decode(s, android.util.Base64.DEFAULT); marcaBm = BitmapFactory.decodeByteArray(b, 0, b.size) }
        @JavascriptInterface fun subirFuente() { runOnUiThread { lanza(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 3) } }
        @JavascriptInterface fun subirSello() { runOnUiThread { lanza(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"), 4) } }
        @JavascriptInterface fun compartir() { runOnUiThread { val l = ultimas; if (l.isEmpty()) return@runOnUiThread; val i = if (l.size == 1) Intent(Intent.ACTION_SEND).putExtra(Intent.EXTRA_STREAM, l[0]) else Intent(Intent.ACTION_SEND_MULTIPLE).putParcelableArrayListExtra(Intent.EXTRA_STREAM, l); i.type = "image/*"; i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION); lanza(Intent.createChooser(i, "Compartir"), 0) } }
        @JavascriptInterface fun blog() { runOnUiThread { lanza(Intent(Intent.ACTION_VIEW, Uri.parse("https://supersnufkin.github.io/")), 0) } }
    }
    @Suppress("DEPRECATION")
    private fun lanza(i: Intent, r: Int) { try { if (r > 0) startActivityForResult(i, r) else startActivity(i) } catch (e: Exception) { js("tosta('No hay una app para hacer eso')") } }
    @Deprecated("Deprecated in Java")
    override fun onActivityResult(r: Int, ok: Int, d: Intent?) {
        if (ok != RESULT_OK || d == null) return
        if (r == 1) { val l = ArrayList<Uri>(); d.clipData?.let { for (i in 0 until it.itemCount) l.add(it.getItemAt(i).uri) } ?: d.data?.let { l.add(it) }; lento.execute { val n = bib.agrega(l); js("ui.biblioteca($n)"); minis() } }
        if (r == 3) d.data?.let { u -> revelado.execute { recibeFuente(u) } }
        if (r == 4) d.data?.let { u -> revelado.execute { recibeSello(u) } }
        if (r == 2) d.data?.let { u -> lento.execute { val n = try { bib.carpeta(u) } catch (e: Exception) { 0 }; js("ui.biblioteca($n)"); minis() } }
    }
    @Deprecated("Deprecated in Java")
    override fun onBackPressed() { web.evaluateJavascript("ui.atras()") { if (it != "true") finish() } }
    override fun onPause() { super.onPause(); web.evaluateJavascript("ui.pausa()", null) }
    override fun onDestroy() { viva = false; revelado.execute { cierraFoto() }; revelado.shutdown(); lento.shutdown(); web.destroy(); super.onDestroy() }
}
