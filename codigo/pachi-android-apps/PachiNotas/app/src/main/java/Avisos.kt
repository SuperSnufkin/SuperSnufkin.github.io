package org.supersnufkin.pachinotas

import android.app.Activity
import android.app.AlarmManager
import android.app.Application
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.RemoteViews
import org.json.JSONObject
import org.supersnufkin.pachi.comun.Estilo
import java.io.File
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

class App : Application() {
    lateinit var boveda: Boveda
    override fun onCreate() { super.onCreate(); boveda = Boveda(File(filesDir, "candado")); Estilo.alCambiar = { Widget.pintar(it) } }
    companion object { @Volatile var pedido: String? = null } // lo que la interfaz debe hacer al abrirse
}

/** Entrada del widget, los accesos directos y el aviso: deja el pedido y abre la app. */
class Rapida : Activity() {
    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        val q = intent.getStringExtra("q") ?: "nota"; App.pedido = JSONObject().put("q", q).toString()
        startActivity(Intent(this, Principal::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); finish()
    }
    companion object {
        fun intento(c: Context, q: String, n: Int): PendingIntent = PendingIntent.getActivity(c, n, Intent(c, Rapida::class.java).putExtra("q", q).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    }
}

/** Recordatorio diario para escribir. No dice nada de lo que hay en el diario. */
object Avisos {
    private fun p(c: Context) = c.getSharedPreferences("avisos", Context.MODE_PRIVATE)
    fun hora(c: Context): String? = p(c).getString("hora", null)
    fun poner(c: Context, h: String?) { p(c).edit().putString("hora", h?.takeIf { Regex("\\d\\d:\\d\\d").matches(it) }).commit(); programar(c) }
    fun escribio(c: Context, dia: String) { if (dia == LocalDate.now().toString() && p(c).getString("ultimo", "") != dia) p(c).edit().putString("ultimo", dia).apply() }
    fun proxima(h: String, ahora: ZonedDateTime): ZonedDateTime { val t = LocalTime.parse(h); val a = ZonedDateTime.of(ahora.toLocalDate(), t, ahora.zone); return if (a.isAfter(ahora)) a else ZonedDateTime.of(ahora.toLocalDate().plusDays(1), t, ahora.zone) }
    fun programar(c: Context) {
        val am = c.getSystemService(AlarmManager::class.java); val i = PendingIntent.getBroadcast(c, 1, Intent(c, Receptor::class.java).setAction("diario"), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val h = hora(c); if (h == null) am.cancel(i) else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, proxima(h, ZonedDateTime.now(ZoneId.systemDefault())).toInstant().toEpochMilli(), i)
    }
    fun mostrar(c: Context) {
        if (hora(c) == null || p(c).getString("ultimo", "") == LocalDate.now().toString()) return
        val n = c.getSystemService(NotificationManager::class.java); n.createNotificationChannel(NotificationChannel("diario", "Recordatorio del diario", NotificationManager.IMPORTANCE_DEFAULT))
        n.notify(1, Notification.Builder(c, "diario").setSmallIcon(R.drawable.ic_aviso).setColor(if (Estilo.esTerminal(c)) Estilo.acento(c) else 0xFF0E7490.toInt()).setContentTitle("Un momento para escribir").setContentText("¿Qué quieres recordar de hoy?").setAutoCancel(true).setContentIntent(Rapida.intento(c, "diario", 9)).build())
    }
}

class Receptor : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) { if (i.action == "diario") Avisos.mostrar(c); Avisos.programar(c) }
}

/** Widget de nota rápida: nota, voz o lista. No muestra nada de lo que has escrito. */
class Widget : AppWidgetProvider() {
    override fun onUpdate(c: Context, m: AppWidgetManager, ids: IntArray) = pintar(c)
    companion object {
        fun pintar(c: Context) {
            val m = AppWidgetManager.getInstance(c) ?: return; val quien = ComponentName(c, Widget::class.java)
            if (m.getAppWidgetIds(quien).isEmpty()) return
            val v = RemoteViews(c.packageName, R.layout.widget); val t = Estilo.esTerminal(c); val ac = if (t) Estilo.acento(c) else 0xFF0E7490.toInt()
            v.setImageViewResource(R.id.fondo, if (t) R.drawable.w_fondo_t else R.drawable.w_fondo_p); v.setInt(R.id.fondo, "setColorFilter", Estilo.fondo(c))
            v.setViewVisibility(R.id.borde, if (t) View.VISIBLE else View.GONE); v.setInt(R.id.borde, "setColorFilter", ac)
            for ((n, x) in listOf(Triple(R.id.bNota, R.id.iNota, R.id.tNota) to "nota", Triple(R.id.bVoz, R.id.iVoz, R.id.tVoz) to "voz", Triple(R.id.bLista, R.id.iLista, R.id.tLista) to "lista").withIndex()) {
                v.setInt(x.first.second, "setColorFilter", ac); v.setTextColor(x.first.third, if (t) 0xFFE3EFE7.toInt() else 0xFF14213D.toInt())
                v.setTextViewText(x.first.third, if (t) x.second else x.second.replaceFirstChar { it.uppercase() }); v.setOnClickPendingIntent(x.first.first, Rapida.intento(c, x.second, 20 + n))
            }
            m.updateAppWidget(quien, v)
        }
    }
}
