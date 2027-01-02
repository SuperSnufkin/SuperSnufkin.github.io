package org.supersnufkin.pachimicroos

import android.content.Intent
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.graphics.pdf.PdfRenderer
import android.media.MediaMetadataRetriever
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.Environment
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import android.util.Size
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream

/** Los archivos del teléfono. Las rutas de la interfaz son relativas a la memoria: "Download/mapa.pdf". */
object Archiva {
    private val c get() = Pachi.app
    private val PAPELERA get() = File(Pachi.raiz, ".papelera-pachi")
    fun puede() = if (api30) Environment.isExternalStorageManager() else c.checkSelfPermission(android.Manifest.permission.WRITE_EXTERNAL_STORAGE) == 0
    fun de(r: String): File { val f = File(Pachi.raiz, r).canonicalFile; val b = Pachi.raiz.canonicalPath; require(f.path == b || f.path.startsWith("$b/")) { "ruta no válida" }; return f }
    private fun rel(f: File) = f.path.removePrefix(Pachi.raiz.canonicalPath).trimStart('/')
    private fun exige() { if (!puede()) falla("Falta el permiso de archivos") }
    private fun limpio(n: String) = n.trim().also { if (it.isEmpty() || it == "." || it == ".." || it.contains('/') || it.contains('\u0000')) falla("Ese nombre no se puede usar") }
    private fun avisa(vararg f: File) = MediaScannerConnection.scanFile(c, f.map { it.path }.toTypedArray(), null, null)
    fun libre(d: File, n: String): File { var f = File(d, n); if (!f.exists()) return f; val a = n.substringBeforeLast('.', n); val e = n.substring(a.length); var i = 2; while (f.exists()) f = File(d, "$a ($i)$e".also { i++ }); return f }

    fun lista(a: JSONObject): JSONObject {
        exige(); val d = de(a.optString("ruta")); val oc = a.optBoolean("ocultos")
        val l = d.listFiles() ?: falla(if (d.exists()) "Android no deja ver esta carpeta" else "Esa carpeta ya no está")
        return jo("ls" to ja(l.filter { (oc || !it.name.startsWith(".")) && it.name != ".papelera-pachi" }.map { f -> if (f.isDirectory) jo("n" to f.name, "dir" to 1, "t" to f.lastModified(), "c" to (f.list()?.size ?: 0)) else jo("n" to f.name, "t" to f.lastModified(), "b" to f.length()) }))
    }

