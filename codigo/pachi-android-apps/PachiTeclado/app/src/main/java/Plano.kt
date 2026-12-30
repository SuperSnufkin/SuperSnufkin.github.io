package org.supersnufkin.pachiteclado

import kotlin.math.max
import kotlin.math.min

/** Lo mínimo para dibujar. Así el teclado se puede dibujar igual en el teléfono y en las pruebas. */
interface Lienzo {
    fun caja(x: Float, y: Float, w: Float, h: Float, r: Float, relleno: Int, borde: Int = 0, grueso: Float = 1f)
    fun texto(s: String, cx: Float, cy: Float, tam: Float, color: Int, negrita: Boolean = false, ancho: Float = 0f)
    fun emoji(s: String, cx: Float, cy: Float, tam: Float)
    fun linea(p: FloatArray, color: Int, grueso: Float)
}

class Tema(terminal: Boolean, ac: Int, ac2: Int) {
    private fun mez(a: Int, b: Int, f: Float): Int { var r = 0xFF shl 24; for (s in intArrayOf(16, 8, 0)) r = r or (((a shr s and 255) * f + (b shr s and 255) * (1 - f)).toInt() shl s); return r }
    val term = terminal; private val neg = 0xFF070B08.toInt()
    val fondo = if (terminal) 0xFF121814.toInt() else 0xFFE4E8EF.toInt(); val tecla = if (terminal) neg else -1; val func = if (terminal) mez(ac, neg, .16f) else 0xFFCDD4DF.toInt()
    val borde = if (terminal) mez(ac, neg, .4f) else 0; val txt = if (terminal) 0xFFE3EFE7.toInt() else 0xFF14213D.toInt(); val sub = if (terminal) 0xFF9DB5A6.toInt() else 0xFF4A566E.toInt()
    val ac = if (terminal) ac else 0xFF0B7A5E.toInt(); val oro = if (terminal) ac2 else 0xFFFFC928.toInt(); val sobre = 0xFF14213D.toInt(); val apretada = if (terminal) mez(ac, neg, .45f) else 0xFFAFB9C9.toInt(); val radio = if (terminal) 5f else 10f
    val globo = if (terminal) mez(ac, neg, .28f) else -1
}

class Tecla(val v: String, val peso: Float = 1f, val tipo: Int = LETRA, val mas: String = "") {
    var x = 0f; var y = 0f; var w = 0f; var h = 0f
    companion object { const val LETRA = 0; const val FUNC = 1; const val ORO = 2; const val ESPACIO = 3 }
}

/** Qué teclas hay en cada modo y dónde van. */
object Plano {
    private val MAS = mapOf("a" to "áàäâãåª", "e" to "éèëê€", "i" to "íìïî", "o" to "óòöôõøº", "u" to "úüùû", "n" to "ñń", "s" to "\$ßš§", "c" to "çć¢©", "y" to "ýÿ¥", "l" to "£ł", "r" to "®", "t" to "™", "z" to "ž", "1" to "¹½⅓¼", "2" to "²⅔", "3" to "³¾", "4" to "⁴", "5" to "⅝", "0" to "°∅",
        "." to ".,?!¿¡:;…", "," to ",;:'\"-", "?" to "¿", "!" to "¡", "-" to "–—·", "\"" to "“”«»", "'" to "‘’‹›", "(" to "[{<", ")" to "]}>", "\$" to "€£¥¢", "/" to "\\|", "+" to "±", "=" to "≠≈", "*" to "×•★", "%" to "‰", "@" to "@")
    fun t(v: String, p: Float = 1f, k: Int = Tecla.LETRA) = Tecla(v, p, k, MAS[v] ?: "")
    private fun f(v: String, p: Float = 1f) = Tecla(v, p, Tecla.FUNC)
    private fun l(s: String) = s.map { t(it.toString()) }

    fun filas(modo: String, numeros: Boolean, tipo: String): List<List<Tecla>> {
        val pie = { a: String -> listOf(f(a, 1.55f), f("emoji", 1.1f), t(if (tipo == "correo") "@" else if (tipo == "web") "/" else ","), Tecla(" ", 4.1f, Tecla.ESPACIO), t("."), Tecla("enter", 1.55f, Tecla.ORO)) }
        val num = l("1234567890").map { Tecla(it.v, 1f, Tecla.FUNC, it.mas) }
        return when (modo) {
            "letras" -> (if (numeros) listOf(num) else emptyList()) + listOf(l("qwertyuiop"), l("asdfghjklñ"), listOf(f("shift", 1.5f)) + l("zxcvbnm") + f("borrar", 1.5f), pie("?123"))
            "sim" -> (if (numeros) listOf(num) else emptyList()) + listOf(if (numeros) l("+×÷=/_€<>~") else l("1234567890"), l("@#\$&%-()*\""), listOf(f("=\\<", 1.5f)) + l("'¿?¡!:;") + f("borrar", 1.5f), pie("abc"))
            "sim2" -> (if (numeros) listOf(num) else emptyList()) + listOf(l("[]{}|\\^°•√"), l("£¥¢©®™§¶«»"), listOf(f("?123", 1.5f)) + l("—–…“”‘’") + f("borrar", 1.5f), pie("abc"))
            "num" -> listOf(l("123") + f("-"), l("456") + f(if (tipo == "tel") "+" else ","), l("789") + f("borrar"), listOf(f(if (tipo == "tel") "*" else "abc"), t("0"), if (tipo == "tel") f("#") else t("."), Tecla("enter", 1f, Tecla.ORO)))
            else -> listOf(listOf(f("abc", 1.55f), Tecla(" ", 6f, Tecla.ESPACIO), f("borrar", 1.55f), Tecla("enter", 1.55f, Tecla.ORO)))
        }
    }

