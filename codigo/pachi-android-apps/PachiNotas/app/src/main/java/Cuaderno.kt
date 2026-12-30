package org.supersnufkin.pachinotas

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

/**
 * Una carpeta de notas. Cada nota es un archivo .n (JSON) y cada adjunto un archivo .a: si uno se daña,
 * los demás siguen bien. Con candado, los dos se guardan cifrados. Sin nada de Android para poder probarlo.
 */
class Caja(val dir: File, private val boveda: Boveda?) {
    class Notas(val lista: JSONArray, val malas: Int)
    companion object {
        const val MES = 30L * 86_400_000; const val DIA = 86_400_000L
        private val ID = Regex("[0-9a-f]{24}")
        fun esId(s: String) = ID.matches(s)
        fun nuevoId() = Boveda.hex(Boveda.bytes(12))
        fun adjuntosDe(j: JSONObject): List<String> { val a = j.optJSONArray("a") ?: return emptyList(); return (0 until a.length()).mapNotNull { a.optJSONObject(it)?.optString("id")?.takeIf(::esId) } }
    }

    private fun llave(): ByteArray? = if (boveda == null) null else boveda.llave ?: throw Boveda.Mala()
    private fun nota(id: String) = File(dir, "${valido(id)}.n")
    private fun adj(id: String) = File(dir, "${valido(id)}.a")
    private fun valido(id: String): String { if (!esId(id)) throw IOException("Identificador inválido"); return id }

    private fun leer(f: File): ByteArray { val k = llave(); return if (k == null) f.readBytes() else Boveda.Lector(f, k).use { it.todo() } }
    private fun leerNota(f: File): JSONObject { val j = JSONObject(String(leer(f))); if (j.getString("id") + ".n" != f.name) throw IOException("La nota no corresponde"); return j }

    @Synchronized fun guardar(j: JSONObject) {
        val b = j.toString().toByteArray(); val k = llave(); dir.mkdirs()
        escribirBien(nota(j.getString("id"))) { if (k == null) it.write(b) else Boveda.cifrar(k, b.inputStream(), b.size.toLong(), it) }
    }

    /** Lee todas las notas. De paso vacía lo que lleva 30 días en la papelera y los adjuntos que ya nadie usa. */
    @Synchronized fun todas(ahora: Long): Notas {
        llave(); val l = JSONArray(); var malas = 0; val usados = HashSet<String>()
        for (f in dir.listFiles() ?: return Notas(l, 0)) {
            if (f.name.endsWith(".tmp") && ahora - f.lastModified() > DIA) f.delete()
            if (!f.name.endsWith(".n")) continue
            val j = try { leerNota(f) } catch (e: Boveda.Mala) { throw e } catch (e: Exception) { malas++; continue }
            val b = j.optLong("b"); if (b > 0 && ahora - b > MES) { quitar(j.getString("id")); continue }
            usados.addAll(adjuntosDe(j)); l.put(j)
        }
        // Si alguna nota no se pudo leer no se borra nada: el adjunto podría ser suyo.
        if (malas == 0) dir.listFiles()?.forEach { if (it.name.endsWith(".a") && it.name.removeSuffix(".a") !in usados && ahora - it.lastModified() > DIA) it.delete() }
        return Notas(l, malas)
    }

    @Synchronized fun quitar(id: String) {
        val f = nota(id); if (!f.exists()) return
        val a = try { adjuntosDe(leerNota(f)) } catch (e: Boveda.Mala) { throw e } catch (e: Exception) { emptyList() }
        if (!f.delete()) throw IOException("No se pudo borrar"); a.forEach { adj(it).delete() }
    }

    fun adjuntar(e: InputStream, tam: Long, id: String = nuevoId()): String {
        val k = llave(); dir.mkdirs(); if (tam + 20_000_000 > dir.usableSpace) throw IOException("No hay espacio suficiente")
        escribirBien(adj(id)) { s -> if (k != null) Boveda.cifrar(k, e, tam, s) else if (e.copyTo(s) != tam) throw IOException("El archivo cambió mientras se guardaba") }
        return id
    }
    fun bytesDe(id: String) = leer(adj(id))
    fun archivo(id: String): File = adj(id)
    fun lector(id: String) = Boveda.Lector(adj(id), llave()!!)
    fun tam(id: String): Long = if (boveda == null) adj(id).length() else lector(id).use { it.tam }
    fun pasar(id: String, s: OutputStream) { if (boveda == null) adj(id).inputStream().use { it.copyTo(s) } else lector(id).use { it.pasar(s) } }

