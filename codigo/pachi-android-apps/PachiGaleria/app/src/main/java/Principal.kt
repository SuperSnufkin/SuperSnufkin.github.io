package org.supersnufkin.pachigaleria

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.app.Application
import android.app.PendingIntent
import android.content.ClipData
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.media.MediaDataSource
import android.media.MediaMetadataRetriever
import android.media.MediaPlayer
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.provider.MediaStore.Files.FileColumns as F
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebResourceResponse
import org.json.JSONArray
import org.json.JSONObject
import org.supersnufkin.pachi.comun.Base
import org.supersnufkin.pachi.comun.Estilo
import org.supersnufkin.pachi.medios.*
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.channels.FileChannel
import java.util.concurrent.Executors

/** Cierra el candado en cuanto la app deja de verse. */
class App : Application(), Application.ActivityLifecycleCallbacks {
    lateinit var boveda: Boveda
    private var vivas = 0; private val h = Handler(Looper.getMainLooper())
    @Volatile var trabajando = false
    /** Android va a mostrar un permiso o un selector de archivos: se espera un poco antes de cerrar. */
    @Volatile var esperando = false
    var alCerrar: (() -> Unit)? = null
    private val cerrar = Runnable { if (vivas == 0 && boveda.abierta) { boveda.cerrar(); alCerrar?.invoke() } }
    override fun onCreate() { super.onCreate(); boveda = Boveda(File(filesDir, "candado")); registerActivityLifecycleCallbacks(this); Estilo.ocupado = { trabajando } }
    override fun onActivityStarted(a: Activity) { vivas++; h.removeCallbacks(cerrar); if (a is Principal) esperando = false }
    override fun onActivityStopped(a: Activity) { vivas--; if (vivas == 0) { h.removeCallbacks(cerrar); if (a.isChangingConfigurations || esperando) h.postDelayed(cerrar, 120_000) else cerrar.run() } }
    override fun onActivityCreated(a: Activity, b: Bundle?) {}
    override fun onActivityResumed(a: Activity) {}
    override fun onActivityPaused(a: Activity) {}
    override fun onActivitySaveInstanceState(a: Activity, b: Bundle) {}
    override fun onActivityDestroyed(a: Activity) {}
}

class MedioGaleria(id: String, val uri: Uri, nombre: String, video: Boolean, tam: Long, fecha: Long, lugar: String) : Medio(id, nombre, video, tam, fecha, lugar) {
    override fun bytes(c: Context): ByteBuffer {
        // Con permiso, Android entrega el archivo original, que incluye el lugar donde se tomó.
        val u = if (!video && c.checkSelfPermission(Manifest.permission.ACCESS_MEDIA_LOCATION) == PackageManager.PERMISSION_GRANTED) try { MediaStore.setRequireOriginal(uri) } catch (e: Exception) { uri } else uri
        fun abrir(x: Uri): ByteBuffer = c.contentResolver.openFileDescriptor(x, "r")!!.use { p -> FileInputStream(p.fileDescriptor).channel.let { it.map(FileChannel.MapMode.READ_ONLY, 0, it.size()) } }
        return try { abrir(u) } catch (e: Exception) { abrir(uri) }
    }
    override fun enReproductor(c: Context, p: MediaPlayer) = p.setDataSource(c, uri)
    override fun enLector(c: Context, r: MediaMetadataRetriever) = r.setDataSource(c, uri)
}

class MedioCandado(val b: Boveda, j: JSONObject) : Medio(j.getString("id"), j.getString("n"), j.optBoolean("v"), j.getLong("b"), j.optLong("f"), "Álbum con candado") {
    override fun bytes(c: Context): ByteBuffer = b.lector(id).use { ByteBuffer.wrap(it.todo()) }
    private fun fuente() = object : MediaDataSource() { val l = b.lector(id); override fun getSize() = l.tam; override fun readAt(p: Long, x: ByteArray, o: Int, n: Int) = if (n == 0) 0 else l.leer(p, x, o, n); override fun close() = l.close() }
    override fun enReproductor(c: Context, p: MediaPlayer) = p.setDataSource(fuente())
    override fun enLector(c: Context, r: MediaMetadataRetriever) = r.setDataSource(fuente())
}

