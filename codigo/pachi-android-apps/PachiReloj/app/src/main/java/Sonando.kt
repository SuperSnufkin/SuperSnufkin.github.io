package org.supersnufkin.pachireloj

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.MediaPlayer
import android.net.Uri
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.VibrationEffect
import android.os.Vibrator
import org.json.JSONObject
import java.io.File
import java.time.ZoneId

object Sonidos {
    val PROPIOS = mapOf("campanas" to R.raw.campanas, "amanecer" to R.raw.amanecer, "terminal" to R.raw.terminal)
    /** Prepara el sonido elegido; si la canción falla, usa las campanas de la app. */
    fun preparar(c: Context, son: String, uso: Int): MediaPlayer? {
        val at = AudioAttributes.Builder().setUsage(uso).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build()
        for (s in arrayOf(son, "campanas")) {
            val p = MediaPlayer()
            try {
                p.setAudioAttributes(at)
                if (s.startsWith("m:")) p.setDataSource(File(Datos.musica(c), File(s.substring(2)).name).path)
                else p.setDataSource(c, Uri.parse("android.resource://${c.packageName}/${PROPIOS[s] ?: R.raw.campanas}"))
                p.isLooping = true; p.prepare(); return p
            } catch (e: Exception) { p.release() }
        }
        return null
    }
}

class Receptor : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        val tipo = i.getStringExtra("tipo")
        if (tipo == null) { Datos.programar(c); return } // reinicio, cambio de hora o actualización
        val id = i.getIntExtra("id", 0)
        when (tipo) {
            "alarma" -> {
                var o: JSONObject? = null
                Datos.cambiar(c) { j -> Datos.de(j.getJSONArray("alarmas"), id)?.let { a -> o = JSONObject(a.toString()); if (a.optLong("sz") == 0L && a.optInt("dias") == 0) a.put("on", false); a.remove("sz") } }
                o?.let { Sonando.empezar(c, "alarma", id, it.optString("nombre"), it.optString("son", "campanas"), it.optBoolean("vib", true), it.optBoolean("sube", true), it.optInt("pos", 10)) }
            }
            "timer" -> {
                var son = "campanas"; var habia = false
                Datos.cambiar(c) { j -> j.optJSONObject("timer")?.let { if (it.optLong("fin") > 0) { habia = true; son = it.optString("son", "campanas"); it.put("fin", 0); it.put("resta", it.optLong("total")) } } }
                c.getSystemService(NotificationManager::class.java).cancel(Avisos.TIMER)
                if (habia) Sonando.empezar(c, "timer", 0, "Terminó el tiempo", son, true, false, 1)
            }
            "aviso" -> {
                var o: JSONObject? = null
                Datos.cambiar(c) { j -> Datos.de(j.getJSONArray("avisos"), id)?.let { a -> if (a.optBoolean("on")) { o = JSONObject(a.toString())
                    val s = Tiempos.aviso(a.getLong("t"), a.optString("rep", "no"), System.currentTimeMillis(), ZoneId.systemDefault())
                    if (s == null) a.put("on", false) else a.put("sig", s) } } }
                o?.let { Avisos.recordatorio(c, id, it.optString("texto")) }
            }
            "mas10" -> { c.getSystemService(NotificationManager::class.java).cancel("aviso", id)
                Datos.cambiar(c) { j -> Datos.de(j.getJSONArray("avisos"), id)?.let { a -> a.put("sig", System.currentTimeMillis() + 600_000); a.put("on", true) } } }
            "hecho" -> c.getSystemService(NotificationManager::class.java).cancel("aviso", id)
            "parar" -> c.stopService(Intent(c, Sonando::class.java))
            "posponer" -> Sonando.posponer(c)
        }
    }
}

object Avisos {
    const val SUENA = 1; const val TIMER = 2; const val PERDIDA = 3
    fun nm(c: Context): NotificationManager = c.getSystemService(NotificationManager::class.java)
    fun canales(c: Context) {
        nm(c).createNotificationChannel(NotificationChannel("suena", "Alarma sonando", NotificationManager.IMPORTANCE_HIGH).apply { setSound(null, null); lockscreenVisibility = Notification.VISIBILITY_PUBLIC; setBypassDnd(true) })
        nm(c).createNotificationChannel(NotificationChannel("avisos", "Recordatorios", NotificationManager.IMPORTANCE_HIGH).apply { enableVibration(true) })
        nm(c).createNotificationChannel(NotificationChannel("timer", "Temporizador en marcha", NotificationManager.IMPORTANCE_LOW))
    }
    fun orden(c: Context, tipo: String, id: Int, t: String): Notification.Action = Notification.Action.Builder(null as android.graphics.drawable.Icon?, t,
        PendingIntent.getBroadcast(c, id, Intent(c, Receptor::class.java).setAction("$tipo.$id").putExtra("tipo", tipo).putExtra("id", id), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)).build()
    fun abrir(c: Context): PendingIntent = PendingIntent.getActivity(c, 0, Intent(c, Principal::class.java), PendingIntent.FLAG_IMMUTABLE)

