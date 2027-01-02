package com.supersnufkin.pachicut

import android.content.Context
import android.graphics.*
import android.media.MediaCodec
import android.media.MediaCodecList
import android.media.MediaExtractor
import android.media.MediaFormat
import android.net.Uri
import android.opengl.GLES30 as G
import android.opengl.GLUtils
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.view.Surface
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder

fun abreExtractor(c: Context, src: String): MediaExtractor {
    val e = MediaExtractor()
    try { if (src.startsWith("/")) e.setDataSource(src) else e.setDataSource(c, Uri.parse(src), null) } catch (x: Exception) { e.release(); throw x }
    return e
}
fun pista(e: MediaExtractor, tipo: String): Int { for (i in 0 until e.trackCount) if ((e.getTrackFormat(i).getString(MediaFormat.KEY_MIME) ?: "").startsWith(tipo)) return i; return -1 }
fun MediaFormat.n(k: String, d: Int): Int = if (containsKey(k)) try { getInteger(k) } catch (x: Exception) { try { getFloat(k).toInt() } catch (y: Exception) { d } } else d

/** Decodifica un video sobre una textura externa. Se crea en el hilo de GL y abre el códec en otro. */
class FuenteVideo(private val ctx: Context, private val src: String, private val desde: Long) : Fuente() {
    private val st: SurfaceTexture
    private val sup: Surface
    private var ex: MediaExtractor? = null
    private var co: MediaCodec? = null
    @Volatile private var abierta = false
    @Volatile var error: String? = null
    @Volatile private var muerta = false
    private val llego = Object()
    private var hay = 0
    private val info = MediaCodec.BufferInfo()
    private var pend = -1
    private var pendT = 0L
    private var ult = -1L
    private var finIn = false
    private var finOut = false
    private var metido = false
    private val abre: Thread

    init {
        oes = true
        val t = IntArray(1); G.glGenTextures(1, t, 0); tex = t[0]
        G.glBindTexture(0x8D65, tex)
        G.glTexParameteri(0x8D65, G.GL_TEXTURE_MIN_FILTER, G.GL_LINEAR); G.glTexParameteri(0x8D65, G.GL_TEXTURE_MAG_FILTER, G.GL_LINEAR)
        G.glTexParameteri(0x8D65, G.GL_TEXTURE_WRAP_S, G.GL_CLAMP_TO_EDGE); G.glTexParameteri(0x8D65, G.GL_TEXTURE_WRAP_T, G.GL_CLAMP_TO_EDGE)
        st = SurfaceTexture(tex); sup = Surface(st)
        st.setOnFrameAvailableListener({ synchronized(llego) { hay++; llego.notifyAll() } }, avisos())
        abre = Thread({ prepara() }, "abre-video"); abre.start()
    }
    private fun prepara() {
        try {
            val e = abreExtractor(ctx, src); ex = e
            val i = pista(e, "video/"); check(i >= 0) { "sin video" }
            val f = e.getTrackFormat(i); e.selectTrack(i)
            w = f.n(MediaFormat.KEY_WIDTH, 0); h = f.n(MediaFormat.KEY_HEIGHT, 0); giro = f.n(MediaFormat.KEY_ROTATION, 0)
            // El giro lo aplica el motor, no el decodificador.
            f.setInteger(MediaFormat.KEY_ROTATION, 0)
            f.setInteger(MediaFormat.KEY_PRIORITY, 0)
            if (Build.VERSION.SDK_INT >= 31) { val tr = f.n(MediaFormat.KEY_COLOR_TRANSFER, 0); if (tr == 6 || tr == 7) f.setInteger("color-transfer-request", 3) }
            e.seekTo(desde, MediaExtractor.SEEK_TO_PREVIOUS_SYNC)
            val m = f.getString(MediaFormat.KEY_MIME)!!
            var c = MediaCodec.createDecoderByType(m)
            try { c.configure(f, sup, null, 0); c.start() } catch (x: Exception) {
                // Otro decodificador (por software) si el principal no pudo.
                c.release()
                val otro = MediaCodecList(MediaCodecList.ALL_CODECS).codecInfos.firstOrNull { !it.isEncoder && it.isSoftwareOnly && it.supportedTypes.any { q -> q.equals(m, true) } } ?: throw x
                c = MediaCodec.createByCodecName(otro.name); c.configure(f, sup, null, 0); c.start()
            }
            synchronized(this) { if (muerta) { c.release(); e.release() } else { co = c; abierta = true } }
        } catch (x: Throwable) { error = x.message ?: x.toString(); Registro.anota("No se pudo abrir $src", x) }
    }