/** Abre una foto o video que manda otra app. */
class Afuera : Activity() {
    override fun onCreate(b: Bundle?) {
        super.onCreate(b); val u = intent?.data
        if (u == null || u.scheme != "content") { finish(); return }
        var n = u.lastPathSegment ?: "archivo"; var t = 0L
        try { contentResolver.query(u, arrayOf("_display_name", "_size"), null, null, null)?.use { if (it.moveToFirst()) { n = it.getString(0) ?: n; t = it.getLong(1) } } } catch (e: Exception) {}
        val v = (intent.type ?: contentResolver.getType(u) ?: "").startsWith("video/")
        Sesion.secreta = false; Sesion.acciones = { emptyList() }; Sesion.lista = arrayListOf(MedioUri(u.toString(), u, n, v, t, System.currentTimeMillis(), ""))
        startActivity(Intent(this, Visor::class.java).putExtra("i", 0).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION).setData(u)); finish()
    }
}

class Principal : Base() {
    private val app get() = application as App
    private val b get() = app.boveda
    private val trabajo = Executors.newSingleThreadExecutor()
    @Volatile private var todos: Map<String, MedioGaleria> = emptyMap()
    @Volatile private var json = "[]"
    private val cambios = object : android.database.ContentObserver(Handler(Looper.getMainLooper())) { override fun onChange(s: Boolean) { h.removeCallbacks(rel); h.postDelayed(rel, 700) } }
    private val h = Handler(Looper.getMainLooper()); private val rel = Runnable { leerGaleria() }
    private var pendiente: ((Boolean) -> Unit)? = null

    override fun puente() = Mio()
    override fun onCreate(x: Bundle?) { super.onCreate(x); contentResolver.registerContentObserver(MediaStore.Files.getContentUri("external"), true, cambios); app.alCerrar = { runOnUiThread { avisar("cerrado", null) } }; hilo.execute { Minis.recortar(this) } }
    override fun alCargar() { leerGaleria() }
    override fun onResume() { super.onResume(); if (lista && todos.isEmpty()) leerGaleria() }
    override fun onDestroy() { contentResolver.unregisterContentObserver(cambios); trabajo.shutdown(); super.onDestroy() }

    // 2 = todo, 1 = solo las que elegiste, 0 = nada
    private fun permiso(): Int { fun p(s: String) = checkSelfPermission(s) == PackageManager.PERMISSION_GRANTED
        return if (Build.VERSION.SDK_INT >= 33) { if (p(Manifest.permission.READ_MEDIA_IMAGES) || p(Manifest.permission.READ_MEDIA_VIDEO)) 2 else if (Build.VERSION.SDK_INT >= 34 && p("android.permission.READ_MEDIA_VISUAL_USER_SELECTED")) 1 else 0 } else if (p(Manifest.permission.READ_EXTERNAL_STORAGE)) 2 else 0 }
    override fun onRequestPermissionsResult(q: Int, p: Array<out String>, r: IntArray) { super.onRequestPermissionsResult(q, p, r); if (permiso() == 0 && r.isNotEmpty() && !shouldShowRequestPermissionRationale(p[0])) avisar("sinPermiso", null); leerGaleria() }

