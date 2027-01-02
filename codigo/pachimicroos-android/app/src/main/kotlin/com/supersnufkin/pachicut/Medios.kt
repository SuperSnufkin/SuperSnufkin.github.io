package com.supersnufkin.pachicut

import android.content.Context
import android.graphics.Bitmap
import android.media.*
import android.net.Uri
import android.provider.OpenableColumns
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

/** Archivos del usuario: datos, miniaturas, sonido decodificado, copias ligeras. */
class Medios(private val c: Context, private val avisa: (JSONObject) -> Unit) : Sonidos {
    private val pcms = HashMap<String, Pcm>()
    private val enCurso = HashSet<String>()
    private val sinAudio = HashSet<String>()
    private val hilos = Executors.newFixedThreadPool(2)
    private val dir = File(File(c.filesDir, "cut"), "pcm").also { it.mkdirs() }
    private val minis = File(c.cacheDir, "mini").also { it.mkdirs() }
    val ligeras = File(File(c.filesDir, "cut"), "ligeras").also { it.mkdirs() }
    fun clave(s: String): String = java.security.MessageDigest.getInstance("SHA-1").digest(s.toByteArray()).take(10).joinToString("") { String.format("%02x", it) }

    /** Lee duración, tamaño y nombre. */
    fun datos(src: String): JSONObject {
        val j = JSONObject(); j.put("src", src); val u = Uri.parse(src); var tipo = ""
        if (src.startsWith("/")) { j.put("name", File(src).name.substringBeforeLast('.')); tipo = if (src.endsWith(".png") || src.endsWith(".jpg")) "image/" else "audio/" }
        else {
            tipo = c.contentResolver.getType(u) ?: ""
            try { c.contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) j.put("name", it.getString(0).substringBeforeLast('.')) } } catch (x: Exception) { }
        }
        if (!j.has("name")) j.put("name", "Archivo")
        if (tipo.startsWith("image/")) { j.put("kind", "image"); try { val b = Imagenes.lee(c, src, 512); j.put("w", b.width); j.put("h", b.height); b.recycle() } catch (x: Throwable) { j.put("error", "No se pudo leer la imagen") }; return j }
        try {
            val e = abreExtractor(c, src); val v = pista(e, "video/"); val a = pista(e, "audio/")
            if (v < 0 && a < 0) { e.release(); j.put("error", "El archivo no tiene video ni sonido"); return j }
            var d = 0L
            for (i in intArrayOf(v, a)) if (i >= 0) { val f = e.getTrackFormat(i); if (f.containsKey(MediaFormat.KEY_DURATION)) { val q = f.getLong(MediaFormat.KEY_DURATION); if (i == v || v < 0 || d == 0L) d = Math.max(d, q) } }
            if (v >= 0) {
                val f = e.getTrackFormat(v); val r = f.n(MediaFormat.KEY_ROTATION, 0); val w = f.n(MediaFormat.KEY_WIDTH, 0); val h = f.n(MediaFormat.KEY_HEIGHT, 0)
                j.put("w", if (r % 180 == 0) w else h); j.put("h", if (r % 180 == 0) h else w); j.put("fps", f.n(MediaFormat.KEY_FRAME_RATE, 30)); j.put("hdr", f.n(MediaFormat.KEY_COLOR_TRANSFER, 0).let { it == 6 || it == 7 })
            }
            e.release()
            j.put("kind", if (v >= 0) "video" else "audio"); j.put("sound", a >= 0); j.put("dur", d / 1000.0)
            if (a < 0) synchronized(pcms) { sinAudio.add(src) }
        } catch (x: Exception) { Registro.anota("Datos de $src", x); j.put("error", "Android no pudo abrir este archivo") }
        return j
    }

    // ---------- sonido
    override fun pcm(src: String): Pcm? { synchronized(pcms) { pcms[src]?.let { return it }; if (src in sinAudio) return null }; pide(src); return null }
    override fun estirado(s: Sonido): Pcm? {
        val k = "e:" + s.src + ":" + s.ent + ":" + s.sal + ":" + s.vel
        synchronized(pcms) { pcms[k]?.let { return it } }
        val b = pcm(s.src) ?: return null
        val f = File(c.cacheDir, "v" + clave(k) + ".pcm")
        if (f.exists()) { val p = Pcm(f); synchronized(pcms) { pcms[k] = p }; return p }
        synchronized(enCurso) { if (!enCurso.add(k)) return null }
        hilos.execute { try { val t = File(f.path + "." + System.nanoTime()); Analisis.estira(b, s.ent, s.sal, s.vel, t); t.renameTo(f); synchronized(pcms) { pcms[k] = Pcm(f) } } catch (x: Throwable) { Registro.anota("Velocidad", x) } finally { synchronized(enCurso) { enCurso.remove(k) } } }
        return null
    }
    fun pide(src: String) {
        synchronized(enCurso) { if (!enCurso.add(src)) return }
        hilos.execute { try { espera(src) } catch (x: Throwable) { Registro.anota("Sonido de $src", x); synchronized(pcms) { sinAudio.add(src) } } finally { synchronized(enCurso) { enCurso.remove(src) } } }
    }
    private val candados = HashMap<String, Any>()
    /** Decodifica si hace falta y no regresa hasta tenerlo. */
    fun espera(src: String): Pcm? {
        val l = synchronized(candados) { candados.getOrPut(src) { Any() } }
        synchronized(l) {
            synchronized(pcms) { pcms[src]?.let { return it }; if (src in sinAudio) return null }
            val f = File(dir, clave(src) + ".pcm")
            if (!f.exists()) { if (!decodifica(src, f)) { synchronized(pcms) { sinAudio.add(src) }; return null } }
            val p = Pcm(f); val o = File(dir, clave(src) + ".pk"); if (!o.exists()) o.writeBytes(Analisis.picos(p))
            synchronized(pcms) { pcms[src] = p }
            avisa(JSONObject().put("ev", "onda").put("src", src)); return p
        }
    }
    fun esperaTodo(p: Proyecto, m: Boolean = true) {
        val l = ArrayList<Sonido>(); for (x in p.clips) if (!x.imagen && !x.mudo) l.add(x); for (x in p.capas) if (!x.imagen && !x.mudo) l.add(x); l.addAll(p.audios)
        for (s in l) { espera(s.src) ?: continue; if (s.vel != 1.0 && s.tono) { var n = 0; while (estirado(s) == null && n++ < 1200) Thread.sleep(100) } }
    }
    fun picos(src: String): ByteArray? { val f = File(dir, clave(src) + ".pk"); return if (f.exists()) f.readBytes() else null }
    private fun decodifica(src: String, f: File): Boolean {
        val e = abreExtractor(c, src); var co: MediaCodec? = null; val t = File(f.path + ".tmp"); var w: EscritorPcm? = null
        try {
            val i = pista(e, "audio/"); if (i < 0) return false
            val fm = e.getTrackFormat(i); e.selectTrack(i); var hz = fm.getInteger(MediaFormat.KEY_SAMPLE_RATE); var ch = fm.getInteger(MediaFormat.KEY_CHANNEL_COUNT); var fl = false
            val tot = if (fm.containsKey(MediaFormat.KEY_DURATION)) fm.getLong(MediaFormat.KEY_DURATION) else 0L
            co = MediaCodec.createDecoderByType(fm.getString(MediaFormat.KEY_MIME)!!); co.configure(fm, null, null, 0); co.start()
            val b = MediaCodec.BufferInfo(); var fin = false; var av = -1
            while (true) {
                if (!fin) { val k = co.dequeueInputBuffer(4000); if (k >= 0) { val n = e.readSampleData(co.getInputBuffer(k)!!, 0); if (n < 0) { co.queueInputBuffer(k, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); fin = true } else { co.queueInputBuffer(k, 0, n, Math.max(0, e.sampleTime), 0); e.advance() } } }
                val o = co.dequeueOutputBuffer(b, 4000)
                if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) { val q = co.outputFormat; hz = q.getInteger(MediaFormat.KEY_SAMPLE_RATE); ch = q.getInteger(MediaFormat.KEY_CHANNEL_COUNT); fl = q.n(MediaFormat.KEY_PCM_ENCODING, 2) == AudioFormat.ENCODING_PCM_FLOAT }
                else if (o >= 0) {
                    if (b.size > 0) {
                        var s = w; if (s == null) { s = EscritorPcm(t, hz, ch); w = s; if (b.presentationTimeUs in 20001..5000000) s.silencio(b.presentationTimeUs * hz / 1000000) }
                        val d = co.getOutputBuffer(o)!!; d.position(b.offset); d.limit(b.offset + b.size); if (fl) s.flotante(d) else s.corto(d)
                        if (tot > 0) { val p = (b.presentationTimeUs * 100 / tot).toInt(); if (p >= av + 5) { av = p; avisa(JSONObject().put("ev", "sonido").put("src", src).put("p", p)) } }
                    }
                    co.releaseOutputBuffer(o, false); if (b.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) break
                }
            }
            w?.cierra() ?: return false; w = null; return t.renameTo(f)
        } finally { try { w?.cierra() } catch (x: Exception) { }; try { co?.release() } catch (x: Exception) { }; e.release(); if (t.exists()) t.delete() }
    }

    // ---------- miniaturas
    private class Lector(val r: MediaMetadataRetriever, var uso: Long)
    private val lectores = HashMap<String, Lector>()
    fun mini(src: String, ms: Long, imagen: Boolean): File? {
        val f = File(minis, clave("$src@$ms") + ".jpg"); if (f.exists()) return f
        val l = synchronized(candados) { candados.getOrPut("m:$src") { Any() } }
        synchronized(l) {
            if (f.exists()) return f
            try {
                val b: Bitmap? = if (imagen) Imagenes.lee(c, src, 256) else {
                    val v = synchronized(lectores) {
                        if (lectores.size > 6) { val k = lectores.minByOrNull { it.value.uso }!!.key; if (k != src) { try { lectores.remove(k)!!.r.release() } catch (x: Exception) { } } }
                        lectores.getOrPut(src) { val r = MediaMetadataRetriever(); if (src.startsWith("/")) r.setDataSource(src) else r.setDataSource(c, Uri.parse(src)); Lector(r, 0) }.also { it.uso = System.nanoTime() }
                    }
                    v.r.getScaledFrameAtTime(ms * 1000, MediaMetadataRetriever.OPTION_CLOSEST_SYNC, 240, 240)
                }
                if (b == null) return null
                val t = File(f.path + ".t"); t.outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 78, it) }; b.recycle(); t.renameTo(f); return f
            } catch (x: Throwable) { Registro.anota("Miniatura de $src", x); return null }
        }
    }
    /** Congela un cuadro exacto y lo guarda como imagen. */
    fun congela(src: String, us: Long): String? {
        val r = MediaMetadataRetriever()
        try { if (src.startsWith("/")) r.setDataSource(src) else r.setDataSource(c, Uri.parse(src)); val b = r.getFrameAtTime(us, MediaMetadataRetriever.OPTION_CLOSEST) ?: return null
            val d = File(File(c.filesDir, "cut"), "propios"); d.mkdirs(); val f = File(d, "Cuadro_" + System.currentTimeMillis() + ".jpg"); f.outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 96, it) }; return f.path
        } catch (x: Throwable) { Registro.anota("Congelar", x); return null } finally { r.release() }
    }
    fun ligera(src: String): File = File(ligeras, clave(src) + ".mp4")
    fun peso(): Long { var s = 0L; for (d in listOf(dir, ligeras, minis, c.cacheDir)) d.listFiles()?.forEach { if (it.isFile) s += it.length() }; return s }
    fun limpia() { synchronized(pcms) { pcms.clear() }; for (d in listOf(dir, ligeras, minis, c.cacheDir)) d.listFiles()?.forEach { if (it.isFile) it.delete() } }
}
