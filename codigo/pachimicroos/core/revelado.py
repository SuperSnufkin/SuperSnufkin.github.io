"""Motor de revelado de PachiRAW (LibRaw + proceso propio en punto flotante) para el escritorio."""
import ctypes as C
import io
import json
import os
import threading
import time

import numpy as np
from PySide6.QtGui import QImage

from core import foto
from core.system import lib

RAW = (".nef", ".nrw", ".cr2", ".cr3", ".crw", ".arw", ".sr2", ".srf", ".dng", ".raf", ".rw2", ".orf", ".ori", ".pef", ".srw", ".raw", ".3fr", ".fff", ".iiq", ".kdc", ".dcr", ".mrw", ".erf", ".rwl", ".gpr", ".mef", ".mos")
EXT = RAW + foto.EXT
CP, CL, MM, ML = 16, 33, 8, 16

LUZ = [("Exposición", "ev", -5, 5, 20), ("Contraste", "co", -100, 100, 1), ("Altas luces", "al", -100, 100, 1), ("Sombras", "so", -100, 100, 1), ("Blancos", "bl", -100, 100, 1), ("Negros", "ne", -100, 100, 1)]
COLOR = [("Temperatura", "te", 2000, 12000, .02), ("Matiz", "ma", -100, 100, 1), ("Intensidad", "vi", -100, 100, 1), ("Saturación", "sa", -100, 100, 1)]
EFECTOS = [("Textura", "tx", -100, 100, 1), ("Claridad", "cl", -100, 100, 1), ("Sin neblina", "nb", -100, 100, 1), ("Viñeta", "vn", -100, 100, 1), ("Alcance", "vm", 0, 100, 1), ("Grano", "gr", 0, 100, 1), ("Tamaño grano", "gt", 0, 100, 1)]
DETALLE = [("Nitidez", "ni", 0, 150, 1), ("Radio", "nr", .5, 3, 10), ("Máscara", "nm", 0, 100, 1), ("Ruido", "rl", 0, 100, 1), ("Ruido color", "rc", 0, 100, 1)]
OPTICA = [("Distorsión", "di", -100, 100, 1), ("Viñeta lente", "vo", -100, 100, 1), ("Halo rojo", "car", -100, 100, 1), ("Halo azul", "cab", -100, 100, 1)]
ENCUADRE = [("Enderezar", "gi", -45, 45, 10), ("Vertical", "pv", -100, 100, 1), ("Horizontal", "ph", -100, 100, 1)]
DEF = dict(te=0, br=.3, bg=.59, bb=.11, bn=0, perfil=0, rot=0, fh=0, fv=0, vm=50, gt=30, ni=40, nr=1, nm=10, rc=25)
for _g in (LUZ, COLOR, EFECTOS, DETALLE, OPTICA, ENCUADRE):
    for _r in _g:
        DEF.setdefault(_r[1], 0)
for _i in range(8):
    for _k in "hslb":
        DEF[f"{_k}{_i}"] = 0
for _z, _h in (("gs", 220), ("gm", 220), ("ga", 60)):
    DEF.update({_z + "h": _h, _z + "s": 0, _z + "l": 0})
GEO = ("gi", "pv", "ph", "di", "car", "cab", "vo", "rot", "fh", "fv")
PERFILES = ["Natural", "Intenso", "Plano", "Lineal"]
PREAJUSTES = [
    ("Color vivo", dict(vi=35, co=12, cl=10, al=-20, so=15)), ("Color suave", dict(co=-18, sa=-12, so=25, al=-25, ne=12)), ("Atardecer", dict(vi=20, gas=30, gah=60, gss=18, gsh=300, so=12)), ("Cine frío", dict(gss=35, gsh=215, gas=22, gah=58, co=10, sa=-8)),
    ("Retrato", dict(tx=-18, cl=-8, so=18, al=-18, l1=12, s1=-8)), ("Paisaje", dict(nb=18, cl=18, vi=25, al=-35, so=22, s3=10, l5=-15)), ("Noche", dict(al=-45, so=20, ne=-10, rl=35, rc=50, vi=10)), ("B/N clásico", dict(bn=1, co=15, cl=10)),
    ("B/N dramático", dict(bn=1, br=.75, bg=.3, bb=-.05, b5=-40, co=40, cl=28, vn=-20)), ("B/N calle", dict(bn=1, co=30, cl=22, tx=15, gr=38, gt=35, ne=-15)), ("B/N suave", dict(bn=1, co=-15, so=25, al=-20)), ("Sepia", dict(bn=1, gsh=68, gss=32, gmh=72, gms=28, co=8)), ("Selenio", dict(bn=1, gsh=320, gss=16, gmh=310, gms=7, co=14))]
