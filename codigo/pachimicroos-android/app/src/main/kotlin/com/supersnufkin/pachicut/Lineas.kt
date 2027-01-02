package com.supersnufkin.pachicut

/** Parte lo transcrito en líneas de subtítulo con sus tiempos. Sin nada de Android, para poder probarlo. */
class Linea(var ini: Long, var fin: Long, var txt: String, var en: String = "")

object Lineas {
    private val inventos = listOf("amara.org", "subtítulos realizados", "subtitulado por", "suscríbete al canal", "suscribete al canal", "gracias por ver el video", "thanks for watching", "subtitles by", "www.", "¡gracias por ver")
    /** Whisper inventa frases en los silencios y a veces repite. */
    fun limpia(s0: String): String {
        var s = s0.trim().replace(Regex("\\s+"), " ").replace(Regex("[\\[(][^\\])]{0,40}[\\])]"), "").replace("♪", "").trim()
        val b = s.lowercase(); if (inventos.any { b.contains(it) } && s.length < 90) return ""
        val w = s.split(" "); val r = ArrayList<String>(); var i = 0
        while (i < w.size) {
            r.add(w[i])
            for (n in 1..6) if (r.size >= n) { val u = r.subList(r.size - n, r.size).toList(); var k = i + 1; var v = 0; while (k + n <= w.size && w.subList(k, k + n) == u) { k += n; v++ }; if (v >= 2) { i = k - 1; break } }
            i++
        }
        s = r.joinToString(" "); if (s.none { it.isLetterOrDigit() }) return ""
        return s
    }
    /** Corta en trozos de hasta "max" letras: primero por frases y luego en partes parejas. */
    fun trozos(s: String, max: Int): List<String> {
        val frases = ArrayList<String>(); var a = ""
        for (x in s.split(" ").filter { it.isNotEmpty() }) { a = if (a.isEmpty()) x else "$a $x"; if (x.last() in ".?!…" && a.length > 3) { frases.add(a); a = "" } }
        if (a.isNotEmpty()) frases.add(a)
        val r = ArrayList<String>()
        for (f in frases) {
            if (r.isNotEmpty() && (f.length < 14 || r.last().length < 14) && r.last().length + f.length + 1 <= max) { r[r.size - 1] = r.last() + " " + f; continue }
            if (f.length <= max) { r.add(f); continue }
            val n = Math.ceil(f.length / max.toDouble()).toInt(); val w = f.split(" "); var b = ""; var hechas = 0; var usado = 0
            for ((i, x) in w.withIndex()) {
                val c = if (b.isEmpty()) x else "$b $x"; val meta = (f.length - usado) / Math.max(1, n - hechas).toFloat()
                // Se corta donde quede más parejo; una coma cercana gana.
                val coma = b.isNotEmpty() && b.last() in ",;:" && b.length > meta * 0.6f
                if (b.isNotEmpty() && (c.length > max || (hechas < n - 1 && (coma || c.length - meta > meta - b.length)))) { r.add(b); usado += b.length + 1; hechas++; b = x } else b = c
                if (i == w.size - 1) { if (b.length < 11 && r.isNotEmpty() && r.last().length + b.length < max * 1.4f) r[r.size - 1] = r.last() + " " + b else r.add(b) }
            }
        }
        return r
    }
    /** Reparte una traducción en n partes parecidas a los pesos dados. */
    fun reparte(s: String, pesos: List<Int>): List<String> {
        val w = s.split(" ").filter { it.isNotEmpty() }; val n = pesos.size; if (n == 1) return listOf(w.joinToString(" "))
        val tot = w.sumOf { it.length + 1 }.toFloat(); val pt = pesos.sum().toFloat(); val r = ArrayList<String>(); var i = 0; var ac = 0f; var meta = 0f
        for (k in 0 until n) {
            meta += pesos[k] / pt * tot; val b = StringBuilder(); val quedan = n - 1 - k
            while (i < w.size && (k == n - 1 || ((ac + (w[i].length + 1) / 2f) <= meta && w.size - i > quedan) || b.isEmpty())) { if (b.isNotEmpty()) b.append(' '); b.append(w[i]); ac += w[i].length + 1; i++ }
            r.add(b.toString())
        }
        return r
    }
    /** Tiempos por número de letras, ajustados a la pausa más cercana. "a" es mono a 16 kHz desde "ini". */
    fun tiempos(tr: List<String>, ini: Long, a: FloatArray): List<Linea> {
        val hop = 320; val n = a.size / hop; val e = FloatArray(n + 1); for (i in 0 until n) { var s = 0f; for (k in 0 until hop) { val v = a[i * hop + k]; s += v * v }; e[i] = s }
        val tot = tr.sumOf { it.length + 2 }.toFloat(); var ac = 0f; val r = ArrayList<Linea>(); var p = 0
        for ((k, x) in tr.withIndex()) {
            ac += x.length + 2; var q = Math.round(ac / tot * n)
            if (k < tr.size - 1) {
                val rad = 25; var m = Float.MAX_VALUE; var mq = q
                for (z in Math.max(p + 15, q - rad)..Math.min(n - 3, q + rad)) { val s = e[z - 1] + e[z] + e[z + 1] + Math.abs(z - q) * 0.002f; if (s < m) { m = s; mq = z } }
                q = mq
            } else q = n
            r.add(Linea(ini + p * 20000L, ini + q * 20000L, x)); p = q
        }
        return r
    }
}
