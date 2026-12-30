package org.supersnufkin.pachiarchivos

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.nio.charset.Charset
import java.nio.file.Files
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream

class Alto : Exception()

/** Trabajo con archivos, sin nada de Android para poder probarlo. Nunca encima un archivo existente. */
class Faena(private val avance: (hecho: Long, total: Long, nombre: String) -> Unit, private val alto: () -> Boolean) {
    private var hecho = 0L; private var total = 0L; private val b = ByteArray(1 shl 18)
    val tocados = ArrayList<String>()

    private fun ver() { if (alto()) throw Alto() }
    fun pesar(l: List<File>): Long { var s = 0L; for (f in l) recorrer(f) { s += it.length() }; return s }
    private fun enlace(f: File) = Files.isSymbolicLink(f.toPath())
    private fun recorrer(f: File, x: (File) -> Unit) { ver(); if (enlace(f)) return; if (f.isDirectory) f.listFiles()?.forEach { recorrer(it, x) } else x(f) }

    companion object {
        /** «foto.jpg» → «foto (1).jpg» si ya existe. */
        fun libre(dir: File, n: String, carpeta: Boolean = false): File {
            var f = File(dir, n); if (!f.exists()) return f
            val p = if (carpeta) -1 else n.lastIndexOf('.').let { if (it > 0) it else -1 }; val a = if (p < 0) n else n.substring(0, p); val e = if (p < 0) "" else n.substring(p); var i = 1
            while (f.exists()) f = File(dir, "$a (${i++})$e"); return f
        }
        fun nombreValido(n: String) = n.isNotBlank() && n.length <= 200 && n != "." && n != ".." && n.none { it == '/' || it < ' ' }
        fun dentro(f: File, dir: File) = f.canonicalPath == dir.canonicalPath || f.canonicalPath.startsWith(dir.canonicalPath + "/")
    }

    private fun copiarUno(de: File, a: File) {
        val t = File(a.parentFile, ".${a.name}.pachi-parte")
        try {
            de.inputStream().use { e -> t.outputStream().use { s -> while (true) { ver(); val n = e.read(b); if (n < 0) break; s.write(b, 0, n); hecho += n; avance(hecho, total, de.name) } } }
            if (t.length() != de.length()) throw IOException("La copia de ${de.name} quedó incompleta")
            t.setLastModified(de.lastModified()); if (!t.renameTo(a)) throw IOException("No se pudo crear ${a.name}")
            tocados.add(a.path)
        } finally { t.delete() }
    }
    private fun copiarArbol(de: File, a: File) {
        ver(); if (enlace(de)) return
        if (de.isDirectory) { if (!a.mkdirs() && !a.isDirectory) throw IOException("No se pudo crear la carpeta ${a.name}"); for (h in de.listFiles() ?: throw IOException("No se puede leer ${de.name}")) copiarArbol(h, File(a, h.name)); a.setLastModified(de.lastModified()) } else copiarUno(de, a)
    }
    private fun borrarArbol(f: File) { if (!enlace(f) && f.isDirectory) f.listFiles()?.forEach { borrarArbol(it) }; tocados.add(f.path); if (!f.delete() && f.exists()) throw IOException("No se pudo borrar ${f.name}") }

    private fun comprobar(l: List<File>, dir: File) { for (f in l) { if (!f.exists()) throw IOException("${f.name} ya no existe"); if (f.isDirectory && dentro(dir, f)) throw IOException("No se puede poner «${f.name}» dentro de sí misma") } }
    private fun cabe(n: Long, dir: File) { if (n + 20_000_000 > dir.usableSpace) throw IOException("No hay espacio suficiente") }

    fun copiar(l: List<File>, dir: File) { comprobar(l, dir); total = pesar(l); cabe(total, dir); for (f in l) { val a = libre(dir, f.name, f.isDirectory); try { copiarArbol(f, a) } catch (e: Exception) { if (a.isDirectory) borrarArbol(a); throw e } } }

    fun mover(l: List<File>, dir: File) {
        comprobar(l, dir); val resto = ArrayList<File>()
        for (f in l) { ver(); if (f.parentFile?.canonicalPath == dir.canonicalPath) continue; val a = libre(dir, f.name, f.isDirectory); if (f.renameTo(a)) { tocados.add(f.path); tocados.add(a.path) } else resto.add(f) }
        if (resto.isEmpty()) return
        total = pesar(resto); cabe(total, dir)
        for (f in resto) { val a = libre(dir, f.name, f.isDirectory); try { copiarArbol(f, a) } catch (e: Exception) { if (a.isDirectory) borrarArbol(a); throw e }; borrarArbol(f) } // el original se borra solo con la copia completa
    }

    fun borrar(l: List<File>) { total = l.size.toLong(); for (f in l) { ver(); borrarArbol(f); avance(++hecho, total, f.name) } }