    private fun leerGaleria() = hilo.execute {
        if (permiso() == 0) { json = "[]"; todos = emptyMap(); avisar("medios", 0); return@execute }
        val m = LinkedHashMap<String, MedioGaleria>(); val a = JSONArray()
        consultar(false) { g, f -> m[g.id] = g; a.put(f) }
        todos = m; json = a.toString(); avisar("medios", permiso())
    }
    private fun consultar(basura: Boolean, x: (MedioGaleria, JSONArray) -> Unit) {
        val u = MediaStore.Files.getContentUri("external")
        val c = arrayOf(F._ID, F.DISPLAY_NAME, F.MEDIA_TYPE, F.DATE_TAKEN, F.DATE_MODIFIED, F.SIZE, F.BUCKET_DISPLAY_NAME, F.BUCKET_ID, F.DURATION, F.RELATIVE_PATH, F.VOLUME_NAME)
        val q = Bundle().apply { putString(android.content.ContentResolver.QUERY_ARG_SQL_SELECTION, "${F.MEDIA_TYPE} IN (1,3)"); if (basura) putInt(MediaStore.QUERY_ARG_MATCH_TRASHED, MediaStore.MATCH_ONLY) }
        val l = ArrayList<Pair<MedioGaleria, JSONArray>>()
        try { contentResolver.query(u, c, q, null)?.use { k -> while (k.moveToNext()) {
            val id = k.getLong(0); val v = k.getInt(2) == 3; val n = k.getString(1) ?: continue; val f = k.getLong(3).let { if (it > 0) it else k.getLong(4) * 1000 }; val vol = k.getString(10) ?: "external"
            val g = MedioGaleria("$id", ContentUris.withAppendedId(if (v) MediaStore.Video.Media.getContentUri(vol) else MediaStore.Images.Media.getContentUri(vol), id), n, v, k.getLong(5), f, k.getString(9) ?: "")
            l.add(g to JSONArray().put(g.id).put(n).put(if (v) 1 else if (g.raw) 2 else 0).put(f).put(k.getString(6) ?: "Teléfono").put(k.getLong(7).toString()).put(k.getLong(8)).put(g.tam).put(k.getLong(4)))
        } } } catch (e: Exception) {}
        l.sortByDescending { it.first.fecha }; for ((g, f) in l) x(g, f)
    }

    override fun servir(u: Uri): WebResourceResponse? {
        val id = u.getQueryParameter("id") ?: return null
        if (u.path == "/candado") return WebResourceResponse("image/webp", null, 200, "OK", mapOf("Cache-Control" to "no-store"), ByteArrayInputStream(try { b.mini(id) ?: ByteArray(0) } catch (e: Exception) { ByteArray(0) }))
        val lado = u.getQueryParameter("l")?.toIntOrNull()?.coerceIn(100, 600) ?: 300
        val m = todos[id] ?: basura[id] ?: return null
        return Minis.responder(this, "g$id|${m.tam}|${u.getQueryParameter("v")}|$lado") { if (m.raw) Imagen.mini(this, m, lado) else try { contentResolver.loadThumbnail(m.uri, android.util.Size(lado, lado), null) } catch (e: Exception) { Imagen.mini(this, m, lado) } }
    }
    @Volatile private var basura: Map<String, MedioGaleria> = emptyMap()

    /** Android pide confirmar cada vez que una app borra o restaura fotos que no creó ella. */
    private fun pedir(a: Activity, p: PendingIntent, x: (Boolean) -> Unit) { pendiente = x; app.esperando = true; try { @Suppress("DEPRECATION") a.startIntentSenderForResult(p.intentSender, 91, null, 0, 0, 0) } catch (e: Exception) { pendiente = null; app.esperando = false; x(false) } }
    private fun volvio(q: Int, r: Int, d: Intent?) { if (q == 91) { app.esperando = false; val x = pendiente; pendiente = null; x?.invoke(r == RESULT_OK) } }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(q: Int, r: Int, d: Intent?) {
        super.onActivityResult(q, r, d); volvio(q, r, d); val u = d?.data
        if (q == 92 && r == RESULT_OK && u != null) tarea("Respaldando el candado", "Respaldo guardado. Ábrelo solo con tu contraseña.") { av -> contentResolver.openOutputStream(u, "wt")!!.use { s -> b.respaldar(s) { a, n -> av(a, n, "") } } }
        if (q == 93 && r == RESULT_OK && u != null) tarea("Restaurando el candado", "Candado restaurado. Ábrelo con la contraseña de ese respaldo.") { contentResolver.openInputStream(u)!!.use { b.restaurar(it) } }
    }

