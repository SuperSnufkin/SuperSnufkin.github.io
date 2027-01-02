package com.supersnufkin.pachicut

import android.opengl.GLES30 as G
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** Textura lista para pintarse, con el tamaño original de la imagen y su giro. */
abstract class Fuente {
    @JvmField var tex = 0
    @JvmField var oes = false
    @JvmField var w = 0
    @JvmField var h = 0
    @JvmField var giro = 0
    @JvmField val stm = floatArrayOf(1f, 0f, 0f, 0f, 0f, -1f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0f, 1f)
    @JvmField var lista = false
    /** Deja en "tex" el cuadro que toca. Exacto espera; si no, usa lo que haya. */
    abstract fun cuadro(us: Long, exacto: Boolean): Boolean
    open fun suelta() {}
}

class Mapa(val w: Int, val h: Int, val px: ByteBuffer)
interface Recursos {
    fun texto(archivo: String): String
    /** Textos con alfa ya multiplicado. "visibles" recorta letras para el efecto de máquina. */
    fun rotulo(t: Texto, ancho: Int, alto: Int, visibles: Int): Mapa?
    fun lut(nombre: String): Pair<Int, FloatArray>?
}

class Render(private val res: Recursos) {
    private class Prog(val id: Int) { val u = HashMap<String, Int>(); fun l(n: String): Int { var x = u[n]; if (x == null) { x = G.glGetUniformLocation(id, n); u[n] = x }; return x } }
    private class Lienzo(var fb: Int, var tex: Int, var w: Int, var h: Int)
    private val progs = HashMap<String, Prog>()
    private val lienzos = HashMap<String, Lienzo>()
    private class Rot(val tex: Int, val w: Int, val h: Int, var uso: Long)
    private val rotulos = HashMap<String, Rot>()
    private val luts = HashMap<String, IntArray>()
    private val curvas = HashMap<String, Int>()
    private var cuenta = 0L
    private var W = 0
    private var H = 0

    private fun sombra(tipo: Int, s: String): Int {
        val h = G.glCreateShader(tipo); G.glShaderSource(h, s); G.glCompileShader(h)
        val r = IntArray(1); G.glGetShaderiv(h, G.GL_COMPILE_STATUS, r, 0)
        if (r[0] == 0) throw IllegalStateException("Sombreador: " + G.glGetShaderInfoLog(h))
        return h
    }
    private fun prog(n: String): Prog {
        progs[n]?.let { return it }
        var f = res.texto("gl/" + n.substringBefore(':') + ".frag")
        if (n.startsWith("capa")) f = if (n == "capa:oes") f.replace("//EXT", "#extension GL_OES_EGL_image_external_essl3 : require").replace("TIPO", "samplerExternalOES") else f.replace("TIPO", "sampler2D")
        val p = G.glCreateProgram()
        G.glAttachShader(p, sombra(G.GL_VERTEX_SHADER, res.texto("gl/base.vert"))); G.glAttachShader(p, sombra(G.GL_FRAGMENT_SHADER, f)); G.glLinkProgram(p)
        val r = IntArray(1); G.glGetProgramiv(p, G.GL_LINK_STATUS, r, 0)
        if (r[0] == 0) throw IllegalStateException("Programa $n: " + G.glGetProgramInfoLog(p))
        return Prog(p).also { progs[n] = it }
    }
    private fun textura(filtro: Int = G.GL_LINEAR, obj: Int = G.GL_TEXTURE_2D): Int {
        val t = IntArray(1); G.glGenTextures(1, t, 0); G.glBindTexture(obj, t[0])
        G.glTexParameteri(obj, G.GL_TEXTURE_MIN_FILTER, filtro); G.glTexParameteri(obj, G.GL_TEXTURE_MAG_FILTER, G.GL_LINEAR)
        G.glTexParameteri(obj, G.GL_TEXTURE_WRAP_S, G.GL_CLAMP_TO_EDGE); G.glTexParameteri(obj, G.GL_TEXTURE_WRAP_T, G.GL_CLAMP_TO_EDGE)
        if (obj == G.GL_TEXTURE_3D) G.glTexParameteri(obj, G.GL_TEXTURE_WRAP_R, G.GL_CLAMP_TO_EDGE)
        return t[0]
    }
    private fun lienzo(n: String, w: Int, h: Int): Lienzo {
        val a = lienzos[n]
        if (a != null && a.w == w && a.h == h) return a
        if (a != null) { G.glDeleteTextures(1, intArrayOf(a.tex), 0); G.glDeleteFramebuffers(1, intArrayOf(a.fb), 0) }
        val t = textura(); G.glTexImage2D(G.GL_TEXTURE_2D, 0, G.GL_RGBA8, w, h, 0, G.GL_RGBA, G.GL_UNSIGNED_BYTE, null)
        val f = IntArray(1); G.glGenFramebuffers(1, f, 0); G.glBindFramebuffer(G.GL_FRAMEBUFFER, f[0])
        G.glFramebufferTexture2D(G.GL_FRAMEBUFFER, G.GL_COLOR_ATTACHMENT0, G.GL_TEXTURE_2D, t, 0)
        return Lienzo(f[0], t, w, h).also { lienzos[n] = it }
    }
    private fun a(l: Lienzo) { G.glBindFramebuffer(G.GL_FRAMEBUFFER, l.fb); G.glViewport(0, 0, l.w, l.h) }
    private fun ata(u: Int, tex: Int, obj: Int = G.GL_TEXTURE_2D) { G.glActiveTexture(G.GL_TEXTURE0 + u); G.glBindTexture(obj, tex) }
    private val P0 = floatArrayOf(-1f, -1f, 1f, -1f, -1f, 1f, 1f, 1f)
    private val T0 = floatArrayOf(0f, 0f, 1f, 0f, 0f, 1f, 1f, 1f)
    private val I = floatArrayOf(1f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0f, 0f, 1f)
    private fun usa(p: Prog, P: FloatArray = P0, T: FloatArray = T0, m: FloatArray = I) { G.glUseProgram(p.id); G.glUniform2fv(p.l("uP"), 4, P, 0); G.glUniform2fv(p.l("uT"), 4, T, 0); G.glUniformMatrix4fv(p.l("uStm"), 1, false, m, 0) }
    private fun pinta() = G.glDrawArrays(G.GL_TRIANGLE_STRIP, 0, 4)

