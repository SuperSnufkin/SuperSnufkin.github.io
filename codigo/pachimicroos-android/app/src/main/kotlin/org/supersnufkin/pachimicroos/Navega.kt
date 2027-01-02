package org.supersnufkin.pachimicroos

import android.annotation.SuppressLint
import android.app.AlertDialog
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.net.Uri
import android.os.Environment
import android.os.Message
import android.print.PrintManager
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.GeolocationPermissions
import android.webkit.PermissionRequest
import android.webkit.RenderProcessGoneDetail
import android.webkit.SslErrorHandler
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebStorage
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.webkit.ProfileStore
import androidx.webkit.ScriptHandler
import androidx.webkit.WebSettingsCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicInteger

/** Las páginas: pestañas de verdad, sin anuncios ni rastreadores, con las mismas listas que en la computadora. */
object Navega {
    private val c get() = Pachi.app
    private class Hoja(val id: String, val priv: Boolean) { lateinit var w: WebView; var u = ""; var base = ""; var guion: ScriptHandler? = null; var escr = false; val bl = AtomicInteger(); var subida = ""; var mala = false; var malU = "" }
    private val hojas = LinkedHashMap<String, Hoja>(); private var caja: FrameLayout? = null; private var cual = ""
    @Volatile private var op = jo("anuncios" to true, "rastreo" to true, "https" to true, "zoom" to 100); @Volatile private var sin = emptySet<String>()
    private val sinCifrar = ConcurrentHashMap.newKeySet<String>()

    fun vista(x: Context): View = FrameLayout(x).also { it.setBackgroundColor(Color.BLACK); caja = it; hojas[cual]?.let(::mete) }
    private fun mete(h: Hoja) { val k = caja ?: return; (h.w.parent as? ViewGroup)?.removeView(h.w); k.removeAllViews(); k.addView(h.w, -1, -1); h.w.onResume() }

    // ---- escudo
    private val listas = ConcurrentHashMap<String, HashSet<String>>()
    private fun lista(n: String) = listas.getOrPut(n) { HashSet<String>(120_000).apply { c.assets.open("listas/$n.txt").bufferedReader().forEachLine { if (it.isNotEmpty()) add(it) } } }
    private fun en(host: String, n: String): Boolean { val l = lista(n); var h = host; while (true) { if (h in l) return true; val i = h.indexOf('.'); if (i < 0) return false; h = h.substring(i + 1); if ('.' !in h) return false } }
    private fun base(h: String): String { val p = h.split('.'); return p.takeLast(if (p.size > 2 && p.last().length == 2 && p[p.size - 2].length <= 3) 3 else 2).joinToString(".") }
    private fun local(h: String) = h == "localhost" || h.isEmpty() || h.endsWith(".local") || h.endsWith(".lan") || h.endsWith(".home") || h.replace(".", "").all { it.isDigit() } || ':' in h
    private fun anfitrion(u: String?) = try { Uri.parse(u).host.orEmpty().lowercase() } catch (e: Exception) { "" }
    private fun exento(h: String) = h in sin || h.removePrefix("www.") in sin
    private val css by lazy { c.assets.open("listas/ocultar.txt").bufferedReader().readLines().filter { it.isNotBlank() }.chunked(200).joinToString("") { it.joinToString(",") + "{display:none!important}" } }
    private fun guion() = "if(!${ja(sin)}.includes(location.hostname.replace(/^www\\./,''))){try{const h=new CSSStyleSheet();h.replaceSync(${JSONObject.quote(css)});document.adoptedStyleSheets=[...document.adoptedStyleSheets,h]}catch(e){}}" + "try{Object.defineProperty(Navigator.prototype,'globalPrivacyControl',{get:()=>true})}catch(e){}"
    private val VACIO get() = WebResourceResponse("text/plain", "utf-8", 204, "No Content", mapOf("Access-Control-Allow-Origin" to "*"), ByteArrayInputStream(ByteArray(0)))

