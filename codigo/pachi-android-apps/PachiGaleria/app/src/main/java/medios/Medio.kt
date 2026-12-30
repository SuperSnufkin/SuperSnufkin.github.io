package org.supersnufkin.pachi.medios

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.graphics.drawable.AnimatedImageDrawable
import android.graphics.drawable.BitmapDrawable
import android.graphics.drawable.Drawable
import android.media.ExifInterface
import android.media.MediaMetadataRetriever
import android.media.MediaPlayer
import android.net.Uri
import java.io.File
import java.io.FileInputStream
import java.io.InputStream
import java.nio.ByteBuffer
import java.nio.channels.FileChannel
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Una foto o un video, esté en una carpeta, en la galería o cifrado en el candado. */
abstract class Medio(val id: String, val nombre: String, val video: Boolean, val tam: Long, val fecha: Long, val lugar: String) {
    abstract fun bytes(c: Context): ByteBuffer
    abstract fun enReproductor(c: Context, p: MediaPlayer)
    abstract fun enLector(c: Context, r: MediaMetadataRetriever)
    val raw get() = !video && Cruda.es(nombre)
}

class MedioArchivo(val f: File, video: Boolean) : Medio(f.path, f.name, video, f.length(), f.lastModified(), f.parent ?: "") {
    override fun bytes(c: Context): ByteBuffer = FileInputStream(f).use { it.channel.map(FileChannel.MapMode.READ_ONLY, 0, f.length()) }
    override fun enReproductor(c: Context, p: MediaPlayer) = p.setDataSource(f.path)
    override fun enLector(c: Context, r: MediaMetadataRetriever) = r.setDataSource(f.path)
}

class MedioUri(id: String, val uri: Uri, nombre: String, video: Boolean, tam: Long, fecha: Long, lugar: String) : Medio(id, nombre, video, tam, fecha, lugar) {
    override fun bytes(c: Context): ByteBuffer = c.contentResolver.openFileDescriptor(uri, "r")!!.use { p -> FileInputStream(p.fileDescriptor).channel.let { it.map(FileChannel.MapMode.READ_ONLY, 0, it.size()) } }
    override fun enReproductor(c: Context, p: MediaPlayer) = p.setDataSource(c, uri)
    override fun enLector(c: Context, r: MediaMetadataRetriever) = r.setDataSource(c, uri)
}

class Entrada(b: ByteBuffer, desde: Int = 0) : InputStream() {
    private val d = b.duplicate().apply { position(desde); mark() }
    override fun read() = if (d.hasRemaining()) d.get().toInt() and 255 else -1
    override fun read(x: ByteArray, o: Int, n: Int): Int { if (!d.hasRemaining()) return -1; val k = minOf(n, d.remaining()); d.get(x, o, k); return k }
    override fun available() = d.remaining()
    override fun markSupported() = true
    override fun mark(l: Int) { d.mark() }
    override fun reset() { d.reset() }
    override fun skip(n: Long): Long { val k = minOf(n, d.remaining().toLong()); d.position(d.position() + k.toInt()); return k }
}

object Imagen {
    private fun giro(o: Int): Matrix? = Matrix().let { m ->
        when (o) { 2 -> m.setScale(-1f, 1f); 3 -> m.setRotate(180f); 4 -> m.setScale(1f, -1f); 5 -> { m.setRotate(90f); m.postScale(-1f, 1f) }; 6 -> m.setRotate(90f); 7 -> { m.setRotate(270f); m.postScale(-1f, 1f) }; 8 -> m.setRotate(270f); else -> return null }
        m
    }

