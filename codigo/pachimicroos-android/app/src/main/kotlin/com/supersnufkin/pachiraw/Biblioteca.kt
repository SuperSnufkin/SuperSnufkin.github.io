// PachiRAW. GPL-3.0-or-later
package com.supersnufkin.pachiraw

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.OpenableColumns
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Lista de fotos y sus ajustes. Los originales nunca se tocan: solo se guarda su direccion. */
class Biblioteca(private val c: Context) {
    companion object {
        val RAW = setOf("dng", "nef", "nrw", "cr2", "cr3", "crw", "arw", "srf", "sr2", "raf", "orf", "ori", "rw2", "rwl", "raw", "pef", "ptx", "srw", "x3f", "3fr", "fff", "iiq", "mef", "mos", "mrw", "kdc", "dcr", "dcs", "k25", "erf", "cap", "eip", "bay", "cs1", "gpr", "mdc", "rdc", "sti", "cine", "ia", "qtk", "r3d", "pxn", "obm", "drf")
        val COMUN = setOf("jpg", "jpeg", "heic", "heif", "png", "webp", "avif", "bmp")
        fun ext(n: String) = n.substringAfterLast('.', "").lowercase()
    }
    private val archivo = File(File(c.filesDir, "raw").apply { mkdirs() }, "biblioteca.json")
    private val dEd = File(File(c.filesDir, "raw").apply { mkdirs() }, "ajustes").apply { mkdirs() }
    val dMini = File(File(c.filesDir, "raw").apply { mkdirs() }, "mini").apply { mkdirs() }
    private val dCopias = File(File(c.filesDir, "raw").apply { mkdirs() }, "copias").apply { mkdirs() }
    private val lista = ArrayList<JSONObject>()
    private var serie = System.currentTimeMillis()

    init { try { val a = JSONArray(archivo.readText()); for (i in 0 until a.length()) lista.add(a.getJSONObject(i)) } catch (e: Exception) { } }

    @Synchronized fun json(): String = JSONArray(lista).toString()
    @Synchronized fun foto(id: String): JSONObject? = lista.firstOrNull { it.getString("id") == id }
    @Synchronized fun ids(): List<String> = lista.map { it.getString("id") }
    @Synchronized fun graba() { val t = File(File(c.filesDir, "raw").apply { mkdirs() }, "biblioteca.tmp"); t.writeText(JSONArray(lista).toString()); t.renameTo(archivo) }
    @Synchronized fun marca(id: String, ed: Boolean?) { foto(id)?.let { if (ed != null) it.put("ed", ed); it.put("v", System.currentTimeMillis() % 100000000) }; graba() }
    @Synchronized private fun pon(uri: String, nombre: String, fecha: Long): Boolean {
        if (lista.any { it.getString("uri") == uri }) return false
        lista.add(0, JSONObject().put("id", (serie++).toString(36)).put("uri", uri).put("nombre", nombre).put("jpg", ext(nombre) in COMUN).put("fecha", fecha).put("ed", false).put("v", 0)); return true
    }
    @Synchronized fun quita(ids: List<String>) {
        for (id in ids) { val f = foto(id) ?: continue; val u = Uri.parse(f.getString("uri")); lista.remove(f); File(dEd, id).delete(); mini(id).delete()
            if (u.scheme == "file") u.path?.let { File(it).delete() } else try { c.contentResolver.releasePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION) } catch (e: Exception) { } }
        graba()
    }
    fun mini(id: String) = File(dMini, "$id.jpg")
    fun ajustes(id: String): String = try { File(dEd, id).readText() } catch (e: Exception) { "{}" }
    fun guarda(id: String, s: String) { if (foto(id) == null) return; val t = File(dEd, "$id.tmp"); t.writeText(s); t.renameTo(File(dEd, id)) }

    private fun nombre(u: Uri): String {
        try { c.contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0)?.let { n -> return n } } } catch (e: Exception) { }
        return u.lastPathSegment?.substringAfterLast('/') ?: "foto"
    }
    fun agrega(uris: List<Uri>): Int {
        var n = 0
        for (u in uris) { try { c.contentResolver.takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION) } catch (e: Exception) { }; if (pon(u.toString(), nombre(u), System.currentTimeMillis())) n++ }
        graba(); return n
    }
    /** Fotos recibidas desde otra app: el permiso caduca, asi que se guarda una copia. */
    fun copia(u: Uri): String? {
        val n = nombre(u).replace(Regex("[^\\w. ()-]"), "_"); val f = File(dCopias, "${System.nanoTime().toString(36)}_$n")
        return try { c.contentResolver.openInputStream(u)!!.use { i -> f.outputStream().use { i.copyTo(it, 1 shl 17) } }; pon(Uri.fromFile(f).toString(), n, System.currentTimeMillis()); graba(); synchronized(this) { lista[0].getString("id") } } catch (e: Exception) { f.delete(); null }
    }
    fun carpeta(arbol: Uri): Int {
        c.contentResolver.takePersistableUriPermission(arbol, Intent.FLAG_GRANT_READ_URI_PERMISSION)
        class H(val u: Uri, val n: String, val t: Long)
        val raws = ArrayList<H>(); val otras = ArrayList<H>(); val pend = ArrayDeque<String>(); pend.add(DocumentsContract.getTreeDocumentId(arbol)); var vistas = 0
        while (pend.isNotEmpty() && vistas < 400) { vistas++
            val hijos = DocumentsContract.buildChildDocumentsUriUsingTree(arbol, pend.removeFirst())
            try { c.contentResolver.query(hijos, arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE, DocumentsContract.Document.COLUMN_LAST_MODIFIED), null, null, null)?.use {
                while (it.moveToNext()) { val id = it.getString(0); val n = it.getString(1) ?: continue
                    if (it.getString(2) == DocumentsContract.Document.MIME_TYPE_DIR) { if (!n.startsWith(".")) pend.add(id) }
                    else { val e = ext(n); val h = H(DocumentsContract.buildDocumentUriUsingTree(arbol, id), n, it.getLong(3)); if (e in RAW) raws.add(h) else if (e in COMUN) otras.add(h) } } } } catch (e: Exception) { }
        }
        // Si la carpeta tiene RAW solo se agregan esos; si no, las fotos comunes.
        val l = (if (raws.isNotEmpty()) raws else otras).sortedBy { it.t }; var n = 0; for (h in l) if (pon(h.u.toString(), h.n, h.t)) n++
        graba(); return n
    }
}
