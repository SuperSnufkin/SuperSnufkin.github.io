// PachiRAW. GPL-3.0-or-later
package com.supersnufkin.pachiraw

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.view.View

/** Dibuja la foto debajo de la interfaz: la imagen completa y, al ampliar, el detalle encima. */
class FotoView(c: Context) : View(c) {
    private val zona = RectF()
    private val foto = RectF()
    private val dst = RectF()
    private val lapiz = Paint(Paint.FILTER_BITMAP_FLAG)
    private var base: Bitmap? = null
    private var det: Bitmap? = null
    private val detR = FloatArray(4)

    fun coloca(v: FloatArray) { foto.set(v[0], v[1], v[0] + v[2], v[1] + v[3]); zona.set(v[4], v[5], v[4] + v[6], v[5] + v[7]); invalidate() }
    fun ponBase(b: Bitmap?) { base = b; invalidate() }
    fun ponDetalle(b: Bitmap?, x: Float, y: Float, w: Float, h: Float) { det = b; detR[0] = x; detR[1] = y; detR[2] = w; detR[3] = h; invalidate() }
    fun limpia() { base = null; det = null; invalidate() }

    override fun onDraw(c: Canvas) {
        c.drawColor(0xFF111111.toInt())
        val b = base ?: return
        c.save(); c.clipRect(zona)
        c.drawBitmap(b, null, foto, lapiz)
        det?.let {
            dst.set(foto.left + detR[0] * foto.width(), foto.top + detR[1] * foto.height(), foto.left + (detR[0] + detR[2]) * foto.width(), foto.top + (detR[1] + detR[3]) * foto.height())
            c.drawBitmap(it, null, dst, lapiz)
        }
        c.restore()
    }
}
