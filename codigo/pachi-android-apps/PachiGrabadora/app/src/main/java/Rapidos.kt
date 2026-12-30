package org.supersnufkin.pachigrabadora

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.Application
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.os.VibrationEffect
import android.os.Vibrator
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import android.view.View
import android.widget.RemoteViews
import android.widget.Toast
import org.supersnufkin.pachi.comun.Estilo

class App : Application() {
    override fun onCreate() { super.onCreate(); Estilo.alCambiar = { Widget.pintar(it) }; Estilo.ocupado = { Grabador.estado != Grabador.NADA || Reproductor.id != null } }
}

/**
 * Pantalla invisible que empieza o guarda la grabación desde ajustes rápidos, widget o acceso directo.
 * Android solo permite abrir el micrófono si la app está a la vista, por eso existe.
 */
class Rapida : Activity() {
    private val h = Handler(Looper.getMainLooper())
    private var pidiendo = false
    private var hecho = false

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        setShowWhenLocked(true)
        if (Grabador.activo()) { hecho = true; startService(Grabador.orden(this, Grabador.GUARDAR)); vibrar(2); Toast.makeText(this, "Grabación guardada", Toast.LENGTH_SHORT).show(); finish(); return }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED && b == null) { pidiendo = true; requestPermissions(Principal.PERMISOS, 1) }
    }

    override fun onResume() {
        super.onResume()
        if (hecho || pidiendo) return
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) { finish(); return }
        hecho = true
        startForegroundService(Grabador.orden(this, Grabador.INICIAR))
        esperar(0)
    }

    private fun esperar(n: Int) {
        h.postDelayed({
            val e = Grabador.ultimoError
            if (Grabador.activo()) { vibrar(1); Toast.makeText(this, "Grabando", Toast.LENGTH_SHORT).show(); finish() }
            else if (e != null) { Grabador.ultimoError = null; Toast.makeText(this, e, Toast.LENGTH_LONG).show(); finish() }
            else if (n > 30) finish() else esperar(n + 1)
        }, 100)
    }

    override fun onRequestPermissionsResult(q: Int, p: Array<out String>, r: IntArray) {
        pidiendo = false
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) { Toast.makeText(this, "Sin permiso de micrófono no se puede grabar", Toast.LENGTH_LONG).show(); finish() }
        // Con el permiso dado, onResume empieza a grabar.
    }

    private fun vibrar(veces: Int) {
        try {
            val v = getSystemService(Vibrator::class.java) ?: return
            v.vibrate(if (veces == 1) VibrationEffect.createOneShot(60, VibrationEffect.DEFAULT_AMPLITUDE) else VibrationEffect.createWaveform(longArrayOf(0, 40, 90, 40), -1))
        } catch (e: Exception) {}
    }
    override fun finish() { super.finish(); @Suppress("DEPRECATION") overridePendingTransition(0, 0) }
    override fun onDestroy() { h.removeCallbacksAndMessages(null); super.onDestroy() }
}

/** Botón en la cortina de ajustes rápidos. */
class Azulejo : TileService() {
    override fun onStartListening() {
        val t = qsTile ?: return
        t.state = if (Grabador.activo()) Tile.STATE_ACTIVE else Tile.STATE_INACTIVE
        t.label = if (Grabador.activo()) "Guardar audio" else "Grabar audio"
        t.updateTile()
    }
    @SuppressLint("StartActivityAndCollapseDeprecated")
    override fun onClick() {
        if (Grabador.activo()) { startService(Grabador.orden(this, Grabador.GUARDAR)); return }
        val i = Intent(this, Rapida::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(PendingIntent.getActivity(this, 5, i, PendingIntent.FLAG_IMMUTABLE))
        else @Suppress("DEPRECATION") startActivityAndCollapse(i)
    }
}

/** Widget de un toque: graba y, con otro toque, guarda. */
class Widget : AppWidgetProvider() {
    override fun onUpdate(c: Context, m: AppWidgetManager, ids: IntArray) = pintar(c)

    companion object {
        fun pintar(c: Context) {
            val m = AppWidgetManager.getInstance(c) ?: return
            val quien = ComponentName(c, Widget::class.java)
            if (m.getAppWidgetIds(quien).isEmpty()) return
            val v = RemoteViews(c.packageName, R.layout.widget)
            val t = Estilo.esTerminal(c); val a = Grabador.activo(); val ac = Estilo.acento(c)
            v.setImageViewResource(R.id.fondo, if (t) R.drawable.w_fondo_t else R.drawable.w_fondo_p)
            v.setInt(R.id.fondo, "setColorFilter", if (t) 0xFF070B08.toInt() else if (a) 0xFFC2410C.toInt() else 0xFFFFFFFF.toInt())
            v.setViewVisibility(R.id.borde, if (t) View.VISIBLE else View.GONE)
            v.setInt(R.id.borde, "setColorFilter", if (a) 0xFFFFB238.toInt() else ac)
            val tinta = if (t) (if (a) 0xFFFFB238.toInt() else ac) else if (a) 0xFFFFFFFF.toInt() else 0xFFC2410C.toInt()
            v.setImageViewResource(R.id.dibujo, if (a) R.drawable.w_guardar else R.drawable.w_micro)
            v.setInt(R.id.dibujo, "setColorFilter", tinta)
            v.setViewVisibility(R.id.tiempo, if (a) View.VISIBLE else View.GONE)
            v.setViewVisibility(R.id.texto, if (a) View.GONE else View.VISIBLE)
            v.setTextColor(R.id.tiempo, tinta)
            v.setTextColor(R.id.texto, if (t) 0xFFE3EFE7.toInt() else 0xFF14213D.toInt())
            v.setTextViewText(R.id.texto, if (t) "grabar" else "Grabar")
            v.setChronometer(R.id.tiempo, SystemClock.elapsedRealtime() - Grabador.transcurrido(), null, Grabador.estado == Grabador.GRABANDO)
            v.setContentDescription(R.id.todo, if (a) "Guardar grabación" else "Grabar audio")
            v.setOnClickPendingIntent(R.id.todo, PendingIntent.getActivity(c, 6, Intent(c, Rapida::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE))
            m.updateAppWidget(quien, v)
        }
    }
}