    /** Vista de un RAW: la que hizo la cámara o, si no trae, la que calcula Android. */
    fun deRaw(b: ByteBuffer, lado: Int, mini: Boolean): Bitmap? {
        val exif = try { ExifInterface(Entrada(b)) } catch (e: Exception) { null }
        val o = (exif?.getAttributeInt(ExifInterface.TAG_ORIENTATION, 0) ?: 0).let { if (it > 0) it else Cruda.exif(b)[0x112]?.toIntOrNull() ?: 1 }
        fun abrir(desde: Int): Bitmap? {
            val q = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeStream(Entrada(b, desde), null, q); if (q.outWidth <= 0) return null
            var s = 1; while (maxOf(q.outWidth, q.outHeight) / (s * 2) >= lado) s *= 2
            return BitmapFactory.decodeStream(Entrada(b, desde), null, BitmapFactory.Options().apply { inSampleSize = s })
        }
        val v = Cruda.jpeg(b, if (mini) lado else Int.MAX_VALUE)
        val chica = v == null || !mini && maxOf(v.ancho, v.alto) < 1200
        var r = if (!chica) abrir(v!!.desde) else try { abrir(0) } catch (e: Throwable) { null }
        if (r == null && v != null) r = abrir(v.desde)
        if (r == null) return null
        val m = giro(o) ?: return r
        return Bitmap.createBitmap(r, 0, 0, r.width, r.height, m, true)
    }

    fun cargar(c: Context, m: Medio, lado: Int): Drawable? {
        if (m.video) return cuadro(c, m, lado)?.let { BitmapDrawable(c.resources, it) }
        val b = m.bytes(c)
        if (m.raw) return deRaw(b, lado, false)?.let { BitmapDrawable(c.resources, it) }
        return ImageDecoder.decodeDrawable(ImageDecoder.createSource(b)) { d, i, _ ->
            val g = maxOf(i.size.width, i.size.height)
            if (g > lado) d.setTargetSize(maxOf(1, (i.size.width.toLong() * lado / g).toInt()), maxOf(1, (i.size.height.toLong() * lado / g).toInt()))
            d.setOnPartialImageListener { true } // si el archivo está incompleto, muestra lo que se pueda
        }.also { if (it is AnimatedImageDrawable) it.repeatCount = AnimatedImageDrawable.REPEAT_INFINITE }
    }

    fun mini(c: Context, m: Medio, lado: Int): Bitmap? {
        if (m.video) return cuadro(c, m, lado)
        val b = m.bytes(c); if (m.raw) return deRaw(b, lado, true)
        return ImageDecoder.decodeBitmap(ImageDecoder.createSource(b)) { d, i, _ ->
            val g = minOf(i.size.width, i.size.height); d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            if (g > lado) d.setTargetSize(maxOf(1, (i.size.width.toLong() * lado / g).toInt()), maxOf(1, (i.size.height.toLong() * lado / g).toInt()))
            d.setOnPartialImageListener { true }
        }
    }

    fun cuadro(c: Context, m: Medio, lado: Int): Bitmap? {
        val r = MediaMetadataRetriever()
        return try { m.enLector(c, r); val d = r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0
            r.getScaledFrameAtTime(minOf(1_000_000L, d * 500), MediaMetadataRetriever.OPTION_CLOSEST_SYNC, lado, lado) ?: r.frameAtTime } catch (e: Exception) { null } finally { r.release() }
    }
}

