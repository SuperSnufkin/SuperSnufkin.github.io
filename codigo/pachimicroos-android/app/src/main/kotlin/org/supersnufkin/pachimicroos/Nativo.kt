package org.supersnufkin.pachimicroos

import android.view.Surface

/** Lo que está escrito en C: la consola y el motor de los emuladores. */
object Nativo {
    init { System.loadLibrary("pachi") }
    external fun ptyAbre(cmd: String, dir: String, env: Array<String>, cols: Int, filas: Int): IntArray?
    external fun ptyLee(fd: Int, b: ByteArray): Int
    external fun ptyEscribe(fd: Int, b: ByteArray)
    external fun ptyTam(fd: Int, cols: Int, filas: Int)
    external fun ptyCierra(fd: Int, pid: Int)
    // emulador
    external fun juegoAbre(nucleo: String, rom: String, carpeta: String, sram: String, estado: String?): String?
    external fun juegoCierra()
    external fun juegoSuperficie(s: Surface?)
    external fun juegoPausa(v: Boolean)
    external fun juegoRapido(v: Int)
    external fun juegoSonido(v: Boolean)
    external fun juegoReinicia()
    external fun juegoGuarda(r: String): Boolean
    external fun juegoCarga(r: String): Boolean
    external fun juegoFoto(): IntArray?
    external fun boton(id: Int, v: Boolean)
    external fun eje(x: Int, y: Int)
    external fun ejeC(x: Int, y: Int)
}
