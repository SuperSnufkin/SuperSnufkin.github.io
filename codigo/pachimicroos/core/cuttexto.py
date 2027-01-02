"""PachiCut: textos y subtítulos dibujados con sus tipografías."""
import os
from collections import OrderedDict

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QTransform

from core.paths import data_dir, resource

_f = {}


def carpeta(n):
    d = data_dir() / "pachicut" / n
    d.mkdir(parents=True, exist_ok=True)
    return str(d)


def fuente(n):
    """Familia, estilo y si tiene peso variable."""
    if n not in _f:
        r = os.path.join(carpeta("tipos"), n)
        if not os.path.exists(r):
            r = str(resource("assets", "pachicut", "fonts", n))
        i = QFontDatabase.addApplicationFont(r)
        fam = QFontDatabase.applicationFontFamilies(i) if i >= 0 else []
        with open(r if os.path.exists(r) else __file__, "rb") as f:
            var = b"fvar" in f.read(600)
        est = QFontDatabase.styles(fam[0]) if fam else []
        pista = os.path.splitext(n)[0].split("-")[-1].lower()
        _f[n] = (fam[0] if fam else "sans", next((e for e in est if e.lower().replace(" ", "") == pista), est[0] if est else ""), var)
    return _f[n]


def letra(n, px, espacio=0):
    fam, est, var = fuente(n)
    f = QFont(fam)
    if var:
        f.setVariableAxis(QFont.Tag("wght"), 700)
        f.setItalic("Italic" in n)
    elif est:
        f.setStyleName(est)
    f.setPointSizeF(max(1, px))
    f.setHintingPreference(QFont.PreferNoHinting)
    if espacio:
        f.setLetterSpacing(QFont.AbsoluteSpacing, px * espacio / 100)
    return f


_lienzo = None


def metrica(f):
    global _lienzo
    if _lienzo is None:
        _lienzo = QImage(4, 4, QImage.Format_ARGB32_Premultiplied)
        _lienzo.setDotsPerMeterX(2835)  # 72 por pulgada: un punto es un píxel
        _lienzo.setDotsPerMeterY(2835)
    return QFontMetricsF(f, _lienzo)


def renglones(t, W, H):
    """Letra, métrica, renglones y tamaño en píxeles del texto en un cuadro de W × H."""
    px = t.tam * 1.6 * min(W, H) / 1080
    f = letra(t.fuente, px, t.espacio)
    m = metrica(f)
    mx, ls = W * t.ancho / 100, []
    for x in (t.texto.upper() if t.mayus else t.texto).split("\n"):
        a = ""
        for w in x.split(" "):
            b = f"{a} {w}" if a else w
            if a and m.horizontalAdvance(b) > mx:
                ls.append(a)
                a = w
            else:
                a = b
        ls.append(a)
    return f, m, ls, px


def medida(t, W, H):
    """Ancho y alto que ocupa, para el marco de la vista previa."""
    _, m, ls, px = renglones(t, W, H)
    return max(m.horizontalAdvance(x) for x in ls) + px * .4, m.height() * 1.02 * len(ls) + px * .2


def rotulo(t, W, H, visibles):
    """Imagen RGBA con alfa multiplicado."""
    f, m, ls, px = renglones(t, W, H)
    e = min(W, H) / 1080
    alto = m.height() * 1.02
    bw = t.borde_ancho * e if t.borde else 0
    r = t.sombra / 100 * px * .22
    mx, my = px * (.35 if t.fondo else .1) + bw + r * 2, px * (.16 if t.fondo else .1) + bw + r * 2
    an = [m.horizontalAdvance(x) for x in ls]
    k = m.ascent() / QFontMetricsF(f).ascent()  # el trazo usa la resolución de la pantalla
    w, h = int(min(4096, max(an) + mx * 2 + 1)), int(min(4096, alto * len(ls) + my * 2 + 1))

    def hoja():
        i = QImage(w, h, QImage.Format_RGBA8888_Premultiplied)
        i.fill(Qt.transparent)
        i.setDotsPerMeterX(2835)
        i.setDotsPerMeterY(2835)
        p = QPainter(i)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.setFont(f)
        return i, p
    g, pg = hoja()
    resto, y = visibles, my + m.ascent()
    for x, a in zip(ls, an):
        v = x[:max(0, resto)]
        resto -= len(x) + 1
        x0 = mx if t.alinea == 0 else w - mx - a if t.alinea == 2 else (w - a) / 2
        if v:
            if bw:
                c = QPainterPath()
                c.addText(QPointF(0, 0), f, v)
                c = QTransform(k, 0, 0, k, x0, y).map(c)
                pg.strokePath(c, QPen(QColor(t.borde), bw * 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            pg.setPen(QColor(t.color))
            pg.drawText(QPointF(x0, y), v)
        y += alto
    pg.end()
    i, p = hoja()
    if t.fondo:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t.fondo))
        p.drawRoundedRect(QRectF(r * 2, r * 2, w - r * 4, h - r * 4), px * .14, px * .14)
    if r > .3:
        p.drawImage(QPointF(0, r * .35), _sombra(g, r))
    p.drawImage(0, 0, g)
    p.end()
    return i


def _sombra(g, r):
    from PIL import Image, ImageFilter
    w, h = g.width(), g.height()
    a = Image.frombuffer("RGBA", (w, h), bytes(g.constBits()), "raw", "RGBA", g.bytesPerLine(), 1).getchannel("A").filter(ImageFilter.GaussianBlur(r * .5))
    o = Image.merge("RGBA", (Image.new("L", (w, h)),) * 3 + (a.point(lambda v: v * 176 // 255),))
    b = o.tobytes()
    s = QImage(b, w, h, w * 4, QImage.Format_RGBA8888_Premultiplied).copy()
    s.setDotsPerMeterX(2835)
    s.setDotsPerMeterY(2835)
    return s


class Guarda(OrderedDict):
    """Memoria corta: bota lo más viejo."""

    def __init__(self, n, al_botar=None):
        super().__init__()
        self.n, self.bota = n, al_botar

    def pon(self, k, v):
        self[k] = v
        while len(self) > self.n:
            _, x = self.popitem(last=False)
            self.bota and self.bota(x)
        return v
