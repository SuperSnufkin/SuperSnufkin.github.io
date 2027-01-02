package com.supersnufkin.pachicut

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.opengl.EGLSurface
import android.view.Surface
import java.nio.ByteBuffer

/** Reproduce la mezcla y sirve de reloj para el video. */
class Altavoz(private val m: Medios) {
    private var pista: AudioTrack? = null
    private var hilo: Thread? = null
    @Volatile private var vive = false
    @Volatile var mezcla: Mezclador? = null
    private var ini = 0L
    private var ultT = 0L
    private var ultN = 0L
    fun arranca(us: Long, mz: Mezclador) {
        para(); mezcla = mz; ini = us
        val min = AudioTrack.getMinBufferSize(HZ, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_FLOAT)
        val t = AudioTrack.Builder().setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build())
            .setAudioFormat(AudioFormat.Builder().setSampleRate(HZ).setEncoding(AudioFormat.ENCODING_PCM_FLOAT).setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).build()).setBufferSizeInBytes(Math.max(min, 8 * HZ / 8)).setTransferMode(AudioTrack.MODE_STREAM).build()
        pista = t; vive = true; ultT = 0; ultN = 0
        val h = Thread({
            android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_AUDIO)
            val b = FloatArray(2048); var c = us * HZ / 1000000
            try { while (vive) { mezcla?.mezcla(c, 1024, b); if (t.write(b, 0, 2048, AudioTrack.WRITE_BLOCKING) < 0) break; c += 1024 } } catch (x: Throwable) { Registro.anota("Audio", x) }
        }, "mezcla")
        hilo = h; h.start(); t.play()
    }
    fun reloj(): Long {
        val t = pista ?: return ini; val n = t.playbackHeadPosition.toLong() and 0xffffffffL; val a = System.nanoTime()
        if (n != ultN || ultT == 0L) { ultN = n; ultT = a }
        val extra = if (n == 0L) 0L else Math.min(60000L, (a - ultT) / 1000)
        return ini + n * 1000000 / HZ + extra
    }
    fun para() { vive = false; val t = pista; pista = null; if (t != null) { try { t.pause(); t.flush() } catch (x: Exception) { }; try { hilo?.join(400) } catch (x: Exception) { }; t.release() }; hilo = null }
}

/** Hilo de la vista previa. */
class Motor(private val ctx: Context, private val m: Medios) : Thread("motor") {
    private val mon = Object()
    private val alta = Altavoz(m)
    private var sup: Surface? = null
    private var supNueva = false
    private var sw = 0
    private var sh = 0
    private var salir = false
    private var sucio = false
    private var suelta = false
    @Volatile var toca = false
    @Volatile var pos = 0L
    @Volatile private var p: Proyecto? = null
    private val fuentes = HashMap<String, Fuente>()
    private val usos = HashMap<String, Long>()
    private var ultReloj = 0L
    var alAcabar: (() -> Unit)? = null

    fun proyecto(q: Proyecto) = synchronized(mon) { p = q; if (toca) alta.mezcla = Mezclador(q, m); sucio = true; mon.notifyAll() }
    fun superficie(s: Surface?, w: Int, h: Int) = synchronized(mon) { sup = s; sw = w; sh = h; supNueva = true; sucio = true; mon.notifyAll(); if (s == null) { var n = 0; while (supNueva && isAlive && n++ < 20) mon.wait(100) } }
    fun ve(us: Long) = synchronized(mon) { pos = us; if (toca) { val q = p; if (q != null) alta.arranca(us, Mezclador(q, m)); ultReloj = us }; sucio = true; mon.notifyAll() }
    fun reproduce() = synchronized(mon) { val q = p; if (q != null && !toca && q.dur > 0) { if (pos >= q.dur - 50000) pos = 0; alta.arranca(pos, Mezclador(q, m)); ultReloj = pos; toca = true; mon.notifyAll() } }
    fun pausa() = synchronized(mon) { if (toca) { toca = false; alta.para(); sucio = true; mon.notifyAll() } }
    /** Libera los decodificadores, por ejemplo antes de exportar. */
    fun descansa() { pausa(); synchronized(mon) { suelta = true; sucio = true; mon.notifyAll() } }
    fun refresca() = synchronized(mon) { sucio = true; mon.notifyAll() }
    fun acaba() { synchronized(mon) { salir = true; mon.notifyAll() }; alta.para() }

