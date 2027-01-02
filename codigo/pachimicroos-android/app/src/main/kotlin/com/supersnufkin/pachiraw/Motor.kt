// PachiRAW. Copyright (C) 2026 Israel G. Bistrain y Pachi. GPL-3.0-or-later
package com.supersnufkin.pachiraw

import java.nio.ByteBuffer

/** Puente con el motor nativo (cpp/motor.cpp). */
object Motor {
    init { System.loadLibrary("pachiraw") }
    val hilos: Int = Runtime.getRuntime().availableProcessors().coerceIn(2, 8)
    external fun nombres(): String
    external fun error(): String
    external fun abrir(fd: Int, hilos: Int): Long
    external fun abrirRgb(b: ByteBuffer, w: Int, h: Int, paso: Int, hilos: Int): Long
    external fun cerrar(h: Long)
    external fun info(h: Long): String
    external fun medida(h: Long, p: FloatArray): IntArray
    external fun render(h: Long, p: FloatArray, x: Float, y: Float, w: Float, a: Float, ancho: Int, alto: Int, b: ByteBuffer, hist: IntArray?): Boolean
    external fun auto_(h: Long, p: FloatArray): FloatArray
    external fun gotero(h: Long, p: FloatArray, x: Float, y: Float): FloatArray
    external fun tiff(h: Long, p: FloatArray, fd: Int, ancho: Int, alto: Int, marca: ByteBuffer?, mw: Int, mh: Int, xy: IntArray?): Boolean
    external fun miniatura(fd: Int, med: IntArray): ByteArray?
}
