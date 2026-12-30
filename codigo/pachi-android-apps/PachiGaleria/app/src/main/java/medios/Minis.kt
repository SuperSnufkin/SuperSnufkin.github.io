package org.supersnufkin.pachi.medios

import android.content.Context
import android.graphics.Bitmap
import android.webkit.WebResourceResponse
import java.io.ByteArrayInputStream
import java.io.File
import java.io.InputStream
import java.security.MessageDigest
import java.util.concurrent.Semaphore

/** Miniaturas: se calculan cuando la lista las pide y quedan en la caché de la app. */
object Minis {
    private val turno = Semaphore(4)
    fun carpeta(c: Context) = File(c.cacheDir, "mini").apply { mkdirs() }

    /** La respuesta sale de inmediato y la imagen se genera al leerla, para que varias avancen a la vez. */
    fun responder(c: Context, clave: String, hacer: () -> Bitmap?): WebResourceResponse {
        val flujo = object : InputStream() {
            private val s: InputStream by lazy { ByteArrayInputStream(try { sacar(c, clave, hacer) } catch (e: Throwable) { ByteArray(0) }) }
            override fun read() = s.read()
            override fun read(b: ByteArray, o: Int, n: Int) = s.read(b, o, n)
        }
        return WebResourceResponse("image/webp", null, 200, "OK", mapOf("Cache-Control" to "max-age=86400"), flujo)
    }

    private fun sacar(c: Context, clave: String, hacer: () -> Bitmap?): ByteArray {
        val f = File(carpeta(c), MessageDigest.getInstance("SHA-1").digest(clave.toByteArray()).joinToString("") { "%02x".format(it) })
        if (f.length() > 0) { f.setLastModified(System.currentTimeMillis()); return f.readBytes() }
        turno.acquire()
        try {
            val b = hacer() ?: return ByteArray(0)
            val s = java.io.ByteArrayOutputStream(); @Suppress("DEPRECATION") b.compress(if (android.os.Build.VERSION.SDK_INT >= 30) Bitmap.CompressFormat.WEBP_LOSSY else Bitmap.CompressFormat.WEBP, 78, s)
            val t = File(f.path + "." + Thread.currentThread().id); t.writeBytes(s.toByteArray()); t.renameTo(f)
            return s.toByteArray()
        } finally { turno.release() }
    }

    /** Mantiene la caché por debajo de 200 MB. */
    fun recortar(c: Context) {
        val l = (carpeta(c).listFiles() ?: return).sortedBy { it.lastModified() }; var t = l.sumOf { it.length() }
        for (f in l) { if (t < 200_000_000L) break; t -= f.length(); f.delete() }
    }
}
