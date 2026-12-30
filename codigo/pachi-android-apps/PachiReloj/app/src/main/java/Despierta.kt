package org.supersnufkin.pachireloj

import android.app.Activity
import android.app.KeyguardManager
import android.content.Intent
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import org.supersnufkin.pachi.comun.Estilo

/** Pantalla que aparece cuando suena la alarma, también con el teléfono bloqueado. */
class Despierta : Activity() {
    private val h = Handler(Looper.getMainLooper())
    private lateinit var reloj: TextView
    private lateinit var texto: TextView
    private lateinit var luego: Button

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        setShowWhenLocked(true); setTurnScreenOn(true)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val t = Estilo.esTerminal(this); val d = resources.displayMetrics.density
        val ac = if (t) Estilo.acento(this) else 0xFF14213D.toInt()
        val letra = try { Typeface.createFromAsset(assets, if (t) "jb.ttf" else "ft.ttf") } catch (e: Exception) { Typeface.MONOSPACE }
        val caja = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER_HORIZONTAL; setBackgroundColor(Estilo.fondo(this@Despierta)); fitsSystemWindows = true; val p = (24 * d).toInt(); setPadding(p, p, p, p) }
        fun hueco(n: Float) = caja.addView(android.view.View(this), LinearLayout.LayoutParams(1, 0, n))
        reloj = TextView(this).apply { textSize = 84f; typeface = letra; setTextColor(ac); gravity = Gravity.CENTER; maxLines = 1; setAutoSizeTextTypeUniformWithConfiguration(40, 96, 2, 2) }
        texto = TextView(this).apply { textSize = 24f; typeface = letra; setTextColor(if (t) 0xFFE3EFE7.toInt() else 0xFF14213D.toInt()); gravity = Gravity.CENTER; maxLines = 4 }
        fun boton(fondo: Int, tinta: Int, borde: Int) = Button(this).apply {
            textSize = 20f; typeface = letra; isAllCaps = false; setTextColor(tinta); stateListAnimator = null
            background = GradientDrawable().apply { setColor(fondo); cornerRadius = (if (t) 6 else 28) * d; setStroke((1.5f * d).toInt(), borde) }
        }
        luego = boton(if (t) 0xFF070B08.toInt() else 0xFFFFFFFF.toInt(), if (t) 0xFFE3EFE7.toInt() else 0xFF14213D.toInt(), if (t) ac else 0xFFC9D0DB.toInt())
        val apagar = boton(if (t) 0xFFFFB238.toInt() else 0xFFFFC928.toInt(), 0xFF14213D.toInt(), 0).apply { text = if (t) "apagar" else "Apagar" }
        hueco(1f); caja.addView(reloj, LinearLayout.LayoutParams(-1, (130 * d).toInt())); caja.addView(texto, LinearLayout.LayoutParams(-1, -2)); hueco(1.4f)
        val alto = (84 * d).toInt()
        caja.addView(luego, LinearLayout.LayoutParams(-1, alto)); caja.addView(android.view.View(this), LinearLayout.LayoutParams(1, (16 * d).toInt())); caja.addView(apagar, LinearLayout.LayoutParams(-1, alto))
        setContentView(caja)
        luego.setOnClickListener { Sonando.posponer(this); finish() }
        apagar.setOnClickListener { stopService(Intent(this, Sonando::class.java)); finish() }
        Sonando.alTerminar = { if (!isFinishing) finish() }
        pintar()
    }
    override fun onNewIntent(i: Intent?) { super.onNewIntent(i); pintar() }
    override fun onResume() { super.onResume(); if (Sonando.actual == null) finish() else tic.run() }
    override fun onPause() { super.onPause(); h.removeCallbacks(tic) }
    private val tic = object : Runnable { override fun run() { pintar(); h.postDelayed(this, 1000) } }
    private fun pintar() {
        val a = Sonando.actual ?: return; val t = Estilo.esTerminal(this)
        reloj.text = Datos.hora(this, System.currentTimeMillis()); texto.text = Sonando.titulo(a)
        val s = if (a.optString("tipo") == "timer") "1 minuto más" else "Posponer ${a.optInt("pos", 10)} min"; luego.text = if (t) s.lowercase() else s
    }
    @Deprecated("Deprecated in Java") override fun onBackPressed() {} // no se apaga por accidente
    override fun onDestroy() { Sonando.alTerminar = null; super.onDestroy() }
}
