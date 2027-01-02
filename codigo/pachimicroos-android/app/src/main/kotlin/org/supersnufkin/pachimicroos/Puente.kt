package org.supersnufkin.pachimicroos

import android.app.Notification
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.net.Uri
import android.os.Build
import android.provider.MediaStore
import android.util.Base64
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.ForegroundInfo
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequest
import androidx.work.PeriodicWorkRequest
import androidx.work.WorkManager
import androidx.work.Worker
import androidx.work.WorkerParameters
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.Socket
import java.net.SocketTimeoutException
import java.net.URL
import java.security.MessageDigest
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.locks.ReentrantLock
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLSocket
import javax.net.ssl.X509TrustManager

/** La computadora: unirla, seguir los mismos textos en los dos lados, copias de seguridad, envíos y mando. Siempre cifrado y dentro de tu wifi. */
object Puente {
    private val c get() = Pachi.app
    private const val PUERTO = 5077; private const val SEGURO = 5078
    private val pr get() = Datos.prefs("puente")
    private fun p(k: String) = pr.getString(k, "")!!
    val unido get() = p("llave").isNotEmpty()
    @Volatile private var cerca = false; @Volatile private var va: JSONObject? = null; @Volatile private var lista = JSONArray(); @Volatile private var pendiente = false
    private fun avisa() { Pachi.evento("puente", null); Widgets.pinta() }

    // ---- canal: solo confía en el certificado que venía en el código QR
    private class Vigila(val espero: String) : X509TrustManager { @Volatile var visto = ""
        override fun checkClientTrusted(x: Array<X509Certificate>, t: String) = throw CertificateException()
        override fun checkServerTrusted(x: Array<X509Certificate>, t: String) { visto = Base64.encodeToString(MessageDigest.getInstance("SHA-256").digest(x[0].encoded), Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP); if (espero.isNotEmpty() && !MessageDigest.isEqual(espero.toByteArray(), visto.toByteArray())) throw CertificateException("No es tu computadora") }
        override fun getAcceptedIssuers() = arrayOf<X509Certificate>() }
    private fun fabrica(v: Vigila) = SSLContext.getInstance("TLS").apply { init(null, arrayOf(v), null) }.socketFactory
    private var fab: Pair<String, javax.net.ssl.SSLSocketFactory>? = null
    @Synchronized private fun fabrica(): javax.net.ssl.SSLSocketFactory { val h = p("huella"); if (h.isEmpty()) throw IOException("sin huella"); return (fab?.takeIf { it.first == h } ?: (h to fabrica(Vigila(h))).also { fab = it }).second }
    class Lejos : Exception("No veo tu computadora. Abre PachiMicroOS en ella, en el mismo wifi.")
    private class Dice(val cod: Int, m: String) : Exception(m)

