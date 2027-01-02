package com.supersnufkin.pachicut

import android.opengl.*

/** Contexto GLES 3 con superficies de ventana, de codificador o fuera de pantalla. */
class Egl {
    private val d: EGLDisplay = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY)
    private val cfg: EGLConfig
    private val ctx: EGLContext
    private val nada: EGLSurface
    init {
        val v = IntArray(2); check(EGL14.eglInitialize(d, v, 0, v, 1)) { "EGL no inició" }
        val c = arrayOfNulls<EGLConfig>(1); val n = IntArray(1)
        EGL14.eglChooseConfig(d, intArrayOf(EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8, EGL14.EGL_ALPHA_SIZE, 8, EGL14.EGL_RENDERABLE_TYPE, 0x40, EGL14.EGL_SURFACE_TYPE, EGL14.EGL_WINDOW_BIT or EGL14.EGL_PBUFFER_BIT, 0x3142, 1, EGL14.EGL_NONE), 0, c, 0, 1, n, 0)
        cfg = c[0] ?: throw IllegalStateException("Sin configuración EGL")
        ctx = EGL14.eglCreateContext(d, cfg, EGL14.EGL_NO_CONTEXT, intArrayOf(EGL14.EGL_CONTEXT_CLIENT_VERSION, 3, EGL14.EGL_NONE), 0)
        check(ctx != EGL14.EGL_NO_CONTEXT) { "Sin contexto GLES 3" }
        nada = EGL14.eglCreatePbufferSurface(d, cfg, intArrayOf(EGL14.EGL_WIDTH, 2, EGL14.EGL_HEIGHT, 2, EGL14.EGL_NONE), 0)
        usa(null)
    }
    fun ventana(s: Any): EGLSurface { val e = EGL14.eglCreateWindowSurface(d, cfg, s, intArrayOf(EGL14.EGL_NONE), 0); check(e != null && e != EGL14.EGL_NO_SURFACE) { "Sin superficie: " + EGL14.eglGetError() }; return e }
    fun usa(s: EGLSurface?) { check(EGL14.eglMakeCurrent(d, s ?: nada, s ?: nada, ctx)) { "eglMakeCurrent: " + EGL14.eglGetError() } }
    fun muestra(s: EGLSurface): Boolean = EGL14.eglSwapBuffers(d, s)
    fun tiempo(s: EGLSurface, ns: Long) { EGLExt.eglPresentationTimeANDROID(d, s, ns) }
    fun quita(s: EGLSurface) { usa(null); EGL14.eglDestroySurface(d, s) }
    fun cierra() { EGL14.eglMakeCurrent(d, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT); EGL14.eglDestroySurface(d, nada); EGL14.eglDestroyContext(d, ctx); EGL14.eglReleaseThread() }
}
