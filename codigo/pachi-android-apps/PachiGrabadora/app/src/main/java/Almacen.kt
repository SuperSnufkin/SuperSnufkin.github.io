package org.supersnufkin.pachigrabadora

import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.provider.MediaStore
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Guarda en la carpeta Recordings/PachiGrabadora/AAAA-MM, a la vista del usuario. */
object Almacen {
    private val base = MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
    private val raiz = if (Build.VERSION.SDK_INT >= 31) "Recordings/PachiGrabadora/" else "Music/PachiGrabadora/"

    fun temporales(c: Context) = File(c.filesDir, "grabando").apply { mkdirs() }

    fun guardar(c: Context, f: File): String? {
        val inicio = f.nameWithoutExtension.toLongOrNull() ?: f.lastModified()
        if (f.length() < 1000) return null
        val dura = duracion(f)
        if (f.extension == "m4a" && dura <= 0) return null
        val r = c.contentResolver
        val v = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, Fechas.nombre(inicio) + "." + f.extension)
            put(MediaStore.MediaColumns.MIME_TYPE, if (f.extension == "wav") "audio/x-wav" else "audio/mp4")
            put(MediaStore.MediaColumns.RELATIVE_PATH, raiz + Fechas.mes(inicio) + "/")
            put(MediaStore.MediaColumns.IS_PENDING, 1)
        }
        var u: Uri? = null
        return try {
            u = r.insert(base, v)!!
            r.openOutputStream(u)!!.use { s -> f.inputStream().use { it.copyTo(s, 1 shl 16) } }
            r.update(u, ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0); if (dura > 0) put(MediaStore.MediaColumns.DURATION, dura) }, null, null)
            u.toString()
        } catch (e: Exception) { if (u != null) try { r.delete(u, null, null) } catch (x: Exception) {}; null }
    }

    private fun duracion(f: File): Long {
        val m = MediaMetadataRetriever()
        return try { m.setDataSource(f.path); m.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLong() ?: 0 } catch (e: Exception) { 0 } finally { m.release() }
    }

    /** Guarda lo que quedó pendiente por un apagón o un cierre. Devuelve (rescatadas, perdidas). */
    fun rescatar(c: Context): Pair<Int, Int> {
        var bien = 0; var mal = 0
        for (f in temporales(c).listFiles() ?: emptyArray()) {
            if (f.name == Grabador.enUso) continue
            val sirve = try { if (f.extension == "wav") MotorWav.reparar(f) else duracion(f) > 0 } catch (e: Exception) { false }
            if (!sirve) { f.delete(); mal++ } else if (guardar(c, f) != null) { f.delete(); bien++ }
        }
        return Pair(bien, mal)
    }

    fun lista(c: Context): JSONArray {
        val a = JSONArray(); val m = MediaStore.MediaColumns._ID
        val col = arrayOf(m, MediaStore.MediaColumns.DISPLAY_NAME, MediaStore.MediaColumns.DATE_ADDED, MediaStore.MediaColumns.DURATION, MediaStore.MediaColumns.SIZE, MediaStore.MediaColumns.RELATIVE_PATH)
        c.contentResolver.query(base, col, MediaStore.MediaColumns.RELATIVE_PATH + " LIKE ?", arrayOf("$raiz%"), MediaStore.MediaColumns.DATE_ADDED + " DESC")?.use { q ->
            while (q.moveToNext()) {
                val dura = q.getLong(3); val n = q.getString(1) ?: continue
                a.put(JSONObject().put("id", q.getLong(0).toString()).put("n", n.substringBeforeLast('.')).put("x", n.substringAfterLast('.', ""))
                    .put("t", q.getLong(2) * 1000 - dura).put("d", dura).put("b", q.getLong(4)).put("r", q.getString(5)))
            }
        }
        return a
    }

    fun uri(id: String): Uri = ContentUris.withAppendedId(base, id.toLong())

    fun renombrar(c: Context, id: String, nombre: String, ext: String): Boolean {
        val n = nombre.map { if (it in "/\\:*?\"<>|" || it < ' ') '-' else it }.joinToString("").trim().trimStart('.').take(80)
        if (n.isEmpty()) return false
        return try { c.contentResolver.update(uri(id), ContentValues().apply { put(MediaStore.MediaColumns.DISPLAY_NAME, "$n.$ext") }, null, null) > 0 } catch (e: Exception) { false }
    }

    fun borrar(c: Context, id: String) = try { c.contentResolver.delete(uri(id), null, null) > 0 } catch (e: Exception) { false }
}
