package org.supersnufkin.pachiteclado

import java.io.BufferedReader
import kotlin.math.abs
import kotlin.math.min

/** Diccionario, correcciones y palabras aprendidas. Sin nada de Android para poder probarlo. */
class Lexico(r: BufferedReader) {
    class Sug(val t: String, val puntos: Float, val costo: Float)

    private val pal: Array<String>; private val pes: IntArray; private val llano: Array<String>
    private val porLlano: IntArray // índices ordenados por la forma sin acentos
    private val donde = HashMap<String, Int>()
    /** Palabra → veces. Solo en el teléfono. */
    val mias = HashMap<String, Int>()
    /** «palabra siguiente» → veces. */
    val pares = HashMap<String, HashMap<String, Int>>()

    init {
        val p = ArrayList<String>(110_000); val q = ArrayList<Int>(110_000)
        r.useLines { for (l in it) { val i = l.indexOf(' '); if (i > 0) { p.add(l.substring(0, i)); q.add(l.substring(i + 1).toInt()) } } }
        pal = p.toTypedArray(); pes = q.toIntArray(); llano = Array(pal.size) { llanar(pal[it]) }
        for (i in pal.indices) donde[pal[i]] = i
        porLlano = pal.indices.sortedBy { llano[it] }.toIntArray()
    }

    companion object {
        fun llanar(s: String): String { val b = StringBuilder(s.length); for (c in s) b.append(when (c.lowercaseChar()) { 'á', 'à', 'â', 'ä', 'ã' -> 'a'; 'é', 'è', 'ê', 'ë' -> 'e'; 'í', 'ì', 'î', 'ï' -> 'i'; 'ó', 'ò', 'ô', 'ö', 'õ' -> 'o'; 'ú', 'ù', 'û', 'ü' -> 'u'; 'ñ' -> 'n'; 'ç' -> 'c'; else -> c.lowercaseChar() }); return b.toString() }
        private val FILAS = arrayOf("qwertyuiop", "asdfghjklñ", "zxcvbnm")
        private val PX = FloatArray(128) { -9f }; private val PY = FloatArray(128) { -9f }
        init { for ((y, f) in FILAS.withIndex()) for ((x, c) in f.withIndex()) if (c.code < 128) { PX[c.code] = x + if (y == 2) 1.5f else 0f; PY[c.code] = y.toFloat() } }
        /** Cambiar una letra por la de al lado cuesta menos que por una lejana. */
        private fun cambio(a: Char, b: Char): Float {
            if (a == b) return 0f; if (a.code > 127 || b.code > 127 || PX[a.code] < 0 || PX[b.code] < 0) return 1f
            val dx = abs(PX[a.code] - PX[b.code]); val dy = abs(PY[a.code] - PY[b.code])
            if (dx <= 1.1f && dy <= 1f) return .55f
            return if (a == 'b' && b == 'v' || a == 'v' && b == 'b' || (a in "csz" && b in "csz") || (a in "gj" && b in "gj") || (a in "yl" && b in "yl")) .6f else 1f
        }
        fun mayus(patron: String, s: String): String = if (patron.length > 1 && patron.all { !it.isLetter() || it.isUpperCase() }) s.uppercase() else if (patron.isNotEmpty() && patron[0].isUpperCase()) s.replaceFirstChar { it.uppercase() } else s
    }

    private val f0 = FloatArray(40); private val f1 = FloatArray(40); private val f2 = FloatArray(40)
    /** Distancia de edición con letras vecinas, dobles y cambiadas de orden; se rinde al pasar del tope. */
    private fun distancia(a: String, b: String, tope: Float): Float {
        val n = a.length; val m = b.length; if (m > 38 || n > 38) return 99f; var p2 = f0; var p = f1; var c = f2
        for (j in 0..m) p[j] = j * .9f
        for (i in 1..n) {
            c[0] = i * .9f; var mejor = c[0]
            for (j in 1..m) {
                val x = a[i - 1]; val y = b[j - 1]
                var v = p[j - 1] + cambio(x, y)
                v = min(v, p[j] + if (i > 1 && a[i - 2] == x) .45f else if (j < m && cambio(x, y) < .6f && x != y) .65f else .85f) // letra de más
                v = min(v, c[j - 1] + if (j > 1 && b[j - 2] == y) .45f else if (y == 'h') .4f else if (y in "aeiou") .58f else .8f) // letra que falta
                if (i > 1 && j > 1 && x == b[j - 2] && a[i - 2] == y && x != y) v = min(v, p2[j - 2] + .55f)
                c[j] = v; if (v < mejor) mejor = v
            }
            if (mejor > tope) return 99f
            val t = p2; p2 = p; p = c; c = t
        }
        return p[m]
    }

