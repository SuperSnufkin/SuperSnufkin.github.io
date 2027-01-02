package org.supersnufkin.pachimicroos

import android.app.Application
import android.content.Context
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.Looper
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.Locale
import java.util.concurrent.Executors

/** La app y lo que todas sus partes comparten. */
class Pachi : Application(), androidx.work.Configuration.Provider {
    // Si el reloj despertó a la app antes de desbloquear, el arranque normal de WorkManager no ocurre: así se prepara al usarlo.
    override val workManagerConfiguration get() = androidx.work.Configuration.Builder().build()
    override fun onCreate() {
        super.onCreate()
        app = this
        // Antes de desbloquear el teléfono solo existe lo del reloj.
        if (getSystemService(android.os.UserManager::class.java).isUserUnlocked) fondo.execute {
            val ya = System.currentTimeMillis()
            File(cacheDir, "tmp").listFiles()?.forEach { if (ya - it.lastModified() > 2 * 86400_000L) it.deleteRecursively() }
            try { Archiva.caduca() } catch (e: Exception) {}
        }
    }
    override fun onTrimMemory(n: Int) { super.onTrimMemory(n); if (n >= TRIM_MEMORY_RUNNING_LOW) { Dicta.suelta(); Fotos.suelta() } }

    companion object {
        lateinit var app: Pachi
        /** Trabajo que no dibuja. */
        val fondo = Executors.newCachedThreadPool { r -> Thread(r, "pachi").apply { priority = Thread.NORM_PRIORITY - 1 } }!!
        val ui = Handler(Looper.getMainLooper())
        val raiz: File get() = @Suppress("DEPRECATION") Environment.getExternalStorageDirectory()
        val ES: Locale = Locale("es", "MX")
        /** La pantalla viva, si la hay. Los avisos que no tienen a quién llegar se pierden sin más. */
        @Volatile var pantalla: Principal? = null
        fun evento(n: String, v: Any?) { pantalla?.evento(n, v) }
    }
}

fun enUi(f: () -> Unit) { if (Looper.myLooper() == Looper.getMainLooper()) f() else Pachi.ui.post(f) }
fun jo(vararg p: Pair<String, Any?>) = JSONObject().apply { for ((k, v) in p) if (v != null) put(k, v) }
fun <T> ja(l: Iterable<T>) = JSONArray().apply { for (x in l) put(x) }
fun JSONArray.objs(): List<JSONObject> = (0 until length()).mapNotNull { optJSONObject(it) }
fun JSONArray.txts(): List<String> = (0 until length()).map { optString(it) }
fun JSONObject.llaves(): List<String> = keys().asSequence().toList()
/** El texto, o null si falta o está vacío. */
fun JSONObject.txt(k: String): String? = if (isNull(k)) null else optString(k).ifEmpty { null }
val api30 get() = Build.VERSION.SDK_INT >= 30
val api33 get() = Build.VERSION.SDK_INT >= 33
class Aviso(m: String) : Exception(m)
fun falla(m: String): Nothing = throw Aviso(m)

/** Datos de la interfaz (un JSON por nombre) y documentos (textos, código, dibujos…). Se escriben enteros o no se escriben. */
object Datos {
    private val c get() = Pachi.app
    private val dir by lazy { File(c.filesDir, "datos").apply { mkdirs() } }
    val doc by lazy { File(c.filesDir, "doc").apply { mkdirs(); for (d in CARPETAS) File(this, d).mkdirs() } }
    val CARPETAS = listOf("textos", "codigo", "dibujos", "banda", "rss", "juegos")
    val tmp get() = File(c.cacheDir, "tmp").apply { mkdirs() }

    fun escribe(f: File, b: ByteArray) {
        f.parentFile?.mkdirs()
        val t = File(f.parentFile, "." + f.name + ".parte")
        t.outputStream().use { it.write(b); it.fd.sync() }
        if (!t.renameTo(f)) { t.delete(); throw java.io.IOException("No se pudo guardar ${f.name}") }
    }
    private fun de(n: String): File { require(Regex("[\\w-]{1,60}").matches(n)); return File(dir, "$n.json") }
    @Synchronized fun lee(n: String): String = de(n).let { if (it.exists()) it.readText() else "" }
    @Synchronized fun guarda(n: String, t: String) = escribe(de(n), t.toByteArray())
    fun obj(n: String): JSONObject = try { JSONObject(lee(n)) } catch (e: Exception) { JSONObject() }
    fun lista(n: String): JSONArray = try { JSONArray(lee(n)) } catch (e: Exception) { JSONArray() }
    /** Cambia un objeto guardado sin que nadie más escriba en medio. */
    @Synchronized fun cambia(n: String, f: (JSONObject) -> Unit) { val o = obj(n); f(o); guarda(n, o.toString()) }
    @Synchronized fun cambiaLista(n: String, f: (JSONArray) -> JSONArray?) { f(lista(n))?.let { guarda(n, it.toString()) } }

    /** Un documento de la app; nunca sale de su carpeta. */
    fun doc(r: String): File {
        val f = File(doc, r).canonicalFile
        require(f.path.startsWith(doc.canonicalPath + "/") && r.substringBefore('/') in CARPETAS) { "ruta no válida" }
        return f
    }
    fun listaDoc(d: String): JSONArray {
        val b = doc("$d/x").parentFile!!; val o = JSONArray()
        b.walkTopDown().onEnter { it == b || !it.name.startsWith(".") }.filter { it.isFile && !it.name.startsWith(".") }.forEach { o.put(jo("n" to it.relativeTo(b).path, "t" to it.lastModified(), "b" to it.length())) }
        return o
    }
    /** Temporal con nombre único que conserva la extensión. */
    fun nuevoTmp(n: String): File {
        val l = n.replace(Regex("[^\\w.\\- áéíóúñÁÉÍÓÚÑ]"), "_").takeLast(80)
        return File(tmp, System.nanoTime().toString(36) + "-" + l)
    }
    fun tmpDe(n: String): File { val f = File(tmp, n); require(f.canonicalFile.parentFile == tmp.canonicalFile) { "ruta no válida" }; return f }
    fun prefs(n: String) = c.getSharedPreferences(n, Context.MODE_PRIVATE)!!
}

/** Volumen y botones de audífonos: la página se los traga, así que se le dejan directo al teléfono. */
fun delSistema(e: android.view.KeyEvent) = when (e.keyCode) { android.view.KeyEvent.KEYCODE_VOLUME_UP, android.view.KeyEvent.KEYCODE_VOLUME_DOWN, android.view.KeyEvent.KEYCODE_VOLUME_MUTE, android.view.KeyEvent.KEYCODE_HEADSETHOOK -> true; else -> android.view.KeyEvent.isMediaSessionKey(e.keyCode) }
