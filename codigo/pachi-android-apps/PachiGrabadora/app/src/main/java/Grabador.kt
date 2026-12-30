package org.supersnufkin.pachigrabadora

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.SystemClock
import android.service.quicksettings.TileService
import java.io.File
import java.io.RandomAccessFile
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Formas de grabar que se pueden elegir en Opciones. */
enum class Calidad(val ext: String, val mime: String) { VOZ("m4a", "audio/mp4"), ALTA("m4a", "audio/mp4"), WAV("wav", "audio/x-wav") }

interface Motor { fun empezar(); fun pausar(); fun seguir(); fun terminar(); fun nivel(): Int }

class MotorAac(c: Context, archivo: File, alta: Boolean, private val falla: () -> Unit) : Motor {
    private val r = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(c) else @Suppress("DEPRECATION") MediaRecorder()
    init {
        r.setAudioSource(MediaRecorder.AudioSource.MIC)
        r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
        r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
        r.setAudioSamplingRate(if (alta) 48000 else 44100)
        r.setAudioChannels(if (alta) 2 else 1)
        r.setAudioEncodingBitRate(if (alta) 192000 else 64000)
        r.setOutputFile(archivo.path)
        r.setOnErrorListener { _, _, _ -> falla() }
        r.setOnInfoListener { _, q, _ -> if (q == MediaRecorder.MEDIA_RECORDER_INFO_MAX_FILESIZE_REACHED) falla() }
    }
    override fun empezar() { try { r.prepare(); r.start() } catch (e: Exception) { r.release(); throw e } }
    override fun pausar() = r.pause()
    override fun seguir() = r.resume()
    override fun terminar() { try { r.stop() } finally { r.release() } }
    override fun nivel() = r.maxAmplitude
}

class MotorWav(private val archivo: File, private val falla: () -> Unit) : Motor {
    private val hz = 48000
    @Volatile private var vivo = false
    @Volatile private var quieto = false
    @Volatile private var pico = 0
    private var hilo: Thread? = null
    private lateinit var ar: AudioRecord

    @SuppressLint("MissingPermission")
    override fun empezar() {
        val min = AudioRecord.getMinBufferSize(hz, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        ar = AudioRecord(MediaRecorder.AudioSource.MIC, hz, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(min, 9600) * 4)
        if (ar.state != AudioRecord.STATE_INITIALIZED) { ar.release(); throw IllegalStateException("micrófono ocupado") }
        ar.startRecording(); vivo = true
        hilo = Thread { escribir() }.apply { priority = Thread.MAX_PRIORITY; start() }
    }

    private fun escribir() {
        var mal = false
        try {
            RandomAccessFile(archivo, "rw").use { f ->
                f.setLength(0); f.write(cabecera(0, hz)); val b = ByteArray(9600); var total = 0L; var marca = 0L
                while (vivo) {
                    val n = ar.read(b, 0, b.size)
                    if (n < 0) { mal = true; break }
                    if (quieto || n == 0) continue
                    var p = 0; var i = 0
                    while (i + 1 < n) { val v = Math.abs((b[i + 1].toInt() shl 8) or (b[i].toInt() and 255)); if (v > p) p = v; i += 2 }
                    if (p > pico) pico = p
                    f.write(b, 0, n); total += n
                    // La cabecera se actualiza cada pocos segundos: si el teléfono se apaga, el audio sirve.
                    if (total - marca > hz * 2L * 5) { marca = total; f.seek(0); f.write(cabecera(total, hz)); f.seek(44 + total) }
                    if (total > 4_200_000_000L) { mal = true; break }
                }
                f.seek(0); f.write(cabecera(total, hz))
            }
        } catch (e: Exception) { mal = true }
        if (mal && vivo) falla()
    }
    override fun pausar() { quieto = true }
    override fun seguir() { quieto = false }
    override fun terminar() { vivo = false; hilo?.join(3000); try { ar.stop() } catch (e: Exception) {}; ar.release() }
    override fun nivel(): Int { val p = pico; pico = 0; return p }

    companion object {
        fun cabecera(datos: Long, hz: Int): ByteArray {
            val b = java.nio.ByteBuffer.allocate(44).order(java.nio.ByteOrder.LITTLE_ENDIAN)
            b.put("RIFF".toByteArray()).putInt((datos + 36).toInt()).put("WAVEfmt ".toByteArray()).putInt(16)
            b.putShort(1).putShort(1).putInt(hz).putInt(hz * 2).putShort(2).putShort(16).put("data".toByteArray()).putInt(datos.toInt())
            return b.array()
        }
        /** Arregla la cabecera de un WAV que quedó a medias. */
        fun reparar(f: File): Boolean {
            val datos = (f.length() - 44) / 2 * 2
            if (datos < 9600) return false
            RandomAccessFile(f, "rw").use { it.seek(0); it.write(cabecera(datos, 48000)) }
            return true
        }
    }
}

/** Graba en primer plano: siempre hay un aviso visible mientras el micrófono está abierto. */
class Grabador : Service() {
    private val principal = Handler(Looper.getMainLooper())

    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(i: Intent?, flags: Int, id: Int): Int {
        when (i?.action) {
            INICIAR -> iniciar()
            PAUSA -> if (estado == GRABANDO) try { motor?.pausar(); acumulado += SystemClock.elapsedRealtime() - desde; estado = PAUSADO; refrescar() } catch (e: Exception) { terminar(true) }
            SEGUIR -> if (estado == PAUSADO) try { motor?.seguir(); desde = SystemClock.elapsedRealtime(); estado = GRABANDO; refrescar() } catch (e: Exception) { terminar(true) }
            GUARDAR -> terminar(true)
            DESCARTAR -> terminar(false)
        }
        if (estado == NADA) stopSelf()
        return START_NOT_STICKY
    }

