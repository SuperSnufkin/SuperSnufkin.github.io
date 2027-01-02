"""Documento de Paint: capas, mezcla, deshacer, relleno, filtros y archivos OpenRaster (.ora)."""
import io
import math
import os
import zipfile
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QRegion, QTransform

from core import foto

P = QPainter
FMT = QImage.Format_ARGB32_Premultiplied
MODOS = [("Normal", P.CompositionMode_SourceOver, "svg:src-over"), ("Multiplicar", P.CompositionMode_Multiply, "svg:multiply"), ("Trama", P.CompositionMode_Screen, "svg:screen"), ("Superponer", P.CompositionMode_Overlay, "svg:overlay"), ("Oscurecer", P.CompositionMode_Darken, "svg:darken"), ("Aclarar", P.CompositionMode_Lighten, "svg:lighten"),
         ("Subexponer", P.CompositionMode_ColorBurn, "svg:color-burn"), ("Sobreexponer", P.CompositionMode_ColorDodge, "svg:color-dodge"), ("Luz fuerte", P.CompositionMode_HardLight, "svg:hard-light"), ("Luz suave", P.CompositionMode_SoftLight, "svg:soft-light"), ("Diferencia", P.CompositionMode_Difference, "svg:difference"), ("Sumar", P.CompositionMode_Plus, "svg:plus")]


def vacia(w, h, color=None):
    q = QImage(w, h, FMT)
    q.fill(QColor(color) if color else 0)
    return q


def pixeles(q):
    """Vista numpy BGRA de una QImage (se puede escribir)."""
    return np.frombuffer(q.bits(), np.uint8).reshape(q.height(), q.bytesPerLine() // 4, 4)[:, :q.width()]


def gris(a):
    """Arreglo de 8 bits -> máscara (imagen gris opaca, para poder pintarla con todas las herramientas)."""
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1], QImage.Format_Grayscale8).convertToFormat(FMT)


def de_gris(q):
    g = q.convertToFormat(QImage.Format_Grayscale8)
    return np.frombuffer(g.constBits(), np.uint8).reshape(g.height(), g.bytesPerLine())[:, :g.width()].copy()


def _enmascara(p, masc, r):
    """Con p dibujando en el pedazo r, deja solo lo que la máscara tiene en blanco."""
    g = masc.copy(r).convertToFormat(QImage.Format_Grayscale8)
    a = QImage(g.constBits(), g.width(), g.height(), g.bytesPerLine(), QImage.Format_Alpha8)
    p.setOpacity(1)
    p.setCompositionMode(P.CompositionMode_DestinationIn)
    p.drawImage(0, 0, a)


class Capa:
    def __init__(self, nombre, im, op=100, modo=0, ver=True):
        self.nombre, self.im, self.op, self.modo, self.ver = nombre, im, op, modo, ver
        self.masc, self.en_masc, self.alfa, self.clip = None, False, False, False

    def clon(self):
        c = Capa(self.nombre, QImage(self.im), self.op, self.modo, self.ver)
        c.masc, c.en_masc, c.alfa, c.clip = QImage(self.masc) if self.masc else None, self.en_masc, self.alfa, self.clip
        return c

    @property
    def dest(self):
        """Donde se pinta ahora: la máscara o la capa."""
        return self.masc if self.en_masc and self.masc else self.im

    @dest.setter
    def dest(self, q):
        if self.en_masc and self.masc:
            self.masc = q
        else:
            self.im = q

    def imgs(self):
        return [self.im] + ([self.masc] if self.masc else [])

    def entera(self):
        """La capa con su máscara ya aplicada."""
        if not self.masc:
            return self.im
        q = QImage(self.im)
        p = P(q)
        _enmascara(p, self.masc, q.rect())
        p.end()
        return q


