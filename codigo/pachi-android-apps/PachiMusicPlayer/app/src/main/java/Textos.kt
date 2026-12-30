package org.supersnufkin.pachimusicplayer

import java.nio.ByteBuffer
import java.nio.charset.Charset
import java.nio.charset.CodingErrorAction

/** Repara nombres que se guardaron con un alfabeto y se leyeron con otro. Solo cambia lo que se muestra. */
object Textos {
    private val LATIN = Charset.forName("windows-1252"); private val CIRILICO = Charset.forName("windows-1251")
    private fun bytes(s: String): ByteArray? {
        val b = ByteArray(s.length)
        for ((i, c) in s.withIndex()) { b[i] = if (c.code < 256) c.code.toByte() else { val x = LATIN.newEncoder(); if (!x.canEncode(c)) return null; c.toString().toByteArray(LATIN)[0] } }
        return b
    }
    private fun alto(c: Char) = c.code in 0xC0..0xFF && c.code != 0xD7 && c.code != 0xF7
    private val PALABRA = Regex("[\\p{L}\u00A8\u00B8]+")

    fun arreglar(s: String): String {
        if (s.all { it.code < 128 }) return s
        // UTF-8 leído como latino: «CanciÃ³n»
        if (s.any { it == 'Ã' || it == 'Â' || it == 'Ð' || it == 'Ñ' || it == 'â' }) bytes(s)?.let { b ->
            try { val r = Charsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(b)).toString(); if (r.length < s.length && r.none { it.code in 0x80..0x9F }) return r } catch (e: Exception) {}
        }
        // Cirílico leído como latino: «Ôðåäåðèê». Una palabra larga solo de letras con acento no existe en otro idioma.
        val seguro = PALABRA.findAll(s).any { m -> m.value.length >= 4 && m.value.all(::alto) && m.value.any { it !in "ÁÉÍÓÚÜÑáéíóúüñ" } && cirilico(m.value) != null }
        if (!seguro) return s
        return PALABRA.replace(s) { m -> if (m.value.all { alto(it) || it == '\u00A8' || it == '\u00B8' }) cirilico(m.value) ?: m.value else m.value }
    }
    private fun cirilico(p: String): String? { val r = String(bytes(p) ?: return null, CIRILICO); return if (r.all { it.code in 0x400..0x45F } && (r.drop(1).all { it.isLowerCase() } || r.all { it.isUpperCase() })) r else null }

    fun descifrar(b: ByteArray): String { // archivos de texto: UTF-8, UTF-16 o latino
        if (b.size >= 2 && b[0] == 0xFF.toByte() && b[1] == 0xFE.toByte()) return String(b, 2, b.size - 2, Charsets.UTF_16LE)
        if (b.size >= 2 && b[0] == 0xFE.toByte() && b[1] == 0xFF.toByte()) return String(b, 2, b.size - 2, Charsets.UTF_16BE)
        val s = try { Charsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(b)).toString() } catch (e: Exception) { arreglar(String(b, LATIN)) }
        return s.removePrefix("\uFEFF")
    }
}

/** Letra de una canción. ms = -1 si no trae tiempos. */
class Renglon(val ms: Long, val x: String)
object Letra {
    private val T = Regex("\\[(\\d{1,3}):(\\d{1,2})(?:[.:](\\d{1,3}))?]"); private val PAL = Regex("<\\d{1,3}:\\d{1,2}(?:[.:]\\d{1,3})?>")
    fun leer(s: String): List<Renglon> {
        val l = s.replace("\r\n", "\n").replace('\r', '\n').trim().split('\n'); val con = ArrayList<Renglon>(); var desfase = 0L
        for (r in l) {
            Regex("^\\[offset:\\s*([+-]?\\d+)]", RegexOption.IGNORE_CASE).find(r.trim())?.let { desfase = it.groupValues[1].toLong() }
            val q = r.trimStart(); var p = 0; val t = ArrayList<Long>()
            while (true) { val m = T.find(q, p) ?: break; if (m.range.first != p) break; val f = m.groupValues[3]; t.add(m.groupValues[1].toLong() * 60000 + m.groupValues[2].toLong() * 1000 + if (f.isEmpty()) 0 else f.padEnd(3, '0').toLong()); p = m.range.last + 1 }
            if (t.isNotEmpty()) { val x = q.substring(p).replace(PAL, "").trim(); t.forEach { con.add(Renglon(it, x)) } }
        }
        if (con.isNotEmpty()) return con.map { Renglon(maxOf(0, it.ms - desfase), it.x) }.sortedBy { it.ms }
        return l.filter { !Regex("^\\[(ar|ti|al|by|offset|length|re|ve|au|la|id):.*]$", RegexOption.IGNORE_CASE).matches(it.trim()) }.map { Renglon(-1, it.trim()) }.dropWhile { it.x.isEmpty() }
    }
}
