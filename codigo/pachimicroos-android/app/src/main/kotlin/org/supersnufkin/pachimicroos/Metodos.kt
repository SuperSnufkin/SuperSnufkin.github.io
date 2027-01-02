package org.supersnufkin.pachimicroos

import android.Manifest
import android.app.AppOpsManager
import android.app.NotificationManager
import android.app.usage.NetworkStatsManager
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Intent
import android.media.MediaPlayer
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Build
import android.os.PowerManager
import android.provider.MediaStore
import android.provider.Settings
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyPermanentlyInvalidatedException
import android.security.keystore.KeyProperties
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Base64
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.KeyStore
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Cada cosa que la interfaz pide, y quién la hace. */
object Metodos {
    private val c get() = Pachi.app
    /** Lo que toca la pantalla o el reproductor: va en orden y en el hilo de la interfaz. */
    val EN_UI = setOf("hueco", "nav", "suena", "suena_pausa", "suena_dormir", "video", "cam", "brillo", "imprime", "graba", "oye", "prueba_son", "di", "calla", "pega", "pon_widget", "huella_guarda", "huella_abre")
    private fun b64(t: String): ByteArray = Base64.decode(t, 0)
    private fun a64(b: ByteArray): String = Base64.encodeToString(b, Base64.NO_WRAP)

