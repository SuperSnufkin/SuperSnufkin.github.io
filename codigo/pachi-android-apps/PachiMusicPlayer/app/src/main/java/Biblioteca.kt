package org.supersnufkin.pachimusicplayer

import android.Manifest
import android.content.ContentUris
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.provider.DocumentsContract
import android.provider.MediaStore
import android.util.LruCache
import android.util.Size
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File

class Cancion(val id: Long, val t: String, val a: String, val al: String, val ai: Long, val carpeta: String, val archivo: String, val d: Long, val n: Int, val f: Long)

/** La música que Android ya tiene registrada en el teléfono y en la SD. */
object Biblioteca {
    @Volatile var todas: List<Cancion> = emptyList(); private set
    @Volatile private var porId: Map<Long, Cancion> = emptyMap()
    fun de(id: Long) = porId[id]
    fun uri(id: Long): Uri = ContentUris.withAppendedId(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, id)
    val PERMISO = if (Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_AUDIO else Manifest.permission.READ_EXTERNAL_STORAGE
    fun permiso(c: Context) = c.checkSelfPermission(PERMISO) == PackageManager.PERMISSION_GRANTED

    /** Vuelve a leer todo. Devuelve true si algo cambió, o null si Android no respondió. */
    @Suppress("DEPRECATION")
    fun leer(c: Context): Boolean? {
        if (!permiso(c)) return null; val r = ArrayList<Cancion>(); val M = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI
        val q = arrayOf("_id", "title", "artist", "album", "album_id", "_data", "duration", "track", "date_added", "_display_name")
        try {
            (c.contentResolver.query(M, q, "is_music != 0", null, null) ?: return null).use { x ->
                while (x.moveToNext()) {
                    val dato = x.getString(5) ?: ""; val f = File(dato); val nom = x.getString(9) ?: f.name
                    fun lim(i: Int, o: String) = x.getString(i)?.trim()?.takeIf { it.isNotEmpty() && it != "<unknown>" }?.let(Textos::arreglar) ?: o
                    r.add(Cancion(x.getLong(0), lim(1, nom.substringBeforeLast('.')), lim(2, "Artista desconocido"), lim(3, "Álbum desconocido"), x.getLong(4), f.parent ?: "", nom, x.getLong(6), x.getInt(7), x.getLong(8)))
                }
            }
        } catch (e: Exception) { return null }
        val cambio = r.size != todas.size || r.any { n -> porId[n.id].let { v -> v == null || v.t != n.t || v.a != n.a || v.al != n.al || v.carpeta != n.carpeta || v.archivo != n.archivo || v.ai != n.ai } }
        if (cambio) { porId = r.associateBy { it.id }; todas = r }
        return cambio
    }
    fun json(): String { val a = JSONArray(); for (s in todas) a.put(JSONArray().put(s.id).put(s.t).put(s.a).put(s.al).put(s.ai).put(s.carpeta).put(s.archivo).put(s.d).put(s.n).put(s.f)); return a.toString() }

    // ---------- portadas ----------
    private val sin = HashSet<Long>(); private val mem = object : LruCache<String, ByteArray>(12_000_000) { override fun sizeOf(k: String, v: ByteArray) = v.size }
    fun portada(c: Context, album: Long, id: Long, w: Int): ByteArray? {
        val k = "$album-$w"; mem.get(k)?.let { return it }; synchronized(sin) { if (album in sin) return null }
        val b = imagen(c, album, id, w); if (b == null) { synchronized(sin) { sin.add(album) }; return null }
        @Suppress("DEPRECATION") val r = ByteArrayOutputStream().also { b.compress(Bitmap.CompressFormat.WEBP, 85, it) }.toByteArray(); mem.put(k, r); return r
    }
    fun imagen(c: Context, album: Long, id: Long, w: Int): Bitmap? {
        if (Build.VERSION.SDK_INT >= 29) try { return c.contentResolver.loadThumbnail(ContentUris.withAppendedId(MediaStore.Audio.Albums.EXTERNAL_CONTENT_URI, album), Size(w, w), null) } catch (e: Exception) {}
        val m = MediaMetadataRetriever()
        return try {
            m.setDataSource(c, uri(id)); val b = m.embeddedPicture ?: return null; val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }; BitmapFactory.decodeByteArray(b, 0, b.size, o)
            BitmapFactory.decodeByteArray(b, 0, b.size, BitmapFactory.Options().apply { inSampleSize = (minOf(o.outWidth, o.outHeight) / w).coerceAtLeast(1) })
        } catch (e: Throwable) { null } finally { try { m.release() } catch (e: Exception) {} }
    }
    fun olvidarPortadas() { synchronized(sin) { sin.clear() }; mem.evictAll() }
}