    private fun iniciar() {
        if (estado != NADA) { ponerAviso(); return }
        val calidad = Ajustes.calidad(this)
        acumulado = 0; desde = SystemClock.elapsedRealtime()
        try {
            ponerAviso()
            val dir = Almacen.temporales(this)
            if (dir.usableSpace < 30_000_000L) throw IllegalStateException("Queda muy poco espacio en el teléfono")
            val f = File(dir, "${System.currentTimeMillis()}.${calidad.ext}")
            enUso = f.name
            val falla = Runnable { if (archivo == f) terminar(true) }
            val alFallar: () -> Unit = { principal.post(falla) }
            val m = if (calidad == Calidad.WAV) MotorWav(f, alFallar) else MotorAac(this, f, calidad == Calidad.ALTA, alFallar)
            archivo = f; m.empezar(); motor = m
            desde = SystemClock.elapsedRealtime(); estado = GRABANDO
            refrescar()
        } catch (e: Exception) {
            archivo?.delete(); archivo = null; enUso = null; motor = null; estado = NADA
            ultimoError = if (e is IllegalStateException && e.message?.startsWith("Queda") == true) e.message else "No se pudo abrir el micrófono. Quizá otra app lo está usando."
            stopForeground(STOP_FOREGROUND_REMOVE)
        }
    }

    private fun terminar(guardar: Boolean) {
        val f = archivo; val m = motor
        if (f == null || m == null) return
        synchronized(candado) { motor = null }
        val corta = transcurrido() < 700
        archivo = null; estado = GUARDANDO; refrescar()
        val contexto = applicationContext
        Thread {
            val bien = try { m.terminar(); true } catch (e: Exception) { false }
            var uri: String? = null
            if (guardar && (bien || f.extension == "wav")) uri = Almacen.guardar(contexto, f)
            if (uri != null || !guardar) f.delete()
            principal.post {
                if (guardar) { if (uri != null) ultimoGuardado = uri else ultimoError = if (corta) "La grabación fue demasiado corta" else "No se pudo guardar. Se intentará de nuevo al abrir la app." }
                if (guardar && uri == null && corta) f.delete()
                enUso = null; estado = NADA; refrescar(); stopForeground(STOP_FOREGROUND_REMOVE); stopSelf()
            }
        }.start()
    }

