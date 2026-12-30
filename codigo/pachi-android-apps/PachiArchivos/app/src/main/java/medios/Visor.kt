package org.supersnufkin.pachi.medios

import android.app.Activity
import android.app.Dialog
import android.content.Context
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.res.Configuration
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.drawable.AnimatedImageDrawable
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.GestureDetector
import android.view.Gravity
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.view.animation.DecelerateInterpolator
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.TextView
import org.supersnufkin.pachiarchivos.R
import org.supersnufkin.pachi.comun.Estilo
import java.util.concurrent.Executors
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

class Accion(val id: String, val nombre: String, val icono: Int)

/** Lo que va a mostrar el visor. Vive en memoria: si Android cierra la app, el visor se cierra también. */
object Sesion {
    @Volatile var lista: MutableList<Medio> = ArrayList()
    var acciones: (Medio) -> List<Accion> = { emptyList() }
    var alTocar: (Visor, String, Medio) -> Unit = { _, _, _ -> }
    var alVolver: (Visor, Int, Int, Intent?) -> Unit = { _, _, _, _ -> }
    @Volatile var secreta = false
    fun abrir(a: Activity, l: List<Medio>, i: Int) { lista = ArrayList(l); a.startActivity(Intent(a, Visor::class.java).putExtra("i", i)) }
}

