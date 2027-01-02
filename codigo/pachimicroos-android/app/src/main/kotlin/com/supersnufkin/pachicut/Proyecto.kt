package com.supersnufkin.pachicut

import org.json.JSONArray
import org.json.JSONObject

/* Modelo del proyecto. La interfaz lo edita y lo manda como JSON con tiempos en milisegundos;
   aquí todo se maneja en microsegundos. */

fun us(ms: Double): Long = Math.round(ms * 1000.0)
fun JSONObject.f(k: String, d: Double = 0.0): Float { val v = optDouble(k, d); return (if (v.isNaN()) d else v).toFloat() }
fun JSONObject.us(k: String, d: Double = 0.0): Long { val v = optDouble(k, d); return us(if (v.isNaN()) d else v) }
fun JSONObject.txt(k: String, d: String = ""): String = if (isNull(k)) d else optString(k, d)
fun JSONArray?.objs(): List<JSONObject> { val r = ArrayList<JSONObject>(); if (this != null) for (i in 0 until length()) { val o = optJSONObject(i); if (o != null) r.add(o) }; return r }
fun JSONArray?.fl(n: Int, d: Float = 0f): FloatArray { val r = FloatArray(n) { d }; if (this != null) for (i in 0 until minOf(n, length())) r[i] = optDouble(i, d.toDouble()).toFloat(); return r }

class Pose(@JvmField var s: Float, @JvmField var x: Float, @JvmField var y: Float, @JvmField var r: Float, @JvmField var o: Float)
class Llave(val t: Long, val p: Pose)
class Punto(val t: Long, val v: Float)

class Tono(j: JSONObject?) {
    val activo = j != null
    val exp = j?.f("exp") ?: 0f
    val con = j?.f("con") ?: 0f
    val hl = j?.f("hl") ?: 0f
    val sh = j?.f("sh") ?: 0f
    val wh = j?.f("wh") ?: 0f
    val bl = j?.f("bl") ?: 0f
    val temp = j?.f("temp") ?: 0f
    val tint = j?.f("tint") ?: 0f
    val sat = j?.f("sat") ?: 0f
    val vib = j?.f("vib") ?: 0f
    val fade = j?.f("fade") ?: 0f
    val bn = j?.f("bn") ?: 0f
    val bnr = j?.f("bnr", 30.0) ?: 30f
    val bng = j?.f("bng", 59.0) ?: 59f
    val bnb = j?.f("bnb", 11.0) ?: 11f
    val log = j?.optInt("log") ?: 0
    /** Ruedas: r, g, b y nivel para sombras, medios y luces. */
    val lift = j?.optJSONArray("lift").fl(4)
    val gam = j?.optJSONArray("gam").fl(4)
    val gain = j?.optJSONArray("gain").fl(4)
    val lut = j?.txt("lut") ?: ""
    val lutAmt = j?.f("lutAmt", 100.0) ?: 100f
    /** Curvas: 4 listas (general, R, G, B) de puntos x,y de 0 a 1. */
    val curvas: Array<FloatArray?> = Array(4) { k ->
        val a = j?.optJSONArray("cur")?.optJSONArray(k)
        if (a == null || a.length() < 4) null else a.fl(a.length())
    }
    val claveCurva = j?.optJSONArray("cur")?.toString() ?: ""
}

