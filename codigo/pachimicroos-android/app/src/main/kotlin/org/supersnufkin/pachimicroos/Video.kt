package org.supersnufkin.pachimicroos

import android.content.Context
import android.graphics.Bitmap
import android.net.Uri
import android.view.PixelCopy
import android.view.SurfaceView
import android.view.View
import android.widget.FrameLayout
import androidx.annotation.OptIn
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.TrackSelectionOverride
import androidx.media3.common.Tracks
import androidx.media3.common.VideoSize
import androidx.media3.common.text.CueGroup
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultDataSource
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.DefaultRenderersFactory
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import org.json.JSONObject

/** Videos del teléfono, de archivo o de internet, con subtítulos y ventana flotante. */
@OptIn(UnstableApi::class)
object Video {
    private val c get() = Pachi.app
    private var p: ExoPlayer? = null; private var caja: Caja? = null; private var tam = VideoSize(16, 9); private var llena = false; private var fuente: JSONObject? = null; private var subs = ArrayList<MediaItem.SubtitleConfiguration>()
    fun medida() = (if (tam.width > 0) (tam.width * tam.pixelWidthHeightRatio).toInt() else 16) to maxOf(1, if (tam.height > 0) tam.height else 9)

    /** Mantiene la proporción del video dentro del hueco. */
    private class Caja(x: Context) : FrameLayout(x) { val s = SurfaceView(x).also { addView(it, LayoutParams(-1, -1, android.view.Gravity.CENTER)) }
        override fun onMeasure(a: Int, b: Int) { val w = MeasureSpec.getSize(a); val h = MeasureSpec.getSize(b); val (vw, vh) = medida(); val k = if (llena) maxOf(w / vw.toFloat(), h / vh.toFloat()) else minOf(w / vw.toFloat(), h / vh.toFloat()); val l = s.layoutParams; l.width = (vw * k).toInt(); l.height = (vh * k).toInt(); super.onMeasure(a, b) } }
    fun vista(x: Context): View = Caja(x).also { caja = it; p?.setVideoSurfaceView(it.s) }

    private fun cuenta(x: JSONObject = jo()) { val q = p ?: return; Pachi.evento("video", x.put("t", q.currentPosition / 1000.0).put("d", if (q.duration > 0) q.duration / 1000.0 else 0.0).put("toca", q.playWhenReady && q.playbackState != Player.STATE_ENDED).put("vel", q.playbackParameters.speed.toDouble()).put("rep", q.repeatMode != Player.REPEAT_MODE_OFF)) }
    private val tic = object : Runnable { override fun run() { cuenta(); if (p?.isPlaying == true) Pachi.ui.postDelayed(this, 400) } }
    private val oido = object : Player.Listener {
        override fun onIsPlayingChanged(v: Boolean) { Pachi.ui.removeCallbacks(tic); tic.run() }
        override fun onPlaybackStateChanged(s: Int) { if (s == Player.STATE_ENDED) cuenta(jo("fin" to true)) else if (s == Player.STATE_READY) { pistas(); cuenta() } }
        override fun onVideoSizeChanged(v: VideoSize) { if (v.width > 0) { tam = v; caja?.requestLayout() } }
        override fun onCues(g: CueGroup) { cuenta(jo("txt" to g.cues.mapNotNull { it.text?.toString() }.joinToString("\n"))) }
        override fun onTracksChanged(t: Tracks) = pistas()
        override fun onPlayerError(e: PlaybackException) { Pachi.evento("video", jo("mal" to if (e.errorCode in 2000..2999) "No se pudo abrir el video" else "Este teléfono no puede reproducir ese video")) }
    }
    private fun grupos(t: Int) = p?.currentTracks?.groups.orEmpty().filter { it.type == t && it.isSupported }
    private fun nombre(g: Tracks.Group, i: Int): String { val f = g.getTrackFormat(0); return f.label ?: f.language?.let { java.util.Locale.forLanguageTag(it).getDisplayLanguage(Pachi.ES).replaceFirstChar { x -> x.uppercase() } } ?: "Pista ${i + 1}" }
    private fun pistas() { val s = grupos(C.TRACK_TYPE_TEXT); cuenta(jo("subs" to ja(s.mapIndexed { i, g -> nombre(g, i) }), "sub" to s.indexOfFirst { it.isSelected }, "pistas" to ja(grupos(C.TRACK_TYPE_AUDIO).mapIndexed { i, g -> nombre(g, i) }))) }
    private fun elige(t: Int, i: Int) { val q = p ?: return; val g = grupos(t).getOrNull(i); q.trackSelectionParameters = q.trackSelectionParameters.buildUpon().setTrackTypeDisabled(t, g == null).apply { clearOverridesOfType(t); if (g != null) setOverrideForType(TrackSelectionOverride(g.mediaTrackGroup, 0)) }.build() }