    /** Pinta el instante t en el marco de destino, centrado y con las proporciones del proyecto. */
    fun dibuja(p: Proyecto, t: Long, w: Int, h: Int, destino: Int, dw: Int, dh: Int, da: (Clip) -> Fuente?) {
        W = w; H = h; cuenta++
        G.glDisable(G.GL_BLEND); G.glDisable(G.GL_DEPTH_TEST)
        val c = color(p.fondo)
        var act = lienzo("x", w, h); var otro = lienzo("y", w, h)
        val k = p.principal(t)
        val uno = lienzo("a", w, h); limpia(uno, c)
        if (k[0] >= 0 && !p.apagada("mainv")) capa(p.clips[k[0]], t, da, uno, true)
        if (k[1] >= 0 && !p.apagada("mainv")) {
            val dos = lienzo("b", w, h); limpia(dos, c); capa(p.clips[k[1]], t, da, dos, true)
            val q = p.clips[k[0]]; val b = p.clips[k[1]]
            a(act); val r = prog("trans"); usa(r)
            ata(0, uno.tex); G.glUniform1i(r.l("uA"), 0); ata(1, dos.tex); G.glUniform1i(r.l("uB"), 1)
            G.glUniform1i(r.l("uTipo"), q.trTipo); G.glUniform1f(r.l("uK"), ((t - b.ini).toFloat() / q.trDur).coerceIn(0f, 1f)); G.glUniform1f(r.l("uS"), q.trSuave); G.glUniform1f(r.l("uAsp"), w / h.toFloat())
            pinta()
        } else copia(uno.tex, act)
        if (!p.apagada("over")) for (o in p.capas) if (t >= o.ini && t < o.fin) capa(o, t, da, act, false)
        if (!p.apagada("fx")) for (e in p.efectos) if (t >= e.ini && t < e.fin) {
            val rampa = minOf(1f, (t - e.ini) / 150000f + 0.02f, (e.fin - t) / 150000f)
            var bor = act.tex
            if (e.tipo == 3 || e.tipo == 5) bor = borroso(act.tex, if (e.tipo == 3) e.amt else 0.45f, "f")
            a(otro); val r = prog("fx"); usa(r)
            ata(0, act.tex); G.glUniform1i(r.l("uTex"), 0); ata(1, bor); G.glUniform1i(r.l("uBor"), 1)
            G.glUniform1i(r.l("uTipo"), e.tipo); G.glUniform1f(r.l("uA"), if (e.tipo == 12 || e.tipo == 17) e.amt else e.amt * rampa); G.glUniform1f(r.l("uTime"), ((t - e.ini) % 60000000L) / 1e6f); G.glUniform1f(r.l("uAsp"), w / h.toFloat()); G.glUniform1f(r.l("uAlto"), h.toFloat())
            pinta(); val z = act; act = otro; otro = z
        }
        for (x in p.textos) if (t >= x.ini && t < x.fin) rotulo(x, t, act)
        // Salida con franjas si el destino tiene otra proporción.
        G.glBindFramebuffer(G.GL_FRAMEBUFFER, destino); G.glViewport(0, 0, dw, dh)
        G.glClearColor(0f, 0f, 0f, 1f); G.glClear(G.GL_COLOR_BUFFER_BIT)
        val e = minOf(dw / w.toFloat(), dh / h.toFloat()); val vw = Math.round(w * e); val vh = Math.round(h * e)
        G.glViewport((dw - vw) / 2, (dh - vh) / 2, vw, vh)
        val r = prog("copia"); usa(r); ata(0, act.tex); G.glUniform1i(r.l("uTex"), 0); G.glUniform2f(r.l("uDir"), 0f, 0f); G.glUniform1f(r.l("uOp"), 1f); pinta()
        if (cuenta % 120 == 0L) barre()
    }
    private fun limpia(l: Lienzo, c: FloatArray) { a(l); G.glClearColor(c[0], c[1], c[2], 1f); G.glClear(G.GL_COLOR_BUFFER_BIT) }
    private fun copia(tex: Int, l: Lienzo, dx: Float = 0f, dy: Float = 0f) { a(l); val r = prog("copia"); usa(r); ata(0, tex); G.glUniform1i(r.l("uTex"), 0); G.glUniform2f(r.l("uDir"), dx, dy); G.glUniform1f(r.l("uOp"), 1f); pinta() }
    private fun borroso(tex: Int, amt: Float, n: String): Int {
        // Cuanto más desenfoque, más chico el lienzo intermedio.
        val d = 2f + amt * 14f; val bw = Math.max(8, (W / d).toInt()); val bh = Math.max(8, (H / d).toInt())
        val m0 = lienzo(n + "0", W / 2, H / 2); copia(tex, m0)
        val x = lienzo(n + "1", bw, bh); val y = lienzo(n + "2", bw, bh)
        copia(m0.tex, x)
        for (i in 0 until 3) { copia(x.tex, y, 1f / bw, 0f); copia(y.tex, x, 0f, 1f / bh) }
        return x.tex
    }

