package org.supersnufkin.pachimicroos

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaRecorder
import android.net.Uri
import com.k2fsa.sherpa.onnx.EndpointConfig
import com.k2fsa.sherpa.onnx.EndpointRule
import com.k2fsa.sherpa.onnx.OnlineModelConfig
import com.k2fsa.sherpa.onnx.OnlineRecognizer
import com.k2fsa.sherpa.onnx.OnlineRecognizerConfig
import com.k2fsa.sherpa.onnx.OnlineTransducerModelConfig
import org.json.JSONObject
import java.nio.ByteOrder
import kotlin.math.sqrt

/** Voz a texto en español, dentro del teléfono. El modelo se carga la primera vez y se suelta si no se usa. */
object Dicta {
    private var rec: OnlineRecognizer? = null
    @Volatile private var hilo: Thread? = null
    private val suelta = Runnable { suelta() }

    @Synchronized private fun modelo(): OnlineRecognizer { Pachi.ui.removeCallbacks(suelta); return rec ?: OnlineRecognizer(Pachi.app.assets, OnlineRecognizerConfig(
        modelConfig = OnlineModelConfig(transducer = OnlineTransducerModelConfig("dicta/encoder.onnx", "dicta/decoder.onnx", "dicta/joiner.onnx"), tokens = "dicta/tokens.txt", numThreads = Runtime.getRuntime().availableProcessors().coerceIn(2, 4) / 2 + 1, modelType = "zipformer2"),
        endpointConfig = EndpointConfig(EndpointRule(false, 3f, 0f), EndpointRule(true, 1.1f, 0f), EndpointRule(false, 0f, 24f)), enableEndpoint = true)).also { rec = it } }
    @Synchronized fun suelta() { if (hilo == null && !ocupado) { rec?.release(); rec = null } }
    @Volatile private var ocupado = false
    private fun luego() { Pachi.ui.removeCallbacks(suelta); Pachi.ui.postDelayed(suelta, 120_000) }