    private fun avisa(h: Hoja, vararg p: Pair<String, Any?>) = Pachi.evento("nav", jo("id" to h.id, *p))
    private fun estado(h: Hoja, vararg p: Pair<String, Any?>) { if (h.mala) return avisa(h, "atras" to h.w.canGoBack(), "adel" to h.w.canGoForward(), *p); avisa(h, "u" to h.u.ifEmpty { null }, "n" to h.w.title?.takeIf { it.isNotBlank() && it != "about:blank" }, "atras" to h.w.canGoBack(), "adel" to h.w.canGoForward(), *p) }

    private val UA by lazy { WebSettings.getDefaultUserAgent(c).replace("; wv", "").replace(Regex("Version/[\\d.]+ "), "") }
    private val UA_PC by lazy { UA.replace(Regex("\\(Linux; Android[^)]*\\)"), "(X11; Linux x86_64)").replace(" Mobile", "") }

    @SuppressLint("SetJavaScriptEnabled")
    private fun crea(p: Principal, id: String, priv: Boolean): Hoja {
        val h = Hoja(id, priv); val w = WebView(p); h.w = w
        if (priv && WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) { ProfileStore.getInstance().getOrCreateProfile("privada"); WebViewCompat.setProfile(w, "privada") }
        w.setBackgroundColor(Color.WHITE); w.isVerticalScrollBarEnabled = true
        w.settings.apply { javaScriptEnabled = true; domStorageEnabled = true; useWideViewPort = true; loadWithOverviewMode = true; builtInZoomControls = true; displayZoomControls = false; setSupportMultipleWindows(true); javaScriptCanOpenWindowsAutomatically = false; mediaPlaybackRequiresUserGesture = true; allowFileAccess = false; allowContentAccess = false; userAgentString = UA; safeBrowsingEnabled = false
            if (priv && !WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) cacheMode = WebSettings.LOAD_NO_CACHE
            if (WebViewFeature.isFeatureSupported(WebViewFeature.REQUESTED_WITH_HEADER_ALLOW_LIST)) WebSettingsCompat.setRequestedWithHeaderOriginAllowList(this, emptySet()) }
        aplica(h); w.webViewClient = Cliente(p, h); w.webChromeClient = Cromo(p, h)
        w.setFindListener { n, t, _ -> avisa(h, "busca" to if (t == 0) "Nada" else "${n + 1} de $t") }
        w.setDownloadListener { u, ua, cd, mi, _ -> baja(h, u, ua, cd, mi) }
        w.setOnLongClickListener { val r = w.hitTestResult; val t = r.type
            when (t) { WebView.HitTestResult.SRC_ANCHOR_TYPE -> { avisa(h, "toca" to jo("u" to r.extra)); true }; WebView.HitTestResult.IMAGE_TYPE -> { avisa(h, "toca" to jo("img" to r.extra)); true }
                WebView.HitTestResult.SRC_IMAGE_ANCHOR_TYPE -> { val m = android.os.Handler(android.os.Looper.getMainLooper()) { q: Message -> avisa(h, "toca" to jo("u" to q.data.getString("url"), "img" to r.extra)); true }.obtainMessage(); w.requestFocusNodeHref(m); true }
                else -> false } }
        hojas[id] = h; return h
    }
    private fun aplica(h: Hoja) { val s = h.w.settings; s.textZoom = op.optInt("zoom", 100); CookieManager.getInstance().setAcceptThirdPartyCookies(h.w, !op.optBoolean("rastreo", true))
        if (WebViewFeature.isFeatureSupported(WebViewFeature.ALGORITHMIC_DARKENING)) WebSettingsCompat.setAlgorithmicDarkeningAllowed(s, op.optBoolean("oscuro"))
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) { h.guion?.remove(); h.guion = if (op.optBoolean("anuncios", true)) WebViewCompat.addDocumentStartJavaScript(h.w, guion(), setOf("*")) else null } }
    private val CAB = mapOf("DNT" to "1", "Sec-GPC" to "1")
    private fun carga(h: Hoja, u0: String) { h.mala = false; val u = sube(h, u0); h.u = u; h.base = base(anfitrion(u)); h.w.loadUrl(u, CAB) }
    /** http pasa a https si pediste conexiones seguras. */
    private fun sube(h: Hoja, u: String): String { val a = anfitrion(u); if (u.startsWith("http://") && op.optBoolean("https", true) && !local(a) && a !in sinCifrar && Uri.parse(u).port in setOf(-1, 80)) { h.subida = u; return "https://" + u.removePrefix("http://").replaceFirst(":80/", "/") }; return u }

    private class Cliente(val p: Principal, val h: Hoja) : WebViewClient() {
        private var aviso = 0L
        override fun shouldInterceptRequest(v: WebView, q: WebResourceRequest): WebResourceResponse? {
            val a = q.url.host?.lowercase() ?: return null
            if (a == Sirve.CASA_CODIGO) return Sirve.codigo(q.url)
            if (a == Sirve.CASA) return VACIO
            if (q.isForMainFrame || q.url.scheme !in setOf("http", "https", "ws", "wss")) return null
            val b = h.base; if (b.isEmpty() || base(a) == b || exento(anfitrion(h.u))) return null
            if (op.optBoolean("anuncios", true) && en(a, "anuncios") || op.optBoolean("rastreo", true) && en(a, "rastreo")) { h.bl.incrementAndGet(); val ya = System.currentTimeMillis(); if (ya - aviso > 700) { aviso = ya; avisa(h, "bl" to h.bl.getAndSet(0)) }; return VACIO }
            return null
        }
        override fun shouldOverrideUrlLoading(v: WebView, q: WebResourceRequest): Boolean {
            val u = q.url.toString(); if (!q.isForMainFrame) return false
            when (q.url.scheme) {
                "http" -> { val n = sube(h, u); if (n != u) { v.loadUrl(n, CAB); return true }; return false }
                "https" -> { if (q.url.host == Sirve.CASA) { if (h.mala) when (q.url.path) { "/otra" -> carga(h, h.malU); "/sincifrar" -> { sinCifrar += anfitrion(h.subida); carga(h, h.subida) } }; return true }; return false }
                "about", "blob", "data" -> return false
                "pachi" -> { Pachi.evento("vuelta", jo("url" to u, "id" to h.id)); return true }
            }
            if (!q.hasGesture()) return true // nada se abre solo fuera del navegador
            try { val i = Intent.parseUri(u, Intent.URI_INTENT_SCHEME).apply { addCategory(Intent.CATEGORY_BROWSABLE); component = null; selector = null; removeFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION); addFlags(Intent.FLAG_ACTIVITY_NEW_TASK) }
                val r = i.getStringExtra("browser_fallback_url"); try { p.startActivity(i) } catch (e: Exception) { if (r != null && r.startsWith("https://")) carga(h, r) else p.js("aviso('No hay una app para ese enlace')") } } catch (e: Exception) {}
            return true
        }
        override fun onPageStarted(v: WebView, u: String, f: Bitmap?) { if (h.mala && !u.startsWith("about:") && !u.startsWith("https://${Sirve.CASA}")) h.mala = false; if (!h.mala) { h.u = u; h.base = base(anfitrion(u)); h.bl.set(0) }; estado(h, "p" to 10); if (h.guion == null && op.optBoolean("anuncios", true)) v.evaluateJavascript(guion(), null) }
        override fun doUpdateVisitedHistory(v: WebView, u: String, r: Boolean) { if (!h.mala && !u.startsWith("about:")) { h.u = u; estado(h) } }
        override fun onPageFinished(v: WebView, u: String) { val b = h.bl.getAndSet(0); estado(h, "p" to 100, "fin" to !h.mala, "bl" to if (b > 0) b else null); if (!h.priv) CookieManager.getInstance().flush() }
        override fun onReceivedError(v: WebView, q: WebResourceRequest, e: WebResourceError) { if (q.isForMainFrame) mala(q.url.toString(), when (e.errorCode) { ERROR_HOST_LOOKUP -> if (Metodos.hayRed()) "No existe ese sitio, o está mal escrito" else "Sin conexión a internet"; ERROR_TIMEOUT -> "El sitio tardó demasiado en contestar"; ERROR_CONNECT -> "El sitio no contesta"; ERROR_FAILED_SSL_HANDSHAKE -> "La conexión no es segura"; else -> "No se pudo abrir la página" }) }
        override fun onReceivedSslError(v: WebView, s: SslErrorHandler, e: android.net.http.SslError) { s.cancel(); if (e.url == h.u || e.url == v.url || anfitrion(e.url) == anfitrion(h.u)) mala(e.url, "El certificado del sitio no es válido. Alguien podría estar leyendo la conexión.") }
        private fun mala(u: String, t: String) {
            h.mala = true; h.malU = u; val o = Datos.obj("colores"); fun k(a: String, b: String) = o.optString(a, b).takeIf { Regex("#[0-9a-fA-F]{6}").matches(it) } ?: b
            val http = h.subida.isNotEmpty() && anfitrion(h.subida) == anfitrion(u)
            fun e(x: String) = android.text.TextUtils.htmlEncode(x)
            v().loadDataWithBaseURL("https://${Sirve.CASA}/mala", "<html lang=es><meta name=viewport content='width=device-width'><meta name='color-scheme' content=dark><style>body{background:${k("bg", "#040a06")};color:${k("ink", "#e4f7ea")};font:17px/1.6 monospace;padding:18vh 26px;text-align:center}p{color:${k("dim", "#86c49c")};font-size:14px;overflow-wrap:anywhere}a{display:block;max-width:320px;margin:14px auto;padding:14px;border-radius:12px;text-decoration:none;font-weight:700;background:${k("ac", "#3dff7a")};color:${k("on", "#03140a")}}a+a{background:none;color:${k("ink", "#e4f7ea")};border:1px solid ${k("line", "#2b6a42")}}</style><h3>${e(t)}</h3><p>${e(anfitrion(u))}</p><a href='https://${Sirve.CASA}/otra'>Intentar otra vez</a>${if (http) "<a href='https://${Sirve.CASA}/sincifrar'>Abrir sin cifrar</a>" else ""}", "text/html", "utf-8", null)
            avisa(h, "u" to u, "p" to 100)
        }
        private fun v() = h.w
        override fun onRenderProcessGone(v: WebView, d: RenderProcessGoneDetail): Boolean { (v.parent as? ViewGroup)?.removeView(v); v.destroy(); if (hojas[h.id] === h) { hojas.remove(h.id); val n = crea(p, h.id, h.priv); n.u = h.u; if (cual == h.id) { mete(n); carga(n, h.u) } }; return true }
    }
    private var pantallaV: View? = null; private var pantallaC: WebChromeClient.CustomViewCallback? = null
    /** Sale del video a pantalla completa. Devuelve si había uno. */
    fun sale(): Boolean { if (pantallaV == null) return false; Pachi.pantalla?.arriba?.removeView(pantallaV); pantallaV = null; pantallaC?.onCustomViewHidden(); pantallaC = null; Pachi.pantalla?.llenaNav(false); caja?.visibility = View.VISIBLE; return true }
    private class Cromo(val p: Principal, val h: Hoja) : WebChromeClient() {
        override fun onProgressChanged(v: WebView, n: Int) { if (n in 11..99) avisa(h, "p" to n) }
        override fun onReceivedTitle(v: WebView, t: String?) { if (!h.mala && !t.isNullOrBlank()) avisa(h, "n" to t) }
        override fun onShowCustomView(v: View, k: CustomViewCallback) { if (pantallaV != null) return k.onCustomViewHidden(); pantallaV = v; pantallaC = k; v.setBackgroundColor(Color.BLACK); caja?.visibility = View.INVISIBLE; p.llenaNav(true); p.arriba.addView(v, FrameLayout.LayoutParams(-1, -1)) }
        override fun onHideCustomView() { sale() }
        override fun onCreateWindow(v: WebView, d: Boolean, g: Boolean, m: Message): Boolean { if (!g) return false
            // una vista de paso recoge la dirección y la pestaña de verdad la abre la interfaz
            val t = WebView(p); t.webViewClient = object : WebViewClient() { private var ya = false; private fun va(u: String): Boolean { if (!ya && u != "about:blank") { ya = true; avisa(h, "nueva" to u, "de" to h.id); Pachi.ui.post { t.destroy() } }; return true }
                override fun shouldOverrideUrlLoading(w: WebView, q: WebResourceRequest) = va(q.url.toString()); override fun onPageStarted(w: WebView, u: String, f: Bitmap?) { if (u != "about:blank") { w.stopLoading(); va(u) } } }
            (m.obj as WebView.WebViewTransport).webView = t; m.sendToTarget(); return true }
        override fun onShowFileChooser(v: WebView, f: ValueCallback<Array<Uri>>, q: FileChooserParams): Boolean { val i = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"); val t = q.acceptTypes.flatMap { it.split(',') }.map { it.trim() }.mapNotNull { if (it.startsWith(".")) Sirve.tipo("a$it") else it.ifEmpty { null } }; if (t.isNotEmpty()) i.putExtra(Intent.EXTRA_MIME_TYPES, t.toTypedArray()); if (q.mode == FileChooserParams.MODE_OPEN_MULTIPLE) i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true); p.pideActividad(i) { _, d -> f.onReceiveValue(d?.clipData?.let { k -> Array(k.itemCount) { n -> k.getItemAt(n).uri } } ?: d?.data?.let { arrayOf(it) }) }; return true }
        override fun onGeolocationPermissionsShowPrompt(o: String, k: GeolocationPermissions.Callback) = k.invoke(o, false, false)
        override fun onPermissionRequest(q: PermissionRequest) { val l = q.resources.filter { it == PermissionRequest.RESOURCE_VIDEO_CAPTURE || it == PermissionRequest.RESOURCE_AUDIO_CAPTURE }; if (PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID in q.resources && l.isEmpty()) return q.grant(arrayOf(PermissionRequest.RESOURCE_PROTECTED_MEDIA_ID)); if (l.isEmpty()) return q.deny()
            val cam = PermissionRequest.RESOURCE_VIDEO_CAPTURE in l; val mic = PermissionRequest.RESOURCE_AUDIO_CAPTURE in l
            AlertDialog.Builder(p).setTitle(q.origin.host).setMessage("Quiere usar ${if (cam && mic) "la cámara y el micrófono" else if (cam) "la cámara" else "el micrófono"}.").setPositiveButton("Permitir") { _, _ -> p.permisos(l.map { if (it == PermissionRequest.RESOURCE_VIDEO_CAPTURE) android.Manifest.permission.CAMERA else android.Manifest.permission.RECORD_AUDIO }) { ok -> if (ok) q.grant(l.toTypedArray()) else q.deny() } }.setNegativeButton("No") { _, _ -> q.deny() }.setOnCancelListener { q.deny() }.show() }
    }

    // ---- órdenes de la interfaz
    fun haz(p: Principal, a: JSONObject, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) {
        val id = a.optString("id"); val h = hojas[id]; val w = h?.w
        when (a.getString("o")) {
            "ajusta" -> { op = a; sin = a.optJSONArray("sin")?.txts()?.toSet().orEmpty(); hojas.values.forEach(::aplica); Pachi.fondo.execute { if (a.optBoolean("anuncios", true)) { lista("anuncios"); css }; if (a.optBoolean("rastreo", true)) lista("rastreo") } }
            "abre" -> { h?.let(::quita); val n = crea(p, id, a.optBoolean("priv")); cual = id; mete(n); carga(n, a.getString("url")) }
            "ver" -> { if (h == null) return bien(0); hojas.values.forEach { if (it !== h) it.w.onPause() }; cual = id; mete(h); estado(h) }
            "cierra" -> h?.let(::quita)
            "ir" -> if (h != null) carga(h, a.getString("url"))
            "atras" -> w?.goBack(); "adel" -> w?.goForward()
            "recarga" -> if (h != null) { if (h.mala) carga(h, h.malU) else w!!.reload() }
            "para" -> w?.stopLoading()
            "busca" -> if (a.has("t")) { if (a.getString("t").isEmpty()) w?.clearMatches() else w?.findAllAsync(a.getString("t")) } else w?.findNext(a.optInt("d", 1) > 0)
            "escritorio" -> if (h != null) { h.escr = a.optBoolean("v"); w!!.settings.userAgentString = if (h.escr) UA_PC else UA; w.reload() }
            "js" -> { if (w == null) return bien(null); return w.evaluateJavascript(a.getString("js")) { bien(deJs(it)) } }
            "pdf" -> if (w != null) imprime(p, (w.title ?: "Página").take(80), w)
            "descarga" -> { val u = a.getString("url"); if (h != null) baja(h, u, w!!.settings.userAgentString, null, null) else baja(null, u, UA, null, null) }
            "limpia" -> { CookieManager.getInstance().removeAllCookies(null); CookieManager.getInstance().flush(); WebStorage.getInstance().deleteAllData(); hojas.values.forEach { it.w.clearCache(true); it.w.clearHistory() } }
            "fin" -> fin()
        }
        bien(1)
    }
    private fun quita(h: Hoja) { hojas.remove(h.id); if (cual == h.id) sale(); (h.w.parent as? ViewGroup)?.removeView(h.w); h.w.stopLoading(); h.w.destroy(); if (h.priv && hojas.values.none { it.priv }) Pachi.ui.post { finPrivada() } }
    private fun finPrivada() { if (WebViewFeature.isFeatureSupported(WebViewFeature.MULTI_PROFILE)) try { ProfileStore.getInstance().run { if ("privada" in allProfileNames) { getProfile("privada")?.let { it.cookieManager.removeAllCookies(null); it.webStorage.deleteAllData() } } } } catch (e: Exception) {} }

    /** Para lo que no viene de una página abierta. */
    fun baja(u: String) = baja(null, u, UA, null, null)
    private fun baja(h: Hoja?, u: String, ua: String?, cd: String?, mi: String?) { when {
        u.startsWith("blob:") && h != null -> h.w.evaluateJavascript("(()=>{window.__pb=null;fetch(${JSONObject.quote(u)}).then(r=>r.blob()).then(b=>{const f=new FileReader;f.onload=()=>window.__pb=f.result;f.readAsDataURL(b)}).catch(()=>window.__pb='no')})()") { var n = 0; lateinit var mira: Runnable; mira = Runnable { h.w.evaluateJavascript("(()=>{const x=window.__pb;if(x)window.__pb=null;return x})()") { r -> val t = deJs(r) as? String; if (t == null && n++ < 120) Pachi.ui.postDelayed(mira, 250) else if (t != null && t.startsWith("data:")) baja(h, t, ua, cd, mi) else Pachi.pantalla?.js("aviso('No se pudo descargar')") } }; mira.run() }
        u.startsWith("data:") -> Pachi.fondo.execute { try { val t = u.substring(5, u.indexOf(',')); val d = u.substring(u.indexOf(',') + 1); val b = if (t.endsWith(";base64")) android.util.Base64.decode(d, 0) else Uri.decode(d).toByteArray(); val m = t.substringBefore(';').ifEmpty { mi ?: "application/octet-stream" }; val n = URLUtil.guessFileName("https://x/descarga", cd, m); Archiva.aDescargas(n, m) { it.write(b) }; Pachi.evento("nav", jo("id" to h?.id, "baja" to n)) } catch (e: Exception) { Pachi.pantalla?.js("aviso('No se pudo descargar')") } }
        u.startsWith("http") -> try { val n = URLUtil.guessFileName(u, cd, mi?.takeIf { it != "application/octet-stream" }); val q = DownloadManager.Request(Uri.parse(u)).setTitle(n).setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED).setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, n); if (mi != null) q.setMimeType(mi); ua?.let { q.addRequestHeader("User-Agent", it) }; if (h?.priv != true) CookieManager.getInstance().getCookie(u)?.let { q.addRequestHeader("Cookie", it) }; h?.u?.takeIf { it.startsWith("http") }?.let { q.addRequestHeader("Referer", it) }; c.getSystemService(DownloadManager::class.java).enqueue(q); Pachi.evento("nav", jo("id" to h?.id, "baja" to n)) } catch (e: Exception) { Pachi.pantalla?.js("aviso('No se pudo descargar')") }
    } }
    fun imprime(p: Principal, n: String, w: WebView) { p.getSystemService(PrintManager::class.java).print(n, w.createPrintDocumentAdapter(n), android.print.PrintAttributes.Builder().setMediaSize(android.print.PrintAttributes.MediaSize.NA_LETTER).build()) }
    fun sigue() { hojas[cual]?.w?.let { if (caja?.parent != null) it.onResume() } }
    fun para() { hojas.values.forEach { it.w.onPause() } }
    fun fin() { sale(); hojas.values.toList().forEach(::quita); cual = ""; caja = null; if (op.optBoolean("galletas")) { CookieManager.getInstance().removeAllCookies(null); CookieManager.getInstance().flush() } }
}