    @Synchronized fun conocida(s: String): Boolean = donde.containsKey(s) || donde.containsKey(s.lowercase()) || (mias[s] ?: mias[s.lowercase()] ?: 0) >= 2 || donde.containsKey(s.lowercase().replaceFirstChar { it.uppercase() }) && s[0].isUpperCase()
    private fun peso(w: String): Int { val i = donde[w]; val m = mias[w] ?: 0; return maxOf(if (i != null) pes[i] else 0, if (m > 0) min(235, 120 + m * 12) else 0) }
    private fun bono(antes: String, w: String): Float = (pares[antes.lowercase()]?.get(w) ?: 0).let { if (it == 0) 0f else 45f + min(it, 8) * 8f }

    /** Lo más probable para lo escrito hasta ahora. */
    @Synchronized fun sugerir(escrito: String, antes: String, max: Int = 3, corrige: Boolean = false): List<Sug> {
        if (escrito.isEmpty()) return siguientes(antes, max)
        val e = escrito.lowercase(); val l = llanar(e); val m = HashMap<String, Sug>(); val dedo = if (corrige) 0f else if (l.length <= 4) .5f else .2f // mientras se escribe, primero las terminaciones
        fun meter(w: String, costo: Float, cola: Int) { val p = peso(w); if (p == 0 && w != e) return; val s = p + bono(antes, w) - costo * 115f - min(cola, 6) * 7f; val v = m[w]; if (v == null || v.puntos < s) m[w] = Sug(w, s, costo) }
        fun acento(w: String): Float { var c = 0f; for (i in 0 until min(e.length, w.length)) if (e[i] != w[i]) c += if (e[i] == llanar(w[i].toString())[0]) (if (w[i] == 'ñ') .22f else .12f) else .5f; return c }
        // terminaciones
        var a = 0; var b = porLlano.size; while (a < b) { val q = (a + b) ushr 1; if (llano[porLlano[q]] < l) a = q + 1 else b = q }
        val tops = ArrayList<Int>(); var k = a
        while (k < porLlano.size && llano[porLlano[k]].startsWith(l)) { val i = porLlano[k++]; if (pes[i] == 0) continue; if (llano[i].length == l.length) meter(pal[i], acento(pal[i].lowercase()), 0) else { if (tops.size < 12) { tops.add(i); if (tops.size == 12) tops.sortBy { pes[it] } } else if (pes[i] > pes[tops[0]]) { var x = 0; while (x + 1 < 12 && pes[tops[x + 1]] < pes[i]) { tops[x] = tops[x + 1]; x++ }; tops[x] = i } } }
        for (i in tops) meter(pal[i], acento(pal[i].lowercase()) + if (l.length == 1) .35f else .18f, llano[i].length - l.length)
        for (w in mias.keys) { val q = llanar(w); if (q.startsWith(l) && (mias[w]!! >= 2)) meter(w, acento(w.lowercase()), q.length - l.length) }
        // errores de dedo
        if (l.length >= 3) {
            val tope = if (l.length <= 4) 1.05f else if (l.length <= 7) 1.7f else 2.1f
            for (i in pal.indices) { val q = llano[i]; if (pes[i] < 40 || abs(q.length - l.length) > 2 || q == l) continue; if (q[0] != l[0] && cambio(q[0], l[0]) > .7f && !(q.length > 1 && (q[1] == l[0] || l[1] == q[0]))) continue; val d = distancia(l, q, tope); if (d <= tope) meter(pal[i], d + acentos(e, pal[i]) + .05f + dedo, 0) }
            if ('k' in l) { val q = l.replace(Regex("k(?=[ei])"), "qu").replace('k', 'c'); var x = 0; var y = porLlano.size; while (x < y) { val z = (x + y) ushr 1; if (llano[porLlano[z]] < q) x = z + 1 else y = z }; while (x < porLlano.size && llano[porLlano[x]] == q) meter(pal[porLlano[x++]], .3f, 0) }
            for (w in mias.keys) if (mias[w]!! >= 2) { val q = llanar(w); if (abs(q.length - l.length) <= 2 && q != l) { val d = distancia(l, q, tope); if (d <= tope) meter(w, d, 0) } }
        }
        return m.values.sortedByDescending { it.puntos }.take(max)
    }
    /** Si la persona sí puso acentos, no se los quitamos. */
    private fun acentos(e: String, w: String): Float { val a = e.count { it in "áéíóúñ" }; return if (a > 0 && w.none { it in "áéíóúñ" }) .4f else 0f }