    // ---------- papelera ----------
    private fun papelera(raiz: File) = File(raiz, ".PachiPapelera").apply { mkdirs(); File(this, ".nomedia").let { if (!it.exists()) try { it.createNewFile() } catch (e: Exception) {} } }
    fun lista(raiz: File): JSONArray = try { JSONArray(File(raiz, ".PachiPapelera/indice.json").readText()) } catch (e: Exception) { JSONArray() }
    private fun indice(raiz: File, a: JSONArray) { val t = File(papelera(raiz), "indice.tmp"); t.writeText(a.toString()); t.renameTo(File(papelera(raiz), "indice.json")) }
    fun tirar(l: List<File>, raiz: File, ahora: Long) {
        val p = papelera(raiz); var a = lista(raiz); total = l.size.toLong()
        try { for ((k, f) in l.withIndex()) { ver(); if (dentro(p, f)) throw IOException("Esa carpeta contiene la papelera"); val c = File(p, "$ahora-$k"); if (!c.mkdirs()) throw IOException("No se pudo usar la papelera"); val peso = pesar(listOf(f)); val esDir = f.isDirectory
            a.put(JSONObject().put("id", c.name).put("de", f.path).put("t", ahora).put("b", peso).put("d", esDir)); indice(raiz, a)
            if (!f.renameTo(File(c, f.name))) { val q = JSONArray(); for (i in 0 until a.length() - 1) q.put(a.get(i)); a = q; c.delete(); throw IOException("No se pudo mover «${f.name}» a la papelera") }
            tocados.add(f.path); avance(++hecho, total, f.name) } } finally { indice(raiz, a) }
    }
    fun restaurar(ids: Set<String>, raiz: File) {
        val p = papelera(raiz); val a = lista(raiz); val q = JSONArray()
        for (i in 0 until a.length()) { val o = a.getJSONObject(i); if (o.getString("id") !in ids) { q.put(o); continue }
            val de = File(o.getString("de")); val c = File(p, o.getString("id")); val f = File(c, de.name); if (!f.exists()) continue
            de.parentFile?.mkdirs(); val a2 = libre(de.parentFile!!, de.name, f.isDirectory); if (f.renameTo(a2)) { tocados.add(a2.path); c.delete() } else q.put(o) }
        indice(raiz, q)
    }
    fun vaciar(ids: Set<String>?, raiz: File) { val p = papelera(raiz); val a = lista(raiz); val q = JSONArray(); for (i in 0 until a.length()) { val o = a.getJSONObject(i); if (ids != null && o.getString("id") !in ids) q.put(o) else { val c = File(p, o.getString("id")); if (c.exists()) borrarArbol(c) } }; indice(raiz, q); tocados.clear() }

    // ---------- ZIP ----------
    fun comprimir(l: List<File>, z: File) {
        total = pesar(l); cabe(total / 2, z.parentFile!!); val t = File(z.parentFile, ".${z.name}.pachi-parte")
        try {
            ZipOutputStream(t.outputStream().buffered(1 shl 16)).use { s -> for (f in l) meter(s, f, f.name, z) }
            if (!t.renameTo(z)) throw IOException("No se pudo crear ${z.name}"); tocados.add(z.path)
        } finally { t.delete() }
    }
    private fun meter(s: ZipOutputStream, f: File, n: String, z: File) {
        ver(); if (enlace(f) || f.path == z.path || f.name.endsWith(".pachi-parte")) return
        if (f.isDirectory) { s.putNextEntry(ZipEntry("$n/").apply { time = f.lastModified() }); s.closeEntry(); f.listFiles()?.forEach { meter(s, it, "$n/${it.name}", z) }; return }
        s.putNextEntry(ZipEntry(n).apply { time = f.lastModified() })
        f.inputStream().use { e -> while (true) { ver(); val k = e.read(b); if (k < 0) break; s.write(b, 0, k); hecho += k; avance(hecho, total, f.name) } }; s.closeEntry()
    }
    private fun abrirZip(z: File): ZipFile {
        z.inputStream().use { val c = ByteArray(8); if (it.read(c) == 8 && c[0] == 'P'.code.toByte() && c[2].toInt() == 3 && c[6].toInt() and 1 == 1) throw IOException("El ZIP tiene contraseña y PachiArchivos todavía no puede abrirlo") }
        try { return ZipFile(z) } catch (e: IllegalArgumentException) { /* nombres en una codificación antigua */ } catch (e: java.util.zip.ZipException) { if (e.message?.contains("encod", true) != true && e.message?.contains("CEN", true) != true) throw IOException("El ZIP está dañado o no es un ZIP") }
        return try { ZipFile(z, Charset.forName("IBM437")) } catch (e: Exception) { throw IOException("El ZIP está dañado o no es un ZIP") }
    }
    fun contenido(z: File): JSONArray = abrirZip(z).use { q -> val a = JSONArray(); for (e in q.entries()) { if (!e.isDirectory) a.put(JSONObject().put("n", e.name).put("t", maxOf(0L, e.size))); if (a.length() >= 2000) break }; a }
    fun extraer(z: File, dir: File) {
        abrirZip(z).use { q ->
            val l = q.entries().toList(); if (l.isEmpty()) throw IOException("El ZIP está vacío")
            total = l.sumOf { maxOf(0L, it.size) }; if (!dir.mkdirs() && !dir.isDirectory) throw IOException("No se pudo crear la carpeta"); cabe(total, dir)
            try {
                for (e in l) { ver(); val f = File(dir, e.name.replace('\\', '/'))
                    if (!f.canonicalPath.startsWith(dir.canonicalPath + "/")) { if (e.isDirectory) continue; throw IOException("El ZIP intenta escribir fuera de su carpeta. No se extrajo.") }
                    if (e.isDirectory) { f.mkdirs(); continue }
                    f.parentFile!!.mkdirs(); var n0 = 0L; val a = if (f.exists()) libre(f.parentFile!!, f.name) else f
                    try { q.getInputStream(e).use { s -> a.outputStream().use { o -> while (true) { ver(); val k = s.read(b); if (k < 0) break; o.write(b, 0, k); hecho += k; n0 += k; if (e.size >= 0 && n0 > e.size) throw IOException("El ZIP está dañado"); avance(hecho, total, f.name) } } }
                    } catch (x: java.util.zip.ZipException) { throw IOException(if (x.message?.contains("encrypt", true) == true) "El ZIP tiene contraseña y PachiArchivos todavía no puede abrirlo" else "El ZIP está dañado") }
                    if (e.time > 0) a.setLastModified(e.time); tocados.add(a.path) }
            } catch (x: Exception) { tocados.clear(); borrarArbol(dir); throw x }
        }
    }
}
