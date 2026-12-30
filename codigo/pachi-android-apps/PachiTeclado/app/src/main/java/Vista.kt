package org.supersnufkin.pachiteclado

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.view.WindowInsets
import android.widget.OverScroller
import kotlin.math.abs

class LienzoAndroid(c: Context) : Lienzo {
    lateinit var k: Canvas; private val p = Paint(Paint.ANTI_ALIAS_FLAG); private val q = Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG).apply { textAlign = Paint.Align.CENTER }; private val r = RectF(); private val ruta = Path()
    private val j5 = f0(c, "jb5.ttf"); private val j7 = f0(c, "jb7.ttf"); private val f5 = f0(c, "ft5.ttf"); private val f7 = f0(c, "ft7.ttf"); var term = true
    private fun f0(c: Context, n: String): Typeface = try { Typeface.createFromAsset(c.assets, n) } catch (e: Exception) { Typeface.DEFAULT }
    override fun caja(x: Float, y: Float, w: Float, h: Float, r: Float, relleno: Int, borde: Int, grueso: Float) {
        this.r.set(x, y, x + w, y + h); p.style = Paint.Style.FILL; p.color = relleno; k.drawRoundRect(this.r, r, r, p)
        if (borde != 0) { this.r.inset(grueso / 2, grueso / 2); p.style = Paint.Style.STROKE; p.strokeWidth = grueso; p.color = borde; k.drawRoundRect(this.r, r, r, p) }
    }
    override fun texto(s: String, cx: Float, cy: Float, tam: Float, color: Int, negrita: Boolean, ancho: Float) {
        q.typeface = if (term) (if (negrita) j7 else j5) else if (negrita) f7 else f5; q.textSize = tam; q.color = color
        if (ancho > 0) { val m = q.measureText(s); if (m > ancho) q.textSize = tam * maxOf(.55f, ancho / m) }
        k.drawText(s, cx, cy - (q.ascent() + q.descent()) / 2, q)
    }
    override fun emoji(s: String, cx: Float, cy: Float, tam: Float) { q.typeface = Typeface.DEFAULT; q.textSize = tam; q.color = -1; k.drawText(s, cx, cy - (q.ascent() + q.descent()) / 2, q) }
    override fun linea(p: FloatArray, color: Int, grueso: Float) { ruta.reset(); ruta.moveTo(p[0], p[1]); for (i in 2 until p.size step 2) ruta.lineTo(p[i], p[i + 1]); this.p.style = Paint.Style.STROKE; this.p.strokeWidth = grueso; this.p.color = color; this.p.strokeJoin = Paint.Join.ROUND; this.p.strokeCap = Paint.Cap.ROUND; k.drawPath(ruta, this.p) }
}

@SuppressLint("ViewConstructor")
class Vista(c: Context, private val t: Teclado) : View(c) {
    private val z = LienzoAndroid(c); private val d = resources.displayMetrics.density; val panel = Panel(); private val h = Handler(Looper.getMainLooper())
    private var teclas: List<Tecla> = emptyList(); private var tema = Tema(true, -1, -1)
    var modo = "letras"; var shift = 0; var tipo = ""; var accion = "enter"; var numeros = true; var filaEmoji = true; var barra = true; var altura = 1; var vibra = true
    var sug: List<Pair<String, Boolean>> = emptyList(); var emo: String? = null
    private var izq = 0; private var der = 0; private var aba = 0; private var yTeclas = 0f; private var altoTeclas = 0f; private var yFila = 0f
    private val altoBarra get() = if (barra) 46 * d else 6 * d; private val altoFila get() = if (filaEmoji && barra && (modo == "letras" || modo.startsWith("sim"))) 40 * d else 0f

    private class Dedo(val k: Tecla?, val x: Float, val y: Float) { var globo: List<String>? = null; var gi = 0; var gx = 0f; var gu = 0f; var mueve = false; var x1 = x; var hecho = false; var rep: Runnable? = null }
    private val dedos = LinkedHashMap<Int, Dedo>(); private val scroll = OverScroller(c); private var vel: android.view.VelocityTracker? = null; private var toqueB = -1f