class Doc:
    def __init__(self, w, h, fondo="#ffffff", nombre="Sin título", ruta=None, im=None):
        self.w, self.h, self.nombre, self.ruta, self.datos = w, h, nombre, ruta, None
        self.capas = [Capa("Fondo", im.convertToFormat(FMT) if im else vacia(w, h, fondo))]
        self.i, self.sel, self.sucio, self.falta = 0, None, False, []
        self.atras, self.adel = [], []
        self.comp = vacia(w, h)
        self.trazo, self.top, self.tmodo = None, 1.0, P.CompositionMode_SourceOver
        self.recomponer()

    @property
    def c(self):
        return self.capas[self.i]

    # ------------------------------------------------------------ deshacer
    def _foto(self):
        return self.w, self.h, [c.clon() for c in self.capas], self.i, QPainterPath(self.sel) if self.sel else None

    def antes(self):
        """Llamar antes de cada cambio. Las imágenes se comparten: solo cuesta la capa que cambia."""
        self.atras.append(self._foto())
        self.adel = []
        self.sucio = True
        vistas, tot = set(), 0
        for k in range(len(self.atras) - 1, -1, -1):
            for c in self.atras[k][2]:
                for q in c.imgs():
                    if q.cacheKey() not in vistas:
                        vistas.add(q.cacheKey())
                        tot += q.sizeInBytes()
            if tot > 700e6 or len(self.atras) - k > 100:
                del self.atras[:k + 1]
                break

    def _pon(self, f):
        self.w, self.h, self.capas, self.i, self.sel = f
        if (self.comp.width(), self.comp.height()) != (self.w, self.h):
            self.comp = vacia(self.w, self.h)
        self.recomponer()

    def deshacer(self):
        if self.atras:
            self.adel.append(self._foto())
            self._pon(self.atras.pop())
            return True

    def rehacer(self):
        if self.adel:
            self.atras.append(self._foto())
            self._pon(self.adel.pop())
            return True

    # ------------------------------------------------------------ componer
    def rect(self):
        return QRect(0, 0, self.w, self.h)

    def recomponer(self, r=None, hasta=None):
        r = self.rect() if r is None else r.intersected(self.rect())
        if r.isEmpty():
            return r
        p = P(self.comp)
        p.setCompositionMode(P.CompositionMode_Source)
        p.fillRect(r, Qt.transparent)
        for k, c in enumerate(self.capas[:hasta]):
            if not c.ver:
                continue
            im, masc, tr = c.im, c.masc, self.trazo is not None and k == self.i
            base = next((b for b in reversed(self.capas[:k]) if not b.clip), None) if c.clip else None
            if tr or masc or c.clip:
                im = c.im.copy(r)
                z = QRect(0, 0, r.width(), r.height())
                if tr:
                    n = masc.copy(r) if c.en_masc and masc else im
                    q = P(n)
                    q.setOpacity(self.top)
                    q.setCompositionMode(self.modo_de(c))
                    q.drawImage(QPoint(0, 0), self.trazo, r)
                    q.end()
                q = P(im)
                if masc:
                    _enmascara(q, n if tr and c.en_masc else masc, z if tr and c.en_masc else r)
                if base:
                    q.setCompositionMode(P.CompositionMode_DestinationIn)
                    q.drawImage(QPoint(0, 0), base.im if base.ver else vacia(r.width(), r.height()), r if base.ver else z)
                    if base.masc:
                        _enmascara(q, base.masc, r)
                q.end()
            p.setOpacity(c.op / 100)
            p.setCompositionMode(MODOS[c.modo][1])
            p.drawImage(r.topLeft(), im, QRect(0, 0, r.width(), r.height()) if im is not c.im else r)
        p.end()
        return r

    def modo_de(self, c=None):
        """Cómo se mezcla lo que pintas: con la transparencia bloqueada no se sale de lo ya pintado."""
        c = c or self.c
        if c.en_masc and c.masc:  # borrar en una máscara es ocultar
            return P.CompositionMode_SourceOver
        return P.CompositionMode_SourceAtop if c.alfa and self.tmodo == P.CompositionMode_SourceOver else self.tmodo

    def pintor(self):
        """Pintor sobre lo que se está editando, con selección y bloqueo ya puestos."""
        p = P(self.c.dest)
        p.setRenderHint(P.Antialiasing)
        if self.sel:
            p.setClipPath(self.sel)
        if self.c.alfa and not self.c.en_masc:
            p.setCompositionMode(P.CompositionMode_SourceAtop)
        return p

    def mascara_nueva(self, de_sel=True):
        self.antes()
        self.c.masc = gris(self.mascara().copy() if self.sel and de_sel else np.full((self.h, self.w), 255, np.uint8))
        self.c.en_masc = True
        self.recomponer()

    def mascara_aplicar(self, si=True):
        self.antes()
        if si:
            self.c.im = self.c.entera()
        self.c.masc, self.c.en_masc = None, False
        self.recomponer()

    def plana(self, fondo=None):
        self.recomponer()
        if not fondo:
            return self.comp.copy()
        q = vacia(self.w, self.h, fondo)
        p = P(q)
        p.drawImage(0, 0, self.comp)
        p.end()
        return q

    def fundir(self):
        """Pasa el trazo en curso a la capa."""
        if self.trazo is not None:
            t, self.trazo = self.trazo, None
            p = P(self.c.dest)
            p.setOpacity(self.top)
            p.setCompositionMode(self.modo_de())
            p.drawImage(0, 0, t)
            p.end()

    # ------------------------------------------------------------ capas
    def nueva_capa(self, nombre=None, im=None):
        self.antes()
        n = 1 + sum(c.nombre.startswith("Capa") for c in self.capas)
        self.capas.insert(self.i + 1, Capa(nombre or f"Capa {n}", im or vacia(self.w, self.h)))
        self.i += 1
        self.recomponer()

    def duplicar(self):
        self.antes()
        c = self.c.clon()
        c.nombre += " copia"
        self.capas.insert(self.i + 1, c)
        self.i += 1
        self.recomponer()

    def quitar(self):
        if len(self.capas) > 1:
            self.antes()
            self.capas.pop(self.i)
            self.i = max(0, self.i - 1)
            self.recomponer()

    def mover(self, k):
        j = self.i + k
        if 0 <= j < len(self.capas):
            self.antes()
            self.capas.insert(j, self.capas.pop(self.i))
            self.i = j
            self.recomponer()

    def combinar(self):
        """Une la capa con la de abajo."""
        if self.i:
            self.antes()
            a, b = self.capas[self.i], self.capas[self.i - 1]
            b.im, b.masc, b.en_masc = QImage(b.entera()), None, False
            p = P(b.im)
            if a.clip:  # recortada a la de abajo
                q = QImage(a.entera())
                n = P(q)
                n.setCompositionMode(P.CompositionMode_DestinationIn)
                n.drawImage(0, 0, b.im)
                n.end()
                a = Capa("", q, a.op, a.modo, a.ver)
            p.setOpacity(a.op / 100)
            p.setCompositionMode(MODOS[a.modo][1])
            if a.ver:
                p.drawImage(0, 0, a.entera())
            p.end()
            self.capas.pop(self.i)
            self.i -= 1
            self.recomponer()

    def acoplar(self):
        self.antes()
        self.capas = [Capa("Fondo", self.plana())]
        self.i = 0
        self.recomponer()

    # ------------------------------------------------------------ medidas
    def _todas(self, f, w, h, sel=None):
        self.antes()
        for c in self.capas:
            c.im = f(c.im)
            if c.masc:
                m = vacia(w, h, "#ffffff")
                p = P(m)
                p.drawImage(0, 0, f(c.masc))
                p.end()
                c.masc = m
        self.w, self.h, self.sel, self.comp = w, h, sel, vacia(w, h)
        self.recomponer()

    def escalar(self, w, h, suave=True):
        self._todas(lambda q: q.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation if suave else Qt.FastTransformation).convertToFormat(FMT), w, h)

    def lienzo(self, x, y, w, h, color=None):
        """Recorta o agranda. Con color, rellena lo nuevo de la capa de abajo."""
        prim = self.capas[0]

        def f(q):
            n = vacia(w, h, color if color and q is prim_im else None)
            p = P(n)
            p.setCompositionMode(P.CompositionMode_Source)
            p.drawImage(-x, -y, q)
            p.end()
            return n
        prim_im = prim.im
        self._todas(f, w, h)

    def girar(self, g):
        w, h = (self.h, self.w) if g % 180 else (self.w, self.h)
        self._todas(lambda q: q.transformed(QTransform().rotate(g)).convertToFormat(FMT), w, h)

    def espejo(self, horiz):
        self._todas(lambda q: q.flipped(Qt.Horizontal if horiz else Qt.Vertical) if hasattr(q, "flipped") else q.mirrored(horiz, not horiz), self.w, self.h)

    # ------------------------------------------------------------ selección
    def caja_sel(self):
        return self.sel.boundingRect().toAlignedRect().intersected(self.rect()) if self.sel else self.rect()

    def mascara(self, r=None):
        """Alfa de la selección como arreglo 0-255 del pedazo r."""
        r = r or self.rect()
        if not self.sel:
            return None
        q = QImage(r.width(), r.height(), QImage.Format_Alpha8)
        q.fill(0)
        p = P(q)
        p.setRenderHint(P.Antialiasing)
        p.translate(-r.topLeft())
        p.fillPath(self.sel, Qt.black)
        p.end()
        return np.frombuffer(q.constBits(), np.uint8).reshape(r.height(), q.bytesPerLine())[:, :r.width()]

    def trozo(self, todo=False):
        """Lo seleccionado de la capa (o de todo lo visible): (imagen, esquina)."""
        r = self.caja_sel()
        q = vacia(r.width(), r.height())
        p = P(q)
        p.setRenderHint(P.Antialiasing)
        p.translate(-r.topLeft())
        if self.sel:
            p.setClipPath(self.sel)
        p.drawImage(0, 0, self.comp if todo else self.c.dest)
        p.end()
        return q, r.topLeft()

    def borrar_sel(self):
        p = P(self.c.dest)
        p.setRenderHint(P.Antialiasing)
        if self.c.dest is self.c.im:
            p.setCompositionMode(P.CompositionMode_DestinationOut)
        if self.sel:
            p.fillPath(self.sel, Qt.black)
        else:
            p.fillRect(self.rect(), Qt.black)
        p.end()
        self.recomponer()

    def zona_igual(self, x, y, tol, junto=True, todo=True):
        """Máscara de los píxeles parecidos al que tocaste."""
        q = self.comp if todo else self.c.dest
        a = pixeles(QImage(q)).astype(np.int16)
        m = (np.abs(a - a[y, x]).max(-1) <= tol * 2.55)
        if not junto:
            return m
        # tramos por fila y recorrido de los que se tocan: rápido aun en imágenes grandes
        h, w = m.shape
        d = np.diff(np.pad(m.astype(np.int8), ((0, 0), (1, 1))), axis=1)
        fi, ini = np.nonzero(d == 1)
        fin = np.nonzero(d == -1)[1]
        pri = np.searchsorted(fi, np.arange(h + 1))
        k0 = pri[y] + np.searchsorted(ini[pri[y]:pri[y + 1]], x, "right") - 1
        v = np.zeros(len(ini), bool)
        v[k0] = True
        pila = [int(k0)]
        I, F, Fi, Pr = ini.tolist(), fin.tolist(), fi.tolist(), pri.tolist()
        import bisect
        while pila:
            k = pila.pop()
            for f in (Fi[k] - 1, Fi[k] + 1):
                if 0 <= f < h:
                    j = bisect.bisect_right(F, I[k], Pr[f], Pr[f + 1])
                    while j < Pr[f + 1] and I[j] < F[k]:
                        if not v[j]:
                            v[j] = True
                            pila.append(j)
                        j += 1
        o = np.zeros((h, w + 1), np.int8)
        o[fi[v], ini[v]] = 1
        o[fi[v], fin[v]] -= 1
        return np.cumsum(o, 1)[:, :w].astype(bool)

    def rellenar(self, x, y, color, tol, todo=True):
        m = self.zona_igual(x, y, tol, True, todo)
        # un píxel más en el borde para que no quede halo junto a las líneas suaves
        if tol > 4:
            g = m.copy()
            g[1:] |= m[:-1]
            g[:-1] |= m[1:]
            g[:, 1:] |= m[:, :-1]
            g[:, :-1] |= m[:, 1:]
            m = g
        self.antes()
        t = vacia(self.w, self.h)
        c = QColor(color)
        f = c.alphaF()
        pixeles(t)[m] = (round(c.blue() * f), round(c.green() * f), round(c.red() * f), c.alpha())
        p = self.pintor()
        p.drawImage(0, 0, t)
        p.end()
        self.recomponer()

    # ------------------------------------------------------------ archivos
    def guardar_ora(self, ruta):
        """OpenRaster: lo abren Krita, GIMP, MyPaint y otros, con todas las capas."""
        def png(q):
            b = io.BytesIO()
            foto.a_pil(q).save(b, "PNG", compress_level=4)
            return b.getvalue()
        raiz = ET.Element("image", version="0.0.3", w=str(self.w), h=str(self.h))
        pila = ET.SubElement(raiz, "stack")
        tmp = ruta + ".parte"
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("mimetype", "image/openraster", zipfile.ZIP_STORED)
            for k in range(len(self.capas) - 1, -1, -1):
                c = self.capas[k]
                ET.SubElement(pila, "layer", {"name": c.nombre, "src": f"data/capa{k}.png", "x": "0", "y": "0", "opacity": f"{c.op / 100:.3f}", "visibility": "visible" if c.ver else "hidden", "composite-op": "svg:src-atop" if c.clip and not c.modo else MODOS[c.modo][2], **({"pachi-mascara": f"data/masc{k}.png", "pachi-entera": f"data/entera{k}.png"} if c.masc else {}), **({"pachi-recorte": "1"} if c.clip else {}), **({"alpha-preserve": "true"} if c.alfa else {}), **({"selected": "true"} if k == self.i else {})})
                # otros programas ven la máscara ya aplicada; PachiMicroOS recupera las dos partes
                z.writestr(f"data/capa{k}.png", png(c.entera()), zipfile.ZIP_STORED)
                if c.masc:
                    z.writestr(f"data/entera{k}.png", png(c.im), zipfile.ZIP_STORED)
                    z.writestr(f"data/masc{k}.png", png(c.masc), zipfile.ZIP_STORED)
            z.writestr("stack.xml", b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(raiz))
            q = self.plana()
            z.writestr("mergedimage.png", png(q), zipfile.ZIP_STORED)
            z.writestr("Thumbnails/thumbnail.png", png(q.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation)), zipfile.ZIP_STORED)
        os.replace(tmp, ruta)
        self.ruta, self.nombre, self.sucio = ruta, os.path.basename(ruta), False

    @classmethod
    def abrir(cls, ruta):
        from core import gimpkrita
        if ruta.lower().endswith(gimpkrita.EXT):
            return gimpkrita.abrir(ruta)
        if ruta.lower().endswith(".ora"):
            with zipfile.ZipFile(ruta) as z:
                raiz = ET.fromstring(z.read("stack.xml"))
                d = cls(int(raiz.get("w")), int(raiz.get("h")), nombre=os.path.basename(ruta), ruta=ruta)
                d.capas = []

                def capas(s, dx=0, dy=0, op=1.0, ver=True):
                    for e in s:
                        x, y, o = dx + int(float(e.get("x", 0))), dy + int(float(e.get("y", 0))), op * float(e.get("opacity", 1))
                        v = ver and e.get("visibility", "visible") == "visible"
                        if e.tag == "stack":
                            capas(e, x, y, o, v)
                        elif e.tag == "layer":
                            lee = lambda n: foto.a_qimage(Image.open(io.BytesIO(z.read(n))))
                            im = lee(e.get("pachi-entera") or e.get("src"))
                            q = vacia(d.w, d.h)
                            p = P(q)
                            p.drawImage(x, y, im)
                            p.end()
                            m = next((i for i, t in enumerate(MODOS) if t[2] == e.get("composite-op")), 0)
                            c = Capa(e.get("name") or "Capa", q, round(o * 100), m, v)
                            c.clip = e.get("composite-op") == "svg:src-atop" or e.get("pachi-recorte") == "1"
                            c.alfa = e.get("alpha-preserve") == "true"
                            if e.get("pachi-mascara"):
                                c.masc = lee(e.get("pachi-mascara")).convertToFormat(FMT)
                            d.capas.insert(0, c)
                capas(raiz.find("stack"))
                d.i = len(d.capas) - 1
                d.recomponer()
                return d
        im, dt = foto.abrir(ruta)
        d = cls(im.width(), im.height(), nombre=os.path.basename(ruta), ruta=ruta, im=im)
        d.datos = dt
        return d