    fun haz(p: Principal, a: JSONObject, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) {
        if (a.optInt("on") == 0) { hilo = null; return bien(1) }
        p.permisos(listOf(android.Manifest.permission.RECORD_AUDIO)) { ok -> if (!ok) mal(Aviso("Necesito permiso para el micrófono")) else Pachi.fondo.execute { try { empieza(); bien(1) } catch (e: Throwable) { mal(e) } } }
    }
    @SuppressLint("MissingPermission")
    private fun empieza() {
        if (hilo != null) return
        val m = modelo(); val hz = 16000; val n = AudioRecord.getMinBufferSize(hz, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT).coerceAtLeast(hz)
        val g = AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, hz, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, n)
        if (g.state != AudioRecord.STATE_INITIALIZED) { g.release(); falla("El micrófono está ocupado") }
        val t = Thread({ val s = m.createStream(); val yo = Thread.currentThread(); var ult = ""
            try { g.startRecording(); val b = ShortArray(1600)
                while (hilo === yo) { val k = g.read(b, 0, b.size); if (k <= 0) { Pachi.evento("dicta_mal", "Se perdió el micrófono"); break }
                    var q = 0.0; val f = FloatArray(k) { val v = b[it] / 32768f; q += v * v; v }; Pachi.evento("dicta_nivel", (sqrt(q / k) * 4).coerceAtMost(1.0)); s.acceptWaveform(f, hz); while (m.isReady(s)) m.decode(s)
                    val x = m.getResult(s).text.trim(); if (x != ult) { ult = x; Pachi.evento("dicta", jo("t" to x)) }; if (m.isEndpoint(s)) { if (x.isNotEmpty()) Pachi.evento("dicta", jo("t" to frase(x), "fin" to true)); m.reset(s); ult = "" } }
                s.acceptWaveform(FloatArray(hz * 3 / 2), hz); s.inputFinished(); while (m.isReady(s)) m.decode(s); val x = m.getResult(s).text.trim(); if (x.isNotEmpty()) Pachi.evento("dicta", jo("t" to frase(x), "fin" to true))
            } catch (e: Exception) { Pachi.evento("dicta_mal", "No se pudo escuchar") } finally { try { g.stop() } catch (e: Exception) {}; g.release(); s.release(); if (hilo === yo) hilo = null; luego() } }, "dicta")
        hilo = t; t.start()
    }
    /** Mayúscula al empezar y punto al final, si no trae. */
    private fun frase(t: String): String { val x = t.trim(); if (x.isEmpty()) return x; val a = x.replaceFirstChar { it.uppercase(Pachi.ES) }; return if (a.last() in ".!?…,;:") a else "$a." }

    class Tramo(val ini: Long, val fin: Long, val t: String)
    /** Pasa a texto un archivo entero. Devuelve las frases con su tiempo en milisegundos. */
    fun archivo(pon: (MediaExtractor) -> Unit, avance: (Float) -> Boolean = { true }): List<Tramo> {
        ocupado = true; val m = modelo(); val s = m.createStream(); val o = ArrayList<Tramo>(); var ms = 0L; var base = 0L; var h0 = 0 // la biblioteca cierra la app si la frecuencia cambia a media grabación
        fun saca() { val r = m.getResult(s); if (r.text.isNotBlank()) { val a = r.timestamps.firstOrNull() ?: 0f; val z = r.timestamps.lastOrNull() ?: a; o += Tramo(base + (a * 1000).toLong(), minOf(ms, base + (z * 1000).toLong() + 400), frase(r.text)) } }
        try {
            muestras(pon) { g, hz, hecho -> if (h0 == 0) h0 = hz; val f = if (hz == h0) g else FloatArray((g.size.toLong() * h0 / hz).toInt()) { g[(it.toLong() * hz / h0).toInt().coerceAtMost(g.size - 1)] }; s.acceptWaveform(f, h0); ms += g.size * 1000L / hz; while (m.isReady(s)) m.decode(s); if (m.isEndpoint(s)) { saca(); m.reset(s); base = ms }; avance(hecho) }
            val h = if (h0 == 0) 16000 else h0; s.acceptWaveform(FloatArray(h * 3 / 2), h); s.inputFinished(); while (m.isReady(s)) m.decode(s); saca()
        } finally { s.release(); ocupado = false; luego() }
        return o
    }
    /** Un trozo de voz ya separado, a 16 kHz. Lo usa PachiCut para los subtítulos. */
    fun tramo(a: FloatArray): String { ocupado = true; val m = modelo(); val s = m.createStream(); try { s.acceptWaveform(a, 16000); s.acceptWaveform(FloatArray(24000), 16000); s.inputFinished(); while (m.isReady(s)) m.decode(s); return m.getResult(s).text.trim().replaceFirstChar { it.uppercase(Pachi.ES) } } finally { s.release(); ocupado = false; luego() } }
    fun transcribe(f: java.io.File): String { // un párrafo cuando la pausa es larga
        val l = archivo({ it.setDataSource(f.path) }); val b = StringBuilder(); var ant = 0L
        for (x in l) { if (b.isNotEmpty()) b.append(if (x.ini - ant > 2500) "\n" else " "); b.append(x.t); ant = x.fin }; return b.toString()
    }
    /** Decodifica el sonido de cualquier archivo a mono, por trozos. Se detiene si [f] devuelve falso. */
    fun muestras(pon: (MediaExtractor) -> Unit, f: (FloatArray, Int, Float) -> Boolean) {
        val e = MediaExtractor(); pon(e); val i = (0 until e.trackCount).firstOrNull { e.getTrackFormat(it).getString(MediaFormat.KEY_MIME).orEmpty().startsWith("audio/") } ?: falla("No tiene sonido")
        val t = e.getTrackFormat(i); e.selectTrack(i); val tot = if (t.containsKey(MediaFormat.KEY_DURATION)) t.getLong(MediaFormat.KEY_DURATION) else 0L
        val d = MediaCodec.createDecoderByType(t.getString(MediaFormat.KEY_MIME)!!); d.configure(t, null, null, 0); d.start(); val x = MediaCodec.BufferInfo(); var ya = false; var hz = t.getInteger(MediaFormat.KEY_SAMPLE_RATE); var ca = t.getInteger(MediaFormat.KEY_CHANNEL_COUNT); var fl = false
        try { while (true) {
            if (!ya) { val k = d.dequeueInputBuffer(10_000); if (k >= 0) { val n = e.readSampleData(d.getInputBuffer(k)!!, 0); if (n < 0) { d.queueInputBuffer(k, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); ya = true } else { d.queueInputBuffer(k, 0, n, e.sampleTime, 0); e.advance() } } }
            val k = d.dequeueOutputBuffer(x, 10_000)
            if (k == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) { val q = d.outputFormat; hz = q.getInteger(MediaFormat.KEY_SAMPLE_RATE); ca = q.getInteger(MediaFormat.KEY_CHANNEL_COUNT); fl = q.containsKey(MediaFormat.KEY_PCM_ENCODING) && q.getInteger(MediaFormat.KEY_PCM_ENCODING) == AudioFormat.ENCODING_PCM_FLOAT }
            else if (k >= 0) { val b = d.getOutputBuffer(k)!!.order(ByteOrder.nativeOrder()); b.position(x.offset); b.limit(x.offset + x.size)
                val m = if (fl) { val q = b.asFloatBuffer(); FloatArray(q.remaining() / ca) { var s = 0f; repeat(ca) { s += q.get() }; s / ca } } else { val q = b.asShortBuffer(); FloatArray(q.remaining() / ca) { var s = 0f; repeat(ca) { s += q.get() }; s / ca / 32768f } }
                val sigue = m.isEmpty() || f(m, hz, if (tot > 0) (x.presentationTimeUs.toFloat() / tot).coerceIn(0f, 1f) else 0f); d.releaseOutputBuffer(k, false); if (!sigue || x.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) break }
        } } finally { try { d.stop() } catch (q: Exception) {}; d.release(); e.release() }
    }
    fun deUri(u: Uri): (MediaExtractor) -> Unit = { it.setDataSource(Pachi.app, u, null) }
}