    fun haz(p: Principal, a: JSONObject): Any? {
        exige(); val rs = { a.getJSONArray("rs").txts().map(::de) }
        return when (a.getString("o")) {
            "texto" -> { val f = de(a.getString("r")); if (f.length() > 20_000_000) falla("Es muy grande para abrirlo como texto"); jo("t" to deBytes(f.readBytes())) }
            "pon_texto" -> { val f = de(a.getString("r")); if (a.optInt("nuevo") != 0 && f.exists()) falla("Ya hay uno con ese nombre"); Datos.escribe(f, a.getString("t").toByteArray()); avisa(f); 1 }
            "carpeta" -> { val f = de(a.getString("r")); limpio(f.name); if (f.exists()) falla("Ya hay una con ese nombre"); if (!f.mkdirs()) falla("No se pudo crear"); 1 }
            "nombre" -> { val f = de(a.getString("r")); val g = File(f.parentFile, limpio(a.getString("n"))); if (g.exists() && !g.name.equals(f.name, true)) falla("Ya hay uno con ese nombre"); if (!f.renameTo(g)) falla("No se pudo cambiar el nombre"); avisa(f, g); 1 }
            "copia" -> { val d = de(a.optString("a")); for (f in rs()) { if (d.path == f.path || d.path.startsWith(f.path + "/")) falla("No se puede copiar una carpeta dentro de sí misma"); val g = libre(d, f.name); if (!f.copyRecursively(g)) falla("No se pudo copiar"); g.walkTopDown().filter { it.isFile }.take(500).toList().let { avisa(*it.toTypedArray()) } }; 1 }
            "mueve" -> { val d = de(a.optString("a")); for (f in rs()) { if (d.path == f.path || d.path.startsWith(f.path + "/")) falla("No se puede mover una carpeta dentro de sí misma"); if (f.parentFile == d) continue; val g = libre(d, f.name); if (!f.renameTo(g)) { if (!f.copyRecursively(g)) falla("No se pudo mover"); f.deleteRecursively() }; avisa(f, g) }; 1 }
            "borra" -> { rs().forEach(::aPapelera); 1 }
            "papelera" -> lee().also { l -> l.sortByDescending { it.getLong("t") } }.let { ja(it) }
            "restaura" -> { val l = lee().sortedByDescending { it.getLong("t") }; (if (a.has("id")) l.filter { it.getString("id") == a.getString("id") } else l.take(a.optInt("n", 1))).forEach { x -> val f = File(File(PAPELERA, x.getString("id")), x.getString("n")); val d = de(x.optString("de")).apply { mkdirs() }; val g = libre(d, f.name); if (!f.renameTo(g)) falla("No se pudo restaurar"); File(PAPELERA, x.getString("id")).deleteRecursively(); avisa(g) }; 1 }
            "vacia" -> { PAPELERA.listFiles()?.forEach { it.deleteRecursively() }; 1 }
            "zip" -> { zip(rs(), libre(de(a.optString("a")), limpio(a.getString("n")).removeSuffix(".zip") + ".zip")); 1 }
            "unzip" -> { unzip(de(a.getString("r"))); 1 }
            "abre" -> { val f = de(a.getString("r")); p.lanza(Intent.createChooser(Intent(Intent.ACTION_VIEW).setDataAndType(Fotos.de(f), Sirve.tipo(f.name)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), null)); 1 }
            "info" -> { val f = de(a.getString("r")); if (f.isFile) jo("b" to f.length()) else { var b = 0L; var n = 0; f.walkTopDown().filter { it.isFile }.forEach { b += it.length(); n++ }; jo("b" to b, "c" to n) } }
            "busca" -> busca(a.getString("q"), de(a.optString("r")))
            "grandes" -> ja(todos(Pachi.raiz).filter { it.isFile }.sortedByDescending { it.length() }.take(40).map { jo("n" to it.name, "r" to rel(it), "b" to it.length()) }.toList())
            else -> falla("orden desconocida")
        }
    }
    private fun todos(d: File) = d.walkTopDown().onEnter { it == d || !it.name.startsWith(".") && it.path != File(Pachi.raiz, "Android").path }
    private fun plano(s: String) = java.text.Normalizer.normalize(s.lowercase(), java.text.Normalizer.Form.NFD).replace(Regex("\\p{M}"), "")
    private fun busca(q0: String, d: File): JSONArray { val q = plano(q0); val fin = System.currentTimeMillis() + 6000; return ja(todos(d).filter { it != d && !it.name.startsWith(".") && plano(it.name).contains(q) }.takeWhile { System.currentTimeMillis() < fin }.take(120).map { jo("n" to it.name, "r" to rel(it), "b" to it.length(), "dir" to if (it.isDirectory) 1 else null) }.toList()) }

    /** Texto de un archivo sea cual sea su codificación. */
    fun deBytes(b: ByteArray, cs: String? = null): String {
        if (cs != null) try { return String(b, charset(cs)) } catch (e: Exception) {}
        if (b.size > 1 && b[0] == 0xFF.toByte() && b[1] == 0xFE.toByte()) return String(b, 2, b.size - 2, Charsets.UTF_16LE)
        if (b.size > 1 && b[0] == 0xFE.toByte() && b[1] == 0xFF.toByte()) return String(b, 2, b.size - 2, Charsets.UTF_16BE)
        return try { Charsets.UTF_8.newDecoder().decode(java.nio.ByteBuffer.wrap(b)).toString().removePrefix("\uFEFF") } catch (e: java.nio.charset.CharacterCodingException) { String(b, charset("windows-1252")) }
    }

