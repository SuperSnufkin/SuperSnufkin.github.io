"""Sonido directo, para procesos sin Qt: PulseAudio o PipeWire y, si no hay, ALSA con PortAudio."""
import ctypes as C
import os
import sys

import numpy as np

_L = None


class _Spec(C.Structure):
    _fields_ = [("format", C.c_int), ("rate", C.c_uint32), ("channels", C.c_uint8)]


class _Buf(C.Structure):
    _fields_ = [(n, C.c_uint32) for n in ("maxlength", "tlength", "prebuf", "minreq", "fragsize")]


def _pulse():
    global _L
    if _L is None:
        from core.system import lib
        for r in (lib("libpulse-simple.so.0"), "libpulse-simple.so.0"):
            try:
                _L = C.CDLL(r)
                break
            except OSError:
                _L = False
        if _L:
            _L.pa_simple_new.restype = C.c_void_p
            _L.pa_simple_get_latency.restype = C.c_uint64
            for n in ("write", "read"):
                getattr(_L, "pa_simple_" + n).argtypes = [C.c_void_p, C.c_void_p, C.c_size_t, C.c_void_p]
            for n in ("free", "flush", "drain", "get_latency"):
                getattr(_L, "pa_simple_" + n).argtypes = [C.c_void_p, C.c_void_p][:1 if n == "free" else 2]
    return _L


class Hilo:
    """Una salida o una entrada de sonido que espera su turno (float de 32 bits)."""

    def __init__(self, hz, canales, graba=False, ms=60, nombre="PachiMicroOS"):
        self.c, self.graba, self.s, self.sd = canales, graba, None, None
        L = _pulse()
        if L:
            n = -1 & 0xffffffff
            b = int(hz * ms / 1000) * canales * 4
            self.s = L.pa_simple_new(None, b"PachiMicroOS", C.c_int(2 if graba else 1), None, nombre.encode(), C.byref(_Spec(5, hz, canales)), None, C.byref(_Buf(n, n if graba else b, n, n, b if graba else n)), None)
        if not self.s:
            # Sin PulseAudio, PipeWire ni ALSA configurados, PortAudio cerraría el programa.
            if sys.platform.startswith("linux") and not any(map(os.path.exists, (os.environ.get("ALSA_CONFIG_PATH", ""), "/usr/share/alsa/alsa.conf"))):
                raise OSError("no hay sonido en este equipo")
            import sounddevice as sd
            self.sd = (sd.InputStream if graba else sd.OutputStream)(hz, channels=canales, dtype="float32", latency=ms / 1000)
            self.sd.start()

    def escribe(self, a):
        a = np.ascontiguousarray(a, np.float32)
        if self.s:
            if _L.pa_simple_write(self.s, a.ctypes.data, a.nbytes, None) < 0:
                raise OSError("se perdió la salida de sonido")
        else:
            self.sd.write(a)

    def lee(self, n):
        if not self.s:
            return self.sd.read(n)[0]
        a = np.empty((n, self.c), np.float32)
        if _L.pa_simple_read(self.s, a.ctypes.data, a.nbytes, None) < 0:
            raise OSError("se perdió el micrófono")
        return a

    def atraso(self):
        """Segundos que faltan para que suene lo último que se escribió."""
        if not self.s:
            return self.sd.latency
        v = _L.pa_simple_get_latency(self.s, None)
        return 0 if v > 1 << 60 else v / 1e6

    def cierra(self):
        """Hay que llamarla desde el mismo hilo que lee o escribe."""
        if self.s:
            None if self.graba else _L.pa_simple_flush(self.s, None)
            _L.pa_simple_free(self.s)
            self.s = None
        elif self.sd:
            self.sd.abort()
            self.sd.close()
            self.sd = None
