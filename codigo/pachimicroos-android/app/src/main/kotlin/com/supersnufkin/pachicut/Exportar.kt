package com.supersnufkin.pachicut

import org.supersnufkin.pachimicroos.R

import android.app.*
import android.content.Context
import android.content.Intent
import android.media.*
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import java.io.File
import java.io.FileDescriptor
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder

class Opciones(val hevc: Boolean, val bits: Int, val sonido: Boolean, val claveSeg: Float)

/** Pinta cada cuadro con el mismo motor de la vista previa y lo manda al codificador. */
class Exportador(private val c: Context, private val m: Medios, private val p: Proyecto, private val o: Opciones, private val avance: (Float) -> Unit) {
    @Volatile var cancela = false
    class Cancelado : Exception("Cancelado")
    fun corre(fd: FileDescriptor?, ruta: String?) {
        val aud = if (o.sonido) sonido() else null
        val mux = if (fd != null) MediaMuxer(fd, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4) else MediaMuxer(ruta!!, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
        var enc: MediaCodec? = null; var egl: Egl? = null; val fs = HashMap<String, Fuente>(); var bien = false; var arrancado = false; var s: android.view.Surface? = null; var r: Render? = null
        try {
            val mime = if (o.hevc) MediaFormat.MIMETYPE_VIDEO_HEVC else MediaFormat.MIMETYPE_VIDEO_AVC
            val f = MediaFormat.createVideoFormat(mime, p.ancho, p.alto)
            f.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface); f.setInteger(MediaFormat.KEY_BIT_RATE, o.bits); f.setInteger(MediaFormat.KEY_FRAME_RATE, p.fps); f.setFloat(MediaFormat.KEY_I_FRAME_INTERVAL, o.claveSeg)
            f.setInteger(MediaFormat.KEY_COLOR_STANDARD, MediaFormat.COLOR_STANDARD_BT709); f.setInteger(MediaFormat.KEY_COLOR_RANGE, MediaFormat.COLOR_RANGE_LIMITED); f.setInteger(MediaFormat.KEY_COLOR_TRANSFER, MediaFormat.COLOR_TRANSFER_SDR_VIDEO)
            val e = MediaCodec.createEncoderByType(mime); enc = e
            try { e.configure(f, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE) } catch (x: Exception) { throw IllegalStateException("Este teléfono no puede codificar ${p.ancho}×${p.alto} a ${p.fps} cuadros. Prueba con menos resolución.", x) }
            s = e.createInputSurface(); e.start()
            val g = Egl(); egl = g; val w = g.ventana(s); g.usa(w); val rr = Render(RecursosAndroid(c)); r = rr
            val b = MediaCodec.BufferInfo(); var tv = -1; var ta = -1; var ia = 0
            val n = Math.max(1, Math.round(p.dur * p.fps / 1e6)); val buf = if (aud != null) ByteBuffer.allocateDirect(1 shl 16) else null; val ib = MediaCodec.BufferInfo()
            fun audioHasta(t: Long) { if (aud == null || buf == null) return
                while (ia < aud.n && aud.t[ia] <= t) { buf.clear(); buf.limit(aud.l[ia]); aud.lee(ia, buf); buf.position(0); ib.set(0, aud.l[ia], aud.t[ia], MediaCodec.BUFFER_FLAG_KEY_FRAME); mux.writeSampleData(ta, buf, ib); ia++ } }
            fun drena(fin: Boolean): Boolean {
                var vacias = 0
                while (true) {
                    val k = e.dequeueOutputBuffer(b, if (fin) 10000L else 0L)
                    if (k == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) { tv = mux.addTrack(e.outputFormat); if (aud != null) ta = mux.addTrack(aud.f); mux.start(); arrancado = true }
                    else if (k >= 0) {
                        if (b.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG != 0) b.size = 0
                        if (b.size > 0) { val d = e.getOutputBuffer(k)!!; d.position(b.offset); d.limit(b.offset + b.size); mux.writeSampleData(tv, d, b); audioHasta(b.presentationTimeUs) }
                        e.releaseOutputBuffer(k, false); if (b.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) return true
                    } else { if (!fin) return false; if (++vacias > 1000) throw IllegalStateException("El codificador no terminó") }
                }
            }
            for (i in 0 until n) {
                if (cancela) throw Cancelado()
                val t = i.toLong() * 1000000 / p.fps
                // Cierra las fuentes que ya pasaron.
                if (i % 15 == 0L) { val it = fs.entries.iterator(); while (it.hasNext()) { val q = it.next(); val cl = p.clips.firstOrNull { z -> z.id == q.key } ?: p.capas.firstOrNull { z -> z.id == q.key }; if (cl == null || cl.fin < t - 100000) { q.value.suelta(); it.remove() } } }
                rr.dibuja(p, t, p.ancho, p.alto, 0, p.ancho, p.alto) { k ->
                    val fu = fs.getOrPut(k.id) { if (k.imagen) FuenteImagen(c, k.src, 4096) else FuenteVideo(c, k.src, Math.max(0, k.fuente(t))) }
                    if (!fu.cuadro(k.fuente(t).coerceIn(0L, Math.max(0L, k.sal - 1000)), true) && !fu.lista) { val er = (fu as? FuenteVideo)?.error; throw IllegalStateException("No se pudo leer un clip" + (if (er != null) ": $er" else "")) }
                    fu
                }
                g.tiempo(w, t * 1000); if (!g.muestra(w)) throw IllegalStateException("El codificador se detuvo")
                drena(false); if (i % 5 == 0L) avance(0.1f + 0.9f * i / n)
            }
            e.signalEndOfInputStream(); drena(true); audioHasta(Long.MAX_VALUE); bien = true
        } finally {
            for (f in fs.values) try { f.suelta() } catch (x: Exception) { }
            try { r?.olvida(); egl?.cierra() } catch (x: Exception) { }
            try { enc?.stop() } catch (x: Exception) { }; try { enc?.release() } catch (x: Exception) { }; s?.release()
            try { if (arrancado) mux.stop() } catch (x: Exception) { if (bien) throw x }; try { mux.release() } catch (x: Exception) { }
            aud?.cierra()
        }
    }
    private class Muestras(val f: MediaFormat, val r: RandomAccessFile, val a: File) {
        var n = 0; var t = LongArray(4096); var l = IntArray(4096); var p = LongArray(4096)
        fun pon(d: ByteBuffer, us: Long) { if (n == t.size) { t = t.copyOf(n * 2); l = l.copyOf(n * 2); p = p.copyOf(n * 2) }; p[n] = r.filePointer; l[n] = d.remaining(); t[n] = us; r.channel.write(d); n++ }
        fun lee(i: Int, b: ByteBuffer) { r.channel.position(p[i]); while (b.hasRemaining()) if (r.channel.read(b) < 0) break }
        fun cierra() { r.close(); a.delete() }
    }
    private fun sonido(): Muestras? {
        m.esperaTodo(p); val mz = Mezclador(p, m)
        val f = MediaFormat.createAudioFormat(MediaFormat.MIMETYPE_AUDIO_AAC, HZ, 2); f.setInteger(MediaFormat.KEY_AAC_PROFILE, MediaCodecInfo.CodecProfileLevel.AACObjectLC); f.setInteger(MediaFormat.KEY_BIT_RATE, 256000); f.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 16384)
        val e = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_AUDIO_AAC); var r: Muestras? = null
        val a = File(c.cacheDir, "aac" + System.nanoTime()); val ra = RandomAccessFile(a, "rw"); val b = MediaCodec.BufferInfo(); val x = FloatArray(2048); var q = 0L; val tot = p.dur * HZ / 1000000; var fin = false
        try {
            e.configure(f, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE); e.start()
            while (true) {
                if (cancela) throw Cancelado()
                if (!fin) { val k = e.dequeueInputBuffer(5000); if (k >= 0) { val t = q * 1000000 / HZ
                    if (q >= tot) { e.queueInputBuffer(k, 0, 0, t, MediaCodec.BUFFER_FLAG_END_OF_STREAM); fin = true }
                    else { mz.mezcla(q, 1024, x); val d = e.getInputBuffer(k)!!; d.clear(); d.order(ByteOrder.LITTLE_ENDIAN); for (v in x) d.putShort(Math.round(v * 32767f).coerceIn(-32768, 32767).toShort()); e.queueInputBuffer(k, 0, 4096, t, 0); q += 1024; if (q % 102400 == 0L) avance(0.1f * q / tot) } } }
                val k = e.dequeueOutputBuffer(b, 5000)
                if (k == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) r = Muestras(e.outputFormat, ra, a)
                else if (k >= 0) {
                    if (b.size > 0 && b.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG == 0) { val d = e.getOutputBuffer(k)!!; d.position(b.offset); d.limit(b.offset + b.size); r!!.pon(d, Math.max(0, b.presentationTimeUs)) }
                    e.releaseOutputBuffer(k, false); if (b.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) return r
                }
            }
        } catch (z: Throwable) { ra.close(); a.delete(); throw z } finally { try { e.stop() } catch (z: Exception) { }; e.release() }
    }
}

/** Mantiene viva la exportación aunque se apague la pantalla. */
class ServicioExportar : Service() {
    private var luz: PowerManager.WakeLock? = null
    override fun onBind(i: Intent?): IBinder? = null
    override fun onStartCommand(i: Intent?, fl: Int, id: Int): Int {
        val n = getSystemService(NotificationManager::class.java); n.createNotificationChannel(NotificationChannel("exp", "Exportar", NotificationManager.IMPORTANCE_LOW))
        startForeground(7, aviso(this, 0))
        val l = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "pachicut:exportar"); l.acquire(3 * 3600 * 1000L); luz = l
        return START_NOT_STICKY
    }
    override fun onDestroy() { try { luz?.release() } catch (x: Exception) { }; super.onDestroy() }
    companion object {
        fun aviso(c: Context, p: Int): Notification = Notification.Builder(c, "exp").setSmallIcon(R.drawable.ic_aviso).setContentTitle("PachiCut trabaja en tu video").setContentText("$p %").setProgress(100, p, false).setOngoing(true).setContentIntent(PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)).build()
        fun avanza(c: Context, p: Int) { try { c.getSystemService(NotificationManager::class.java).notify(7, aviso(c, p)) } catch (x: Exception) { } }
    }
}
