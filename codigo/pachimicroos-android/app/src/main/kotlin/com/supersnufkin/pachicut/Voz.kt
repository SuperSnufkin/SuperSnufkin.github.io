package com.supersnufkin.pachicut

import android.content.Context
import com.k2fsa.sherpa.onnx.*
import org.json.JSONArray
import org.json.JSONObject

/** Subtítulos automáticos en el teléfono: detecta voz, y transcribe en español. */
class Voz(private val c: Context, private val m: Medios) {
    @Volatile var cancela = false
    private class Tramo(val ini: Long, val a: FloatArray, var txt: String = "", var en: String = "")

    fun corre(p: Proyecto, lengua: String, traduce: Boolean, max: Int, avance: (String, Float) -> Unit): JSONArray {
        avance("Escuchando el sonido", 0f)
        m.esperaTodo(p); val mz = Mezclador(p, m, true); val tot = p.dur * HZ / 1000000
        val sc = SileroVadModelConfig(); sc.model = "dicta/vad.onnx"; sc.minSilenceDuration = 0.3f; sc.minSpeechDuration = 0.2f; sc.maxSpeechDuration = 14f; sc.windowSize = 512; sc.threshold = 0.45f
        val vc = VadModelConfig(); vc.sileroVadModelConfig = sc; vc.sampleRate = 16000; vc.numThreads = 1
        val vad = Vad(c.assets, vc); val ts = ArrayList<Tramo>()
        try {
            val b = FloatArray(1536 * 2); val x = FloatArray(512); var q = 0L; var y1 = 0f
            fun saca() { while (!vad.empty()) { val s = vad.front(); ts.add(Tramo(s.start * 1000000L / 16000, s.samples)); vad.pop() } }
            while (q < tot) {
                if (cancela) return JSONArray()
                mz.mezcla(q, 1536, b)
                for (i in 0 until 512) { var s = 0f; for (k in 0..2) { val v = (b[(i * 3 + k) * 2] + b[(i * 3 + k) * 2 + 1]) * 0.5f; y1 += (v - y1) * 0.62f; s += y1 }; x[i] = s / 3 }
                vad.acceptWaveform(x.copyOf()); saca(); q += 1536; if (q % 153600 == 0L) avance("Buscando la voz", 0.08f * q / tot)
            }
            vad.flush(); saca()
        } finally { vad.release() }
        if (ts.isEmpty()) return JSONArray()
        val largo = ts.sumOf { it.a.size }.toFloat(); avance("Cargando el reconocimiento", 0.08f); var h = 0f
        for (t in ts) { if (cancela) return JSONArray(); t.txt = Lineas.limpia(org.supersnufkin.pachimicroos.Dicta.tramo(t.a)); h += t.a.size; avance("Transcribiendo", 0.08f + 0.92f * h / largo) }
        val o = JSONArray(); var id = 0
        for (t in ts) {
            if (t.txt.isEmpty()) continue
            val l = Lineas.tiempos(Lineas.trozos(t.txt, max), t.ini, t.a); val en = if (t.en.isNotEmpty()) Lineas.reparte(t.en, l.map { it.txt.length }) else null
            for ((i, z) in l.withIndex()) o.put(JSONObject().put("id", "s" + System.nanoTime().toString(36) + id++).put("start", z.ini / 1000).put("end", Math.min(p.dur, z.fin + 120000) / 1000).put("text", z.txt).put("en", if (en != null) en[i] else if (lengua == "en") z.txt else ""))
        }
        // Que no se encimen.
        for (i in 0 until o.length() - 1) { val a = o.getJSONObject(i); val b = o.getJSONObject(i + 1); if (a.getLong("end") > b.getLong("start")) a.put("end", b.getLong("start")) }
        return o
    }
}
