package org.supersnufkin.pachimusicplayer

import android.app.Application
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
import android.graphics.Bitmap
import android.graphics.drawable.Icon
import android.media.AudioManager
import android.media.MediaMetadata
import android.media.session.MediaSession
import android.media.session.PlaybackState
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.view.KeyEvent
import org.supersnufkin.pachi.comun.Estilo
import java.util.concurrent.Executors

class App : Application() {
    val motor by lazy { Motor(this) }
    val letras by lazy { Letras(this) }
    override fun onCreate() { super.onCreate(); Estilo.ocupado = { motor.suena } }
}

/** Mantiene la música sonando con el teléfono bloqueado y muestra los controles en el aviso y en la pantalla de bloqueo. */
class Musica : Service() {
    private val m get() = (application as App).motor
    private lateinit var s: MediaSession
    private val h = Handler(Looper.getMainLooper()); private val hilo = Executors.newSingleThreadExecutor()
    private var arte: Bitmap? = null; private var arteDe = -1L; private var visto = ""
    private val ruido = object : BroadcastReceiver() { override fun onReceive(c: Context?, i: Intent?) { if (m.suena) m.pausar() } } // se desconectaron los audífonos
    private val irse = Runnable { if (!m.suena) stopSelf() }

    override fun onBind(i: Intent?): IBinder? = null
    override fun onCreate() {
        super.onCreate(); getSystemService(NotificationManager::class.java).createNotificationChannel(NotificationChannel("musica", "Reproducción", NotificationManager.IMPORTANCE_LOW).apply { setShowBadge(false) })
        s = MediaSession(this, "PachiMusicPlayer"); s.setSessionActivity(abrir())
        s.setMediaButtonReceiver(PendingIntent.getBroadcast(this, 3, Intent(Intent.ACTION_MEDIA_BUTTON).setClass(this, Boton::class.java), if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0))
        s.setCallback(object : MediaSession.Callback() {
            override fun onPlay() = m.tocar(); override fun onPause() = m.pausar(); override fun onStop() = m.pausar()
            override fun onSkipToNext() = m.siguiente(); override fun onSkipToPrevious() = m.anterior(); override fun onSeekTo(p: Long) = m.buscar(p.toInt())
        }, h)
        s.isActive = true; registerReceiver(ruido, IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY)); m.alCambiar = { pintar() }
    }
    override fun onStartCommand(i: Intent?, f: Int, id: Int): Int {
        try { val n = aviso(); if (Build.VERSION.SDK_INT >= 29) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK) else startForeground(1, n) } catch (e: Exception) { stopSelf(); return START_NOT_STICKY }
        when (i?.action) { ANT -> m.anterior(); SIG -> m.siguiente(); ALT -> m.alternar(); PLAY -> if (!m.suena) m.tocar() }
        if (m.cola.actual == null) stopSelf() else pintar(); return START_NOT_STICKY
    }
    private fun abrir() = PendingIntent.getActivity(this, 0, Intent(this, Principal::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)
    private fun orden(a: String, n: Int) = PendingIntent.getForegroundService(this, n, Intent(this, Musica::class.java).setAction(a), PendingIntent.FLAG_IMMUTABLE)

    private fun pintar() {
        val x = m.cola.actual ?: run { stopSelf(); return }
        s.setPlaybackState(PlaybackState.Builder().setActions(PlaybackState.ACTION_PLAY or PlaybackState.ACTION_PAUSE or PlaybackState.ACTION_PLAY_PAUSE or PlaybackState.ACTION_SKIP_TO_NEXT or PlaybackState.ACTION_SKIP_TO_PREVIOUS or PlaybackState.ACTION_SEEK_TO or PlaybackState.ACTION_STOP).setState(if (m.suena) PlaybackState.STATE_PLAYING else PlaybackState.STATE_PAUSED, m.pos.toLong(), if (m.suena) 1f else 0f).build())
        if (arteDe != x.ai) { arteDe = x.ai; arte = null; hilo.execute { val b = Biblioteca.imagen(this, x.ai, x.id, 512); h.post { if (arteDe == x.ai && b != null) { arte = b; visto = ""; pintar() } } } }
        val v = "${x.u} ${m.suena} ${m.dur} ${arte != null} ${Estilo.acento(this)}"; if (v != visto) {
            visto = v; s.setMetadata(MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE, x.t).putString(MediaMetadata.METADATA_KEY_ARTIST, x.a).putString(MediaMetadata.METADATA_KEY_ALBUM, x.al).putLong(MediaMetadata.METADATA_KEY_DURATION, m.dur.toLong()).putBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART, arte).build())
            getSystemService(NotificationManager::class.java).notify(1, aviso())
        }
        h.removeCallbacks(irse); if (!m.suena) h.postDelayed(irse, 600_000) // diez minutos en pausa y se va
    }
    private fun aviso(): Notification {
        val x = m.cola.actual; fun b(i: Int, t: String, p: PendingIntent) = Notification.Action.Builder(Icon.createWithResource(this, i), t, p).build()
        return Notification.Builder(this, "musica").setSmallIcon(R.drawable.ic_aviso).setContentTitle(x?.t ?: "PachiMusicPlayer").setContentText(x?.a ?: "").setSubText(x?.al).setLargeIcon(arte).setContentIntent(abrir()).setVisibility(Notification.VISIBILITY_PUBLIC).setShowWhen(false).setOngoing(m.suena).setColor(if (Estilo.esTerminal(this)) Estilo.acento(this) else 0xFF4D7C0F.toInt())
            .addAction(b(R.drawable.m_ant, "Anterior", orden(ANT, 11))).addAction(if (m.suena) b(R.drawable.m_pausa, "Pausar", orden(ALT, 12)) else b(R.drawable.m_play, "Tocar", orden(ALT, 12))).addAction(b(R.drawable.m_sig, "Siguiente", orden(SIG, 13)))
            .setStyle(Notification.MediaStyle().setMediaSession(s.sessionToken).setShowActionsInCompactView(0, 1, 2)).build()
    }
    override fun onTaskRemoved(i: Intent?) { if (!m.suena) stopSelf() }
    override fun onDestroy() { h.removeCallbacksAndMessages(null); m.alCambiar = null; if (m.suena) m.pausar(); m.descansar(); try { unregisterReceiver(ruido) } catch (e: Exception) {}; s.isActive = false; s.release(); hilo.shutdown(); stopForeground(true); super.onDestroy() }

    companion object { const val ANT = "ant"; const val SIG = "sig"; const val ALT = "alt"; const val PLAY = "play" }
}

/** El botón de los audífonos cuando la app ya se había cerrado. */
class Boton : BroadcastReceiver() {
    override fun onReceive(c: Context, i: Intent) {
        @Suppress("DEPRECATION") val k = i.getParcelableExtra<KeyEvent>(Intent.EXTRA_KEY_EVENT) ?: return; if (k.action != KeyEvent.ACTION_DOWN) return
        val a = when (k.keyCode) { KeyEvent.KEYCODE_MEDIA_PLAY -> Musica.PLAY; KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE, KeyEvent.KEYCODE_HEADSETHOOK -> Musica.ALT; KeyEvent.KEYCODE_MEDIA_NEXT -> Musica.SIG; KeyEvent.KEYCODE_MEDIA_PREVIOUS -> Musica.ANT; else -> return }
        if ((c.applicationContext as App).motor.cola.actual != null) try { c.startForegroundService(Intent(c, Musica::class.java).setAction(a)) } catch (e: Exception) {}
    }
}