    /** Pasa una nota con sus adjuntos a otra caja. El original se borra solo cuando la copia se leyó y es idéntica. */
    @Synchronized fun mover(id: String, a: Caja): JSONObject {
        val j = leerNota(nota(id)); val l = adjuntosDe(j).filter { adj(it).exists() }
        try {
            for (x in l) { val b = bytesDe(x); a.adjuntar(b.inputStream(), b.size.toLong(), x); if (!a.bytesDe(x).contentEquals(b)) throw IOException("La copia no coincide con el original") }
            a.guardar(j); if (a.leerNota(a.nota(id)).toString() != j.toString()) throw IOException("La copia no coincide con el original")
        } catch (e: Throwable) { a.nota(id).delete(); l.forEach { a.adj(it).delete() }; throw e }
        quitar(id); return j
    }
}

/** Respaldo en un ZIP. Lo que tiene candado viaja cifrado, tal como está en el teléfono. */
class Respaldo(private val abiertas: File, private val candado: File) {
    class Resultado(val nuevas: Int, val conCandado: Int, val otroCandado: Boolean)
    private val vale = Regex("(notas|candado)/([0-9a-f]{24}\\.[na])|candado/candado\\.json")

    fun hacer(s: OutputStream) = ZipOutputStream(s.buffered(1 shl 16)).use { z ->
        z.setLevel(1); var n = 0
        for ((c, d) in listOf("notas" to abiertas, "candado" to candado)) d.listFiles()?.sortedBy { it.name }?.forEach { f ->
            val p = "$c/${f.name}"; if (vale.matches(p)) { z.putNextEntry(ZipEntry(p)); f.inputStream().use { it.copyTo(z) }; z.closeEntry(); n++ }
        }
        if (n == 0) throw IOException("Todavía no hay nada que respaldar")
    }

    /** Agrega lo que falta y nunca reemplaza lo que ya está. */
    fun restaurar(e: InputStream, tmp: File): Resultado {
        tmp.deleteRecursively(); tmp.mkdirs()
        try {
            var n = 0
            ZipInputStream(e.buffered(1 shl 16)).use { z -> while (true) { val x = z.nextEntry ?: break; if (x.isDirectory) continue; if (!vale.matches(x.name)) throw IOException("Ese archivo no es un respaldo de PachiNotas"); val f = File(tmp, x.name); f.parentFile!!.mkdirs(); f.outputStream().use { z.copyTo(it) }; n++ } }
            if (n == 0) throw IOException("Ese archivo no es un respaldo de PachiNotas")
            File(tmp, "notas").listFiles()?.forEach { if (it.name.endsWith(".n") && JSONObject(it.readText()).getString("id") + ".n" != it.name) throw IOException("El respaldo está dañado") }
            val c = File(tmp, "candado"); val cab = File(c, "candado.json"); val mio = File(candado, "candado.json"); var otro = false; var con = 0
            if (cab.exists()) {
                val suyo = JSONObject(cab.readText()); suyo.getString("llaveR")
                if (!mio.exists()) { candado.deleteRecursively(); con = c.listFiles()!!.count { it.name.endsWith(".n") }; if (!c.renameTo(candado)) throw IOException("No se pudo restaurar") }
                else if (JSONObject(mio.readText()).getString("cual") == suyo.getString("cual")) con = juntar(c, candado) else otro = true
            }
            return Resultado(juntar(File(tmp, "notas"), abiertas), con, otro)
        } finally { tmp.deleteRecursively() }
    }
    private fun juntar(de: File, a: File): Int { // primero los adjuntos, para que ninguna nota quede sin ellos
        a.mkdirs(); var n = 0
        de.listFiles()?.sortedBy { it.name.endsWith(".n") }?.forEach { f -> val d = File(a, f.name); if (f.name != "candado.json" && !d.exists()) { if (!f.renameTo(d)) throw IOException("No se pudo restaurar"); d.setLastModified(System.currentTimeMillis()); if (f.name.endsWith(".n")) n++ } }
        return n
    }
}