/** Toda la información de una foto o un video, lista para mostrarse. */
object Info {
    private val ES = Locale("es", "MX")
    fun peso(b: Long) = when { b < 1000 -> "$b bytes"; b < 1_000_000 -> "${b / 1000} KB"; b < 1_000_000_000 -> String.format(ES, "%.1f MB", b / 1e6); else -> String.format(ES, "%.2f GB", b / 1e9) }
    fun fecha(ms: Long): String = SimpleDateFormat("EEEE d 'de' MMMM 'de' yyyy, H:mm", ES).format(Date(ms))
    fun dura(ms: Long): String { val s = ms / 1000; return if (s >= 3600) String.format("%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60) else String.format("%d:%02d", s / 60, s % 60) }
    private fun razon(s: String?): Double? { val p = (s ?: return null).split('/'); return if (p.size == 2) p[1].toDoubleOrNull()?.let { d -> if (d == 0.0) null else p[0].toDouble() / d } else s.toDoubleOrNull() }
    private fun corto(d: Double) = String.format(Locale.US, "%.2f", d).trimEnd('0').trimEnd('.')
    fun tiempo(t: Double) = if (t >= 0.3) corto(t) + " s" else "1/" + Math.round(1 / t) + " s"

    fun filas(c: Context, m: Medio): List<Pair<String, String>> {
        val r = ArrayList<Pair<String, String>>(); fun mas(k: String, v: String?) { if (!v.isNullOrBlank()) r.add(k to v) }
        mas("Nombre", m.nombre); mas("Carpeta", m.lugar); mas("Tamaño", peso(m.tam))
        if (m.video) {
            val x = MediaMetadataRetriever()
            try {
                m.enLector(c, x); fun g(k: Int) = x.extractMetadata(k)
                val w = g(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH); val h = g(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT); val gira = (g(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION)?.toIntOrNull() ?: 0) % 180 != 0
                val d = g(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0
                mas("Duración", dura(d)); if (w != null && h != null) mas("Resolución", if (gira) "$h × $w" else "$w × $h")
                g(MediaMetadataRetriever.METADATA_KEY_VIDEO_FRAME_COUNT)?.toDoubleOrNull()?.let { if (d > 0) mas("Cuadros por segundo", corto(Math.round(it * 1e5 / d) / 100.0)) }
                g(MediaMetadataRetriever.METADATA_KEY_BITRATE)?.toDoubleOrNull()?.let { mas("Tasa de bits", corto(it / 1e6) + " Mbps") }
                mas("Formato", g(MediaMetadataRetriever.METADATA_KEY_MIMETYPE)); if (g(MediaMetadataRetriever.METADATA_KEY_HAS_AUDIO) != "yes") mas("Sonido", "Sin sonido")
                g(MediaMetadataRetriever.METADATA_KEY_COLOR_TRANSFER)?.toIntOrNull()?.let { if (it == 6) mas("Color", "HDR10") else if (it == 7) mas("Color", "HLG") }
                g(MediaMetadataRetriever.METADATA_KEY_DATE)?.let { try { val t = SimpleDateFormat("yyyyMMdd'T'HHmmss", Locale.US).apply { timeZone = java.util.TimeZone.getTimeZone("UTC") }.parse(it.take(15))!!.time; if (t > 0) mas("Grabado", fecha(t)) } catch (e: Exception) {} }
                Regex("([+-][0-9.]+)([+-][0-9.]+)").find(g(MediaMetadataRetriever.METADATA_KEY_LOCATION) ?: "")?.let { mas("Ubicación", "${it.groupValues[1].toDouble()}, ${it.groupValues[2].toDouble()}") }
            } catch (e: Exception) {} finally { x.release() }
        } else {
            val b = try { m.bytes(c) } catch (e: Exception) { mas("Modificado", fecha(m.fecha)); return r }
            val e = try { ExifInterface(Entrada(b)) } catch (x: Exception) { null }; val z = try { Cruda.exif(b) } catch (x: Exception) { emptyMap<Int, String>() }
            fun t(k: String, n: Int) = e?.getAttribute(k)?.takeIf { it.isNotBlank() && it != "0" } ?: z[n]
            var w = 0; var h = 0
            if (m.raw) { val a = z[0xA002]?.toIntOrNull() ?: e?.getAttributeInt("PixelXDimension", 0) ?: 0; val v = z[0xA003]?.toIntOrNull() ?: e?.getAttributeInt("PixelYDimension", 0) ?: 0
                if (a > 0) { w = a; h = v } else { val q = BitmapFactory.Options().apply { inJustDecodeBounds = true }; BitmapFactory.decodeStream(Entrada(b), null, q); w = q.outWidth; h = q.outHeight }
            } else try { ImageDecoder.decodeBitmap(ImageDecoder.createSource(b.duplicate())) { d, i, _ -> w = i.size.width; h = i.size.height; mas("Formato", i.mimeType.substringAfter('/').uppercase() + if (i.isAnimated) ", animado" else ""); d.setTargetSize(1, 1) } } catch (x: Exception) {}
            if (m.raw) mas("Formato", "RAW " + m.nombre.substringAfterLast('.').uppercase())
            if (w > 0 && h > 0) mas("Dimensiones", "$w × $h · ${corto(Math.round(w.toLong() * h / 1e5) / 10.0)} MP")
            t(ExifInterface.TAG_DATETIME_ORIGINAL, 0x9003)?.let { s -> try { mas("Tomada", fecha(SimpleDateFormat("yyyy:MM:dd HH:mm:ss", Locale.US).parse(s)!!.time)) } catch (x: Exception) {} }
            val marca = t(ExifInterface.TAG_MAKE, 0x10F)?.trim() ?: ""; val modelo = t(ExifInterface.TAG_MODEL, 0x110)?.trim() ?: ""
            mas("Cámara", if (modelo.startsWith(marca.substringBefore(' '), true)) modelo else "$marca $modelo".trim()); mas("Lente", z[0xA434])
            razon(t(ExifInterface.TAG_F_NUMBER, 0x829D))?.let { if (it > 0) mas("Diafragma", "f/" + corto(it)) }
            razon(t(ExifInterface.TAG_EXPOSURE_TIME, 0x829A))?.let { if (it > 0) mas("Velocidad", tiempo(it)) }
            mas("ISO", t("ISOSpeedRatings", 0x8827)?.substringBefore(' '))
            razon(t(ExifInterface.TAG_FOCAL_LENGTH, 0x920A))?.let { f -> if (f > 0) mas("Distancia focal", corto(f) + " mm" + (t("FocalLengthIn35mmFilm", 0xA405)?.toIntOrNull()?.let { if (it > 0) " (equivale a $it mm)" else "" } ?: "")) }
            razon(t("ExposureBiasValue", 0x9204))?.let { if (it != 0.0) mas("Compensación", (if (it > 0) "+" else "−") + corto(Math.abs(it)) + " EV") }
            t(ExifInterface.TAG_FLASH, 0x9209)?.toIntOrNull()?.let { mas("Flash", if (it and 1 == 1) "Disparado" else "Apagado") }
            z[0x9207]?.toIntOrNull()?.let { mas("Medición", mapOf(1 to "Promedio", 2 to "Ponderada al centro", 3 to "Puntual", 4 to "Multipunto", 5 to "Matricial", 6 to "Parcial")[it]) }
            z[0x8822]?.toIntOrNull()?.let { mas("Programa", mapOf(1 to "Manual", 2 to "Automático", 3 to "Prioridad de diafragma", 4 to "Prioridad de velocidad", 5 to "Creativo", 6 to "Acción", 7 to "Retrato", 8 to "Paisaje")[it]) }
            z[0xA403]?.toIntOrNull()?.let { mas("Balance de blancos", if (it == 0) "Automático" else "Manual") }
            mas("Serie de la cámara", z[0xA431]); mas("Programa de edición", t(ExifInterface.TAG_SOFTWARE, 0x131)); mas("Autor", t(ExifInterface.TAG_ARTIST, 0x13B)); mas("Derechos", t(ExifInterface.TAG_COPYRIGHT, 0x8298)); mas("Descripción", t(ExifInterface.TAG_IMAGE_DESCRIPTION, 0x10E))
            val g = FloatArray(2); if (e != null && e.getLatLong(g) && (g[0] != 0f || g[1] != 0f)) { mas("Ubicación", String.format(Locale.US, "%.5f, %.5f", g[0], g[1])); val a = e.getAltitude(Double.NaN); if (!a.isNaN()) mas("Altitud", "${Math.round(a)} m") }
        }
        mas("Modificado", fecha(m.fecha)); return r
    }
}