    fun recordatorio(c: Context, id: Int, texto: String) {
        canales(c)
        nm(c).notify("aviso", id, Notification.Builder(c, "avisos").setSmallIcon(R.drawable.ic_aviso).setContentTitle(texto).setContentText("Recordatorio · ${Datos.hora(c, System.currentTimeMillis())}")
            .setStyle(Notification.BigTextStyle().bigText("Recordatorio · ${Datos.hora(c, System.currentTimeMillis())}")).setCategory(Notification.CATEGORY_REMINDER).setAutoCancel(true)
            .setVisibility(Notification.VISIBILITY_PRIVATE).setContentIntent(abrir(c)).addAction(orden(c, "hecho", id, "Hecho")).addAction(orden(c, "mas10", id, "En 10 minutos")).build())
    }
    fun timer(c: Context, fin: Long) {
        if (fin <= 0) { nm(c).cancel(TIMER); return }
        canales(c)
        nm(c).notify(TIMER, Notification.Builder(c, "timer").setSmallIcon(R.drawable.ic_aviso).setContentTitle("Temporizador").setOngoing(true).setOnlyAlertOnce(true)
            .setUsesChronometer(true).setChronometerCountDown(true).setWhen(fin).setShowWhen(true).setTimeoutAfter(maxOf(1L, fin - System.currentTimeMillis())).setContentIntent(abrir(c)).build())
    }
}

/** Toca la alarma. Sigue en marcha aunque la pantalla esté apagada o la app cerrada. */
class Sonando : Service() {
    private var mp: MediaPlayer? = null
    private val h = Handler(Looper.getMainLooper())
    private var despierto: PowerManager.WakeLock? = null
    private var vol = 1f

    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(i: Intent?, f: Int, s: Int): Int {
        if (i == null) { stopSelf(); return START_NOT_STICKY }
        if (actual != null) { perdida(); callar() }
        val a = JSONObject(i.getStringExtra("j") ?: "{}")
        actual = a
        Avisos.canales(this)
        val lleno = PendingIntent.getActivity(this, 7, Intent(this, Despierta::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_USER_ACTION), PendingIntent.FLAG_IMMUTABLE)
        val timer = a.getString("tipo") == "timer"
        val b = Notification.Builder(this, "suena").setSmallIcon(R.drawable.ic_aviso).setContentTitle(titulo(a)).setContentText(Datos.hora(this, System.currentTimeMillis()))
            .setCategory(Notification.CATEGORY_ALARM).setOngoing(true).setVisibility(Notification.VISIBILITY_PUBLIC).setContentIntent(lleno).setFullScreenIntent(lleno, true)
            .addAction(Avisos.orden(this, "posponer", 0, if (timer) "1 minuto más" else "Posponer ${a.optInt("pos", 10)} min")).addAction(Avisos.orden(this, "parar", 0, "Apagar"))
        startForeground(Avisos.SUENA, b.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
        despierto = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "pachireloj:suena").apply { acquire(12 * 60_000L) }
        val enLlamada = getSystemService(AudioManager::class.java).mode.let { it == AudioManager.MODE_IN_CALL || it == AudioManager.MODE_IN_COMMUNICATION }
        mp = Sonidos.preparar(this, a.optString("son"), AudioAttributes.USAGE_ALARM)
        vol = if (enLlamada) 0.1f else if (a.optBoolean("sube")) 0.08f else 1f
        mp?.setVolume(vol, vol); mp?.start()
        if (!enLlamada && a.optBoolean("sube")) h.postDelayed(subir, 1000)
        if (a.optBoolean("vib", true)) try {
            getSystemService(Vibrator::class.java).vibrate(VibrationEffect.createWaveform(longArrayOf(0, 500, 700), 0), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build())
        } catch (e: Exception) {}
        h.postDelayed({ perdida(); stopSelf() }, 10 * 60_000L)
        return START_NOT_STICKY
    }

    private val subir = object : Runnable { override fun run() { vol = minOf(1f, vol + 0.031f); mp?.setVolume(vol, vol); if (vol < 1f) h.postDelayed(this, 1000) } }

    private fun perdida() {
        val a = actual ?: return
        Avisos.nm(this).notify(Avisos.PERDIDA, Notification.Builder(this, "avisos").setSmallIcon(R.drawable.ic_aviso).setContentTitle("No apagaste: ${titulo(a)}").setContentText("Sonó a las ${Datos.hora(this, a.optLong("t"))}").setAutoCancel(true).setContentIntent(Avisos.abrir(this)).build())
    }
    private fun callar() {
        h.removeCallbacksAndMessages(null); mp?.let { try { it.release() } catch (e: Exception) {} }; mp = null
        try { getSystemService(Vibrator::class.java).cancel() } catch (e: Exception) {}
        despierto?.let { if (it.isHeld) it.release() }; despierto = null
    }
    override fun onDestroy() { callar(); actual = null; alTerminar?.invoke(); stopForeground(STOP_FOREGROUND_REMOVE); super.onDestroy() }

    companion object {
        @Volatile var actual: JSONObject? = null
        var alTerminar: (() -> Unit)? = null
        fun titulo(a: JSONObject) = a.optString("nombre").ifEmpty { "Alarma" }
        fun empezar(c: Context, tipo: String, id: Int, nombre: String, son: String, vib: Boolean, sube: Boolean, pos: Int) {
            val j = JSONObject().put("tipo", tipo).put("id", id).put("nombre", nombre).put("son", son).put("vib", vib).put("sube", sube).put("pos", pos).put("t", System.currentTimeMillis())
            c.startForegroundService(Intent(c, Sonando::class.java).putExtra("j", j.toString()))
        }
        fun posponer(c: Context) {
            val a = actual ?: return; val t = System.currentTimeMillis() + a.optInt("pos", 10) * 60_000L
            if (a.getString("tipo") == "timer") { Datos.cambiar(c) { j -> (j.optJSONObject("timer") ?: JSONObject().also { j.put("timer", it) }).put("fin", t).put("total", 60_000L).put("son", a.optString("son")) }; Avisos.timer(c, t) }
            else if (a.getInt("id") > 0) Datos.cambiar(c) { j -> Datos.de(j.getJSONArray("alarmas"), a.getInt("id"))?.put("sz", t) }
            c.stopService(Intent(c, Sonando::class.java))
        }
    }
}
