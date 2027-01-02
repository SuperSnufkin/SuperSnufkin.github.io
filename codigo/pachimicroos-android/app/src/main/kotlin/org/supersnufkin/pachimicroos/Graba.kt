package org.supersnufkin.pachimicroos

import android.app.Notification
import android.app.Service
import android.content.ContentValues
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMetadataRetriever
import android.media.MediaMuxer
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.media.MediaScannerConnection
import android.os.Build
import android.os.Environment
import android.os.IBinder
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.nio.ByteBuffer

/** La grabadora. Sigue grabando con la pantalla apagada, con un aviso visible. */
object Graba {
    private val c get() = Pachi.app
    @Suppress("DEPRECATION") private val dir get() = File(Environment.getExternalStoragePublicDirectory(if (Build.VERSION.SDK_INT >= 31) Environment.DIRECTORY_RECORDINGS else Environment.DIRECTORY_MUSIC), if (Build.VERSION.SDK_INT >= 31) "PachiMicroOS" else "Grabaciones")
    private val EXT = setOf("m4a", "mp3", "aac", "ogg", "wav", "flac", "opus", "3gp", "amr")
    fun de(n: String): File { require('/' !in n && n != ".."); return File(dir, n) }
    private var r: MediaRecorder? = null; private var f: File? = null; private var ini = 0L; private var pas = 0L; private var pausa = false
    private val marcas = ArrayList<Double>()
    private fun t() = (pas + if (r != null && !pausa) System.currentTimeMillis() - ini else 0) / 1000.0
    private val tic = object : Runnable { override fun run() { val x = r ?: return; if (!pausa) Pachi.evento("graba", jo("nivel" to try { (x.maxAmplitude / 32767.0).let { Math.pow(it, .6) } } catch (e: Exception) { 0.0 }, "t" to t())); Pachi.ui.postDelayed(this, 80) } }