/** Todo lo que suena comparte estos datos. */
open class Sonido(j: JSONObject, val ini: Long) {
    val id = j.txt("id")
    val src = j.txt("src")
    val ent = j.us("in")
    val sal = j.us("out")
    val vel = j.f("speed", 1.0).toDouble().coerceIn(0.1, 10.0)
    val vol = j.f("vol", 100.0) / 100f
    val mudo = j.optBoolean("mute")
    val fIn = j.us("fin")
    val fOut = j.us("fout")
    val eq = j.optInt("eq")
    val baja = j.f("duck") / 100f
    val voz = j.optBoolean("voz")
    val tono = j.optBoolean("pitch", true)
    val puntos = j.optJSONArray("vk").objs().map { Punto(it.us("t"), it.f("v", 100.0) / 100f) }.sortedBy { it.t }
    var dur: Long = Math.round((sal - ent) / vel)
    val fin: Long get() = ini + dur
    /** Cruce de audio por la transición, lo pone Proyecto. */
    var cruceIn = 0L
    var cruceOut = 0L
    fun ganancia(t: Long): Float {
        var g = vol
        if (puntos.isNotEmpty()) g *= interp(puntos, t)
        if (fIn > 0 && t < fIn) g *= t.toFloat() / fIn
        if (fOut > 0 && t > dur - fOut) g *= (dur - t).toFloat() / fOut
        if (cruceIn > 0 && t < cruceIn) g *= Math.sin(Math.PI / 2 * t / cruceIn).toFloat()
        if (cruceOut > 0 && t > dur - cruceOut) g *= Math.sin(Math.PI / 2 * (dur - t) / cruceOut).toFloat()
        return if (g < 0f) 0f else g
    }
    companion object {
        fun interp(p: List<Punto>, t: Long): Float {
            if (t <= p[0].t) return p[0].v
            for (i in 1 until p.size) if (t < p[i].t) {
                val a = p[i - 1]; val b = p[i]
                return a.v + (b.v - a.v) * (t - a.t).toFloat() / (b.t - a.t).coerceAtLeast(1)
            }
            return p[p.size - 1].v
        }
    }
}

class Clip(j: JSONObject, ini: Long) : Sonido(j, ini) {
    val imagen = j.txt("kind") == "image"
    val ajuste = j.txt("fit", "fit")
    val pose = Pose(j.f("s", 1.0), j.f("x"), j.f("y"), j.f("r"), j.f("o", 1.0))
    val volteaH = j.optBoolean("fh")
    val volteaV = j.optBoolean("fv")
    val giro = j.optInt("q")
    val corte = j.optJSONArray("crop").fl(4)
    val color = Tono(j.optJSONObject("color"))
    val llaves = j.optJSONArray("keys").objs().map {
        Llave(it.us("t"), Pose(it.f("s", 1.0), it.f("x"), it.f("y"), it.f("r"), it.f("o", 1.0)))
    }.sortedBy { it.t }
    val trTipo: Int; val trDur0: Long; val trSuave: Float
    var trDur = 0L
    val aIn = j.us("fi")
    val aOut = j.us("fo")
    init {
        val t = j.optJSONObject("tr")
        trTipo = t?.optInt("t") ?: 0
        trDur0 = t?.us("d", 800.0) ?: 0L
        trSuave = (t?.f("s", 50.0) ?: 50f) / 100f
    }
    fun fuente(t: Long): Long = ent + Math.round((t - ini) * vel)
    fun poseEn(t: Long): Pose {
        val l = t - ini
        var p = pose
        if (llaves.isNotEmpty()) {
            p = llaves[llaves.size - 1].p
            if (l <= llaves[0].t) p = llaves[0].p
            else for (i in 1 until llaves.size) if (l < llaves[i].t) {
                val a = llaves[i - 1]; val b = llaves[i]
                var k = (l - a.t).toFloat() / (b.t - a.t).coerceAtLeast(1)
                k = k * k * (3 - 2 * k)
                p = Pose(a.p.s + (b.p.s - a.p.s) * k, a.p.x + (b.p.x - a.p.x) * k, a.p.y + (b.p.y - a.p.y) * k, a.p.r + (b.p.r - a.p.r) * k, a.p.o + (b.p.o - a.p.o) * k)
                break
            }
        }
        var o = p.o
        if (aIn > 0 && l < aIn) o *= l.toFloat() / aIn
        if (aOut > 0 && l > dur - aOut) o *= (dur - l).toFloat() / aOut
        return Pose(p.s, p.x, p.y, p.r, o.coerceIn(0f, 1f))
    }
}

