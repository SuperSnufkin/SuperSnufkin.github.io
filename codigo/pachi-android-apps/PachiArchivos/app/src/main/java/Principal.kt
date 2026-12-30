package org.supersnufkin.pachiarchivos

import android.content.ClipData
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.pdf.PdfRenderer
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Environment
import android.os.ParcelFileDescriptor
import android.os.StatFs
import android.os.storage.StorageManager
import android.provider.Settings
import android.webkit.JavascriptInterface
import android.webkit.WebResourceResponse
import org.json.JSONArray
import org.json.JSONObject
import org.supersnufkin.pachi.comun.Base
import org.supersnufkin.pachi.comun.Estilo
import org.supersnufkin.pachi.medios.Accion
import org.supersnufkin.pachi.medios.Cruda
import org.supersnufkin.pachi.medios.Imagen
import org.supersnufkin.pachi.medios.Info
import org.supersnufkin.pachi.medios.MedioArchivo
import org.supersnufkin.pachi.medios.Minis
import org.supersnufkin.pachi.medios.Sesion
import java.io.File
import java.util.concurrent.Executors

class App : android.app.Application() { override fun onCreate() { super.onCreate(); Estilo.ocupado = { Tareas.vivas > 0 } } }

class Principal : Base() {
    private val lector = Executors.newFixedThreadPool(2)
    @Volatile private var busqueda = 0
    override fun puente() = Mio()
    override fun onCreate(b: android.os.Bundle?) { super.onCreate(b); Tareas.avisar = { t, d -> avisar(t, d) }; hilo.execute { Minis.recortar(this) } }
    override fun onResume() { super.onResume(); if (lista) avisar("volvi", Environment.isExternalStorageManager()) }
    override fun onDestroy() { Tareas.avisar = null; lector.shutdownNow(); super.onDestroy() }

    private fun raices(): List<Pair<File, String>> = getSystemService(StorageManager::class.java).storageVolumes.mapNotNull { v -> val d = v.directory; if (d == null || v.state != Environment.MEDIA_MOUNTED) null else d to if (v.isPrimary) "Teléfono" else v.getDescription(this) }
    private fun raizDe(f: File) = raices().map { it.first }.firstOrNull { Faena.dentro(f, it) } ?: Environment.getExternalStorageDirectory()
    private fun ficha(f: File, contar: Boolean) = JSONObject().put("n", f.name).put("r", f.path).put("m", f.lastModified()).also { j -> if (f.isDirectory) { j.put("d", true); if (contar) j.put("c", f.list()?.size ?: -1) } else j.put("t", f.length()) }
    private fun esFoto(n: String) = Tipo.mime(n).startsWith("image/") && !n.endsWith(".svg", true) || Cruda.es(n)
    private fun esVideo(n: String) = Tipo.mime(n).startsWith("video/")

