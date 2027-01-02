package org.supersnufkin.pachimicroos

import android.annotation.SuppressLint
import android.app.PictureInPictureParams
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.Rational
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.ConsoleMessage
import android.webkit.PermissionRequest
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.activity.addCallback
import androidx.activity.enableEdgeToEdge
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.fragment.app.FragmentActivity
import org.json.JSONObject
import java.util.concurrent.LinkedBlockingQueue

/** La única pantalla: la interfaz es web y las partes del teléfono (cámara, video, juegos, páginas) van debajo o encima. */
class Principal : FragmentActivity() {
    lateinit var web: WebView
    private lateinit var marco: FrameLayout
    lateinit var abajo: FrameLayout
    lateinit var arriba: FrameLayout
    val entradas = LinkedBlockingQueue<String>()
    private var lista = false
    private val llegan = ArrayList<JSONObject>()
    private val vistas = HashMap<String, View>()
    private val cajas = HashMap<String, IntArray?>()
    private var llena = false
    var visible = false; private set

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        enableEdgeToEdge()
        Pachi.pantalla = this
        marco = FrameLayout(this); abajo = FrameLayout(this); arriba = FrameLayout(this)
        for (x in listOf(abajo, arriba)) x.clipChildren = true
        creaWeb()
        marco.addView(abajo, -1, -1); marco.addView(web, -1, -1); marco.addView(arriba, -1, -1)
        setContentView(marco); volumeControlStream = android.media.AudioManager.STREAM_MUSIC
        ViewCompat.setOnApplyWindowInsetsListener(marco) { v, i ->
            val s = if (llena || navLlena) androidx.core.graphics.Insets.NONE else i.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val t = i.getInsets(WindowInsetsCompat.Type.ime())
            v.setPadding(s.left, s.top, s.right, maxOf(s.bottom, t.bottom)); WindowInsetsCompat.CONSUMED
        }
        pintaTema(Datos.obj("colores"))
        onBackPressedDispatcher.addCallback(this) { if (!Navega.sale()) web.evaluateJavascript("atras()") { if (it != "true") moveTaskToBack(true) } }
        recibe(intent, b == null)
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun creaWeb() {
        web = WebView(this)
        web.setBackgroundColor(Color.TRANSPARENT); web.overScrollMode = View.OVER_SCROLL_NEVER; web.isVerticalScrollBarEnabled = false
        web.settings.apply { javaScriptEnabled = true; domStorageEnabled = true; textZoom = 100; minimumFontSize = 1; minimumLogicalFontSize = 1; allowFileAccess = false; allowContentAccess = false; mediaPlaybackRequiresUserGesture = false; mixedContentMode = WebSettings.MIXED_CONTENT_ALWAYS_ALLOW; cacheMode = WebSettings.LOAD_DEFAULT; setSupportZoom(false) }
        if (BuildConfig.ENSAYO) WebView.setWebContentsDebuggingEnabled(true)
        web.addJavascriptInterface(Nat(this), "Nat")
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(v: WebView, q: WebResourceRequest): WebResourceResponse? = if (q.url.host == Sirve.CASA) Sirve.da(q.url, q.requestHeaders, entradas) else null
            override fun shouldOverrideUrlLoading(v: WebView, q: WebResourceRequest): Boolean { if (q.url.host == Sirve.CASA) return false; if (q.isForMainFrame) abre("navegador", jo("ir" to q.url.toString())); return true }
            override fun onRenderProcessGone(v: WebView, d: RenderProcessGoneDetail): Boolean { // sin memoria: se vuelve a empezar en lugar de cerrarse
                if (v !== web) return true
                lista = false; vistas.keys.toList().forEach { quita(it) }; marco.removeView(web); web.destroy(); creaWeb(); marco.addView(web, 1, ViewGroup.LayoutParams(-1, -1)); return true }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onPermissionRequest(q: PermissionRequest) { // cámara y micrófono para el lector de códigos y PachiBand
                if (q.origin.host != Sirve.CASA) return q.deny()
                val f = q.resources.mapNotNull { when (it) { PermissionRequest.RESOURCE_VIDEO_CAPTURE -> android.Manifest.permission.CAMERA; PermissionRequest.RESOURCE_AUDIO_CAPTURE -> android.Manifest.permission.RECORD_AUDIO; else -> null } }
                permisos(f) { ok -> if (ok) q.grant(q.resources) else q.deny() }
            }
            override fun onConsoleMessage(m: ConsoleMessage): Boolean { if (m.messageLevel() >= ConsoleMessage.MessageLevel.WARNING) android.util.Log.w("pachi-ui", "${m.message()} (${m.sourceId().substringAfterLast('/')}:${m.lineNumber()})"); return true }
        }
        web.loadUrl("https://${Sirve.CASA}/ui/index.html")
    }

    // ---- hablar con la interfaz
    fun js(t: String) { Pachi.ui.post { if (!isDestroyed) web.evaluateJavascript(t, null) } }
    fun responde(id: Int, ok: Boolean, v: Any?) = js("responde($id,$ok,${aJs(v)})")
    fun evento(n: String, v: Any?) { if (lista) js("evento(${JSONObject.quote(n)},${aJs(v)})") }
    fun abre(app: String, args: JSONObject? = null) = llega(jo("app" to app, "args" to args))
    private fun llega(o: JSONObject) { Pachi.ui.post { if (lista) js("llega($o)") else llegan.add(o) } }
    fun listo() { lista = true; llegan.forEach { js("llega($it)") }; llegan.clear(); Musica.cuenta(); reportFullyDrawn() }

    // ---- lo que llega de fuera
    override fun onNewIntent(i: Intent) { super.onNewIntent(i); setIntent(i); recibe(i, true) }
    private fun recibe(i: Intent?, nuevo: Boolean) {
        if (i == null || !nuevo || i.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY != 0) return
        i.getStringExtra("app")?.let { a -> if (i.component?.className == javaClass.name && callerConfiable(i)) return abre(a, i.getStringExtra("args")?.let { try { JSONObject(it) } catch (e: Exception) { null } }) }
        when (i.action) {
            Intent.ACTION_SEND, Intent.ACTION_SEND_MULTIPLE -> {
                @Suppress("DEPRECATION") val us = (if (i.action == Intent.ACTION_SEND) listOfNotNull(i.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)) else i.getParcelableArrayListExtra<Uri>(Intent.EXTRA_STREAM).orEmpty()).take(100)
                val t = i.getCharSequenceExtra(Intent.EXTRA_TEXT)?.toString()?.take(1_000_000); val s = i.getStringExtra(Intent.EXTRA_SUBJECT)
                Pachi.fondo.execute { val l = us.mapNotNull { traeUri(it) }; if (l.isNotEmpty() || !t.isNullOrBlank()) llega(jo("comparte" to jo("texto" to t, "asunto" to s, "archivos" to ja(l)))) }
            }
            Intent.ACTION_VIEW -> i.data?.let { u -> Pachi.fondo.execute { traeUri(u)?.let { f -> val n = f.getString("n"); val a = jo("tmp" to f.getString("tmp"), "n" to n)
                if (Regex("\\.(ora|kra)$", RegexOption.IGNORE_CASE).containsMatchIn(n)) abre("paint", a) else abre("lector", a) } } }
        }
    }
    /** Solo esta app manda órdenes con «app»: sus avisos, widgets y atajos. Abrir una app con datos raros no hace daño, pero no se acepta de otras. */
    private fun callerConfiable(i: Intent): Boolean = i.action == ABRE || i.action?.startsWith("$ABRE.") == true
    /** Copia lo compartido a la carpeta temporal. Nunca acepta archivos privados de esta misma app. */
    fun traeUri(u: Uri): JSONObject? = try {
        if (u.scheme != "content" || u.authority?.startsWith(packageName) == true) null else {
            val (n, _) = Archiva.nombreDe(u); val f = Datos.nuevoTmp(n)
            contentResolver.openInputStream(u)!!.use { a -> f.outputStream().use { a.copyTo(it, 1 shl 17) } }
            jo("n" to n, "tipo" to (contentResolver.getType(u) ?: Sirve.tipo(n)), "b" to f.length(), "tmp" to f.name)
        }
    } catch (e: Exception) { null }

    // ---- pantalla
    fun pintaTema(o: JSONObject) {
        fun c(k: String, x: String) = try { Color.parseColor(o.optString(k, x)) } catch (e: Exception) { Color.parseColor(x) }
        fondo = c("bg", "#040a06"); marco.setBackgroundColor(if (llena) Color.BLACK else fondo)
        WindowCompat.getInsetsController(window, marco).apply { isAppearanceLightStatusBars = false; isAppearanceLightNavigationBars = false }
    }
    private var fondo = Color.BLACK
    fun pantalla(giro: String, llena: Boolean, viva: Boolean) {
        requestedOrientation = when (giro) { "echado" -> ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE; "libre" -> ActivityInfo.SCREEN_ORIENTATION_FULL_USER; else -> if (resources.configuration.smallestScreenWidthDp >= 600) ActivityInfo.SCREEN_ORIENTATION_FULL_USER else ActivityInfo.SCREEN_ORIENTATION_PORTRAIT }
        window.setFlags(if (viva) WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON else 0, WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        if (llena != this.llena) {
            this.llena = llena; marco.setBackgroundColor(if (llena) Color.BLACK else fondo)
            WindowCompat.getInsetsController(window, marco).apply { systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE; if (llena) hide(WindowInsetsCompat.Type.systemBars()) else show(WindowInsetsCompat.Type.systemBars()) }
            ViewCompat.requestApplyInsets(marco)
        }
    }
    /** Un video de una página a pantalla completa. */
    fun llenaNav(v: Boolean) { requestedOrientation = if (v) ActivityInfo.SCREEN_ORIENTATION_FULL_USER else ActivityInfo.SCREEN_ORIENTATION_PORTRAIT; navLlena = v; WindowCompat.getInsetsController(window, marco).apply { systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE; if (v || llena) hide(WindowInsetsCompat.Type.systemBars()) else show(WindowInsetsCompat.Type.systemBars()) }; marco.setBackgroundColor(if (v || llena) Color.BLACK else fondo); ViewCompat.requestApplyInsets(marco) }
    private var navLlena = false
    fun secreto(v: Boolean) = window.setFlags(if (v) WindowManager.LayoutParams.FLAG_SECURE else 0, WindowManager.LayoutParams.FLAG_SECURE)

    /** Coloca una vista del teléfono en el hueco que dejó la interfaz. */
    fun hueco(que: String, caja: String) {
        if (caja.isEmpty()) return quita(que)
        val r = caja.split(',').map { it.toInt() }.toIntArray()
        cajas[que] = r
        val v = vistas[que] ?: when (que) { "nav" -> Navega.vista(this); "video" -> Video.vista(this); "camara" -> Camara.vista(this); "juego" -> Juego.vista(this); else -> return }.also { n ->
            vistas[que] = n; (n.parent as? ViewGroup)?.removeView(n); (if (que == "nav") arriba else abajo).addView(n, FrameLayout.LayoutParams(1, 1)) }
        val oculta = r[2] == 0 || r[3] == 0
        v.visibility = if (oculta && que == "nav") View.INVISIBLE else View.VISIBLE
        if (oculta) return
        val p = v.layoutParams as FrameLayout.LayoutParams
        if (p.leftMargin != r[0] || p.topMargin != r[1] || p.width != r[2] || p.height != r[3]) { p.leftMargin = r[0]; p.topMargin = r[1]; p.width = r[2]; p.height = r[3]; v.layoutParams = p }
    }
    private fun quita(que: String) { cajas.remove(que); vistas.remove(que)?.let { (it.parent as? ViewGroup)?.removeView(it) } }

    fun brillo(v: Float) { window.attributes = window.attributes.apply { screenBrightness = if (v < 0) -1f else v.coerceIn(.01f, 1f) } }

    // ---- pedir algo a Android y esperar la respuesta
    private val esperan = HashMap<Int, (Int, Intent?) -> Unit>(); private var nEspera = 100
    @Suppress("DEPRECATION")
    fun pideActividad(i: Intent, f: (Int, Intent?) -> Unit) { enUi { val n = ++nEspera; esperan[n] = f; try { startActivityForResult(i, n) } catch (e: Exception) { esperan.remove(n); f(-2, null) } } }
    @Suppress("DEPRECATION")
    fun pideRemitente(s: android.content.IntentSender, f: (Boolean) -> Unit) { enUi { val n = ++nEspera; esperan[n] = { r, _ -> f(r == RESULT_OK) }; try { startIntentSenderForResult(s, n, null, 0, 0, 0) } catch (e: Exception) { esperan.remove(n); f(false) } } }
    @Deprecated("") @Suppress("DEPRECATION")
    override fun onActivityResult(q: Int, r: Int, d: Intent?) { super.onActivityResult(q, r, d); esperan.remove(q)?.invoke(r, d) }
    private val piden = HashMap<Int, (Boolean) -> Unit>()
    fun tiene(ps: List<String>) = ps.all { checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }
    fun permisos(ps: List<String>, f: (Boolean) -> Unit) { enUi { if (tiene(ps)) f(true) else { val n = (++nEspera) and 0xffff; piden[n] = f; @Suppress("DEPRECATION") requestPermissions(ps.toTypedArray(), n) } } }
    @Deprecated("") @Suppress("DEPRECATION")
    override fun onRequestPermissionsResult(q: Int, ps: Array<String>, g: IntArray) { super.onRequestPermissionsResult(q, ps, g); piden.remove(q)?.invoke(g.isNotEmpty() && g.any { it == PackageManager.PERMISSION_GRANTED }) }

    fun lanza(i: Intent, mal: String = "No hay una app para eso") { enUi { try { startActivity(i) } catch (e: Exception) { js("aviso(${JSONObject.quote(mal)})") } } }

    // ---- vida
    override fun onResume() { super.onResume(); visible = true; Pachi.pantalla = this; web.onResume(); Navega.sigue(); evento("vuelve", null); Musica.cuenta(); Puente.visible(true) }
    override fun onPause() { super.onPause(); visible = false; if (!enPip()) { evento("fondo", null); Navega.para(); Video.fondo() }; Puente.visible(false) }
    override fun onDestroy() { if (Pachi.pantalla === this) Pachi.pantalla = null; Navega.fin(); Video.cierra(); Camara.cierra(); Juego.cierra(); Term.cierra(); web.destroy(); super.onDestroy() }

    // ---- botones de volumen, mandos y teclado
    override fun dispatchKeyEvent(e: KeyEvent): Boolean {
        if ((e.keyCode == KeyEvent.KEYCODE_VOLUME_DOWN || e.keyCode == KeyEvent.KEYCODE_VOLUME_UP) && cajas["camara"]?.let { it[2] > 0 && it[3] > 0 } == true) { if (e.action == KeyEvent.ACTION_DOWN && e.repeatCount == 0) evento("boton_vol", null); return true }
        if (delSistema(e)) return false
        if (Juego.tecla(e)) return true
        return super.dispatchKeyEvent(e)
    }
    override fun dispatchGenericMotionEvent(e: MotionEvent): Boolean = Juego.palanca(e) || super.dispatchGenericMotionEvent(e)

    // ---- ventana flotante del video
    fun enPip() = Build.VERSION.SDK_INT >= 26 && isInPictureInPictureMode
    fun pip() { val (w, h) = Video.medida(); val r = (w.toFloat() / h).coerceIn(.42f, 2.38f); try { enterPictureInPictureMode(PictureInPictureParams.Builder().setAspectRatio(Rational((r * 1000).toInt(), 1000)).build()) } catch (e: Exception) { js("aviso('Este teléfono no permite ventanas flotantes')") } }
    override fun onPictureInPictureModeChanged(p: Boolean, c: Configuration) {
        super.onPictureInPictureModeChanged(p, c); web.visibility = if (p) View.INVISIBLE else View.VISIBLE
        if (!p && !visible) Video.fondo()
    }
    companion object { const val ABRE = "org.supersnufkin.ABRE" }
}
