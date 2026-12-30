package org.supersnufkin.pachimusicplayer

import org.json.JSONArray
import org.json.JSONObject

/** Una canción en la cola. Lleva sus datos para poder mostrarse aunque la biblioteca no esté cargada. */
class Pista(val id: Long, val t: String, val a: String, val al: String, val ai: Long, val d: Long, val u: Long) {
    fun json(): JSONObject = JSONObject().put("id", id).put("t", t).put("a", a).put("al", al).put("ai", ai).put("d", d).put("u", u)
    companion object { fun de(j: JSONObject) = Pista(j.getLong("id"), j.optString("t"), j.optString("a"), j.optString("al"), j.optLong("ai"), j.optLong("d"), j.getLong("u")) }
}

/**
 * Lo que está sonando y lo que sigue. Sin nada de Android para poder probarla.
 * Cada lugar de la cola tiene su propio número (u): así la misma canción puede estar dos veces.
 */
class Cola {
    companion object { const val NO = 0; const val TODO = 1; const val UNA = 2 }
    private var l = ArrayList<Pista>()        // en el orden en que suena
    private var orden = ArrayList<Long>()     // el orden original, para quitar el aleatorio
    var i = -1; private set
    var aleatorio = false; private set
    var repetir = TODO
    var version = 0; private set
    private var n = 0L

    val lista: List<Pista> get() = l
    val actual: Pista? get() = l.getOrNull(i)
    fun nuevoU() = ++n
    private fun cambio() { version++ }

    fun poner(x: List<Pista>, desde: Int, azar: Boolean) {
        orden = ArrayList(x.map { it.u }); aleatorio = azar
        val e = if (x.isEmpty()) -1 else if (desde in x.indices) desde else if (azar) x.indices.random() else 0
        if (azar && e >= 0) { l = ArrayList(listOf(x[e]) + (x.filterIndexed { k, _ -> k != e }).shuffled()); i = 0 } else { l = ArrayList(x); i = e }
        cambio()
    }
    fun ponerAleatorio(si: Boolean) {
        if (si == aleatorio) return; aleatorio = si; val a = actual
        if (a != null) {
            if (si) { l = ArrayList(listOf(a) + l.filter { it !== a }.shuffled()); i = 0 }
            else { val p = HashMap<Long, Int>(); orden.forEachIndexed { k, u -> p[u] = k }; l = ArrayList(l.sortedBy { p[it.u] ?: Int.MAX_VALUE }); i = l.indexOf(a) }
        }
        cambio()
    }
    /** Lugar de la canción que sigue, o -1 si ya no hay. auto: terminó sola, no la adelantó el usuario. */
    fun queSigue(auto: Boolean): Int = when { l.isEmpty() -> -1; auto && repetir == UNA -> i; i + 1 < l.size -> i + 1; repetir == NO && auto -> -1; repetir == NO -> -1; else -> 0 }
    fun ir(k: Int): Boolean { if (k !in l.indices) return false; i = k; cambio(); return true }
    fun irA(u: Long) = ir(l.indexOfFirst { it.u == u })
    fun anterior(): Int = if (l.isEmpty()) -1 else if (i > 0) i - 1 else if (repetir == NO) 0 else l.size - 1

    fun despues(x: List<Pista>) { meter(x, i + 1) }
    fun alFinal(x: List<Pista>) { meter(x, l.size) }
    private fun meter(x: List<Pista>, k: Int) {
        if (x.isEmpty()) return
        val o = if (k == l.size) orden.size else (actual?.let { orden.indexOf(it.u) + 1 } ?: 0)
        l.addAll(k, x); orden.addAll(o, x.map { it.u }); if (i < 0) i = 0; cambio()
    }
    /** Mueve un lugar a otro; lo que suena sigue siendo lo mismo. */
    fun mover(de: Int, a: Int) {
        if (de !in l.indices || a !in l.indices || de == a) return; val s = actual
        l.add(a, l.removeAt(de)); if (!aleatorio) orden = ArrayList(l.map { it.u }); i = l.indexOf(s); cambio()
    }
    /** Quita un lugar. Devuelve true si era el que estaba sonando. */
    fun quitar(u: Long): Boolean {
        val k = l.indexOfFirst { it.u == u }; if (k < 0) return false; val era = k == i
        l.removeAt(k); orden.remove(u); if (k < i) i-- else if (era && i >= l.size) i = if (l.isEmpty()) -1 else 0; cambio(); return era
    }
    /** Deja solo lo que suena. */
    fun limpiar() { val a = actual; l = if (a == null) ArrayList() else arrayListOf(a); orden = ArrayList(l.map { it.u }); i = if (a == null) -1 else 0; cambio() }

    fun json(): JSONObject = JSONObject().put("l", JSONArray(l.map { it.json() })).put("o", JSONArray(orden)).put("i", i).put("az", aleatorio).put("r", repetir)
    fun leer(j: JSONObject) {
        val a = j.getJSONArray("l"); l = ArrayList((0 until a.length()).map { Pista.de(a.getJSONObject(it)) }); val o = j.getJSONArray("o"); orden = ArrayList((0 until o.length()).map { o.getLong(it) })
        i = j.getInt("i").let { if (it in l.indices) it else if (l.isEmpty()) -1 else 0 }; aleatorio = j.optBoolean("az"); repetir = j.optInt("r", TODO); n = l.maxOfOrNull { it.u } ?: 0; cambio()
    }
}
