package org.supersnufkin.pachimicroos

import android.Manifest
import android.app.PendingIntent
import android.content.ComponentName
import android.content.ContentUris
import android.content.Intent
import android.media.audiofx.BassBoost
import android.media.audiofx.Equalizer
import android.net.Uri
import android.provider.MediaStore
import androidx.annotation.OptIn
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.Metadata
import androidx.media3.common.PlaybackException
import androidx.media3.common.PlaybackParameters
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultDataSource
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.extractor.metadata.icy.IcyInfo
import androidx.media3.session.MediaController
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import androidx.media3.session.SessionToken
import com.google.common.util.concurrent.ListenableFuture
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.ConcurrentHashMap

/** Música, radio y podcasts: un solo reproductor que sigue sonando con la pantalla apagada. */
@OptIn(UnstableApi::class)
object Musica {
    private val c get() = Pachi.app
    private val cr get() = c.contentResolver
    val PERMISOS = listOf(if (api33) Manifest.permission.READ_MEDIA_AUDIO else Manifest.permission.READ_EXTERNAL_STORAGE)
    fun puede() = c.checkSelfPermission(PERMISOS[0]) == 0 || Archiva.puede()
    private val AU = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI
    fun uri(id: Long): Uri = ContentUris.withAppendedId(AU, id)
    private class Cancion(val id: Long, val t: String, val ar: String, val al: String, val alid: Long, val d: Long)
    private val biblio = ConcurrentHashMap<Long, Cancion>()

    fun canciones(): JSONArray {
        if (!puede()) falla("Falta el permiso de música")
        val o = JSONArray(); val cols = mutableListOf("_id", "title", "artist", "album", "duration", "year", "_data", "album_id", "date_added", "track"); if (api30) cols += "genre"
        cr.query(AU, cols.toTypedArray(), "duration>=8000 and is_notification=0 and is_ringtone=0 and is_alarm=0", null, "title collate nocase")?.use { q -> while (q.moveToNext()) {
            val p = q.getString(6).orEmpty(); if (p.contains("/Recordings/") || p.contains("/WhatsApp/") || p.contains("/Grabaciones/")) continue
            val ar = q.getString(2).orEmpty().let { if (it == "<unknown>") "" else it }; val x = Cancion(q.getLong(0), q.getString(1) ?: p.substringAfterLast('/'), ar, q.getString(3).orEmpty(), q.getLong(7), q.getLong(4)); biblio[x.id] = x
            o.put(jo("id" to x.id, "t" to x.t, "ar" to x.ar, "al" to x.al, "d" to x.d / 1000, "an" to q.getInt(5), "g" to (if (api30) q.getString(10).orEmpty() else ""), "ca" to p.substringBeforeLast('/').substringAfterLast('/'), "alid" to x.alid, "p" to q.getInt(9) % 1000)) } }
        return o
    }
    private fun de(id: Long): Cancion? = biblio[id] ?: cr.query(uri(id), arrayOf("title", "artist", "album", "album_id", "duration"), null, null, null)?.use { if (it.moveToFirst()) Cancion(id, it.getString(0).orEmpty(), it.getString(1).orEmpty().let { a -> if (a == "<unknown>") "" else a }, it.getString(2).orEmpty(), it.getLong(3), it.getLong(4)).also { x -> biblio[id] = x } else null }
    fun arte(x: String, z: Int): ByteArray? {
        if (x == "ahora") return arteAhora
        return try { Fotos.jpeg(cr.loadThumbnail(uri(x.toLong()), android.util.Size(z, z), null), 85) } catch (e: Exception) { null }
    }
    @Volatile var arteAhora: ByteArray? = null