    private fun uri(a: JSONObject): Uri = when { a.txt("id") != null -> Fotos.uri(a.getLong("id"), true); a.txt("url") != null -> Uri.parse(a.getString("url")); a.txt("uri") != null -> Uri.parse(a.getString("uri")); a.txt("tmp") != null -> Uri.fromFile(Datos.tmpDe(a.getString("tmp"))); else -> Uri.fromFile(Archiva.de(a.getString("r"))) }
    private fun item(a: JSONObject) = MediaItem.Builder().setUri(uri(a)).setSubtitleConfigurations(subs).apply { if (a.optString("url").contains(".m3u8")) setMimeType(MimeTypes.APPLICATION_M3U8) }.build()
    private fun sub(u: Uri, n: String) = MediaItem.SubtitleConfiguration.Builder(u).setMimeType(when (n.substringAfterLast('.').lowercase()) { "vtt" -> MimeTypes.TEXT_VTT; "ass", "ssa" -> MimeTypes.TEXT_SSA; else -> MimeTypes.APPLICATION_SUBRIP }).setLabel(n.substringBeforeLast('.').takeLast(30)).setSelectionFlags(C.SELECTION_FLAG_DEFAULT).build()

    fun haz(pa: Principal, a: JSONObject, bien: (Any?) -> Unit) {
        val q = p
        when (val o = a.getString("o")) {
            "abre" -> { cierra(); Musica.p?.pause(); fuente = a; subs.clear(); llena = false
                // un .srt con el mismo nombre se pone solo
                if (a.has("r")) { val f = Archiva.de(a.getString("r")); for (e in listOf("srt", "vtt", "ass")) { val s = java.io.File(f.parentFile, f.nameWithoutExtension + ".$e"); if (s.canRead()) { subs += sub(Uri.fromFile(s), s.name); break } } }
                p = ExoPlayer.Builder(c, DefaultRenderersFactory(c).setEnableDecoderFallback(true)).setMediaSourceFactory(DefaultMediaSourceFactory(DefaultDataSource.Factory(c, DefaultHttpDataSource.Factory().setAllowCrossProtocolRedirects(true)))).setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(), true).setHandleAudioBecomingNoisy(true).build().also { x -> x.addListener(oido); caja?.let { x.setVideoSurfaceView(it.s) }; x.setMediaItem(item(a), (a.optDouble("en", 0.0) * 1000).toLong()); x.prepare(); x.play() } }
            "cierra" -> cierra()
            "pausa" -> q?.let { if (a.has("v")) it.playWhenReady = a.optInt("v") != 0 else if (it.playbackState == Player.STATE_ENDED) { it.seekTo(0); it.play() } else it.playWhenReady = !it.playWhenReady }
            "ir" -> q?.seekTo((a.getDouble("s") * 1000).toLong())
            "salta" -> q?.let { it.seekTo((it.currentPosition + a.getLong("s") * 1000).coerceIn(0, if (it.duration > 0) it.duration else Long.MAX_VALUE)); cuenta() }
            "vel" -> q?.setPlaybackSpeed(a.getDouble("v").toFloat())
            "rep" -> q?.let { it.repeatMode = if (it.repeatMode == Player.REPEAT_MODE_OFF) Player.REPEAT_MODE_ONE else Player.REPEAT_MODE_OFF; cuenta() }
            "llena" -> { llena = !llena; caja?.requestLayout() }
            "sub" -> elige(C.TRACK_TYPE_TEXT, a.getInt("i"))
            "pista" -> elige(C.TRACK_TYPE_AUDIO, a.getInt("i"))
            "sub_pon" -> q?.let { val u = Uri.parse(a.getString("uri")); subs += sub(u, a.optString("n", "subtítulos.srt")); val t = it.currentPosition; it.setMediaItem(item(fuente!!), t); it.trackSelectionParameters = it.trackSelectionParameters.buildUpon().setTrackTypeDisabled(C.TRACK_TYPE_TEXT, false).clearOverridesOfType(C.TRACK_TYPE_TEXT).build(); it.prepare() }
            "luz" -> { val w = pa.window.attributes.screenBrightness.let { if (it < 0) .5f else it }; val v = (w + a.getDouble("d").toFloat() * 1.3f).coerceIn(.02f, 1f); pa.brillo(v); return bien(v.toDouble()) }
            "vol" -> { val m = pa.getSystemService(android.media.AudioManager::class.java); val t = m.getStreamMaxVolume(3); vol = ((if (vol < 0 || Math.round(vol * t) != m.getStreamVolume(3)) m.getStreamVolume(3) / t.toFloat() else vol) + a.getDouble("d").toFloat() * 1.3f).coerceIn(0f, 1f); m.setStreamVolume(3, Math.round(vol * t), 0); return bien(vol.toDouble()) }
            "pip" -> pa.pip()
            "cuadro" -> { val s = caja?.s ?: falla("No hay video"); val (w, h) = tam.width to tam.height; val b = Bitmap.createBitmap(maxOf(w, 2), maxOf(h, 2), Bitmap.Config.ARGB_8888)
                PixelCopy.request(s, b, { r -> Pachi.fondo.execute { if (r == PixelCopy.SUCCESS) { Fotos.guardaImagen(Fotos.jpeg(b, 95), "cuadro ${System.currentTimeMillis() / 1000}.jpg"); bien(1) } else bien(0) } }, Pachi.ui); return }
            else -> falla("orden desconocida: $o")
        }
        bien(1)
    }
    private var vol = -1f
    /** Al salir de la app se detiene, salvo en ventana flotante. */
    fun fondo() { p?.pause() }
    fun cierra() { Pachi.ui.removeCallbacks(tic); p?.release(); p = null; tam = VideoSize(16, 9); Pachi.pantalla?.brillo(-1f) }
}
