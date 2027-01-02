"""Emulador de NES y Nintendo 64 en un proceso aparte: si un juego falla, PachiMicroOS sigue.

Uso: python emulador.py consola juego memoria_compartida carpeta_de_partidas opciones.json
La imagen va por la memoria compartida; las órdenes llegan por la entrada, una por línea en JSON."""
import ctypes as C
import json
import mmap
import os
import struct
import sys
import time
import zlib
from collections import deque

NUCLEO = {"nes": "nestopia_libretro.so", "n64": "mupen64plus_next_libretro.so"}
CAB, TOPE = 256, 1440 * 1080 * 4
TAM = CAB + 2 * TOPE
# cabecera: cuadro, ancho, alto, cuál de los dos, aspecto, cuadros por segundo | en 64: mandos (4 × botones, lx, ly, rx, ry)
FMT, MANDO = "<IIIIff", "<Ihhhh"
B_ = C.c_bool
ENV, VID, AUD, AUDB, POLL, INP = C.CFUNCTYPE(B_, C.c_uint, C.c_void_p), C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t), C.CFUNCTYPE(None, C.c_int16, C.c_int16), C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t), C.CFUNCTYPE(None), C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)
LOG, FBO, PROC = C.CFUNCTYPE(None, C.c_int, C.c_char_p), C.CFUNCTYPE(C.c_size_t), C.CFUNCTYPE(C.c_void_p, C.c_char_p)


class Info(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]


class Medida(C.Structure):
    _fields_ = [("w", C.c_uint), ("h", C.c_uint), ("mw", C.c_uint), ("mh", C.c_uint), ("asp", C.c_float)]


class AV(C.Structure):
    _fields_ = [("g", Medida), ("fps", C.c_double), ("hz", C.c_double)]


class Var(C.Structure):
    _fields_ = [("k", C.c_char_p), ("v", C.c_char_p)]


class HW(C.Structure):
    _fields_ = [("tipo", C.c_int), ("reset", C.c_void_p), ("fbo", C.c_void_p), ("proc", C.c_void_p), ("prof", B_), ("sten", B_), ("abajo", B_), ("may", C.c_uint), ("men", C.c_uint), ("cache", B_), ("destroy", C.c_void_p), ("debug", B_)]


def dice(**k):
    SAL.write(json.dumps(k) + "\n")
    SAL.flush()


class Grafica:
    """Contexto OpenGL sin ventana para los juegos de 64."""

    def __init__(self, hw):
        from PySide6.QtGui import QOffscreenSurface, QOpenGLContext, QSurfaceFormat
        f = QSurfaceFormat()
        f.setRenderableType(QSurfaceFormat.OpenGL)
        f.setVersion(hw.may or 3, hw.men or 3)
        f.setProfile(QSurfaceFormat.CoreProfile if hw.tipo == 3 else QSurfaceFormat.CompatibilityProfile)
        f.setDepthBufferSize(24)
        self.c = QOpenGLContext()
        self.c.setFormat(f)
        if not self.c.create() or self.c.format().version() < ((3, 3) if hw.tipo == 3 else (2, 1)) or self.c.isOpenGLES():
            raise RuntimeError("sin OpenGL 3.3")
        self.s = QOffscreenSurface()
        self.s.setFormat(self.c.format())
        self.s.create()
        if not self.c.makeCurrent(self.s):
            raise RuntimeError("sin OpenGL")
        U, I, P = C.c_uint, C.c_int, C.c_void_p
        g = lambda n, *a: setattr(self, n, C.CFUNCTYPE(*a)(self.dir(n)))
        for n in ("glGenFramebuffers", "glGenTextures", "glGenRenderbuffers"):
            g(n, None, I, P)
        for n in ("glBindFramebuffer", "glBindTexture", "glBindRenderbuffer"):
            g(n, None, U, U)
        g("glTexImage2D", None, U, I, I, I, I, I, U, U, P)
        g("glTexParameteri", None, U, U, I)
        g("glFramebufferTexture2D", None, U, U, U, U, I)
        g("glRenderbufferStorage", None, U, U, I, I)
        g("glFramebufferRenderbuffer", None, U, U, U, U)
        g("glCheckFramebufferStatus", U, U)
        g("glReadPixels", None, I, I, I, I, U, U, P)
        g("glPixelStorei", None, U, I)
        g("glGetString", C.c_char_p, U)
        self.marca = (self.glGetString(0x1F01) or b"?").decode(errors="replace")
        self.lenta = any(x in self.marca.lower() for x in ("llvmpipe", "softpipe", "swrast"))

    def dir(self, n):
        a = self.c.getProcAddress(n.encode() if isinstance(n, str) else n)
        return int(a) if a else 0

    def lienzo(self, w, h):
        self.w, self.h = w, h
        n = C.c_uint()
        self.glGenTextures(1, C.byref(n))
        self.tex = n.value
        self.glBindTexture(0x0DE1, self.tex)
        self.glTexImage2D(0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, None)
        for k in (0x2801, 0x2800):
            self.glTexParameteri(0x0DE1, k, 0x2601)
        self.glGenRenderbuffers(1, C.byref(n))
        self.glBindRenderbuffer(0x8D41, n.value)
        self.glRenderbufferStorage(0x8D41, 0x88F0, w, h)
        self.glGenFramebuffers(1, C.byref(m := C.c_uint()))
        self.fbo = m.value
        self.glBindFramebuffer(0x8D40, self.fbo)
        self.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, self.tex, 0)
        self.glFramebufferRenderbuffer(0x8D40, 0x821A, 0x8D41, n.value)
        if self.glCheckFramebufferStatus(0x8D40) != 0x8CD5:
            raise RuntimeError("framebuffer")
        self.glBindTexture(0x0DE1, 0)
        self.glBindFramebuffer(0x8D40, 0)

    def lee(self, dest, w, h):
        self.glBindFramebuffer(0x8CA8, self.fbo)
        for k, v in ((0x0D05, 4), (0x0D02, 0), (0x0D03, 0), (0x0D04, 0)):
            self.glPixelStorei(k, v)
        self.glReadPixels(0, 0, w, h, 0x80E1, 0x1401, dest)


