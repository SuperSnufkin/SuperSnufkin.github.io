package org.supersnufkin.pachimicroos

import android.net.Uri
import android.webkit.MimeTypeMap
import android.webkit.WebResourceResponse
import java.io.ByteArrayInputStream
import java.io.File
import java.io.FileInputStream
import java.io.InputStream
import java.util.concurrent.LinkedBlockingQueue

/** El «servidor» de la interfaz: todo sale del propio teléfono, sin abrir ningún puerto. */
object Sirve {
    const val CASA = "pachi.local"
    const val CASA_CODIGO = "codigo.pachi.local"
    private val TIPOS = mapOf("js" to "text/javascript", "mjs" to "text/javascript", "wasm" to "application/wasm", "json" to "application/json", "html" to "text/html", "htm" to "text/html", "css" to "text/css", "svg" to "image/svg+xml", "woff2" to "font/woff2", "ttf" to "font/ttf", "png" to "image/png", "jpg" to "image/jpeg", "jpeg" to "image/jpeg", "webp" to "image/webp", "gif" to "image/gif", "avif" to "image/avif", "heic" to "image/heic", "md" to "text/markdown", "txt" to "text/plain", "py" to "text/plain", "srt" to "text/plain", "xml" to "text/xml", "pdf" to "application/pdf", "epub" to "application/epub+zip", "ora" to "image/openraster", "kra" to "application/x-krita", "cbz" to "application/vnd.comicbook+zip", "zip" to "application/zip", "mp4" to "video/mp4", "mkv" to "video/x-matroska", "webm" to "video/webm", "mov" to "video/quicktime", "mp3" to "audio/mpeg", "m4a" to "audio/mp4", "ogg" to "audio/ogg", "opus" to "audio/ogg", "flac" to "audio/flac", "wav" to "audio/wav", "mid" to "audio/midi", "apk" to "application/vnd.android.package-archive")
    fun tipo(n: String): String { val e = n.substringAfterLast('.', "").lowercase(); return TIPOS[e] ?: MimeTypeMap.getSingleton().getMimeTypeFromExtension(e) ?: "application/octet-stream" }

    private fun r(cod: Int, t: String, i: InputStream?, cab: Map<String, String> = emptyMap()) =
        WebResourceResponse(t, if (t.startsWith("text/") || t.endsWith("json")) "utf-8" else null, cod, when (cod) { 200 -> "OK"; 206 -> "Partial Content"; 416 -> "Range"; else -> "No" }, cab, i ?: ByteArrayInputStream(ByteArray(0)))
    private val no get() = r(404, "text/plain", null)
    private fun img(b: ByteArray?, t: String = "image/jpeg") = if (b == null) no else r(200, t, ByteArrayInputStream(b), mapOf("Cache-Control" to "max-age=600"))

    fun da(u: Uri, cab: Map<String, String>, entradas: LinkedBlockingQueue<String>): WebResourceResponse = try {
        val p = u.path.orEmpty().trimStart('/'); val a = p.substringBefore('/'); val b = p.substringAfter('/', "")
        when (a) {
            "ui", "libs", "ensayo" -> r(200, tipo(p), Pachi.app.assets.open(p), mapOf("Cache-Control" to "no-cache"))
            "mini" -> img(Fotos.mini(b.toLong(), if (u.query == "g") 640 else 320))
            "foto" -> Fotos.grande(b.toLong(), u.query == "o").let { (x, t) -> if (x == null) no else r(200, t, x, mapOf("Cache-Control" to "max-age=60")) }
            "minir" -> img(Archiva.mini(u.getQueryParameter("ruta").orEmpty()))
            "arte" -> img(Musica.arte(b, if (u.query == "g") 900 else 260))
            "audio" -> if (b.startsWith("g/")) archivo(Graba.de(b.substring(2)), cab) else r(200, "audio/*", Pachi.app.contentResolver.openInputStream(Musica.uri(b.toLong())))
            "tmp" -> archivo(Datos.tmpDe(b), cab)
            "datos" -> archivo(Datos.doc(b), cab)
            "archivo" -> archivo(Archiva.de(u.getQueryParameter("ruta").orEmpty()), cab)
            "entrada" -> r(200, "text/plain", ByteArrayInputStream(entradas.take().toByteArray()), mapOf("Cache-Control" to "no-store")) // espera a que la persona escriba
            else -> no
        }
    } catch (e: InterruptedException) { no } catch (e: Exception) { if (e !is java.io.FileNotFoundException) android.util.Log.w("pachi", "sirve ${u.path}", e); no }

    /** Las páginas de PachiCode, en su propio sitio para que no toquen la interfaz. */
    fun codigo(u: Uri): WebResourceResponse = try { val f = Datos.doc("codigo/" + u.path.orEmpty().trimStart('/')); archivo(if (f.isDirectory) File(f, "index.html") else f, emptyMap()) } catch (e: Exception) { no }

    fun archivo(f: File, cab: Map<String, String>): WebResourceResponse {
        if (!f.isFile) return no
        val n = f.length(); val t = tipo(f.name)
        val m = Regex("bytes=(\\d+)-(\\d*)").matchEntire(cab.entries.firstOrNull { it.key.equals("range", true) }?.value.orEmpty())
        if (m == null) return r(200, t, FileInputStream(f), mapOf("Accept-Ranges" to "bytes", "Content-Length" to "$n", "Cache-Control" to "no-store"))
        val a = m.groupValues[1].toLong(); val z = m.groupValues[2].toLongOrNull()?.coerceAtMost(n - 1) ?: (n - 1)
        if (a > z) return r(416, t, null, mapOf("Content-Range" to "bytes */$n"))
        val i = FileInputStream(f); i.channel.position(a)
        return r(206, t, Tramo(i, z - a + 1), mapOf("Accept-Ranges" to "bytes", "Content-Length" to "${z - a + 1}", "Content-Range" to "bytes $a-$z/$n"))
    }
    class Tramo(private val i: InputStream, private var q: Long) : InputStream() {
        override fun read(): Int = if (q <= 0) -1 else i.read().also { if (it >= 0) q-- }
        override fun read(b: ByteArray, o: Int, n: Int): Int { if (q <= 0) return -1; val r = i.read(b, o, minOf(n.toLong(), q).toInt()); if (r > 0) q -= r; return r }
        override fun available() = minOf(i.available().toLong(), q).toInt()
        override fun close() = i.close()
    }
}