/** De dónde sale cada letra: un archivo que eligió el usuario, su carpeta de letras o la propia canción. */
class Letras(private val c: Context) {
    private val dir = File(c.filesDir, "letras"); private val fIndice = File(c.filesDir, "indice-letras.json"); private val p = c.getSharedPreferences("letras", Context.MODE_PRIVATE)
    @Volatile private var indice: JSONObject? = null
    val carpeta: String? get() = p.getString("nombre", null)
    private fun clave(s: Cancion) = Integer.toHexString((s.carpeta + "/" + s.archivo).hashCode()) + "-" + s.d
    private fun base(n: String) = n.substringBeforeLast('.').lowercase().trim()

    fun de(id: Long): String? {
        val s = Biblioteca.de(id) ?: return null
        val f = File(dir, clave(s)); if (f.exists()) return f.readText()
        val i = indice ?: (try { JSONObject(fIndice.readText()) } catch (e: Exception) { JSONObject() }).also { indice = it }
        i.optString(base(s.archivo)).takeIf { it.isNotEmpty() }?.let { u -> try { return leer(Uri.parse(u)) } catch (e: Exception) {} }
        return try { c.contentResolver.openFileDescriptor(Biblioteca.uri(id), "r")?.use { d -> java.io.FileInputStream(d.fileDescriptor).use { Etiquetas.letra(it.channel) } } } catch (e: Exception) { null }
    }
    private fun leer(u: Uri): String = c.contentResolver.openInputStream(u)!!.use { e -> val s = ByteArrayOutputStream(); val b = ByteArray(8192); while (true) { val n = e.read(b); if (n < 0) break; s.write(b, 0, n); if (s.size() > 2_000_000) throw IllegalStateException() }; Textos.descifrar(s.toByteArray()) }
    /** Guarda una copia de la letra elegida para esa canción. */
    fun elegir(id: Long, u: Uri): Boolean = try { val s = Biblioteca.de(id)!!; val t = leer(u); if (Letra.leer(t).isEmpty() || t.count { it == '\u0000' } > 0) false else { dir.mkdirs(); File(dir, clave(s)).writeText(t); true } } catch (e: Exception) { false }
    fun quitar(id: Long) { Biblioteca.de(id)?.let { File(dir, clave(it)).delete() } }
    fun tiene(id: Long) = Biblioteca.de(id)?.let { File(dir, clave(it)).exists() } == true

    fun ponerCarpeta(u: Uri?) {
        p.getString("uri", null)?.let { if (it != u?.toString()) try { c.contentResolver.releasePersistableUriPermission(Uri.parse(it), 1) } catch (e: Exception) {} }
        if (u == null) { p.edit().clear().commit(); fIndice.delete(); indice = JSONObject(); return }
        c.contentResolver.takePersistableUriPermission(u, 1); p.edit().putString("uri", u.toString()).putString("nombre", DocumentsContract.getTreeDocumentId(u).substringAfterLast(':').ifEmpty { "Memoria interna" }).commit()
    }
    /** Busca archivos .lrc en la carpeta elegida y sus subcarpetas. Devuelve cuántos hay. */
    fun buscar(): Int {
        val u = Uri.parse(p.getString("uri", null) ?: return 0); val r = JSONObject(); val pend = ArrayDeque(listOf(DocumentsContract.getTreeDocumentId(u))); var v = 0
        while (pend.isNotEmpty() && v++ < 3000) try {
            c.contentResolver.query(DocumentsContract.buildChildDocumentsUriUsingTree(u, pend.removeFirst()), arrayOf("document_id", "_display_name", "mime_type"), null, null, null)?.use { x ->
                while (x.moveToNext()) { val n = x.getString(1) ?: continue; if (x.getString(2) == DocumentsContract.Document.MIME_TYPE_DIR) pend.add(x.getString(0)) else if (n.endsWith(".lrc", true)) r.put(base(n), DocumentsContract.buildDocumentUriUsingTree(u, x.getString(0)).toString()) }
            }
        } catch (e: Exception) {}
        indice = r; fIndice.writeText(r.toString()); return r.length()
    }
}