    private fun capa(c: Clip, t: Long, da: (Clip) -> Fuente?, dest: Lienzo, principal: Boolean) {
        val f = da(c) ?: return
        if (!f.lista || f.w == 0) return
        val ps = c.poseEn(t)
        val g = ((f.giro / 90 + c.giro) % 4 + 4) % 4
        val cl = c.corte[0]; val ct = c.corte[1]; val cw = Math.max(0.02f, 1 - cl - c.corte[2]); val ch = Math.max(0.02f, 1 - ct - c.corte[3])
        val iw = (if (g % 2 == 0) f.w else f.h) * cw; val ih = (if (g % 2 == 0) f.h else f.w) * ch
        // Esquinas de la imagen ya derecha (abajo izq, abajo der, arriba izq, arriba der), con v hacia abajo.
        val uv = FloatArray(8)
        for (i in 0..3) {
            var u = cl + (i % 2) * cw; var v = ct + (if (i < 2) 1f else 0f) * ch
            if (c.volteaH) u = cl + cw - (u - cl)
            if (c.volteaV) v = ct + ch - (v - ct)
            val a: Float; val b: Float
            when (g) { 0 -> { a = u; b = v }; 1 -> { a = v; b = 1 - u }; 2 -> { a = 1 - u; b = 1 - v }; else -> { a = 1 - v; b = u } }
            uv[i * 2] = a; uv[i * 2 + 1] = 1 - b
        }
        val cont = minOf(W / iw, H / ih); val cubre = maxOf(W / iw, H / ih)
        if (principal && c.ajuste == "blur" && (ps.s < 1f || Math.abs(cont - cubre) > 1e-3)) {
            val m = lienzo("m", W / 4, H / 4); limpia(m, floatArrayOf(0f, 0f, 0f))
            cuad(c, f, uv, iw * cubre * 1.06f, ih * cubre * 1.06f, 0f, 0f, 0f, 1f, m)
            val b = borroso(m.tex, 0.9f, "b"); a(dest)
            val r = prog("copia"); usa(r); ata(0, b); G.glUniform1i(r.l("uTex"), 0); G.glUniform2f(r.l("uDir"), 0f, 0f); G.glUniform1f(r.l("uOp"), 1f)
            pinta(); G.glEnable(G.GL_BLEND); G.glBlendFuncSeparate(G.GL_ZERO, G.GL_CONSTANT_COLOR, G.GL_ZERO, G.GL_ONE); G.glBlendColor(0.72f, 0.72f, 0.72f, 1f); pinta(); G.glDisable(G.GL_BLEND)
        }
        val e = (if (principal && c.ajuste == "fill") cubre else if (principal) cont else cont) * ps.s
        cuad(c, f, uv, iw * e, ih * e, ps.x * W, ps.y * H, ps.r, ps.o, dest)
    }
    private fun cuad(c: Clip, f: Fuente, uv: FloatArray, w: Float, h: Float, x: Float, y: Float, rot: Float, op: Float, d: Lienzo) {
        a(d)
        val r = prog(if (f.oes) "capa:oes" else "capa:2d"); val an = Math.toRadians(-rot.toDouble()); val cs = Math.cos(an).toFloat(); val sn = Math.sin(an).toFloat(); val P = FloatArray(8)
        for (i in 0..3) { val px = (if (i % 2 == 0) -w else w) / 2; val py = (if (i < 2) -h else h) / 2; P[i * 2] = (px * cs - py * sn + x) * 2 / W; P[i * 2 + 1] = (px * sn + py * cs - y) * 2 / H }
        usa(r, P, uv, f.stm)
        ata(0, f.tex, if (f.oes) 0x8D65 else G.GL_TEXTURE_2D); G.glUniform1i(r.l("uTex"), 0); G.glUniform1f(r.l("uOp"), op)
        val k = c.color; G.glUniform1i(r.l("uCol"), if (k.activo) 1 else 0); G.glUniform1i(r.l("uLut"), 2); G.glUniform1i(r.l("uCur"), 3)
        if (k.activo) {
            fun u(n: String, v: Float) = G.glUniform1f(r.l(n), v)
            u("uExp", k.exp / 100 * 2); u("uCon", k.con / 100); u("uHl", k.hl / 100); u("uSh", k.sh / 100); u("uWh", k.wh / 100); u("uBl", k.bl / 100); u("uTemp", k.temp / 100); u("uTint", k.tint / 100); u("uSat", k.sat / 100); u("uVib", k.vib / 100); u("uFade", k.fade / 100); u("uLutAmt", k.lutAmt / 100)
            val sm = Math.max(1f, k.bnr + k.bng + k.bnb); G.glUniform4f(r.l("uBn"), k.bnr / sm, k.bng / sm, k.bnb / sm, k.bn / 100)
            G.glUniform1i(r.l("uLog"), k.log)
            G.glUniform4f(r.l("uLift"), k.lift[0], k.lift[1], k.lift[2], k.lift[3]); G.glUniform4f(r.l("uGam"), k.gam[0], k.gam[1], k.gam[2], k.gam[3]); G.glUniform4f(r.l("uGain"), k.gain[0], k.gain[1], k.gain[2], k.gain[3])
            val l = lut(k.lut); G.glUniform1i(r.l("uHayLut"), if (l == null) 0 else 1); if (l != null) { ata(2, l[0], G.GL_TEXTURE_3D); G.glUniform1f(r.l("uLutN"), l[1].toFloat()) }
            val q = curva(k); G.glUniform1i(r.l("uHayCur"), if (q == 0) 0 else 1); if (q != 0) ata(3, q)
        }
        G.glEnable(G.GL_BLEND); G.glBlendFunc(G.GL_ONE, G.GL_ONE_MINUS_SRC_ALPHA); pinta(); G.glDisable(G.GL_BLEND)
    }
    private fun lut(n: String): IntArray? {
        if (n.isEmpty()) return null
        luts[n]?.let { return if (it[0] == 0) null else it }
        val d = res.lut(n)
        if (d == null) { luts[n] = intArrayOf(0, 0); return null }
        val s = d.first; val b = ByteBuffer.allocateDirect(s * s * s * 4).order(ByteOrder.nativeOrder())
        for (i in 0 until s * s * s) { for (k in 0..2) b.put((d.second[i * 3 + k].coerceIn(0f, 1f) * 255 + .5f).toInt().toByte()); b.put(-1) }
        b.position(0); G.glActiveTexture(G.GL_TEXTURE2); val t = textura(G.GL_LINEAR, G.GL_TEXTURE_3D)
        G.glTexImage3D(G.GL_TEXTURE_3D, 0, G.GL_RGBA8, s, s, s, 0, G.GL_RGBA, G.GL_UNSIGNED_BYTE, b)
        return intArrayOf(t, s).also { luts[n] = it }
    }
    private fun curva(k: Tono): Int {
        if (k.curvas.all { it == null }) return 0
        curvas[k.claveCurva]?.let { return it }
        if (curvas.size > 24) { for (x in curvas.values) G.glDeleteTextures(1, intArrayOf(x), 0); curvas.clear() }
        val g = tabla(k.curvas[0]); val b = ByteBuffer.allocateDirect(1024).order(ByteOrder.nativeOrder())
        val cs = Array(3) { tabla(k.curvas[it + 1]) }
        for (i in 0..255) { for (c in 0..2) b.put((cs[c][Math.round(g[i] * 255).coerceIn(0, 255)] * 255 + .5f).toInt().coerceIn(0, 255).toByte()); b.put(-1) }
        b.position(0); G.glActiveTexture(G.GL_TEXTURE3); val t = textura()
        G.glTexImage2D(G.GL_TEXTURE_2D, 0, G.GL_RGBA8, 256, 1, 0, G.GL_RGBA, G.GL_UNSIGNED_BYTE, b)
        curvas[k.claveCurva] = t; return t
    }

