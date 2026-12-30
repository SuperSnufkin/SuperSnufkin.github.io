package org.supersnufkin.pachigrabadora

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import android.os.Build
import android.os.IBinder
import android.os.PowerManager

/** Reproduce una grabación; sigue sonando con la pantalla apagada. */
class Reproductor : Service() {
    private var foco: AudioFocusRequest? = null
    private val am by lazy { getSystemService(AudioManager::class.java) }
    private val ruido = object : BroadcastReceiver() { override fun onReceive(c: Context?, i: Intent?) = pausar() }
    private val atributos = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()

    override fun onBind(i: Intent?): IBinder? = null
    override fun onCreate() { super.onCreate(); registerReceiver(ruido, IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY)) }

    override fun onStartCommand(i: Intent?, f: Int, s: Int): Int {
        when (i?.action) {
            TOCAR -> tocar(i.getStringExtra("id") ?: "", i.getStringExtra("n") ?: "")
            ALTERNAR -> if (sonando) pausar() else seguir()
            CERRAR -> cerrar()
        }
        if (mp == null) cerrar()
        return START_NOT_STICKY
    }

    private fun tocar(ident: String, n: String) {
        soltar(); id = ident; nombre = n; aviso()
        val p = MediaPlayer()
        try {
            p.setAudioAttributes(atributos); p.setWakeMode(this, PowerManager.PARTIAL_WAKE_LOCK)
            p.setDataSource(this, Almacen.uri(ident)); p.prepare()
            p.setOnCompletionListener { cerrar() }
            p.setOnErrorListener { _, _, _ -> error = "No se pudo reproducir"; cerrar(); true }
            mp = p; seguir()
        } catch (e: Exception) { p.release(); mp = null; id = null; error = "No se pudo reproducir. Quizá el archivo ya no está." }
    }

    private fun seguir() {
        val p = mp ?: return
        val r = foco ?: AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(atributos)
            .setOnAudioFocusChangeListener { c -> if (c == AudioManager.AUDIOFOCUS_LOSS || c == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) pausar() }.build().also { foco = it }
        if (am.requestAudioFocus(r) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED) { error = "Otra app está usando el sonido"; return }
        p.start(); aplicarVelocidad(); sonando = true; aviso()
    }

    private fun pausar() { val p = mp ?: return; if (sonando) { try { p.pause() } catch (e: Exception) {}; sonando = false; aviso() } }

    private fun soltar() { mp?.let { p -> mp = null; try { p.release() } catch (e: Exception) {} }; sonando = false }

    private fun cerrar() { soltar(); id = null; foco?.let { am.abandonAudioFocusRequest(it) }; stopForeground(STOP_FOREGROUND_REMOVE); stopSelf() }

    override fun onDestroy() { unregisterReceiver(ruido); soltar(); id = null; super.onDestroy() }

    private fun aviso() {
        getSystemService(NotificationManager::class.java).createNotificationChannel(NotificationChannel("tocar", "Reproduciendo", NotificationManager.IMPORTANCE_LOW))
        val ac = { t: String, a: String -> Notification.Action.Builder(null as android.graphics.drawable.Icon?, t, PendingIntent.getService(this, a.hashCode(), Intent(this, Reproductor::class.java).setAction(a), PendingIntent.FLAG_IMMUTABLE)).build() }
        val n = Notification.Builder(this, "tocar").setSmallIcon(R.drawable.ic_aviso).setContentTitle(nombre).setContentText(if (sonando) "Reproduciendo" else "En pausa")
            .setOnlyAlertOnce(true).setContentIntent(PendingIntent.getActivity(this, 0, Intent(this, Principal::class.java), PendingIntent.FLAG_IMMUTABLE))
            .addAction(ac(if (sonando) "Pausa" else "Seguir", ALTERNAR)).addAction(ac("Cerrar", CERRAR)).build()
        if (Build.VERSION.SDK_INT >= 29) startForeground(2, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK) else startForeground(2, n)
    }

    companion object {
        const val TOCAR = "tocar"; const val ALTERNAR = "alternar"; const val CERRAR = "cerrar"
        @Volatile private var mp: MediaPlayer? = null
        @Volatile var id: String? = null
        @Volatile var nombre = ""
        @Volatile var sonando = false
        @Volatile var error: String? = null
        @Volatile var velocidad = 1f
        fun posicion() = try { mp?.currentPosition ?: 0 } catch (e: Exception) { 0 }
        fun duracion() = try { mp?.duration ?: 0 } catch (e: Exception) { 0 }
        fun ir(ms: Int) { try { mp?.seekTo(ms.toLong().coerceIn(0L, duracion().toLong()), MediaPlayer.SEEK_CLOSEST) } catch (e: Exception) {} }
        fun aplicarVelocidad() { try { mp?.let { if (it.isPlaying) it.playbackParams = it.playbackParams.setSpeed(velocidad) } } catch (e: Exception) {} }
    }
}
