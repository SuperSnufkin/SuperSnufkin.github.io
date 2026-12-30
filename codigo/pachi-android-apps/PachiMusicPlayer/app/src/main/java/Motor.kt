package org.supersnufkin.pachimusicplayer

import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import android.media.audiofx.Equalizer
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

/** Toca la cola. Vive mientras vive la app; el servicio solo la mantiene despierta. Todo ocurre en el hilo principal. */
class Motor(private val c: Context) {
    val cola = Cola()
    var alCambiar: (() -> Unit)? = null
    var mensaje: String? = null
    private val h = Handler(Looper.getMainLooper()); private val disco = Executors.newSingleThreadExecutor()
    private val am = c.getSystemService(AudioManager::class.java); private val sesion = am.generateAudioSessionId()
    private val p = c.getSharedPreferences("motor", Context.MODE_PRIVATE); private val fCola = File(c.filesDir, "cola.json")
    private var mp: MediaPlayer? = null; private var listo = false
    private var sig: MediaPlayer? = null; private var sigU = 0L; private var sigListo = false
    /** El usuario quiere que suene, aunque todavía se esté abriendo la canción. */
    var suena = false; private set
    private var posGuardada = p.getInt("pos", 0)
    private var fallas = 0; private var volver = false; private var guardada = -1; private var tics = 0
    /** Temporizador: 0 apagado, -1 al terminar la canción, o el momento en que se apaga. */
    var dormir = 0L; private set
    private var eq: Equalizer? = null; private var eqFalla = false
    var eqOn = p.getBoolean("eq", false); private set
    var eqDb = (p.getString("eqdb", null) ?: "0,0,0,0,0").split(',').map { it.toFloatOrNull() ?: 0f }; private set

    private val at = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build()
    private val foco = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(at).setOnAudioFocusChangeListener({ q ->
        when (q) {
            AudioManager.AUDIOFOCUS_LOSS -> { volver = false; pausar() }
            AudioManager.AUDIOFOCUS_LOSS_TRANSIENT -> if (suena) { pausar(false); volver = true } // una llamada: sigue al colgar
            AudioManager.AUDIOFOCUS_GAIN -> if (volver) { volver = false; tocar() }
        }
    }, h).build()

    init { try { if (fCola.exists()) cola.leer(JSONObject(android.util.AtomicFile(fCola).readFully().toString(Charsets.UTF_8))) } catch (e: Exception) {}; guardada = cola.version }

    val pos: Int get() = try { if (listo) mp!!.currentPosition else posGuardada } catch (e: Exception) { posGuardada }
    val dur: Int get() = try { if (listo) mp!!.duration.takeIf { it > 0 } ?: cola.actual?.d?.toInt() ?: 0 else cola.actual?.d?.toInt() ?: 0 } catch (e: Exception) { 0 }

    private fun crear(x: Pista, alEstar: (MediaPlayer) -> Unit): MediaPlayer = MediaPlayer().also { m ->
        m.setAudioAttributes(at); m.setAudioSessionId(sesion); m.setWakeMode(c, PowerManager.PARTIAL_WAKE_LOCK)
        m.setOnPreparedListener { alEstar(it) }; m.setOnCompletionListener { if (it === mp) termino() }
        m.setOnErrorListener { q, _, _ -> if (q === mp) fallo() else if (q === sig) soltarSig(); true }
        try { m.setDataSource(c, Biblioteca.uri(x.id)); m.prepareAsync() } catch (e: Exception) { h.post { if (m === mp) fallo() else if (m === sig) soltarSig() } }
    }
    private fun cargar(desde: Int) {
        soltar(); val x = cola.actual ?: run { suena = false; cambio(); return }; posGuardada = desde
        mp = crear(x) { m -> if (m === mp) { listo = true; fallas = 0; if (desde > 0 && desde < m.duration - 1500) m.seekTo(desde); m.isLooping = cola.repetir == Cola.UNA && dormir != -1L; if (suena) arrancar(); prepararSig(); cambio() } }
        cambio()
    }
    private fun arrancar() { ecualizar(); mp?.setVolume(1f, 1f); mp?.start(); h.removeCallbacks(tic); h.postDelayed(tic, 1000) }
    private fun soltar() { mp?.release(); mp = null; listo = false; soltarSig() }
    private fun soltarSig() { try { if (listo) mp?.setNextMediaPlayer(null) } catch (e: Exception) {}; sig?.release(); sig = null; sigListo = false }