class Emulador:
    def __init__(self, consola, juego, memoria, carpeta, op):
        self.con, self.juego, self.dir, self.op = consola, juego, carpeta, op
        self.base = os.path.join(carpeta, os.path.splitext(os.path.basename(juego))[0])
        f = os.open(memoria, os.O_RDWR)
        self.m = mmap.mmap(f, TAM)
        self.ptr = C.addressof(C.c_char.from_buffer(self.m))
        self.n, self.fmt, self.graf, self.hw, self.asp, self.wh = 0, 0, None, None, 0, (0, 0)
        self.son, self.pausa, self.turbo, self.atras, self.vol, self.mudo = bytearray(), False, False, False, op.get("vol", 80), False
        self.memo, self.fps, self.cu, self.t_f = deque(maxlen=900), 0.0, 0, time.perf_counter()
        d = os.environ.get('PACHI_LIB') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib")
        self.l = C.CDLL(os.path.join(d, NUCLEO[consola]))
        L = self.l
        L.retro_serialize_size.restype = L.retro_get_memory_size.restype = C.c_size_t
        L.retro_get_memory_data.restype = C.c_void_p
        L.retro_load_game.restype = L.retro_serialize.restype = L.retro_unserialize.restype = B_
        L.retro_serialize.argtypes = L.retro_unserialize.argtypes = [C.c_void_p, C.c_size_t]
        self.cb = [ENV(self.env), VID(self.video), AUD(lambda a, b: None), AUDB(self.audio), POLL(lambda: None), INP(self.entrada)]
        self.log = LOG(lambda n, t: print("núcleo:", (t or b"").decode(errors="replace").strip(), file=sys.stderr) if n > 1 else None)
        self.vars = {}  # el núcleo anuncia aquí sus opciones con su valor recomendado; encima van las nuestras
        L.retro_set_environment(self.cb[0])
        self.vars.update(self._variables())
        for n, c in zip(("video_refresh", "audio_sample", "audio_sample_batch", "input_poll", "input_state"), self.cb[1:]):
            getattr(L, "retro_set_" + n)(c)
        L.retro_init()

    def _variables(self):
        o = self.op
        if self.con == "nes":
            v = {"nestopia_overscan_v_top": "8", "nestopia_overscan_v_bottom": "8", "nestopia_nospritelimit": "enabled" if o.get("sin_parpadeo") else "disabled", "nestopia_aspect": "auto", "nestopia_palette": o.get("paleta", "cxa2025as")}
        else:
            p = "mupen64plus-"
            z = {1: "320x240", 2: "640x480", 3: "960x720", 4: "1280x960"}[o.get("nitidez", 2)]
            v = {p + "rdp-plugin": o.get("grafica", "gliden64"), p + "rsp-plugin": "hle" if o.get("grafica", "gliden64") == "gliden64" else "cxd4", p + "cpucore": "dynamic_recompiler", p + "43screensize": z, p + "aspect": "4:3", p + "EnableFBEmulation": "True", p + "angrylion-multithread": "all threads", p + "angrylion-sync": "Low", p + "pak1": o.get("pak", "memory"), p + "pak2": "memory", p + "ThreadedRenderer": "False"}
        return {k.encode(): x.encode() for k, x in v.items()}

    # ------------------------------------------------------------ lo que pregunta el núcleo
    def env(self, c, d):
        c &= 0xFFFF
        pon = lambda t, v: C.cast(d, C.POINTER(t)).__setitem__(0, v)
        if c == 10:
            self.fmt = C.cast(d, C.POINTER(C.c_int))[0]
        elif c == 3:
            pon(B_, True)
        elif c in (9, 30, 31):
            self._d = self.dir.encode()
            pon(C.c_char_p, self._d)
        elif c == 15:
            v = C.cast(d, C.POINTER(Var))[0]
            x = self.vars.get(v.k)
            C.cast(d, C.POINTER(Var))[0].v = x
            return x is not None
        elif c == 17:
            pon(B_, False)
        elif c == 16:
            v = C.cast(d, C.POINTER(Var))
            i = 0
            while v[i].k:
                x = (v[i].v or b"").partition(b";")[2].strip().split(b"|")[0]
                if x:
                    self.vars.setdefault(v[i].k, x)
                i += 1
        elif c == 52:
            pon(C.c_uint, 0)
        elif c == 39:
            pon(C.c_uint, 3)
        elif c == 56:
            pon(C.c_uint, 3)
        elif c in (32, 37):
            g = C.cast(d, C.POINTER(AV))[0].g if c == 32 else C.cast(d, C.POINTER(Medida))[0]
            self.asp = g.asp
            if c == 32:
                self.ritmo = C.cast(d, C.POINTER(AV))[0].fps or 60
        elif c == 14:
            h = C.cast(d, C.POINTER(HW))[0]
            if h.tipo not in (1, 3):
                return False
            try:
                self.graf = Grafica(h)
            except RuntimeError as e:
                print("gráfica:", e, file=sys.stderr)
                return False
            if self.graf.lenta and not self.op.get("forzar"):
                self.graf = None
                return False
            self._cb = FBO(lambda: self.graf.fbo), PROC(self.graf.dir)
            h.fbo, h.proc = (C.cast(x, C.c_void_p).value for x in self._cb)
            C.cast(d, C.POINTER(HW))[0] = h
            self.hw = HW.from_buffer_copy(h)
        elif c == 27:
            pon(C.c_void_p, C.cast(self.log, C.c_void_p).value)
        elif c in (1, 8, 11, 16, 34, 35, 53, 54, 55, 67, 68, 69):
            pass
        elif c == 51:  # botones todos juntos en un número
            pass
        else:
            return False
        return True

    def entrada(self, p, dev, idx, i):
        if p > 1:
            return 0
        b, *ej = struct.unpack_from(MANDO, self.m, 64 + p * 12)
        if dev & 0xFF == 1:
            return C.c_int16(b & 0xFFFF).value if i == 256 else b >> i & 1
        return ej[(idx * 2 + i) & 3] if dev & 0xFF == 5 and idx < 2 else 0

    def audio(self, d, n):
        if not (self.turbo or self.atras):
            self.son += C.string_at(d, n * 4)
        return n

    def video(self, d, w, h, paso):
        import numpy as np
        if not d or not w or not h or w * h * 4 > TOPE or self.salta:
            return
        k = (self.n + 1) & 1
        dest = np.ndarray((h, w), np.uint32, self.m, CAB + k * TOPE)
        if d == 2 ** 64 - 1:
            if not self.graf:
                return
            t = self.tmp if getattr(self, "tmp", None) is not None and self.tmp.shape == (h, w) else np.empty((h, w), np.uint32)
            self.tmp = t
            self.graf.lee(t.ctypes.data, w, h)
            dest[:] = t[::-1]
        elif self.fmt == 1:
            dest[:] = np.ndarray((h, w), np.uint32, (C.c_char * (paso * h)).from_address(d), 0, (paso, 4))
        else:
            a = np.ndarray((h, w), np.uint16, (C.c_char * (paso * h)).from_address(d), 0, (paso, 2)).astype(np.uint32)
            r, g, b = (a >> 11 & 31, a >> 5 & 63, a & 31) if self.fmt == 2 else (a >> 10 & 31, (a >> 5 & 31) << 1, a & 31)
            dest[:] = (r * 527 + 23 >> 6) << 16 | (g * 259 + 33 >> 6) << 8 | b * 527 + 23 >> 6
        dest |= 0xFF000000
        self.n += 1
        self.wh = (w, h)
        struct.pack_into(FMT, self.m, 0, self.n, w, h, k, self.asp or w / h, self.fps)
        dice(c=1)

    # ------------------------------------------------------------ arranque
    def carga(self):
        with open(self.juego, "rb") as f:
            self.rom = f.read()
        if self.con == "n64" and len(self.rom) < 4096 or self.con == "nes" and self.rom[:3] not in (b"NES", b"UNI"):
            raise ValueError("Este archivo no parece un juego de " + ("NES" if self.con == "nes" else "Nintendo 64"))
        self.g = Info(self.juego.encode(), C.cast(C.c_char_p(self.rom), C.c_void_p), len(self.rom), None)
        self.salta = False
        if not self.l.retro_load_game(C.byref(self.g)):
            return False
        av = AV()
        self.l.retro_get_system_av_info(C.byref(av))
        self.ritmo, self.hz = av.fps or 60, av.hz or 48000
        self.asp = self.asp or av.g.asp
        if self.hw and self.graf:
            self.graf.lienzo(max(av.g.mw, 1440 if self.op.get("nitidez", 2) > 2 else 960), max(av.g.mh, 1080))
            C.CFUNCTYPE(None)(self.hw.reset)()
        self.l.retro_set_controller_port_device(0, 1)
        self.l.retro_set_controller_port_device(1, 1)
        self._ram(True)
        return True

    def _ram(self, lee=False):
        """Lo que el cartucho guarda solo (partidas con pila)."""
        n, p = self.l.retro_get_memory_size(0), self.l.retro_get_memory_data(0)
        if not n or not p:
            return
        r = self.base + ".srm"
        if lee:
            try:
                with open(r, "rb") as f:
                    b = f.read(n)
                C.memmove(p, b, len(b))
            except OSError:
                pass
            self.crc = zlib.crc32(C.string_at(p, n))
        else:
            b = C.string_at(p, n)
            if zlib.crc32(b) != self.crc:
                self.crc = zlib.crc32(b)
                with open(r + ".tmp", "wb") as f:
                    f.write(b)
                os.replace(r + ".tmp", r)

    def sonido(self):
        from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
        d = QMediaDevices.defaultAudioOutput()
        self.sink = self.io = None
        if d.isNull():
            return
        f = QAudioFormat()
        f.setSampleRate(round(self.hz))
        f.setChannelCount(2)
        f.setSampleFormat(QAudioFormat.Int16)
        self.sink = QAudioSink(d, f)
        self.por_s = round(self.hz) * 4
        self.sink.setBufferSize(int(self.por_s * .085) // 4 * 4)
        self.io = self.sink.start()
        self.volumen()

    def volumen(self):
        if self.sink:
            self.sink.setVolume(0 if self.mudo else (self.vol / 100) ** 2)

    # ------------------------------------------------------------ marcha
    def estado(self):
        n = self.l.retro_serialize_size()
        b = C.create_string_buffer(n)
        return b.raw if n and self.l.retro_serialize(b, n) else None

    def pon(self, b):
        return bool(b) and self.l.retro_unserialize(b, len(b))

    def guarda(self, n):
        b = self.estado()
        if not b:
            return dice(e="No se pudo guardar en este momento")
        r = f"{self.base}.{n}"
        with open(r + ".tmp", "wb") as f:
            f.write(zlib.compress(b, 1))
        os.replace(r + ".tmp", r + ".est")
        from PySide6.QtGui import QImage
        w, h = self.wh
        if w:
            k = self.n & 1
            QImage(self.m[CAB + k * TOPE:CAB + k * TOPE + w * h * 4], w, h, w * 4, QImage.Format_RGB32).scaled(320, 240).save(r + ".jpg", "JPG", 85)
        dice(g=n)

    def abre(self, n):
        try:
            with open(f"{self.base}.{n}.est", "rb") as f:
                ok = self.pon(zlib.decompress(f.read()))
        except (OSError, zlib.error):
            ok = False
        dice(a=n) if ok else dice(e="No hay nada guardado en ese lugar")

    def orden(self, o):
        k = o[0]
        if k == "pausa":
            self.pausa = o[1]
            if self.pausa:
                self._ram()
            if self.sink:
                self.sink.suspend() if self.pausa else self.sink.resume()
        elif k in ("turbo", "atras", "mudo", "vol"):
            setattr(self, k, o[1])
            self.volumen()
        elif k == "guarda":
            self.guarda(o[1])
        elif k == "carga":
            self.abre(o[1])
        elif k == "reinicia":
            self.l.retro_reset()
        elif k == "fin":
            self.fin()

    def fin(self):
        self._ram()
        if o := self.op.get("auto"):
            self.guarda(o)
        dice(fin=1)
        os._exit(0)  # los núcleos no siempre se descargan limpio

    def cuadro(self):
        if self.atras and self.memo:
            self.pon(self.memo.pop())
            self.l.retro_run()
            return
        self.l.retro_run()
        self.cu += 1
        if self.con == "nes" and self.cu % 2 == 0 and not self.atras:
            b = self.estado()
            if b:
                self.memo.append(b)

    def vacia(self):
        if not self.io:
            self.son.clear()
            return None
        if self.son:
            n = self.io.write(bytes(self.son[:self.sink.bytesFree() // 4 * 4]))
            if n > 0:
                del self.son[:n]
        return (self.sink.bufferSize() - self.sink.bytesFree() + len(self.son)) / self.por_s

    def paso(self):
        t = time.perf_counter()
        if self.pausa:
            self.sig = t
            return
        v = self.vacia()
        if self.turbo:
            fin = t + .012
            while time.perf_counter() < fin:
                self.cuadro()
        elif t >= self.sig:
            # el reloj manda; el sonido lo corrige un poquito para que nunca se corte ni se atrase
            aj = max(-.01, min(.01, (v - .06) * .25)) if v is not None else 0
            self.sig += (1 + aj) / self.ritmo
            if t - self.sig > .1:
                self.sig = t
            self.cuadro()
            if len(self.son) > self.hz * 4 * .25:
                del self.son[:-int(self.hz * .1) * 4]
            self.vacia()
        else:
            return
        if t - self.t_r > 1:
            self.fps, self.t_r, self.n_r = (self.n - self.n_r) / (t - self.t_r), t, self.n
        if t - self.t_g > 5:
            self.t_g = t
            self._ram()

    def corre(self):
        from PySide6.QtCore import QSocketNotifier, QTimer, Qt
        self.sonido()
        t = time.perf_counter()
        self.sig, self.t_r, self.n_r, self.t_g = t, t, 0, t
        if self.op.get("auto") and self.op.get("sigue") and os.path.exists(f"{self.base}.{self.op['auto']}.est"):
            self.l.retro_run()
            self.abre(self.op["auto"])
        self.rel = QTimer()
        self.rel.setTimerType(Qt.PreciseTimer)
        self.rel.setInterval(1)
        self.rel.timeout.connect(self.paso)
        self.rel.start()
        os.set_blocking(0, False)
        self.ent = QSocketNotifier(0, QSocketNotifier.Read)
        self.res = b""

        def lee(*_):
            try:
                b = os.read(0, 65536)
            except BlockingIOError:
                return
            if not b:
                self.fin()
            self.res += b
            *l, self.res = self.res.split(b"\n")
            for x in l:
                self.orden(json.loads(x))
        self.ent.activated.connect(lee)


def main():
    global SAL
    SAL = os.fdopen(os.dup(1), "w", buffering=1)  # los núcleos escriben en la salida; se aparta
    os.dup2(2, 1)
    from PySide6.QtGui import QGuiApplication
    con, juego, memo, carp, op = sys.argv[1:6]
    op = json.loads(op)
    a = QGuiApplication(sys.argv[:1])
    try:
        e = Emulador(con, juego, memo, carp, op)
        if not e.carga():
            if con == "n64" and op.get("grafica") != "angrylion":
                return dice(otra="angrylion")  # sin tarjeta gráfica que sirva: dibuja el procesador
            return dice(e="El juego no se pudo abrir", fin=1)
        dice(listo=1, grafica=e.graf.marca if e.graf else "procesador", hz=e.hz, ritmo=e.ritmo)
        e.corre()
    except (ValueError, OSError) as x:
        return dice(e=str(x), fin=1)
    a.exec()


if __name__ == "__main__":
    sys.path = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]
    main()
