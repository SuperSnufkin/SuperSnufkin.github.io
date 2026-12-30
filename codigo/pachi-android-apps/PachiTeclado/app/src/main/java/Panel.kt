package org.supersnufkin.pachiteclado

import kotlin.math.max
import kotlin.math.min

/** Barra de sugerencias, fila de emojis y panel de emojis y emoticones. */
class Panel {
    var secciones: List<Pair<String, List<String>>> = emptyList(); var sec = 0; var y = 0f
    var recientes = listOf("😀", "😂", "😍", "🥲", "👍", "🙌", "📷", "❤️")
    companion object {
        val EMOTICONES = listOf("¯\\_(ツ)_/¯", "(•‿•)", "(｡◕‿◕｡)", "(づ｡◕‿‿◕｡)づ", "ʕ•ᴥ•ʔ", "(ಠ_ಠ)", "(╯°□°)╯︵ ┻━┻", "┬─┬ノ( º _ ºノ)", "(ง'̀-'́)ง", "(¬‿¬)", "(⌐■_■)", "( ͡° ͜ʖ ͡°)", "\\(^o^)/", "(^_^)", "(>_<)", "(T_T)", "(ʘ‿ʘ)", "(=^･ω･^=)", "♪┏(・o･)┛♪", "(っ˘ڡ˘ς)", ":)", ":(", ";)", ":D", "xD", ":P", ":O", ":'(", "<3", "-_-", "n_n", "u_u", "o_O", "\\m/")
    }
    val columnas get() = if (sec == 1) 2 else 8
    private fun lista() = if (sec == 0) recientes else secciones.getOrNull(sec)?.second ?: emptyList()
    fun celdaAlto(w: Float, d: Float) = if (sec == 1) 48f * d else min(w / 8, 52 * d)
    fun tope(w: Float, h: Float, d: Float) = max(0f, ((lista().size + columnas - 1) / columnas) * celdaAlto(w, d) - h)
    fun en(px: Float, py: Float, x0: Float, y0: Float, w: Float, d: Float): String? = lista().getOrNull(((py - y0 + y) / celdaAlto(w, d)).toInt() * columnas + ((px - x0) / (w / columnas)).toInt().coerceIn(0, columnas - 1))

    fun dibujarRejilla(z: Lienzo, t: Tema, x0: Float, y0: Float, w: Float, h: Float, d: Float) {
        val l = lista(); val a = celdaAlto(w, d); val c = columnas; val u = w / c; val i0 = (y / a).toInt() * c
        for (i in i0 until min(l.size, i0 + ((h / a).toInt() + 2) * c)) { val cx = x0 + (i % c + .5f) * u; val cy = y0 - y + (i / c + .5f) * a; if (sec == 1) { z.caja(cx - u / 2 + 3 * d, cy - a / 2 + 3 * d, u - 6 * d, a - 6 * d, t.radio * d, t.tecla, t.borde, d); z.texto(l[i], cx, cy, 16f * d, t.txt, false, u - 16 * d) } else z.emoji(l[i], cx, cy, 27f * d) }
        if (l.isEmpty()) z.texto("Aquí aparecerán los que uses", x0 + w / 2, y0 + h / 2, 15f * d, t.sub)
    }
    fun dibujarPestanas(z: Lienzo, t: Tema, x0: Float, y0: Float, w: Float, h: Float, d: Float) {
        val u = w / secciones.size; for ((i, s) in secciones.withIndex()) { val cx = x0 + (i + .5f) * u; if (i == sec) z.caja(cx - u / 2 + 2 * d, y0 + 3 * d, u - 4 * d, h - 6 * d, t.radio * d, t.tecla, t.borde, d); if (i == 1) z.texto(":)", cx, y0 + h / 2, 16f * d, t.txt, true) else z.emoji(s.first, cx, y0 + h / 2, 20f * d) }
    }
    fun dibujarBarra(z: Lienzo, t: Tema, s: List<Pair<String, Boolean>>, emo: String?, x0: Float, y0: Float, w: Float, h: Float, d: Float) {
        val e = if (emo != null) 48 * d else 0f; val u = (w - e) / 3
        for (i in 0 until min(3, s.size)) { z.texto(s[i].first, x0 + (i + .5f) * u, y0 + h / 2, 17f * d, if (s[i].second) t.ac else t.txt, s[i].second, u - 12 * d); if (i > 0) z.linea(floatArrayOf(x0 + i * u, y0 + h * .3f, x0 + i * u, y0 + h * .7f), t.sub, d * .8f) }
        if (emo != null) z.emoji(emo, x0 + w - e / 2, y0 + h / 2, 24f * d)
    }
    fun dibujarFila(z: Lienzo, x0: Float, y0: Float, w: Float, h: Float, d: Float) { val u = w / 8; for ((i, s) in recientes.take(8).withIndex()) z.emoji(s, x0 + (i + .5f) * u, y0 + h / 2, 23f * d) }
}