    /** Deja lista la canción que sigue para que entre sin silencio. */
    private fun prepararSig() {
        soltarSig(); if (!listo || dormir == -1L || cola.repetir == Cola.UNA) return
        val x = cola.lista.getOrNull(cola.queSigue(true)) ?: return; sigU = x.u
        sig = crear(x) { m -> if (m === sig && listo) try { mp?.setNextMediaPlayer(m); sigListo = true } catch (e: Exception) { soltarSig() } }
    }
    private fun termino() {
        if (dormir == -1L) { dormir = 0; suena = false; val k = cola.queSigue(true); if (k >= 0) cola.ir(k); cargar(0); am.abandonAudioFocusRequest(foco); return }
        val s = sig
        if (s != null && sigListo && cola.lista.getOrNull(cola.queSigue(true))?.u == sigU) { mp?.release(); mp = s; sig = null; sigListo = false; listo = true; posGuardada = 0; cola.irA(sigU); prepararSig(); cambio(); return }
        val k = cola.queSigue(true); if (k >= 0) { cola.ir(k); cargar(0) } else { suena = false; cola.ir(0); cargar(0); am.abandonAudioFocusRequest(foco) }
    }
    private fun fallo() {
        val x = cola.actual; mensaje = "No se pudo abrir «${x?.t ?: ""}»"; fallas++; listo = false
        val k = cola.queSigue(false); if (!suena || k < 0 || fallas >= minOf(10, cola.lista.size)) { if (suena && fallas > 1) mensaje = "No se pudieron abrir varias canciones seguidas"; fallas = 0; suena = false; soltar(); posGuardada = 0; cambio(); return }
        cola.ir(k); cargar(0)
    }

    fun poner(l: List<Pista>, desde: Int, azar: Boolean) { if (l.isEmpty()) return; cola.poner(l, desde, azar); suena = false; posGuardada = 0; soltar(); tocar() }
    fun tocar() {
        if (cola.actual == null) return; volver = false
        if (am.requestAudioFocus(foco) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED) { mensaje = "Otra app está usando el sonido"; cambio(); return }
        suena = true; if (listo) arrancar() else if (mp == null) cargar(posGuardada)
        try { c.startForegroundService(Intent(c, Musica::class.java)) } catch (e: Exception) {}
        cambio()
    }
    fun pausar(soltarFoco: Boolean = true) { volver = false; suena = false; h.removeCallbacks(tic); posGuardada = pos; try { if (listo) mp?.pause() } catch (e: Exception) {}; if (soltarFoco) am.abandonAudioFocusRequest(foco); guardar(); cambio() }
    fun alternar() = if (suena) pausar() else tocar()
    fun siguiente() { val k = cola.queSigue(false).let { if (it < 0) 0 else it }; if (cola.ir(k)) cargar(0) }
    fun anterior() { if (pos > 4000) { buscar(0); return }; if (cola.ir(cola.anterior())) cargar(0) }
    fun irA(u: Long) { if (cola.irA(u)) { posGuardada = 0; soltar(); tocar() } }
    fun buscar(ms: Int) { posGuardada = ms.coerceAtLeast(0); try { if (listo) mp?.seekTo(posGuardada) } catch (e: Exception) {}; cambio() }
    fun aleatorio() { cola.ponerAleatorio(!cola.aleatorio); prepararSig(); cambio() }
    fun repetir() { cola.repetir = when (cola.repetir) { Cola.TODO -> Cola.UNA; Cola.UNA -> Cola.NO; else -> Cola.TODO }; lazo(); guardarCola(); cambio() }
    private fun lazo() { try { if (listo) mp?.isLooping = cola.repetir == Cola.UNA && dormir != -1L } catch (e: Exception) {}; prepararSig() }
    /** Después de reordenar, agregar o quitar. */
    fun colaCambio(eraActual: Boolean = false) { if (eraActual) { if (cola.actual == null) { suena = false; soltar(); posGuardada = 0; am.abandonAudioFocusRequest(foco) } else cargar(0) } else prepararSig(); cambio() }

