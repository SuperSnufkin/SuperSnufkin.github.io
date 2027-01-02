"""Mira si hay OpenGL antes de que arranque Qt, que sin él se cierra en seco.

Pasa en máquinas virtuales, escritorios remotos y distros sin los controladores de Mesa.
Ahí todo se dibuja por software: más lento, pero funciona.
"""
import ctypes as C
import os
import select
import sys


def _prueba():
    """Lo mismo que pedirá Qt: una configuración y un contexto."""
    X, G = C.CDLL("libX11.so.6"), C.CDLL("libGL.so.1")
    X.XOpenDisplay.restype = C.c_void_p
    d = X.XOpenDisplay(None)
    if not d:
        return True  # no es X11: que Qt decida
    G.glXChooseFBConfig.restype = C.POINTER(C.c_void_p)
    G.glXChooseFBConfig.argtypes = [C.c_void_p, C.c_int, C.POINTER(C.c_int), C.POINTER(C.c_int)]
    G.glXCreateNewContext.restype = C.c_void_p
    G.glXCreateNewContext.argtypes = [C.c_void_p, C.c_void_p, C.c_int, C.c_void_p, C.c_int]
    n = C.c_int()
    # GLX_RED, GREEN y BLUE ≥ 8, GLX_DOUBLEBUFFER
    f = G.glXChooseFBConfig(d, X.XDefaultScreen(C.c_void_p(d)), (C.c_int * 9)(8, 8, 9, 8, 10, 8, 5, 1, 0), C.byref(n))
    return bool(f and n.value and G.glXCreateNewContext(d, f[0], 0x8014, None, 1))


def hay_opengl():
    """En un proceso aparte: un controlador roto puede cerrarlo sin avisar."""
    r, w = os.pipe()
    p = os.fork()
    if not p:
        try:
            nada = os.open(os.devnull, os.O_WRONLY)
            os.dup2(nada, 2)
            os.write(w, b"1" if _prueba() else b"0")
        except BaseException:
            os.write(w, b"0")
        os._exit(0)
    os.close(w)
    listo = select.select([r], [], [], 8)[0]
    v = os.read(r, 1) if listo else b""
    os.close(r)
    if not listo:
        os.kill(p, 9)
    os.waitpid(p, 0)
    return v == b"1"


def prepara():
    """True si se dibuja por software."""
    if not sys.platform.startswith("linux") or not os.environ.get("DISPLAY") or os.environ.get("QT_QPA_PLATFORM", "xcb") != "xcb":
        return False
    if hay_opengl():
        return False
    os.environ["QT_XCB_GL_INTEGRATION"] = "none"
    os.environ["QT_QUICK_BACKEND"] = "software"
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu --autoplay-policy=no-user-gesture-required"
    return True
