package org.supersnufkin.pachireloj

import android.Manifest
import android.app.NotificationManager
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.net.Uri
import android.os.Build
import android.os.PowerManager
import android.provider.OpenableColumns
import android.provider.Settings
import android.webkit.JavascriptInterface
import org.json.JSONObject
import org.supersnufkin.pachi.comun.Base
import java.io.File
import java.time.ZoneId

class Principal : Base() {
    private var muestra: MediaPlayer? = null
    override fun puente() = Mio()
    override fun onResume() { super.onResume(); if (lista) avisar("datos", datos()) }
    override fun onPause() { super.onPause(); callar() }
    private fun callar() { muestra?.let { try { it.release() } catch (e: Exception) {} }; muestra = null }

    private fun datos(): JSONObject {
        val j = Datos.leer(this); val n = System.currentTimeMillis(); val a = j.getJSONArray("alarmas")
        for (i in 0 until a.length()) a.getJSONObject(i).let { it.put("prox", Datos.proxima(it, n)) }
        return j.put("f12", Datos.formato12(this)).put("faltan", faltan())
    }
    private fun faltan(): JSONObject {
        val nm = getSystemService(NotificationManager::class.java)
        return JSONObject().put("avisos", !nm.areNotificationsEnabled()).put("pantalla", Build.VERSION.SDK_INT >= 34 && !nm.canUseFullScreenIntent())
            .put("bateria", !getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(packageName)).put("xiaomi", Build.MANUFACTURER.equals("xiaomi", true))
    }
    private fun pedirAvisos() { if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1) }
    override fun onRequestPermissionsResult(q: Int, p: Array<out String>, r: IntArray) { super.onRequestPermissionsResult(q, p, r); avisar("datos", datos()) }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(q: Int, r: Int, d: Intent?) {
        super.onActivityResult(q, r, d); val u = d?.data ?: return
        if (q != 81 || r != RESULT_OK) return
        hilo.execute { // se copia la canción: así suena aunque la borres, la muevas o reinicies el teléfono
            var nombre = "Canción"; var pesa = 0L
            try { contentResolver.query(u, null, null, null, null)?.use { if (it.moveToFirst()) { nombre = it.getString(it.getColumnIndexOrThrow(OpenableColumns.DISPLAY_NAME)) ?: nombre; pesa = it.getLong(it.getColumnIndexOrThrow(OpenableColumns.SIZE)) } } } catch (e: Exception) {}
            if (pesa > 80_000_000) { avisar("mensaje", "Ese archivo es muy grande. Elige uno de menos de 80 MB."); return@execute }
            val f = File(Datos.musica(this), "${System.currentTimeMillis()}.${nombre.substringAfterLast('.', "mp3").filter { it.isLetterOrDigit() }.take(5)}")
            val bien = try {
                contentResolver.openInputStream(u)!!.use { e -> f.outputStream().use { e.copyTo(it) } }
                val p = MediaPlayer(); try { p.setDataSource(f.path); p.prepare(); true } finally { p.release() }
            } catch (e: Exception) { f.delete(); false }
            if (bien) avisar("musica", JSONObject().put("son", "m:${f.name}").put("n", nombre.substringBeforeLast('.'))) else avisar("mensaje", "No se pudo abrir esa canción")
        }
    }
    /** Borra las canciones copiadas que ya nadie usa. */
    private fun limpiar(j: JSONObject) { val s = j.toString(); Datos.musica(this).listFiles()?.forEach { if (!s.contains(it.name) && System.currentTimeMillis() - it.lastModified() > 3_600_000) it.delete() } }

    inner class Mio : Puente() {
        @JavascriptInterface fun datos() = this@Principal.datos().toString()
        private fun listo(j: JSONObject) { limpiar(j); avisar("datos", this@Principal.datos()) }

        @JavascriptInterface fun ponerAlarma(s: String) { runOnUiThread { pedirAvisos() }; val o = JSONObject(s); o.remove("prox"); o.remove("sz"); listo(Datos.cambiar(this@Principal) { Datos.poner(it, "alarmas", o) }) }
        @JavascriptInterface fun borrarAlarma(id: Int) = listo(Datos.cambiar(this@Principal) { it.put("alarmas", Datos.sin(it.getJSONArray("alarmas"), id)) })
        @JavascriptInterface fun ponerAviso(s: String) {
            runOnUiThread { pedirAvisos() }; val o = JSONObject(s)
            val sig = Tiempos.aviso(o.getLong("t"), o.optString("rep", "no"), System.currentTimeMillis(), ZoneId.systemDefault())
            if (sig == null) o.put("on", false) else o.put("sig", sig)
            listo(Datos.cambiar(this@Principal) { Datos.poner(it, "avisos", o) })
        }
        @JavascriptInterface fun borrarAviso(id: Int) = listo(Datos.cambiar(this@Principal) { it.put("avisos", Datos.sin(it.getJSONArray("avisos"), id)) })

        /** accion: iniciar, pausa, quitar */
        @JavascriptInterface fun timer(accion: String, total: String, son: String, sonN: String) {
            val n = System.currentTimeMillis(); var fin = 0L
            if (accion == "iniciar") runOnUiThread { pedirAvisos() }
            listo(Datos.cambiar(this@Principal) { j ->
                val t = j.optJSONObject("timer") ?: JSONObject().also { j.put("timer", it) }
                if (accion == "iniciar") { val tt = total.toLong(); val r = if (tt > 0) tt else t.optLong("resta"); if (tt > 0) t.put("total", tt); t.put("fin", n + r); t.put("son", son); t.put("sonN", sonN); t.put("activo", true); fin = n + r }
                if (accion == "pausa") { t.put("resta", maxOf(0L, t.optLong("fin") - n)); t.put("fin", 0) }
                if (accion == "quitar") { t.put("fin", 0); t.put("resta", 0); t.put("activo", false) }
            })
            Avisos.timer(this@Principal, fin)
        }

        @JavascriptInterface fun elegirMusica() = runOnUiThread {
            @Suppress("DEPRECATION")
            try { startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("audio/*"), 81) } catch (e: Exception) { avisar("mensaje", "No hay una app para elegir archivos") }
        }
        @JavascriptInterface fun oir(son: String) = runOnUiThread { callar(); if (son.isNotEmpty()) muestra = Sonidos.preparar(this@Principal, son, AudioAttributes.USAGE_ALARM)?.apply { start() } }
        @JavascriptInterface fun probar() { runOnUiThread { pedirAvisos() }; android.os.Handler(mainLooper).postDelayed({ Sonando.empezar(applicationContext, "alarma", 0, "Prueba de alarma", "campanas", true, true, 1) }, 5000) }
        @JavascriptInterface fun formato12(s: Boolean) { Datos.ponerFormato12(this@Principal, s); avisar("datos", this@Principal.datos()) }

        @JavascriptInterface fun permiso(k: String) = runOnUiThread {
            val app = Uri.fromParts("package", packageName, null)
            val l = when (k) {
                "avisos" -> listOf(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName))
                "pantalla" -> listOf(Intent("android.settings.MANAGE_APP_USE_FULL_SCREEN_INTENT", app))
                "bateria" -> listOf(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
                "inicio-app" -> listOf(Intent("miui.intent.action.APP_PERM_EDITOR").setClassName("com.miui.securitycenter", "com.miui.permcenter.permissions.PermissionsEditorActivity").putExtra("extra_pkgname", packageName))
                else -> listOf(Intent().setComponent(ComponentName("com.miui.securitycenter", "com.miui.permcenter.autostart.AutoStartManagementActivity")))
            } + Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, app)
            for (i in l) try { startActivity(i); return@runOnUiThread } catch (e: Exception) { /* se intenta la siguiente */ }
        }
        @JavascriptInterface fun agregarWidget() = runOnUiThread {
            val m = AppWidgetManager.getInstance(this@Principal)
            if (!m.isRequestPinAppWidgetSupported || !m.requestPinAppWidget(ComponentName(this@Principal, Widget::class.java), null, null)) avisar("mensaje", "Mantén presionada tu pantalla de inicio, toca Widgets y busca PachiReloj")
        }
    }
}