    fun vestir(term: Boolean, ac: Int, ac2: Int) { tema = Tema(term, ac, ac2); z.term = term; invalidate() }
    override fun onApplyWindowInsets(w: WindowInsets): WindowInsets {
        if (android.os.Build.VERSION.SDK_INT >= 30) { val i = w.getInsets(WindowInsets.Type.navigationBars() or WindowInsets.Type.displayCutout()); izq = i.left; der = i.right; aba = i.bottom } else @Suppress("DEPRECATION") { izq = w.systemWindowInsetLeft; der = w.systemWindowInsetRight; aba = w.systemWindowInsetBottom }
        requestLayout(); return w
    }
    private fun altoTecla(): Float { val hor = resources.configuration.orientation == 2; return (if (hor) 36f + altura * 2 else 44f + altura * 5) * d }
    override fun onMeasure(a: Int, b: Int) {
        val w = MeasureSpec.getSize(a); val f = if (modo == "emojis") 5 else Plano.filas(modo, numeros, tipo).size; val ref = if (modo == "emojis" || modo == "num") (if (numeros) 5 else 4) else f
        yFila = altoBarra; yTeclas = altoBarra + altoFila; altoTeclas = ref * altoTecla() + (ref - 1) * 7 * d; if (modo == "emojis" || modo == "num") altoTeclas += if (filaEmoji && barra) 40 * d else 0f
        setMeasuredDimension(w, (yTeclas + altoTeclas + 8 * d + aba).toInt())
    }
    override fun onLayout(c: Boolean, l: Int, a: Int, r: Int, b: Int) = acomodar()
    fun acomodar() {
        if (width == 0) return; val x = izq + 4 * d; val w = width - izq - der - 8 * d
        teclas = if (modo == "emojis") Plano.acomodar(Plano.filas(modo, numeros, tipo), x, yTeclas + altoTeclas - altoTecla(), w, altoTecla(), d) else Plano.acomodar(Plano.filas(modo, numeros, tipo), x, yTeclas, w, altoTeclas, d); invalidate()
    }
    fun poner(m: String) { if (m == modo) return; val cambia = (m == "emojis") != (modo == "emojis") || m == "num" || modo == "num"; modo = m; soltarTodo(); panel.y = 0f; if (cambia) requestLayout(); acomodar() }

    private val yRej get() = altoBarra; private val altoRej get() = yTeclas + altoTeclas - altoTecla() - 8 * d - yRej
    override fun onDraw(k: Canvas) {
        z.k = k; k.drawColor(tema.fondo); val x = izq + 4 * d; val w = width - izq - der - 8 * d
        if (modo == "emojis") { k.save(); k.clipRect(0f, yRej, width.toFloat(), yRej + altoRej); if (scroll.computeScrollOffset()) { panel.y = scroll.currY.toFloat(); postInvalidateOnAnimation() }; panel.dibujarRejilla(z, tema, x, yRej, w, altoRej, d); k.restore(); panel.dibujarPestanas(z, tema, x, 0f, w, altoBarra, d) }
        else { if (barra) panel.dibujarBarra(z, tema, sug, emo, x, 0f, w, altoBarra, d); if (altoFila > 0) panel.dibujarFila(z, x, yFila, w, altoFila, d) }
        Plano.dibujar(z, teclas, tema, d, shift, accion, "español", dedos.values.mapNotNull { it.k }.toSet())
        for (g in dedos.values) { val k1 = g.k ?: continue; val l = g.globo
            if (l != null) { val a = k1.h + 6 * d; val y = maxOf(0f, k1.y - a - 6 * d); z.caja(g.gx, y, g.gu * l.size, a, tema.radio * d, tema.globo, if (tema.term) tema.ac else 0xFFAFB9C9.toInt(), 1.5f * d); for ((i, s) in l.withIndex()) { if (i == g.gi) z.caja(g.gx + i * g.gu + 3 * d, y + 3 * d, g.gu - 6 * d, a - 6 * d, tema.radio * d, tema.ac); z.texto(s, g.gx + (i + .5f) * g.gu, y + a / 2, 23f * d, if (i == g.gi) (if (tema.term) tema.sobre else -1) else tema.txt) } }
            else if (k1.tipo == Tecla.LETRA && k1.v.length == 1 && t.globos) { val y = maxOf(0f, k1.y - k1.h * .95f); z.caja(k1.x - 5 * d, y, k1.w + 10 * d, k1.h * .9f, tema.radio * d, tema.globo, if (tema.term) tema.ac else 0xFFAFB9C9.toInt(), 1.5f * d); z.texto(if (shift > 0) k1.v.uppercase() else k1.v, k1.x + k1.w / 2, y + k1.h * .45f, 29f * d, tema.txt) } }
    }

