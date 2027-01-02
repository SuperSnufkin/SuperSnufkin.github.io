package org.supersnufkin.pachimicroos

import android.Manifest
import android.content.ContentUris
import android.content.ContentValues
import android.content.Intent
import android.database.ContentObserver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.media.ExifInterface
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMuxer
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.provider.MediaStore
import android.util.Size
import androidx.core.content.FileProvider
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.nio.ByteBuffer
import java.util.concurrent.ConcurrentHashMap

/** La galería: lo que hay en el teléfono, sus miniaturas y lo que se le puede hacer. */
object Fotos {
    private val c get() = Pachi.app
    private val cr get() = c.contentResolver
    val PERMISOS = if (api33) listOf(Manifest.permission.READ_MEDIA_IMAGES, Manifest.permission.READ_MEDIA_VIDEO, Manifest.permission.ACCESS_MEDIA_LOCATION) else listOf(Manifest.permission.READ_EXTERNAL_STORAGE, Manifest.permission.ACCESS_MEDIA_LOCATION)
    fun puede() = PERMISOS.take(1).all { c.checkSelfPermission(it) == 0 } || Archiva.puede() || Build.VERSION.SDK_INT >= 34 && c.checkSelfPermission("android.permission.READ_MEDIA_VISUAL_USER_SELECTED") == 0
    private val videos = ConcurrentHashMap<Long, Boolean>()
    private val FILES: Uri = MediaStore.Files.getContentUri("external")
    private val NOM = mapOf("Camera" to "Cámara", "Screenshots" to "Capturas de pantalla", "Download" to "Descargas", "WhatsApp Images" to "WhatsApp", "WhatsApp Video" to "WhatsApp, videos", "Screenrecords" to "Grabaciones de pantalla", "ScreenRecorder" to "Grabaciones de pantalla")
    fun uri(id: Long, v: Boolean = esVideo(id)): Uri = ContentUris.withAppendedId(if (v) MediaStore.Video.Media.EXTERNAL_CONTENT_URI else MediaStore.Images.Media.EXTERNAL_CONTENT_URI, id)
    private fun esVideo(id: Long): Boolean = videos[id] ?: (cr.query(FILES, arrayOf("media_type"), "_id=?", arrayOf("$id"), null)?.use { it.moveToFirst() && it.getInt(0) == 3 } ?: false).also { videos[id] = it }

    private var vigila: ContentObserver? = null
    private fun observa() {
        if (vigila != null) return
        val h = Handler(HandlerThread("fotos").apply { start() }.looper)
        vigila = object : ContentObserver(h) { val f = Runnable { Pachi.evento("fotos", null) }; override fun onChange(s: Boolean) { h.removeCallbacks(f); h.postDelayed(f, 1500) } }
        for (u in listOf(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, MediaStore.Video.Media.EXTERNAL_CONTENT_URI)) cr.registerContentObserver(u, true, vigila!!)
    }

    fun lista(): JSONArray {
        if (!puede()) falla("Falta el permiso de fotos")
        observa()
        val o = JSONArray()
        val cols = mutableListOf("_id", "_display_name", "datetaken", "date_modified", "width", "height", "_size", "media_type", "duration", "bucket_display_name", "orientation"); if (api30) cols += "is_favorite"
        cr.query(FILES, cols.toTypedArray(), "media_type in (1,3) and _size>0", null, null)?.use { q ->
            val i = cols.map { q.getColumnIndexOrThrow(it) }; val l = ArrayList<Pair<Long, JSONObject>>(q.count)
            while (q.moveToNext()) {
                val id = q.getLong(i[0]); val v = q.getInt(i[7]) == 3; videos[id] = v
                val t = q.getLong(i[2]).let { if (it > 0) it else q.getLong(i[3]) * 1000 }; var w = q.getInt(i[4]); var h = q.getInt(i[5])
                if (q.getInt(i[10]) % 180 != 0) { val z = w; w = h; h = z }
                val al = q.getString(i[9]) ?: "Otras"
                l += t to jo("id" to id, "n" to (q.getString(i[1]) ?: "$id"), "t" to t, "w" to w, "h" to h, "b" to q.getLong(i[6]), "v" to if (v) 1 else 0, "dur" to q.getLong(i[8]), "al" to (NOM[al] ?: al), "fav" to (api30 && q.getInt(i[11]) == 1))
            }
            l.sortByDescending { it.first }; l.forEach { o.put(it.second) }
        }
        return o
    }

