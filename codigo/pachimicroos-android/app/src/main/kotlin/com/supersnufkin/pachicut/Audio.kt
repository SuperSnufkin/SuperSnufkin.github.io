package com.supersnufkin.pachicut

import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel

/* Audio: todo se guarda como PCM de 48 kHz, estéreo, 16 bits, para poder saltar a cualquier punto,
   medir la forma de onda, buscar el ritmo y transcribir sin volver a decodificar. */

const val HZ = 48000

class Pcm(val archivo: File) {
    private val mapas = ArrayList<MappedByteBuffer>()
    val cuadros: Long
    init {
        val r = RandomAccessFile(archivo, "r")
        val n = r.length() / 4 * 4
        cuadros = n / 4
        var p = 0L
        while (p < n) { val l = minOf(TROZO, n - p); val m = r.channel.map(FileChannel.MapMode.READ_ONLY, p, l); m.order(ByteOrder.LITTLE_ENDIAN); mapas.add(m); p += l }
        r.close()
    }
    fun s(c: Long, ch: Int): Float {
        if (c < 0 || c >= cuadros) return 0f
        val b = c * 4 + ch * 2
        return mapas[(b / TROZO).toInt()].getShort((b % TROZO).toInt()) / 32768f
    }
    companion object { const val TROZO = 1L shl 28 }
}

/** Escribe PCM a 48 kHz estéreo desde cualquier frecuencia y número de canales. */
class EscritorPcm(f: File, private val hz: Int, private val canales: Int) {
    private val sal = java.io.BufferedOutputStream(java.io.FileOutputStream(f), 1 shl 16)
    private val paso = hz.toDouble() / HZ
    private var pos = 0.0
    private var base = 0L
    private val anillo = Array(2) { FloatArray(1 shl 12) }
    private var total = 0L
    private val corte = minOf(1.0, HZ.toDouble() / hz)
    var escritos = 0L
    private val tabla: Array<FloatArray>
    init {
        // Interpolación con sinc de 24 puntos en 256 fases.
        tabla = Array(257) { f0 ->
            val fr = f0 / 256.0; val k = FloatArray(N); var s = 0.0
            for (i in 0 until N) {
                val x = (i - N / 2 + 1) - fr
                val w = 0.5 + 0.5 * Math.cos(Math.PI * x / (N / 2 + 0.5))
                val v = if (Math.abs(x) < 1e-9) corte else Math.sin(Math.PI * x * corte) / (Math.PI * x)
                val y = if (Math.abs(x) > N / 2 + 0.5) 0.0 else v * w
                k[i] = y.toFloat(); s += y
            }
            for (i in 0 until N) k[i] = (k[i] / s).toFloat()
            k
        }
    }
    fun mete(l: Float, r: Float) {
        val i = (total and 4095).toInt(); anillo[0][i] = l; anillo[1][i] = r; total++
        if (hz == HZ) { while (base < total) { escribe(anillo[0][(base and 4095).toInt()], anillo[1][(base and 4095).toInt()]); base++ }; return }
        while (pos.toLong() + N / 2 < total) saca()
    }
    private fun saca() {
        val e = pos.toLong(); val k = tabla[((pos - e) * 256 + 0.5).toInt()]
        var a = 0f; var b = 0f
        for (i in 0 until N) { val q = e + i - N / 2 + 1; if (q >= 0 && q < total) { val z = (q and 4095).toInt(); a += anillo[0][z] * k[i]; b += anillo[1][z] * k[i] } }
        escribe(a, b); pos += paso
    }
    private fun escribe(a: Float, b: Float) { e16(a); e16(b); escritos++ }
    private fun e16(v: Float) { val s = Math.round(v * 32767f).coerceIn(-32768, 32767); sal.write(s and 255); sal.write((s shr 8) and 255) }
    fun corto(b: ByteBuffer) { b.order(ByteOrder.LITTLE_ENDIAN); while (b.remaining() >= canales * 2) mezcla { b.getShort() / 32768f } }
    fun flotante(b: ByteBuffer) { b.order(ByteOrder.LITTLE_ENDIAN); while (b.remaining() >= canales * 4) mezcla { b.getFloat() } }
    private inline fun mezcla(lee: () -> Float) {
        if (canales == 1) { val v = lee(); mete(v, v); return }
        var l = lee(); var r = lee()
        if (canales >= 6) { val c = lee() * 0.7f; lee(); val a = lee() * 0.7f; val d = lee() * 0.7f; l = (l + c + a) * 0.5f; r = (r + c + d) * 0.5f; for (i in 6 until canales) lee() }
        else for (i in 2 until canales) { val v = lee() * 0.5f; l += v; r += v }
        mete(l, r)
    }
    fun silencio(n: Long) { for (i in 0 until n) mete(0f, 0f) }
    fun cierra() { if (hz != HZ) while (pos < total) saca(); sal.close() }
    companion object { const val N = 24 }
}

