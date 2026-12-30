package org.supersnufkin.pachinotas

import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.PBEKeySpec
import javax.crypto.spec.SecretKeySpec

/**
 * Candado de las notas y el diario. Sin nada de Android para poder probarlo.
 *
 * Una llave maestra al azar cifra todo con AES-256-GCM. Esa llave se guarda dos veces, cifrada con la
 * contraseña y con la clave de recuperación; ninguna de las dos se guarda. Cada nota y cada adjunto es
 * un archivo con su propia llave (HMAC de la maestra con un identificador al azar), cifrado en bloques
 * numerados: si alguien cambia, corta o reordena un bloque, no abre.
 */
class Boveda(val dir: File) {
    class Mala : Exception()
    companion object {
        const val BLOQUE = 1 shl 18; const val VUELTAS = 400_000; private const val VUELTAS_R = 20_000
        private const val CABEZA = 32; private val MAGIA = "PACHICD1".toByteArray(); private const val LETRAS = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
        private val azar = SecureRandom()
        fun bytes(n: Int) = ByteArray(n).also { azar.nextBytes(it) }
        fun hex(b: ByteArray) = b.joinToString("") { "%02x".format(it) }
        fun deHex(s: String) = ByteArray(s.length / 2) { s.substring(it * 2, it * 2 + 2).toInt(16).toByte() }
        fun claveNueva(): String = (1..20).map { LETRAS[azar.nextInt(32)] }.joinToString("").chunked(4).joinToString("-")
        fun limpiarClave(s: String) = s.uppercase().map { when (it) { 'O' -> '0'; 'I', 'L' -> '1'; else -> it } }.filter { it in LETRAS }.joinToString("")
        private fun derivar(p: String, sal: ByteArray, n: Int): ByteArray { val e = PBEKeySpec(p.toCharArray(), sal, n, 256); try { return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(e).encoded } finally { e.clearPassword() } }
        private fun gcm(modo: Int, k: ByteArray, iv: ByteArray, aad: ByteArray): Cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(modo, SecretKeySpec(k, "AES"), GCMParameterSpec(128, iv)); updateAAD(aad) }
        fun deArchivo(maestra: ByteArray, id: ByteArray): ByteArray = Mac.getInstance("HmacSHA256").run { init(SecretKeySpec(maestra, "HmacSHA256")); doFinal(id) }
        private fun iv(n: Long): ByteArray = ByteBuffer.allocate(12).putInt(0).putLong(n).array()