    override fun run() {
        var egl: Egl? = null; var win: EGLSurface? = null; var r: Render? = null
        try {
            egl = Egl(); r = Render(RecursosAndroid(ctx)); var reint = 0
            while (true) {
                var q: Proyecto?; var t: Long; var ex: Boolean; var w: Int; var h: Int
                synchronized(mon) {
                    while (!salir && !sucio && !toca && !supNueva) mon.wait()
                    if (salir) return
                    if (supNueva) { win?.let { egl.quita(it) }; win = null; val s = sup; if (s != null && s.isValid) try { win = egl.ventana(s); egl.usa(win) } catch (x: Exception) { Registro.anota("Superficie", x) }; supNueva = false; mon.notifyAll() }
                    if (suelta) { for (f in fuentes.values) f.suelta(); fuentes.clear(); suelta = false; sucio = false; }
                    q = p; w = sw; h = sh; ex = !toca; sucio = false
                    if (toca) { pos = Math.max(ultReloj, alta.reloj()); ultReloj = pos }
                    t = pos
                }
                val pr = q; val v = win
                if (pr == null || v == null) { if (toca) sleep(10); continue }
                if (toca && t >= pr.dur) { pausa(); pos = pr.dur; alAcabar?.invoke(); continue }
                val tt = Math.min(t, Math.max(0, pr.dur - 1000))
                val k = Math.min(1f, 1280f / Math.max(w, h)); val cw = Math.max(2, (w * k).toInt()); val ch = Math.max(2, (h * k).toInt())
                val e = pr.ancho / pr.alto.toFloat(); var lw = cw; var lh = Math.round(cw / e); if (lh > ch) { lh = ch; lw = Math.round(ch * e) }
                val a = System.nanoTime()
                prepara(pr, tt)
                var falta = false
                try {
                    r.dibuja(pr, tt, Math.max(2, lw), Math.max(2, lh), 0, w, h) { c -> val f = fuente(c); if (!f.cuadro(limita(c, c.fuente(tt)), ex)) falta = true; f }
                    if (!egl.muestra(v)) synchronized(mon) { supNueva = true }
                } catch (x: IllegalStateException) { Registro.anota("Dibujo", x); sleep(200) }
                // Un video que aún se abre: se intenta otra vez.
                if (falta && ex && reint < 8) { reint++; sleep(60); refresca() } else if (!falta) reint = 0
                val d = (System.nanoTime() - a) / 1000000; if (toca && d < 7) sleep(7 - d)
            }
        } catch (x: Throwable) { Registro.anota("Motor de vista previa", x) }
        finally { try { for (f in fuentes.values) f.suelta(); r?.olvida(); win?.let { egl?.quita(it) }; egl?.cierra() } catch (x: Throwable) { } }
    }
    private fun limita(c: Clip, s: Long) = s.coerceIn(0L, Math.max(0L, c.sal - 1000))
    private fun origen(c: Clip): String { if (c.imagen) return c.src; val l = m.ligera(c.src); return if (l.exists()) l.path else c.src }
    private fun fuente(c: Clip): Fuente {
        val o = origen(c); val k = c.id + "|" + o; usos[k] = System.nanoTime()
        return fuentes.getOrPut(k) { if (c.imagen) FuenteImagen(ctx, o, 2048) else FuenteVideo(ctx, o, limita(c, c.fuente(Math.max(pos, c.ini)))) }
    }
    /** Abre por adelantado lo que viene y cierra lo que ya no se usa. */
    private fun prepara(p: Proyecto, t: Long) {
        val cerca = HashSet<String>()
        for (l in arrayOf(p.clips, p.capas)) for (c in l) if (t < c.fin + 200000 && t > c.ini - 1500000) {
            cerca.add(c.id + "|" + origen(c)); if (t < c.ini) { val f = fuente(c); if (toca) f.cuadro(limita(c, c.fuente(c.ini)), false) }
        }
        if (fuentes.size > cerca.size) { val i = fuentes.entries.iterator(); while (i.hasNext()) { val e = i.next(); if (e.key !in cerca && (System.nanoTime() - (usos[e.key] ?: 0L) > 1500000000L || fuentes.size > 6)) { e.value.suelta(); i.remove() } } }
    }
}
