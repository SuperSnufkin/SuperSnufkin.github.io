package org.supersnufkin.pachimicroos

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.zip.ZipInputStream

/** NES y Nintendo 64 con los juegos de la persona. El juego corre en C, en su propio hilo. */
object Juego {
    private val DIR get() = File(Datos.doc, "juegos")
    private val SIS = mapOf("nes" to "nes", "n64" to "n64", "z64" to "n64", "v64" to "n64")
    // Orden de botones de libretro
    private val BOT = mapOf("b" to 0, "y" to 1, "select" to 2, "start" to 3, "up" to 4, "down" to 5, "left" to 6, "right" to 7, "a" to 8, "x" to 9, "l" to 10, "r" to 11, "l2" to 12, "r2" to 13)
    private var n: String? = null; private var sis = "nes"; private var v: SurfaceView? = null; private var cx = 0; private var cy = 0; private var mando = false

    fun lista(): JSONArray = ja((DIR.listFiles() ?: emptyArray()).filter { it.isFile && it.extension.lowercase() in SIS }.sortedByDescending { maxOf(it.lastModified(), auto(it.name).lastModified()) }.map { jo("n" to it.name, "r" to it.name, "b" to it.length(), "t" to it.lastModified(), "s" to SIS[it.extension.lowercase()], "est" to if (auto(it.name).exists()) 1 else null) })
    private fun auto(n: String) = File(DIR, "$n.auto")
    private fun foto(n: String) = File(DIR, "$n.png")

