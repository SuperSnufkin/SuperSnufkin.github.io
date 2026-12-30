package org.supersnufkin.pachinotas

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaDataSource
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.os.Build
import android.os.SystemClock
import java.io.File

/** Graba notas de voz mientras la app está a la vista. */
class Grabadora(private val c: Context) {
    val temporal = File(c.cacheDir, "voz.m4a")
    private var r: MediaRecorder? = null
    private var desde = 0L
    private val niveles = ArrayList<Int>()
    val activa get() = r != null
    val ms get() = if (activa) SystemClock.elapsedRealtime() - desde else 0

    fun empezar() {
        temporal.delete(); if (c.filesDir.usableSpace < 30_000_000) throw IllegalStateException("Queda muy poco espacio en el teléfono")
        val m = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(c) else @Suppress("DEPRECATION") MediaRecorder()
        try {
            m.setAudioSource(MediaRecorder.AudioSource.MIC); m.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4); m.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            m.setAudioSamplingRate(44100); m.setAudioChannels(1); m.setAudioEncodingBitRate(96000); m.setOutputFile(temporal.path); m.prepare(); m.start()
        } catch (e: Exception) { m.release(); temporal.delete(); throw e }
        niveles.clear(); desde = SystemClock.elapsedRealtime(); r = m
    }
    fun nivel(): Int { val n = try { r?.maxAmplitude ?: 0 } catch (e: Exception) { 0 }; if (activa) niveles.add(n); return n }

    /** Devuelve la duración y el dibujo de la onda (40 valores de 0 a 99), o null si no quedó nada grabado. */
    fun terminar(): Pair<Long, List<Int>>? {
        val m = r ?: return null; val d = ms; r = null
        try { m.stop() } catch (e: Exception) { temporal.delete(); return null } finally { m.release() }
        if (temporal.length() == 0L) return null
        val x = niveles.ifEmpty { arrayListOf(0) }; val alto = maxOf(x.max(), 2000).toDouble()
        return d to (0 until 40).map { i -> val a = i * x.size / 40; val b = maxOf(a + 1, (i + 1) * x.size / 40); (Math.sqrt((a until b).maxOf { x[minOf(it, x.size - 1)] } / alto) * 99).toInt() }
    }
}

/** Reproduce una nota de voz. Si tiene candado la descifra por partes en la memoria, nunca en un archivo. */
class Reproductor(c: Context, private val error: () -> Unit) {
    private val am = c.getSystemService(AudioManager::class.java)
    private val at = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()
    private val foco = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT).setAudioAttributes(at).setOnAudioFocusChangeListener { if (it < 0) pausar() }.build()
    private var p: MediaPlayer? = null
    var id: String? = null; private set
    val suena get() = try { p?.isPlaying == true } catch (e: Exception) { false }
    val pos get() = try { p?.currentPosition ?: 0 } catch (e: Exception) { 0 }

    fun tocar(caja: Caja, ident: String, conCandado: Boolean, desde: Int, vel: Float) {
        if (id == ident && p != null) { if (suena && desde < 0) { pausar(); return } } else {
            soltar(); val m = MediaPlayer()
            try {
                m.setAudioAttributes(at)
                if (conCandado) m.setDataSource(Cifrado(caja.lector(ident))) else m.setDataSource(caja.archivo(ident).path)
                m.setOnCompletionListener { soltar() }; m.setOnErrorListener { _, _, _ -> soltar(); error(); true }; m.prepare(); p = m; id = ident
            } catch (e: Exception) { m.release(); error(); return }
        }
        if (desde >= 0) p?.seekTo(desde)
        am.requestAudioFocus(foco); p?.start(); velocidad(vel)
    }
    fun velocidad(v: Float) { try { if (suena) p?.let { it.playbackParams = it.playbackParams.setSpeed(v.coerceIn(0.5f, 2f)) } } catch (e: Exception) {} }
    fun pausar() { try { p?.pause() } catch (e: Exception) {}; am.abandonAudioFocusRequest(foco) }
    fun soltar() { p?.release(); p = null; id = null; am.abandonAudioFocusRequest(foco) }

    private class Cifrado(private val l: Boveda.Lector) : MediaDataSource() {
        override fun readAt(p: Long, b: ByteArray, o: Int, n: Int) = if (n == 0) 0 else l.leer(p, b, o, n)
        override fun getSize() = l.tam
        override fun close() = l.close()
    }
}