    private fun tarea(t: String, fin: String, x: ((Long, Long, String) -> Unit) -> Unit) {
        app.trabajando = true; avisar("avance", JSONObject().put("t", t).put("h", 0).put("n", 0).put("a", "")); var u = 0L
        trabajo.execute {
            val m = try { x { a, n, s -> val ms = System.currentTimeMillis(); if (ms - u > 120) { u = ms; avisar("avance", JSONObject().put("t", t).put("h", a).put("n", n).put("a", s)) } }; fin } catch (e: Boveda.Mala) { "El candado se cerró antes de terminar" } catch (e: Throwable) { if (e is java.io.IOException && e.message != null && !e.message!!.contains("/")) e.message!! else "No se pudo terminar" }
            app.trabajando = false; avisar("fin", m)
        }
    }

    private fun mini(m: Medio): ByteArray? = try { val g = Imagen.mini(this, m, 320); g?.let { ByteArrayOutputStream().also { s -> it.compress(Bitmap.CompressFormat.WEBP_LOSSY, 78, s) }.toByteArray() } } catch (e: Throwable) { null }

    /** Cifra, comprueba la copia y solo entonces pide borrar los originales. */
    private fun guardarEnCandado(a: Activity, l: List<MedioGaleria>, listo: (List<MedioGaleria>) -> Unit) {
        if (!b.abierta) return
        if (checkSelfPermission(Manifest.permission.ACCESS_MEDIA_LOCATION) != PackageManager.PERMISSION_GRANTED) { // sin él, Android quita la ubicación de la copia
            val s = "Falta permiso para copiar la foto con su ubicación. Acéptalo e intenta de nuevo."; avisar("fin", s); (a as? Visor)?.avisar(s); app.esperando = true; requestPermissions(arrayOf(Manifest.permission.ACCESS_MEDIA_LOCATION), 2); return
        }
        val t = l.sumOf { it.tam }; var h = 0L; val bien = ArrayList<MedioGaleria>(); var error: String? = null; app.trabajando = true; var ms = 0L
        trabajo.execute {
            for (m in l) try {
                val p = contentResolver.openFileDescriptor(MediaStore.setRequireOriginal(m.uri), "r")!!
                p.use { d -> FileInputStream(d.fileDescriptor).use { e -> b.guardar(e, d.statSize, mini(m), JSONObject().put("n", m.nombre).put("v", m.video).put("f", m.fecha).put("raw", m.raw)) { x -> val n = System.currentTimeMillis(); if (n - ms > 120) { ms = n; avisar("avance", JSONObject().put("t", "Guardando en el candado").put("h", h + x).put("n", t).put("a", m.nombre)) } } } }
                h += m.tam; bien.add(m)
            } catch (e: Throwable) { error = if (e is Boveda.Mala) "El candado se cerró antes de terminar" else e.message?.takeIf { !it.contains("/") } ?: "No se pudo guardar «${m.nombre}»"; break }
            app.trabajando = false
            runOnUiThread {
                avisar("candado", null)
                if (bien.isEmpty()) { avisar("fin", error ?: "No se guardó nada"); (a as? Visor)?.avisar(error ?: "No se guardó"); return@runOnUiThread }
                pedir(a, MediaStore.createDeleteRequest(contentResolver, bien.map { it.uri })) { si ->
                    avisar("fin", error ?: if (si) "En el candado: ${bien.size}" else "Guardado en el candado, pero los originales siguen en tu galería")
                    if (si) { listo(bien); leerGaleria() } else (a as? Visor)?.avisar("El original sigue en tu galería")
                }
            }
        }
    }