    fun suelta() {}
    fun jpeg(b: Bitmap, q: Int = 85): ByteArray = ByteArrayOutputStream(1 shl 16).also { b.compress(Bitmap.CompressFormat.JPEG, q, it) }.toByteArray()
    fun mini(id: Long, z: Int): ByteArray? = try { jpeg(cr.loadThumbnail(uri(id), Size(z, z), null), 82) } catch (e: Exception) { null }

    /** La foto a tamaño de pantalla, o la original si la página la puede mostrar tal cual. */
    fun grande(id: Long, original: Boolean): Pair<InputStream?, String> {
        if (esVideo(id)) return mini(id, 1280)?.let { ByteArrayInputStream(it) } to "image/jpeg"
        val u = uri(id); val t = cr.getType(u).orEmpty()
        if (t == "image/gif" || t == "image/webp" || original && t in setOf("image/jpeg", "image/png")) return cr.openInputStream(u) to t
        val b = decodifica(ImageDecoder.createSource(cr, u), if (original) 8000 else 2600) ?: return null to t
        return ByteArrayInputStream(if (t == "image/png" && b.hasAlpha()) ByteArrayOutputStream().also { b.compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray() else jpeg(b, 91)) to (if (t == "image/png" && b.hasAlpha()) "image/png" else "image/jpeg")
    }
    fun decodifica(s: ImageDecoder.Source, max: Int): Bitmap? = try {
        ImageDecoder.decodeBitmap(s) { d, i, _ -> d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE; val k = maxOf(i.size.width, i.size.height); if (k > max) d.setTargetSize(maxOf(1, i.size.width * max / k), maxOf(1, i.size.height * max / k)) }
    } catch (e: Exception) { null }

    private fun ids(a: JSONArray): List<Uri> = (0 until a.length()).map { i -> val x = a.getJSONArray(i); val id = x.getLong(0); uri(id, if (x.isNull(1)) esVideo(id) else x.optInt(1) != 0) }

    /** Cambia fotos de otras apps: si el permiso no alcanza, Android pregunta. */
    private fun conPermiso(p: Principal, us: List<Uri>, pide: (List<Uri>) -> android.app.PendingIntent, hace: (Uri) -> Unit, bien: (Any?) -> Unit) {
        try { us.forEach(hace); return bien(true) } catch (e: Exception) { if (!api30) { if (e is android.app.RecoverableSecurityException) return p.pideRemitente(e.userAction.actionIntent.intentSender) { ok -> if (ok) Pachi.fondo.execute { try { us.forEach(hace); bien(true) } catch (x: Exception) { bien(false) } } else bien(false) }; throw e } }
        p.pideRemitente(pide(us).intentSender) { bien(it) }
    }
    fun favorita(p: Principal, a: JSONObject, bien: (Any?) -> Unit) {
        if (!api30) falla("Las favoritas necesitan Android 11")
        val us = if (a.has("ids")) ids(a.getJSONArray("ids")) else listOf(uri(a.getLong("id"), a.optInt("v") != 0)); val on = a.optBoolean("on")
        conPermiso(p, us, { MediaStore.createFavoriteRequest(cr, it, on) }, { if (cr.update(it, ContentValues().apply { put("is_favorite", if (on) 1 else 0) }, null, null) == 0) throw SecurityException() }, bien)
    }
    fun borra(p: Principal, a: JSONObject, bien: (Any?) -> Unit) {
        val us = ids(a.getJSONArray("ids"))
        conPermiso(p, us, { MediaStore.createTrashRequest(cr, it, true) }, { u -> if (api30) { if (cr.update(u, ContentValues().apply { put("is_trashed", 1) }, null, null) == 0) throw SecurityException() } else cr.delete(u, null, null) }, bien)
    }
    fun mueve(p: Principal, a: JSONObject, bien: (Any?) -> Unit) {
        val us = ids(a.getJSONArray("ids")); val al = a.getString("al").replace(Regex("[/\\\\:*?\"<>|]"), " ").trim(); val real = NOM.entries.firstOrNull { it.value == al }?.key ?: al
        val dir = cr.query(FILES, arrayOf("relative_path"), "media_type in (1,3) and bucket_display_name=?", arrayOf(real), "_id desc limit 1".let { if (api30) "_id desc" else it })?.use { if (it.moveToFirst()) it.getString(0) else null } ?: "Pictures/$real/"
        val hace = { u: Uri -> if (cr.update(u, ContentValues().apply { put("relative_path", dir) }, null, null) == 0) throw SecurityException() }
        try { us.forEach(hace); bien(true) } catch (e: Exception) {
            if (!api30) throw e
            p.pideRemitente(MediaStore.createWriteRequest(cr, us).intentSender) { ok -> if (!ok) bien(false) else Pachi.fondo.execute { bien(try { us.forEach(hace); true } catch (x: Exception) { false }) } }
        }
    }

    private fun original(u: Uri) = if (c.checkSelfPermission(Manifest.permission.ACCESS_MEDIA_LOCATION) == 0) MediaStore.setRequireOriginal(u) else u
    fun datos(a: JSONObject): JSONObject {
        val id = a.getLong("id"); val o = JSONObject()
        if (a.optInt("v") != 0) { val m = android.media.MediaMetadataRetriever(); try { m.setDataSource(c, uri(id, true)); m.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_LOCATION)?.let { l -> Regex("([+-][\\d.]+)([+-][\\d.]+)").find(l)?.let { o.put("lat", it.groupValues[1].toDouble()).put("lon", it.groupValues[2].toDouble()) } } } catch (e: Exception) {} finally { m.release() }; return o }
        val e = try { cr.openInputStream(original(uri(id, false)))!!.use { ExifInterface(it) } } catch (x: Exception) { return o }
        fun s(k: String) = e.getAttribute(k)?.trim()?.ifEmpty { null }
        val mo = s(ExifInterface.TAG_MODEL); val ma = s(ExifInterface.TAG_MAKE)
        o.put("camara", if (mo != null && ma != null && !mo.startsWith(ma, true)) "$ma $mo" else mo)
        val eq = e.getAttributeInt(ExifInterface.TAG_FOCAL_LENGTH_IN_35MM_FILM, 0); if (eq > 0) o.put("lente", "$eq mm") else e.getAttributeDouble(ExifInterface.TAG_FOCAL_LENGTH, 0.0).let { if (it > 0) o.put("lente", "%.1f mm".format(it)) }
        e.getAttributeDouble(ExifInterface.TAG_F_NUMBER, 0.0).let { if (it > 0) o.put("f", "%.1f".format(java.util.Locale.ROOT, it)) }
        s(ExifInterface.TAG_ISO_SPEED_RATINGS)?.let { o.put("iso", it) }
        e.getAttributeDouble(ExifInterface.TAG_EXPOSURE_TIME, 0.0).let { if (it > 0) o.put("v", if (it < .5) "1/${Math.round(1 / it)}" else "%.1f s".format(java.util.Locale.ROOT, it)) }
        val g = FloatArray(2); if (e.getLatLong(g) && (g[0] != 0f || g[1] != 0f)) o.put("lat", g[0].toDouble()).put("lon", g[1].toDouble())
        return o
    }
    /** Dónde se tomó cada foto. Lo ya leído se recuerda. */
    fun lugares(): JSONArray {
        val m = Datos.obj("lugares"); val fin = System.currentTimeMillis() + 20_000; val o = JSONArray(); val l = ArrayList<Long>()
        cr.query(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, arrayOf("_id"), "mime_type in ('image/jpeg','image/heic','image/heif')", null, "_id desc")?.use { while (it.moveToNext()) l += it.getLong(0) }
        var nuevo = false
        l.filter { !m.has("$it") }.chunked(40).forEach { g -> if (System.currentTimeMillis() < fin) { nuevo = true
            g.parallelStream().map { id -> val q = FloatArray(2); id to try { cr.openInputStream(original(uri(id, false)))!!.use { ExifInterface(it).getLatLong(q) && (q[0] != 0f || q[1] != 0f) } } catch (e: Exception) { false }.let { ok -> if (ok) q else null } }.toArray().forEach { @Suppress("UNCHECKED_CAST") val par = it as Pair<Long, FloatArray?>; val (id, q) = par; m.put("$id", if (q == null) 0 else ja(listOf(q[0].toDouble(), q[1].toDouble()))) } } }
        if (nuevo) Datos.guarda("lugares", m.toString())
        for (id in l) m.optJSONArray("$id")?.let { o.put(jo("id" to id, "lat" to it.getDouble(0), "lon" to it.getDouble(1))) }
        return o
    }