    override fun cuadro(us: Long, exacto: Boolean): Boolean {
        if (exacto && !abierta && error == null) try { abre.join(6000) } catch (x: InterruptedException) { }
        if (!abierta) return false
        val c = co ?: return false; val e = ex ?: return false; val meta = us
        try {
            if (metido && (meta < ult - 1000 || (ult >= 0 && meta > ult + 2500000 && !finOut) || (finOut && meta < ult - 1000))) salta(e, c, meta)
            if (!metido && pend < 0) e.seekTo(Math.max(0, meta), MediaExtractor.SEEK_TO_PREVIOUS_SYNC)
            val limite = System.nanoTime() + (if (exacto) 4000000000L else 0L)
            while (true) {
                if (pend >= 0 && pendT > meta) { if (ult >= 0) return true; pinta(c); return true }
                mete(e, c)
                if (finOut) { if (pend >= 0) pinta(c); return true }
                val i = c.dequeueOutputBuffer(info, if (exacto) 8000L else 0L)
                if (i >= 0) {
                    val fin = info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0
                    if (info.size == 0 && fin) { c.releaseOutputBuffer(i, false); finOut = true; continue }
                    // Siempre hay un cuadro adelantado: el anterior se pinta sólo si es el último que cabe.
                    if (pend >= 0) { if (info.presentationTimeUs > meta) pinta(c) else { c.releaseOutputBuffer(pend, false); pend = -1 } }
                    pend = i; pendT = info.presentationTimeUs; if (fin) finOut = true
                } else if (i == MediaCodec.INFO_TRY_AGAIN_LATER) {
                    if (!exacto) { if (pend >= 0) pinta(c); return lista }
                    if (System.nanoTime() > limite) { Registro.anota("Tardó el cuadro $meta de $src"); return lista }
                }
            }
        } catch (x: Exception) { if (error == null) Registro.anota("Decodificador de $src", x); error = x.toString(); abierta = false; return false }
    }
    private fun salta(e: MediaExtractor, c: MediaCodec, t: Long) {
        // Si el destino está adelante en el mismo grupo, se llega decodificando.
        if (pend >= 0) { c.releaseOutputBuffer(pend, false); pend = -1 }
        c.flush(); e.seekTo(Math.max(0, t), MediaExtractor.SEEK_TO_PREVIOUS_SYNC); ult = -1; finIn = false; finOut = false; metido = false
    }
    private fun mete(e: MediaExtractor, c: MediaCodec) {
        while (!finIn) {
            val i = c.dequeueInputBuffer(0); if (i < 0) return
            val b = c.getInputBuffer(i)!!; val n = e.readSampleData(b, 0); metido = true
            if (n < 0) { c.queueInputBuffer(i, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); finIn = true }
            else { c.queueInputBuffer(i, 0, n, e.sampleTime, 0); e.advance() }
        }
    }
    private fun pinta(c: MediaCodec) {
        val i = pend; pend = -1
        synchronized(llego) { hay = 0 }
        c.releaseOutputBuffer(i, true); ult = pendT
        synchronized(llego) { val f = System.currentTimeMillis() + 600; while (hay == 0) { val q = f - System.currentTimeMillis(); if (q <= 0) break; llego.wait(q) } }
        st.updateTexImage(); st.getTransformMatrix(stm); lista = true
    }
    override fun suelta() {
        synchronized(this) { muerta = true }
        val c = co; val e = ex; val espera = abre
        co = null; ex = null; abierta = false
        Thread({
            try { espera.join(3000) } catch (x: Exception) { }
            try { c?.stop() } catch (x: Exception) { }
            try { c?.release() } catch (x: Exception) { }
            try { e?.release() } catch (x: Exception) { }
            sup.release(); st.release()
        }, "cierra-video").start()
        G.glDeleteTextures(1, intArrayOf(tex), 0)
    }
    companion object {
        private var hilo: HandlerThread? = null
        @Synchronized private fun avisos(): Handler { var h = hilo; if (h == null) { h = HandlerThread("cuadros"); h.start(); hilo = h }; return Handler(h.looper) }
    }
}