    // ---- papelera: la carpeta lleva el identificador y una nota con el sitio de donde salió
    private fun lee(): MutableList<JSONObject> = (PAPELERA.listFiles() ?: emptyArray()).mapNotNull { d -> try { JSONObject(File(d, ".nota").readText()).put("id", d.name) } catch (e: Exception) { null } }.toMutableList()
    private fun aPapelera(f: File) {
        if (!f.exists()) return
        if (f.path == Pachi.raiz.canonicalPath) falla("Eso no se puede borrar")
        val d = File(PAPELERA, System.nanoTime().toString(36)).apply { mkdirs() }; File(PAPELERA, ".nomedia").createNewFile()
        File(d, ".nota").writeText(jo("n" to f.name, "de" to rel(f.parentFile!!), "t" to System.currentTimeMillis()).toString())
        if (!f.renameTo(File(d, f.name))) { d.deleteRecursively(); falla("No se pudo borrar ${f.name}") }
        avisa(f)
    }
    fun caduca() { if (!puede()) return; val t = System.currentTimeMillis() - 30 * 86400_000L; lee().filter { it.getLong("t") < t }.forEach { File(PAPELERA, it.getString("id")).deleteRecursively() } }

    private fun zip(l: List<File>, z: File) {
        try { ZipOutputStream(z.outputStream().buffered(1 shl 17)).use { o -> for (f in l) f.walkTopDown().filter { it.path != z.path }.forEach { x -> val n = x.relativeTo(f.parentFile!!).path; if (x.isDirectory) o.putNextEntry(ZipEntry("$n/")) else { o.putNextEntry(ZipEntry(n).apply { time = x.lastModified() }); x.inputStream().use { it.copyTo(o, 1 shl 17) } }; o.closeEntry() } } } catch (e: Exception) { z.delete(); throw e }
        avisa(z)
    }
    private fun unzip(f: File) {
        val d = libre(f.parentFile!!, f.nameWithoutExtension).apply { mkdirs() }; val b = d.canonicalPath + "/"
        ZipFile(f).use { z -> for (e in z.entries()) { val g = File(d, e.name.replace('\\', '/')).canonicalFile; if (!(g.path + "/").startsWith(b)) falla("Ese .zip tiene rutas peligrosas"); if (e.isDirectory) g.mkdirs() else { g.parentFile?.mkdirs(); z.getInputStream(e).use { i -> g.outputStream().use { i.copyTo(it, 1 shl 17) } } } } }
        avisa(d)
    }