    fun guardaImagen(b: ByteArray, n: String): Long {
        val t = Sirve.tipo(n)
        return escribeEn(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, n, t, "Pictures/PachiMicroOS") { it.write(b) }.let { ContentUris.parseId(it) }
    }
    /** Guarda en la biblioteca del teléfono sin dejar archivos a medias. */
    fun escribeEn(col: Uri, n: String, tipo: String, dir: String, f: (java.io.OutputStream) -> Unit): Uri {
        val v = ContentValues().apply { put("_display_name", n); put("mime_type", tipo); put("relative_path", dir); put("is_pending", 1) }
        val u = cr.insert(col, v) ?: falla("No se pudo guardar")
        try { cr.openOutputStream(u)!!.use(f); cr.update(u, ContentValues().apply { put("is_pending", 0) }, null, null); return u } catch (e: Exception) { cr.delete(u, null, null); throw e }
    }

    fun comparte(p: Principal, a: JSONObject) {
        val us = ids(a.getJSONArray("ids"))
        if (us.size > 500) falla("Son demasiadas para enviarlas juntas")
        val l = if (a.optInt("limpia") == 0) us else us.mapNotNull { u -> val (n, _) = Archiva.nombreDe(u); val t = cr.getType(u).orEmpty()
            if (t.startsWith("video/")) { val f = Datos.nuevoTmp(n.substringBeforeLast('.') + ".mp4"); sinDatos(u, f); de(f) }
            else if (t == "image/gif") u
            else decodifica(ImageDecoder.createSource(cr, u), 12000)?.let { b -> val f = Datos.nuevoTmp("foto" + if (b.hasAlpha()) ".png" else ".jpg"); f.outputStream().use { b.compress(if (b.hasAlpha()) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG, 95, it) }; de(f) } }
        envia(p, l, us.map { cr.getType(it).orEmpty().substringBefore('/') }.distinct().singleOrNull()?.let { "$it/*" } ?: "*/*")
    }
    fun de(f: File): Uri = FileProvider.getUriForFile(c, c.packageName + ".archivos", f)
    fun envia(p: Principal, l: List<Uri>, tipo: String, n: String? = null) {
        if (l.isEmpty()) falla("No se pudo preparar")
        val i = Intent(if (l.size == 1) Intent.ACTION_SEND else Intent.ACTION_SEND_MULTIPLE).setType(tipo).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        if (l.size == 1) i.putExtra(Intent.EXTRA_STREAM, l[0]) else i.putParcelableArrayListExtra(Intent.EXTRA_STREAM, ArrayList(l))
        i.clipData = android.content.ClipData.newUri(cr, n ?: "archivo", l[0]).apply { l.drop(1).forEach { addItem(android.content.ClipData.Item(it)) } }
        n?.let { i.putExtra(Intent.EXTRA_TITLE, it) }
        p.lanza(Intent.createChooser(i, null))
    }
    /** Copia un video sin el lugar ni los datos de la cámara; la imagen y el sonido quedan iguales. */
    private fun sinDatos(u: Uri, f: File) {
        val e = MediaExtractor(); val fd = cr.openFileDescriptor(u, "r")!!
        fd.use { e.setDataSource(it.fileDescriptor)
            val m = MediaMuxer(f.path, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4); val pi = HashMap<Int, Int>(); var max = 1 shl 20
            for (i in 0 until e.trackCount) { val t = e.getTrackFormat(i); if (Regex("^(audio|video)/").containsMatchIn(t.getString(MediaFormat.KEY_MIME).orEmpty())) { try { pi[i] = m.addTrack(t) } catch (x: Exception) { continue }; e.selectTrack(i); if (t.containsKey(MediaFormat.KEY_MAX_INPUT_SIZE)) max = maxOf(max, t.getInteger(MediaFormat.KEY_MAX_INPUT_SIZE)); if (t.containsKey(MediaFormat.KEY_ROTATION)) m.setOrientationHint(t.getInteger(MediaFormat.KEY_ROTATION)) } }
            m.start(); val b = ByteBuffer.allocateDirect(max); val x = MediaCodec.BufferInfo()
            while (true) { val n = e.readSampleData(b, 0); if (n < 0) break; x.set(0, n, e.sampleTime, if (e.sampleFlags and MediaExtractor.SAMPLE_FLAG_SYNC != 0) MediaCodec.BUFFER_FLAG_KEY_FRAME else 0); m.writeSampleData(pi[e.sampleTrackIndex]!!, b, x); e.advance() }
            m.stop(); m.release(); e.release() }
    }
    fun abre(p: Principal, a: JSONObject) { val u = uri(a.getLong("id"), a.optInt("v") != 0); p.lanza(Intent.createChooser(Intent(Intent.ACTION_VIEW).setDataAndType(u, cr.getType(u)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), null)) }
    fun deFondo(p: Principal, a: JSONObject) { val u = uri(a.getLong("id"), false); p.lanza(Intent.createChooser(Intent(Intent.ACTION_ATTACH_DATA).setDataAndType(u, "image/*").putExtra("mimeType", "image/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Poner de fondo")) }
    @Suppress("unused") private fun nada(b: ByteArray) = BitmapFactory.decodeByteArray(b, 0, b.size)
}