class FuenteImagen(private val ctx: Context, private val src: String, private val lado: Int) : Fuente() {
    @Volatile private var bmp: Bitmap? = null
    @Volatile private var falla = false
    private val carga = Thread({ try { bmp = Imagenes.lee(ctx, src, lado) } catch (x: Throwable) { falla = true; Registro.anota("Imagen $src", x) } }, "abre-foto").also { it.start() }
    override fun cuadro(us: Long, exacto: Boolean): Boolean {
        if (lista) return true
        if (exacto && !falla) carga.join(8000)
        val b = bmp ?: return false
        val t = IntArray(1); G.glGenTextures(1, t, 0); tex = t[0]; G.glBindTexture(G.GL_TEXTURE_2D, tex)
        G.glTexParameteri(G.GL_TEXTURE_2D, G.GL_TEXTURE_MIN_FILTER, 0x2703); G.glTexParameteri(G.GL_TEXTURE_2D, G.GL_TEXTURE_MAG_FILTER, G.GL_LINEAR)
        G.glTexParameteri(G.GL_TEXTURE_2D, G.GL_TEXTURE_WRAP_S, G.GL_CLAMP_TO_EDGE); G.glTexParameteri(G.GL_TEXTURE_2D, G.GL_TEXTURE_WRAP_T, G.GL_CLAMP_TO_EDGE)
        GLUtils.texImage2D(G.GL_TEXTURE_2D, 0, b, 0); G.glGenerateMipmap(G.GL_TEXTURE_2D)
        w = b.width; h = b.height; b.recycle(); bmp = null; lista = true; return true
    }
    override fun suelta() { if (tex != 0) G.glDeleteTextures(1, intArrayOf(tex), 0) }
}

object Imagenes {
    fun lee(c: Context, src: String, lado: Int): Bitmap {
        val s = if (src.startsWith("/")) ImageDecoder.createSource(File(src)) else ImageDecoder.createSource(c.contentResolver, Uri.parse(src))
        return ImageDecoder.decodeBitmap(s) { d, i, _ ->
            d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE; d.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB))
            val m = maxOf(i.size.width, i.size.height); if (m > lado) { val k = lado / m.toFloat(); d.setTargetSize(maxOf(1, (i.size.width * k).toInt()), maxOf(1, (i.size.height * k).toInt())) }
        }
    }
}