    /** Miniatura de cualquier archivo que se pueda ver. Se guarda para la próxima vez. */
    fun mini(r: String): ByteArray? {
        val f = de(r); val t = Sirve.tipo(f.name); val k = File(File(c.cacheDir, "minis").apply { mkdirs() }, (f.path + f.lastModified() + f.length()).hashCode().toUInt().toString(36) + f.length().toString(36))
        if (k.exists()) return k.readBytes()
        val b: Bitmap? = try { when {
            t.startsWith("image/") -> Fotos.decodifica(ImageDecoder.createSource(f), 360)
            t.startsWith("video/") -> android.media.ThumbnailUtils.createVideoThumbnail(f, Size(360, 360), null)
            t.startsWith("audio/") -> MediaMetadataRetriever().let { m -> try { m.setDataSource(f.path); m.embeddedPicture?.let { Fotos.decodifica(ImageDecoder.createSource(java.nio.ByteBuffer.wrap(it)), 360) } } finally { m.release() } }
            t == "application/pdf" -> ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY).use { PdfRenderer(it).use { d -> d.openPage(0).use { p -> Bitmap.createBitmap(300, 300 * p.height / maxOf(1, p.width), Bitmap.Config.ARGB_8888).also { b -> b.eraseColor(-1); p.render(b, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY) } } } }
            else -> null } } catch (e: Exception) { null }
        return b?.let { Fotos.jpeg(it, 80).also { j -> k.writeBytes(j) } }
    }

    fun espacio(): JSONObject { val s = c.getSystemService(android.app.usage.StorageStatsManager::class.java); val u = android.os.storage.StorageManager.UUID_DEFAULT; return jo("tot" to s.getTotalBytes(u), "lib" to s.getFreeBytes(u)) }

    /** PDF y libros de todo el teléfono; textos solo de Documentos y Descargas. */
    fun libros(): JSONArray {
        exige(); val o = JSONArray(); val fin = System.currentTimeMillis() + 8000
        for (f in todos(Pachi.raiz)) { if (System.currentTimeMillis() > fin) break; if (!f.isFile || f.length() < 50) continue
            val e = f.extension.lowercase(); val r = rel(f)
            if (e in setOf("pdf", "epub", "cbz") || e in setOf("txt", "md") && (r.startsWith("Documents/") || r.startsWith("Download/") || r.startsWith("Books/"))) o.put(jo("r" to r, "n" to f.name, "e" to e, "b" to f.length(), "t" to f.lastModified())) }
        return o
    }

    fun nombreDe(u: Uri): Pair<String, Long> {
        try { c.contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)?.use { if (it.moveToFirst()) return (it.getString(0) ?: "archivo").substringAfterLast('/') to it.getLong(1) } } catch (e: Exception) {}
        return (u.lastPathSegment ?: "archivo").substringAfterLast('/') to -1L
    }
    /** Guarda en Descargas con un nombre libre. */
    fun aDescargas(n: String, tipo: String, f: (java.io.OutputStream) -> Unit): Uri = Fotos.escribeEn(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, n, tipo, "Download", f)
}

/** La terminal: una consola de Android de verdad, con los permisos de esta app. */
object Term {
    private var fd = -1; private var pid = 0
    fun haz(a: JSONObject): Any? = when (a.getString("o")) {
        "abre" -> { cierra(); val casa = File(Pachi.app.filesDir, "casa").apply { mkdirs() }; val dir = if (Archiva.puede()) Pachi.raiz.path else casa.path
            val r = Nativo.ptyAbre("/system/bin/sh", dir, arrayOf("HOME=$casa", "TERM=xterm-256color", "LANG=es_MX.UTF-8", "PATH=/system/bin:/system/xbin:/product/bin:/vendor/bin", "TMPDIR=${Pachi.app.cacheDir}", "EXTERNAL_STORAGE=${Pachi.raiz}", "ANDROID_ROOT=/system", "ANDROID_DATA=/data", "PS1=\$(d=\${PWD#$dir}; echo \"\u001b[32m~\${d:-/}\u001b[0m \")\$ "), a.optInt("cols", 80), a.optInt("filas", 24)) ?: falla("No se pudo abrir la consola")
            fd = r[0]; pid = r[1]; val f = fd
            Thread({ val b = ByteArray(1 shl 15); while (true) { val n = Nativo.ptyLee(f, b); if (n <= 0) break; Pachi.evento("term", jo("b" to android.util.Base64.encodeToString(b, 0, n, android.util.Base64.NO_WRAP))) }; if (fd == f) { fd = -1; Pachi.evento("term", jo("fin" to 1)) }; Nativo.ptyCierra(f, 0) }, "term").start(); 1 }
        "escribe" -> { if (fd >= 0) Nativo.ptyEscribe(fd, a.getString("t").toByteArray()); 1 }
        "tam" -> { if (fd >= 0) Nativo.ptyTam(fd, a.getInt("cols"), a.getInt("filas")); 1 }
        "cierra" -> { cierra(); 1 }
        else -> null
    }
    /** Termina la consola; el hilo que lee cierra el canal. */
    fun cierra() { val p = pid; fd = -1; pid = 0; if (p > 0) Nativo.ptyCierra(-1, p) }
}