class Visor : Activity() {
    private lateinit var tira: Tira
    private lateinit var arriba: LinearLayout
    private lateinit var abajo: LinearLayout
    private lateinit var botones: LinearLayout
    private lateinit var titulo: TextView
    private lateinit var raiz: FrameLayout
    private lateinit var capa: FrameLayout
    private var video: Video? = null
    private val carga = Executors.newFixedThreadPool(3)
    private val h = Handler(Looper.getMainLooper())
    private val d by lazy { resources.displayMetrics.density }
    private val dibujos = HashMap<String, Drawable>()
    private val pedidos = HashSet<String>()
    private val grandes = HashSet<String>()
    private val malos = HashSet<String>()
    var i = 0; private set
    val actual get() = Sesion.lista.getOrNull(i)

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        if (Sesion.lista.isEmpty()) { finish(); return }
        if (Sesion.secreta) window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        window.attributes = window.attributes.apply { layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES }
        window.setDecorFitsSystemWindows(false)
        i = (b?.getInt("i") ?: intent.getIntExtra("i", 0)).coerceIn(0, Sesion.lista.size - 1)
        raiz = FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        tira = Tira(this); raiz.addView(tira, FrameLayout.LayoutParams(-1, -1))
        capa = FrameLayout(this); raiz.addView(capa, FrameLayout.LayoutParams(-1, -1)); capa.visibility = View.GONE
        arriba = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL; setBackgroundColor(0xB0000000.toInt()) }
        arriba.addView(boton(R.drawable.v_atras, "Volver") { finish() })
        titulo = TextView(this).apply { setTextColor(Color.WHITE); textSize = 15f; maxLines = 2; ellipsize = android.text.TextUtils.TruncateAt.MIDDLE }
        arriba.addView(titulo, LinearLayout.LayoutParams(0, -2, 1f)); arriba.addView(boton(R.drawable.v_info, "Información") { info() })
        abajo = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(0xB0000000.toInt()) }
        botones = LinearLayout(this).apply { gravity = Gravity.CENTER }; abajo.addView(botones, LinearLayout.LayoutParams(-1, -2))
        raiz.addView(arriba, FrameLayout.LayoutParams(-1, -2, Gravity.TOP)); raiz.addView(abajo, FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM))
        setContentView(raiz)
        raiz.setOnApplyWindowInsetsListener { _, w ->
            val m = w.getInsetsIgnoringVisibility(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
            arriba.setPadding(m.left + (6 * d).toInt(), m.top + (4 * d).toInt(), m.right + (6 * d).toInt(), (4 * d).toInt()); abajo.setPadding(m.left, (4 * d).toInt(), m.right, m.bottom + (4 * d).toInt()); w
        }
        window.insetsController?.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        window.insetsController?.setSystemBarsAppearance(0, WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS)
        mostrar()
    }

    private fun boton(r: Int, t: String, f: () -> Unit) = ImageButton(this).apply {
        setImageResource(r); contentDescription = t; setBackgroundColor(0); setColorFilter(Color.WHITE); setOnClickListener { f() }; val l = (52 * d).toInt(); layoutParams = LinearLayout.LayoutParams(l, l)
    }

    /** Vuelve a dibujar tras borrar o mover el elemento actual. */
    fun quitar(m: Medio) { cerrarVideo(); Sesion.lista.removeAll { it.id == m.id }; if (Sesion.lista.isEmpty()) finish() else { i = i.coerceAtMost(Sesion.lista.size - 1); mostrar() } }

    fun mostrar() {
        val m = actual ?: return
        titulo.text = "${m.nombre}\n${i + 1} de ${Sesion.lista.size}"
        botones.removeAllViews()
        val color = if (Estilo.esTerminal(this)) Estilo.acento(this) else Color.WHITE
        for (a in Sesion.acciones(m)) botones.addView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER; minimumHeight = (58 * d).toInt(); isClickable = true; isFocusable = true; contentDescription = a.nombre
            addView(android.widget.ImageView(context).apply { setImageResource(a.icono); setColorFilter(color) }, LinearLayout.LayoutParams((24 * d).toInt(), (24 * d).toInt()))
            addView(TextView(context).apply { text = if (Estilo.esTerminal(context)) a.nombre.lowercase() else a.nombre; setTextColor(Color.WHITE); textSize = 12f })
            setOnClickListener { Sesion.alTocar(this@Visor, a.id, m) }
        }, LinearLayout.LayoutParams(0, -2, 1f))
        val cerca = (i - 1..i + 1).mapNotNull { Sesion.lista.getOrNull(it)?.id }.toSet()
        dibujos.keys.retainAll(cerca); grandes.retainAll(cerca)
        pedir(m, true); Sesion.lista.getOrNull(i + 1)?.let { pedir(it, false) }; Sesion.lista.getOrNull(i - 1)?.let { pedir(it, false) }
        tira.poner()
    }

    private fun pedir(m: Medio, grande: Boolean) {
        val lado = if (grande) 4096 else 1600; val k = m.id + lado
        if (m.id in grandes || (!grande && m.id in dibujos) || m.id in malos || !pedidos.add(k)) return
        carga.execute {
            val r = try { Imagen.cargar(this, m, lado) } catch (e: Throwable) { if (e is OutOfMemoryError && grande) try { Imagen.cargar(this, m, 2048) } catch (x: Throwable) { null } else null }
            h.post { pedidos.remove(k); if (!isDestroyed && Sesion.lista.indexOfFirst { it.id == m.id } in i - 1..i + 1) { if (r == null) { if (dibujos[m.id] == null) malos.add(m.id) } else { dibujos[m.id] = r; if (grande || m.video) grandes.add(m.id); if (r is AnimatedImageDrawable && m === actual) { r.callback = tira; r.start() } }; tira.invalidate() } }
        }
    }

    fun barras(si: Boolean) {
        for (v in arrayOf(arriba, abajo)) v.animate().alpha(if (si) 1f else 0f).setDuration(140).withStartAction { if (si) v.visibility = View.VISIBLE }.withEndAction { if (!si) v.visibility = View.GONE }
        window.insetsController?.let { if (si) it.show(WindowInsets.Type.systemBars()) else it.hide(WindowInsets.Type.systemBars()) }
    }
    private val visibles get() = arriba.visibility == View.VISIBLE && arriba.alpha > .5f

    private fun info() {
        val m = actual ?: return; val t = Estilo.esTerminal(this); val tinta = if (t) 0xFFE3EFE7.toInt() else 0xFF14213D.toInt(); val sub = if (t) 0xFF9DB5A6.toInt() else 0xFF4A566E.toInt()
        val g = Dialog(this, android.R.style.Theme_Material_NoActionBar); val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; val p = (20 * d).toInt(); setPadding(p, p, p, p) }
        g.window?.apply { if (Sesion.secreta) addFlags(WindowManager.LayoutParams.FLAG_SECURE); setBackgroundDrawable(GradientDrawable().apply { setColor(Estilo.fondo(this@Visor)); val r = (if (t) 6 else 24) * d; cornerRadii = floatArrayOf(r, r, r, r, 0f, 0f, 0f, 0f); if (t) setStroke((1.5f * d).toInt(), Estilo.acento(this@Visor)) }); setGravity(Gravity.BOTTOM); setLayout(-1, (resources.displayMetrics.heightPixels * .66).toInt()); setDimAmount(.4f); addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND) }
        g.setContentView(ScrollView(this).apply { addView(col) }); g.setCanceledOnTouchOutside(true)
        val letra = if (t) android.graphics.Typeface.MONOSPACE else android.graphics.Typeface.DEFAULT
        fun texto(s: String, z: Float, c: Int, n: Boolean) = TextView(this).apply { text = s; textSize = z; setTextColor(c); setTypeface(letra, if (n) 1 else 0); setTextIsSelectable(!n) }
        col.addView(texto(if (t) "información" else "Información", 20f, tinta, true)); g.show()
        carga.execute { val f = try { Info.filas(this, m) } catch (e: Throwable) { listOf("Nombre" to m.nombre) }; h.post { if (!isDestroyed) for ((k, v) in f) {
            col.addView(texto(if (t) k.lowercase() else k, 13f, sub, false).apply { setPadding(0, (12 * d).toInt(), 0, 0) }); col.addView(texto(v, 16f, tinta, false))
            if (k == "Ubicación") col.addView(texto(if (t) "abrir en un mapa" else "Abrir en un mapa", 15f, if (t) Estilo.acento(this) else 0xFF2B59FF.toInt(), true).apply { minHeight = (44 * d).toInt(); gravity = Gravity.CENTER_VERTICAL; setOnClickListener { try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=" + v.replace(" ", "")))) } catch (e: Exception) { avisar("No hay una app de mapas") } } })
        } } }
    }
    fun avisar(s: String) = android.widget.Toast.makeText(this, s, android.widget.Toast.LENGTH_SHORT).show()

    // ---------- video ----------
    private fun tocarVideo() { val m = actual ?: return; cerrarVideo(); capa.visibility = View.VISIBLE; video = Video(m) }
    private fun cerrarVideo() { video?.cerrar(); video = null; capa.removeAllViews(); capa.visibility = View.GONE; requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED }

    private inner class Video(m: Medio) : SurfaceHolder.Callback {
        val p = MediaPlayer(); val s = SurfaceView(this@Visor); var listo = false; var arrastra = false; var cerrado = false
        val am = getSystemService(AudioManager::class.java); val at = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build()
        val foco = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(at).setOnAudioFocusChangeListener { if (it < 0) pausar() }.build()
        val panel = LinearLayout(this@Visor).apply { orientation = LinearLayout.VERTICAL }
        val barra = SeekBar(this@Visor); val tiempo = TextView(this@Visor).apply { setTextColor(Color.WHITE); textSize = 14f; gravity = Gravity.CENTER }
        val play = boton(R.drawable.v_pausa, "Pausar") { if (listo) { if (p.isPlaying) pausar() else { am.requestAudioFocus(foco); p.start(); pintar() } } }
        val vels = floatArrayOf(1f, 1.5f, 2f, .5f); var vel = 0
        init {
            capa.setBackgroundColor(Color.BLACK); capa.addView(s, FrameLayout.LayoutParams(-1, -1, Gravity.CENTER)); capa.setOnClickListener { barras(!visibles) }
            val f = LinearLayout(this@Visor).apply { gravity = Gravity.CENTER }
            val v = TextView(this@Visor).apply { text = "1×"; setTextColor(Color.WHITE); textSize = 16f; gravity = Gravity.CENTER; contentDescription = "Velocidad"; setOnClickListener { vel = (vel + 1) % vels.size; text = (if (vels[vel] % 1 == 0f) vels[vel].toInt().toString() else vels[vel].toString()) + "×"; if (listo && p.isPlaying) velocidad() } }
            f.addView(v, LinearLayout.LayoutParams((56 * d).toInt(), (52 * d).toInt())); f.addView(boton(R.drawable.v_menos10, "Atrás 10 segundos") { ir(-10_000) }); f.addView(play); f.addView(boton(R.drawable.v_mas10, "Adelante 10 segundos") { ir(10_000) })
            f.addView(boton(R.drawable.v_girar, "Girar pantalla") { requestedOrientation = if (resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE) ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT else ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE })
            panel.addView(tiempo); panel.addView(barra, LinearLayout.LayoutParams(-1, (40 * d).toInt())); panel.addView(f); abajo.addView(panel, 0)
            barra.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(b: SeekBar?, x: Int, u: Boolean) { if (u && listo) { p.seekTo(x.toLong(), MediaPlayer.SEEK_CLOSEST_SYNC); hora(x) } }
                override fun onStartTrackingTouch(b: SeekBar?) { arrastra = true }
                override fun onStopTrackingTouch(b: SeekBar?) { arrastra = false; if (listo) p.seekTo(barra.progress.toLong(), MediaPlayer.SEEK_CLOSEST) }
            })
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            if (Sesion.secreta) s.setSecure(true)
            try {
                p.setAudioAttributes(at); m.enReproductor(this@Visor, p)
                p.setOnVideoSizeChangedListener { _, _, _ -> medir() }
                p.setOnPreparedListener { if (!cerrado) { listo = true; barra.max = p.duration; medir(); am.requestAudioFocus(foco); p.start(); velocidad(); pintar(); tic.run() } }
                p.setOnCompletionListener { pintar(); barras(true) }
                p.setOnErrorListener { _, _, _ -> if (!cerrado) h.post { avisar("Este video no se puede reproducir aquí. Prueba abrirlo con otra app."); cerrarVideo() }; true }
                s.holder.addCallback(this); p.prepareAsync()
            } catch (e: Exception) { h.post { avisar("No se pudo abrir el video"); cerrarVideo() } }
        }
        fun velocidad() { try { p.playbackParams = p.playbackParams.setSpeed(vels[vel]) } catch (e: Exception) {} }
        fun medir() { try { val w = p.videoWidth; val a = p.videoHeight; if (w <= 0 || a <= 0) return; val W = raiz.width; val H = raiz.height; val k = min(W.toFloat() / w, H.toFloat() / a); s.layoutParams = FrameLayout.LayoutParams((w * k).toInt(), (a * k).toInt(), Gravity.CENTER) } catch (e: Exception) {} }
        fun ir(n: Int) { if (listo) { p.seekTo((p.currentPosition + n).coerceIn(0, p.duration).toLong(), MediaPlayer.SEEK_CLOSEST) } }
        fun pausar() { if (listo && !cerrado && p.isPlaying) { p.pause(); pintar() } }
        fun hora(x: Int) { tiempo.text = "${Info.dura(x.toLong())} / ${Info.dura(p.duration.toLong())}" }
        fun pintar() { val v = p.isPlaying; play.setImageResource(if (v) R.drawable.v_pausa else R.drawable.v_play); play.contentDescription = if (v) "Pausar" else "Reproducir" }
        val tic = object : Runnable { override fun run() { if (cerrado) return; if (!arrastra) { barra.progress = p.currentPosition; hora(p.currentPosition) }; h.postDelayed(this, 250) } }
        fun cerrar() { cerrado = true; listo = false; am.abandonAudioFocusRequest(foco); try { p.release() } catch (e: Exception) {}; abajo.removeView(panel); window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) }
        override fun surfaceCreated(x: SurfaceHolder) { if (!cerrado) try { p.setDisplay(x) } catch (e: Exception) {} }
        override fun surfaceChanged(x: SurfaceHolder, f: Int, w: Int, a: Int) {}
        override fun surfaceDestroyed(x: SurfaceHolder) { if (!cerrado) try { pausar(); p.setDisplay(null) } catch (e: Exception) {} }
    }

    override fun onConfigurationChanged(c: Configuration) { super.onConfigurationChanged(c); raiz.post { video?.medir(); tira.poner() } }
    override fun onPause() { super.onPause(); video?.pausar() }
    override fun onStop() { super.onStop(); if (Sesion.secreta && !isChangingConfigurations && !isFinishing) { finish() } }
    override fun onSaveInstanceState(o: Bundle) { super.onSaveInstanceState(o); o.putInt("i", i) }
    override fun onDestroy() { if (this::capa.isInitialized) cerrarVideo(); carga.shutdownNow(); dibujos.clear(); super.onDestroy() }
    @Deprecated("Deprecated in Java") override fun onBackPressed() { if (video != null) { cerrarVideo(); barras(true) } else finish() }
    @Deprecated("Deprecated in Java") override fun onActivityResult(q: Int, r: Int, x: Intent?) { super.onActivityResult(q, r, x); Sesion.alVolver(this, q, r, x) }

    /** Dibuja la foto actual con zoom y las vecinas mientras se desliza. */
    private inner class Tira(c: Context) : View(c) {
        var zm = 1f; var px = 0f; var py = 0f; var dx = 0f; var dy = 0f
        private var anim: android.animation.ValueAnimator? = null
        private val txt = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFBBBBBB.toInt(); textSize = 16 * d; textAlign = Paint.Align.CENTER }
        private val redondo = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0x99000000.toInt() }; private val tri = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE }
        fun poner() { anim?.cancel(); zm = 1f; px = 0f; py = 0f; dx = 0f; dy = 0f; contentDescription = actual?.nombre; invalidate() }
        private fun base(g: Drawable) = min(width.toFloat() / g.intrinsicWidth, height.toFloat() / g.intrinsicHeight)
        private fun limitar() { val g = dibujos[actual?.id] ?: return; val b = base(g) * zm; val mx = max(0f, (g.intrinsicWidth * b - width) / 2); val my = max(0f, (g.intrinsicHeight * b - height) / 2); px = px.coerceIn(-mx, mx); py = py.coerceIn(-my, my) }
        private fun borde(s: Float): Boolean { val g = dibujos[actual?.id] ?: return true; val mx = max(0f, (g.intrinsicWidth * base(g) * zm - width) / 2); return if (s > 0) px >= mx - 1 else px <= -mx + 1 }

        override fun onDraw(k: Canvas) {
            for (n in -1..1) {
                val o = n * (width + 24 * d) + dx; if (o >= width || o <= -width) continue
                val m = Sesion.lista.getOrNull(i + n) ?: continue; val g = dibujos[m.id]
                k.save(); k.translate(width / 2f + o + if (n == 0) px else 0f, height / 2f + if (n == 0) py + dy else 0f)
                if (g != null && g.intrinsicWidth > 0) { val b = base(g) * if (n == 0) zm else 1f; k.scale(b, b); g.setBounds(-g.intrinsicWidth / 2, -g.intrinsicHeight / 2, g.intrinsicWidth - g.intrinsicWidth / 2, g.intrinsicHeight - g.intrinsicHeight / 2); g.isFilterBitmap = true; g.draw(k) }
                else k.drawText(if (m.id in malos) "No se pudo abrir este archivo" else "Abriendo…", 0f, 0f, txt)
                k.restore()
                if (m.video) { val x = width / 2f + o; val y = height / 2f + dy; val r = 36 * d; k.drawCircle(x, y, r, redondo); k.drawPath(android.graphics.Path().apply { moveTo(x - r * .3f, y - r * .45f); lineTo(x + r * .5f, y); lineTo(x - r * .3f, y + r * .45f); close() }, tri) }
            }
        }
        override fun verifyDrawable(w: Drawable) = true

        private fun animar(f: (Float) -> Unit, fin: () -> Unit = {}) { anim?.cancel(); var corto = false; anim = android.animation.ValueAnimator.ofFloat(0f, 1f).apply { duration = 200; interpolator = DecelerateInterpolator(); addUpdateListener { f(it.animatedValue as Float); invalidate() }; addListener(object : android.animation.AnimatorListenerAdapter() { override fun onAnimationCancel(a: android.animation.Animator) { corto = true }; override fun onAnimationEnd(a: android.animation.Animator) { if (!corto) fin() } }); start() } }
        private fun pasar(n: Int) { val a = dx; val b = -n * (width + 24 * d); animar({ dx = a + (b - a) * it }) { i += n; mostrar() } }
        private fun zoom(a: Float, fx: Float, fy: Float) { val n = a.coerceIn(1f, 12f); val q = n / zm; px = fx - width / 2f - (fx - width / 2f - px) * q; py = fy - height / 2f - (fy - height / 2f - py) * q; zm = n; limitar(); invalidate() }

        private val escala = ScaleGestureDetector(c, object : ScaleGestureDetector.SimpleOnScaleGestureListener() { override fun onScale(e: ScaleGestureDetector): Boolean { if (actual?.video != true) zoom(zm * e.scaleFactor, e.focusX, e.focusY); return true } })
        private var modo = 0 // 1 mover foto, 2 pasar, 3 cerrar
        private val gestos = GestureDetector(c, object : GestureDetector.SimpleOnGestureListener() {
            override fun onDown(e: MotionEvent): Boolean { anim?.let { if (it.isRunning) it.end() }; modo = 0; return true }
            override fun onSingleTapConfirmed(e: MotionEvent): Boolean { if (actual?.video == true && abs(e.x - width / 2) < 70 * d && abs(e.y - height / 2) < 70 * d) tocarVideo() else barras(!visibles); return true }
            override fun onDoubleTap(e: MotionEvent): Boolean { if (actual?.video == true) return true; val g = dibujos[actual?.id] ?: return true; val meta = if (zm > 1.05f) 1f else max(2.5f, max(width / (g.intrinsicWidth * base(g)), height / (g.intrinsicHeight * base(g)))); val a = zm; animar({ zoom(a + (meta - a) * it, e.x, e.y) }); return true }
            override fun onScroll(a: MotionEvent?, b: MotionEvent, x: Float, y: Float): Boolean {
                if (b.pointerCount > 1) return true
                if (modo == 0) modo = if (zm > 1.02f && !(abs(x) > abs(y) * 1.5f && borde(-x))) 1 else if (abs(x) > abs(y)) 2 else if (y < 0 && zm <= 1.02f) 3 else if (zm > 1.02f) 1 else 4
                when (modo) { 1 -> { px -= x; py -= y; limitar() }; 2 -> { dx -= x; if (dx > 0 && i == 0 || dx < 0 && i == Sesion.lista.size - 1) dx *= .6f }; 3 -> dy = max(0f, dy - y) }
                invalidate(); return true
            }
            override fun onFling(a: MotionEvent?, b: MotionEvent, vx: Float, vy: Float): Boolean {
                if (modo == 2) soltar(vx) else if (modo == 1) { val x = px; val y = py; animar({ px = x + vx * .12f * it; py = y + vy * .12f * it; limitar() }) } else if (modo == 3 && vy > 1500) finish() else return false
                modo = 9; return true
            }
        })
        private fun soltar(v: Float) { val n = if (dx < -width * .3f || v < -900 && dx < 0) 1 else if (dx > width * .3f || v > 900 && dx > 0) -1 else 0; if (n != 0 && i + n in Sesion.lista.indices) pasar(n) else { val a = dx; animar({ dx = a * (1 - it) }) } }
        override fun onTouchEvent(e: MotionEvent): Boolean {
            escala.onTouchEvent(e); if (!escala.isInProgress) gestos.onTouchEvent(e)
            if (e.actionMasked == MotionEvent.ACTION_UP || e.actionMasked == MotionEvent.ACTION_CANCEL) { if (modo == 2) soltar(0f) else if (modo == 3) { if (dy > height * .18f) finish() else { val a = dy; animar({ dy = a * (1 - it) }) } }; if (modo != 9) modo = 0 }
            return true
        }
    }
}