object Analisis {
    /** Picos a 100 por segundo, un byte cada uno. */
    fun picos(p: Pcm): ByteArray {
        val n = ((p.cuadros + 479) / 480).toInt(); val r = ByteArray(n)
        for (i in 0 until n) {
            var m = 0f; var c = i * 480L; val f = minOf(c + 480, p.cuadros)
            while (c < f) { val v = Math.max(Math.abs(p.s(c, 0)), Math.abs(p.s(c, 1))); if (v > m) m = v; c += 3 }
            r[i] = Math.round(Math.min(1f, m) * 255).toByte()
        }
        return r
    }
    /** Volumen para llevar a un nivel parejo, como porcentaje. */
    fun nivel(p: Pcm, a: Long, b: Long): Float {
        val ic = a * HZ / 1000000; val fc = minOf(b * HZ / 1000000, p.cuadros)
        val rm = ArrayList<Double>(); var pico = 0.001f; var c = ic
        while (c + 4800 < fc) {
            var s = 0.0; var i = 0
            while (i < 4800) { val v = (p.s(c + i, 0) + p.s(c + i, 1)) / 2; s += v * v; val z = Math.abs(v); if (z > pico) pico = z; i += 2 }
            rm.add(s / 2400); c += 4800
        }
        if (rm.isEmpty()) return 100f
        rm.sort(); val alto = rm.subList(rm.size / 2, rm.size); val r = Math.sqrt(alto.sum() / alto.size)
        val g = Math.min(0.126 / Math.max(r, 1e-4), 0.95 / pico * 1.4)
        return (g * 100).toFloat().coerceIn(10f, 400f)
    }
    /** Golpes de la música en microsegundos. */
    fun ritmo(p: Pcm): LongArray {
        val h = 480; val n = (p.cuadros / h).toInt(); if (n < 300) return LongArray(0)
        val fl = FloatArray(n); var lp = 0f; var lp2 = 0f; var ea = 0f; var eb = 0f; var ec = 0f
        for (i in 0 until n) {
            var a = 0f; var b = 0f; var c = 0f
            for (k in 0 until h step 2) {
                val v = (p.s(i.toLong() * h + k, 0) + p.s(i.toLong() * h + k, 1)) * 0.5f
                lp += (v - lp) * 0.039f; lp2 += (v - lp2) * 0.35f
                a += lp * lp; b += (lp2 - lp) * (lp2 - lp); c += (v - lp2) * (v - lp2)
            }
            a = Math.log1p(200.0 * a).toFloat(); b = Math.log1p(200.0 * b).toFloat(); c = Math.log1p(200.0 * c).toFloat()
            fl[i] = Math.max(0f, a - ea) * 1.5f + Math.max(0f, b - eb) + Math.max(0f, c - ec)
            ea = a; eb = b; ec = c
        }
        fl[0] = 0f
        val m = FloatArray(n)
        for (i in 0 until n) { var s = 0f; var q = 0; for (k in -40..40) if (i + k in 0 until n) { s += fl[i + k]; q++ }; m[i] = Math.max(0f, fl[i] - s / q) }
        // Tempo entre 70 y 180 golpes por minuto, con preferencia cerca de 120.
        val tope = minOf(n, 6000); var mejor = 50; var mv = -1.0
        for (lag in 33..86) {
            var s = 0.0
            for (i in 0 until tope - lag) s += m[i] * (m[i + lag] + 0.5 * m[Math.min(tope - 1, i + lag * 2)] + 0.25 * m[Math.max(0, i + lag - 1)] + 0.25 * m[i + lag + 1 - (if (i + lag + 1 >= tope) 1 else 0)])
            val o = Math.log(lag / 50.0) / Math.log(2.0); s *= Math.exp(-0.5 * o * o / 0.36)
            if (s > mv) { mv = s; mejor = lag }
        }
        // Programación dinámica para seguir el pulso aunque varíe.
        val sc = FloatArray(n); val de = IntArray(n) { -1 }
        var med = 0.0; for (v in m) med += v; med /= n; val fuerza = (med * 60).toFloat()
        for (i in 0 until n) {
            var b = 0f; var bi = -1
            for (k in mejor / 2..mejor * 2) { val q = i - k; if (q < 0) break; val z = Math.log(k / mejor.toDouble()).toFloat(); val v = sc[q] - fuerza * z * z * 4; if (bi < 0 || v > b) { b = v; bi = q } }
            sc[i] = m[i] + (if (bi >= 0 && b > 0) b else 0f); de[i] = if (b > 0) bi else -1
        }
        var i = n - 1; for (k in Math.max(0, n - mejor * 2) until n) if (sc[k] > sc[i]) i = k
        val r = ArrayList<Long>(); while (i >= 0) { r.add(i * 10000L); i = de[i] }
        r.reverse(); return r.toLongArray()
    }
    /** Cambia la velocidad sin cambiar el tono (WSOLA). */
    fun estira(p: Pcm, a: Long, b: Long, vel: Double, f: File) {
        val ic = a * HZ / 1000000; val fc = b * HZ / 1000000; val w = 1920; val h = w / 2; val busca = 480
        val tot = ((fc - ic) / vel).toLong(); val sal = java.io.BufferedOutputStream(java.io.FileOutputStream(f), 1 shl 16)
        val cola = Array(2) { FloatArray(h) }; val v = FloatArray(w) { (0.5 - 0.5 * Math.cos(2 * Math.PI * it / w)).toFloat() }
        var hecho = 0L; var prev = -1L
        while (hecho < tot) {
            var q = ic + (hecho * vel).toLong()
            if (prev >= 0) {
                val nat = prev + h; var mb = -1e30; var mq = q; var d = -busca
                while (d <= busca) {
                    var s = 0.0; var e = 1e-6; var i = 0
                    while (i < h) { val x = p.s(nat + i, 0) + p.s(nat + i, 1); val y = p.s(q + d + i, 0) + p.s(q + d + i, 1); s += x * y; e += y * y; i += 8 }
                    s /= Math.sqrt(e); if (s > mb) { mb = s; mq = q + d }; d += 6
                }
                q = mq
            }
            for (i in 0 until h) {
                if (hecho + i >= tot) break
                for (c in 0..1) {
                    val x = if (prev < 0) p.s(q + i, c) else cola[c][i] + p.s(q + i, c) * v[i]
                    val s = Math.round(x * 32767f).coerceIn(-32768, 32767); sal.write(s and 255); sal.write((s shr 8) and 255)
                }
            }
            for (i in 0 until h) for (c in 0..1) cola[c][i] = p.s(q + h + i, c) * v[h + i]
            prev = q; hecho += h
        }
        sal.close()
    }
}