    fun haz(p: Principal, a: JSONObject, bien: (Any?) -> Unit) {
        when (a.getString("o")) {
            "elige" -> return p.pideActividad(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)) { r, d ->
                val us = d?.clipData?.let { c -> (0 until c.itemCount).map { c.getItemAt(it).uri } } ?: listOfNotNull(d?.data)
                if (r != -1 || us.isEmpty()) bien(0) else Pachi.fondo.execute { val k = us.sumOf { u -> try { Pachi.app.contentResolver.openInputStream(u)!!.use { mete(Archiva.nombreDe(u).first, it) } } catch (e: Exception) { 0 } }; if (k == 0) p.js("aviso('Elige archivos .nes, .n64 o .z64')"); bien(k) } }
            "mete" -> { val f = Archiva.de(a.getString("r")); if (f.inputStream().use { mete(f.name, it) } == 0) falla("Ese archivo no es un juego de NES ni de Nintendo 64") }
            "abre" -> { abre(a); return bien(1) }
            "pausa" -> { Nativo.juegoPausa(true); Pachi.fondo.execute { guardaAuto() } }
            "sigue" -> Nativo.juegoPausa(false)
            "guarda" -> { val x = n ?: falla("No hay juego"); if (!Nativo.juegoGuarda(File(DIR, "$x.e${a.getInt("i")}").path)) falla("No se pudo guardar") }
            "carga" -> { val f = File(DIR, "${n}.e${a.getInt("i")}"); return bien(f.exists() && Nativo.juegoCarga(f.path)) }
            "rapido" -> Nativo.juegoRapido(if (a.optBoolean("v") || a.optInt("v") > 0) 3 else 1)
            "sonido" -> Nativo.juegoSonido(a.optBoolean("v"))
            "reinicia" -> Nativo.juegoReinicia()
            "cierra" -> cierra()
            "borra" -> { val x = a.getString("n"); require('/' !in x); DIR.listFiles()?.filter { it.name == x || it.name.startsWith("$x.") }?.forEach { it.delete() } }
        }
        bien(1)
    }
    private fun mete(n: String, i: java.io.InputStream): Int {
        val e = n.substringAfterLast('.').lowercase(); DIR.mkdirs()
        if (e == "zip") { var k = 0; val z = ZipInputStream(i); while (true) { val x = z.nextEntry ?: break; if (!x.isDirectory && x.name.substringAfterLast('.').lowercase() in SIS) k += mete(x.name.substringAfterLast('/'), z) }; return k }
        if (e !in SIS) return 0
        val b = i.readBytes(); if (b.size < 1000) return 0
        // Se mira el contenido, no solo el nombre.
        val bueno = if (e == "nes") b[0] == 'N'.code.toByte() && b[1] == 'E'.code.toByte() && b[2] == 'S'.code.toByte() else ((b[0].toInt() and 255) shl 24 or ((b[1].toInt() and 255) shl 16) or ((b[2].toInt() and 255) shl 8) or (b[3].toInt() and 255)) in setOf(0x80371240.toInt(), 0x37804012, 0x40123780)
        if (!bueno) return 0
        Datos.escribe(File(DIR, n), b); return 1
    }
    private fun abre(a: JSONObject) {
        cierra(); val x = a.getString("n"); require('/' !in x); val f = File(DIR, x); if (!f.exists()) falla("Ese juego ya no está")
        sis = SIS[f.extension.lowercase()] ?: falla("No es un juego")
        val lib = File(Pachi.app.applicationInfo.nativeLibraryDir, "libnucleo_$sis.so"); val s = File(Pachi.app.filesDir, "nucleo").apply { mkdirs() }
        Nativo.juegoSonido(a.optBoolean("son", true))
        Nativo.juegoAbre(lib.path, f.path, s.path, File(DIR, "$x.srm").path, auto(x).takeIf { it.exists() && !a.optBoolean("nuevo") }?.path)?.let { falla(it) }
        n = x; f.setLastModified(System.currentTimeMillis())
        v?.holder?.surface?.takeIf { it.isValid }?.let { Nativo.juegoSuperficie(it) }
        val hay = android.view.InputDevice.getDeviceIds().any { esMando(android.view.InputDevice.getDevice(it)) }; mando = hay; Pachi.evento("juego", jo("mando" to hay))
    }
    @Synchronized private fun guardaAuto() {
        val x = n ?: return; if (!Nativo.juegoGuarda(auto(x).path)) return
        val q = Nativo.juegoFoto() ?: return; val b = Bitmap.createBitmap(q, 2, q[0], q[0], q[1], Bitmap.Config.ARGB_8888)
        foto(x).outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 90, it) }
    }
    fun cierra() { if (n == null) return; try { guardaAuto() } catch (e: Exception) {}; n = null; Nativo.juegoCierra() }
    fun boton(b: String, on: Boolean) { when (b) { // los botones C van en la palanca derecha; L y Z como en el control
        "cu", "cd", "cl", "cr" -> { val k = if (on) 32767 else 0; when (b) { "cu" -> cy = -k; "cd" -> cy = k; "cl" -> cx = -k; else -> cx = k }; Nativo.ejeC(cx, cy) }
        "z" -> Nativo.boton(12, on); "b" -> Nativo.boton(if (sis == "n64") 1 else 0, on); "a" -> Nativo.boton(if (sis == "n64") 0 else 8, on)
        else -> BOT[b]?.let { Nativo.boton(it, on) } } }

    fun vista(c: Context): View = SurfaceView(c).also { s -> v = s
        s.holder.addCallback(object : SurfaceHolder.Callback {
            override fun surfaceCreated(h: SurfaceHolder) {}
            override fun surfaceChanged(h: SurfaceHolder, f: Int, w: Int, a: Int) { if (w > 4) Nativo.juegoSuperficie(h.surface) }
            override fun surfaceDestroyed(h: SurfaceHolder) { Nativo.juegoSuperficie(null) } }) }

    // ---- mandos de verdad y teclado
    private fun esMando(d: android.view.InputDevice?) = d != null && !d.isVirtual && (d.sources and android.view.InputDevice.SOURCE_GAMEPAD == android.view.InputDevice.SOURCE_GAMEPAD || d.sources and android.view.InputDevice.SOURCE_JOYSTICK == android.view.InputDevice.SOURCE_JOYSTICK)
    private fun hayMando() { if (!mando) { mando = true; Pachi.evento("juego", jo("mando" to true)) } }
    fun tecla(e: KeyEvent): Boolean {
        if (n == null) return false
        val g = e.isFromSource(android.view.InputDevice.SOURCE_GAMEPAD) || e.isFromSource(android.view.InputDevice.SOURCE_JOYSTICK)
        val b = when (e.keyCode) { KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_X -> "a"; KeyEvent.KEYCODE_BUTTON_B, KeyEvent.KEYCODE_BUTTON_X, KeyEvent.KEYCODE_Z -> "b"; KeyEvent.KEYCODE_BUTTON_START, KeyEvent.KEYCODE_ENTER -> "start"; KeyEvent.KEYCODE_BUTTON_SELECT, KeyEvent.KEYCODE_SHIFT_RIGHT -> "select"; KeyEvent.KEYCODE_BUTTON_L1 -> "l"; KeyEvent.KEYCODE_BUTTON_R1 -> "r"; KeyEvent.KEYCODE_BUTTON_L2, KeyEvent.KEYCODE_BUTTON_R2 -> "z"
            KeyEvent.KEYCODE_DPAD_UP -> "up"; KeyEvent.KEYCODE_DPAD_DOWN -> "down"; KeyEvent.KEYCODE_DPAD_LEFT -> "left"; KeyEvent.KEYCODE_DPAD_RIGHT -> "right"; else -> return false }
        if (g) hayMando(); if (e.repeatCount == 0) boton(b, e.action == KeyEvent.ACTION_DOWN); return true
    }
    private var cruz = 0
    fun palanca(e: MotionEvent): Boolean {
        if (n == null || !e.isFromSource(android.view.InputDevice.SOURCE_JOYSTICK) || e.action != MotionEvent.ACTION_MOVE) return false
        hayMando(); fun q(x: Float) = (if (Math.abs(x) < .15f) 0f else x) * 32767
        val x = e.getAxisValue(MotionEvent.AXIS_X); val y = e.getAxisValue(MotionEvent.AXIS_Y); Nativo.eje(q(x).toInt(), q(y).toInt()); Nativo.ejeC(q(e.getAxisValue(MotionEvent.AXIS_Z)).toInt(), q(e.getAxisValue(MotionEvent.AXIS_RZ)).toInt())
        val hx = e.getAxisValue(MotionEvent.AXIS_HAT_X).let { if (it == 0f && sis == "nes") x else it }; val hy = e.getAxisValue(MotionEvent.AXIS_HAT_Y).let { if (it == 0f && sis == "nes") y else it }
        val k = (if (hy < -.5) 1 else 0) or (if (hy > .5) 2 else 0) or (if (hx < -.5) 4 else 0) or (if (hx > .5) 8 else 0)
        listOf("up", "down", "left", "right").forEachIndexed { i, b -> if ((k xor cruz) shr i and 1 != 0) boton(b, k shr i and 1 != 0) }; cruz = k; return true
    }
}
