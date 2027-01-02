// PachiRAW. GPL-3.0-or-later
package com.supersnufkin.pachiraw

/** Donde va la marca de agua en una foto de W x H. Misma cuenta que lugares() en app.js. */
class Lugares(W: Int, H: Int, esc: Double, alto: Double, margen: Double, ax: Double, ay: Double, rep: Boolean) {
    val w: Int
    val h: Int
    val xy: IntArray
    init {
        val s = minOf(W, H).toDouble(); val mg = margen * s; var a = esc * s; var b = a * alto
        val k = minOf(1.0, (W - 2 * mg) / a, (H - 2 * mg) / b); a *= k; b *= k
        w = maxOf(1, Math.round(a).toInt()); h = maxOf(1, Math.round(b).toInt()); val l = ArrayList<Int>()
        if (!rep) { l.add(Math.round(mg + ax * (W - 2 * mg - a)).toInt()); l.add(Math.round(mg + ay * (H - 2 * mg - b)).toInt()) }
        else { val g = .16 * s; var y = -b / 2; var f = 0
            while (y < H) { var x = -a / 2 - (f and 1) * (a + g) / 2; while (x < W) { l.add(Math.round(x).toInt()); l.add(Math.round(y).toInt()); x += a + g }; y += b + g; f++ } }
        xy = l.toIntArray()
    }
}
