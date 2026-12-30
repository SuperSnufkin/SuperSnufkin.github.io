package org.supersnufkin.pachimusicplayer

import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.channels.FileChannel

/** Busca la letra que viene dentro del archivo: MP3 (ID3v2), FLAC, M4A, OGG y Opus. Sin nada de Android para poder probarlo. */
object Etiquetas {
    private const val MAX = 40_000_000
    private class F(val c: FileChannel) {
        fun leer(p: Long, n: Int): ByteArray { if (n < 0 || n > MAX || p < 0 || p + n > c.size()) throw IllegalStateException(); val b = ByteBuffer.allocate(n); var q = p; while (b.hasRemaining()) { val x = c.read(b, q); if (x < 0) throw IllegalStateException(); q += x }; return b.array() }
    }
    private fun u(b: ByteArray, i: Int) = b[i].toInt() and 255
    private fun be(b: ByteArray, i: Int, n: Int): Long { var r = 0L; for (k in 0 until n) r = r shl 8 or u(b, i + k).toLong(); return r }
    private fun le(b: ByteArray, i: Int) = u(b, i).toLong() or (u(b, i + 1).toLong() shl 8) or (u(b, i + 2).toLong() shl 16) or (u(b, i + 3).toLong() shl 24)
    private fun seguro(b: ByteArray, i: Int) = u(b, i) shl 21 or (u(b, i + 1) shl 14) or (u(b, i + 2) shl 7) or u(b, i + 3)

    fun letra(ruta: String) = RandomAccessFile(ruta, "r").use { letra(it.channel) }
    /** Texto de la letra (con tiempos si los trae) o null. */
    fun letra(c: FileChannel): String? = try {
        val f = F(c); val h = f.leer(0, 12); val t = String(h, Charsets.ISO_8859_1)
        when { t.startsWith("ID3") -> id3(f) ?: flac(f, 10L + seguro(f.leer(0, 10), 6)); t.startsWith("fLaC") -> flac(f, 0); t.startsWith("OggS") -> ogg(f); t.substring(4, 8) == "ftyp" -> m4a(f); else -> null }?.takeIf { it.isNotBlank() }
    } catch (e: Exception) { null }