    private fun rotulo(x: Texto, t: Long, l: Lienzo) {
        val tot = x.texto.length; var op = 1f; var dy = 0f; var dx = 0f; var es = 1f; var vis = tot
        val di = minOf(500000L, (x.fin - x.ini) / 2)
        val ke = ((t - x.ini).toFloat() / di).coerceIn(0f, 1f); val ks = ((x.fin - t).toFloat() / di).coerceIn(0f, 1f)
        fun anima(tipo: Int, k0: Float) {
            val k = 1 - (1 - k0) * (1 - k0) * (1 - k0)
            when (tipo) { 1 -> op *= k; 2 -> { op *= k; dy += (1 - k) * 0.06f }; 3 -> { op *= k; dy -= (1 - k) * 0.06f }; 4 -> { op *= k; es *= 0.6f + 0.4f * k }; 5 -> { op *= k; dx -= (1 - k) * 0.12f }; 7 -> { op *= k; es *= 1.4f - 0.4f * k } }
        }
        if (x.entra == 6) vis = minOf(tot, ((t - x.ini) / 45000L).toInt() + 1) else anima(x.entra, ke)
        anima(x.sale, ks)
        if (op <= 0f) return
        val clave = W.toString() + "|" + x.texto + "|" + vis + "|" + x.fuente + "|" + x.tam + "|" + x.color + "|" + x.fondo + "|" + x.borde + "|" + x.bordeAncho + "|" + x.sombra + "|" + x.alinea + "|" + x.espacio + "|" + x.mayus + "|" + x.ancho
        var r = rotulos[clave]
        if (r == null) {
            val m = res.rotulo(x, W, H, vis) ?: return
            G.glActiveTexture(G.GL_TEXTURE0); val tx = textura(); m.px.position(0)
            G.glTexImage2D(G.GL_TEXTURE_2D, 0, G.GL_RGBA8, m.w, m.h, 0, G.GL_RGBA, G.GL_UNSIGNED_BYTE, m.px)
            r = Rot(tx, m.w, m.h, cuenta); rotulos[clave] = r
        }
        r.uso = cuenta
        a(l); val q = prog("copia"); val an = Math.toRadians(-x.giro.toDouble()); val cs = Math.cos(an).toFloat(); val sn = Math.sin(an).toFloat(); val P = FloatArray(8)
        for (i in 0..3) { val px = (if (i % 2 == 0) -r.w else r.w) * es / 2; val py = (if (i < 2) -r.h else r.h) * es / 2; P[i * 2] = (px * cs - py * sn) * 2 / W + (x.x + dx) * 2; P[i * 2 + 1] = (px * sn + py * cs) * 2 / H - (x.y + dy) * 2 }
        usa(q, P, floatArrayOf(0f, 1f, 1f, 1f, 0f, 0f, 1f, 0f))
        ata(0, r.tex); G.glUniform1i(q.l("uTex"), 0); G.glUniform2f(q.l("uDir"), 0f, 0f); G.glUniform1f(q.l("uOp"), op)
        G.glEnable(G.GL_BLEND); G.glBlendFunc(G.GL_ONE, G.GL_ONE_MINUS_SRC_ALPHA); pinta(); G.glDisable(G.GL_BLEND)
    }
    private fun barre() { val i = rotulos.values.iterator(); while (i.hasNext()) { val r = i.next(); if (cuenta - r.uso > 240) { G.glDeleteTextures(1, intArrayOf(r.tex), 0); i.remove() } } }
    fun olvidaLut(n: String) { luts.remove(n) }
    /** El contexto se perdió o se cierra: se borran las referencias. */
    fun olvida() { progs.clear(); lienzos.clear(); rotulos.clear(); luts.clear(); curvas.clear() }