    private fun tecla(x: Float, y: Float): Tecla? { if (y < yTeclas - 4 * d) return null; return teclas.minByOrNull { k -> val dx = maxOf(k.x - x, 0f, x - k.x - k.w); val dy = maxOf(k.y - y, 0f, y - k.y - k.h); dx * dx + dy * dy }?.takeIf { y >= it.y - 8 * d } }
    private fun tic() { if (vibra) performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP) }
    private fun soltarTodo() { for (g in dedos.values) g.rep?.let { h.removeCallbacks(it) }; dedos.clear() }

    private fun baja(id: Int, x: Float, y: Float) {
        // Al escribir rápido, la tecla anterior se escribe en cuanto baja el otro dedo.
        for (g in dedos.values.toList()) if (!g.hecho && g.globo == null && g.k != null && g.k.tipo != Tecla.ESPACIO && g.k.v != "borrar" && g.k.v != "shift") { g.rep?.let { h.removeCallbacks(it) }; g.hecho = true; pulsar(g.k) }
        val k = tecla(x, y); val g = Dedo(k, x, y); dedos[id] = g; if (k == null) { invalidate(); return }; tic()
        if (k.v == "borrar") { t.borrar(false); g.hecho = true; var n = 0; g.rep = object : Runnable { override fun run() { n++; t.borrar(n > 14); h.postDelayed(this, if (n > 14) 190 else 55) } }; h.postDelayed(g.rep!!, 400) }
        else if (k.v == "shift") { g.hecho = true; t.shift() }
        else if (k.tipo == Tecla.LETRA && k.mas.isNotEmpty() || k.tipo == Tecla.FUNC && k.mas.isNotEmpty()) { g.rep = Runnable { abrirGlobo(g) }; h.postDelayed(g.rep!!, 330) }
        else if (k.v == "?123" || k.tipo == Tecla.ESPACIO) { g.rep = Runnable { if (k.tipo == Tecla.ESPACIO && !g.mueve) { g.hecho = true; tic(); t.otrosTeclados() } }; if (k.tipo == Tecla.ESPACIO) h.postDelayed(g.rep!!, 700) }
        invalidate()
    }
    private fun abrirGlobo(g: Dedo) { val k = g.k!!; val l = k.mas.map { if (shift > 0) it.toString().uppercase().take(1).ifEmpty { it.toString() } else it.toString() }.distinct(); g.globo = l; g.gu = maxOf(38 * d, k.w); val w = g.gu * l.size; g.gx = (k.x + k.w / 2 - g.gu / 2).coerceIn(4 * d, maxOf(4 * d, width - w - 4 * d)); g.gi = ((k.x + k.w / 2 - g.gx) / g.gu).toInt().coerceIn(0, l.size - 1); tic(); invalidate() }
    private fun mueve(g: Dedo, x: Float) {
        if (g.globo != null) { val i = ((x - g.gx) / g.gu).toInt().coerceIn(0, g.globo!!.size - 1); if (i != g.gi) { g.gi = i; invalidate() }; return }
        if (g.k?.tipo == Tecla.ESPACIO && !g.hecho) { if (!g.mueve && abs(x - g.x) > 18 * d) { g.mueve = true; g.x1 = x; g.rep?.let { h.removeCallbacks(it) } }; if (g.mueve) { val p = 9 * d; while (x - g.x1 > p) { t.cursor(1); g.x1 += p }; while (g.x1 - x > p) { t.cursor(-1); g.x1 -= p } } }
    }
    private fun sube(id: Int) { val g = dedos.remove(id) ?: return; g.rep?.let { h.removeCallbacks(it) }; if (g.globo != null) t.escribir(g.globo!![g.gi]) else if (!g.hecho && !g.mueve && g.k != null) pulsar(g.k); invalidate() }
    private fun pulsar(k: Tecla) { when (k.v) { "emoji" -> t.modo("emojis"); "?123" -> t.modo("sim"); "=\\<" -> t.modo("sim2"); "abc" -> t.modo("letras"); "enter" -> t.enter(); else -> t.escribir(if (shift > 0) k.v.uppercase() else k.v) } }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        val x0 = izq + 4 * d; val w = width - izq - der - 8 * d; val i = e.actionIndex; val x = e.getX(i); val y = e.getY(i)
        if (dedos.isEmpty() && (toqueB >= 0 || e.actionMasked == MotionEvent.ACTION_DOWN && (y < yTeclas - 4 * d && modo != "emojis" || modo == "emojis" && y < yRej + altoRej))) return arribaTeclas(e, x0, w)
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> baja(e.getPointerId(i), x, y)
            MotionEvent.ACTION_MOVE -> for (n in 0 until e.pointerCount) dedos[e.getPointerId(n)]?.let { mueve(it, e.getX(n)) }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_POINTER_UP -> sube(e.getPointerId(i))
            MotionEvent.ACTION_CANCEL -> { soltarTodo(); invalidate() }
        }
        return true
    }
    private var x1 = 0f; private var y1 = 0f; private var y0 = 0f; private var arrastra = false
    private fun arribaTeclas(e: MotionEvent, x0: Float, w: Float): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> { toqueB = 1f; x1 = e.x; y1 = e.y; y0 = panel.y; arrastra = false; scroll.forceFinished(true); vel = android.view.VelocityTracker.obtain().apply { addMovement(e) } }
            MotionEvent.ACTION_MOVE -> { vel?.addMovement(e); if (modo == "emojis" && y1 >= yRej) { if (abs(e.y - y1) > 8 * d) arrastra = true; if (arrastra) { panel.y = (y0 + y1 - e.y).coerceIn(0f, panel.tope(w, altoRej, d)); invalidate() } } }
            MotionEvent.ACTION_UP -> { toqueB = -1f
                if (arrastra) { vel?.computeCurrentVelocity(1000); scroll.fling(0, panel.y.toInt(), 0, -(vel?.yVelocity ?: 0f).toInt(), 0, 0, 0, panel.tope(w, altoRej, d).toInt()); postInvalidateOnAnimation() }
                else if (modo == "emojis") { if (y1 < yRej) { panel.sec = ((x1 - x0) / (w / panel.secciones.size)).toInt().coerceIn(0, panel.secciones.size - 1); panel.y = 0f; tic(); invalidate() } else panel.en(x1, y1, x0, yRej, w, d)?.let { tic(); t.emoji(it, panel.sec == 1) } }
                else if (y1 < altoBarra) { val q = if (emo != null) 48 * d else 0f; if (emo != null && x1 > x0 + w - q) { tic(); t.emoji(emo!!, false) } else sug.getOrNull(((x1 - x0) / ((w - q) / 3)).toInt())?.let { tic(); t.elegir(it.first) } }
                else panel.recientes.getOrNull(((x1 - x0) / (w / 8)).toInt().coerceIn(0, 7))?.let { tic(); t.emoji(it, false) }
                vel?.recycle(); vel = null }
            MotionEvent.ACTION_CANCEL -> { toqueB = -1f; vel?.recycle(); vel = null }
        }
        return true
    }
    fun limpiar() { soltarTodo(); toqueB = -1f }
}