    /** La corrección para poner al terminar la palabra, o null si conviene dejarla como está. */
    @Synchronized fun corregir(escrito: String, antes: String): String? { // la misma palabra se pregunta al sugerir y al poner el espacio
        if (escrito == cW && antes == cA) return cR
        val r = decidir(escrito, antes); cW = escrito; cA = antes; cR = r; return r
    }
    private var cW = ""; private var cA = ""; private var cR: String? = null
    @Synchronized fun aprendidas(): List<String> = mias.filter { it.value >= 2 }.keys.sortedBy { it.lowercase() }

    private fun decidir(escrito: String, antes: String): String? {
        if (escrito.length < 2 || escrito.any { !it.isLetter() } || conocida(escrito)) return null
        if (escrito.drop(1).any { it.isUpperCase() } && !escrito.all { it.isUpperCase() }) return null // iPhone, McCartney
        if (Regex("(ja|je|ji|ha|jj|haha){2,}j?a?", RegexOption.IGNORE_CASE).matches(escrito)) return null
        val l = llanar(escrito); val s = sugerir(escrito, antes, 12, true).filter { it.t != escrito.lowercase() && llanar(it.t).let { q -> !(q.length > l.length && q.startsWith(l)) || q.length == l.length } }
        val a = s.firstOrNull() ?: return null
        val tope = when { escrito.length == 2 -> .25f; escrito.length <= 4 -> .72f; escrito.length <= 7 -> 1.25f; else -> 1.75f }
        if (a.costo > tope || a.puntos < if (a.costo < .7f) -30f else 0f) return null
        val b = s.getOrNull(1); if (a.costo > .5f && b != null && a.puntos - b.puntos < 6f && b.costo <= a.costo) return null // demasiado parejo para decidir
        return mayus(escrito, a.t)
    }

    @Synchronized fun siguientes(antes: String, max: Int): List<Sug> = (pares[antes.lowercase()] ?: HashMap()).entries.filter { it.value >= 2 }.sortedByDescending { it.value }.take(max).map { Sug(it.key, it.value.toFloat(), 0f) }

    /** Aprende una palabra que ya se escribió. Los números, correos y claves no se aprenden. */
    @Synchronized fun aprender(w: String, antes: String, fuerte: Boolean = false) {
        cW = ""; if (w.length !in 1..24 || w.any { !it.isLetter() }) return
        val x = if (conocida(w.lowercase()) || w[0].isUpperCase() && w.drop(1).all { it.isLowerCase() } && antes.isEmpty()) w.lowercase() else w
        if (!donde.containsKey(x) && !donde.containsKey(x.replaceFirstChar { it.uppercase() }) && x.length > 1) { mias[x] = min(99, (mias[x] ?: 0) + if (fuerte) 2 else 1); if (mias.size > 4000) mias.entries.filter { it.value == 1 }.take(500).map { it.key }.forEach { mias.remove(it) } }
        if (antes.isNotEmpty() && antes.all { it.isLetter() }) { val p = pares.getOrPut(antes.lowercase()) { HashMap() }; p[x] = min(99, (p[x] ?: 0) + 1); if (p.size > 30) p.entries.minByOrNull { it.value }?.let { p.remove(it.key) }; if (pares.size > 5000) pares.keys.take(500).forEach { pares.remove(it) } }
    }
    @Synchronized fun olvidar(w: String?) { cW = ""; if (w == null) { mias.clear(); pares.clear() } else { mias.remove(w); pares.remove(w.lowercase()); pares.values.forEach { it.remove(w) } } }
    @Synchronized fun guardar(): String = buildString { for ((k, v) in mias) append("p ").append(k).append(' ').append(v).append('\n'); for ((a, m) in pares) for ((b, v) in m) append("s ").append(a).append(' ').append(b).append(' ').append(v).append('\n') }
    @Synchronized fun cargar(s: String) { mias.clear(); pares.clear(); for (l in s.lineSequence()) { val p = l.split(' '); try { if (p[0] == "p" && p.size == 3) mias[p[1]] = p[2].toInt(); if (p[0] == "s" && p.size == 4) pares.getOrPut(p[1]) { HashMap() }[p[2]] = p[3].toInt() } catch (e: Exception) {} } }
}