        /** Cifra y devuelve la huella SHA-256 de lo que entró. */
        fun cifrar(maestra: ByteArray, e: InputStream, tam: Long, s: OutputStream, avance: (Long) -> Unit = {}): ByteArray {
            val id = bytes(16); val k = deArchivo(maestra, id); val largo = ByteBuffer.allocate(8).putLong(tam).array(); s.write(MAGIA); s.write(id); s.write(largo)
            val h = MessageDigest.getInstance("SHA-256"); val b = ByteArray(BLOQUE); var n = 0L; var hecho = 0L
            while (hecho < tam) {
                val q = minOf(BLOQUE.toLong(), tam - hecho).toInt(); var l = 0
                while (l < q) { val x = e.read(b, l, q - l); if (x < 0) throw IOException("El archivo cambió mientras se guardaba"); l += x }
                h.update(b, 0, q); s.write(gcm(Cipher.ENCRYPT_MODE, k, iv(n++), largo).doFinal(b, 0, q)); hecho += q; avance(hecho)
            }
            if (e.read() >= 0) throw IOException("El archivo cambió mientras se guardaba")
            return h.digest()
        }
    }

    /** Lee un archivo cifrado desde cualquier punto, para poder adelantar grabaciones. */
    class Lector(f: File, maestra: ByteArray) : java.io.Closeable {
        private val r = RandomAccessFile(f, "r"); private val k: ByteArray; private val largo = ByteArray(8); val tam: Long
        private var n = -1L; private var b = ByteArray(0)
        init {
            try {
                val c = ByteArray(24); r.readFully(c); if (!c.copyOf(8).contentEquals(MAGIA)) throw IOException("formato"); r.readFully(largo)
                k = deArchivo(maestra, c.copyOfRange(8, 24)); tam = ByteBuffer.wrap(largo).long
                val q = (tam + BLOQUE - 1) / BLOQUE; if (tam < 0 || r.length() != CABEZA + tam + q * 16) throw IOException("El archivo está incompleto")
            } catch (e: Exception) { r.close(); throw e }
        }
        @Synchronized fun leer(p: Long, x: ByteArray, o: Int, l: Int): Int {
            if (p >= tam) return -1; var hecho = 0
            while (hecho < l && p + hecho < tam) {
                val q = (p + hecho) / BLOQUE
                if (q != n) { r.seek(CABEZA + q * (BLOQUE + 16L)); val c = ByteArray((minOf(BLOQUE.toLong(), tam - q * BLOQUE) + 16).toInt()); r.readFully(c); b = gcm(Cipher.DECRYPT_MODE, k, iv(q), largo).doFinal(c); n = q }
                val d = ((p + hecho) % BLOQUE).toInt(); val m = minOf(l - hecho, b.size - d); System.arraycopy(b, d, x, o + hecho, m); hecho += m
            }
            return hecho
        }
        fun todo(): ByteArray { if (tam > 600_000_000) throw IOException("demasiado grande"); return ByteArray(tam.toInt()).also { leer(0, it, 0, it.size) } }
        fun pasar(s: OutputStream, avance: (Long) -> Unit = {}) { val x = ByteArray(BLOQUE); var p = 0L; while (p < tam) { val n = leer(p, x, 0, x.size); s.write(x, 0, n); p += n; avance(p) } }
        override fun close() { r.close(); b.fill(0) }
    }

    @Volatile var llave: ByteArray? = null; private set
    private val cab = File(dir, "candado.json")
    val existe get() = cab.exists()
    val abierta get() = llave != null

    private fun envolver(k: ByteArray, m: ByteArray): String { val v = bytes(12); return hex(v) + hex(gcm(Cipher.ENCRYPT_MODE, k, v, MAGIA).doFinal(m)) }
    private fun abrirSobre(k: ByteArray, s: String): ByteArray { val b = deHex(s); try { return gcm(Cipher.DECRYPT_MODE, k, b.copyOf(12), MAGIA).doFinal(b, 12, b.size - 12) } catch (e: javax.crypto.AEADBadTagException) { throw Mala() } }
    /** Dice de qué candado es una llave o un respaldo, sin revelar la llave. */
    private fun cualEs(m: ByteArray) = hex(deArchivo(m, "PachiNotas".toByteArray()).copyOf(16))
    private fun ponerCabecera(m: ByteArray, clave: String, rec: String?) {
        val a = if (cab.exists()) JSONObject(cab.readText()) else JSONObject(); val s = bytes(16)
        a.put("v", 1).put("cual", cualEs(m)).put("vueltas", VUELTAS).put("sal", hex(s)).put("llave", envolver(derivar(clave, s, VUELTAS), m))
        if (rec != null) { val z = bytes(16); a.put("salR", hex(z)).put("vueltasR", VUELTAS_R).put("llaveR", envolver(derivar(limpiarClave(rec), z, VUELTAS_R), m)) }
        escribirBien(cab) { it.write(a.toString().toByteArray()) }
    }

    /** Crea el candado y devuelve la clave de recuperación, que solo se muestra esta vez. */
    fun crear(clave: String): String { if (existe) throw IllegalStateException(); dir.mkdirs(); val m = bytes(32); val r = claveNueva(); ponerCabecera(m, clave, r); llave = m; return r }
    fun abrir(clave: String) { val a = JSONObject(cab.readText()); llave = abrirSobre(derivar(clave, deHex(a.getString("sal")), a.getInt("vueltas")), a.getString("llave")) }
    /** Abre con la llave que devolvió la huella. */
    fun abrirCon(m: ByteArray) { if (JSONObject(cab.readText()).getString("cual") != cualEs(m)) throw Mala(); llave = m }
    /** Abre con la clave de recuperación y cambia la contraseña. Devuelve una clave de recuperación nueva. */
    fun recuperar(rec: String, nueva: String): String { val a = JSONObject(cab.readText()); val m = abrirSobre(derivar(limpiarClave(rec), deHex(a.getString("salR")), a.getInt("vueltasR")), a.getString("llaveR")); val r = claveNueva(); ponerCabecera(m, nueva, r); llave = m; return r }
    fun cambiar(vieja: String, nueva: String) { val a = JSONObject(cab.readText()); ponerCabecera(abrirSobre(derivar(vieja, deHex(a.getString("sal")), a.getInt("vueltas")), a.getString("llave")), nueva, null) }
    fun cerrar() { llave = null }
    fun destruir() { cerrar(); dir.deleteRecursively() }
}

/** Escribe completo o no escribe: si algo falla a la mitad queda el archivo anterior. */
fun escribirBien(f: File, x: (OutputStream) -> Unit) { val t = File(f.path + ".tmp"); try { FileOutputStream(t).use { x(it); it.fd.sync() }; if (!t.renameTo(f)) throw IOException("No se pudo guardar") } finally { t.delete() } }