    fun haz(p: Principal, que: String, a: JSONObject, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) {
        if (que.startsWith("puente_") || que.startsWith("mando")) return Puente.haz(p, que, a, bien, mal)
        when (que) {
            // ---- pantalla
            "hueco" -> { p.hueco(a.getString("que"), a.optString("caja")); bien(1) }
            "brillo" -> { p.brillo(a.getDouble("v").toFloat()); bien(1) }
            "nav" -> Navega.haz(p, a, bien, mal)
            "cam" -> Camara.haz(p, a, bien, mal)
            "video" -> Video.haz(p, a, bien)
            "juego" -> Juego.haz(p, a, bien); "juegos" -> bien(Juego.lista())
            // ---- sonido
            "suena" -> Musica.haz(a, bien)
            "suena_pausa" -> { Musica.pausa(); bien(1) }
            "suena_dormir" -> { Musica.duerme(a.getLong("ms")); bien(1) }
            "canciones" -> bien(Musica.canciones()); "letra" -> bien(Musica.letra(a.getLong("id"))); "comparte_cancion" -> { Musica.comparte(p, a.getLong("id")); bien(1) }
            "graba" -> if (a.optString("o") == "empieza") p.permisos(listOf(Manifest.permission.RECORD_AUDIO)) { ok -> try { if (ok) Graba.haz(a, bien) else mal(Aviso("Necesito permiso para el micrófono")) } catch (e: Throwable) { mal(e) } } else Graba.haz(a, bien)
            "grabaciones" -> { if (!Musica.puede()) p.permisos(Musica.PERMISOS) { Pachi.fondo.execute { bien(Graba.lista()) } } else bien(Graba.lista()) }
            "oye" -> { Graba.oye(a); bien(1) }
            "ensayo_widgets" -> if (BuildConfig.ENSAYO) { Widgets.retrata(p, java.io.File(c.getExternalFilesDir(null), "widgets")); bien(1) } else error("no")
            "transcribe" -> bien(Dicta.transcribe(Graba.de(a.getString("n"))))
            "graba_nombre" -> { Graba.nombre(a); bien(1) }; "graba_recorta" -> { Graba.recorta(a); bien(1) }; "graba_borra" -> { Graba.borra(a); bien(1) }
            "comparte_grab" -> { Fotos.envia(p, listOf(Fotos.de(Graba.de(a.getString("n")))), "audio/*", a.getString("n")); bien(1) }
            "exporta_audio" -> bien(Graba.exporta(a))
            "dicta" -> Dicta.haz(p, a, bien, mal)
            "di" -> di(a, bien, mal); "calla" -> { tts?.stop(); prueba?.release(); prueba = null; bien(1) }
            "prueba_son" -> { prueba?.release(); prueba = MediaPlayer.create(c, Reloj.crudo(a.getString("son")))?.apply { start() }; bien(1) }
            // ---- fotos
            "fotos" -> bien(Fotos.lista()); "fotos_lugares" -> bien(Fotos.lugares()); "foto_datos" -> bien(Fotos.datos(a))
            "foto_fav" -> Fotos.favorita(p, a, bien); "foto_borra" -> Fotos.borra(p, a, bien); "foto_mueve" -> Fotos.mueve(p, a, bien)
            "foto_fondo" -> { Fotos.deFondo(p, a); bien(1) }; "foto_abre" -> { Fotos.abre(p, a); bien(1) }; "comparte_fotos" -> { Fotos.comparte(p, a); bien(1) }
            "guarda_imagen" -> bien(Fotos.guardaImagen(b64(a.getString("b64")), a.getString("n")))
            "elige_foto" -> eligeFoto(p, a.optBoolean("varias") || a.optInt("varias") != 0, bien)
            "toma_foto" -> p.permisos(listOf(Manifest.permission.CAMERA)) { ok -> if (!ok) mal(Aviso("La cámara necesita permiso")) else { val f = Datos.nuevoTmp("foto.jpg"); p.pideActividad(Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, Fotos.de(f)).addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)) { r, _ -> bien(if (r == android.app.Activity.RESULT_OK && f.length() > 0) src(f) else null) } } }
            "abre_app" -> { val cut = a.getString("app") == "cut"; val i = Intent().setClassName(c, if (cut) "com.supersnufkin.pachicut.MainActivity" else "com.supersnufkin.pachiraw.MainActivity"); a.txt("id")?.let { i.action = Intent.ACTION_VIEW; i.setDataAndType(Fotos.uri(it.toLong()), c.contentResolver.getType(Fotos.uri(it.toLong()))) }; p.lanza(i); bien(1) }
            // ---- archivos
            "archivos" -> bien(Archiva.lista(a)); "archivo" -> bien(Archiva.haz(p, a)); "espacio" -> bien(Archiva.espacio()); "libros" -> bien(Archiva.libros())
            "term" -> bien(Term.haz(a))
            "guarda_bin" -> { Datos.escribe(Datos.doc(a.getString("r")), b64(a.getString("b64"))); bien(1) }
            "guarda_doc" -> { val n = limpio(a.getString("n")); val d = "Documents/PachiMicroOS/" + limpio(a.getString("dir")); val u = Fotos.escribeEn(MediaStore.Files.getContentUri("external"), n, Sirve.tipo(n), d) { it.write(b64(a.getString("b64"))) }; val r = Archiva.nombreDe(u).first; Puente.cambio(); bien(jo("r" to "$d/$r", "n" to r)) }
            "guarda_tmp" -> { for (x in a.getJSONArray("tmp").objs()) { val f = Datos.tmpDe(x.getString("tmp")); Archiva.aDescargas(limpio(x.getString("n")), x.txt("tipo") ?: Sirve.tipo(x.getString("n"))) { o -> f.inputStream().use { it.copyTo(o, 1 shl 17) } } }; bien(1) }
            "trae_tmp" -> bien(p.traeUri(Uri.parse(a.getString("uri")))?.getString("tmp") ?: falla("No se pudo abrir"))
            "elige_archivo" -> elige(p, a.optJSONArray("tipos")?.txts()) { u -> if (u == null) bien(null) else bien(jo("uri" to u.toString(), "n" to Archiva.nombreDe(u).first)) }
            "elige_texto" -> elige(p, null) { u -> try { if (u == null) bien(null) else { val (n, b) = Archiva.nombreDe(u); if (b > 8_000_000) falla("Es muy grande para abrirlo como texto"); bien(jo("n" to n, "t" to Archiva.deBytes(c.contentResolver.openInputStream(u)!!.use { it.readBytes() }))) } } catch (e: Throwable) { mal(e) } }
            "comparte" -> { val f = Datos.nuevoTmp(a.getString("n")).let { java.io.File(java.io.File(Datos.tmp, "c" + System.nanoTime().toString(36)).apply { mkdirs() }, limpio(a.getString("n"))) }; f.writeBytes(b64(a.getString("b64"))); Fotos.envia(p, listOf(Fotos.de(f)), a.txt("tipo") ?: Sirve.tipo(f.name), f.name); bien(1) }
            "comparte_texto" -> { p.lanza(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, a.getString("t")), null)); bien(1) }
            "comparte_archivo" -> { val l = (a.optJSONArray("rs")?.txts() ?: listOf(a.getString("r"))).map(::ruta).filter { it.isFile }; if (l.isEmpty()) falla("Las carpetas se comparten en .zip"); Fotos.envia(p, l.map { Fotos.de(it) }, if (l.size == 1) Sirve.tipo(l[0].name) else "*/*", l[0].name); bien(1) }
            "abre_bajada" -> { val n = a.getString("n"); val u = c.contentResolver.query(MediaStore.Downloads.EXTERNAL_CONTENT_URI, arrayOf("_id"), "_display_name=?", arrayOf(n), "date_added desc")?.use { if (it.moveToFirst()) android.content.ContentUris.withAppendedId(MediaStore.Downloads.EXTERNAL_CONTENT_URI, it.getLong(0)) else null } ?: falla("Ya no está en Descargas"); p.lanza(Intent.createChooser(Intent(Intent.ACTION_VIEW).setDataAndType(u, Sirve.tipo(n)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), null)); bien(1) }
            "codigo_ve" -> bien("https://${Sirve.CASA_CODIGO}/" + Uri.encode(a.getString("r"), "/"))
            "recurso" -> bien(c.assets.open(a.getString("r").also { require(!it.contains("..")) }).bufferedReader().readText())
            "imprime" -> { val w = WebView(p); w.webViewClient = object : WebViewClient() { override fun onPageFinished(v: WebView, u: String) { try { Navega.imprime(p, a.getString("n"), w); bien(1) } catch (e: Exception) { mal(e) }; imprimiendo = w } }; w.loadDataWithBaseURL(null, a.getString("html"), "text/html", "utf-8", null) }
            "pega" -> bien(p.getSystemService(android.content.ClipboardManager::class.java).primaryClip?.getItemAt(0)?.coerceToText(c)?.toString())
            // ---- red
            "red" -> bien(red(a)); "red_b64" -> bien(redB64(a)); "sube" -> bien(sube(a)); "pesa_web" -> bien(pesa(a.getString("url")))
            "descarga" -> { enUi { Navega.baja(a.getString("url")) }; bien(1) }
            "consumo" -> bien(consumo()); "masto_visto" -> bien(1)
            // ---- sistema
            "permisos" -> bien(permisos()); "permite" -> permite(p, a.getString("k"), bien)
            "pon_widget" -> { val m = AppWidgetManager.getInstance(p); val k = Widgets.CLASES[a.getString("k")] ?: falla("No existe ese widget"); bien(m.isRequestPinAppWidgetSupported && m.requestPinAppWidget(ComponentName(c, k), null, null)) }
            "huella_hay" -> bien(BiometricManager.from(c).canAuthenticate(FUERTE) == BiometricManager.BIOMETRIC_SUCCESS)
            "huella_guarda" -> huella(p, a, true, bien, mal); "huella_abre" -> huella(p, a, false, bien, mal)
            else -> mal(Aviso("No sé hacer «$que»"))
        }
    }
    private var imprimiendo: WebView? = null // Android la necesita viva mientras prepara las hojas
    private fun limpio(n: String) = n.replace(Regex("[/\\\\:*?\"<>|\\u0000-\\u001f]"), " ").trim().trimStart('.').take(120).ifEmpty { "archivo" }
    private fun ruta(r: String) = if (r.substringBefore('/') in Datos.CARPETAS) Datos.doc(r).let { if (it.exists()) it else Archiva.de(r) } else Archiva.de(r)
    private fun src(f: java.io.File) = jo("src" to "/tmp/" + Uri.encode(f.name), "n" to f.name.substringAfter('-'))

    // ---- elegir
    private fun elige(p: Principal, t: List<String>?, f: (Uri?) -> Unit) { val i = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(if (t?.size == 1) t[0] else "*/*"); if (t != null && t.size > 1) i.putExtra(Intent.EXTRA_MIME_TYPES, t.toTypedArray()); p.pideActividad(i) { _, d -> val u = d?.data; u?.let { try { c.contentResolver.takePersistableUriPermission(it, Intent.FLAG_GRANT_READ_URI_PERMISSION) } catch (e: Exception) {} }; Pachi.fondo.execute { f(u) } } }
    private fun eligeFoto(p: Principal, varias: Boolean, bien: (Any?) -> Unit) {
        val i = if (api33) Intent(MediaStore.ACTION_PICK_IMAGES).setType("image/*").apply { if (varias) putExtra(MediaStore.EXTRA_PICK_IMAGES_MAX, minOf(50, MediaStore.getPickImagesMaxLimit())) } else Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, varias)
        p.pideActividad(i) { _, d -> val l = d?.clipData?.let { k -> (0 until k.itemCount).map { k.getItemAt(it).uri } } ?: listOfNotNull(d?.data); Pachi.fondo.execute { bien(if (l.isEmpty()) null else ja(l.mapNotNull { u -> p.traeUri(u)?.let { jo("src" to "/tmp/" + Uri.encode(it.getString("tmp")), "n" to it.getString("n")) } })) } }
    }

    // ---- voz del teléfono
    private var tts: TextToSpeech? = null; private var prueba: MediaPlayer? = null; private val dice = ConcurrentHashMap<String, () -> Unit>()
    private fun di(a: JSONObject, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) {
        fun va(t: TextToSpeech) { val l = a.optString("l", "es").ifEmpty { "es" }; if (t.setLanguage(if (l == "es") Pachi.ES else Locale.forLanguageTag(l)) < 0 && t.setLanguage(Locale.forLanguageTag(l)) < 0) { mal(Aviso("Tu teléfono no tiene voz para ese idioma")); return }
            val m = TextToSpeech.getMaxSpeechInputLength() - 100; val x = ArrayList<String>(); var r = a.getString("t"); while (r.length > m) { val k = r.lastIndexOfAny(charArrayOf('.', '\n', ' '), m).let { if (it < m / 2) m else it + 1 }; x += r.take(k); r = r.drop(k) }; if (r.isNotBlank()) x += r
            t.stop(); dice.values.forEach { it() }; dice.clear(); val id = "d" + System.nanoTime(); val esp = a.optInt("espera") != 0; if (x.isEmpty()) return bien(1); if (esp) dice["$id-${x.size - 1}"] = { bien(1) }
            x.forEachIndexed { i, s -> t.speak(s, if (i == 0) TextToSpeech.QUEUE_FLUSH else TextToSpeech.QUEUE_ADD, null, "$id-$i") }; if (!esp) bien(1) }
        tts?.let { return va(it) }
        lateinit var t: TextToSpeech; t = TextToSpeech(c) { s -> enUi { if (s == TextToSpeech.SUCCESS) { tts = t; t.setOnUtteranceProgressListener(object : UtteranceProgressListener() { override fun onStart(i: String?) {}; override fun onDone(i: String?) { dice.remove(i)?.invoke() }; @Deprecated("") override fun onError(i: String?) { dice.remove(i)?.invoke() }; override fun onStop(i: String?, x: Boolean) { dice.remove(i)?.invoke() } }); try { va(t) } catch (e: Exception) { mal(e) } } else mal(Aviso("Tu teléfono no tiene voz instalada")) } }
    }

    // ---- internet
    fun hayRed(): Boolean = c.getSystemService(ConnectivityManager::class.java).let { it.getNetworkCapabilities(it.activeNetwork)?.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) == true }
    private const val UA = "Mozilla/5.0 (Android; Mobile) PachiMicroOS/4.0"
    private fun conecta(u: String, m: String = "GET", h: JSONObject? = null, body: ByteArray? = null): HttpURLConnection {
        var url = URL(u); var met = m; var cu = body
        for (i in 0..6) { if (url.protocol != "http" && url.protocol != "https") falla("Dirección no válida"); val x = url.openConnection() as HttpURLConnection
            x.connectTimeout = 15000; x.readTimeout = 25000; x.instanceFollowRedirects = false; x.requestMethod = met; x.setRequestProperty("User-Agent", UA); x.setRequestProperty("Accept-Language", "es-MX,es;q=0.9,en;q=0.6")
            h?.llaves()?.forEach { k -> if (i == 0 || !k.equals("authorization", true) || url.host == URL(u).host) x.setRequestProperty(k, h.getString(k)) } // la llave no viaja a otro sitio
            if (cu != null) { x.doOutput = true; x.setFixedLengthStreamingMode(cu.size); x.outputStream.use { it.write(cu) } }
            val q = x.responseCode; val l = x.getHeaderField("Location"); if (q in setOf(301, 302, 303, 307, 308) && l != null) { url = URL(url, l); if (q < 307 && met != "HEAD") { met = "GET"; cu = null }; x.disconnect(); continue }; return x }
        falla("Demasiadas vueltas")
    }
    private fun HttpURLConnection.lee(max: Int): ByteArray { val o = ByteArrayOutputStream(); (if (responseCode >= 400) errorStream else inputStream)?.use { i -> val b = ByteArray(1 shl 15); while (true) { val n = i.read(b); if (n < 0) break; o.write(b, 0, n); if (o.size() > max) falla("Es demasiado grande") } }; return o.toByteArray() }
    private fun red(a: JSONObject): JSONObject { val b = a.txt("body"); val x = conecta(a.getString("url"), a.txt("method") ?: "GET", a.optJSONObject("headers"), b?.toByteArray()); val cs = Regex("charset=[\"']?([\\w-]+)", RegexOption.IGNORE_CASE).find(x.contentType.orEmpty())?.groupValues?.get(1); val d = x.lee(25_000_000); return jo("cod" to x.responseCode, "txt" to Archiva.deBytes(d, cs), "url" to x.url.toString(), "link" to x.getHeaderField("Link")) }
    private fun redB64(a: JSONObject): JSONObject? = try { val x = conecta(a.getString("url")); if (x.responseCode >= 400) null else jo("tipo" to x.contentType?.substringBefore(';'), "b64" to a64(x.lee(a.optInt("max", 3_000_000)))) } catch (e: Exception) { null }
    private fun sube(a: JSONObject): JSONObject { val f = "pachi" + System.nanoTime(); val o = ByteArrayOutputStream(); fun t(s: String) = o.write(s.toByteArray())
        fun q(s: String) = s.replace("\"", "%22").replace(Regex("[\r\n]"), " ")
        a.optJSONObject("datos")?.let { d -> d.llaves().forEach { t("--$f\r\nContent-Disposition: form-data; name=\"${q(it)}\"\r\n\r\n${d.getString(it)}\r\n") } }
        t("--$f\r\nContent-Disposition: form-data; name=\"${q(a.getString("campo"))}\"; filename=\"${q(a.getString("n"))}\"\r\nContent-Type: ${q(a.optString("tipo", "application/octet-stream"))}\r\n\r\n"); o.write(b64(a.getString("b64"))); t("\r\n--$f--\r\n")
        val h = a.optJSONObject("headers") ?: JSONObject(); h.put("Content-Type", "multipart/form-data; boundary=$f"); val x = conecta(a.getString("url"), "POST", h, o.toByteArray()); return jo("cod" to x.responseCode, "txt" to String(x.lee(5_000_000))) }
    /** Cuánto pesa una página: su HTML y lo que pide para mostrarse. */
    private fun pesa(u0: String): JSONObject {
        val x = conecta(if ("://" in u0) u0 else "https://$u0", h = jo("Accept-Encoding" to "gzip")); if (x.responseCode >= 400) falla("El sitio respondió ${x.responseCode}"); val d = x.lee(20_000_000); val t = String(if (x.contentEncoding == "gzip") java.util.zip.GZIPInputStream(d.inputStream()).readBytes() else d); val b = x.url
        val l = LinkedHashSet<String>(); fun p(s: String, de: URL) { try { URL(de, s.trim().replace("&amp;", "&")).takeIf { it.protocol.startsWith("http") }?.let { l += it.toString().substringBefore('#') } } catch (e: Exception) {} }
        Regex("<(?:img|script|source|video|audio|iframe|embed)\\b[^>]*?\\bsrc\\s*=\\s*[\"']([^\"']+)", RegexOption.IGNORE_CASE).findAll(t).forEach { p(it.groupValues[1], b) }
        Regex("<link\\b[^>]*>", RegexOption.IGNORE_CASE).findAll(t).forEach { m -> if (Regex("rel\\s*=\\s*[\"']?[^\"'>]*(stylesheet|icon|preload)", RegexOption.IGNORE_CASE).containsMatchIn(m.value)) Regex("href\\s*=\\s*[\"']([^\"']+)", RegexOption.IGNORE_CASE).find(m.value)?.let { p(it.groupValues[1], b) } }
        val tot = java.util.concurrent.atomic.AtomicLong(d.size.toLong()); val n = java.util.concurrent.atomic.AtomicInteger(1); val ej = java.util.concurrent.Executors.newFixedThreadPool(6)
        fun baja(s: String): ByteArray? = try { conecta(s, h = jo("Accept-Encoding" to "gzip", "Referer" to b.toString())).let { k -> if (k.responseCode >= 400) null else k.lee(20_000_000).also { tot.addAndGet(it.size.toLong()); n.incrementAndGet() }.let { z -> if (k.contentType.orEmpty().contains("css") && z.size < 2_000_000) (if (k.contentEncoding == "gzip") java.util.zip.GZIPInputStream(z.inputStream()).readBytes() else z) else null } } } catch (e: Exception) { null }
        val css = l.take(120).map { s -> ej.submit<Pair<String, ByteArray?>> { s to baja(s) } }.map { it.get() }; val m = LinkedHashSet<String>(); for ((s, z) in css) if (z != null) Regex("url\\(\\s*[\"']?([^\"')]+)").findAll(String(z)).forEach { g -> if (!g.groupValues[1].startsWith("data:")) try { m += URL(URL(s), g.groupValues[1]).toString().substringBefore('#') } catch (e: Exception) {} }
        // de las letras solo se baja un formato; se cuentan las woff2 o lo que haya
        m.filter { it !in l && (!Regex("\\.(woff|ttf|eot|otf|svg)(\\?|$)").containsMatchIn(it)) }.take(40).map { s -> ej.submit { baja(s) } }.forEach { it.get() }; ej.shutdown()
        return jo("b" to tot.get(), "n" to n.get())
    }
    private fun consumo(): JSONObject { if (!uso()) return jo("ok" to false, "b" to 0); val m = c.getSystemService(NetworkStatsManager::class.java); val h = System.currentTimeMillis(); val b = listOf(0, 1).sumOf { t -> try { @Suppress("DEPRECATION") m.querySummaryForDevice(t, null, h - 30 * 86400_000L, h).let { it.rxBytes + it.txBytes } } catch (e: Exception) { 0L } }; return jo("ok" to true, "b" to b) }
    private fun uso() = c.getSystemService(AppOpsManager::class.java).let { @Suppress("DEPRECATION") it.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, android.os.Process.myUid(), c.packageName) == AppOpsManager.MODE_ALLOWED }

    // ---- permisos
    private val AVISOS = if (api33) Manifest.permission.POST_NOTIFICATIONS else null
    private fun avisos() = c.getSystemService(NotificationManager::class.java).areNotificationsEnabled()
    private fun tiene(s: String) = c.checkSelfPermission(s) == 0
    private fun bateria() = c.getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(c.packageName)
    private fun entera() = Build.VERSION.SDK_INT < 34 || c.getSystemService(NotificationManager::class.java).canUseFullScreenIntent()
    fun xiaomi() = Regex("xiaomi|redmi|poco", RegexOption.IGNORE_CASE).containsMatchIn(Build.MANUFACTURER + Build.BRAND)
    private fun permisos(): JSONArray = ja(buildList {
        fun p(k: String, i: String, n: String, d: String, ok: Boolean) = add(jo("k" to k, "i" to i, "n" to n, "d" to d, "ok" to ok))
        p("archivos", "archivos", "Archivos", "Para Archivos, tus libros, juegos y copias", Archiva.puede()); p("fotos", "galeria", "Fotos y videos", "Para la Galería y las copias", Fotos.puede()); p("musica", "musica", "Música", "Para tu biblioteca y tus grabaciones", Musica.puede())
        p("camara", "camara", "Cámara", "Para fotos, escanear y códigos", tiene(Manifest.permission.CAMERA)); p("mic", "grabadora", "Micrófono", "Para grabar y dictar", tiene(Manifest.permission.RECORD_AUDIO)); p("avisos", "campana", "Avisos", "Para alarmas, notas y temporizador", avisos())
        if (Build.VERSION.SDK_INT >= 34) p("entera", "reloj", "Alarma en pantalla completa", "Para apagarla sin desbloquear", entera()); p("bateria", "rayo", "Trabajar con la pantalla apagada", "Para copias y avisos a tiempo", bateria())
        if (xiaomi()) { p("inicio", "play", "Inicio automático", "Xiaomi: para que las alarmas suenen siempre", Datos.prefs("permisos").getBoolean("inicio", false)); p("bloqueo", "tel", "Mostrar en pantalla de bloqueo", "Xiaomi: actívalo para ver la alarma", Datos.prefs("permisos").getBoolean("bloqueo", false)) }
        p("uso", "co2", "Uso de internet", "Para medir tu huella en Pachi CO2", uso())
    })
    private fun permite(p: Principal, k: String, bien: (Any?) -> Unit) {
        val paq = Uri.parse("package:" + c.packageName); fun ajuste(i: Intent, f: () -> Boolean) = p.pideActividad(i) { r, _ -> if (r == -2) p.pideActividad(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, paq)) { _, _ -> bien(f()) } else bien(f()) }
        /** Android deja de preguntar tras dos negativas: entonces se abre la ficha de la app. */
        fun pide(l: List<String>, f: () -> Boolean) { if (f()) return bien(true); val t = System.currentTimeMillis(); p.permisos(l) { if (f()) bien(true) else if (System.currentTimeMillis() - t < 350) ajuste(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, paq), f) else bien(false) } }
        when (k) {
            "fotos" -> pide(Fotos.PERMISOS) { Fotos.puede() }; "musica" -> pide(Musica.PERMISOS) { Musica.puede() }; "camara" -> pide(listOf(Manifest.permission.CAMERA)) { tiene(Manifest.permission.CAMERA) }; "mic" -> pide(listOf(Manifest.permission.RECORD_AUDIO)) { tiene(Manifest.permission.RECORD_AUDIO) }
            "archivos" -> if (Archiva.puede()) bien(true) else if (api30) ajuste(Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, paq)) { Archiva.puede() } else pide(listOf(Manifest.permission.WRITE_EXTERNAL_STORAGE)) { Archiva.puede() }
            "avisos" -> if (AVISOS != null) pide(listOf(AVISOS)) { avisos() } else ajuste(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, c.packageName)) { avisos() }
            "entera" -> ajuste(Intent("android.settings.MANAGE_APP_USE_FULL_SCREEN_INTENT", paq)) { entera() }
            "bateria" -> ajuste(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, paq)) { bateria() }
            "uso" -> ajuste(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)) { uso() }
            // Xiaomi no dice si quedaron activados: se da por hecho al volver de su pantalla.
            "inicio" -> ajuste(Intent().setClassName("com.miui.securitycenter", "com.miui.permcenter.autostart.AutoStartManagementActivity")) { Datos.prefs("permisos").edit().putBoolean("inicio", true).apply(); true }
            "bloqueo" -> ajuste(Intent("miui.intent.action.APP_PERM_EDITOR").setClassName("com.miui.securitycenter", "com.miui.permcenter.permissions.PermissionsEditorActivity").putExtra("extra_pkgname", c.packageName)) { Datos.prefs("permisos").edit().putBoolean("bloqueo", true).apply(); true }
            else -> bien(false)
        }
    }

    // ---- huella: la llave vive en el chip del teléfono y solo sirve con tu dedo
    private const val FUERTE = BiometricManager.Authenticators.BIOMETRIC_STRONG
    private fun llave(nueva: Boolean): SecretKey { val k = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }; if (!nueva) return k.getKey("boveda", null) as? SecretKey ?: falla("Entra con tu contraseña y activa la huella otra vez")
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply { init(KeyGenParameterSpec.Builder("boveda", KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).setUserAuthenticationRequired(true).setInvalidatedByBiometricEnrollment(true).build()) }.generateKey() }
    private fun huella(p: Principal, a: JSONObject, guarda: Boolean, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) {
        val d = a.getString("d"); val x = Cipher.getInstance("AES/GCM/NoPadding"); val b = if (guarda) ByteArray(0) else b64(d)
        try { if (guarda) x.init(Cipher.ENCRYPT_MODE, llave(true)) else x.init(Cipher.DECRYPT_MODE, llave(false), GCMParameterSpec(128, b, 0, 12)) } catch (e: KeyPermanentlyInvalidatedException) { return mal(Aviso("Cambiaron las huellas del teléfono. Entra con tu contraseña y actívala otra vez")) }
        BiometricPrompt(p, c.mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(r: BiometricPrompt.AuthenticationResult) { try { val k = r.cryptoObject!!.cipher!!; if (guarda) bien(a64(k.iv + k.doFinal(d.toByteArray()))) else bien(String(k.doFinal(b, 12, b.size - 12))) } catch (e: Exception) { mal(Aviso("No se pudo abrir con la huella")) } }
            override fun onAuthenticationError(q: Int, t: CharSequence) = mal(Aviso(if (q in setOf(BiometricPrompt.ERROR_USER_CANCELED, BiometricPrompt.ERROR_NEGATIVE_BUTTON, BiometricPrompt.ERROR_CANCELED)) "cancel" else t.toString()))
        }).authenticate(BiometricPrompt.PromptInfo.Builder().setTitle("Contraseñas").setSubtitle(if (guarda) "Pon tu huella para activarla" else "Pon tu huella para entrar").setNegativeButtonText("Usar contraseña").setAllowedAuthenticators(FUERTE).build(), BiometricPrompt.CryptoObject(x))
    }
}