    // ---- reproductor (todo en el hilo de la interfaz)
    var p: ExoPlayer? = null; private set
    private var control: ListenableFuture<MediaController>? = null
    private var eq: Equalizer? = null; private var bajo: BassBoost? = null
    private var icy = ""; private var dormir = 0L
    fun crea(): ExoPlayer = p ?: run {
        val http = DefaultHttpDataSource.Factory().setAllowCrossProtocolRedirects(true).setUserAgent("PachiMicroOS/4.0").setConnectTimeoutMs(12000).setReadTimeoutMs(15000)
        ExoPlayer.Builder(c).setMediaSourceFactory(DefaultMediaSourceFactory(DefaultDataSource.Factory(c, http))).setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MUSIC).build(), true).setHandleAudioBecomingNoisy(true).setWakeMode(C.WAKE_MODE_NETWORK).build().also { x ->
            p = x; x.addListener(oido); sonido(x.audioSessionId) } }
    private val oido = object : Player.Listener {
        override fun onEvents(p: Player, e: Player.Events) { if (e.containsAny(Player.EVENT_IS_PLAYING_CHANGED, Player.EVENT_MEDIA_ITEM_TRANSITION, Player.EVENT_PLAYBACK_STATE_CHANGED, Player.EVENT_PLAY_WHEN_READY_CHANGED, Player.EVENT_SHUFFLE_MODE_ENABLED_CHANGED, Player.EVENT_REPEAT_MODE_CHANGED, Player.EVENT_POSITION_DISCONTINUITY)) { cuenta(); Widgets.pinta() } }
        override fun onMediaItemTransition(m: MediaItem?, r: Int) { icy = ""; val id = m?.mediaId?.removePrefix("c:")?.toLongOrNull() ?: return; val l = ids(); val i = l.indexOf(id); val k = l.subList(maxOf(0, i - 50), minOf(l.size, i + 300)); val s = biblio[id]; Pachi.fondo.execute { Datos.guarda("ultima_musica", jo("ids" to ja(k), "id" to id, "t" to s?.t, "ar" to s?.ar).toString()) } }
        override fun onMetadata(m: Metadata) { for (i in 0 until m.length()) (m[i] as? IcyInfo)?.title?.trim()?.let { if (it.isNotEmpty() && it != icy) { icy = it; cuenta(); Widgets.pinta() } } }
        override fun onPlayerError(e: PlaybackException) { Pachi.pantalla?.js("aviso(${JSONObject.quote(if (que() == "r") "Esa estación no contesta" else "No se pudo reproducir")})"); if (que() == "r") p?.stop() else if (p?.hasNextMediaItem() == true) { p?.seekToNextMediaItem(); p?.prepare() } }
        override fun onAudioSessionIdChanged(s: Int) = sonido(s)
    }
    private fun que() = p?.currentMediaItem?.mediaId?.substringBefore(':').orEmpty()
    private fun arranca() { // el servicio vive mientras suena
        if (control == null) control = MediaController.Builder(c, SessionToken(c, ComponentName(c, MusicaServicio::class.java))).buildAsync()
    }
    private fun pon(x: ExoPlayer, l: List<MediaItem>, i: Int = 0) { arranca(); arteAhora = null; x.setMediaItems(l, i, C.TIME_UNSET); x.prepare(); x.play() }
    private fun item(id: Long): MediaItem? = de(id)?.let { s -> MediaItem.Builder().setMediaId("c:$id").setUri(uri(id)).setMediaMetadata(MediaMetadata.Builder().setTitle(s.t).setArtist(s.ar).setAlbumTitle(s.al).setArtworkUri(ContentUris.withAppendedId(Uri.parse("content://media/external/audio/albumart"), s.alid)).build()).build() }
    private fun ids(): List<Long> = p?.let { x -> (0 until x.mediaItemCount).map { x.getMediaItemAt(it).mediaId.removePrefix("c:").toLongOrNull() ?: -1L } } ?: emptyList()

    fun haz(a: JSONObject, bien: (Any?) -> Unit) {
        val x = crea()
        when (a.getString("o")) {
            "lista" -> { val l = a.getJSONArray("ids"); val q = a.optInt("i"); x.shuffleModeEnabled = a.optBoolean("azar") || a.optInt("azar") != 0
                // la consulta de cientos de canciones va aparte para que tocar sea inmediato
                Pachi.fondo.execute { val ms = (0 until l.length()).map { l.getLong(it) }.mapIndexedNotNull { i, id -> item(id)?.let { i to it } }; val k = ms.indexOfFirst { it.first >= q }.coerceAtLeast(0); enUi { if (ms.isNotEmpty()) pon(x, ms.map { it.second }, k); bien(1) } }; return }
            "luego" -> item(a.getLong("id"))?.let { if (x.mediaItemCount == 0) pon(x, listOf(it)) else x.addMediaItem(x.currentMediaItemIndex + 1, it) }
            "final" -> item(a.getLong("id"))?.let { if (x.mediaItemCount == 0) pon(x, listOf(it)) else x.addMediaItem(it) }
            "archivo" -> { val u = if (a.has("uri")) Uri.parse(a.getString("uri")) else Uri.fromFile(Archiva.de(a.getString("r"))); val n = a.optString("n").substringBeforeLast('.'); pon(x, listOf(MediaItem.Builder().setMediaId("a:$u").setUri(u).setMediaMetadata(MediaMetadata.Builder().setTitle(n).build()).build())) }
            "radio" -> radio(a.getString("u"), a.optString("n"), a.optString("s"), a.optString("arte"), a.optInt("pod") != 0)
            "radio_graba" -> return bien(graba())
            "pausa" -> pausa()
            "ant" -> if (x.currentPosition > 4000 || !x.hasPreviousMediaItem()) x.seekTo(0) else x.seekToPreviousMediaItem()
            "sig" -> if (que() != "r") x.seekToNextMediaItem()
            "azar" -> x.shuffleModeEnabled = !x.shuffleModeEnabled
            "rep" -> x.repeatMode = when (x.repeatMode) { Player.REPEAT_MODE_OFF -> Player.REPEAT_MODE_ALL; Player.REPEAT_MODE_ALL -> Player.REPEAT_MODE_ONE; else -> Player.REPEAT_MODE_OFF }
            "ir" -> { x.seekTo((a.getDouble("s") * 1000).toLong()); if (!x.isPlaying && a.optInt("sigue") != 0) x.play() }
            "cola" -> return bien(jo("ids" to ja(ids()), "i" to x.currentMediaItemIndex))
            "quita" -> { val i = a.getInt("i"); if (i in 0 until x.mediaItemCount) x.removeMediaItem(i) }
            "va" -> { val i = a.getInt("i"); if (i in 0 until x.mediaItemCount) { x.seekTo(i, 0); x.play() } }
            "dormir" -> duerme(a.getLong("ms"))
            "eq" -> { val g = Datos.obj("musica_eq"); return bien(jo("b" to (eq?.let { e -> ja((0 until e.numberOfBands).map { b -> jo("f" to e.getCenterFreq(b.toShort()) / 1000, "v" to g.optDouble("b$b", 0.0)) }) } ?: JSONArray()), "bajos" to g.optInt("bajos"), "vel" to x.playbackParameters.speed)) }
            "eq_on" -> { Datos.cambia("musica_eq") { it.put("on", a.optBoolean("v")) }; aplica() }
            "eq_pon" -> { Datos.cambia("musica_eq") { it.put("b${a.getInt("i")}", a.getDouble("v")) }; aplica() }
            "bajos" -> { Datos.cambia("musica_eq") { it.put("bajos", a.getInt("v")) }; aplica() }
            "vel" -> x.playbackParameters = PlaybackParameters(a.getDouble("v").toFloat().coerceIn(.25f, 3f))
        }
        cuenta(); bien(1)
    }
    fun radio(u: String, n: String, s: String, arte: String = "", pod: Boolean = false) {
        val m = MediaMetadata.Builder().setTitle(n).setArtist(s).setStation(n); if (arte.startsWith("http")) m.setArtworkUri(Uri.parse(arte))
        pon(crea(), listOf(MediaItem.Builder().setMediaId((if (pod) "p:" else "r:") + u).setUri(u).apply { if (u.contains(".m3u8")) setMimeType("application/x-mpegURL") }.setMediaMetadata(m.build()).build()))
    }
    fun pausa() { val x = p; if (x == null || x.mediaItemCount == 0) { val u = Datos.obj("ultima_musica"); val l = u.optJSONArray("ids") ?: return; haz(jo("o" to "lista", "ids" to l, "i" to (0 until l.length()).indexOfFirst { l.getLong(it) == u.optLong("id") }.coerceAtLeast(0))) {}; return }
        if (x.isPlaying || x.playWhenReady && x.playbackState == Player.STATE_BUFFERING) { if (que() == "r") x.stop() else x.pause() } else { arranca(); if (x.playbackState == Player.STATE_IDLE || x.playbackState == Player.STATE_ENDED) { if (x.playbackState == Player.STATE_ENDED) x.seekTo(0); x.prepare() }; x.play() } }

    /** Apaga en un rato, bajando la voz en el último medio minuto. */
    fun duerme(ms: Long) { Pachi.ui.removeCallbacks(baja); p?.volume = 1f; dormir = if (ms > 0) System.currentTimeMillis() + ms else 0; if (ms > 0) Pachi.ui.postDelayed(baja, maxOf(0, ms - 30_000)) }
    private val baja: Runnable = object : Runnable { override fun run() { val q = dormir - System.currentTimeMillis(); if (q <= 0) { p?.pause(); if (que() == "r") p?.stop(); p?.volume = 1f; dormir = 0; Datos.guarda("dormir", "0") } else { p?.volume = (q / 30_000f).coerceIn(0f, 1f); Pachi.ui.postDelayed(this, 300) } } }

    private fun sonido(s: Int) { try { eq?.release(); bajo?.release() } catch (e: Exception) {}; eq = null; bajo = null; if (s == 0) return; try { eq = Equalizer(0, s); bajo = BassBoost(0, s) } catch (e: Throwable) {}; aplica() }
    private fun aplica() { val g = Datos.obj("musica_eq"); try { eq?.let { e -> val r = e.bandLevelRange; for (b in 0 until e.numberOfBands) e.setBandLevel(b.toShort(), (g.optDouble("b$b", 0.0) * 100).toInt().coerceIn(r[0].toInt(), r[1].toInt()).toShort()); e.enabled = g.optBoolean("on") }; bajo?.let { val v = g.optInt("bajos"); it.setStrength((v * 10).coerceIn(0, 1000).toShort()); it.enabled = v > 0 } } catch (e: Exception) {} }

    /** Lo que suena ahora, para la interfaz y los widgets. */
    fun estado(): JSONObject? {
        val x = p ?: return null; val m = x.currentMediaItem ?: return null; val k = m.mediaId.substringBefore(':'); val id = m.mediaId.substringAfter(':'); val y = m.mediaMetadata
        return jo("titulo" to (y.title?.toString().orEmpty()), "artista" to (if (k == "r" && icy.isNotEmpty()) icy else x.mediaMetadata.artist?.toString() ?: y.artist?.toString().orEmpty()), "album" to y.albumTitle?.toString(), "id" to if (k == "c") id.toLong() else null, "u" to if (k == "r" || k == "p") id else null, "t" to x.currentPosition / 1000.0, "d" to (if (x.duration > 0) x.duration / 1000.0 else 0.0), "toca" to (x.playWhenReady && x.playbackState != Player.STATE_ENDED && x.playbackState != Player.STATE_IDLE),
            "que" to if (k == "r") "radio" else if (k == "p") "pod" else "musica", "arte" to (if (k == "c") "/arte/$id" else y.artworkUri?.toString()), "azar" to x.shuffleModeEnabled, "rep" to (when (x.repeatMode) { Player.REPEAT_MODE_ONE -> 2; Player.REPEAT_MODE_ALL -> 1; else -> 0 }), "grabando" to (grabador != null))
    }
    /** Lo mismo desde cualquier hilo: el reproductor solo deja que lo lean en el de la interfaz. */
    fun estadoYa(): JSONObject? { if (android.os.Looper.myLooper() == android.os.Looper.getMainLooper()) return estado(); if (p == null) return null
        val f = java.util.concurrent.FutureTask { estado() }; Pachi.ui.post(f); return try { f.get(3, java.util.concurrent.TimeUnit.SECONDS) } catch (e: java.util.concurrent.TimeoutException) { null } }
    private val tic: Runnable = object : Runnable { override fun run() { cuenta() } }
    fun cuenta() = enUi { Pachi.ui.removeCallbacks(tic); val e = estado() ?: return@enUi; Pachi.evento("suena", e); if (p?.isPlaying == true && Pachi.pantalla?.visible == true) Pachi.ui.postDelayed(tic, 500) }

    // ---- grabar la radio: otra conexión a la misma estación, tal cual llega
    @Volatile private var grabador: Thread? = null
    private fun graba(): String {
        grabador?.let { it.interrupt(); grabador = null; cuenta(); return "Guardado en Música, Radio" }
        val m = p?.currentMediaItem ?: return "Primero pon una estación"; val u = m.mediaId.substringAfter(':'); val n = m.mediaMetadata.title?.toString() ?: "Radio"
        if (u.contains(".m3u8")) return "Esta estación no se puede grabar"
        grabador = Thread { val yo = Thread.currentThread(); try {
            val x = URL(u).openConnection() as HttpURLConnection; x.setRequestProperty("User-Agent", "PachiMicroOS/4.0"); x.connectTimeout = 12000; x.readTimeout = 15000; x.instanceFollowRedirects = true
            val t = x.contentType.orEmpty().lowercase(); val e = when { "aac" in t -> "aac"; "ogg" in t || "opus" in t -> "ogg"; "flac" in t -> "flac"; else -> "mp3" }
            val f = "${n.replace(Regex("[/\\\\:*?\"<>|]"), " ").take(60)}, ${java.text.SimpleDateFormat("d MMM H.mm", Pachi.ES).format(java.util.Date())}.$e"
            Fotos.escribeEn(AU, f, Sirve.tipo("a.$e").let { if (e == "aac") "audio/aac" else it }, "Music/Radio") { o -> x.inputStream.use { i -> val b = ByteArray(1 shl 14); while (grabador === yo) { val k = i.read(b); if (k < 0) break; o.write(b, 0, k) } } }
        } catch (e: Exception) { if (grabador === yo) Pachi.pantalla?.js("aviso('Se cortó la grabación')") } finally { if (grabador === yo) grabador = null; cuenta() } }.apply { start() }
        cuenta(); return "Grabando $n"
    }

    fun letra(id: Long): String {
        val q = cr.query(uri(id), arrayOf("_data"), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }
        if (q != null) { val l = File(q.substringBeforeLast('.') + ".lrc"); try { if (l.exists()) return Archiva.deBytes(l.readBytes()) } catch (e: Exception) {} }
        return try { cr.openInputStream(uri(id))!!.use { Etiquetas.letra(it) } } catch (e: Exception) { "" }
    }
    fun comparte(p: Principal, id: Long) = Fotos.envia(p, listOf(uri(id)), "audio/*", de(id)?.t)
    fun soltar() { enUi { control?.let { MediaController.releaseFuture(it) }; control = null } }
}