class Texto(j: JSONObject, st: JSONObject? = null, texto: String? = null) {
    private val e = st ?: j
    val ini = j.us("start")
    val fin = j.us("end")
    val texto = texto ?: j.txt("text")
    val fuente = e.txt("font", "Barlow-Bold.ttf")
    val tam = e.f("size", 54.0)
    val color = e.txt("color", "#ffffff")
    val fondo = e.txt("bg")
    val borde = e.txt("stroke")
    val bordeAncho = e.f("sw", 6.0)
    val sombra = e.f("shadow", 40.0)
    val x = e.f("x", 0.0)
    val y = e.f("y", 0.0)
    val giro = e.f("r", 0.0)
    val alinea = e.optInt("al", 1)
    val espacio = e.f("ls", 0.0)
    val mayus = e.optBoolean("up")
    val entra = e.optInt("ai")
    val sale = e.optInt("ao")
    val ancho = e.f("mw", 88.0)
    val orden = j.optInt("lane")
}

class Efecto(j: JSONObject) {
    val ini = j.us("start"); val fin = j.us("end"); val tipo = j.optInt("t"); val amt = j.f("amt", 60.0) / 100f
}

class Proyecto(val json: JSONObject) {
    val ancho: Int; val alto: Int
    val fps = json.optInt("fps", 30).coerceIn(10, 120)
    val fondo = json.txt("bg", "#000000")
    val clips = ArrayList<Clip>()
    val capas = ArrayList<Clip>()
    val audios = ArrayList<Sonido>()
    val textos = ArrayList<Texto>()
    val efectos = ArrayList<Efecto>()
    val dur: Long
    private val pistas = json.optJSONObject("tr") ?: JSONObject()
    fun apagada(p: String) = pistas.optBoolean(p)

    init {
        val a = json.txt("aspect", "16:9").split(":")
        val aw = a[0].toInt(); val ah = a[1].toInt()
        val lado = json.optInt("res", 1080)
        // "res" es el lado corto, como 1080p.
        if (aw >= ah) { alto = lado and 1.inv(); ancho = Math.round(lado * aw / ah.toFloat() / 2) * 2 }
        else { ancho = lado and 1.inv(); alto = Math.round(lado * ah / aw.toFloat() / 2) * 2 }
        var t = 0L
        val js = json.optJSONArray("clips").objs()
        for (i in js.indices) {
            val c = Clip(js[i], t)
            if (i > 0) {
                val p = clips[i - 1]
                if (p.trTipo > 0) {
                    val d = minOf(p.trDur0, p.dur / 2, c.dur / 2)
                    p.trDur = d; p.cruceOut = d; c.cruceIn = d
                    val m = Clip(js[i], t - d); m.cruceIn = d
                    clips.add(m); t = m.fin; continue
                }
            }
            clips.add(c); t = c.fin
        }
        for (o in json.optJSONArray("over").objs().sortedBy { it.optInt("lane") }) { val c = Clip(o, o.us("start")); capas.add(c); if (c.fin > t) t = c.fin }
        for (o in json.optJSONArray("audio").objs()) {
            val s = Sonido(o, o.us("start"))
            audios.add(s); if (clips.isEmpty() && s.fin > t) t = s.fin
        }
        if (!apagada("text")) for (o in json.optJSONArray("texts").objs()) textos.add(Texto(o))
        textos.sortBy { it.orden }
        val sub = json.optJSONObject("subs")
        if (sub != null && !apagada("subs")) {
            val st = sub.optJSONObject("style") ?: JSONObject()
            val modo = sub.txt("show", "o")
            for (o in sub.optJSONArray("items").objs()) {
                val a1 = o.txt("text"); val b1 = o.txt("en")
                val s = when (modo) { "en" -> if (b1.isEmpty()) a1 else b1; "both" -> if (b1.isEmpty()) a1 else a1 + "\n" + b1; else -> a1 }
                if (s.trim().isNotEmpty()) textos.add(Texto(o, st, s))
            }
        }
        for (o in json.optJSONArray("fx").objs()) efectos.add(Efecto(o))
        dur = t
    }

    /** Clip principal en t y, si hay transición, el siguiente. */
    fun principal(t: Long): IntArray {
        for (i in clips.indices) {
            val c = clips[i]
            if (t < c.fin || (i == clips.size - 1 && t <= c.fin)) {
                if (t < c.ini) return intArrayOf(-1, -1)
                if (c.trDur > 0 && i + 1 < clips.size && t >= clips[i + 1].ini) return intArrayOf(i, i + 1)
                return intArrayOf(i, -1)
            }
        }
        return intArrayOf(-1, -1)
    }
}