    fun haz(a: JSONObject, bien: (Any?) -> Unit) { when (a.getString("o")) { // en el hilo de la interfaz
        "empieza" -> if (r == null) { val cal = a.optInt("cal", 1); dir.mkdirs(); val g = libre(java.text.SimpleDateFormat("'Grabación' d MMM, H.mm", Pachi.ES).format(java.util.Date()).replace(".,", ","), "m4a")
            @Suppress("DEPRECATION") val x = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(c) else MediaRecorder()
            try { x.setAudioSource(if (cal == 2) MediaRecorder.AudioSource.UNPROCESSED else MediaRecorder.AudioSource.MIC); x.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4); x.setAudioEncoder(MediaRecorder.AudioEncoder.AAC); x.setAudioSamplingRate(if (cal == 0) 32000 else 48000); x.setAudioChannels(if (cal == 2) 2 else 1); x.setAudioEncodingBitRate(intArrayOf(64_000, 128_000, 256_000)[cal.coerceIn(0, 2)]); x.setOutputFile(g.path); x.prepare()
                c.startForegroundService(Intent(c, GrabaServicio::class.java)); x.start() } catch (e: Exception) { x.release(); g.delete(); c.stopService(Intent(c, GrabaServicio::class.java)); falla("El micrófono está ocupado o falta espacio") }
            r = x; f = g; ini = System.currentTimeMillis(); pas = 0; pausa = false; marcas.clear(); Pachi.evento("graba", jo("on" to true, "t" to 0)); Pachi.ui.post(tic) }
        "pausa" -> r?.let { if (!pausa) { it.pause(); pas += System.currentTimeMillis() - ini; pausa = true } }
        "sigue" -> r?.let { if (pausa) { it.resume(); ini = System.currentTimeMillis(); pausa = false } }
        "marca" -> marcas += t()
        "para" -> para()
        "estado" -> Pachi.evento("graba", jo("on" to (r != null), "t" to t(), "pausa" to pausa))
    }; bien(1) }
    fun para() { val x = r ?: return; r = null; var ok = true; try { x.stop() } catch (e: Exception) { ok = false }; x.release(); c.stopService(Intent(c, GrabaServicio::class.java)); val g = f!!
        if (!ok) g.delete() else { if (marcas.isNotEmpty()) { val l = ja(marcas.toList()); Datos.cambia("graba_marcas") { it.put(g.name, l) } }; MediaScannerConnection.scanFile(c, arrayOf(g.path), null, null) }
        Pachi.evento("graba", jo("on" to false)); Puente.cambio() }
    private fun libre(n: String, e: String): File = Archiva.libre(dir, "$n.$e")

    fun lista(): JSONArray { val m = Datos.obj("graba_marcas"); val k = Datos.obj("graba_dur"); var nuevo = false
        val o = ja((dir.listFiles() ?: emptyArray()).filter { it.isFile && it.extension.lowercase() in EXT && it != (if (r != null) f else null) }.sortedByDescending { it.lastModified() }.map { x -> val q = x.name + x.length(); val d = if (k.has(q)) k.getDouble(q) else dura(x).also { k.put(q, it); nuevo = true }; jo("n" to x.name, "t" to x.lastModified(), "b" to x.length(), "d" to d, "m" to (m.optJSONArray(x.name) ?: JSONArray())) })
        if (nuevo) Datos.guarda("graba_dur", k.toString()); return o }
    private fun dura(x: File): Double { val m = MediaMetadataRetriever(); return try { m.setDataSource(x.path); (m.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toDoubleOrNull() ?: 0.0) / 1000 } catch (e: Exception) { 0.0 } finally { m.release() } }

    // ---- oír
    private var mp: MediaPlayer? = null; private var oye = ""
    private val ticO = object : Runnable { override fun run() { val x = mp ?: return; cuenta(); if (x.isPlaying) Pachi.ui.postDelayed(this, 250) } }
    private fun cuenta() { val x = mp; Pachi.evento("oye", if (x == null) jo() else jo("n" to oye, "t" to x.currentPosition / 1000.0, "d" to x.duration / 1000.0, "toca" to x.isPlaying)) }
    fun oye(a: JSONObject) { Pachi.ui.removeCallbacks(ticO)
        if (a.optInt("para") != 0) { mp?.release(); mp = null; return cuenta() }
        val n = a.getString("n"); val x = mp
        if (x != null && oye == n) { if (a.has("ir")) { x.seekTo((a.getDouble("ir") * 1000).toInt()); if (!x.isPlaying) x.start() } else if (x.isPlaying) x.pause() else x.start() }
        else { x?.release(); Musica.p?.pause(); oye = n; mp = MediaPlayer().apply { setDataSource(de(n).path); setOnCompletionListener { cuenta() }; prepare(); if (a.has("ir")) seekTo((a.getDouble("ir") * 1000).toInt()); start() } }
        ticO.run() }

    fun nombre(a: JSONObject) { val x = de(a.getString("n")); val n = a.getString("a").replace(Regex("[/\\\\:*?\"<>|]"), " ").trim(); if (n.isEmpty()) return; val y = libre(n, x.extension); if (!x.renameTo(y)) { // de otra instalación: lo cambia Android
            val u = uri(x) ?: falla("No se pudo cambiar el nombre"); c.contentResolver.update(u, ContentValues().apply { put("_display_name", y.name) }, null, null) }
        Datos.cambia("graba_marcas") { it.optJSONArray(x.name)?.let { l -> it.remove(x.name); it.put(y.name, l) } }; MediaScannerConnection.scanFile(c, arrayOf(x.path, y.path), null, null) }
    fun borra(a: JSONObject) { val x = de(a.getString("n")); if (!x.delete()) uri(x)?.let { c.contentResolver.delete(it, null, null) }; Datos.cambia("graba_marcas") { it.remove(x.name) }; MediaScannerConnection.scanFile(c, arrayOf(x.path), null, null) }
    private fun uri(x: File) = c.contentResolver.query(android.provider.MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, arrayOf("_id"), "_data=?", arrayOf(x.path), null)?.use { if (it.moveToFirst()) Musica.uri(it.getLong(0)) else null }
    /** Corta sin volver a comprimir. */
    fun recorta(a: JSONObject) { val x = de(a.getString("n")); val d = (a.getDouble("a") * 1e6).toLong(); val h = (a.getDouble("b") * 1e6).toLong(); val y = libre(x.nameWithoutExtension + ", corte", "m4a")
        val e = MediaExtractor(); try { e.setDataSource(x.path); val i = (0 until e.trackCount).first { e.getTrackFormat(it).getString(MediaFormat.KEY_MIME)!!.startsWith("audio/") }; val t = e.getTrackFormat(i); if (t.getString(MediaFormat.KEY_MIME) != "audio/mp4a-latm") falla("Solo se pueden recortar las grabaciones hechas aquí"); e.selectTrack(i); e.seekTo(d, MediaExtractor.SEEK_TO_CLOSEST_SYNC)
            val m = MediaMuxer(y.path, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4); val p = m.addTrack(t); m.start(); val b = ByteBuffer.allocate(1 shl 18); val k = MediaCodec.BufferInfo(); val t0 = e.sampleTime
            while (true) { val n = e.readSampleData(b, 0); if (n < 0 || e.sampleTime > h) break; k.set(0, n, e.sampleTime - t0, MediaCodec.BUFFER_FLAG_KEY_FRAME); m.writeSampleData(p, b, k); e.advance() }; m.stop(); m.release()
        } catch (q: Exception) { y.delete(); throw q } finally { e.release() }; MediaScannerConnection.scanFile(c, arrayOf(y.path), null, null) }

    /** PachiBand entrega su mezcla en WAV; aquí se comprime a lo que se pida y queda en Música. */
    fun exporta(a: JSONObject): String {
        val fo = a.getString("fo"); val b = android.util.Base64.decode(a.getString("b64"), 0); val n = a.getString("n").replace(Regex("[/\\\\:*?\"<>|]"), " ").trim().ifEmpty { "Canción" } + "." + fo
        val u = if (fo == "mid") Archiva.aDescargas(n, "audio/midi") { it.write(b) } else Fotos.escribeEn(android.provider.MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, n, if (fo == "m4a") "audio/mp4" else "audio/$fo", "Music/PachiBand") { o -> if (fo == "wav") o.write(b) else { val t = Datos.nuevoTmp(n); try { comprime(b, fo, t); t.inputStream().use { it.copyTo(o) } } finally { t.delete() } } }
        return c.contentResolver.query(u, arrayOf("_data"), null, null, null)?.use { if (it.moveToFirst()) it.getString(0).removePrefix(Pachi.raiz.path + "/") else null } ?: ""
    }
    private fun comprime(w: ByteArray, fo: String, sal: File) {
        val q = ByteBuffer.wrap(w).order(java.nio.ByteOrder.LITTLE_ENDIAN); var p = 12; var hz = 44100; var ca = 2; var bi = 16; var d0 = 44; var dn = w.size - 44; var fl = false
        while (p + 8 <= w.size) { val id = String(w, p, 4); val n = q.getInt(p + 4); if (id == "fmt ") { fl = q.getShort(p + 8).toInt() == 3; ca = q.getShort(p + 10).toInt(); hz = q.getInt(p + 12); bi = q.getShort(p + 22).toInt() } else if (id == "data") { d0 = p + 8; dn = minOf(n, w.size - d0); break }; p += 8 + n + (n and 1) }
        val cu = dn / (ca * bi / 8); fun m(i: Int, k: Int): Short { val o = d0 + (i * ca + k) * bi / 8; return when { fl -> (q.getFloat(o).coerceIn(-1f, 1f) * 32767).toInt().toShort(); bi == 24 -> (q.getShort(o + 1)); bi == 32 -> (q.getInt(o) shr 16).toShort(); else -> q.getShort(o) } }
        val mi = if (fo == "flac") "audio/flac" else "audio/mp4a-latm"; val t = MediaFormat.createAudioFormat(mi, hz, ca).apply { setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 1 shl 16); if (fo == "flac") setInteger(MediaFormat.KEY_FLAC_COMPRESSION_LEVEL, 5) else { setInteger(MediaFormat.KEY_BIT_RATE, 256_000); setInteger(MediaFormat.KEY_AAC_PROFILE, 2) } }
        val e = MediaCodec.createEncoderByType(mi); e.configure(t, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE); e.start(); val x = MediaCodec.BufferInfo(); var i = 0; var ya = false; val mu = if (fo == "m4a") MediaMuxer(sal.path, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4) else null; var pi = -1; val o = if (mu == null) sal.outputStream().buffered() else null
        try { while (true) {
            if (!ya) { val k = e.dequeueInputBuffer(10_000); if (k >= 0) { val b = e.getInputBuffer(k)!!.order(java.nio.ByteOrder.nativeOrder()); val n = minOf(cu - i, b.capacity() / (2 * ca), 4096); for (j in 0 until n) for (z in 0 until ca) b.putShort(m(i + j, z)); e.queueInputBuffer(k, 0, n * 2 * ca, i * 1_000_000L / hz, if (n <= 0 || i + n >= cu) { ya = true; MediaCodec.BUFFER_FLAG_END_OF_STREAM } else 0); i += maxOf(n, 0) } }
            val k = e.dequeueOutputBuffer(x, 10_000)
            if (k == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) { if (mu != null) { pi = mu.addTrack(e.outputFormat); mu.start() } }
            else if (k >= 0) { val b = e.getOutputBuffer(k)!!; b.position(x.offset); b.limit(x.offset + x.size); if (x.size > 0) { if (mu != null) { if (x.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG == 0) mu.writeSampleData(pi, b, x) } else { val z = ByteArray(x.size); b.get(z); o!!.write(z) } }; e.releaseOutputBuffer(k, false); if (x.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) break }
        } } finally { e.stop(); e.release(); try { mu?.stop() } catch (z: Exception) {}; mu?.release(); o?.close() }
    }
}

class GrabaServicio : Service() {
    override fun onBind(i: Intent?): IBinder? = null
    override fun onStartCommand(i: Intent?, f: Int, s: Int): Int {
        Avisos.canales(this)
        val n = Notification.Builder(this, "graba").setSmallIcon(R.drawable.ic_aviso).setContentTitle("Grabando").setContentText("Toca para volver a la grabadora").setUsesChronometer(true).setWhen(System.currentTimeMillis()).setOngoing(true).setContentIntent(Avisos.abre(this, "grabadora", 32)).addAction(Avisos.orden(this, "graba_para", "Parar y guardar")).build()
        startForeground(41, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE); return START_NOT_STICKY
    }
}