@OptIn(UnstableApi::class)
class MusicaServicio : MediaSessionService() {
    private var s: MediaSession? = null
    override fun onCreate() { super.onCreate()
        s = MediaSession.Builder(this, Musica.crea()).setSessionActivity(PendingIntent.getActivity(this, 31, Intent(this, Principal::class.java).setAction(Principal.ABRE).putExtra("app", "musica"), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)).build()
        setMediaNotificationProvider(androidx.media3.session.DefaultMediaNotificationProvider.Builder(this).setChannelName(R.string.a_musica).build().apply { setSmallIcon(R.drawable.ic_aviso) }) }
    override fun onGetSession(i: MediaSession.ControllerInfo) = s
    override fun onTaskRemoved(i: Intent?) { val p = s?.player; if (p == null || !p.playWhenReady || p.mediaItemCount == 0) stopSelf() }
    override fun onDestroy() { s?.release(); s = null; Musica.soltar(); super.onDestroy() }
}

/** Letra dentro del archivo: ID3 (mp3), Vorbis (flac) y MP4. Solo lee lo necesario. */
object Etiquetas {
    fun letra(i: java.io.InputStream): String {
        val b = i.buffered(1 shl 16); val c = ByteArray(10); if (b.readNBytes2(c) < 10) return ""
        if (c[0] == 'I'.code.toByte() && c[1] == 'D'.code.toByte() && c[2] == '3'.code.toByte()) { val v = c[3].toInt(); val n = sin(c, 6); val t = ByteArray(minOf(n, 20_000_000)); val k = b.readNBytes2(t); return id3(t, k, v) }
        if (String(c, 0, 4) == "fLaC") { var q = c.copyOfRange(4, 8); var resto = c.copyOfRange(8, 10); while (true) { val n = (q[1].toInt() and 255 shl 16) or (q[2].toInt() and 255 shl 8) or (q[3].toInt() and 255); val t = ByteArray(n); System.arraycopy(resto, 0, t, 0, minOf(resto.size, n)); if (n > resto.size) b.readNBytes2(t, resto.size); if (q[0].toInt() and 127 == 4) return vorbis(t); if (q[0] < 0) return ""; q = ByteArray(4); resto = ByteArray(0); if (b.readNBytes2(q) < 4) return "" } }
        return ""
    }
    private fun java.io.InputStream.readNBytes2(b: ByteArray, o: Int = 0): Int { var k = o; while (k < b.size) { val n = read(b, k, b.size - k); if (n < 0) break; k += n }; return k }
    private fun sin(b: ByteArray, o: Int) = (b[o].toInt() and 127 shl 21) or (b[o + 1].toInt() and 127 shl 14) or (b[o + 2].toInt() and 127 shl 7) or (b[o + 3].toInt() and 127)
    private fun ent(b: ByteArray, o: Int) = (b[o].toInt() and 255 shl 24) or (b[o + 1].toInt() and 255 shl 16) or (b[o + 2].toInt() and 255 shl 8) or (b[o + 3].toInt() and 255)
    private fun id3(t: ByteArray, k: Int, v: Int): String { var p = 0; while (p + 10 < k) { val id = String(t, p, 4, Charsets.ISO_8859_1); if (!Regex("[A-Z0-9]{4}").matches(id)) break; val n = if (v >= 4) sin(t, p + 4) else ent(t, p + 4); if (n <= 0 || p + 10 + n > k) break
        if (id == "USLT") { val e = t[p + 10].toInt(); val cs = when (e) { 1 -> Charsets.UTF_16; 2 -> Charsets.UTF_16BE; 3 -> Charsets.UTF_8; else -> Charsets.ISO_8859_1 }; var q = p + 14; val fin = p + 10 + n; val a = if (e == 1 || e == 2) 2 else 1; while (q + a <= fin && (0 until a).any { t[q + it] != 0.toByte() }) q += a; q += a; return if (q < fin) String(t, q, fin - q, cs).trim('\u0000', '\uFEFF', ' ', '\n') else "" }; p += 10 + n }; return "" }
    private fun vorbis(t: ByteArray): String { fun le(o: Int) = (t[o].toInt() and 255) or (t[o + 1].toInt() and 255 shl 8) or (t[o + 2].toInt() and 255 shl 16) or (t[o + 3].toInt() and 255 shl 24)
        var p = 4 + le(0); val n = le(p); p += 4; repeat(n) { val k = le(p); p += 4; val s = String(t, p, k); p += k; if (s.startsWith("LYRICS=", true) || s.startsWith("UNSYNCEDLYRICS=", true)) return s.substringAfter('=') }; return "" }
}