    override fun servir(u: Uri): WebResourceResponse? {
        val f = File(u.getQueryParameter("r") ?: return null)
        return Minis.responder(this, "${f.path}|${f.lastModified()}|${f.length()}") {
            val m = Tipo.mime(f.name)
            when {
                esFoto(f.name) || esVideo(f.name) -> Imagen.mini(this, MedioArchivo(f, esVideo(f.name)), 256)
                m.startsWith("audio/") -> MediaMetadataRetriever().let { r -> try { r.setDataSource(f.path); r.embeddedPicture?.let { p -> BitmapFactory.decodeByteArray(p, 0, p.size, BitmapFactory.Options().apply { inSampleSize = 2 }) } } finally { r.release() } }
                m == "application/pdf" -> ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY).use { d -> PdfRenderer(d).use { p -> p.openPage(0).use { g -> val w = 256; val h = (w * g.height / g.width).coerceAtMost(512); Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888).also { it.eraseColor(-1); g.render(it, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY) } } } }
                m.endsWith("package-archive") -> packageManager.getPackageArchiveInfo(f.path, 0)?.applicationInfo?.let { a -> a.sourceDir = f.path; a.publicSourceDir = f.path; val i = a.loadIcon(packageManager); Bitmap.createBitmap(192, 192, Bitmap.Config.ARGB_8888).also { i.setBounds(0, 0, 192, 192); i.draw(Canvas(it)) } }
                else -> null
            }
        }
    }

    private fun afuera(f: File, elegir: Boolean) {
        val u = Prestar.uri(this, f); val i = Intent(Intent.ACTION_VIEW).setDataAndType(u, Tipo.mime(f.name)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        try { startActivity(if (elegir) Intent.createChooser(i, "Abrir con") else i) } catch (e: Exception) { avisar("mensaje", "No hay una app para abrir este archivo") }
    }
    private fun compartir(a: android.app.Activity, l: List<File>) {
        val u = ArrayList(l.filter { it.isFile }.map { Prestar.uri(this, it) }); if (u.isEmpty()) { avisar("mensaje", "Las carpetas no se comparten. Comprímelas primero."); return }
        val t = l.map { Tipo.mime(it.name) }.distinct(); val i = Intent(if (u.size == 1) Intent.ACTION_SEND else Intent.ACTION_SEND_MULTIPLE).setType(if (t.size == 1) t[0] else "*/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        if (u.size == 1) i.putExtra(Intent.EXTRA_STREAM, u[0]) else i.putParcelableArrayListExtra(Intent.EXTRA_STREAM, u)
        i.clipData = ClipData.newRawUri("", u[0]).apply { for (x in u.drop(1)) addItem(ClipData.Item(x)) }
        try { a.startActivity(Intent.createChooser(i, "Compartir")) } catch (e: Exception) { avisar("mensaje", "Son demasiados archivos para compartir a la vez") }
    }
    private fun lista(s: String): List<File> { val a = JSONArray(s); return (0 until a.length()).map { File(a.getString(it)) } }

    inner class Mio : Puente() {
        @JavascriptInterface fun permiso() = Environment.isExternalStorageManager()
        @JavascriptInterface fun pedirPermiso() = runOnUiThread { try { startActivity(Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, Uri.fromParts("package", packageName, null))) } catch (e: Exception) { startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION)) } }

        @JavascriptInterface fun inicio(): String {
            val v = JSONArray(); for ((f, n) in raices()) try { val s = StatFs(f.path); v.put(JSONObject().put("r", f.path).put("n", n).put("total", s.totalBytes).put("libre", s.availableBytes)) } catch (e: Exception) {}
            val r = Environment.getExternalStorageDirectory(); val c = JSONArray()
            for ((d, n) in listOf("DCIM" to "Cámara", "Pictures" to "Imágenes", "Movies" to "Videos", "Download" to "Descargas", "Documents" to "Documentos", "Music" to "Música", "Recordings" to "Grabaciones", "Android/media/com.whatsapp/WhatsApp/Media" to "WhatsApp")) File(r, d).let { if (it.isDirectory) c.put(JSONObject().put("r", it.path).put("n", n)) }
            return JSONObject().put("v", v).put("c", c).put("ocupada", Tareas.vivas > 0).toString()
        }
        @JavascriptInterface fun carpeta(r: String, q: Int) = lector.execute {
            val f = File(r); val l = f.listFiles(); val a = JSONArray(); val contar = (l?.size ?: 0) < 1500; l?.forEach { a.put(ficha(it, contar)) }
            avisar("carpeta", JSONObject().put("q", q).put("r", r).put("i", a).put("no", l == null))
        }
        @JavascriptInterface fun buscar(r: String, s: String, ocultos: Boolean, q: Int) {
            busqueda = q; val m = plano(s)
            lector.execute {
                val a = JSONArray(); val cola = ArrayDeque<File>(); cola.add(File(r)); var ult = System.currentTimeMillis()
                while (cola.isNotEmpty() && a.length() < 1000 && busqueda == q) { val d = cola.removeFirst()
                    for (f in d.listFiles() ?: continue) { if (f.name.startsWith(".") && !ocultos) continue; if (plano(f.name).contains(m)) a.put(ficha(f, false)); if (f.isDirectory) cola.add(f) }
                    if (a.length() > 0 && System.currentTimeMillis() - ult > 600) { ult = System.currentTimeMillis(); avisar("hallado", JSONObject().put("q", q).put("i", JSONArray(a.toString())).put("sigue", true)) } }
                if (busqueda == q) avisar("hallado", JSONObject().put("q", q).put("i", a))
            }
        }
        private fun plano(s: String) = java.text.Normalizer.normalize(s, java.text.Normalizer.Form.NFD).replace(Regex("\\p{M}"), "").lowercase()

        @JavascriptInterface fun crear(dir: String, n: String): String { if (!Faena.nombreValido(n)) return "Ese nombre no se puede usar"; val f = File(dir, n); return if (f.exists()) "Ya existe algo con ese nombre" else if (f.mkdir()) "" else "Android no deja crear carpetas aquí" }
        @JavascriptInterface fun renombrar(r: String, n: String): String {
            if (!Faena.nombreValido(n)) return "Ese nombre no se puede usar"; val f = File(r); val a = File(f.parentFile, n)
            if (a.exists() && !a.canonicalPath.equals(f.canonicalPath, true)) return "Ya existe algo con ese nombre"
            if (!f.renameTo(a)) return "No se pudo cambiar el nombre"
            android.media.MediaScannerConnection.scanFile(applicationContext, arrayOf(f.path, a.path), null, null); return ""
        }
        @JavascriptInterface fun hacer(tipo: String, rutas: String, destino: String) {
            val l = lista(rutas); val d = File(destino); val n = if (l.size == 1) "«${l[0].name}»" else "${l.size} elementos"; val c = this@Principal
            when (tipo) {
                "copiar" -> Tareas.hacer(c, "Copiando $n", "Copia lista") { it.copiar(l, d) }
                "mover" -> Tareas.hacer(c, "Moviendo $n", "Listo, ya está en ${d.name}") { it.mover(l, d) }
                "tirar" -> Tareas.hacer(c, "Enviando $n a la papelera", "En la papelera") { f -> l.groupBy { raizDe(it) }.forEach { (r, x) -> f.tirar(x, r, System.currentTimeMillis()) } }
                "borrar" -> Tareas.hacer(c, "Borrando $n", "Borrado") { it.borrar(l) }
                "comprimir" -> Tareas.hacer(c, "Comprimiendo $n", "ZIP creado: ${d.name}") { it.comprimir(l, Faena.libre(d.parentFile!!, d.name)) }
                "extraer" -> { val a = Faena.libre(d, l[0].name.substringBeforeLast('.').ifEmpty { "zip" }, true); Tareas.hacer(c, "Extrayendo $n", "Extraído en ${a.name}") { it.extraer(l[0], a) } }
            }
        }
        @JavascriptInterface fun alto() { Tareas.alto = true }
        @JavascriptInterface fun papelera() = lector.execute { val a = JSONArray(); val f = Faena({ _, _, _ -> }, { false }); for ((r, _) in raices()) { val l = f.lista(r); for (i in 0 until l.length()) a.put(l.getJSONObject(i).put("raiz", r.path)) }; avisar("papelera", a) }
        @JavascriptInterface fun dePapelera(accion: String, ids: String) {
            val s = JSONArray(ids).let { a -> (0 until a.length()).map { a.getString(it) }.toSet() }
            if (accion == "restaurar") Tareas.hacer(this@Principal, "Restaurando", "Restaurado en su lugar") { f -> raices().forEach { f.restaurar(s, it.first) } } else Tareas.hacer(this@Principal, "Vaciando papelera", "Borrado para siempre") { f -> raices().forEach { f.vaciar(s, it.first) } }
        }
        @JavascriptInterface fun zip(r: String) = lector.execute { try { avisar("zip", JSONObject().put("r", r).put("i", Faena({ _, _, _ -> }, { false }).contenido(File(r)))) } catch (e: Exception) { avisar("mensaje", e.message ?: "No se pudo abrir el ZIP") } }
        @JavascriptInterface fun detalles(rutas: String) = lector.execute {
            val l = lista(rutas); val a = JSONArray(); fun p(k: String, v: String) { a.put(JSONArray().put(k).put(v)) }
            if (l.size == 1 && (esFoto(l[0].name) || esVideo(l[0].name)) && l[0].isFile) for ((k, v) in try { Info.filas(this@Principal, MedioArchivo(l[0], esVideo(l[0].name))) } catch (e: Throwable) { emptyList() }) p(k, v)
            else { var n = 0; var c = 0; var s = 0L; fun ir(f: File) { if (f.isDirectory) { c++; f.listFiles()?.forEach { ir(it) } } else { n++; s += f.length() } }; l.forEach { ir(it) }
                if (l.size == 1) { val f = l[0]; p("Nombre", f.name); p("Carpeta", f.parent ?: ""); if (f.isFile) p("Tipo", Tipo.mime(f.name)); p("Modificado", Info.fecha(f.lastModified())) }
                p("Tamaño", Info.peso(s)); if (l.size > 1 || l[0].isDirectory) p("Contiene", "$n archivos" + if (c > 1) " en $c carpetas" else "") }
            avisar("detalles", a)
        }
        /** Abre una foto o video en el visor, con lo demás de la misma lista para pasar de una a otra. */
        @JavascriptInterface fun ver(r: String, rutas: String) = runOnUiThread {
            val l = lista(rutas).map { MedioArchivo(it, esVideo(it.name)) }
            Sesion.secreta = false; Sesion.alVolver = { _, _, _, _ -> }
            Sesion.acciones = { listOf(Accion("c", "Compartir", R.drawable.v_compartir), Accion("a", "Abrir con", R.drawable.v_abrir), Accion("b", "Borrar", R.drawable.v_borrar)) }
            Sesion.alTocar = { v, a, m -> val f = (m as MedioArchivo).f; when (a) { "c" -> compartir(v, listOf(f)); "a" -> v.startActivity(Intent.createChooser(Intent(Intent.ACTION_VIEW).setDataAndType(Prestar.uri(this@Principal, f), Tipo.mime(f.name)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Abrir con"))
                "b" -> android.app.AlertDialog.Builder(v).setMessage("¿Enviar «${f.name}» a la papelera?").setNegativeButton("Cancelar", null).setPositiveButton("Enviar") { _, _ -> try { Faena({ _, _, _ -> }, { false }).tirar(listOf(f), raizDe(f), System.currentTimeMillis()); android.media.MediaScannerConnection.scanFile(applicationContext, arrayOf(f.path), null, null); v.quitar(m) } catch (e: Exception) { v.avisar("No se pudo borrar") } }.show() } }
            Sesion.abrir(this@Principal, l, l.indexOfFirst { it.f.path == r }.coerceAtLeast(0))
        }
        @JavascriptInterface fun abrirArchivo(r: String, elegir: Boolean) = runOnUiThread { afuera(File(r), elegir) }
        @JavascriptInterface fun compartir(rutas: String) = runOnUiThread { compartir(this@Principal, lista(rutas)) }
    }
}