    fun ponerDormir(min: Int) { dormir = if (min < 0) -1 else if (min == 0) 0 else SystemClock.elapsedRealtime() + min * 60_000L; try { if (listo) mp?.setVolume(1f, 1f) } catch (e: Exception) {}; lazo(); cambio() }
    private val tic = object : Runnable {
        override fun run() {
            if (!suena) return
            if (++tics % 5 == 0) guardar()
            if (dormir > 0) { val r = dormir - SystemClock.elapsedRealtime(); if (r <= 0) { dormir = 0; pausar(); mensaje = "Se apagó el temporizador. Buenas noches."; return }; if (r < 15_000) try { val v = r / 15_000f; if (listo) mp?.setVolume(v, v) } catch (e: Exception) {} }
            h.postDelayed(this, 1000)
        }
    }

    // ---------- ecualizador ----------
    private val FREC = floatArrayOf(60f, 230f, 910f, 3600f, 14000f)
    val eqSirve: Boolean get() = !eqFalla
    private fun ecualizar() {
        if (!eqOn) { try { eq?.enabled = false } catch (e: Exception) {}; return }
        try {
            val e = eq ?: Equalizer(0, sesion).also { eq = it }; val r = e.bandLevelRange
            for (b in 0 until e.numberOfBands) e.setBandLevel(b.toShort(), (ganancia(e.getCenterFreq(b.toShort()) / 1000f) * 100).toInt().coerceIn(r[0].toInt(), r[1].toInt()).toShort())
            e.enabled = true; eqFalla = false
        } catch (x: Exception) { eqFalla = true; eq?.release(); eq = null }
    }
    private fun ganancia(f: Float): Float { if (f <= FREC[0]) return eqDb[0]; for (i in 1..4) if (f <= FREC[i]) { val k = (Math.log((f / FREC[i - 1]).toDouble()) / Math.log((FREC[i] / FREC[i - 1]).toDouble())).toFloat(); return eqDb[i - 1] + (eqDb[i] - eqDb[i - 1]) * k }; return eqDb[4] }
    fun ponerEq(on: Boolean, db: List<Float>) { eqOn = on; if (db.size == 5) eqDb = db.map { it.coerceIn(-12f, 12f) }; p.edit().putBoolean("eq", on).putString("eqdb", eqDb.joinToString(",")).apply(); ecualizar() }

    // ---------- recordar ----------
    private fun cambio() { if (guardada != cola.version) guardarCola(); alCambiar?.invoke() }
    fun guardar() { p.edit().putInt("pos", pos).apply() }
    private fun guardarCola() {
        guardada = cola.version; guardar(); val j = cola.json()
        disco.execute { val a = android.util.AtomicFile(fCola); val s = try { a.startWrite() } catch (e: Exception) { return@execute }; try { s.write(j.toString().toByteArray()); a.finishWrite(s) } catch (e: Exception) { a.failWrite(s) } }
    }
    /** Libera el sonido después de un rato en pausa, sin olvidar dónde iba. */
    fun descansar() { if (suena) return; posGuardada = pos; guardar(); soltar(); eq?.release(); eq = null; am.abandonAudioFocusRequest(foco) }

    fun estado(): JSONObject {
        val x = cola.actual; val j = JSONObject().put("s", suena).put("p", pos).put("d", dur).put("az", cola.aleatorio).put("r", cola.repetir).put("vc", cola.version).put("i", cola.i).put("n", cola.lista.size).put("do", if (dormir > 0) maxOf(1, dormir - SystemClock.elapsedRealtime()) else dormir)
        if (x != null) j.put("x", x.json()); mensaje?.let { j.put("m", it); mensaje = null }; return j
    }
    fun ecualizador(): JSONObject = JSONObject().put("on", eqOn).put("db", JSONArray(eqDb.map { it.toDouble() })).put("sirve", eqSirve)
}
