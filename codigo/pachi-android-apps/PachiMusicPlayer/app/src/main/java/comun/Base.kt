package org.supersnufkin.pachi.comun

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

/** Pantalla común: una interfaz local, sin red, y un puente con lo que necesita del teléfono. */
abstract class Base : Activity() {
    protected lateinit var web: WebView
    private lateinit var raiz: FrameLayout
    protected val hilo = Executors.newSingleThreadExecutor()
    private val porGuardar by lazy { File(cacheDir, "por-guardar.tmp") }
    protected var lista = false

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        raiz = FrameLayout(this)
        web = crearWeb()
        raiz.addView(web, FrameLayout.LayoutParams(-1, -1))
        setContentView(raiz)
        raiz.setOnApplyWindowInsetsListener { v, i ->
            if (Build.VERSION.SDK_INT >= 30) {
                val m = i.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
                v.setPadding(m.left, m.top, m.right, m.bottom)
                WindowInsets.CONSUMED
            } else {
                @Suppress("DEPRECATION")
                v.setPadding(i.systemWindowInsetLeft, i.systemWindowInsetTop, i.systemWindowInsetRight, i.systemWindowInsetBottom)
                @Suppress("DEPRECATION") i.consumeSystemWindowInsets()
            }
        }
        web.settings.apply {
            javaScriptEnabled = true
            blockNetworkLoads = true
            allowContentAccess = false
            textZoom = 100
        }
        web.overScrollMode = View.OVER_SCROLL_NEVER
        web.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS // ninguna contraseña se ofrece a otros servicios
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView?, r: WebResourceRequest?) = true
            override fun shouldInterceptRequest(v: WebView?, r: WebResourceRequest?): WebResourceResponse? {
                val u = r?.url ?: return null
                return if (u.host == "pachi.local") servir(u) else super.shouldInterceptRequest(v, r)
            }
            override fun onPageFinished(v: WebView?, u: String?) { lista = true; alCargar() }
        }
        web.addJavascriptInterface(puente(), "Puente")
        vestir()
        web.loadUrl("file:///android_asset/index.html")
    }

    /** Colores de las barras del sistema. */
    protected fun vestir() {
        val claro = !Estilo.esTerminal(this)
        raiz.setBackgroundColor(Estilo.fondo(this))
        web.setBackgroundColor(Estilo.fondo(this))
        @Suppress("DEPRECATION")
        window.statusBarColor = Estilo.fondo(this)
        @Suppress("DEPRECATION")
        window.navigationBarColor = Estilo.fondo(this)
        if (Build.VERSION.SDK_INT >= 30) {
            val m = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS or WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
            window.insetsController?.setSystemBarsAppearance(if (claro) m else 0, m)
        } else {
            @Suppress("DEPRECATION")
            window.decorView.systemUiVisibility = if (claro) View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR else 0
        }
    }

    protected abstract fun puente(): Puente
    protected open fun crearWeb() = WebView(this)
    protected open fun alCargar() {}
    /** Archivos locales que pide la interfaz (miniaturas). Nunca sale a la red. */
    protected open fun servir(u: android.net.Uri): WebResourceResponse? = null

    /** Avisa a la interfaz. Los datos viajan siempre como JSON. */
    fun avisar(tipo: String, datos: Any?) = runOnUiThread {
        if (lista && !isDestroyed) {
            val d = when (datos) { null -> "null"; is String -> JSONObject.quote(datos); else -> datos.toString() }
            web.evaluateJavascript("window.recibir&&recibir(${JSONObject.quote(tipo)},$d)", null)
        }
    }

    override fun onResume() {
        super.onResume()
        hilo.execute {
            if (Estilo.ponerseAlDia(this)) runOnUiThread { vestir(); avisar("estilo", Estilo.leer(this)); Estilo.alCambiar?.invoke(this) }
            else avisar("estilo", Estilo.leer(this))
        }
    }

    // El ícono se cambia al salir: hacerlo con la app abierta la cierra en algunos teléfonos.
    override fun onStop() { super.onStop(); if (!isChangingConfigurations) Estilo.ponerIcono(this) }

    override fun onDestroy() { lista = false; hilo.shutdown(); raiz.removeView(web); web.destroy(); super.onDestroy() }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        web.evaluateJavascript("window.atras?atras():false") { r -> if (r != "true") finish() }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(q: Int, r: Int, d: Intent?) {
        super.onActivityResult(q, r, d)
        val u = d?.data
        if (q == 71) {
            if (r != RESULT_OK || u == null) { porGuardar.delete(); return }
            hilo.execute {
                val bien = try { contentResolver.openOutputStream(u, "wt")!!.use { s -> porGuardar.inputStream().use { it.copyTo(s) } }; true } catch (e: Exception) { false }
                porGuardar.delete()
                avisar("guardado", bien)
            }
        } else if (q == 72 && r == RESULT_OK && u != null) hilo.execute {
            val t = try {
                contentResolver.openInputStream(u)!!.use { e ->
                    val s = java.io.ByteArrayOutputStream(); val b = ByteArray(16384)
                    while (true) { val n = e.read(b); if (n < 0) break; s.write(b, 0, n); if (s.size() > 20_000_000) throw IllegalStateException() }
                    s.toString("UTF-8")
                }
            } catch (e: Exception) { null }
            // La interfaz pudo haberse recargado mientras se elegía el archivo.
            runOnUiThread { web.postDelayed({ avisar("abierto", t) }, 300) }
        }
    }

    open inner class Puente {
        @JavascriptInterface fun estilo() = Estilo.leer(this@Base).toString()

        @JavascriptInterface fun ponerEstilo(j: String) {
            Estilo.guardar(this@Base, JSONObject(j), System.currentTimeMillis())
            runOnUiThread { vestir(); Estilo.alCambiar?.invoke(this@Base) }
            hilo.execute { Estilo.repartir(this@Base) }
        }

        @JavascriptInterface fun version(): String = packageManager.getPackageInfo(packageName, 0).versionName ?: ""

        @JavascriptInterface fun leer(nombre: String): String? {
            val f = archivo(nombre)
            return try { android.util.AtomicFile(f).readFully().toString(Charsets.UTF_8) } catch (e: Exception) { null }
        }

        @JavascriptInterface fun escribir(nombre: String, texto: String): Boolean {
            val a = android.util.AtomicFile(archivo(nombre))
            val s = try { a.startWrite() } catch (e: Exception) { return false }
            return try { s.write(texto.toByteArray()); a.finishWrite(s); true } catch (e: Exception) { a.failWrite(s); false }
        }

        private fun archivo(n: String) = File(filesDir, n.filter { it.isLetterOrDigit() || it == '-' } + ".json")

        @JavascriptInterface fun exportar(nombre: String, mime: String, texto: String) = runOnUiThread {
            try {
                porGuardar.writeText(texto)
                @Suppress("DEPRECATION")
                startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(mime).putExtra(Intent.EXTRA_TITLE, nombre), 71)
            } catch (e: Exception) { porGuardar.delete(); avisar("guardado", false) }
        }

        @JavascriptInterface fun abrir() = runOnUiThread {
            try {
                @Suppress("DEPRECATION")
                startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 72)
            } catch (e: Exception) { avisar("abierto", null) }
        }

        @JavascriptInterface fun copiar(t: String) = runOnUiThread {
            (getSystemService(CLIPBOARD_SERVICE) as android.content.ClipboardManager).setPrimaryClip(android.content.ClipData.newPlainText("Pachi", t))
        }

        @JavascriptInterface fun vibrar() = runOnUiThread {
            web.performHapticFeedback(android.view.HapticFeedbackConstants.KEYBOARD_TAP)
        }
    }
}