    private fun id3(f: F): String? {
        val h = f.leer(0, 10); val v = u(h, 3); val n = seguro(h, 6); var b = f.leer(10, n); if (v !in 2..4) return null
        if (u(h, 5) and 0x80 != 0 && v < 4) b = sinRelleno(b)
        var p = 0; if (u(h, 5) and 0x40 != 0 && v >= 3) p = if (v == 4) seguro(b, 0) else be(b, 0, 4).toInt() + 4
        var suelta: String? = null; val c = if (v == 2) 6 else 10
        while (p + c <= b.size && u(b, p) != 0) {
            val id = String(b, p, if (v == 2) 3 else 4, Charsets.ISO_8859_1); val m = if (v == 2) be(b, p + 3, 3).toInt() else if (v == 4) seguro(b, p + 4) else be(b, p + 4, 4).toInt(); if (m < 0 || p + c + m > b.size) break
            if (m > 5) {
                var x = b.copyOfRange(p + c, p + c + m); if (v == 4) { val g = u(b, p + 9); if (g and 0x01 != 0) x = x.copyOfRange(4, x.size); if (g and 0x02 != 0) x = sinRelleno(x) }
                if (id == "SYLT" || id == "SLT") sylt(x)?.let { return it }
                if (id == "USLT" || id == "ULT") { val e = u(x, 0); val (_, q) = texto(x, 4, e); val s = texto(x, q, e).first; if (s.isNotBlank() && suelta == null) suelta = s }
                if (id == "TXXX" || id == "TXX") { val e = u(x, 0); val (d, q) = texto(x, 1, e); if (d.uppercase() in CAMPOS && suelta == null) suelta = texto(x, q, e).first }
            }
            p += c + m
        }
        return suelta
    }
    private val CAMPOS = listOf("SYNCEDLYRICS", "LYRICS", "UNSYNCEDLYRICS", "UNSYNCED LYRICS")
    private fun sinRelleno(b: ByteArray): ByteArray { val s = java.io.ByteArrayOutputStream(b.size); var i = 0; while (i < b.size) { s.write(u(b, i)); if (u(b, i) == 255 && i + 1 < b.size && u(b, i + 1) == 0) i++; i++ }; return s.toByteArray() }
    /** Lee un texto hasta su final. Devuelve también dónde sigue. */
    private fun texto(b: ByteArray, p: Int, e: Int): Pair<String, Int> {
        val dos = e == 1 || e == 2; var q = p; while (q < b.size) { if (dos) { if (q + 1 >= b.size || u(b, q) == 0 && u(b, q + 1) == 0) break; q += 2 } else { if (u(b, q) == 0) break; q++ } }; q = minOf(q, b.size)
        val x = b.copyOfRange(p, q); val s = when (e) { 0 -> Textos.arreglar(String(x, Charsets.ISO_8859_1)); 1 -> if (x.size >= 2 && u(x, 0) == 0xFE) String(x, Charsets.UTF_16BE) else String(x, Charsets.UTF_16LE); 2 -> String(x, Charsets.UTF_16BE); else -> String(x, Charsets.UTF_8) }
        return s.removePrefix("\uFEFF") to minOf(b.size, q + if (dos) 2 else 1)
    }
    private fun sylt(b: ByteArray): String? {
        if (b.size < 7 || u(b, 4) != 2) return null // solo con tiempos en milisegundos
        val e = u(b, 0); var p = texto(b, 6, e).second; val s = StringBuilder()
        while (p < b.size) { val (t, q) = texto(b, p, e); if (q + 4 > b.size) break; val ms = be(b, q, 4); val x = t.trim('\n', '\r'); s.append("[%02d:%02d.%03d]".format(ms / 60000, ms / 1000 % 60, ms % 1000)).append(x).append('\n'); p = q + 4 }
        // Algunas vienen por sílabas: solo sirve si trae renglones
        return s.toString().takeIf { it.lines().size > 3 }
    }
    private fun flac(f: F, ini: Long): String? {
        if (String(f.leer(ini, 4), Charsets.ISO_8859_1) != "fLaC") return null; var p = ini + 4
        while (true) { val h = f.leer(p, 4); val n = be(h, 1, 3).toInt(); if (u(h, 0) and 127 == 4) return vorbis(f.leer(p + 4, n), 0); if (u(h, 0) and 128 != 0) return null; p += 4 + n }
    }
    private fun vorbis(b: ByteArray, ini: Int): String? {
        var p = ini + 4 + le(b, ini).toInt(); val n = le(b, p).toInt(); p += 4; val m = HashMap<String, String>()
        for (i in 0 until n) { val l = le(b, p).toInt(); if (l < 0 || p + 4 + l > b.size) break; val s = String(b, p + 4, l, Charsets.UTF_8); val k = s.substringBefore('=').uppercase(); if (k in CAMPOS && k !in m) m[k] = s.substringAfter('='); p += 4 + l }
        return CAMPOS.firstNotNullOfOrNull { m[it]?.takeIf { x -> x.isNotBlank() } }
    }
    private fun ogg(f: F): String? {
        var p = 0L; val s = java.io.ByteArrayOutputStream(); var paquete = 0
        while (paquete < 2 && s.size() < MAX) {
            val h = f.leer(p, 27); if (String(h, 0, 4, Charsets.ISO_8859_1) != "OggS") return null; val n = u(h, 26); val t = f.leer(p + 27, n); var q = p + 27 + n
            for (i in 0 until n) { val l = u(t, i); if (paquete == 1) s.write(f.leer(q, l)); q += l; if (l < 255) { paquete++; if (paquete == 2) break } }
            p = p + 27 + n + (0 until n).sumOf { u(t, it) }
        }
        val b = s.toByteArray(); val t = String(b, 0, minOf(8, b.size), Charsets.ISO_8859_1)
        return if (t == "OpusTags") vorbis(b, 8) else if (t.startsWith("\u0003vorbis")) vorbis(b, 7) else null
    }
    private fun m4a(f: F): String? {
        fun caja(a: Long, z: Long, n: String): Pair<Long, Long>? { var p = a; while (p + 8 <= z) { val h = f.leer(p, 8); var t = be(h, 0, 4); var c = 8L; if (t == 1L) { t = be(f.leer(p + 8, 8), 0, 8); c = 16 }; if (t == 0L) t = z - p; if (t < 8) return null; if (String(h, 4, 4, Charsets.ISO_8859_1) == n) return p + c to p + t; p += t }; return null }
        var x = 0L to f.c.size(); for (n in listOf("moov", "udta", "meta")) x = caja(x.first, x.second, n) ?: return null
        x = caja(x.first + 4, x.second, "ilst") ?: return null; x = caja(x.first, x.second, "\u00A9lyr") ?: return null; x = caja(x.first, x.second, "data") ?: return null
        return String(f.leer(x.first + 8, (x.second - x.first - 8).toInt()), Charsets.UTF_8)
    }
}