def camino_de(m):
    """Convierte una máscara de la varita en el contorno de selección."""
    h, w = m.shape
    a = np.packbits(m, 1, "little")
    n = (w + 31) // 32 * 4
    b = np.zeros((h, n), np.uint8)
    b[:, :a.shape[1]] = a
    q = QImage(b.tobytes(), w, h, n, QImage.Format_MonoLSB).copy()
    q.setColorTable([0xFFFFFFFF, 0xFF000000])
    from PySide6.QtGui import QBitmap
    p = QPainterPath()
    p.addRegion(QRegion(QBitmap.fromImage(q)))
    return p.simplified() if m.sum() < 400000 else p


# ---------------------------------------------------------------- filtros (PIL RGBA -> PIL RGBA)
def _rgb(f):
    def g(im, *a):
        al = im.getchannel("A")
        o = f(im.convert("RGB"), *a).convert("RGB")
        o.putalpha(al)
        return o
    return g


def _tono(im, t, s, l):
    h, sa, v = im.convert("HSV").split()
    h = h.point(lambda x: int(x + t / 360 * 256) % 256)
    sa = sa.point(lambda x: int(max(0, min(255, x * (1 + s / 100)))))
    im = Image.merge("HSV", (h, sa, v)).convert("RGB")
    return ImageEnhance.Brightness(im).enhance(1 + l / 100)


