package org.supersnufkin.pachimicroos

import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.os.BatteryManager
import android.os.Build
import android.os.PersistableBundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.webkit.JavascriptInterface
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener

/** Lo que la interfaz puede pedirle al teléfono. Lo rápido contesta aquí mismo; lo demás va por [pide]. */
class Nat(private val p: Principal) {
    @JavascriptInterface fun pide(id: Int, que: String, j: String) {
        val a = try { JSONObject(j) } catch (e: Exception) { JSONObject() }
        val bien = { v: Any? -> p.responde(id, true, v) }
        val mal = { e: Throwable ->
            if (e !is Aviso) android.util.Log.w("pachi", que, e)
            p.responde(id, false, when (e) { is Aviso -> e.message; is SecurityException -> "Falta un permiso"; is java.net.UnknownHostException -> "Sin conexión a internet"; is java.net.SocketTimeoutException, is java.net.ConnectException -> "No contestó a tiempo"; is java.io.FileNotFoundException -> "Ese archivo ya no está"; else -> e.message ?: "No se pudo" }) }
        fun va() { try { Metodos.haz(p, que, a, bien, mal) } catch (e: Throwable) { mal(e) } }
        // La vista web llama en orden; lo que toca la pantalla debe llegar en ese mismo orden.
        if (que in Metodos.EN_UI) Pachi.ui.post { va() } else Pachi.fondo.execute { va() }
    }
    @JavascriptInterface fun lee(n: String): String = Datos.lee(n)
    @JavascriptInterface fun guarda(n: String, t: String) { Datos.guarda(n, t) }
    @JavascriptInterface fun lista(d: String): String = Datos.listaDoc(d).toString()
    @JavascriptInterface fun leeT(r: String): String = Datos.doc(r).let { if (it.exists()) it.readText() else "" }
    @JavascriptInterface fun guardaT(r: String, t: String) { Datos.escribe(Datos.doc(r), t.toByteArray()) }
    @JavascriptInterface fun mueve(a: String, b: String) { val y = Datos.doc(b); y.parentFile?.mkdirs(); if (!Datos.doc(a).renameTo(y)) throw java.io.IOException("No se pudo mover") }
    @JavascriptInterface fun borraT(r: String) { val f = Datos.doc(r); f.delete(); f.parentFile?.let { if (it.list().isNullOrEmpty() && it.parentFile != Datos.doc) it.delete() } }

    private fun portapapeles() = p.getSystemService(ClipboardManager::class.java)
    @JavascriptInterface fun copia(t: String) { Pachi.ui.post { portapapeles().setPrimaryClip(ClipData.newPlainText("PachiMicroOS", t)) } }
    /** Marca el texto como secreto y lo borra a los 45 segundos si sigue ahí. */
    @JavascriptInterface fun copiaSecreta(t: String) { Pachi.ui.post {
        val c = ClipData.newPlainText("PachiMicroOS", t)
        c.description.extras = PersistableBundle().apply { putBoolean(if (api33) ClipDescription.EXTRA_IS_SENSITIVE else "android.content.extra.IS_SENSITIVE", true) }
        portapapeles().setPrimaryClip(c); secreta = t
        Pachi.ui.removeCallbacks(borra); Pachi.ui.postDelayed(borra, 45_000)
    } }
    private var secreta: String? = null
    private val borra = Runnable {
        val s = secreta ?: return@Runnable; secreta = null
        // Sin foco Android no deja leer el portapapeles: entonces se borra sin mirar.
        val hoy = try { portapapeles().primaryClip?.getItemAt(0)?.text?.toString() } catch (e: Exception) { null }
        if (hoy == null || hoy == s) try { portapapeles().clearPrimaryClip() } catch (e: Exception) {}
    }
    @JavascriptInterface fun tema(j: String) { Datos.guarda("colores", j); Pachi.ui.post { p.pintaTema(JSONObject(j)) }; Widgets.pinta() }
    @JavascriptInterface fun pantalla(j: String) { val o = JSONObject(j); Pachi.ui.post { p.pantalla(o.optString("giro"), o.optBoolean("llena"), o.optBoolean("viva")) } }
    @JavascriptInterface fun secreto(v: Boolean) { Pachi.ui.post { p.secreto(v) } }
    @JavascriptInterface fun widgets() { Widgets.pinta() }
    @JavascriptInterface fun reprograma() { Pachi.fondo.execute { Reloj.programa() } }
    @JavascriptInterface fun cambio() { Puente.cambio() }
    @JavascriptInterface fun listo() { Pachi.ui.post { p.listo() } }
    @JavascriptInterface fun bateria(): String { val b = p.getSystemService(BatteryManager::class.java); return jo("n" to b.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY), "carga" to b.isCharging).toString() }
    private val vib by lazy { p.getSystemService(Vibrator::class.java) }
    @JavascriptInterface fun vibra(ms: Int) { try { vib.vibrate(if (ms <= 12 && Build.VERSION.SDK_INT >= 29) VibrationEffect.createPredefined(VibrationEffect.EFFECT_TICK) else VibrationEffect.createOneShot(ms.toLong().coerceIn(1, 500), VibrationEffect.DEFAULT_AMPLITUDE)) } catch (e: Exception) {} }
    @JavascriptInterface fun entrada(t: String) { p.entradas.offer(t) }
    @JavascriptInterface fun boton(b: String, v: Int) { Juego.boton(b, v != 0) }
    @JavascriptInterface fun eje(x: Double, y: Double) { Nativo.eje((x * 32767).toInt(), (y * 32767).toInt()) }
}

/** Un valor como lo entiende JavaScript. */
fun aJs(v: Any?): String = when (v) { null, Unit, JSONObject.NULL -> "null"; is JSONObject, is JSONArray, is Number, is Boolean -> v.toString(); else -> JSONObject.quote(v.toString()) }
@Suppress("unused") fun deJs(t: String?): Any? = if (t == null || t == "null") null else try { JSONTokener(t).nextValue() } catch (e: Exception) { null }