    override fun onDestroy() {
        // Si el sistema cierra el servicio, lo grabado hasta aquí se guarda.
        if (archivo != null) terminar(true)
        super.onDestroy()
    }

    private fun refrescar() {
        if (estado == GRABANDO || estado == PAUSADO) ponerAviso()
        Widget.pintar(this)
        try { TileService.requestListeningState(this, ComponentName(this, Azulejo::class.java)) } catch (e: Exception) {}
    }

    private fun ponerAviso() {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel("grabar", "Grabando", NotificationManager.IMPORTANCE_LOW).apply { setSound(null, null) })
        val pausado = estado == PAUSADO
        val b = Notification.Builder(this, "grabar").setSmallIcon(R.drawable.ic_aviso)
            .setContentTitle(if (pausado) "Grabación en pausa" else "Grabando").setContentText("Toca para abrir")
            .setOngoing(true).setOnlyAlertOnce(true).setVisibility(Notification.VISIBILITY_PUBLIC)
            .setColor(if (org.supersnufkin.pachi.comun.Estilo.esTerminal(this)) 0xFF2C7A4B.toInt() else 0xFFC2410C.toInt())
            .setContentIntent(PendingIntent.getActivity(this, 0, Intent(this, Principal::class.java), PendingIntent.FLAG_IMMUTABLE))
            .setUsesChronometer(!pausado).setShowWhen(!pausado).setWhen(System.currentTimeMillis() - transcurrido())
            .addAction(accion(if (pausado) "Seguir" else "Pausa", if (pausado) SEGUIR else PAUSA)).addAction(accion("Guardar", GUARDAR))
        if (Build.VERSION.SDK_INT >= 31) b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE)
        if (Build.VERSION.SDK_INT >= 30) startForeground(1, b.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE) else startForeground(1, b.build())
    }

    private fun accion(t: String, a: String) = Notification.Action.Builder(null as android.graphics.drawable.Icon?, t, PendingIntent.getService(this, a.hashCode(), orden(this, a), PendingIntent.FLAG_IMMUTABLE)).build()

    companion object {
        const val NADA = 0; const val GRABANDO = 1; const val PAUSADO = 2; const val GUARDANDO = 3
        const val INICIAR = "iniciar"; const val PAUSA = "pausa"; const val SEGUIR = "seguir"; const val GUARDAR = "guardar"; const val DESCARTAR = "descartar"
        @Volatile var estado = NADA
        @Volatile private var motor: Motor? = null
        @Volatile private var archivo: File? = null
        @Volatile var enUso: String? = null
        @Volatile private var acumulado = 0L
        @Volatile private var desde = 0L
        @Volatile var ultimoError: String? = null
        @Volatile var ultimoGuardado: String? = null
        private val candado = Any()

        fun orden(c: Context, a: String): Intent = Intent(c, Grabador::class.java).setAction(a)
        fun transcurrido() = acumulado + if (estado == GRABANDO) SystemClock.elapsedRealtime() - desde else 0L
        fun nivel(): Int = synchronized(candado) { try { if (estado == GRABANDO) motor?.nivel() ?: 0 else 0 } catch (e: Exception) { 0 } }
        fun activo() = estado == GRABANDO || estado == PAUSADO
    }
}

object Ajustes {
    private fun p(c: Context) = c.getSharedPreferences("grabadora", Context.MODE_PRIVATE)
    fun calidad(c: Context) = try { Calidad.valueOf(p(c).getString("calidad", "ALTA")!!) } catch (e: Exception) { Calidad.ALTA }
    fun ponerCalidad(c: Context, q: String) = p(c).edit().putString("calidad", Calidad.valueOf(q).name).apply()
}

object Fechas {
    fun nombre(ms: Long): String = "Grabación " + SimpleDateFormat("yyyy-MM-dd HH.mm.ss", Locale.US).format(Date(ms))
    fun mes(ms: Long): String = SimpleDateFormat("yyyy-MM", Locale.US).format(Date(ms))
}