    private fun abre(m: String, ruta: String, espera: Int = 40000): HttpsURLConnection = (URL("https", p("casa"), SEGURO, ruta).openConnection() as HttpsURLConnection).apply {
        sslSocketFactory = fabrica(); setHostnameVerifier { _, _ -> true }; requestMethod = m; setRequestProperty("Authorization", "Bearer " + p("llave")); setRequestProperty("X-Pachi", "1"); connectTimeout = 4000; readTimeout = espera; useCaches = false; instanceFollowRedirects = false }
    /** Una petición. Si la dirección cambió, busca la computadora en el wifi y prueba otra vez. */
    private fun <T> con(m: String, ruta: String, cuerpo: ((HttpsURLConnection) -> Unit)? = null, espera: Int = 40000, lee: (HttpsURLConnection) -> T): T {
        if (!unido) falla("Primero une tu computadora"); var v = 0
        while (true) try { val x = abre(m, ruta, espera); cuerpo?.invoke(x); val q = x.responseCode; if (!cerca) { cerca = true; avisa() }
            if (q == 401) { olvida(); falla("Tu computadora desunió este teléfono") }
            if (q >= 400) throw Dice(q, try { JSONObject(x.errorStream.use { it.readBytes().decodeToString() }).optString("error") } catch (e: Exception) { "La computadora respondió $q" }); return lee(x)
        } catch (e: IOException) { if (v++ > 0 || e is SocketTimeoutException && e.message?.contains("connect") != true && m == "GET" || !busca()) { if (cerca) { cerca = false; avisa() }; throw Lejos() } }
    }
    private fun txt(x: HttpsURLConnection) = x.inputStream.use { it.readBytes().decodeToString() }
    private fun json(m: String, ruta: String, b: JSONObject? = null, espera: Int = 40000): JSONObject = JSONObject(con(m, ruta, b?.let { { x: HttpsURLConnection -> x.doOutput = true; val d = it.toString().toByteArray(); x.setFixedLengthStreamingMode(d.size); x.outputStream.use { o -> o.write(d) } } }, espera, ::txt).ifEmpty { "{}" })
    private fun q(s: String) = Uri.encode(s)
    private var buscado = 0L
    /** Pregunta por el wifi dónde está. La respuesta solo dice dónde probar: el certificado decide. */
    @Synchronized private fun busca(): Boolean { val h = p("huella"); if (h.length < 16 || System.currentTimeMillis() - buscado < 4000) return false; buscado = System.currentTimeMillis(); val yo = h.take(16)
        try { DatagramSocket().use { s -> s.broadcast = true; s.soTimeout = 700; val m = "pachi?$yo".toByteArray(); repeat(2) { NetworkInterface.getNetworkInterfaces().asSequence().filter { it.isUp && !it.isLoopback }.flatMap { it.interfaceAddresses }.mapNotNull { it.broadcast }.forEach { b -> try { s.send(DatagramPacket(m, m.size, b, PUERTO)) } catch (e: IOException) {} }
            try { val r = DatagramPacket(ByteArray(64), 64); s.receive(r); if (String(r.data, 0, r.length) == "pachi!$yo") { pr.edit().putString("casa", r.address.hostAddress).commit(); return true } } catch (e: SocketTimeoutException) {} } } } catch (e: Exception) {}
        return false }
    private fun deCasa(h: String): Boolean { if (!Regex("\\d{1,3}(\\.\\d{1,3}){3}").matches(h)) return false; val (a, b) = h.split('.').map { it.toInt() }; return a == 10 || a == 192 && b == 168 || a == 172 && b in 16..31 || a == 169 && b == 254 || a == 100 && b in 64..127 }
    private fun wifi() = c.getSystemService(android.net.ConnectivityManager::class.java).let { m -> @Suppress("DEPRECATION") m.allNetworks.any { n -> m.getNetworkCapabilities(n)?.let { it.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI) || it.hasTransport(android.net.NetworkCapabilities.TRANSPORT_ETHERNET) } == true } }

    /** Un número al azar para que la computadora reconozca a este teléfono si se vuelve a unir. */
    private fun aparato() = p("aparato").ifEmpty { ByteArray(16).also { java.security.SecureRandom().nextBytes(it) }.joinToString("") { "%02x".format(it) }.also { pr.edit().putString("aparato", it).commit() } }
    private fun une(a: JSONObject): JSONObject {
        val casa = a.getString("casa"); if (!deCasa(casa)) return jo("ok" to false, "error" to "Esa dirección no es de tu red de casa")
        return try { val v = Vigila(a.optString("huella")); val x = URL("https", casa, SEGURO, "/p/unir").openConnection() as HttpsURLConnection; x.sslSocketFactory = fabrica(v); x.setHostnameVerifier { _, _ -> true }; x.requestMethod = "POST"; x.setRequestProperty("X-Pachi", "1"); x.connectTimeout = 6000; x.readTimeout = 15000
            val n = Build.MODEL.let { if (it.startsWith(Build.MANUFACTURER, true)) it else Build.MANUFACTURER.replaceFirstChar { k -> k.uppercase() } + " " + it }
            x.doOutput = true; x.outputStream.use { it.write(jo("clave" to a.getString("clave"), "nombre" to n, "aparato" to aparato()).toString().toByteArray()) }
            if (x.responseCode != 200) return jo("ok" to false, "error" to "Ese código ya cambió. Lee el que muestra ahora la computadora")
            val r = JSONObject(txt(x)); olvida(); pr.edit().putString("casa", casa).putString("huella", v.visto).putString("llave", r.getString("llave")).putString("compu", r.optString("equipo", "computadora")).commit(); cerca = true; cada(); visible(Pachi.pantalla?.visible == true); avisa(); jo("ok" to true, "compu" to p("compu"))
        } catch (e: Exception) { android.util.Log.w("pachi", "unir", e); jo("ok" to false, "error" to if (wifi()) "No encontré tu computadora en este wifi" else "Conéctate al wifi de tu casa") }
    }
    private fun olvida() { pr.edit().remove("casa").remove("huella").remove("llave").remove("compu").remove("sinc").commit(); for (n in listOf("puente_base", "puente_choques", "puente_copiado")) Datos.guarda(n, "{}"); lista = JSONArray(); cerca = false; WorkManager.getInstance(c).run { cancelUniqueWork("puente"); cancelUniqueWork("puente_ya") }; mandoCierra(); avisa() }

    // ---- lo que se sigue en los dos lados: cada cosa tiene una clave y un texto
    private const val TOPE = 30_000_000L
    private fun sha(b: ByteArray) = MessageDigest.getInstance("SHA-256").digest(b).take(12).joinToString("") { "%02x".format(it) }
    private val CODIGO = Regex("\\.(ora|png|jpe?g|webp|gif|zip|so|bin|sqlite|db|wasm|ttf|woff2?|mp3|ogg|wav|mp4)$", RegexOption.IGNORE_CASE)
    private fun favs(o: JSONObject) = o.optJSONArray("fav")?.objs() ?: emptyList()
    /** Con las llaves en orden, para que el mismo dato dé siempre la misma marca. */
    private fun fijo(v: Any?): String = when (v) { is JSONObject -> v.llaves().sorted().joinToString(",", "{", "}") { JSONObject.quote(it) + ":" + fijo(v.get(it)) }; is JSONArray -> (0 until v.length()).joinToString(",", "[", "]") { fijo(v.get(it)) }; is Double -> if (v == Math.rint(v) && Math.abs(v) < 1e15) v.toLong().toString() else v.toString(); is String -> JSONObject.quote(v); null -> "null"; else -> v.toString() }
    private fun locales(): Map<String, () -> String> { val o = LinkedHashMap<String, () -> String>()
        for (x in Datos.listaDoc("textos").objs()) { val n = x.getString("n"); if (n.endsWith(".html") && '/' !in n && x.getLong("b") < TOPE) o["texto/$n"] = { Datos.doc("textos/$n").readText() } }
        for (x in Datos.listaDoc("codigo").objs()) { val n = x.getString("n"); if (!CODIGO.containsMatchIn(n) && x.getLong("b") < 2_000_000) o["codigo/$n"] = { Datos.doc("codigo/$n").readText() } }
        for (x in Datos.lista("haikus").objs()) if (x.optLong("id") != 0L) { val s = fijo(x); o["haiku/${x.getLong("id")}"] = { s } }
        val k = Datos.obj("calendario"); for (d in k.llaves()) { val l = k.optJSONArray(d); if (l != null && l.length() > 0 && Regex("\\d{4}-\\d\\d-\\d\\d").matches(d)) { val s = fijo(l); o["dia/$d"] = { s } } }
        for (x in favs(Datos.obj("navegador"))) { val s = fijo(jo("n" to x.optString("n"), "u" to x.optString("u"))); o["fav/${x.optString("u")}"] = { s } }
        for (x in Datos.lista("rss").objs()) { val s = fijo(jo("n" to x.optString("n"), "u" to x.optString("u"))); o["rss/${x.optString("u")}"] = { s } }
        return o }
    private fun quita(l: JSONArray, f: (JSONObject) -> Boolean) = ja(l.objs().filterNot(f))
    private fun escribe(k: String, t: String?) { val a = k.substringBefore('/'); val b = k.substringAfter('/')
        when (a) {
            "texto", "codigo" -> { val f = Datos.doc((if (a == "texto") "textos/" else "codigo/") + b); if (a == "texto") require('/' !in b && b.endsWith(".html")); if (t == null) f.delete() else Datos.escribe(f, t.toByteArray()) }
            "haiku" -> Datos.cambiaLista("haikus") { l -> val i = b.toLong(); val r = quita(l) { it.optLong("id") == i }; if (t != null) r.put(JSONObject(t).put("id", i)); ja(r.objs().sortedByDescending { it.optLong("t", it.optLong("id")) }) }
            "dia" -> { require(Regex("\\d{4}-\\d\\d-\\d\\d").matches(b)); Datos.cambia("calendario") { o -> if (t == null) o.remove(b) else o.put(b, JSONArray(t)) } }
            "fav" -> Datos.cambia("navegador") { o -> val l = ArrayList(favs(o)); val i = l.indexOfFirst { it.optString("u") == b }; if (t == null) { if (i >= 0) l.removeAt(i) } else { val x = JSONObject(t); if (i >= 0) l[i].put("n", x.optString("n")) else l += x }; o.put("fav", ja(l)) }
            "rss" -> Datos.cambiaLista("rss") { l -> if (t == null) quita(l) { it.optString("u") == b } else { val x = l.objs().firstOrNull { it.optString("u") == b }; if (x != null) x.put("n", JSONObject(t).optString("n")) else l.put(JSONObject(t)); l } }
        } }
    private fun nombre(k: String): String { val b = k.substringAfter('/'); return when (k.substringBefore('/')) { "texto" -> b.removeSuffix(".html"); "haiku" -> Datos.lista("haikus").objs().firstOrNull { "${it.optLong("id")}" == b }?.optJSONArray("lineas")?.optString(0) ?: "Haikú"; "dia" -> "Notas del " + b.split('-').let { "${it[2].toInt()}/${it[1].toInt()}" }; else -> b } }
    private fun trae(k: String): Pair<String, String> = json("GET", "/p/doc?clave=${q(k)}").let { it.getString("t") to it.getString("h") }
    private fun manda(k: String, t: String, base: String): String { val d = t.toByteArray(); return JSONObject(con("PUT", "/p/doc?clave=${q(k)}&base=$base&t=${System.currentTimeMillis()}", { x -> x.doOutput = true; x.setFixedLengthStreamingMode(d.size); x.outputStream.use { it.write(d) } }, lee = ::txt)).getString("h") }

    private val cerrojo = ReentrantLock()
    /** Pone al día los dos lados. Lo que cambió en ambos se guarda en los dos y te pregunta. */
    fun sinc() { if (!unido) return; cerrojo.lock(); try {
        val idx = json("GET", "/p/indice").getJSONObject("docs"); val loc = locales(); val base = Datos.obj("puente_base"); val cho = Datos.obj("puente_choques"); var cambios = 0; var errores = 0
        val h = HashMap<String, String>(); loc.forEach { (k, f) -> h[k] = sha(f().toByteArray()) }
        fun pon(k: String, m: String?, s: String?) { if (m == null) base.remove(k) else base.put(k, jo("m" to m, "s" to s)) }
        for (k in loc.keys + idx.llaves() + base.llaves()) { if (cho.has(k)) { if (h[k] != null && idx.optJSONObject(k) != null) continue; cho.remove(k) }
            val L = h[k]; val S = idx.optJSONObject(k)?.optString("h"); val b = base.optJSONObject(k); val bm = b?.optString("m"); val bs = b?.optString("s"); val lc = L != bm; val sc = S != bs; if (!lc && !sc) continue
            try {
                fun trae() { val (t, s) = trae(k); escribe(k, t); val n = if (k.startsWith("texto/") || k.startsWith("codigo/")) sha(t.toByteArray()) else locales()[k]?.let { sha(it().toByteArray()) } ?: sha(t.toByteArray()); pon(k, n, s); cambios++ }
                fun manda() { pon(k, L, manda(k, loc[k]!!(), S.orEmpty())) }
                when {
                    L == null && S == null -> base.remove(k)
                    L == null -> if (b != null && !sc) { con("DELETE", "/p/doc?clave=${q(k)}&base=$S") {}; base.remove(k) } else trae()
                    S == null -> if (b != null && !lc) { escribe(k, null); base.remove(k); cambios++ } else manda()
                    !sc -> manda(); !lc -> trae()
                    else -> { val (t, s) = trae(k); val mio = loc[k]!!(); if (t == mio || k.substringBefore('/') in setOf("haiku", "dia", "fav", "rss") && fijo(JSONTokener(t).nextValue()) == mio) pon(k, L, s)
                        else if (k.startsWith("dia/")) { val u = LinkedHashMap<String, JSONObject>(); for (x in JSONArray(t).objs() + JSONArray(mio).objs()) { val q = x.optString("h") + x.optString("t"); u[q]?.let { if (it.optBoolean("ok")) x.put("ok", true) }; u[q] = x }; val n = fijo(ja(u.values.sortedBy { it.optString("h").ifEmpty { "99" } })); escribe(k, n); pon(k, sha(n.toByteArray()), manda(k, n, s)); cambios++ }
                        else if (k.startsWith("fav/") || k.startsWith("rss/")) trae()
                        else cho.put(k, jo("n" to nombre(k), "t" to System.currentTimeMillis())) }
                }
            } catch (e: Dice) { errores++; if (e.cod != 409) android.util.Log.w("pachi", "sinc $k: ${e.message}") } catch (e: Lejos) { Datos.guarda("puente_base", base.toString()); throw e } catch (e: Exception) { errores++; android.util.Log.w("pachi", "sinc $k", e) }
        }
        Datos.guarda("puente_base", base.toString()); Datos.guarda("puente_choques", cho.toString()); pr.edit().putLong("sinc", System.currentTimeMillis()).apply(); pendiente = errores > 0
        if (cambios > 0) { Pachi.evento("sinc", null); Reloj.programa() }; avisa()
    } finally { cerrojo.unlock() } }

    private val luego = Runnable { Pachi.fondo.execute { try { sinc() } catch (e: Exception) { trabajo(c, false) } } }
    /** Algo cambió en el teléfono: se pone al día en cuanto dejas de escribir. */
    fun cambio() { if (!unido) return; pendiente = true; Pachi.ui.removeCallbacks(luego); Pachi.ui.postDelayed(luego, 2500) }

    // ---- escuchar a la computadora mientras la app está a la vista
    @Volatile private var oye: Thread? = null
    fun visible(v: Boolean) { if (!v || !unido) { oye = null; return }; if (oye != null) return
        oye = Thread({ val yo = Thread.currentThread(); var ver = -1; var sv = -1L; var mal = 0
            while (oye === yo && unido) { try { val e = json("GET", "/p/estado?v=$ver", espera = 32000); if (oye !== yo) break; mal = 0; ver = e.getInt("v"); val l = e.getJSONArray("lista"); if (l.toString() != lista.toString()) { lista = l; avisa() }; val n = e.optLong("sv"); if (n != sv || pendiente) { sinc(); sv = n } } catch (e: Exception) { if (!unido) break; mal++; try { Thread.sleep(minOf(30_000L, 2500L * mal)) } catch (x: InterruptedException) {} } } }, "puente").apply { isDaemon = true; start() } }

    // ---- envíos
    private class Cosa(val n: String, val b: Long, val f: () -> InputStream)
    private fun uri(u: Uri): Cosa { val (n, b) = Archiva.nombreDe(u); return Cosa(n, b, { c.contentResolver.openInputStream(u)!! }) }
    private fun arch(f: File, n: String = f.name) = Cosa(n, f.length(), { f.inputStream() })
    private fun sube(l: List<Cosa>) { l.forEachIndexed { i, x -> va = jo("n" to "Enviando ${x.n}", "i" to i, "t" to l.size); avisa(); try { con("PUT", "/p/sube?nombre=${q(x.n)}", { k -> flujo(k, x) }) { txt(it) } } catch (e: Exception) { va = null; avisa(); throw e } }; va = null; avisa() }
    private fun flujo(k: HttpsURLConnection, x: Cosa) { k.doOutput = true; val t = if (x.b > 0) x.b else x.f().use { var n = 0L; val b = ByteArray(1 shl 17); while (true) { val r = it.read(b); if (r < 0) break; n += r }; n }; k.setFixedLengthStreamingMode(t); k.readTimeout = 120_000; x.f().use { i -> k.outputStream.use { i.copyTo(it, 1 shl 17) } } }
    private fun aFondo(l: List<Cosa>) { Pachi.fondo.execute { try { sube(l); Pachi.pantalla?.js("aviso('Enviado a tu computadora')") } catch (e: Exception) { Pachi.pantalla?.js("aviso(${JSONObject.quote(e.message ?: "No se pudo enviar")})") } } }

    // ---- copias de seguridad: lo nuevo del teléfono va a la computadora; allá nunca se borra nada
    private fun ajuste() = Datos.obj("puente_ajustes"); private fun que(k: String) = ajuste().optJSONObject("que")?.let { if (it.has(k)) it.optBoolean(k) else true } ?: true
    private class Copia(val r: String, val b: Long, val t: Long, val f: () -> InputStream)
    private fun porCopiar(): List<Copia> { val o = ArrayList<Copia>(); val cr = c.contentResolver
        fun m(col: Uri, filtro: (String) -> Boolean = { true }) { try { cr.query(col, arrayOf("_id", "relative_path", "_display_name", "_size", "date_modified"), null, null, null)?.use { q -> while (q.moveToNext()) { val u = android.content.ContentUris.withAppendedId(col, q.getLong(0)); val r = q.getString(1).orEmpty() + q.getString(2).orEmpty(); if (q.getLong(3) > 0 && filtro(r)) o += Copia(r, q.getLong(3), q.getLong(4) * 1000, { cr.openInputStream(u)!! }) } } } catch (e: SecurityException) {} }
        fun d(x: File) { if (x.isDirectory) x.walkTopDown().onEnter { !it.name.startsWith(".") }.filter { it.isFile && !it.name.startsWith(".") && it.canRead() && it.length() > 0 }.forEach { f -> o += Copia(f.path.removePrefix(Pachi.raiz.path + "/"), f.length(), f.lastModified(), { f.inputStream() }) } }
        if (que("fotos")) m(MediaStore.Images.Media.EXTERNAL_CONTENT_URI); if (que("videos")) m(MediaStore.Video.Media.EXTERNAL_CONTENT_URI)
        if (que("grabaciones")) { d(File(Pachi.raiz, "Recordings")); d(File(Pachi.raiz, "Music/Grabaciones")) }; if (que("documentos")) { d(File(Pachi.raiz, "Documents")); for (k in listOf("dibujos", "banda")) Datos.doc("$k/x").parentFile!!.walkTopDown().filter { it.isFile && !it.name.startsWith(".") }.forEach { f -> o += Copia("PachiMicroOS/$k/${f.name}", f.length(), f.lastModified(), { f.inputStream() }) } }
        return o.distinctBy { it.r } }
    @Volatile private var copiando = false; @Volatile private var alto = false
    fun copia(avance: (String, Int, Int) -> Unit = { _, _, _ -> }) { if (copiando) return; copiando = true; alto = false; try {
        va = jo("n" to "Viendo qué falta", "i" to 0, "t" to 0); avisa(); val hay = json("GET", "/p/copia", espera = 120_000).getJSONObject("archivos"); val l = porCopiar(); val faltan = l.filter { hay.optJSONObject(it.r)?.optLong("b") != it.b }.sortedByDescending { it.t }; var ult = 0L
        faltan.forEachIndexed { i, x -> if (alto || !unido) return@forEachIndexed; val ya = System.currentTimeMillis(); va = jo("n" to x.r.substringAfterLast('/'), "i" to i, "t" to faltan.size); if (ya - ult > 700) { ult = ya; avisa(); avance(x.r.substringAfterLast('/'), i, faltan.size) }
            try { con("PUT", "/p/copia?ruta=${q(x.r)}&t=${x.t}", { k -> flujo(k, Cosa(x.r, x.b, x.f)) }) { txt(it) } } catch (e: Dice) { if (e.cod == 507) throw e } catch (e: java.io.FileNotFoundException) {} catch (e: IllegalStateException) {} }
        if (!alto) Datos.guarda("puente_copiado", jo("archivos" to l.size, "b" to l.sumOf { it.b }, "t" to System.currentTimeMillis()).toString())
    } finally { copiando = false; va = null; avisa() } }
    fun para() { alto = true }

    /** Un repaso sin tener la app abierta. */
    private fun red(carga: Boolean) = Constraints.Builder().setRequiredNetworkType(NetworkType.UNMETERED).setRequiresCharging(carga).build()
    fun cada() { val w = WorkManager.getInstance(c); if (!unido) { w.cancelUniqueWork("puente"); return }; w.enqueueUniquePeriodicWork("puente", ExistingPeriodicWorkPolicy.UPDATE, PeriodicWorkRequest.Builder(PuenteTrabajo::class.java, 1, TimeUnit.HOURS).setConstraints(red(false)).build()) }
    fun trabajo(x: Context, copia: Boolean) { if (!unido) return; WorkManager.getInstance(x).enqueueUniqueWork(if (copia) "puente_copia" else "puente_ya", if (copia) ExistingWorkPolicy.KEEP else ExistingWorkPolicy.REPLACE, OneTimeWorkRequest.Builder(PuenteTrabajo::class.java).setInputData(androidx.work.Data.Builder().putBoolean("ya", copia).build()).setConstraints(if (copia) Constraints.NONE else red(false)).build()) }
    fun toca(ya: Boolean) = ya || ajuste().optBoolean("copia") && (!ajuste().optBoolean("carga") || c.getSystemService(android.os.BatteryManager::class.java).isCharging)
    fun revisa() { val e = json("GET", "/p/estado?v=-1"); val l = e.getJSONArray("lista"); val vis = pr.getStringSet("vistos", emptySet())!!; val n = l.objs().filter { it.getString("id") !in vis && !it.optBoolean("listo") }; if (n.isNotEmpty() && Pachi.pantalla?.visible != true) Avisos.llega(c, if (n.size == 1) n[0].txt("nombre") ?: "Texto de la computadora" else "${n.size} cosas de la computadora", n[0].txt("texto")?.take(100) ?: "Toca para bajarlo"); pr.edit().putStringSet("vistos", l.objs().map { it.getString("id") }.toSet()).apply(); lista = l }

    fun resumen(): Triple<String, String, Boolean> { if (!unido) return Triple("Puente", "Une tu computadora", false); va?.let { return Triple(it.optString("n"), if (it.optInt("t") > 0) "${it.optInt("i")} de ${it.optInt("t")}" else p("compu"), true) }; val s = pr.getLong("sinc", 0); val cu = if (s == 0L) "sin ponerse al día" else if (System.currentTimeMillis() - s < 86400_000L && android.text.format.DateUtils.isToday(s)) "a las ${Reloj.hora(s)}" else "el " + java.text.SimpleDateFormat("d MMM", Pachi.ES).format(java.util.Date(s)); return Triple(if (Datos.obj("puente_choques").length() > 0) "Elige una versión" else if (pendiente) "Cambios por pasar" else "Todo al día", "${p("compu")}, $cu", true) }
    private fun estado(): JSONObject { if (!unido) return jo("unido" to false); val a = ajuste(); val k = locales().keys.groupingBy { it.substringBefore('/') }.eachCount(); val cho = Datos.obj("puente_choques"); val s = pr.getLong("sinc", 0)
        return jo("unido" to true, "cerca" to cerca, "compu" to p("compu"), "sinc" to if (s > 0) s else null, "ult" to Datos.obj("puente_copiado"), "cola" to if (pendiente) 1 else 0, "va" to va, "choques" to ja(cho.llaves().map { jo("clave" to it, "n" to cho.getJSONObject(it).optString("n")) }), "lista" to lista, "copia" to a.optBoolean("copia"), "carga" to a.optBoolean("carga"), "que" to jo("fotos" to que("fotos"), "videos" to que("videos"), "grabaciones" to que("grabaciones"), "documentos" to que("documentos")), "n" to jo("editor" to (k["texto"] ?: 0), "haiku" to (k["haiku"] ?: 0), "calendario" to (k["dia"] ?: 0), "codigo" to (k["codigo"] ?: 0), "navegador" to (k["fav"] ?: 0), "rss" to (k["rss"] ?: 0))) }

    private fun aDescargas(ruta: String, n: String) = con("GET", ruta, espera = 120_000) { x -> Archiva.aDescargas(n.replace(Regex("[/\\\\:*?\"<>|]"), " ").trimStart('.').ifEmpty { "archivo" }, Sirve.tipo(n)) { o -> x.inputStream.use { it.copyTo(o, 1 shl 17) } } }

    fun haz(pa: Principal, que: String, a: JSONObject, bien: (Any?) -> Unit, mal: (Throwable) -> Unit) { when (que) {
        "puente_estado" -> bien(estado()); "puente_une" -> bien(une(a))
        "puente_desune" -> { try { json("POST", "/p/salir", jo()) } catch (e: Exception) {}; olvida(); bien(1) }
        "puente_ahora" -> { sinc(); revisa(); bien(1) }
        "puente_ajusta" -> { Datos.cambia("puente_ajustes") { o -> for (k in listOf("copia", "carga")) if (a.has(k)) o.put(k, a.optBoolean(k)); a.optJSONObject("que")?.let { q -> val x = o.optJSONObject("que") ?: JSONObject(); q.llaves().forEach { k -> x.put(k, q.optBoolean(k)) }; o.put("que", x) } }; if (a.optBoolean("copia")) trabajo(c, true); bien(1) }
        "puente_copia" -> { json("GET", "/p/indice"); trabajo(c, true); bien(1) }
        "puente_texto" -> { json("POST", "/p/texto", jo("texto" to a.getString("t"), "abre" to a.optInt("abre"))); bien(1) }
        "puente_baja" -> { aDescargas("/p/baja/${q(a.getString("id"))}", a.getString("n")); bien(1) }
        "puente_abre" -> { sinc(); json("POST", "/p/abre", jo("clave" to a.optString("clave"), "app" to a.optString("app"))); bien(1) }
        "puente_busca" -> bien(if (!unido || !wifi()) JSONArray() else try { json("GET", "/p/busca?q=${q(a.getString("q"))}", espera = 8000).getJSONArray("l") } catch (e: Exception) { JSONArray() })
        "puente_trae" -> { aDescargas("/p/trae?id=${q(a.getString("id"))}", a.getString("n")); bien(1) }
        "puente_compara" -> { val k = a.getString("clave"); bien(jo("tel" to locales()[k]?.invoke(), "compu" to trae(k).first)) }
        "puente_resuelve" -> { resuelve(a.getString("clave"), a.getString("con")); bien(1) }
        "puente_invita" -> bien(json("POST", "/p/invita", jo()))
        "puente_manda" -> { if (!unido) falla("Primero une tu computadora")
            val l = when { a.has("tmp") -> (a.optJSONArray("tmp")?.txts() ?: listOf(a.getString("tmp"))).map { arch(Datos.tmpDe(it), it.substringAfter('-')) }; a.has("ids") -> { val x = a.getJSONArray("ids"); (0 until x.length()).map { i -> val y = x.getJSONArray(i); uri(Fotos.uri(y.getLong(0), !y.isNull(1) && (y.optInt(1) != 0 || y.optBoolean(1)))) } }; a.has("rs") || a.has("r") -> (a.optJSONArray("rs")?.txts() ?: listOf(a.getString("r"))).flatMap { r -> val f = if (r.substringBefore('/') in Datos.CARPETAS && Datos.doc(r).exists()) Datos.doc(r) else Archiva.de(r); if (f.isDirectory) f.walkTopDown().filter { it.isFile }.map { arch(it) }.toList() else listOf(arch(f)) }; else -> null }
            if (l != null) { aFondo(l); bien(l.size) } else pa.pideActividad(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)) { _, d -> val u = d?.clipData?.let { k -> (0 until k.itemCount).map { k.getItemAt(it).uri } } ?: listOfNotNull(d?.data); Pachi.fondo.execute { if (u.isNotEmpty()) aFondo(u.map(::uri)); bien(u.size) } } }
        "mando_abre" -> { mandoAbre(); bien(1) }; "mando_cierra" -> { mandoCierra(); bien(1) }; "mando" -> { mando(a); bien(1) }
        else -> mal(Aviso("No sé hacer «$que»"))
    } }
    private fun resuelve(k: String, con: String) { cerrojo.lock(); try { val (t, s) = trae(k); val mio = locales()[k]?.invoke(); val base = Datos.obj("puente_base")
        fun libre(d: String, n: String): String { val a = n.substringBeforeLast('.', n); val e = n.substring(a.length); var x = "$a (computadora)$e"; var i = 2; while (Datos.doc("$d/$x").exists()) x = "$a (computadora ${i++})$e"; return x }
        if (con == "dos") { val b = k.substringAfter('/'); when (k.substringBefore('/')) { "texto" -> escribe("texto/" + libre("textos", b), t); "codigo" -> escribe("codigo/" + libre("codigo", b), t); "haiku" -> escribe("haiku/${System.currentTimeMillis()}", t) } }
        if (con == "compu" || mio == null) { escribe(k, t); base.put(k, jo("m" to (locales()[k]?.let { sha(it().toByteArray()) } ?: ""), "s" to s)) } else base.put(k, jo("m" to sha(mio.toByteArray()), "s" to manda(k, mio, s)))
        Datos.guarda("puente_base", base.toString()); Datos.cambia("puente_choques") { it.remove(k) } } finally { cerrojo.unlock() }; Pachi.evento("sinc", null); cambio(); avisa() }

    // ---- mando: una conexión abierta por la que pasan los botones sin esperar respuesta
    private var tubo: Socket? = null; private val manda = Executors.newSingleThreadExecutor()
    private fun mandoAbre() { mandoCierra(); json("GET", "/p/indice"); val s = Socket().apply { tcpNoDelay = true; connect(InetSocketAddress(p("casa"), SEGURO), 4000) }; val t = fabrica().createSocket(s, p("casa"), SEGURO, true) as SSLSocket; t.soTimeout = 8000
        t.outputStream.write("GET /p/mando HTTP/1.1\r\nHost: ${p("casa")}:$SEGURO\r\nAuthorization: Bearer ${p("llave")}\r\nX-Pachi: 1\r\nConnection: Upgrade\r\nUpgrade: pachi\r\n\r\n".toByteArray()); t.outputStream.flush(); val r = t.inputStream.bufferedReader(); val l = r.readLine().orEmpty(); while (true) if (r.readLine().isNullOrEmpty()) break
        if (" 101 " !in "$l ") { t.close(); falla("Actualiza PachiMicroOS en tu computadora para usar el mando") }
        t.soTimeout = 0; tubo = t; Thread({ try { while (true) { val x = r.readLine() ?: break; if (x.isNotEmpty()) Pachi.evento("mando", JSONObject(x)) } } catch (e: Exception) {}; if (tubo === t) { tubo = null; Pachi.evento("mando", jo("cae" to true)) }; try { t.close() } catch (e: Exception) {} }, "mando").start() }
    private fun mando(a: JSONObject) { val t = tubo ?: return; manda.execute { try { t.outputStream.write((a.toString() + "\n").toByteArray()); t.outputStream.flush() } catch (e: Exception) { try { t.close() } catch (x: Exception) {} } } }
    private fun mandoCierra() { val t = tubo; tubo = null; if (t != null) manda.execute { try { t.close() } catch (e: Exception) {} } }
}

class PuenteTrabajo(c: Context, p: WorkerParameters) : Worker(c, p) {
    private fun aviso(t: String, i: Int, n: Int): ForegroundInfo { Avisos.canales(applicationContext); val x = Notification.Builder(applicationContext, "puente").setSmallIcon(R.drawable.ic_aviso).setContentTitle("Copiando a tu computadora").setContentText(t).setProgress(n, i, n == 0).setOngoing(true).setOnlyAlertOnce(true).setContentIntent(Avisos.abre(applicationContext, "puente", 36)).build(); return if (Build.VERSION.SDK_INT >= 29) ForegroundInfo(42, x, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC) else ForegroundInfo(42, x) }
    override fun onStopped() = Puente.para()
    override fun doWork(): Result { if (!Puente.unido) return Result.success()
        return try { Puente.sinc(); Puente.revisa(); val ya = inputData.getBoolean("ya", false)
            if (Puente.toca(ya)) { var puede = true; Puente.copia { t, i, n -> if (puede) try { setForegroundAsync(aviso(t, i, n)).get() } catch (e: Exception) { puede = false } } } // en segundo plano Android puede negar el aviso: entonces copia hasta donde alcance
            Result.success() } catch (e: Exception) { Result.success() } }
}
