package org.supersnufkin.pachigrabadora

import android.Manifest
import android.app.StatusBarManager
import android.appwidget.AppWidgetManager
import android.content.ClipData
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.drawable.Icon
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.webkit.JavascriptInterface
import org.json.JSONObject
import org.supersnufkin.pachi.comun.Base

class Principal : Base() {
    override fun puente() = Mio()

    override fun alCargar() = rescatarYListar()

    override fun onResume() { super.onResume(); if (lista) rescatarYListar() }

    private fun rescatarYListar() {
        hilo.execute {
            val (bien, mal) = Almacen.rescatar(this)
            if (bien > 0) avisar("mensaje", if (bien == 1) "Se rescató una grabación interrumpida" else "Se rescataron $bien grabaciones interrumpidas")
            else if (mal > 0) avisar("mensaje", "Una grabación interrumpida no se pudo recuperar")
            avisar("lista", Almacen.lista(this))
        }
    }

    override fun onDestroy() {
        if (isFinishing && Reproductor.id != null && !Reproductor.sonando) stopService(Intent(this, Reproductor::class.java))
        super.onDestroy()
    }

    override fun onRequestPermissionsResult(q: Int, p: Array<out String>, r: IntArray) {
        super.onRequestPermissionsResult(q, p, r)
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) empezar()
        else avisar("sinPermiso", !shouldShowRequestPermissionRationale(Manifest.permission.RECORD_AUDIO))
    }

    private fun empezar() {
        stopService(Intent(this, Reproductor::class.java))
        startForegroundService(Grabador.orden(this, Grabador.INICIAR))
    }

    inner class Mio : Puente() {
        @JavascriptInterface fun grabar() = runOnUiThread {
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) empezar() else requestPermissions(PERMISOS, 1)
        }

        @JavascriptInterface fun orden(a: String) = runOnUiThread {
            if (Grabador.activo() && a in arrayOf(Grabador.PAUSA, Grabador.SEGUIR, Grabador.GUARDAR, Grabador.DESCARTAR)) startService(Grabador.orden(this@Principal, a))
        }

        /** Se consulta varias veces por segundo mientras la app está a la vista. */
        @JavascriptInterface fun estado(): String {
            val j = JSONObject().put("g", Grabador.estado).put("ms", Grabador.transcurrido()).put("nivel", Grabador.nivel())
            Grabador.ultimoError?.let { Grabador.ultimoError = null; j.put("error", it) }
            Reproductor.error?.let { Reproductor.error = null; j.put("error", it) }
            Grabador.ultimoGuardado?.let { Grabador.ultimoGuardado = null; j.put("nuevo", true) }
            Reproductor.id?.let { j.put("id", it).put("pos", Reproductor.posicion()).put("dur", Reproductor.duracion()).put("suena", Reproductor.sonando).put("vel", Reproductor.velocidad.toDouble()) }
            return j.toString()
        }

        @JavascriptInterface fun tocar(id: String, n: String) = runOnUiThread {
            if (!Grabador.activo()) startForegroundService(Intent(this@Principal, Reproductor::class.java).setAction(Reproductor.TOCAR).putExtra("id", id).putExtra("n", n))
        }
        @JavascriptInterface fun alternar() = runOnUiThread { if (Reproductor.id != null) startService(Intent(this@Principal, Reproductor::class.java).setAction(Reproductor.ALTERNAR)) }
        @JavascriptInterface fun cerrarAudio() = runOnUiThread { stopService(Intent(this@Principal, Reproductor::class.java)) }
        @JavascriptInterface fun ir(ms: Int) = runOnUiThread { Reproductor.ir(ms) }
        @JavascriptInterface fun velocidad(v: String) = runOnUiThread { Reproductor.velocidad = v.toFloat().coerceIn(0.5f, 2f); Reproductor.aplicarVelocidad() }

        @JavascriptInterface fun pedirLista() = hilo.execute { avisar("lista", Almacen.lista(this@Principal)) }

        @JavascriptInterface fun renombrar(id: String, n: String, x: String) = hilo.execute {
            if (!Almacen.renombrar(this@Principal, id, n, x)) avisar("mensaje", "No se pudo cambiar el nombre")
            avisar("lista", Almacen.lista(this@Principal))
        }

        @JavascriptInterface fun borrar(id: String) = hilo.execute {
            if (Reproductor.id == id) runOnUiThread { stopService(Intent(this@Principal, Reproductor::class.java)) }
            avisar("mensaje", if (Almacen.borrar(this@Principal, id)) "Grabación borrada" else "No se pudo borrar")
            avisar("lista", Almacen.lista(this@Principal))
        }

        @JavascriptInterface fun compartir(id: String, x: String) = runOnUiThread {
            val u: Uri = Almacen.uri(id)
            val i = Intent(Intent.ACTION_SEND).setType(if (x == "wav") "audio/x-wav" else "audio/mp4").putExtra(Intent.EXTRA_STREAM, u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            i.clipData = ClipData.newRawUri("", u)
            try { startActivity(Intent.createChooser(i, "Compartir grabación")) } catch (e: Exception) { avisar("mensaje", "No hay una app para compartir") }
        }

        @JavascriptInterface fun calidad() = Ajustes.calidad(this@Principal).name
        @JavascriptInterface fun ponerCalidad(q: String) = Ajustes.ponerCalidad(this@Principal, q)

        @JavascriptInterface fun agregarWidget() = runOnUiThread {
            val m = AppWidgetManager.getInstance(this@Principal)
            if (!m.isRequestPinAppWidgetSupported || !m.requestPinAppWidget(ComponentName(this@Principal, Widget::class.java), null, null))
                avisar("mensaje", "Mantén presionada tu pantalla de inicio, toca Widgets y busca PachiGrabadora")
        }

        @JavascriptInterface fun agregarAzulejo() = runOnUiThread {
            if (Build.VERSION.SDK_INT >= 33) getSystemService(StatusBarManager::class.java).requestAddTileService(ComponentName(this@Principal, Azulejo::class.java), "Grabar audio", Icon.createWithResource(this@Principal, R.drawable.w_micro), mainExecutor) { r ->
                if (r == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ALREADY_ADDED) avisar("mensaje", "Ya está en tus ajustes rápidos")
                else if (r == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED) avisar("mensaje", "Listo, ya está en tus ajustes rápidos")
                else if (r >= 1000) avisar("mensaje", "Baja la cortina, toca editar y arrastra «Grabar audio»")
            } else avisar("mensaje", "Baja la cortina, toca editar y arrastra «Grabar audio»")
        }

        @JavascriptInterface fun ajustesApp() = runOnUiThread { startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null))) }
    }

    companion object {
        val PERMISOS = if (Build.VERSION.SDK_INT >= 33) arrayOf(Manifest.permission.RECORD_AUDIO, Manifest.permission.POST_NOTIFICATIONS) else arrayOf(Manifest.permission.RECORD_AUDIO)
    }
}