/** Filtro de segundo orden, para el ecualizador. */
class Biq(tipo: Int, fc: Double, q: Double, db: Double) {
    private val c = DoubleArray(5); private val z = DoubleArray(8)
    init {
        val w = 2 * Math.PI * fc / HZ; val cs = Math.cos(w); val al = Math.sin(w) / (2 * q); val a = Math.pow(10.0, db / 40)
        val b0: Double; val b1: Double; val b2: Double; val a0: Double; val a1: Double; val a2: Double
        when (tipo) {
            0 -> { b0 = (1 + cs) / 2; b1 = -(1 + cs); b2 = b0; a0 = 1 + al; a1 = -2 * cs; a2 = 1 - al }
            1 -> { b0 = (1 - cs) / 2; b1 = 1 - cs; b2 = b0; a0 = 1 + al; a1 = -2 * cs; a2 = 1 - al }
            2 -> { b0 = 1 + al * a; b1 = -2 * cs; b2 = 1 - al * a; a0 = 1 + al / a; a1 = -2 * cs; a2 = 1 - al / a }
            3 -> { val s = 2 * Math.sqrt(a) * al; b0 = a * (a + 1 - (a - 1) * cs + s); b1 = 2 * a * (a - 1 - (a + 1) * cs); b2 = a * (a + 1 - (a - 1) * cs - s); a0 = a + 1 + (a - 1) * cs + s; a1 = -2 * (a - 1 + (a + 1) * cs); a2 = a + 1 + (a - 1) * cs - s }
            else -> { val s = 2 * Math.sqrt(a) * al; b0 = a * (a + 1 + (a - 1) * cs + s); b1 = -2 * a * (a - 1 + (a + 1) * cs); b2 = a * (a + 1 + (a - 1) * cs - s); a0 = a + 1 - (a - 1) * cs + s; a1 = 2 * (a - 1 - (a + 1) * cs); a2 = a + 1 - (a - 1) * cs - s }
        }
        c[0] = b0 / a0; c[1] = b1 / a0; c[2] = b2 / a0; c[3] = a1 / a0; c[4] = a2 / a0
    }
    fun f(x: Float, ch: Int): Float {
        val k = ch * 2; val y = c[0] * x + z[k]
        z[k] = c[1] * x - c[3] * y + z[k + 1]; z[k + 1] = c[2] * x - c[4] * y
        return y.toFloat()
    }
    companion object {
        /** 1 voz clara, 2 sin graves, 3 más graves, 4 brillo, 5 teléfono, 6 lejano. */
        fun juego(n: Int): Array<Biq> = when (n) {
            1 -> arrayOf(Biq(0, 90.0, .7, 0.0), Biq(2, 250.0, 1.0, -3.0), Biq(2, 3200.0, .9, 4.0))
            2 -> arrayOf(Biq(0, 140.0, .7, 0.0), Biq(0, 140.0, .7, 0.0))
            3 -> arrayOf(Biq(3, 110.0, .7, 7.0))
            4 -> arrayOf(Biq(4, 6000.0, .7, 6.0))
            5 -> arrayOf(Biq(0, 450.0, .8, 0.0), Biq(1, 3000.0, .8, 0.0), Biq(2, 1500.0, 1.0, 6.0))
            6 -> arrayOf(Biq(1, 900.0, .7, 0.0), Biq(1, 1400.0, .7, 0.0))
            else -> emptyArray()
        }
    }
}