/** Lee archivos de la app, LUT y dibuja los rótulos con las tipografías. */
class RecursosAndroid(private val c: Context) : Recursos {
    private val tipos = HashMap<String, Typeface>()
    override fun texto(archivo: String): String = c.assets.open("cut/$archivo").use { it.readBytes().toString(Charsets.UTF_8) }
    override fun lut(nombre: String): Pair<Int, FloatArray>? = try { File(File(File(c.filesDir, "cut"), "luts"), nombre).bufferedReader().use { Render.cube(it.lineSequence()) } } catch (x: Exception) { Registro.anota("LUT $nombre", x); null }
    private fun tipo(n: String): Typeface = tipos.getOrPut(n) {
        try { val f = File(File(File(c.filesDir, "cut"), "tipos"), n); if (f.exists()) Typeface.createFromFile(f) else Typeface.createFromAsset(c.assets, "cut/fonts/$n") } catch (x: Exception) { Registro.anota("Tipografía $n", x); Typeface.DEFAULT_BOLD }
    }
    override fun rotulo(t: Texto, ancho: Int, alto: Int, visibles: Int): Mapa? {
        val e = minOf(ancho, alto) / 1080f; val p = Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG); p.typeface = tipo(t.fuente)
        try { p.fontVariationSettings = "'wght' 700" } catch (x: Exception) { }
        p.textSize = t.tam * 1.6f * e; p.letterSpacing = t.espacio / 100f
        val s = if (t.mayus) t.texto.uppercase() else t.texto; val max = ancho * t.ancho / 100f; val ls = ArrayList<String>()
        for (l in s.split("\n")) { var a = ""; for (w in l.split(" ")) { val b = if (a.isEmpty()) w else "$a $w"; if (a.isNotEmpty() && p.measureText(b) > max) { ls.add(a); a = w } else a = b }; ls.add(a) }
        val m = p.fontMetrics; val lh = (m.descent - m.ascent) * 1.02f; val tw = ls.maxOf { p.measureText(it) }
        val bw = t.bordeAncho * e * (if (t.borde.isEmpty()) 0f else 1f); val r = t.sombra / 100f * p.textSize * 0.22f; val mx = p.textSize * (if (t.fondo.isEmpty()) 0.1f else 0.35f) + bw + r * 2; val my = p.textSize * (if (t.fondo.isEmpty()) 0.1f else 0.16f) + bw + r * 2
        val W = Math.ceil((tw + mx * 2).toDouble()).toInt().coerceIn(1, 4096); val H = Math.ceil((lh * ls.size + my * 2).toDouble()).toInt().coerceIn(1, 4096)
        val b = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888); val g = Canvas(b)
        if (t.fondo.isNotEmpty()) { val q = Paint(Paint.ANTI_ALIAS_FLAG); q.color = col(t.fondo); val z = p.textSize * 0.14f; g.drawRoundRect(r * 2, r * 2, W - r * 2, H - r * 2, z, z, q) }
        var resto = visibles; var y = my - m.ascent
        for (l in ls) {
            val v = l.take(Math.max(0, resto)); resto -= l.length + 1; val lw = p.measureText(l)
            val x = when (t.alinea) { 0 -> mx; 2 -> W - mx - lw; else -> (W - lw) / 2 }
            if (v.isNotEmpty()) {
                if (bw > 0) { p.style = Paint.Style.STROKE; p.strokeWidth = bw * 2; p.strokeJoin = Paint.Join.ROUND; p.color = col(t.borde); if (r > 0) p.setShadowLayer(r, 0f, r * .35f, 0xB0000000.toInt()); g.drawText(v, x, y, p); p.clearShadowLayer(); p.style = Paint.Style.FILL }
                p.color = col(t.color); if (bw <= 0 && r > 0) p.setShadowLayer(r, 0f, r * .35f, 0xB0000000.toInt()); g.drawText(v, x, y, p); p.clearShadowLayer()
            }
            y += lh
        }
        val px = ByteBuffer.allocateDirect(W * H * 4).order(ByteOrder.nativeOrder()); b.copyPixelsToBuffer(px); b.recycle(); px.position(0)
        return Mapa(W, H, px)
    }
    private fun col(s: String): Int = try { Color.parseColor(s) } catch (x: Exception) { Color.WHITE }
}

/** Bitácora corta para poder reportar fallas desde el teléfono. */
object Registro {
    private val l = java.util.ArrayDeque<String>()
    @Synchronized fun anota(s: String, x: Throwable? = null) {
        android.util.Log.w("PachiCut", s, x)
        l.add(java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.US).format(java.util.Date()) + " " + s + (if (x != null) " · " + x + " " + x.stackTrace.take(4).joinToString(" < ") { it.fileName + ":" + it.lineNumber } else ""))
        while (l.size > 120) l.removeFirst()
    }
    @Synchronized fun todo(): String = "PachiCut " + VERSION + "\n" + Build.MANUFACTURER + " " + Build.MODEL + " · Android " + Build.VERSION.RELEASE + "\n" + l.joinToString("\n")
}
const val VERSION = "1.0"