def _niveles(im, n, b, g):
    lo, hi = min(n, b - 1), max(b, n + 1)
    return im.point([int(255 * max(0, min(1, (i - lo) / (hi - lo))) ** (1 / max(.1, g))) for i in range(256)] * 3)


def _sepia(im, k):
    g = ImageOps.grayscale(im)
    return Image.blend(im, ImageOps.colorize(g, "#20140a", "#fff1d6", "#a8824f"), k / 100)


def _ruido(im, k):
    a = np.asarray(im).astype(np.int16)
    return Image.fromarray(np.clip(a + np.random.default_rng(7).normal(0, k, a.shape[:2])[..., None], 0, 255).astype(np.uint8))


def _pixelar(im, k):
    k = max(1, int(k))
    w, h = im.size
    return im.resize((max(1, w // k), max(1, h // k)), Image.BOX).resize((w, h), Image.NEAREST)


def _vineta(im, k):
    w, h = im.size
    y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
    return Image.fromarray((np.asarray(im) * np.clip(1 - k / 100 * np.clip(np.sqrt(x * x + y * y) - .35, 0, 1) * 1.1, 0, 1)[..., None]).astype(np.uint8))


def _desenfoque(im, r):
    a = im.getchannel("A")
    if a.getextrema()[0] == 255:
        return im.filter(ImageFilter.GaussianBlur(r))
    # con transparencia se desenfoca ya multiplicado, para que no aparezcan bordes negros
    q = foto.a_qimage(im).convertToFormat(QImage.Format_RGBA8888_Premultiplied)
    im = Image.frombytes("RGBA", im.size, bytes(q.constBits())).filter(ImageFilter.GaussianBlur(r))
    return foto.a_pil(QImage(im.tobytes(), im.width, im.height, im.width * 4, QImage.Format_RGBA8888_Premultiplied))


def _mov(im, n, ang):
    a = np.asarray(im).astype(np.float32)
    o, n = np.zeros_like(a), max(1, int(n))
    for k in range(n):
        d = k - n // 2
        o += np.roll(a, (round(d * math.sin(math.radians(ang))), round(d * math.cos(math.radians(ang)))), (0, 1))
    return Image.fromarray((o / n).astype(np.uint8), im.mode)


def _curvas(im, *cs):
    from apps.darkroom import evalua
    lut = []
    for k in (1, 2, 3):
        a, b = (c if len(c) > 1 else [[0, 0], [1, 1]] for c in (cs[k], cs[0]))
        lut += [round(255 * evalua(b, evalua(a, i / 255))) for i in range(256)]
    return im.point(lut)


def _balance(im, r, g, b, t):
    i = np.arange(256) / 255
    peso = [np.ones(256), np.clip(1.4 - 1.8 * i, 0, 1), 1 - np.abs(2 * i - 1) ** 2, np.clip(1.8 * i - .4, 0, 1)][int(t)]
    return im.point([int(x) for v in (r, g, b) for x in np.clip(i * 255 + v * 1.1 * peso, 0, 255)])


FILTROS = {
    "Brillo y contraste": (_rgb(lambda im, b, c: ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(1 + b / 100)).enhance(1 + c / 100)), [("Brillo", -100, 100, 0), ("Contraste", -100, 100, 0)]),
    "Tono y saturación": (_rgb(_tono), [("Tono", -180, 180, 0), ("Saturación", -100, 100, 0), ("Luz", -100, 100, 0)]),
    "Curvas": (_rgb(_curvas), "curvas"),
    "Balance de color": (_rgb(_balance), [("Cian · rojo", -100, 100, 0), ("Magenta · verde", -100, 100, 0), ("Amarillo · azul", -100, 100, 0), ("En: 0 todo · 1 sombras · 2 medios · 3 luces", 0, 3, 0)]),
    "Niveles": (_rgb(lambda im, n, b, g: _niveles(im, n, b, g / 100)), [("Negro", 0, 254, 0), ("Blanco", 1, 255, 255), ("Medios", 10, 300, 100)]),
    "Niveles automáticos": (_rgb(lambda im: ImageOps.autocontrast(im, .5)), []),
    None: None,
    "Blanco y negro": (_rgb(ImageOps.grayscale), []),
    "Sepia": (_rgb(_sepia), [("Fuerza", 0, 100, 80)]),
    "Invertir colores": (_rgb(ImageOps.invert), []),
    "Umbral": (_rgb(lambda im, u: ImageOps.grayscale(im).point(lambda x: 255 * (x >= u))), [("Corte", 1, 254, 128)]),
    "Posterizar": (_rgb(lambda im, b: ImageOps.posterize(im, int(b))), [("Tonos", 1, 7, 3)]),
    1: None,
    "Desenfocar": (_desenfoque, [("Radio", 1, 80, 6)]),
    "Desenfoque de movimiento": (_mov, [("Distancia", 2, 80, 20), ("Ángulo", 0, 180, 0)]),
    "Enfocar": (_rgb(lambda im, k, r: im.filter(ImageFilter.UnsharpMask(r, int(k), 2))), [("Fuerza", 10, 300, 100), ("Radio", 1, 10, 2)]),
    "Quitar ruido": (_rgb(lambda im, k: im.filter(ImageFilter.MedianFilter(2 * int(k) + 1))), [("Tamaño", 1, 4, 1)]),
    2: None,
    "Pixelar": (_pixelar, [("Tamaño", 2, 80, 12)]),
    "Grano": (_rgb(_ruido), [("Cantidad", 1, 80, 18)]),
    "Viñeta": (_rgb(_vineta), [("Fuerza", 0, 100, 60)]),
    "Relieve": (_rgb(lambda im: im.filter(ImageFilter.EMBOSS)), []),
    "Dibujo a lápiz": (_rgb(lambda im, r: ImageChops.dodge(ImageOps.grayscale(im), ImageOps.invert(ImageOps.grayscale(im)).filter(ImageFilter.GaussianBlur(r))) if hasattr(ImageChops, "dodge") else _lapiz(im, r)), [("Trazo", 1, 30, 8)]),
}


def _lapiz(im, r):
    g = ImageOps.grayscale(im)
    a = np.asarray(g).astype(np.float32)
    b = np.asarray(ImageOps.invert(g).filter(ImageFilter.GaussianBlur(r))).astype(np.float32)
    return Image.fromarray(np.clip(a * 255 / np.maximum(1, 255 - b), 0, 255).astype(np.uint8))


def filtrar(d, im, f, vals):
    """Aplica f a la imagen de la capa, solo dentro de la selección."""
    r = d.caja_sel()
    if r.isEmpty():
        return im
    o = foto.a_qimage(f(foto.a_pil(im.copy(r)), *vals)).convertToFormat(FMT)
    n = QImage(im)
    p = P(n)
    p.setRenderHint(P.Antialiasing)
    if d.sel:
        p.setClipPath(d.sel)
    p.setCompositionMode(P.CompositionMode_Source)
    p.drawImage(r.topLeft(), o)
    p.end()
    return n


# ---------------------------------------------------------------- pinceles
# espacio entre huellas, dispersión, giro (0, "azar" o "dir"), variación de tamaño, flujo por huella
PINCELES = {
    "Redondo": dict(esp=.08), "Plano": dict(esp=.06), "Tiza": dict(esp=.16, giro="azar"), "Cuentas": dict(esp=1.25),
    "Suave": dict(esp=.07, flujo=.25, dur=0), "Tinta": dict(esp=.05, vel=.65, dur=96), "Marcador": dict(esp=.1, flujo=.5, giro="dir"), "Carboncillo": dict(esp=.12, giro="azar", flujo=.55, disp=.06), "Acuarela": dict(esp=.14, flujo=.12, var=.12, giro="azar"),
    "Óleo": dict(esp=.05, giro="dir", flujo=.7), "Salpicado": dict(esp=.5, disp=.9, giro="azar", var=.5), "Hojas": dict(esp=.7, disp=1.1, giro="azar", var=.55), "Hierba": dict(esp=.18, disp=.35, var=.6), "Estrellas": dict(esp=.8, disp=1.2, giro="azar", var=.7), "Nubes": dict(esp=.25, disp=.5, giro="azar", var=.5, flujo=.16)}
_RUIDO = np.random.default_rng(3).random((512, 512)).astype(np.float32)


def _ruido_suave(n, k):
    im = Image.fromarray((_RUIDO[:k, :k] * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)
    return np.asarray(im).astype(np.float32) / 255


def punta(tipo, tam, dureza):
    """Alfa (0 a 1) de la huella de un pincel."""
    n = max(1, math.ceil(tam)) + 4
    y, x = np.ogrid[:n, :n]
    x, y = (x - (n - 1) / 2).astype(np.float32), (y - (n - 1) / 2).astype(np.float32)
    r = tam / 2
    if os.path.exists(tipo):  # una imagen: pincel importado
        im = Image.open(tipo).convert("L")
        k = tam / max(im.size)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        o = np.zeros((n, n), np.float32)
        a = np.asarray(im).astype(np.float32) / 255
        o[(n - a.shape[0]) // 2:][:a.shape[0], (n - a.shape[1]) // 2:][:, :a.shape[1]] = a
        return o

    def disco(d, r, dur):
        s = max(1.0, r * (1 - dur / 100))
        a = np.clip((r - d) / s + .5 * (s <= 1), 0, 1)
        return a * a * (3 - 2 * a) if s > 1 else a
    d = np.sqrt(x * x + y * y)
    if tipo == "Plano":
        a, b = (x + y) * .7071, (x - y) * .7071
        return disco(np.sqrt(a * a + (b * 3.2) ** 2), r, 60 + dureza * .4)
    if tipo == "Marcador":
        q = np.maximum(np.abs(x) * 2.4, np.abs(y))
        return disco(q, r, max(70, dureza))
    a = disco(d, r, dureza)
    if tipo == "Tiza":
        return a * (_ruido_suave(n, max(2, min(512, n // 2))) > .5)
    if tipo == "Carboncillo":
        return disco(np.sqrt(x * x + (y * 1.5) ** 2), r, 40) * np.clip(_ruido_suave(n, max(2, min(512, int(n / 1.6)))) * 2.4 - .9, 0, 1)
    if tipo == "Acuarela":
        a = disco(d + (_ruido_suave(n, 7) - .5) * r * .35, r * .92, 78)
        return a * (.45 + .55 * np.clip((d / max(1, r) - .55) * 2.6, 0, 1))
    if tipo == "Óleo":
        cerdas = np.asarray(Image.fromarray((_RUIDO[:1, :max(3, n // 3)] * 255).astype(np.uint8)).resize((n, 1), Image.BICUBIC)).astype(np.float32).T / 255
        return disco(np.sqrt((x * 3) ** 2 + y * y), r, 75) * np.clip(cerdas * 1.9 - .35, .05, 1)
    if tipo == "Nubes":
        return disco(d, r, 0) * np.clip(_ruido_suave(n, 6) * 1.6 - .25, 0, 1)
    if tipo in ("Salpicado", "Hojas", "Hierba", "Estrellas"):
        q = vacia(n, n)
        p = P(q)
        p.setRenderHint(P.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.black)
        p.translate(n / 2, n / 2)
        c = QPainterPath()
        if tipo == "Salpicado":
            g = np.random.default_rng(5)
            for _ in range(14):
                an, l, z = g.random() * 6.28, g.random() ** .6 * r * .85, r * (.03 + .14 * g.random() ** 2)
                c.addEllipse(QPointF(math.cos(an) * l, math.sin(an) * l), z, z)
        elif tipo == "Hojas":
            c.moveTo(0, -r)
            c.cubicTo(r * .75, -r * .4, r * .55, r * .5, 0, r * .8)
            c.cubicTo(-r * .55, r * .5, -r * .75, -r * .4, 0, -r)
            c.addRect(-r * .03, r * .7, r * .06, r * .3)
        elif tipo == "Hierba":
            for k, h in ((-.35, .8), (0, 1), (.3, .7)):
                c.moveTo(k * r * .5 - r * .07, r)
                c.quadTo(k * r * .4, 0, k * r * 1.9, -r * h)
                c.quadTo(k * r * .7, 0, k * r * .5 + r * .07, r)
        else:
            c = estrella(QRectF(-r, -r, 2 * r, 2 * r), 4, .22)
        p.fillPath(c, Qt.black)
        p.end()
        return pixeles(q)[..., 3].astype(np.float32) / 255
    return a


def sello(tipo, tam, dureza, color):
    """Una huella del pincel, del color pedido."""
    a = punta(tipo, tam, PINCELES.get(tipo, {}).get("dur", dureza) if tipo == "Suave" else dureza)
    c, n = QColor(color), a.shape[0]
    o = np.empty((n, n, 4), np.uint8)
    for k, v in enumerate((c.blue(), c.green(), c.red(), 255)):
        o[..., k] = a * v
    return QImage(o.tobytes(), n, n, n * 4, FMT).copy()


def importar_gbr(ruta, destino):
    """Pincel de GIMP (.gbr) o imagen PNG/JPG -> huella guardada como imagen gris. Devuelve (nombre, archivo)."""
    import struct
    nombre = os.path.splitext(os.path.basename(ruta))[0]
    if ruta.lower().endswith(".gbr"):
        b = open(ruta, "rb").read()
        h, v, w, al, by = struct.unpack_from(">5I", b)
        if v > 1 and b[20:24] != b"GIMP" or by not in (1, 4) or not 0 < w <= 4096 or not 0 < al <= 4096:
            raise ValueError("no es un pincel de GIMP que se conozca")
        nombre = b[28 if v > 1 else 20:h].split(b"\0")[0].decode("utf-8", "replace") or nombre
        a = np.frombuffer(b, np.uint8, w * al * by, h).reshape(al, w, by)
        a = a[..., 0] if by == 1 else a[..., 3]
    else:
        im = Image.open(ruta)
        im.thumbnail((1024, 1024))
        al = im.convert("RGBA").getchannel("A")
        a = np.asarray(al if al.getextrema()[0] < 255 else ImageOps.invert(im.convert("L")))
    nombre = "".join(c for c in nombre if c not in '/\\:*?"<>|')[:40].strip() or "Pincel"
    os.makedirs(destino, exist_ok=True)
    r = os.path.join(destino, nombre + ".png")
    Image.fromarray(np.ascontiguousarray(a)).save(r)
    return nombre, r


RETOQUES = ["Difuminar", "Desenfocar", "Enfocar", "Aclarar", "Oscurecer", "Saturar", "Desaturar"]


class Retoque:
    """Herramientas que trabajan con lo que ya está pintado, como el dedo sobre el carbón."""

    def __init__(self, d, modo, tam, dureza, fuerza):
        self.d, self.modo, self.f, self.carga = d, modo, fuerza / 100, None
        self.m = punta("Redondo", tam, dureza)[..., None]
        self.sel = d.mascara() if d.sel else None

    def toca(self, x, y):
        d, n = self.d, self.m.shape[0]
        x0, y0 = math.floor(x - n / 2), math.floor(y - n / 2)
        a, b, c, e = max(0, x0), max(0, y0), min(d.w, x0 + n), min(d.h, y0 + n)
        if c <= a or e <= b:
            return QRect()
        v = pixeles(d.c.dest)[b:e, a:c]
        z = v.astype(np.float32)
        m = self.m[b - y0:e - y0, a - x0:c - x0] * self.f
        if self.sel is not None:
            m = m * (self.sel[b:e, a:c, None] / 255)
        if self.modo == 0:
            if self.carga is None:
                self.carga = np.empty((n, n, 4), np.float32)
                self.carga[:] = z.mean((0, 1))
                self.carga[b - y0:e - y0, a - x0:c - x0] = z
            q = self.carga[b - y0:e - y0, a - x0:c - x0]
            o = z + (q - z) * np.minimum(m * 1.15, .96)
            q += (z - q) * (.12 + .5 * (1 - self.f))
        elif self.modo in (1, 2):
            r = max(1.0, n * .06)
            bl = np.asarray(Image.fromarray(v.copy(), "RGBA").filter(ImageFilter.GaussianBlur(r))).astype(np.float32)
            o = z + (bl - z) * m if self.modo == 1 else z + (z - bl) * m * .5
        else:
            o = z.copy()
            al = z[..., 3:]
            if self.modo == 3:
                o[..., :3] += (al - z[..., :3]) * m * .12
            elif self.modo == 4:
                o[..., :3] *= 1 - m * .12
            else:
                g = z[..., :3] @ np.array([.114, .587, .299], np.float32)
                o[..., :3] += (z[..., :3] - g[..., None]) * m * (.15 if self.modo == 5 else -.15)
        o[..., :3] = np.minimum(o[..., :3], o[..., 3:])
        if d.c.alfa:
            o[..., 3:] = z[..., 3:]
        v[:] = np.clip(o + .5, 0, 255)
        return QRect(a, b, c - a, e - b)


def estrella(r, puntas=5, hondo=.42):
    p, c = QPainterPath(), QPointF(r.center())
    for k in range(puntas * 2):
        a, m = -math.pi / 2 + k * math.pi / puntas, 1 if k % 2 == 0 else hondo
        q = QPointF(c.x() + math.cos(a) * r.width() / 2 * m, c.y() + math.sin(a) * r.height() / 2 * m)
        p.lineTo(q) if k else p.moveTo(q)
    p.closeSubpath()
    return p


def figura(t, a, b, regular=False, centro=False):
    """Camino de la figura entre dos puntos."""
    if t == "linea":
        if regular:
            an = round(math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x())) / 15) * 15
            l = math.hypot(b.x() - a.x(), b.y() - a.y())
            b = a + QPointF(math.cos(math.radians(an)) * l, math.sin(math.radians(an)) * l)
        p = QPainterPath(a)
        p.lineTo(b)
        return p
    if regular:
        m = max(abs(b.x() - a.x()), abs(b.y() - a.y()))
        b = a + QPointF(math.copysign(m, b.x() - a.x()), math.copysign(m, b.y() - a.y()))
    if centro:
        a = a * 2 - b
    r, p = QRectF(a, b).normalized(), QPainterPath()
    if t == "rect":
        p.addRect(r)
    elif t == "elip":
        p.addEllipse(r)
    elif t == "redondo":
        p.addRoundedRect(r, min(r.width(), r.height()) * .18, min(r.width(), r.height()) * .18)
    elif t == "flecha":
        p.addPolygon([QPointF(r.x() + r.width() * x, r.y() + r.height() * y) for x, y in ((0, .3), (.6, .3), (.6, 0), (1, .5), (.6, 1), (.6, .7), (0, .7), (0, .3))])
    elif t == "triangulo":
        p.addPolygon([QPointF(r.center().x(), r.y()), r.bottomRight(), r.bottomLeft(), QPointF(r.center().x(), r.y())])
    elif t == "corazon":
        x, y, w, h = r.x(), r.y(), r.width(), r.height()
        p.moveTo(x + w / 2, y + h)
        p.cubicTo(x - w * .1, y + h * .6, x - w * .02, y - h * .08, x + w * .28, y)
        p.cubicTo(x + w * .42, y, x + w / 2, y + h * .12, x + w / 2, y + h * .25)
        p.cubicTo(x + w / 2, y + h * .12, x + w * .58, y, x + w * .72, y)
        p.cubicTo(x + w * 1.02, y - h * .08, x + w * 1.1, y + h * .6, x + w / 2, y + h)
    else:
        p = estrella(r)
    return p
