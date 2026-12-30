package org.supersnufkin.pachireloj

import android.app.Application
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.os.UserManager
import android.view.View
import android.widget.RemoteViews
import org.supersnufkin.pachi.comun.Estilo
import java.text.SimpleDateFormat
import java.util.Date

class App : Application() {
    override fun onCreate() { super.onCreate(); Estilo.alCambiar = { Widget.pintar(it) }; Estilo.ocupado = { Sonando.actual != null } }
}

/** Hora, fecha y próxima alarma en la pantalla de inicio. */
class Widget : AppWidgetProvider() {
    override fun onUpdate(c: Context, m: AppWidgetManager, ids: IntArray) = pintar(c)
    companion object {
        fun pintar(c: Context) {
            if (!c.getSystemService(UserManager::class.java).isUserUnlocked) return
            val m = AppWidgetManager.getInstance(c) ?: return; val quien = ComponentName(c, Widget::class.java)
            if (try { m.getAppWidgetIds(quien).isEmpty() } catch (e: Exception) { true }) return
            val t = Estilo.esTerminal(c); val ac = if (t) Estilo.acento(c) else 0xFF14213D.toInt(); val v = RemoteViews(c.packageName, R.layout.widget)
            v.setImageViewResource(R.id.fondo, if (t) R.drawable.w_fondo_t else R.drawable.w_fondo_p); v.setInt(R.id.fondo, "setColorFilter", Estilo.fondo(c))
            v.setViewVisibility(R.id.borde, if (t) View.VISIBLE else View.GONE); v.setInt(R.id.borde, "setColorFilter", ac)
            v.setViewVisibility(R.id.horaT, if (t) View.VISIBLE else View.GONE); v.setViewVisibility(R.id.horaP, if (t) View.GONE else View.VISIBLE)
            val f = if (Datos.formato12(c)) "h:mm" else "H:mm"
            for (x in intArrayOf(R.id.horaT, R.id.horaP)) { v.setCharSequence(x, "setFormat12Hour", f); v.setCharSequence(x, "setFormat24Hour", f); v.setTextColor(x, ac) }
            val sub = if (t) 0xFF9DB5A6.toInt() else 0xFF4A566E.toInt()
            for (x in intArrayOf(R.id.fecha, R.id.alarma)) v.setTextColor(x, sub)
            val p = Datos.proximaDeTodas(c)
            v.setTextViewText(R.id.alarma, if (p == 0L) (if (t) "sin alarmas" else "Sin alarmas") else (if (t) "alarma " else "Alarma ") + (if (p - System.currentTimeMillis() > 20 * 3_600_000L) SimpleDateFormat("EEE ", Datos.ES).format(Date(p)) else "") + Datos.hora(c, p))
            v.setOnClickPendingIntent(R.id.todo, Avisos.abrir(c)); m.updateAppWidget(quien, v)
        }
    }
}