    /** Reparte las filas en el espacio. d = densidad de pantalla. */
    fun acomodar(filas: List<List<Tecla>>, x0: Float, y0: Float, w: Float, alto: Float, d: Float): List<Tecla> {
        val sep = 5f * d; val fila = 7f * d; val h = (alto - fila * (filas.size - 1)) / filas.size; val r = ArrayList<Tecla>(); var y = y0; val unidad = (w + sep) / 10f
        for (f in filas) { val p = f.sumOf { it.peso.toDouble() }.toFloat(); val u = if (p in 9.5f..10.5f || filas.size == 4 && f.size == 4) (w + sep) / p else (w + sep) / max(p, 10f); var x = x0 + (w + sep - u * p) / 2; for (t in f) { t.x = x; t.y = y; t.w = t.peso * u - sep; t.h = h; x += t.peso * u; r.add(t) }; y += h + fila }
        return r
    }

    fun icono(z: Lienzo, n: String, cx: Float, cy: Float, s: Float, c: Int, g: Float) {
        fun p(vararg q: Float) = z.linea(FloatArray(q.size) { if (it % 2 == 0) cx + q[it] * s else cy + q[it] * s }, c, g)
        when (n) {
            "shift0", "shift1", "shift2" -> { p(0f, -.9f, .95f, .1f, .42f, .1f, .42f, .75f, -.42f, .75f, -.42f, .1f, -.95f, .1f, 0f, -.9f); if (n == "shift2") p(-.42f, 1.15f, .42f, 1.15f) }
            "borrar" -> { p(-.45f, -.7f, 1.05f, -.7f, 1.05f, .7f, -.45f, .7f, -1.1f, 0f, -.45f, -.7f); p(-.05f, -.28f, .52f, .28f); p(.52f, -.28f, -.05f, .28f) }
            "enter" -> { p(.95f, -.7f, .95f, .15f, -.85f, .15f); p(-.35f, -.35f, -.85f, .15f, -.35f, .65f) }
            "buscar" -> { p(*FloatArray(34) { val a = it / 2 * Math.PI / 8; (if (it % 2 == 0) -.15 + .6 * Math.cos(a) else -.15 + .6 * Math.sin(a)).toFloat() }); p(.3f, .3f, .9f, .9f) }
            "enviar" -> { p(-.9f, -.75f, .95f, 0f, -.9f, .75f, -.55f, 0f, -.9f, -.75f); p(-.55f, 0f, .3f, 0f) }
            "siguiente" -> { p(-.9f, 0f, .85f, 0f); p(.25f, -.6f, .85f, 0f, .25f, .6f) }
            "listo" -> p(-.85f, .05f, -.25f, .6f, .9f, -.6f)
            "emoji" -> { p(*FloatArray(50) { val a = it / 2 * Math.PI / 12; (if (it % 2 == 0) .95 * Math.cos(a) else .95 * Math.sin(a)).toFloat() }); p(-.33f, -.35f, -.33f, -.15f); p(.33f, -.35f, .33f, -.15f); p(-.45f, .25f, -.22f, .45f, 0f, .5f, .22f, .45f, .45f, .25f) }
        }
    }

    fun dibujar(z: Lienzo, l: List<Tecla>, t: Tema, d: Float, shift: Int, accion: String, idioma: String, apretadas: Set<Tecla>) {
        for (k in l) {
            val ap = k in apretadas; val activa = k.v == "shift" && shift > 0
            z.caja(k.x, k.y, k.w, k.h, t.radio * d, if (ap) t.apretada else if (k.tipo == Tecla.ORO) t.oro else if (activa) t.ac else if (k.tipo == Tecla.FUNC) t.func else t.tecla, if (k.tipo == Tecla.ORO || activa) 0 else t.borde, d)
            val cx = k.x + k.w / 2; val cy = k.y + k.h / 2; val c = if (k.tipo == Tecla.ORO) t.sobre else if (activa) (if (t.term) t.sobre else -1) else t.txt; val g = 2f * d; val s = min(9.5f * d, k.h * .23f)
            when (k.v) {
                "shift" -> icono(z, "shift$shift", cx, cy, s, c, g); "borrar", "emoji" -> icono(z, k.v, cx, cy, s, c, g); "enter" -> icono(z, accion, cx, cy, s, c, g)
                " " -> z.texto(if (t.term) idioma.lowercase() else idioma, cx, cy, 13f * d, t.sub)
                else -> { val x = if (shift > 0 && k.v.length == 1) k.v.uppercase() else k.v; z.texto(x, cx, cy, (if (k.v.length > 1) 15f else 22f) * d, c, k.v.length > 1, k.w * .9f) }
            }
        }
    }
}