    companion object {
        fun color(s: String): FloatArray { val v = try { java.lang.Long.parseLong(s.trim().removePrefix("#").take(6), 16).toInt() } catch (e: Exception) { 0 }; return floatArrayOf(((v shr 16) and 255) / 255f, ((v shr 8) and 255) / 255f, (v and 255) / 255f) }
        /** Curva monótona por los puntos dados, en 256 pasos. */
        fun tabla(p: FloatArray?): FloatArray {
            val r = FloatArray(256) { it / 255f }; if (p == null || p.size < 4) return r
            val n = p.size / 2; val x = FloatArray(n) { p[it * 2] }; val y = FloatArray(n) { p[it * 2 + 1] }; val d = FloatArray(n); val m = FloatArray(n)
            for (i in 0 until n - 1) d[i] = (y[i + 1] - y[i]) / Math.max(1e-4f, x[i + 1] - x[i])
            m[0] = d[0]; m[n - 1] = d[n - 2]
            for (i in 1 until n - 1) m[i] = if (d[i - 1] * d[i] <= 0) 0f else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i])
            for (i in 0..255) {
                val q = i / 255f
                if (q <= x[0]) { r[i] = y[0]; continue }; if (q >= x[n - 1]) { r[i] = y[n - 1]; continue }
                var k = 0; while (q > x[k + 1]) k++
                val h = x[k + 1] - x[k]; val s = (q - x[k]) / h; val s2 = s * s; val s3 = s2 * s
                r[i] = ((2 * s3 - 3 * s2 + 1) * y[k] + (s3 - 2 * s2 + s) * h * m[k] + (-2 * s3 + 3 * s2) * y[k + 1] + (s3 - s2) * h * m[k + 1]).coerceIn(0f, 1f)
            }
            return r
        }
        /** Lee un .cube de 3D. Devuelve lado y valores r,g,b con el rojo variando más rápido. */
        fun cube(lineas: Sequence<String>): Pair<Int, FloatArray>? {
            var n = 0; var v: FloatArray? = null; var i = 0; val lo = floatArrayOf(0f, 0f, 0f); val hi = floatArrayOf(1f, 1f, 1f)
            for (l0 in lineas) {
                val l = l0.trim(); if (l.isEmpty() || l[0] == '#') continue
                val c = l.split(' ', '\t').filter { it.isNotEmpty() }
                if (c[0] == "LUT_3D_SIZE") { n = c[1].toInt(); if (n < 2 || n > 129) return null; v = FloatArray(n * n * n * 3) }
                else if (c[0] == "LUT_1D_SIZE") return null
                else if (c[0] == "DOMAIN_MAX") for (k in 0..2) hi[k] = c[k + 1].toFloat()
                else if (c.size >= 3 && v != null && (l[0].isDigit() || l[0] == '-' || l[0] == '.')) { if (i + 3 > v.size) return null; for (k in 0..2) v[i++] = c[k].toFloat() }
            }
            return if (v == null || i != v.size) null else Pair(n, v)
        }
    }
}