FILTROS = [("Neutro", .3, .59, .11, 0), ("Amarillo", .42, .56, .02, -12), ("Naranja", .62, .4, -.02, -25), ("Rojo", .95, .12, -.07, -45), ("Verde", .12, .82, .06, 0), ("Azul", .08, .22, .7, 15)]
LUCES = [("Según la toma", 0, 0), ("Día", 5500, 5), ("Nublado", 6500, 5), ("Sombra", 7500, 8), ("Tungsteno", 2850, 0), ("Fluorescente", 3900, 20), ("Flash", 5900, 0)]

_M, _N, _ix = None, [], {}


def motor():
    global _M, _N, _ix
    if _M is None:
        try:
            v3 = all(x in open("/proc/cpuinfo").read(6000) for x in ("avx2", "fma", "bmi2"))
        except OSError:
            v3 = False
        m = C.CDLL(lib(f"libpachiraw_v{3 if v3 else 2}.so"))
        pf, pi = C.POINTER(C.c_float), C.POINTER(C.c_int)
        for n, r, a in (("nombres", C.c_char_p, []), ("abrir", C.c_void_p, [C.c_char_p, C.c_size_t, C.c_int, C.c_char_p, C.c_int]), ("abrir_rgb", C.c_void_p, [C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_int]), ("miniatura", C.c_void_p, [C.c_char_p, C.c_size_t, pi, pi, pi, pi, pi]), ("cerrar", None, [C.c_void_p]),
                        ("info", C.c_char_p, [C.c_void_p]), ("medida", None, [C.c_void_p, pf, pi, pi]), ("render", C.c_int, [C.c_void_p, pf] + [C.c_float] * 4 + [C.c_int] * 2 + [C.c_void_p, C.c_void_p]), ("auto", None, [C.c_void_p, pf, pf]), ("gotero", None, [C.c_void_p, pf, C.c_float, C.c_float, pf, pf]),
                        ("tiff", C.c_int, [C.c_void_p, pf] + [C.c_int] * 3 + [C.c_void_p, C.c_int, C.c_int, pi, C.c_int])):
            f = getattr(m, "rev_" + n)
            f.restype, f.argtypes = r, a
        _N = [x for x in m.rev_nombres().decode().split(",") if x]
        _ix = {n: i for i, n in enumerate(_N)}
        _M = m
    return _M


def nueva():
    return {"a": {}, "c": [[], [], [], []], "m": [], "r": [0, 0, 1, 1], "asp": 0}


def defecto(k, jpg):
    return 0 if jpg and k in ("ni", "rc") else DEF[k]


def aplanar(E, jpg, sin_recorte=False, antes=False, aviso=False, masc=None):
    """Convierte una edición en el arreglo de números que entiende el motor."""
    motor()
    p = np.zeros(len(_N) + 4 * CL + 1 + MM * ML, np.float32)
    for k in DEF:
        if k in _ix:
            p[_ix[k]] = E["a"].get(k, defecto(k, jpg)) if not antes or k in GEO else defecto(k, jpg)
    for k, x in zip(("cx0", "cy0", "cx1", "cy1"), (0, 0, 1, 1) if sin_recorte else E["r"]):
        p[_ix[k]] = x
    if not antes:
        for i, c in enumerate(E["c"]):
            if len(c) > 1:
                q = len(_N) + i * CL
                p[q] = len(c)
                p[q + 1:q + 1 + 2 * len(c)] = np.array(c, np.float32).ravel()
        q = len(_N) + 4 * CL
        p[q] = len(E["m"])
        for i, m in enumerate(E["m"][:MM]):
            p[q + 1 + i * ML:q + 1 + i * ML + len(m)] = m
    p[_ix["aviso"]] = aviso
    if masc is not None:
        p[_ix["vermasc"]] = masc + 1
    return p


def _f(p):
    return p.ctypes.data_as(C.POINTER(C.c_float))