    /** Devuelve un archivo del candado a la galería y lo comprueba antes de quitarlo. */
    private fun sacar(id: String) {
        val f = b.ficha(id) ?: return; val v = f.optBoolean("v"); val n = f.getString("n")
        val mime = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(n.substringAfterLast('.', "").lowercase())?.takeIf { it.startsWith(if (v) "video/" else "image/") } ?: if (v) "video/mp4" else if (f.optBoolean("raw")) "image/x-adobe-dng" else "image/jpeg"
        val u = contentResolver.insert(if (v) MediaStore.Video.Media.getContentUri("external_primary") else MediaStore.Images.Media.getContentUri("external_primary"), ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, n); put(MediaStore.MediaColumns.MIME_TYPE, mime); put(MediaStore.MediaColumns.RELATIVE_PATH, (if (v) "Movies" else "Pictures") + "/PachiGalería/"); put(MediaStore.MediaColumns.DATE_TAKEN, f.optLong("f")); put(MediaStore.MediaColumns.IS_PENDING, 1) })!!
        try {
            b.lector(id).use { l -> contentResolver.openOutputStream(u)!!.use { l.pasar(it) }; if (contentResolver.openFileDescriptor(u, "r")!!.use { it.statSize } != l.tam) throw java.io.IOException("La copia quedó incompleta") }
            contentResolver.update(u, ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0) }, null, null); b.quitar(id)
        } catch (e: Throwable) { contentResolver.delete(u, null, null); throw e }
    }

    private fun compartir(a: Activity, l: List<MedioGaleria>) {
        val u = ArrayList(l.map { it.uri }); if (u.isEmpty()) return
        val i = Intent(if (u.size == 1) Intent.ACTION_SEND else Intent.ACTION_SEND_MULTIPLE).setType(if (l.all { !it.video }) "image/*" else if (l.all { it.video }) "video/*" else "*/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        if (u.size == 1) i.putExtra(Intent.EXTRA_STREAM, u[0]) else i.putParcelableArrayListExtra(Intent.EXTRA_STREAM, u); i.clipData = ClipData.newRawUri("", u[0]).apply { u.drop(1).forEach { addItem(ClipData.Item(it)) } }
        try { a.startActivity(Intent.createChooser(i, "Compartir")) } catch (e: Exception) { avisar("mensaje", "Son demasiados para compartir a la vez") }
    }
    private fun ids(s: String) = JSONArray(s).let { a -> (0 until a.length()).map { a.getString(it) } }
    private val fav get() = getSharedPreferences("favoritos", MODE_PRIVATE)

    inner class Mio : Puente() {
        @JavascriptInterface fun permiso() = this@Principal.permiso()
        @JavascriptInterface fun pedirPermiso() = runOnUiThread { requestPermissions(if (Build.VERSION.SDK_INT >= 34) arrayOf(Manifest.permission.READ_MEDIA_IMAGES, Manifest.permission.READ_MEDIA_VIDEO, "android.permission.READ_MEDIA_VISUAL_USER_SELECTED", Manifest.permission.ACCESS_MEDIA_LOCATION) else if (Build.VERSION.SDK_INT >= 33) arrayOf(Manifest.permission.READ_MEDIA_IMAGES, Manifest.permission.READ_MEDIA_VIDEO, Manifest.permission.ACCESS_MEDIA_LOCATION) else arrayOf(Manifest.permission.READ_EXTERNAL_STORAGE, Manifest.permission.ACCESS_MEDIA_LOCATION), 1) }
        @JavascriptInterface fun ajustesApp() = runOnUiThread { startActivity(Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null))) }
        @JavascriptInterface fun medios() = json
        @JavascriptInterface fun favoritos() = JSONArray(fav.all.keys).toString()
        @JavascriptInterface fun favorito(s: String, si: Boolean) { val e = fav.edit(); ids(s).forEach { if (si) e.putBoolean(it, true) else e.remove(it) }; e.apply() }
        @JavascriptInterface fun compartir(s: String) = runOnUiThread { compartir(this@Principal, ids(s).mapNotNull { todos[it] }) }
        @JavascriptInterface fun borrar(s: String) = runOnUiThread { pedir(this@Principal, MediaStore.createTrashRequest(contentResolver, ids(s).mapNotNull { todos[it]?.uri }, true)) { if (it) { avisar("mensaje", "En la papelera por 30 días"); leerGaleria() } } }
        @JavascriptInterface fun papelera() = hilo.execute { val a = JSONArray(); val m = HashMap<String, MedioGaleria>(); consultar(true) { g, f -> m[g.id] = g; a.put(f) }; basura = m; avisar("papelera", a) }
        @JavascriptInterface fun dePapelera(s: String, borrar: Boolean) = runOnUiThread { val u = ids(s).mapNotNull { basura[it]?.uri }; pedir(this@Principal, if (borrar) MediaStore.createDeleteRequest(contentResolver, u) else MediaStore.createTrashRequest(contentResolver, u, false)) { papelera(); if (it) leerGaleria() } }

        @JavascriptInterface fun ver(id: String, s: String) = runOnUiThread {
            val l = ids(s).mapNotNull { todos[it] }; if (l.isEmpty()) return@runOnUiThread; Sesion.secreta = false; Sesion.alVolver = { _, q, r, d -> volvio(q, r, d) }
            Sesion.acciones = { m -> listOf(Accion("f", "Favorito", if (fav.contains(m.id)) R.drawable.v_corazon_si else R.drawable.v_corazon), Accion("c", "Compartir", R.drawable.v_compartir), Accion("e", "Abrir con", R.drawable.v_abrir), Accion("k", "Candado", R.drawable.v_candado), Accion("b", "Borrar", R.drawable.v_borrar)) }
            Sesion.alTocar = { v, a, x -> val m = x as MedioGaleria; when (a) {
                "f" -> { favorito("[\"${m.id}\"]", !fav.contains(m.id)); fav.edit().commit(); v.mostrar(); avisar("favs", null) }
                "c" -> compartir(v, listOf(m))
                "e" -> try { v.startActivity(Intent.createChooser(Intent(Intent.ACTION_VIEW).setDataAndType(m.uri, contentResolver.getType(m.uri)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Abrir con")) } catch (e: Exception) {}
                "k" -> if (!b.abierta) v.avisar(if (b.existe) "Primero abre el candado en la pestaña Candado" else "Primero crea tu candado en la pestaña Candado") else { v.avisar("Guardando en el candado…"); guardarEnCandado(v, listOf(m)) { v.quitar(m) } }
                "b" -> pedir(v, MediaStore.createTrashRequest(contentResolver, listOf(m.uri), true)) { if (it) { v.quitar(m); leerGaleria() } } } }
            Sesion.abrir(this@Principal, l, l.indexOfFirst { it.id == id }.coerceAtLeast(0))
        }

        // ---------- candado ----------
        @JavascriptInterface fun estadoCandado(): String { val p = getSharedPreferences("intentos", MODE_PRIVATE); return JSONObject().put("existe", b.existe).put("abierto", b.abierta).put("espera", maxOf(0L, p.getLong("hasta", 0) - System.currentTimeMillis())).toString() }
        @JavascriptInterface fun listaCandado() = b.lista().toString()
        @JavascriptInterface fun secreto(s: Boolean) = runOnUiThread { if (s) window.addFlags(WindowManager.LayoutParams.FLAG_SECURE) else window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE) }
        private fun intentar(x: () -> Unit): Boolean {
            val p = getSharedPreferences("intentos", MODE_PRIVATE); if (p.getLong("hasta", 0) > System.currentTimeMillis()) return false
            return try { x(); p.edit().clear().commit(); true } catch (e: Boveda.Mala) { val n = p.getInt("n", 0) + 1; p.edit().putInt("n", n).putLong("hasta", if (n >= 5) System.currentTimeMillis() + (30_000L shl minOf(n - 5, 7)) else 0).commit(); false }
        }
        @JavascriptInterface fun crearCandado(c: String) = trabajo.execute { val r = try { b.crear(c) } catch (e: Exception) { null }; avisar("creado", r) }
        @JavascriptInterface fun abrirCandado(c: String) = trabajo.execute { avisar("abierto-c", try { intentar { b.abrir(c) } } catch (e: Exception) { avisar("mensaje", "El candado está dañado. Restaura un respaldo si tienes uno."); false }) }
        @JavascriptInterface fun recuperarCandado(r: String, c: String) = trabajo.execute { var n: String? = null; val si = intentar { n = b.recuperar(r, c) }; if (si) avisar("creado", n) else avisar("abierto-c", false) }
        @JavascriptInterface fun cambiarClave(v: String, n: String) = trabajo.execute { avisar("mensaje", if (intentar { b.cambiar(v, n) }) "Contraseña cambiada" else "La contraseña actual no es correcta") }
        @JavascriptInterface fun cerrarCandado() { b.cerrar(); avisar("cerrado", null) }
        @JavascriptInterface fun aCandado(s: String) = runOnUiThread { guardarEnCandado(this@Principal, ids(s).mapNotNull { todos[it] }) {} }
        @JavascriptInterface fun deCandado(s: String) { val l = ids(s); tarea("Sacando del candado", "De vuelta en tu galería: ${l.size}") { av -> try { for ((i, x) in l.withIndex()) { av(i.toLong(), l.size.toLong(), ""); sacar(x) } } finally { avisar("candado", null) } } }
        @JavascriptInterface fun borrarCandado(s: String) = trabajo.execute { try { ids(s).forEach { b.quitar(it) }; avisar("mensaje", "Borrado para siempre") } catch (e: Exception) { avisar("mensaje", "No se pudo borrar") }; avisar("candado", null) }
        @JavascriptInterface fun verCandado(id: String) = runOnUiThread {
            if (!b.abierta) return@runOnUiThread; val a = b.lista(); val l = (0 until a.length()).map { MedioCandado(b, a.getJSONObject(it)) }.sortedByDescending { it.fecha }
            Sesion.secreta = true; Sesion.alVolver = { _, _, _, _ -> }; Sesion.acciones = { listOf(Accion("s", "Sacar", R.drawable.v_sacar), Accion("b", "Borrar", R.drawable.v_borrar)) }
            Sesion.alTocar = { v, q, m -> if (q == "s") trabajo.execute { val si = try { sacar(m.id); true } catch (e: Throwable) { false }; runOnUiThread { if (si) { v.avisar("De vuelta en tu galería"); v.quitar(m) } else v.avisar("No se pudo sacar"); avisar("candado", null) } }
                else AlertDialog.Builder(v).setMessage("¿Borrar «${m.nombre}» para siempre? No hay otra copia.").setNegativeButton("Cancelar", null).setPositiveButton("Borrar") { _, _ -> trabajo.execute { try { b.quitar(m.id); runOnUiThread { v.quitar(m) } } catch (e: Exception) {}; avisar("candado", null) } }.show() }
            Sesion.abrir(this@Principal, l, l.indexOfFirst { it.id == id }.coerceAtLeast(0))
        }
        @JavascriptInterface fun respaldarCandado() = runOnUiThread { app.esperando = true; @Suppress("DEPRECATION") try { startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/zip").putExtra(Intent.EXTRA_TITLE, "candado-pachi.zip"), 92) } catch (e: Exception) { app.esperando = false } }
        @JavascriptInterface fun restaurarCandado() = runOnUiThread { app.esperando = true; @Suppress("DEPRECATION") try { startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 93) } catch (e: Exception) { app.esperando = false } }
        @JavascriptInterface fun destruirCandado() = trabajo.execute { b.destruir(); getSharedPreferences("intentos", MODE_PRIVATE).edit().clear().commit(); avisar("cerrado", null) }
    }
}
