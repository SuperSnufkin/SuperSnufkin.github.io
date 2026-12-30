package org.supersnufkin.pachi.medios

import java.nio.ByteBuffer
import java.nio.ByteOrder

/** Lectura directa de RAW y EXIF, sin nada de Android para poder probarla. */
object Cruda {
    val EXT = setOf("dng", "nef", "nrw", "cr2", "cr3", "crw", "arw", "srf", "sr2", "raf", "orf", "ori", "rw2", "raw", "rwl", "pef", "srw", "x3f", "3fr", "fff", "iiq", "erf", "kdc", "dcr", "mrw", "mef", "mos", "gpr")
    fun es(nombre: String) = nombre.substringAfterLast('.', "").lowercase() in EXT

    class Vista(val desde: Int, val ancho: Int, val alto: Int)

    /**
     * Busca los JPEG que la cámara deja dentro del RAW. Devuelve el más grande o, si se pide un
     * mínimo, el primero que lo alcance (basta para una miniatura y es mucho más rápido).
     */
    fun jpeg(b: ByteBuffer, minimo: Int = Int.MAX_VALUE): Vista? {
        val n = b.limit(); var i = 0; var mejor: Vista? = null
        val t = ByteArray(1 shl 16); var base = -1; var hay = 0
        fun en(p: Int): Int { if (base < 0 || p < base || p >= base + hay) { base = p; hay = minOf(t.size, n - p); val d = b.duplicate(); d.position(p); d.get(t, 0, hay) }; return t[p - base].toInt() and 255 }
        while (i < n - 12) {
            if (en(i) != 0xFF) { i++; continue }
            if (en(i + 1) != 0xD8 || en(i + 2) != 0xFF) { i++; continue }
            var p = i + 2; var w = 0; var h = 0; var bien = false
            for (k in 0 until 60) {
                if (p + 9 >= n || b.get(p).toInt() and 255 != 0xFF) break
                val m = b.get(p + 1).toInt() and 255
                if (m == 0xFF) { p++; continue }
                val l = ((b.get(p + 2).toInt() and 255) shl 8) or (b.get(p + 3).toInt() and 255)
                if (m == 0xDA) { bien = w > 0; break }
                if (l < 2 || m < 0xC0 && m != 0x01) break
                if (m in 0xC0..0xCF && m != 0xC4 && m != 0xC8 && m != 0xCC) {
                    val prof = b.get(p + 4).toInt(); val comp = b.get(p + 9).toInt()
                    if (m > 0xC2 || prof != 8 || (comp != 3 && comp != 1)) break // el RAW mismo viene como JPEG sin pérdida
                    h = ((b.get(p + 5).toInt() and 255) shl 8) or (b.get(p + 6).toInt() and 255); w = ((b.get(p + 7).toInt() and 255) shl 8) or (b.get(p + 8).toInt() and 255)
                }
                p += 2 + l
            }
            if (bien && w >= 100 && h >= 100) {
                if (mejor == null || w.toLong() * h > mejor.ancho.toLong() * mejor.alto) mejor = Vista(i, w, h)
                if (maxOf(w, h) >= minimo) return Vista(i, w, h)
                i = p
            } else i += 2
        }
        return mejor
    }

    /** Etiquetas EXIF de texto y número que Android no expone (lente, serie) y las demás útiles. */
    fun exif(b: ByteBuffer): Map<Int, String> {
        val r = LinkedHashMap<Int, String>()
        if (b.limit() > 64 && b.get(4).toInt() == 'f'.code && b.get(5).toInt() == 't'.code && b.get(8).toInt() == 'c'.code && b.get(9).toInt() == 'r'.code) { // CR3: cajas CMT1 y CMT2
            for (i in 0 until minOf(b.limit() - 64, 1 shl 17)) if (b.get(i).toInt() == 'C'.code && b.get(i + 1).toInt() == 'M'.code && b.get(i + 2).toInt() == 'T'.code && b.get(i + 3).toInt() in 49..50) leerTiff(b, i + 4, r)
        } else tiff(b).let { if (it >= 0) leerTiff(b, it, r) }
        return r
    }

    private fun leerTiff(b: ByteBuffer, base: Int, r: LinkedHashMap<Int, String>) {
        val d = b.duplicate(); d.order(if (d.get(base).toInt() == 'I'.code) ByteOrder.LITTLE_ENDIAN else ByteOrder.BIG_ENDIAN)
        val vistos = HashSet<Int>()
        fun ifd(o: Int, nivel: Int) {
            if (o <= 0 || nivel > 3 || !vistos.add(o) || base + o + 2 > d.limit()) return
            val c = d.getShort(base + o).toInt() and 0xFFFF; if (c > 400) return
            for (k in 0 until c) {
                val e = base + o + 2 + k * 12; if (e + 12 > d.limit()) return
                val tag = d.getShort(e).toInt() and 0xFFFF; val tipo = d.getShort(e + 2).toInt(); val num = d.getInt(e + 4)
                if (tag == 0x8769) { ifd(d.getInt(e + 8), nivel + 1); continue }
                val tam = intArrayOf(0, 1, 1, 2, 4, 8, 1, 1, 2, 4, 8, 4, 8).getOrElse(tipo) { 0 }; if (tam == 0 || num <= 0 || num > 2000 || tag in r) continue
                val p = if (tam * num <= 4) e + 8 else base + d.getInt(e + 8); if (p < 0 || p + tam * num > d.limit()) continue
                r[tag] = when (tipo) {
                    2 -> { val x = ByteArray(num); val q = d.duplicate(); q.position(p); q.get(x); String(x, Charsets.UTF_8).substringBefore('\u0000').trim() }
                    3 -> (0 until minOf(num, 4)).joinToString(" ") { (d.getShort(p + it * 2).toInt() and 0xFFFF).toString() }
                    4 -> (0 until minOf(num, 4)).joinToString(" ") { (d.getInt(p + it * 4).toLong() and 0xFFFFFFFFL).toString() }
                    5, 10 -> (0 until minOf(num, 4)).joinToString(" ") { d.getInt(p + it * 8).toString() + "/" + d.getInt(p + it * 8 + 4) }
                    else -> continue
                }
            }
        }
        try { ifd(d.getInt(base + 4), 0) } catch (e: Exception) { /* datos dañados: se queda lo leído */ }
    }

    private fun tiff(b: ByteBuffer): Int {
        fun u(p: Int) = b.get(p).toInt() and 255
        if (b.limit() < 32) return -1
        if (u(0) == 'I'.code && u(1) == 'I'.code || u(0) == 'M'.code && u(1) == 'M'.code) return 0
        var ini = if (u(0) == 0xFF && u(1) == 0xD8) 0 else if (u(0) == 'F'.code && u(1) == 'U'.code) jpeg(b)?.desde ?: return -1 else return -1 // RAF
        ini += 2
        while (ini + 12 < b.limit() && u(ini) == 0xFF) {
            val m = u(ini + 1); val l = (u(ini + 2) shl 8) or u(ini + 3)
            if (m == 0xE1 && u(ini + 4) == 'E'.code && u(ini + 5) == 'x'.code) return ini + 10
            if (m == 0xDA || l < 2) return -1
            ini += 2 + l
        }
        return -1
    }
}