class Foto:
    def __init__(self, ruta=None, rgba=None, hilos=None):
        m = motor()
        self.ruta, self.candado, self.h, self.datos = ruta, threading.Lock(), None, {}
        hilos = hilos or max(1, (os.cpu_count() or 2))
        if rgba is None and ruta.lower().endswith(RAW):
            d = open(ruta, "rb").read()
            e = C.create_string_buffer(200)
            self.h = m.rev_abrir(d, len(d), hilos, e, 200)
            if not self.h:
                raise OSError({"Unsupported file format or not RAW file": "no es un RAW que se conozca"}.get(e.value.decode("utf-8", "replace"), e.value.decode("utf-8", "replace") or "no se pudo leer"))
        else:
            if rgba is None:
                rgba, self.datos = foto.abrir(ruta)
            q = rgba.convertToFormat(QImage.Format_RGBA8888)
            b = np.frombuffer(q.constBits(), np.uint8)
            self.h = m.rev_abrir_rgb(b.ctypes.data, q.width(), q.height(), q.bytesPerLine(), hilos)
            if not self.h:
                raise MemoryError("no hay memoria suficiente")
        self.info = json.loads(m.rev_info(self.h).decode("utf-8", "replace"))
        self.jpg = bool(self.info.get("jpg"))

    def cerrar(self):
        with self.candado:
            if self.h:
                _M.rev_cerrar(self.h)
                self.h = None

    def __del__(self):
        if getattr(self, "h", None) and _M:
            self.cerrar()

    def medida(self, p):
        w, h = C.c_int(), C.c_int()
        with self.candado:
            if self.h:
                _M.rev_medida(self.h, _f(p), C.byref(w), C.byref(h))
        return max(1, w.value), max(1, h.value)

    def render(self, p, W, H, zona=(0, 0, 1, 1), hist=False):
        """(QImage, histograma o None). zona es el pedazo del recorte, de 0 a 1."""
        o = np.empty((H, W, 4), np.uint8)
        hs = np.zeros(1024, np.int32) if hist else None
        with self.candado:
            if not self.h or not _M.rev_render(self.h, _f(p), *zona, W, H, o.ctypes.data, hs.ctypes.data if hist else None):
                return None, None
        return QImage(o.data, W, H, W * 4, QImage.Format_RGBX8888).copy(), hs

    def auto(self, p):
        o = np.zeros(6, np.float32)
        with self.candado:
            _M.rev_auto(self.h, _f(p), _f(o))
        return [round(float(x), 2) for x in o]

    def gotero(self, p, x, y):
        a, b = C.c_float(), C.c_float()
        with self.candado:
            _M.rev_gotero(self.h, _f(p), x, y, C.byref(a), C.byref(b))
        return round(a.value / 50) * 50, round(b.value)

    def tiff(self, p, ruta, W, H, marca=None, xy=()):
        """TIFF de 16 bits por canal. marca: QImage premultiplicada, xy: esquinas donde va."""
        m = c = None
        if marca is not None:
            marca = marca.convertToFormat(QImage.Format_RGBA8888_Premultiplied)
            m = np.frombuffer(marca.constBits(), np.uint8)
            c = (C.c_int * (2 * len(xy)))(*[int(v) for q in xy for v in q])
        fd = os.open(ruta, os.O_RDWR | os.O_CREAT | os.O_TRUNC, 0o644)
        try:
            with self.candado:
                if not _M.rev_tiff(self.h, _f(p), fd, W, H, m.ctypes.data if m is not None else None, marca.width() if marca is not None else 0, marca.height() if marca is not None else 0, c, len(xy)):
                    raise OSError("no se pudo escribir el TIFF")
        finally:
            os.close(fd)

    def exif(self):
        """Datos de la toma para el JPG que sale de un RAW."""
        from PIL import Image
        i, x = self.info, Image.Exif()
        x[0x0131] = "PachiMicroOS Darkroom"
        for k, t in (("marca", 0x010F), ("modelo", 0x0110)):
            if i.get(k):
                x[t] = i[k]
        e = x.get_ifd(0x8769)
        for k, t in (("iso", 0x8827), ("obt", 0x829A), ("f", 0x829D), ("mm", 0x920A), ("lente", 0xA434)):
            if i.get(k):
                e[t] = i[k] if isinstance(i[k], str) else int(i[k]) if k == "iso" else float(i[k])
        if i.get("fecha"):
            e[0x9003] = time.strftime("%Y:%m:%d %H:%M:%S", time.localtime(i["fecha"]))
        return x.tobytes()


def miniatura(ruta, lado=320):
    """Vista rápida: la que trae el RAW dentro, o la foto reducida."""
    if not ruta.lower().endswith(RAW):
        return foto.abrir(ruta, lado)[0]
    from PIL import Image
    d = open(ruta, "rb").read()
    v = [C.c_int() for _ in range(5)]
    b = motor().rev_miniatura(d, len(d), *[C.byref(x) for x in v])
    n, t, w, h, g = (x.value for x in v)
    if b:
        r = C.string_at(b, n)
        C.CDLL(None).free(C.c_void_p(b))
        try:
            im = Image.open(io.BytesIO(r)) if t == 1 else Image.frombytes("RGB", (w, h), r)
            im.thumbnail((lado, lado))
            im = im.rotate({3: 180, 5: 90, 6: -90}.get(g, 0), expand=True)
            return foto.a_qimage(im)
        except Exception:
            pass
    f = Foto(ruta)
    p = aplanar(nueva(), f.jpg)
    w, h = f.medida(p)
    k = lado / max(w, h)
    q = f.render(p, max(1, round(w * k)), max(1, round(h * k)))[0]
    f.cerrar()
    return q