/** De dónde sale el PCM de cada fuente. En el teléfono lo da Medios; en las pruebas, un archivo. */
interface Sonidos { fun pcm(src: String): Pcm?; fun estirado(s: Sonido): Pcm? }

class Mezclador(val p: Proyecto, private val son: Sonidos, private val soloVoz: Boolean = false) {
    private class Voz(val s: Sonido, val musica: Boolean) { var eq = Biq.juego(s.eq) }
    private val voces = ArrayList<Voz>()
    private val hayBaja: Boolean
    private var sigue = -1L
    private var env = 0f
    init {
        if (!p.apagada("main")) for (c in p.clips) if (!c.imagen && !c.mudo) voces.add(Voz(c, false))
        if (!p.apagada("over")) for (c in p.capas) if (!c.imagen && !c.mudo) voces.add(Voz(c, false))
        val js = p.json.optJSONArray("audio").objs()
        for (i in p.audios.indices) { val s = p.audios[i]; if (!s.mudo && !p.apagada("a" + js[i].optInt("lane")) && (!soloVoz || s.voz)) voces.add(Voz(s, !s.voz)) }
        hayBaja = !soloVoz && voces.any { it.s.baja > 0 }
    }
    /** Mezcla n cuadros desde "ini" (en cuadros de 48 kHz). Estéreo intercalado. */
    fun mezcla(ini: Long, n: Int, out: FloatArray) {
        java.util.Arrays.fill(out, 0, n * 2, 0f)
        if (ini != sigue) { for (v in voces) v.eq = Biq.juego(v.s.eq); env = 0f }
        sigue = ini + n
        val finB = ini + n
        val clave = if (hayBaja) FloatArray(n) else null
        for (paso in 0..1) {
        for (v in voces) {
            if ((v.s.baja > 0) != (paso == 1) && hayBaja) continue
            if (!hayBaja && paso == 1) continue
            val s = v.s; val a = s.ini * HZ / 1000000; val b = s.fin * HZ / 1000000
            if (b <= ini || a >= finB) continue
            val est = if (s.vel != 1.0 && s.tono) son.estirado(s) else null
            val pcm = est ?: son.pcm(s.src) ?: continue
            val i0 = Math.max(ini, a); val i1 = Math.min(finB, b); val ent = s.ent * HZ / 1000000.0
            var g = s.ganancia((i0 - a) * 1000000 / HZ); var c = i0
            while (c < i1) {
                val m = Math.min(i1, c + 64); val g2 = s.ganancia((m - a) * 1000000 / HZ); val dg = (g2 - g) / 64f
                while (c < m) {
                    var l: Float; var r: Float; val q = c - a
                    if (est != null) { l = pcm.s(q, 0); r = pcm.s(q, 1) }
                    else if (s.vel == 1.0) { val z = ent.toLong() + q; l = pcm.s(z, 0); r = pcm.s(z, 1) }
                    else { val z = ent + q * s.vel; val e = z.toLong(); val fr = (z - e).toFloat(); l = pcm.s(e, 0) * (1 - fr) + pcm.s(e + 1, 0) * fr; r = pcm.s(e, 1) * (1 - fr) + pcm.s(e + 1, 1) * fr }
                    // Rampa de 3 ms en los cortes para que no truenen.
                    val borde = Math.min(q, b - 1 - c); if (borde < 144) { val k = borde / 144f; l *= k; r *= k }
                    for (f in v.eq) { l = f.f(l, 0); r = f.f(r, 1) }
                    l *= g; r *= g
                    val o = ((c - ini) * 2).toInt()
                    if (paso == 0) { if (clave != null && (!v.musica)) clave[o / 2] += Math.abs(l) + Math.abs(r) }
                    else if (clave != null) { val k = 1f - s.baja * clave[o / 2]; l *= k; r *= k }
                    out[o] += l; out[o + 1] += r; g += dg; c++
                }
                g = g2
            }
        }
        if (paso == 0 && clave != null) seguidor(clave, n)
        }
        for (i in 0 until n * 2) { val x = out[i]; val y = Math.abs(x); if (y > 0.8f) out[i] = Math.signum(x) * (0.8f + 0.2f * Math.tanh((y - 0.8) / 0.2).toFloat()) }
    }
    /** Convierte la voz en una llave de 0 a 1 que baja rápido y sube lento. */
    private fun seguidor(c: FloatArray, n: Int) {
        for (i in 0 until n) { val x = if (c[i] > 0.05f) 1f else 0f; hold = if (x > 0) 14400 else Math.max(0, hold - 1); val m = if (hold > 0) 1f else 0f; env += (m - env) * (if (m > env) 0.0006f else 0.00006f); c[i] = env }
    }
    private var hold = 0
}
