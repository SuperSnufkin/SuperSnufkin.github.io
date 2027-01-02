"""Paint: dibuja y retoca con capas. Guarda en OpenRaster y exporta a los formatos de siempre."""
import math
import os
import random
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QConicalGradient, QLinearGradient, QRadialGradient, QCursor, QFont, QFontMetricsF, QImage, QInputDevice, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QFontComboBox, QGridLayout, QInputDialog, QLineEdit, QPlainTextEdit, QPushButton, QSizePolicy, QSpinBox, QWidget)

from core import bus, foto, settings, theme
from core import lienzo as Z
from core.paths import data_file
from core.lienzo import FMT, Doc, vacia
from core.ui import Ajuste, Boton, Fila, H, Icono, Pagina, Portada, Rejilla, Seg, V, abrir_archivos, bajo, btn, cabeza, caja, dim, guardar_como, h2, ib, lab, menu, pri, scroll, tarea, vaciar

PALETA = "#000000 #4a4a4a #909090 #ffffff #7a1f1f #e03a3a #f5820b #ffc24a #f4ee4a #8fce2a #2c9c3e #1f5145 #4adcf0 #1b7fd0 #213a6b #6a4a94 #b0159c #f4b0a8 #a8692c #5a3a1e #f6efe4 #a67c52 #4a734c #2c6a6a".split()
HERR = [("lapiz", "Lápiz", "P"), ("pincel", "Pincel", "B"), ("borrador", "Borrador", "E"), ("cubo", "Rellenar", "G"), ("linea", "Línea", "L"), ("curva", "Curva: traza la línea y luego dóblala", "Q"), ("rect", "Rectángulo", "R"), ("elip", "Elipse", "O"), ("estrella", "Más figuras", "F"), ("texto", "Texto", "T"), ("gotero", "Tomar un color", "I"), ("selec", "Seleccionar", "S"), ("varita", "Varita: selecciona un color parecido", "W"),
        ("recorte", "Recortar", "C"), ("aero", "Aerógrafo", "A"), ("sello", "Clonar: Ctrl + clic marca el origen", "K"), ("gota", "Retocar: difumina, desenfoca, aclara…", "M"), ("efecto", "Degradado", "D"), ("mascara", "Mover y transformar", "V"), ("lupa", "Acercar; clic derecho aleja", "Z")]
FIGURAS = [("estrella", "Estrella"), ("redondo", "Rectángulo redondeado"), ("triangulo", "Triángulo"), ("flecha", "Flecha"), ("corazon", "Corazón")]
TRAZO = ("lapiz", "pincel", "borrador", "aero", "sello", "gota")
FORMAS = ("linea", "curva", "rect", "elip", "estrella")


class Rueda(QWidget):
    """Anillo de tonos con el cuadro de saturación y brillo adentro."""
    cambio = Signal(QColor)

    def __init__(self):
        super().__init__()
        self.h, self.s, self.v, self.ag, self._k = 0.0, 1.0, 1.0, None, None
        self.setFixedHeight(132)
        self.setCursor(Qt.CrossCursor)
        self.setAccessibleName("Rueda de color")

    def poner(self, c):
        h, s, v, _ = c.getHsvF()
        if h >= 0 and s > 0:
            self.h = h
        self.s, self.v = s, v
        self.update()

    def _geo(self):
        r = self.height() / 2 - 2
        c = QPointF(self.width() / 2, self.height() / 2)
        q = (r - 15) * .7071
        return c, r, QRectF(c.x() - q, c.y() - q, 2 * q, 2 * q)

    def paintEvent(self, e):
        import numpy as np
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        c, r, q = self._geo()
        g = QConicalGradient(c, 90)
        for k in range(13):
            g.setColorAt(k / 12, QColor.fromHsvF(1 - k / 12 if k else 0, 1, 1))
        p.setPen(QPen(g, 12))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, r - 6, r - 6)
        k = round(self.h, 3)
        if self._k is None or self._k[0] != k:
            t = np.array(QColor.fromHsvF(min(.9999, self.h), 1, 1).getRgbF()[2::-1], np.float32)
            x, y = np.linspace(0, 1, 64, dtype=np.float32)[None, :, None], np.linspace(1, 0, 64, dtype=np.float32)[:, None, None]
            o = np.full((64, 64, 4), 255, np.uint8)
            o[..., :3] = (1 + (t - 1) * x) * y * 255
            self._k = k, QImage(o.tobytes(), 64, 64, 256, QImage.Format_RGB32).copy()
        p.drawImage(q, self._k[1], QRectF(.5, .5, 63, 63))
        a = self.h * 2 * math.pi - math.pi / 2
        for z in (c + QPointF(math.cos(a), math.sin(a)) * (r - 6), QPointF(q.x() + self.s * q.width(), q.y() + (1 - self.v) * q.height())):
            for co, w in (("#000000", 3.4), ("#ffffff", 1.8)):
                p.setPen(QPen(QColor(co), w))
                p.drawEllipse(z, 5, 5)

    def mousePressEvent(self, e):
        c, r, q = self._geo()
        d = e.position() - c
        self.ag = "h" if math.hypot(d.x(), d.y()) > r - 14 else "s"
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        c, r, q = self._geo()
        if self.ag == "h":
            d = e.position() - c
            self.h = (math.atan2(d.y(), d.x()) + math.pi / 2) / (2 * math.pi) % 1
        elif self.ag:
            self.s = max(0, min(1, (e.position().x() - q.x()) / q.width()))
            self.v = max(0, min(1, 1 - (e.position().y() - q.y()) / q.height()))
        self.update()
        self.cambio.emit(QColor.fromHsvF(min(.9999, self.h), self.s, self.v))

    def mouseReleaseEvent(self, e):
        self.ag = None


class Flot:
    """Algo suelto sobre el lienzo que se mueve, gira y cambia de tamaño antes de fijarse."""

    def __init__(self, im, centro, info=None):
        self.im, self.c, self.w, self.h, self.g, self.info, self.quad = im, QPointF(centro), im.width(), im.height(), 0.0, info, None

    def t(self):
        if self.quad:  # esquinas libres: perspectiva
            w, h = self.im.width(), self.im.height()
            t = QTransform.quadToQuad(QPolygonF([QPointF(0, 0), QPointF(w, 0), QPointF(w, h), QPointF(0, h)]), QPolygonF(self.quad))
            return t if isinstance(t, QTransform) else QTransform()
        return QTransform().translate(self.c.x(), self.c.y()).rotate(self.g).scale(self.w / self.im.width(), self.h / self.im.height()).translate(-self.im.width() / 2, -self.im.height() / 2)

    def esq(self):
        if self.quad:
            a, b, c, d = self.quad
            return [a, (a + b) / 2, b, (b + c) / 2, c, (c + d) / 2, d, (d + a) / 2]
        t = QTransform().translate(self.c.x(), self.c.y()).rotate(self.g)
        return [t.map(QPointF(x * self.w / 2, y * self.h / 2)) for x, y in ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))]


class Lienzo(QWidget):
    cursor = Signal(object)

    def __init__(self, app):
        super().__init__()
        self.a, self.d, self.z, self.o, self.ult, self.ag = app, None, 1.0, QPointF(0, 0), None, None
        self.flot = self.prev = self.orig = self.lazo = self.corte = None
        self.pres, self.fase, self.esp, self.m = 1.0, 0, False, QPointF(-99, -99)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(200, 160)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.t = QTimer(self, interval=160)
        self.t.timeout.connect(self._hormigas)
        self.t_aero = QTimer(self, interval=24)
        self.t_aero.timeout.connect(lambda: self._huella(self.ult))

    R = 22  # ancho de las reglas

    def _hormigas(self):
        self.fase = (self.fase + 1) % 8
        if self.d and self.d.sel and self.isVisible():
            self.update()

    def centrar(self, ajustar=True):
        if not self.d:
            return
        g = self.R if self.a.o["reglas"] else 0
        W, H = self.width() - g, self.height() - g
        if ajustar:
            self.z = min(1.0 if self.d.w > 64 else 8, (W - 40) / self.d.w, (H - 40) / self.d.h)
        self.o = QPointF(g + (W - self.d.w * self.z) / 2, g + (H - self.d.h * self.z) / 2)
        self.a.zoom_txt()
        self.update()

    def acercar(self, k, q=None):
        q = q or QPointF(self.width() / 2, self.height() / 2)
        x = self.a_doc(q)
        z = max(.03, min(40, self.z * k))
        if abs(z - 1) < .04:
            z = 1.0
        self.z = z
        self.o = q - x * z
        self.a.zoom_txt()
        self.update()

    def a_doc(self, q):
        return (QPointF(q) - self.o) / self.z

    def a_vista(self, q):
        return QPointF(q) * self.z + self.o

    def tocar(self, r):
        """Repinta solo el pedazo r del documento."""
        if not r.isEmpty():
            self.update(QRectF(self.a_vista(QPointF(r.topLeft())), QSize(r.width(), r.height()).toSizeF() * self.z).toAlignedRect().adjusted(-2, -2, 2, 2))

    # ------------------------------------------------------------ dibujo
    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.fillRect(e.rect(), QColor("#1a1c1b"))
        d = self.d
        if not d:
            return
        v = QRectF(self.o, QSize(d.w, d.h).toSizeF() * self.z)
        vis = v.intersected(QRectF(e.rect())).toAlignedRect()
        # cuadros de transparencia
        if not hasattr(self, "_cua"):
            self._cua = QPixmap(16, 16)
            self._cua.fill(QColor("#e9e9e9"))
            q = QPainter(self._cua)
            q.fillRect(0, 0, 8, 8, QColor("#c9c9c9"))
            q.fillRect(8, 8, 8, 8, QColor("#c9c9c9"))
            q.end()
        p.save()
        p.setClipRect(v)
        p.drawTiledPixmap(vis, self._cua, QPoint(int(vis.x() - v.x()), int(vis.y() - v.y())))
        # solo el pedazo visible, a píxel exacto
        a, b = self.a_doc(vis.topLeft()), self.a_doc(vis.bottomRight())
        r = QRect(QPoint(math.floor(a.x()) - 1, math.floor(a.y()) - 1), QPoint(math.ceil(b.x()) + 1, math.ceil(b.y()) + 1)).intersected(d.rect())
        p.setRenderHint(QPainter.SmoothPixmapTransform, self.z < 2)
        p.drawImage(QRectF(self.a_vista(r.topLeft()), QSize(r.width(), r.height()).toSizeF() * self.z), d.comp, QRectF(r))
        p.translate(self.o)
        p.scale(self.z, self.z)
        if self.flot:
            p.save()
            if self.z < 2:
                p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.setTransform(self.flot.t(), True)
            p.setOpacity(d.c.op / 100)
            p.drawImage(0, 0, self.flot.im)
            p.restore()
        if self.prev:
            p.setRenderHint(QPainter.Antialiasing)
            self.a.pinta_figura(p, self.prev)
        p.restore()
        if self.a.o["cuad"] and self.z >= 6:
            p.setPen(QPen(QColor(0, 0, 0, 50), 1))
            for x in range(r.left(), r.right() + 2):
                p.drawLine(self.a_vista(QPointF(x, r.top())), self.a_vista(QPointF(x, r.bottom() + 1)))
            for y in range(r.top(), r.bottom() + 2):
                p.drawLine(self.a_vista(QPointF(r.left(), y)), self.a_vista(QPointF(r.right() + 1, y)))
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(Qt.NoBrush)

        def ants(c):
            for k, (co, des) in enumerate((("#000000", 0), ("#ffffff", 4))):
                n = QPen(QColor(co), 1, Qt.CustomDashLine)
                n.setDashPattern([4, 4])
                n.setDashOffset(self.fase + des)
                p.setPen(n)
                p.drawPath(c)
        T = QTransform().translate(self.o.x(), self.o.y()).scale(self.z, self.z)
        for c in (d.sel, self.lazo):
            if c and not self.flot:
                ants(T.map(c))
        if self.corte:
            c = QRectF(self.a_vista(self.corte.topLeft()), self.corte.size() * self.z)
            o = QPainterPath()
            o.addRect(v)
            o.addRect(c)
            p.fillPath(o, QColor(0, 0, 0, 140))
            p.setPen(QPen(QColor("white"), 1.5))
            p.drawRect(c)
        if self.flot:
            es = [self.a_vista(q) for q in self.flot.esq()]
            p.setPen(QPen(theme.color("ac"), 1.3))
            p.drawPolygon(QPolygonF([es[0], es[2], es[4], es[6]]))
            g = self._asa_giro(es)
            if not self.flot.quad:
                p.drawLine(es[1], g)
            p.setBrush(QColor("white"))
            for q in es:
                p.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
            if not self.flot.quad:
                p.drawEllipse(g, 5, 5)
        elif self.a.h in TRAZO and self.underMouse() and not self.esp:
            r = self.a.o["tam"] * self.z / 2 if self.a.h != "lapiz" or self.a.o["tam"] > 2 else 2
            p.setBrush(Qt.NoBrush)
            for c, k in (("#000000", 0), ("#ffffff", 1)):
                p.setPen(QPen(QColor(c), 1))
                p.drawEllipse(self.m, max(1.5, r - k), max(1.5, r - k))
            if self.a.h == "sello" and self.orig:
                q = self.a_vista(self.orig if not self.ag else self.orig + self.ult - self.ag[1])
                p.drawLine(q - QPointF(7, 0), q + QPointF(7, 0))
                p.drawLine(q - QPointF(0, 7), q + QPointF(0, 7))
        for k in self.a.o["sim"]:
            p.setPen(QPen(theme.color("ac"), 1, Qt.DashLine))
            if k == "h":
                p.drawLine(QPointF(v.center().x(), v.top()), QPointF(v.center().x(), v.bottom()))
            else:
                p.drawLine(QPointF(v.left(), v.center().y()), QPointF(v.right(), v.center().y()))
        if self.a.o["reglas"]:
            self._reglas(p, t)

    def _asa_giro(self, es):
        d = es[1] - (es[1] + es[5]) / 2
        l = max(1, math.hypot(d.x(), d.y()))
        return es[1] + d / l * 24

    def _reglas(self, p, t):
        g, W, H = self.R, self.width(), self.height()
        p.setRenderHint(QPainter.Antialiasing, False)
        p.fillRect(0, 0, W, g, theme.color("bg"))
        p.fillRect(0, 0, g, H, theme.color("bg"))
        paso = next(x for x in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000) if x * self.z >= 46)
        f = QFont(theme.family())
        f.setPixelSize(9)
        p.setFont(f)
        for eje, L, o in ((0, W, self.o.x()), (1, H, self.o.y())):
            x = math.floor((g - o) / self.z / paso) * paso
            while x * self.z + o < L:
                q = x * self.z + o
                for k in range(5):
                    s = q + k * paso * self.z / 5
                    if s < g:
                        continue
                    l = 9 if k == 0 else 4
                    p.setPen(theme.color("dim"))
                    p.drawLine(QPointF(s, g - l), QPointF(s, g)) if not eje else p.drawLine(QPointF(g - l, s), QPointF(g, s))
                if q >= g:
                    if not eje:
                        p.drawText(QPointF(q + 3, 10), str(x))
                    else:
                        p.save()
                        p.translate(10, q - 3)
                        p.rotate(-90)
                        p.drawText(0, 0, str(x))
                        p.restore()
                x += paso
        p.setPen(QPen(theme.color("ac"), 1))
        p.drawLine(QPointF(self.m.x(), 0), QPointF(self.m.x(), g))
        p.drawLine(QPointF(0, self.m.y()), QPointF(g, self.m.y()))
        p.fillRect(0, 0, g, g, theme.color("bg"))

    # ------------------------------------------------------------ trazos
    def _empieza(self, x):
        d, o, h = self.d, self.a.o, self.a.h
        d.antes()
        self.pin = Z.PINCELES.get(o["pin"], dict(esp=.15)) if h == "pincel" else dict(esp=.08)
        self.base = QImage(d.comp) if h == "sello" else None
        self.ret = None
        if h == "gota":
            d.c.dest = QImage(d.c.dest)  # copia propia: la anterior queda para deshacer
            self.ret = Z.Retoque(d, o["ret"], max(3, o["tam"]), o["dur"], o["fz"])
        else:
            d.trazo = vacia(d.w, d.h)
            d.top = 1.0 if h == "lapiz" else o["op"] / 100
            d.tmodo = QPainter.CompositionMode_DestinationOut if h == "borrador" else QPainter.CompositionMode_SourceOver
        self.sell, self.dir, self.vel = None, 0.0, 0.0
        self.resto, self.ult, self.pt, self.cam = 0.0, x, [x], None
        if self.pin.get("giro") != "dir":
            self._huella(x)
        if h == "aero":
            self.t_aero.start()

    def _sello(self, k=1.0):
        o, h = self.a.o, self.a.h
        t = max(1.0, o["tam"] * k * (self.pres if o["ptam"] else 1))
        t = round(t, 1) if t < 12 else round(t)
        c = self.a.bg if self.der else self.a.fg
        K = (h, t, o["dur"], o["pin"], c.name())
        if self.sell is None:
            self.sell = {}
        if K not in self.sell:
            if len(self.sell) > 60:
                self.sell.clear()
            tipo = self.a.punta() if h == "pincel" else "Redondo"
            self.sell[K] = Z.sello(tipo, t, 0 if h == "aero" else self.pin.get("dur", o["dur"]), c if h != "borrador" else "#000")
        return self.sell[K], t

    def _simetria(self, x):
        pts = [x]
        for k in self.a.o["sim"]:
            pts += [QPointF(self.d.w - q.x(), q.y()) if k == "h" else QPointF(q.x(), self.d.h - q.y()) for q in pts]
        return pts

    def _huella(self, x):
        d, h, o = self.d, self.a.h, self.a.o
        if self.ret:
            r = QRect()
            for q in self._simetria(x)[:1 if o["ret"] == 0 else 4]:
                r |= self.ret.toca(q.x(), q.y())
            return self.tocar(d.recomponer(r))
        p = QPainter(d.trazo)
        if d.sel:
            p.setRenderHint(QPainter.Antialiasing)
            p.setClipPath(d.sel)
        r = QRect()
        if h == "lapiz":
            c = self.a.bg if self.der else self.a.fg
            n = max(1, round(o["tam"]))
            for q in self._simetria(x):
                f = QRect(math.floor(q.x() - (n - 1) / 2), math.floor(q.y() - (n - 1) / 2), n, n)
                p.fillRect(f, c)
                r |= f
        else:
            m = self.pin
            k = 1 - random.random() * m.get("var", 0)
            if m.get("vel"):
                k *= 1 - m["vel"] * min(1, self.vel / 34)
            s, t = self._sello(k)
            if m.get("disp"):
                a, l = random.random() * 6.283, random.random() ** .5 * m["disp"] * o["tam"] / 2
                x = x + QPointF(math.cos(a) * l, math.sin(a) * l)
            g = self.dir if m.get("giro") == "dir" else random.random() * 360 if m.get("giro") == "azar" else 0
            p.setOpacity((.1 if h == "aero" else m.get("flujo", 1)) * (self.pres if o["pop"] else 1))
            for q in self._simetria(x):
                e = QPointF(q.x() - s.width() / 2, q.y() - s.height() / 2)
                z = s
                if h == "sello" and self.orig:
                    z = QImage(s)
                    i = QPainter(z)
                    i.setCompositionMode(QPainter.CompositionMode_SourceIn)
                    i.drawImage(QPointF(0, 0), self.base, QRectF(e + self.orig - self.ag[1], z.size().toSizeF()))
                    i.end()
                if g:
                    p.save()
                    p.setRenderHint(QPainter.SmoothPixmapTransform)
                    p.translate(q)
                    p.rotate(g)
                    p.drawImage(QPointF(-s.width() / 2, -s.height() / 2), z)
                    p.restore()
                    l = s.width() * .71 + 2
                    r |= QRectF(q.x() - l, q.y() - l, 2 * l, 2 * l).toAlignedRect()
                else:
                    p.drawImage(e, z)
                    r |= QRectF(e, s.size().toSizeF()).toAlignedRect()
        p.end()
        self.tocar(d.recomponer(r))

    def _sigue(self, x, fin=False):
        """Une los puntos con una curva suave y reparte las huellas parejas."""
        if self.a.o["est"] and not fin:  # estabilizador: el trazo va detrás de la mano y borra el temblor
            x = self.ult + (x - self.ult) * (1 - .93 * self.a.o["est"] / 100)
        self.pt.append(x)
        a = self.ult
        if self.a.h == "lapiz" and self.a.o["tam"] < 3:
            d = self.d
            p = QPainter(d.trazo)
            if d.sel:
                p.setClipPath(d.sel)
            p.setPen(QPen(self.a.bg if self.der else self.a.fg, max(1, round(self.a.o["tam"])), Qt.SolidLine, Qt.SquareCap))
            r = QRect()
            for i, j in zip(self._simetria(a), self._simetria(x)):
                i, j = QPoint(math.floor(i.x()), math.floor(i.y())), QPoint(math.floor(j.x()), math.floor(j.y()))
                p.drawLine(i, j)
                r |= QRect(i, j).normalized().adjusted(-3, -3, 3, 3)
            p.end()
            self.tocar(d.recomponer(r))
            self.ult = x
            return
        c = QPainterPath(self.cam or a)
        if len(self.pt) > 2 and not fin:
            m = (self.pt[-2] + x) / 2
            c.quadTo(self.pt[-2], m)
        else:
            m = x if fin else (a + x) / 2
            c.lineTo(m)
        self.cam = m
        L = c.length()
        self.vel += (L - self.vel) * .3
        t = max(1.0, self.a.o["tam"] * (self.pres if self.a.o["ptam"] else 1))
        paso = max(.7, t * (self.pin["esp"] if self.a.h != "lapiz" else .4) * (1 if not self.ret else .6))
        q = self.resto
        while q <= L and L > 0:
            f = c.percentAtLength(q)
            self.dir = -c.angleAtPercent(f)
            self._huella(c.pointAtPercent(f))
            q += paso
        self.resto = q - L
        self.ult = x

    def _acaba(self):
        self.t_aero.stop()
        self.d.fundir()
        self.tocar(self.d.recomponer())
        self.a.cambio()

    # ------------------------------------------------------------ ratón y tableta
    def tabletEvent(self, e):
        if not self.a.tableta:  # apareció una tableta: sus ajustes se muestran
            self.a.tableta = True
            self.a.w_pr.show()
            self.a.w_po.show()
        self.pres = max(.08, e.pressure()) if e.type() != QEvent.TabletRelease else 1.0
        e.ignore()  # Qt lo convierte en un evento de ratón con la presión ya guardada

    def mousePressEvent(self, e):
        self.setFocus()
        if not self.d:
            return
        q, x, h, d = e.position(), self.a_doc(e.position()), self.a.h, self.d
        self.der = e.button() == Qt.RightButton
        if e.button() == Qt.MiddleButton or self.esp:
            self.ag = ("pan", q, QPointF(self.o))
            self.setCursor(Qt.ClosedHandCursor)
            return
        if self.flot:
            es = [self.a_vista(k) for k in self.flot.esq()]
            f = self.flot
            g = self._asa_giro(es)
            k = next((i for i, s in enumerate(es) if (s - q).manhattanLength() < 14), None)
            if not f.quad and (g - q).manhattanLength() < 16:
                self.ag = ("giro", x)
            elif k is not None and (f.quad or e.modifiers() & Qt.ControlModifier and k % 2 == 0):
                if k % 2 == 0:
                    f.quad = f.quad or f.esq()[::2]
                    self.ag = ("quad", k // 2)
            elif k is not None:
                self.ag = ("esc", k, (QPointF(f.c), f.w, f.h), f.esq()[(k + 4) % 8])
            elif QPolygonF(es).containsPoint(q, Qt.OddEvenFill):
                self.ag = ("mueve", x, QPointF(f.c), list(f.quad or []))
            else:
                self.a.fijar()
            return
        if not d.c.ver and h in TRAZO + FORMAS + ("cubo", "efecto"):
            return self.a.decir("La capa está oculta: enciende su ojo para dibujar en ella")
        if h == "lupa":
            self.acercar(.67 if self.der else 1.5, q)
        elif h == "gotero" or e.modifiers() & Qt.AltModifier and h in TRAZO + ("cubo",):
            self.ag = ("gotero",)
            self._gota(x)
        elif h == "sello" and (e.modifiers() & Qt.ControlModifier or self.orig is None):
            self.orig = x
            self.a.decir("Origen marcado. Ahora pinta donde quieras la copia.")
            self.update()
        elif h in TRAZO:
            if e.modifiers() & Qt.ShiftModifier and self.ult:
                a = self.ult
                self.ag = ("trazo", x)
                self._empieza(a)
                self._sigue(x)
                self._sigue(x)
            else:
                self.ag = ("trazo", x)
                self._empieza(x)
        elif h == "cubo":
            if d.rect().contains(QPoint(math.floor(x.x()), math.floor(x.y()))) and (not d.sel or d.sel.contains(x)):
                c = QColor(self.a.bg if self.der else self.a.fg)
                c.setAlphaF(self.a.o["op"] / 100)
                d.rellenar(math.floor(x.x()), math.floor(x.y()), c, self.a.o["tol"])
                self.update()
                self.a.cambio()
        elif h == "curva" and self.prev and self.prev[0] == "dobla":
            self.ag = ("dobla",)
            self._dobla(x)
        elif h in FORMAS or h == "efecto":
            self.ag = ("forma", x)
        elif h == "selec":
            if d.sel and d.sel.contains(x) and not e.modifiers():
                return self.a.levantar(x)
            self.ag = ("sel", x, e.modifiers())
            self.lazo = QPainterPath(x)
        elif h == "varita":
            i = QPoint(math.floor(x.x()), math.floor(x.y()))
            if d.rect().contains(i):
                self._pone_sel(Z.camino_de(d.zona_igual(i.x(), i.y(), self.a.o["tol"], self.a.o["junto"])), e.modifiers())
        elif h == "recorte":
            self.ag = ("corte", x)
            self.corte = None
        elif h == "texto":
            self.a.texto(x)
        elif h == "mascara":
            self.a.levantar(x)

    def _gota(self, x):
        i = QPoint(math.floor(x.x()), math.floor(x.y()))
        if self.d.rect().contains(i):
            c = self.d.comp.pixelColor(i)
            if c.alpha():
                c.setAlpha(255)
                self.a.color(c, self.der)

    def _pone_sel(self, c, mod):
        d = self.d
        d.antes()
        r = QPainterPath()
        r.addRect(QRectF(d.rect()))
        c = c.intersected(r)
        if d.sel and mod & Qt.ShiftModifier:
            c = d.sel.united(c)
        elif d.sel and mod & Qt.AltModifier:
            c = d.sel.subtracted(c)
        d.sel = None if c.isEmpty() else c
        self.t.start() if d.sel else self.t.stop()
        self.update()
        self.a.cambio(False)

    def mouseMoveEvent(self, e):
        q = e.position()
        v, self.m = self.m, q
        x = self.a_doc(q)
        self.cursor.emit(x)
        if not self.d:
            return
        if not self.ag:
            r = int(self.a.o["tam"] * self.z / 2) + 12
            for c in (v, q):
                self.update(QRect(int(c.x()) - r, int(c.y()) - r, 2 * r, 2 * r))
            if self.a.o["reglas"]:
                self.update(0, 0, self.width(), self.R)
                self.update(0, 0, self.R, self.height())
            return
        k, d, m = self.ag[0], self.d, e.modifiers()
        if k == "pan":
            self.o = self.ag[2] + q - self.ag[1]
            self.update()
        elif k == "gotero":
            self._gota(x)
        elif k == "trazo":
            self._sigue(x)
            r = int(self.a.o["tam"] * self.z / 2) + 12
            for c in (v, q):
                self.update(QRect(int(c.x()) - r, int(c.y()) - r, 2 * r, 2 * r))
        elif k == "forma":
            h = self.a.h
            if h == "efecto":
                self.prev = ("grad", self.ag[1], x, self.der)
            else:
                t = "linea" if h in ("linea", "curva") else self.a.o["fig"] if h == "estrella" else h
                self.prev = ("fig", Z.figura(t, self.ag[1], x, bool(m & Qt.ShiftModifier), bool(m & Qt.ControlModifier)), self.der, t, self.ag[1], x)
            self.update()
        elif k == "dobla":
            self._dobla(x)
        elif k == "sel":
            f = self.a.o["sel"]
            if f == 2:
                self.lazo.lineTo(x)
            else:
                self.lazo = Z.figura(("rect", "elip")[f], self.ag[1], x, bool(m & Qt.ShiftModifier) and not d.sel)
            self.update()
        elif k == "corte":
            a = self.ag[1]
            self.corte = QRectF(QPointF(round(a.x()), round(a.y())), QPointF(round(x.x()), round(x.y()))).normalized().intersected(QRectF(d.rect()))
            self.update()
            self.a.decir(f"{self.corte.width():.0f} × {self.corte.height():.0f} px · Enter recorta, Esc cancela")
        else:
            f = self.flot
            if k == "mueve":
                f.c = self.ag[2] + x - self.ag[1]
                if f.quad:
                    f.quad = [q + x - self.ag[1] for q in self.ag[3]]
            elif k == "quad":
                f.quad[self.ag[1]] = x
                f.c = sum(f.quad, QPointF()) / 4
            elif k == "giro":
                a = math.degrees(math.atan2(x.y() - f.c.y(), x.x() - f.c.x())) + 90
                f.g = round(a / 15) * 15 if m & Qt.ShiftModifier else a
            else:
                i, (_, w0, h0), op = self.ag[1], self.ag[2], self.ag[3]
                t = QTransform().rotate(-f.g)
                v = t.map(x - op)
                sx, sy = ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))[i]
                w = max(1, v.x() * sx) if sx else w0
                h = max(1, v.y() * sy) if sy else h0
                if sx and sy and not m & Qt.ShiftModifier:
                    r = max(w / w0, h / h0)
                    w, h = w0 * r, h0 * r
                f.w, f.h = w, h
                f.c = op + QTransform().rotate(f.g).map(QPointF(sx * w / 2, sy * h / 2))
            self.update()

    def _dobla(self, x):
        _, _, der, a, b = self.prev
        c = QPainterPath(a)
        c.quadTo(x * 2 - (a + b) / 2, b)
        self.prev = ("dobla", c, der, a, b)
        self.update()

    def mouseReleaseEvent(self, e):
        if not self.ag:
            return
        k, ag = self.ag[0], self.ag
        if k == "trazo":
            if len(self.pt) > 1 and (self.a.h != "lapiz" or self.a.o["est"]):
                self._sigue(self.a_doc(e.position()), True)
            self._acaba()
        elif k == "forma" and self.prev:
            if self.a.h == "curva":
                self.prev = ("dobla", self.prev[1], self.prev[2], self.prev[4], self.prev[5])
                self.a.decir("Ahora haz clic y arrastra para doblar la línea")
            else:
                self.a.estampar(self.prev)
                self.prev = None
        elif k == "dobla":
            self.a.estampar(("fig", *self.prev[1:]))
            self.prev = None
        elif k == "sel":
            c, self.lazo = self.lazo, None
            if self.a.o["sel"] == 2:
                c.closeSubpath()
            b = c.boundingRect()
            if b.width() * self.z < 4 and b.height() * self.z < 4:
                if self.d.sel:
                    self._pone_sel(QPainterPath(), Qt.NoModifier)
            else:
                self._pone_sel(c, ag[2])
        elif k == "pan":
            self.setCursor(Qt.ArrowCursor)
        elif k == "corte" and self.corte and (self.corte.width() < 2 or self.corte.height() < 2):
            self.corte = None
        self.ag = None
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self.flot and self.flot.info:
            self.a.texto(self.flot.c, self.flot.info)
        elif self.corte:
            self.a.recortar()
        else:
            self.mousePressEvent(e)

    def leaveEvent(self, e):
        self.m = QPointF(-999, -999)
        self.update()

    def wheelEvent(self, e):
        d = e.angleDelta()
        if e.modifiers() & Qt.ControlModifier:
            self.acercar(1.2 if d.y() > 0 else 1 / 1.2, e.position())
        else:
            self.o += QPointF(d.y() / 2, 0) if e.modifiers() & Qt.ShiftModifier else QPointF(d.x() / 2, d.y() / 2)
            self.update()

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_Space:
            if not e.isAutoRepeat():
                self.esp = True
                self.setCursor(Qt.OpenHandCursor)
        elif k in (Qt.Key_Return, Qt.Key_Enter) and (self.flot or self.corte):
            self.a.fijar() if self.flot else self.a.recortar()
        elif k == Qt.Key_Escape:
            self.a.cancelar()
        elif self.flot and k in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            n = 10 if e.modifiers() & Qt.ShiftModifier else 1
            self.flot.c += QPointF({Qt.Key_Left: -n, Qt.Key_Right: n}.get(k, 0), {Qt.Key_Up: -n, Qt.Key_Down: n}.get(k, 0))
            self.update()
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self.esp = False
            self.setCursor(Qt.ArrowCursor)
        else:
            super().keyReleaseEvent(e)

    def resizeEvent(self, e):
        if self.d and e.oldSize().width() < 50:
            self.centrar()
        elif self.d and e.oldSize().isValid():
            self.o += QPointF(e.size().width() - e.oldSize().width(), e.size().height() - e.oldSize().height()) / 2


class MiniPaint(Pagina):
    def __init__(self):
        super().__init__()
        self.o = {"tam": 24, "dur": 62, "op": 85, "pin": "Redondo", "rap": ["Redondo", "Plano", "Tiza", "Cuentas"], "mios": {}, "est": 0, "ptam": True, "pop": False, "ret": 0, "fz": 60, "grad": 0, "tol": 18, "fig": "estrella", "rell": 0, "sel": 0, "junto": True, "reglas": True, "cuad": True, "sim": "", "calidad": 92, **(settings.get("paint") or {})}
        self.fg, self.bg, self.h, self.docs, self.d = QColor("#c8553d"), QColor("#f6e3bd"), "pincel", [], None
        self.portapapeles, self.tableta = None, any(d.type() == QInputDevice.DeviceType.Stylus for d in QInputDevice.devices())
        self.setAcceptDrops(True)
        self._arma()
        self.poner_doc(Doc(1600, 1120, nombre="Dibujo nuevo"))
        self.herr("pincel")

    # ------------------------------------------------------------ interfaz
    def _arma(self):
        self.li = Lienzo(self)
        self.li.cursor.connect(self._cursor)
        ms = []
        for n, f in self._menus():
            b = Boton(n, None, "ghost")
            b.clicked.connect(lambda _=False, b=b, f=f: bajo(b, menu(self, *f())))
            ms.append(b)
        self.ms = caja(H(*ms, g=0))
        self.b_m = ib("menu", "Menú", lambda: bajo(self.b_m, self._menu_corto()))
        self.b_d, self.b_r = ib("deshacer", "Deshacer (Ctrl+Z)", self.deshacer), ib("rehacer", "Rehacer (Ctrl+Mayús+Z)", self.rehacer)
        self.b_red, self.b_rec = btn("Redimensionar", None, self.redimensionar), btn("Recortar", None, self.recortar)
        cab = cabeza("paint", self.b_d, self.b_r, self.b_red, self.b_rec, pri("Exportar", "baja", self.exportar), izq=(self.ms, self.b_m))
        g = QGridLayout()
        g.setSpacing(5)
        g.setContentsMargins(0, 0, 0, 0)
        self.hb = {}
        for k, (i, n, t) in enumerate(HERR):
            b = ib(i, f"{n} ({t})", lambda i=i: self.herr(i), None, 34, check=True)
            self.hb[i] = b
            g.addWidget(b, k // 2, k % 2)
        izq = caja(V(g, None, m=(0, 0, 0, 0)), ancho=78)
        # derecha
        self.b_fg, self.b_bg = QPushButton(), QPushButton()
        for b, n, der in ((self.b_fg, "Color principal", False), (self.b_bg, "Color secundario (clic derecho)", True)):
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(n)
            b.setAccessibleName(n)
            b.clicked.connect(lambda _=False, der=der: self._elige_color(der))
        self.b_fg.setFixedSize(46, 46)
        self.b_bg.setFixedSize(32, 32)
        self.hex = QLineEdit()
        self.hex.setMaxLength(9)
        self.hex.setMinimumWidth(60)
        self.hex.setAccessibleName("Color en hexadecimal")
        self.hex.returnPressed.connect(lambda: QColor(self.hex.text()).isValid() and self.color(QColor(self.hex.text())))
        self.rueda = Rueda()
        self.rueda.cambio.connect(self.color)
        pg = QGridLayout()
        pg.setSpacing(4)
        self.pg = pg
        self._paleta()
        self.pz = [btn("", None, lambda i=i: self.pincel(self.o["rap"][i]), check=True) for i in range(4)]
        for b in self.pz:
            b.setMinimumWidth(30)
            b.setIconSize(QSize(38, 18))
        self.w_pin = caja(H(*[(b, 1) for b in self.pz], ib("puntos", "Todos los pinceles", self._caja_pinceles, d=28), g=5))
        self.a_t = Ajuste("Tamaño", 1, 300, self.o["tam"], lambda v: self._op("tam", v), "{:.0f} px", ancho=66, avalor=46)
        self.a_d = Ajuste("Dureza", 0, 100, self.o["dur"], lambda v: self._op("dur", v), "{:.0f} %", ancho=66, avalor=46)
        self.a_o = Ajuste("Opacidad", 1, 100, self.o["op"], lambda v: self._op("op", v), "{:.0f} %", ancho=66, avalor=46)
        self.a_e = Ajuste("Pulso", 0, 100, self.o["est"], lambda v: self._op("est", v), "{:.0f} %", ancho=66, avalor=46)
        self.a_e.setToolTip("Estabilizador: quita el temblor de la mano")
        self.a_fz = Ajuste("Fuerza", 1, 100, self.o["fz"], lambda v: self._op("fz", v), "{:.0f} %", ancho=66, avalor=46)
        self.w_rt = QComboBox()
        self.w_rt.addItems(Z.RETOQUES)
        self.w_rt.setCurrentIndex(self.o["ret"])
        self.w_rt.activated.connect(lambda i: self._op("ret", i))
        self.w_gr = QComboBox()
        self.w_gr.addItems(["Recto, a color secundario", "Recto, a transparente", "Redondo, a color secundario", "Redondo, a transparente"])
        self.w_gr.setCurrentIndex(self.o["grad"])
        self.w_gr.activated.connect(lambda i: self._op("grad", i))
        self.w_pr = QCheckBox("Tamaño según la presión")
        self.w_pr.setChecked(self.o["ptam"])
        self.w_pr.toggled.connect(lambda v: self._op("ptam", v))
        self.w_po = QCheckBox("Opacidad según la presión")
        self.w_po.setChecked(self.o["pop"])
        self.w_po.toggled.connect(lambda v: self._op("pop", v))
        self.a_tol = Ajuste("Parecido", 0, 100, self.o["tol"], lambda v: self._op("tol", v), "{:.0f} %", ancho=66, avalor=46)
        self.w_re = Seg(["Contorno", "Relleno", "Ambos"], lambda i: self._op("rell", i), self.o["rell"], llena=True)
        self.w_fi = QComboBox()
        self.w_fi.addItems([n for _, n in FIGURAS])
        self.w_fi.setCurrentIndex([k for k, _ in FIGURAS].index(self.o["fig"]))
        self.w_fi.activated.connect(lambda i: self._op("fig", FIGURAS[i][0]))
        self.w_se = Seg(["Rectángulo", "Elipse", "Lazo"], lambda i: self._op("sel", i), self.o["sel"], llena=True)
        self.w_ju = QCheckBox("Solo la zona que toqué")
        self.w_ju.setChecked(self.o["junto"])
        self.w_ju.toggled.connect(lambda v: self._op("junto", v))
        self.ayuda = dim("", wrap=True)
        self.t_h = h2("Pincel")
        self.lc = V(g=3)
        self.modo = QComboBox()
        self.modo.addItems([m[0] for m in Z.MODOS])
        self.modo.setMinimumWidth(70)
        self.modo.activated.connect(lambda i: self._capa("modo", i))
        self.a_co = Ajuste("", 0, 100, 100, lambda v: self._capa("op", v), "{:.0f} %", ancho=1, avalor=46)
        self.b_cm = ib("puntos", "Más opciones de la capa", lambda: bajo(self.b_cm, menu(self, *self._m_capa())), d=28)
        self.b_ma = ib("mascara", "Máscara: lo que pintes de negro se oculta, de blanco se ve", self._mascara, d=28, check=True)
        self.b_al = ib("contrasenas", "Bloquear la transparencia", lambda: self._bandera("alfa", self.b_al), d=28, check=True)
        self.b_cl = ib("subt" if False else "abajo", "Recortar a la capa de abajo", lambda: self._bandera("clip", self.b_cl), d=28, check=True)
        der = V(H(self.b_fg, self.b_bg, (self.hex, 1), ib("rep", "Intercambiar (X)", self.cambiar_colores, d=28)), self.rueda, pg, 2, self.t_h, self.w_fi, self.w_rt, self.w_gr, self.w_pin, self.w_re, self.w_se, self.a_t, self.a_d, self.a_o, self.a_fz, self.a_e, self.a_tol, self.w_ju, self.w_pr, self.w_po, self.ayuda, 2,
                H(h2("Capas"), None, self.b_ma, self.b_al, self.b_cl, ib("mas", "Capa nueva (Ctrl+Mayús+N)", lambda: self.accion(self.d.nueva_capa), d=28), ib("copiar", "Duplicar capa", lambda: self.accion(self.d.duplicar), d=28), self.b_cm, g=2), (scroll(V(self.lc, None)), 1), H((self.modo, 2), (self.a_co, 3)), g=8, m=(12, 0, 0, 8))
        self.der = caja(der, ancho=262)
        self.tl = H(g=10, m=(2, 2, 2, 4))
        tira = scroll(self.tl, True)
        tira.setFixedHeight(64)
        tira.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.b_z = Boton("100 %", None, "ghost", lambda: bajo(self.b_z, menu(self, ("Ver todo", None, self.li.centrar, None, "Ctrl+0"), *[(f"{z} %", None, lambda z=z: self.li.acercar(z / 100 / self.li.z)) for z in (25, 50, 100, 200, 400, 800, 1600)])))
        cen = V((self.li, 1), H((tira, 1), dim("Ctrl + rueda para acercar"), ib("menos", "Alejar", lambda: self.li.acercar(1 / 1.25), d=28, z=14), self.b_z, ib("mas", "Acercar", lambda: self.li.acercar(1.25), d=28, z=14), g=6), g=6)
        self.setLayout(V(cab, (H(izq, (cen, 1), self.der, g=8), 1), g=8, m=(20, 8, 20, 4)))

    def _menus(self):
        L = lambda f: (lambda: self.accion(f))
        return [
            ("Archivo", lambda: [("Nuevo…", "mas", self.nuevo, None, "Ctrl+N"), ("Abrir…", "archivos", self.abrir, None, "Ctrl+O"), ("Abrir como capa…", "capas", self.abrir_capa), ("Nuevo desde el portapapeles", "copiar", self.pegar_nuevo), None, ("Guardar con capas", "guardar", self.guardar, None, "Ctrl+S"), ("Guardar con capas como…", None, lambda: self.guardar(True)), ("Exportar imagen…", "baja", self.exportar, None, "Ctrl+E"), ("Firmar en Watermark", "watermark", self._a_watermark), None, ("Cerrar", "x", lambda: self.cerrar_doc(self.docs.index(self.d)), None, "Ctrl+W")]),
            ("Editar", lambda: [("Deshacer", "deshacer", self.deshacer, None, "Ctrl+Z"), ("Rehacer", "rehacer", self.rehacer, None, "Ctrl+Mayús+Z"), None, ("Cortar", None, lambda: self.copiar(True), None, "Ctrl+X"), ("Copiar", "copiar", self.copiar, None, "Ctrl+C"), ("Copiar todo lo visible", None, lambda: self.copiar(False, True), None, "Ctrl+Mayús+C"), ("Pegar", None, self.pegar, None, "Ctrl+V"), ("Borrar lo seleccionado", "basura", self.borrar, None, "Supr"), None,
                                ("Seleccionar todo", "selec", lambda: self.seleccion("todo"), None, "Ctrl+A"), ("Quitar la selección", None, lambda: self.seleccion(None), None, "Ctrl+D"), ("Invertir la selección", None, lambda: self.seleccion("inv"), None, "Ctrl+I"), ("Rellenar con el color", "cubo", self.rellena)]),
            ("Imagen", lambda: [("Redimensionar…", None, self.redimensionar), ("Tamaño del lienzo…", None, self.tam_lienzo), ("Recortar a la selección", "recorte", self.recortar), None, ("Girar a la derecha", "recargar", L(lambda: self.d.girar(90))), ("Girar a la izquierda", None, L(lambda: self.d.girar(-90))), ("Girar 180°", None, L(lambda: self.d.girar(180))), ("Espejo horizontal", None, L(lambda: self.d.espejo(True))), ("Espejo vertical", None, L(lambda: self.d.espejo(False))), None, ("Unir todas las capas", "capas", L(self.d.acoplar))]),
            ("Capa", self._m_capa),
            ("Filtros", lambda: [None if not v else (k + ("…" if v[1] else ""), None, lambda k=k: self.filtro(k)) for k, v in Z.FILTROS.items()]),
            ("Ver", lambda: [("Ver todo", None, self.li.centrar, None, "Ctrl+0"), ("Tamaño real", None, lambda: self.li.acercar(1 / self.li.z), None, "Ctrl+1"), None, ("Reglas", None, lambda: self._op("reglas", not self.o["reglas"]) or self.li.update(), self.o["reglas"]), ("Cuadrícula de píxeles", None, lambda: self._op("cuad", not self.o["cuad"]) or self.li.update(), self.o["cuad"]), None, ("Importar paleta (.gpl)…", "gota", self.importar_paleta), ("Paleta de siempre", None, (lambda: (self._op("pal", None), self._paleta())) if self.o.get("pal") else None), None, ("Simetría izquierda y derecha", None, lambda: self._sim("h"), "h" in self.o["sim"]), ("Simetría arriba y abajo", None, lambda: self._sim("v"), "v" in self.o["sim"])])]

    def _menu_corto(self):
        m = menu(self)
        for n, f in self._menus():
            s = menu(self, *f())
            s.setTitle(n)
            m.addMenu(s)
            s.setParent(m, s.windowFlags())
        return m

    def _m_capa(self):
        L = lambda f: (lambda: self.accion(f))
        d = self.d
        return [("Capa nueva", "mas", L(d.nueva_capa), None, "Ctrl+Mayús+N"), ("Duplicar", "copiar", L(d.duplicar), None, "Ctrl+J"), ("Cambiar nombre…", "lapiz", self._nombre), None, ("Subir", "arriba", (lambda: self.accion(lambda: d.mover(1))) if d.i < len(d.capas) - 1 else None), ("Bajar", "abajo", (lambda: self.accion(lambda: d.mover(-1))) if d.i else None), ("Unir con la de abajo", "capas", L(d.combinar) if d.i else None), None,
                ("Mover y transformar", "mascara", lambda: self.levantar(None), None, "V"), None, *([("Aplicar la máscara", "ok", L(d.mascara_aplicar)), ("Quitar la máscara", "x", L(lambda: d.mascara_aplicar(False)))]  if d.c.masc else [("Máscara nueva", "mascara", self._mascara), ("Máscara desde la selección", "selec", self._mascara if d.sel else None)]), None, ("Borrar capa", "basura", L(d.quitar) if len(d.capas) > 1 else None)]

    def _op(self, k, v):
        self.o[k] = v
        settings.set("paint", self.o)

    def _sim(self, k):
        self._op("sim", self.o["sim"].replace(k, "") if k in self.o["sim"] else self.o["sim"] + k)
        self.li.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.rueda.setVisible(self.height() > 700)
        w = self.width()
        self.ms.setVisible(w > 1060)
        self.b_m.setVisible(w <= 1060)
        for b in (self.b_red, self.b_rec):
            b.setVisible(w > 820)

    def herr(self, h):
        if self.li.flot:
            self.fijar()
        self.li.prev = self.li.corte = None
        self.h = h
        for k, b in self.hb.items():
            b.setChecked(k == h)
            b.setProperty("kind", "pri" if k == h else "ghost")
            b.style().unpolish(b)
            b.style().polish(b)
            b._col = "onw" if k == h else "ink"
            b._pintar_icono()
        n = next(x[1] for x in HERR if x[0] == h).split(":")[0]
        self.t_h.setText(n)
        tz, fm = h in TRAZO, h in FORMAS
        for w, v in ((self.w_pin, h == "pincel"), (self.a_t, tz or fm), (self.a_d, h in ("pincel", "borrador", "sello", "gota")), (self.w_rt, h == "gota"), (self.a_fz, h == "gota"), (self.w_gr, h == "efecto"), (self.a_e, h in ("lapiz", "pincel", "borrador")), (self.w_pr, self.tableta and h in ("pincel", "borrador")), (self.w_po, self.tableta and h in ("pincel", "borrador")), (self.a_o, h not in ("lapiz", "gota") and tz or fm or h in ("cubo", "efecto")), (self.a_tol, h in ("cubo", "varita")), (self.w_ju, h == "varita"), (self.w_re, h in ("rect", "elip", "estrella")), (self.w_fi, h == "estrella"), (self.w_se, h == "selec")):
            w.setVisible(v)
        a = {"curva": "Traza la línea, suelta, y arrastra para doblarla.", "sello": "Ctrl + clic marca de dónde copiar.", "selec": "Mayús suma, Alt resta. Arrastra por dentro para mover lo elegido.", "varita": "Mayús suma, Alt resta.", "recorte": "Marca la zona y pulsa Enter.", "efecto": "Arrastra para ir del color principal al secundario.", "texto": "Haz clic donde va el texto.",
             "gotero": "Clic toma el principal, clic derecho el secundario. Con otras herramientas: Alt + clic.", "mascara": "Esquinas: tamaño. Punto de arriba: girar. Ctrl + esquina: perspectiva. Enter fija.", "gota": "Trabaja sobre lo ya pintado en esta capa.", "lupa": "Clic acerca, clic derecho aleja."}.get(h, "Mayús hace figuras regulares; Ctrl las centra." if h in ("rect", "elip", "estrella") else "")
        self.ayuda.setText(a)
        self.ayuda.setVisible(bool(a))
        self.li.setCursor(Qt.BlankCursor if False else Qt.IBeamCursor if h == "texto" else Qt.CrossCursor if h not in TRAZO else QCursor(Qt.CrossCursor))
        self._pinceles()
        self.li.update()

    def punta(self, n=None):
        n = n or self.o["pin"]
        return self.o["mios"].get(n, n)

    def _icono_pincel(self, n, w=76):
        pm = QPixmap(w, 36)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        m = Z.PINCELES.get(n, dict(esp=.3))
        try:
            s = Z.sello(self.punta(n), {"Redondo": 9, "Cuentas": 11, "Tinta": 9, "Hojas": 17, "Estrellas": 15, "Hierba": 20, "Salpicado": 22}.get(n, 15), 90 if n != "Suave" else 20, theme.color("ink"))
        except Exception:
            return pm
        c = QPainterPath(QPointF(8, 24))
        c.cubicTo(w * .34, -4, w * .6, 42, w - 8, 10)
        L, q, g = c.length(), 0, random.Random(4)
        while q <= L:
            f = c.percentAtLength(q)
            x = c.pointAtPercent(f) + QPointF(0, (g.random() - .5) * 12 * m.get("disp", 0))
            p.save()
            p.setOpacity(min(1, m.get("flujo", 1) * 2))
            p.translate(x)
            p.rotate(-c.angleAtPercent(f) if m.get("giro") == "dir" else g.random() * 360 if m.get("giro") else 0)
            k = 1 - g.random() * m.get("var", 0)
            p.scale(k, k)
            p.drawImage(QPointF(-s.width() / 2, -s.height() / 2), s)
            p.restore()
            q += max(1.5, m["esp"] * 11)
        p.end()
        pm.setDevicePixelRatio(2)
        return pm

    def _pinceles(self):
        for b, n in zip(self.pz, self.o["rap"]):
            b.setChecked(n == self.o["pin"])
            b.setToolTip(n)
            b.setAccessibleName("Pincel " + n)
            b.setIcon(self._icono_pincel(n))

    def pincel(self, n):
        if n not in self.o["rap"]:
            self.o["rap"] = self.o["rap"][:3] + [n]
        self._op("pin", n)
        self.herr("pincel")

    def _caja_pinceles(self):
        d = QDialog(self, Qt.Popup)
        g = Rejilla(104, 6, 3)
        bs = []
        for n in [*Z.PINCELES, *self.o["mios"]]:
            b = QPushButton()
            b.setIcon(self._icono_pincel(n, 150))
            b.setIconSize(QSize(75, 18))
            b.setCheckable(True)
            b.setChecked(n == self.o["pin"])
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=n: (d.accept(), self.pincel(n)))
            if n in self.o["mios"]:
                b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda _, n=n: menu(self, ("Quitar pincel", "basura", lambda: (d.accept(), self._quita_pincel(n)))).exec(QCursor.pos()))
            bs.append(caja(V(b, dim(n, corta=True), g=1)))
        g.poner(bs)
        s = scroll(V(g, None))
        d.setLayout(V(s, btn("Importar pincel de GIMP o imagen…", "mas", lambda: (d.accept(), self._importa_pincel())), g=8, m=(12, 12, 12, 12)))
        d.resize(370, 430)
        d.move(self.w_pin.mapToGlobal(QPoint(self.w_pin.width() - 370, 36)))
        d.exec()

    def _importa_pincel(self):
        for f in abrir_archivos(self, "Importar pincel", self.o.get("dir") or Path.home(), "Pinceles (*.gbr *.png *.jpg)"):
            self.importar_pincel(f)

    def importar_pincel(self, f):
        try:
            n, r = Z.importar_gbr(f, str(data_file("pinceles")))
        except Exception as e:
            return self.decir(f"No se pudo importar {os.path.basename(f)}: {e}")
        self.o["mios"][n] = r
        self.pincel(n)
        self.decir(f"Pincel «{n}» listo")

    def _quita_pincel(self, n):
        self.o["mios"].pop(n, None)
        self.o["rap"] = [x if x != n else "Suave" for x in self.o["rap"]]
        self.pincel("Redondo")

    def importar_paleta(self, f=None):
        f = f or abrir_archivos(self, "Importar paleta", self.o.get("dir") or Path.home(), "Paletas de GIMP y Krita (*.gpl)", False)
        if not f:
            return
        cs = []
        for l in open(f, encoding="utf-8", errors="replace"):
            x = l.split()
            if len(x) >= 3 and all(k.isdigit() and int(k) < 256 for k in x[:3]):
                cs.append(QColor(*map(int, x[:3])).name())
        if cs:
            self._op("pal", cs[:64])
            self._paleta()
            self.decir(f"Paleta con {len(cs[:64])} colores")

    def _paleta(self):
        vaciar(self.pg)
        for k, c in enumerate(self.o.get("pal") or PALETA):
            b = QPushButton()
            b.setFixedHeight(22)
            b.setMinimumWidth(10)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(c)
            b.setAccessibleName("Color " + c)
            b.setStyleSheet(f"QPushButton {{ background: {c}; border: 1px solid rgba(255,255,255,.14); border-radius: 5px; min-height: 0; padding: 0; }}")
            b.clicked.connect(lambda _=False, c=c: self.color(QColor(c)))
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda _, c=c: self.color(QColor(c), True))
            self.pg.addWidget(b, k // 8, k % 8)

    # ------------------------------------------------------------ color
    def color(self, c, der=False):
        if der:
            self.bg = QColor(c)
        else:
            self.fg = QColor(c)
        self._colores()

    def cambiar_colores(self):
        self.fg, self.bg = self.bg, self.fg
        self._colores()

    def _colores(self):
        t = theme.current()
        for b, c, r in ((self.b_fg, self.fg, 9), (self.b_bg, self.bg, 7)):
            b.setStyleSheet(f"QPushButton {{ background: {c.name()}; border: 2px solid {t['ink'] if b is self.b_fg else t['line']}; border-radius: {r}px; min-height: 0; min-width: 0; padding: 0; }}")
        self.hex.setText(self.fg.name())
        if not self.rueda.ag:
            self.rueda.poner(self.fg)

    def _elige_color(self, der):
        c = QColorDialog.getColor(self.bg if der else self.fg, self, "Color", QColorDialog.DontUseNativeDialog)
        if c.isValid():
            self.color(c, der)

    # ------------------------------------------------------------ documentos
    def poner_doc(self, d, nuevo=True):
        if self.li.flot:
            self.fijar()
        if nuevo:
            # el lienzo vacío del arranque se cambia por lo primero que abras
            if len(self.docs) == 1 and not self.docs[0].sucio and not self.docs[0].ruta and d is not self.docs[0]:
                self.docs = []
            self.docs.append(d)
        self.d = self.li.d = d
        self.li.corte = self.li.prev = self.li.orig = None
        self.li.t.start() if d.sel else self.li.t.stop()
        self.li.centrar()
        self._colores()
        self.cambio()

    def cambio(self, todo=True):
        """Después de cada operación: botones, capas, miniaturas y estado."""
        d = self.d
        self.b_d.setEnabled(bool(d.atras))
        self.b_r.setEnabled(bool(d.adel))
        self._p_capas()
        self._p_docs()
        self._cursor(None)

    def accion(self, f):
        if self.li.flot:
            self.fijar()
        w, h = self.d.w, self.d.h
        f()
        if (w, h) != (self.d.w, self.d.h):
            self.li.centrar()
        self.li.t.start() if self.d.sel else self.li.t.stop()
        self.li.update()
        self.cambio()

    def _cursor(self, x):
        d = self.d
        if d:
            n = len(d.capas)
            self.decir(f"{d.nombre}{' *' if d.sucio else ''} · {d.w} × {d.h} px · {n} capa{'s' if n != 1 else ''}" + (f" · selección {d.caja_sel().width()} × {d.caja_sel().height()}" if d.sel else "") + (f" · cursor {math.floor(x.x())}, {math.floor(x.y())}" if x is not None and d.rect().contains(x.toPoint()) else ""))

    def zoom_txt(self):
        self.b_z.setText(f"{self.li.z * 100:.0f} %")

    def _p_docs(self):
        if len(getattr(self, "_mp", [])) != len(self.docs) or any(p.d is not d for p, d in zip(self._mp, self.docs)):
            vaciar(self.tl)
            self._mp = []
            for i, d in enumerate(self.docs):
                p = Portada(d.nombre, radio=6)
                p.d = d
                p.setFixedSize(82, 54)
                p.setCursor(Qt.PointingHandCursor)
                p.clic.connect(lambda d=d: self.poner_doc(d, False) if d is not self.d else None)
                p.setContextMenuPolicy(Qt.CustomContextMenu)
                p.customContextMenuRequested.connect(lambda q, p=p: menu(self, ("Cerrar", "x", lambda: self.cerrar_doc(self.docs.index(p.d)))).exec(p.mapToGlobal(q)))
                self._mp.append(p)
                self.tl.addWidget(p)
            self.tl.addWidget(ib("mas", "Abrir o crear otra", lambda: menu(self, ("Nuevo…", "mas", self.nuevo), ("Abrir…", "archivos", self.abrir)).exec(QCursor.pos()), "sec", 38))
            self.tl.addStretch(1)
        for p in self._mp:
            p.sel = p.d is self.d
            p.setToolTip(p.d.ruta or p.d.nombre)
            if p.sel or p.pm is None:
                p.pm = QPixmap.fromImage(p.d.comp.scaled(164, 108, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation if p.d.w * p.d.h < 9e6 else Qt.FastTransformation))
            p.update()

    def _p_capas(self):
        vaciar(self.lc)
        d = self.d
        for i in range(len(d.capas) - 1, -1, -1):
            c = d.capas[i]
            o = ib("ojo", "Ocultar" if c.ver else "Mostrar", lambda c=c: self._ver(c), "ghost", 26, 15, color=None if c.ver else "hair")
            q = QPixmap(68, 48)
            q.fill(QColor("#d8d8d8"))
            p = QPainter(q)
            s = c.im.scaled(68, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation if d.w * d.h < 6e6 else Qt.FastTransformation)
            p.drawImage((68 - s.width()) // 2, (48 - s.height()) // 2, s)
            p.end()
            q.setDevicePixelRatio(2)
            m = lab("")
            m.setPixmap(q)
            ms = [m]
            if c.masc:
                q = QPixmap.fromImage(c.masc.scaled(68, 48, Qt.KeepAspectRatio, Qt.FastTransformation))
                if c.en_masc and i == d.i:
                    p = QPainter(q)
                    p.setPen(QPen(theme.color("ac"), 4))
                    p.drawRect(q.rect())
                    p.end()
                q.setDevicePixelRatio(2)
                m = lab("")
                m.setPixmap(q)
                ms.append(m)
            f = Fila(o, *([Icono("abajo", 12)] if c.clip else []), *ms, (V(lab(c.nombre, "b" if i == d.i else None, corta=True), dim(f"{Z.MODOS[c.modo][0]} · {c.op:.0f} %" + (" · fija" if c.alfa else ""), corta=True), g=0), 1), m=(4, 5, 6, 5), g=8, sel=i == d.i)
            f.setCursor(Qt.PointingHandCursor)
            f.clic.connect(lambda i=i: self._activa(i))
            f.doble.connect(self._nombre)
            f.menu.connect(lambda q, i=i: (self._activa(i), menu(self, *self._m_capa()).exec(q)))
            self.lc.addWidget(f)
        for b, v in ((self.b_ma, d.c.masc is not None and d.c.en_masc), (self.b_al, d.c.alfa), (self.b_cl, d.c.clip)):
            b.setChecked(v)
        self.b_cl.setEnabled(d.i > 0)
        self.modo.setCurrentIndex(d.c.modo)
        self.a_co.poner(d.c.op)

    def _activa(self, i):
        if i != self.d.i:
            if self.li.flot:
                self.fijar()
            self.d.i = i
            self._p_capas()

    def _bandera(self, k, b):
        self.d.antes()
        setattr(self.d.c, k, b.isChecked())
        self.d.recomponer()
        self.li.update()
        self.cambio()

    def _mascara(self):
        """Crea la máscara o cambia entre pintar en ella y en la capa."""
        c = self.d.c
        if self.li.flot:
            self.fijar()
        if not c.masc:
            self.d.mascara_nueva()
            self.seleccion(None)
            self.fg, self.bg = QColor("black"), QColor("white")
            self._colores()
        else:
            c.en_masc = not c.en_masc
        self.li.update()
        self.cambio()
        self.decir("Pintas en la máscara: negro oculta, blanco muestra" if c.en_masc else "Pintas en la capa")

    def _ver(self, c):
        self.d.antes()
        c.ver = not c.ver
        self.d.recomponer()
        self.li.update()
        self.cambio()

    def _capa(self, k, v):
        d = self.d
        if k == "modo" or not getattr(self, "_t_op", None) or not self._t_op.isActive():
            d.antes()  # un solo paso de deshacer por cada arrastre del deslizador
        if k == "op":
            self._t_op = getattr(self, "_t_op", None) or QTimer(self, singleShot=True)
            self._t_op.start(600)
        setattr(d.c, k, v)
        d.recomponer()
        self.li.update()
        QTimer.singleShot(0 if k == "modo" else 350, self._p_capas)

    def _nombre(self):
        n, ok = QInputDialog.getText(self, "Nombre de la capa", "Nombre:", text=self.d.c.nombre)
        if ok and n.strip():
            self.d.antes()
            self.d.c.nombre = n.strip()
            self.cambio()

    def deshacer(self):
        if self.li.flot or self.li.prev or self.li.corte:
            return self.cancelar()
        self.accion(self.d.deshacer)

    def rehacer(self):
        self.accion(self.d.rehacer)

    # ------------------------------------------------------------ figuras
    def pinta_figura(self, p, x):
        o, d = self.o, self.d
        if d.sel:
            p.setClipPath(d.sel, Qt.IntersectClip)
        p.setOpacity(o["op"] / 100)
        if x[0] == "grad":
            l = x[2] - x[1]
            g = QLinearGradient(x[1], x[2]) if o["grad"] < 2 else QRadialGradient(x[1], max(1, math.hypot(l.x(), l.y())))
            a, b = (self.bg, self.fg) if x[3] else (self.fg, self.bg)
            if o["grad"] % 2:
                b = QColor(a)
                b.setAlpha(0)
            g.setColorAt(0, a)
            g.setColorAt(1, b)
            p.fillRect(d.rect(), g)
            return
        c, der = x[1], x[2]
        a, b = (self.bg, self.fg) if der else (self.fg, self.bg)
        cerrada = x[0] != "dobla" and len(x) > 3 and x[3] not in ("linea",) and not isinstance(x[3], QPointF)
        if cerrada and o["rell"]:
            p.fillPath(c, a if o["rell"] == 1 else b)
        if not cerrada or o["rell"] != 1:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(a, max(1, o["tam"]), Qt.SolidLine, Qt.RoundCap, Qt.MiterJoin if len(x) > 3 and x[3] in ("rect", "flecha", "triangulo") else Qt.RoundJoin))
            p.drawPath(c)

    def estampar(self, x):
        self.d.antes()
        p = self.d.pintor()
        self.pinta_figura(p, x)
        p.end()
        self.d.recomponer()
        self.li.update()
        self.cambio()

    # ------------------------------------------------------------ flotantes
    def levantar(self, x):
        """Saca lo seleccionado (o la capa entera) para moverlo."""
        d = self.d
        if self.li.flot:
            return
        d.c.en_masc = False
        if not d.sel:  # la capa entera: solo lo que tiene algo pintado
            a = Z.pixeles(QImage(d.c.im))[..., 3]
            ys, xs = a.any(1).nonzero()[0], a.any(0).nonzero()[0]
            if not len(ys):
                return self.decir("Esta capa está vacía")
            r = QRect(QPoint(int(xs[0]), int(ys[0])), QPoint(int(xs[-1]), int(ys[-1])))
            q, e = d.c.im.copy(r), r.topLeft()
        else:
            q, e = d.trozo()
        d.antes()
        d.borrar_sel()
        self.li.flot = Flot(q, QPointF(e) + QPointF(q.width(), q.height()) / 2)
        self.hb["mascara"].isChecked() or self._solo_marca("mascara")
        if x is not None:
            self.li.ag = ("mueve", x, QPointF(self.li.flot.c), [])
        self.li.update()

    def _solo_marca(self, h):
        self.h_ant = self.h

    def fijar(self):
        f, self.li.flot = self.li.flot, None
        if not f:
            return
        d = self.d
        if f.info or getattr(f, "nuevo", False):
            d.nueva_capa(f.info["t"].split("\n")[0][:24] if f.info else "Pegado")
        p = QPainter(d.c.im)
        entero = not f.quad and not f.g % 90 and f.w == f.im.width() and f.h == f.im.height()
        if entero:  # sin cambio de tamaño los píxeles quedan idénticos
            f.c = QPointF(round(f.c.x() - f.w / 2) + f.w / 2, round(f.c.y() - f.h / 2) + f.h / 2)
        p.setRenderHint(QPainter.SmoothPixmapTransform, not entero)
        p.setRenderHint(QPainter.Antialiasing, not entero)
        p.setTransform(f.t())
        p.drawImage(0, 0, f.im)
        p.end()
        d.sel = None
        self.li.t.stop()
        d.recomponer()
        self.li.update()
        self.cambio()

    def cancelar(self):
        li = self.li
        if li.flot:
            n = li.flot.info or getattr(li.flot, "nuevo", False)
            li.flot = None
            if not n:
                self.d.deshacer()
                self.d.adel = []
        elif li.prev or li.corte:
            li.prev = li.corte = None
        elif self.d.sel:
            return self.seleccion(None)
        li.update()
        self.cambio()

    def texto(self, x, info=None):
        i = info or {"t": "", "fam": self.o.get("fam", "Inter"), "tam": self.o.get("ttam", 64), "b": False, "i": False, "al": 0}
        d = QDialog(self)
        d.setWindowTitle("Texto")
        e = QPlainTextEdit(i["t"])
        e.setMinimumSize(420, 120)
        fa = QFontComboBox()
        fa.setCurrentFont(QFont(i["fam"]))
        ta = QSpinBox()
        ta.setRange(6, 1200)
        ta.setValue(i["tam"])
        ta.setSuffix(" px")
        ne, cu = QCheckBox("Negrita"), QCheckBox("Cursiva")
        ne.setChecked(i["b"])
        cu.setChecked(i["i"])
        al = Seg(["Izquierda", "Centro", "Derecha"], cur=i["al"])
        d.setLayout(V(e, H((fa, 1), ta), H(ne, cu, None, al), H(None, btn("Cancelar", None, d.reject), pri("Poner", "ok", d.accept)), g=12, m=(20, 18, 20, 18)))
        e.setFocus()
        if not d.exec() or not e.toPlainText().strip():
            return
        self._op("fam", fa.currentFont().family())
        self._op("ttam", ta.value())
        self.poner_texto(x, {"t": e.toPlainText(), "fam": fa.currentFont().family(), "tam": ta.value(), "b": ne.isChecked(), "i": cu.isChecked(), "al": al.i}, self.li.flot)

    def poner_texto(self, x, i, viejo=None):
        f = QFont(i["fam"])
        f.setPixelSize(i["tam"])
        f.setBold(i["b"])
        f.setItalic(i["i"])
        m, ls = QFontMetricsF(f), i["t"].split("\n")
        an, g = max(m.horizontalAdvance(l) for l in ls), i["tam"] * .15
        q = vacia(math.ceil(an + 2 * g), math.ceil(m.lineSpacing() * len(ls) + g))
        c = QPainterPath()
        for k, l in enumerate(ls):
            c.addText(QPointF(g + (an - m.horizontalAdvance(l)) * i["al"] / 2, m.ascent() + k * m.lineSpacing()), f, l)
        p = QPainter(q)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillPath(c, self.fg)
        p.end()
        n = Flot(q, viejo.c if viejo else QPointF(x) + QPointF(q.width(), q.height()) / 2, i)
        if viejo:
            n.g = viejo.g
        self.li.flot = n
        self.li.setFocus()
        self.li.update()
        self.decir("Acomoda el texto y pulsa Enter. Doble clic para corregirlo.")

    # ------------------------------------------------------------ portapapeles y selección
    def copiar(self, cortar=False, todo=False):
        q, e = self.d.trozo(todo)
        self.portapapeles = (q, e)
        QApplication.clipboard().setImage(q)
        if cortar:
            self.borrar()
        self.decir(f"Copiado: {q.width()} × {q.height()} px")

    def pegar(self):
        q = QApplication.clipboard().image()
        if q.isNull():
            return self.decir("El portapapeles no tiene una imagen")
        self.soltar_imagen(q)

    def soltar_imagen(self, q):
        if self.li.flot:
            self.fijar()
        p = self.portapapeles
        igual = p and p[0].size() == q.size()
        q = q.convertToFormat(FMT)
        q.setDevicePixelRatio(1)
        c = QPointF(p[1]) + QPointF(q.width(), q.height()) / 2 if igual else QPointF(self.d.w, self.d.h) / 2
        f = Flot(q, c)
        f.nuevo = True
        k = min(1, self.d.w / q.width(), self.d.h / q.height())
        f.w, f.h = q.width() * k, q.height() * k
        self.li.flot = f
        self.li.setFocus()
        self.li.update()
        self.decir("Acomódalo y pulsa Enter para fijarlo en una capa nueva")

    def pegar_nuevo(self):
        q = QApplication.clipboard().image()
        if q.isNull():
            return self.decir("El portapapeles no tiene una imagen")
        q.setDevicePixelRatio(1)
        self.poner_doc(Doc(q.width(), q.height(), nombre="Pegado", im=q))

    def borrar(self):
        if self.li.flot:
            self.li.flot = None
            return self.li.update()
        self.d.antes()
        self.d.borrar_sel()
        self.li.update()
        self.cambio()

    def seleccion(self, k):
        d = self.d
        t = QPainterPath()
        t.addRect(QRectF(d.rect()))
        d.antes()
        d.sel = None if k is None or k == "inv" and not d.sel else t if k == "todo" else t.subtracted(d.sel)
        self.li.t.start() if d.sel else self.li.t.stop()
        self.li.update()
        self.cambio()

    def rellena(self):
        self.d.antes()
        p = self.d.pintor()
        p.setOpacity(self.o["op"] / 100)
        p.fillPath(self.d.sel, self.fg) if self.d.sel else p.fillRect(self.d.rect(), self.fg)
        p.end()
        self.d.recomponer()
        self.li.update()
        self.cambio()

    # ------------------------------------------------------------ medidas
    def recortar(self):
        c = self.li.corte
        r = c.toRect() if c else self.d.caja_sel() if self.d.sel else None
        if not r or r.isEmpty():
            self.herr("recorte")
            return self.decir("Marca la zona que quieres conservar y pulsa Enter")
        self.li.corte = None
        self.accion(lambda: self.d.lienzo(r.x(), r.y(), r.width(), r.height()))

    def _pide_medida(self, tit, extra=None):
        d, k = QDialog(self), self.d.w / self.d.h
        d.setWindowTitle(tit)
        w, h, pr = QSpinBox(), QSpinBox(), QCheckBox("Mantener la proporción")
        for s, v in ((w, self.d.w), (h, self.d.h)):
            s.setRange(1, 20000)
            s.setValue(v)
            s.setSuffix(" px")
        pr.setChecked(extra is None)

        def liga(a, b, f):
            def g(v):
                if pr.isChecked():
                    b.blockSignals(True)
                    b.setValue(max(1, round(f(v))))
                    b.blockSignals(False)
            a.valueChanged.connect(g)
        liga(w, h, lambda v: v / k)
        liga(h, w, lambda v: v * k)
        pc = H(*[(btn(f"{p} %", None, lambda p=p: (w.setValue(round(self.d.w * p / 100)), h.setValue(round(self.d.h * p / 100)))), 1) for p in (25, 50, 200)], g=6) if extra is None else H()
        d.setLayout(V(H(lab("Ancho"), None, w), H(lab("Alto"), None, h), pr, pc, *(extra or []), H(None, btn("Cancelar", None, d.reject), pri("Aplicar", "ok", d.accept)), g=12, m=(22, 18, 22, 18)))
        return (w.value(), h.value()) if d.exec() else None

    def redimensionar(self):
        m = self._pide_medida("Redimensionar")
        if m:
            self.accion(lambda: self.d.escalar(*m))

    def tam_lienzo(self):
        anc = QComboBox()
        anc.addItems(["Dejar al centro", "Dejar arriba a la izquierda"])
        m = self._pide_medida("Tamaño del lienzo", [anc])
        if m:
            c = anc.currentIndex() == 0
            self.accion(lambda: self.d.lienzo(-(m[0] - self.d.w) // 2 if c else 0, -(m[1] - self.d.h) // 2 if c else 0, *m, self.bg))

    def nuevo(self):
        d = QDialog(self)
        d.setWindowTitle("Dibujo nuevo")
        ms = [("Pantalla 1920 × 1080", 1920, 1080), ("Cuadrado 1080 × 1080", 1080, 1080), ("Historia 1080 × 1920", 1080, 1920), ("Carta a 300 ppp", 2550, 3300), ("A4 a 300 ppp", 2480, 3508), ("Pixel art 64 × 64", 64, 64), ("A mi medida", 1600, 1120)]
        t, w, h = QComboBox(), QSpinBox(), QSpinBox()
        t.addItems([m[0] for m in ms])
        for s in (w, h):
            s.setRange(1, 16000)
            s.setSuffix(" px")
        f = lambda i: (w.setValue(ms[i][1]), h.setValue(ms[i][2]))
        t.currentIndexChanged.connect(f)
        t.setCurrentIndex(6)
        fo = Seg(["Blanco", "Transparente", "Color secundario"], llena=True)
        d.setLayout(V(t, H((w, 1), lab("×"), (h, 1)), h2("Fondo"), fo, H(None, btn("Cancelar", None, d.reject), pri("Crear", "ok", d.accept)), g=12, m=(22, 18, 22, 18)))
        if d.exec():
            self.poner_doc(Doc(w.value(), h.value(), ("#ffffff", None, self.bg)[fo.i], "Dibujo nuevo"))

    # ------------------------------------------------------------ archivos
    def abrir(self):
        for f in abrir_archivos(self, "Abrir imagen", self.o.get("dir") or Path.home(), "Imágenes y proyectos (*.ora *.xcf *.kra *.krz *.psd *.jpg *.jpeg *.png *.webp *.tif *.tiff *.bmp *.gif);;GIMP (*.xcf);;Krita (*.kra *.krz);;Photoshop (*.psd)"):
            self.abrir_ruta(f)

    def abrir_ruta(self, r):
        r = os.path.abspath(r)
        for d in self.docs:
            if d.ruta == r:
                return self.poner_doc(d, False)
        self._op("dir", os.path.dirname(r))

        def ok(d):
            self.poner_doc(d)
            bus.reciente("paint", d.nombre, "abrir_ruta", r)
            if d.falta:
                self.decir(f"Abierto. Esto no se puede editar por separado: {', '.join(d.falta[:4])}. Arriba va la imagen final para que se vea igual.")
        tarea(lambda: Doc.abrir(r), ok, lambda e: self.decir(f"No se pudo abrir {os.path.basename(r)}: {e}"), self)

    def abrir_capa(self):
        f = abrir_archivos(self, "Abrir como capa", self.o.get("dir") or Path.home(), foto.FILTRO, False)
        if f:
            self.soltar_imagen(foto.abrir(f)[0])

    def guardar(self, como=False):
        if self.li.flot:
            self.fijar()
        r = self.d.ruta if self.d.ruta and self.d.ruta.lower().endswith(".ora") and not como else guardar_como(self, "Guardar con capas", str(Path(self.o.get("dir") or Path.home()) / (os.path.splitext(self.d.nombre)[0] + ".ora")), "OpenRaster (*.ora)")
        if r:
            r = r if r.lower().endswith(".ora") else r + ".ora"
            self.d.guardar_ora(r)
            self._op("dir", os.path.dirname(r))
            bus.reciente("paint", self.d.nombre, "abrir_ruta", r)
            self.cambio()
            self.decir(f"Guardado con sus capas en {r}")

    def exportar(self):
        if self.li.flot:
            self.fijar()
        b = Path(self.o.get("dir") or Path.home()) / (os.path.splitext(self.d.nombre)[0] + ".png")
        r = guardar_como(self, "Exportar imagen", str(b), "PNG (*.png);;JPG (*.jpg);;WebP (*.webp);;TIFF (*.tif);;BMP (*.bmp);;GIF (*.gif)")
        if not r:
            return
        cal = self.o["calidad"]
        if r.lower().endswith((".jpg", ".jpeg", ".webp")):
            cal, ok = QInputDialog.getInt(self, "Calidad", "Calidad (40 a 100):", int(cal), 40, 100)
            if not ok:
                return
            self._op("calidad", cal)
        self.exportar_a(r, cal)

    def exportar_a(self, r, cal=92):
        try:
            foto.guardar(self.d.plana(), r, self.d.datos, cal)
        except Exception as e:
            return self.decir(f"No se pudo exportar: {e}")
        self._op("dir", os.path.dirname(r))
        if len(self.d.capas) == 1:
            self.d.sucio = False
        self._cursor(None)
        self.decir(f"Exportado: {r}")

    def _a_watermark(self):
        from core.paths import data_file
        r = str(data_file("paint-para-firmar.png"))
        foto.guardar(self.d.plana(), r)
        bus.abrir("watermark", "agregar", [r])

    def cerrar_doc(self, i):
        d = self.docs[i]
        if d.sucio and len(d.atras):
            from PySide6.QtWidgets import QMessageBox
            x = QMessageBox(QMessageBox.Question, "Cerrar", f"«{d.nombre}» tiene cambios sin guardar.", parent=self)
            g, n = x.addButton("Guardar", QMessageBox.AcceptRole), x.addButton("No guardar", QMessageBox.DestructiveRole)
            x.addButton("Cancelar", QMessageBox.RejectRole)
            x.exec()
            if x.clickedButton() is g:
                self.poner_doc(d, False)
                self.guardar()
                if d.sucio:
                    return
            elif x.clickedButton() is not n:
                return
        self.docs.pop(i)
        if not self.docs:
            return self.poner_doc(Doc(1600, 1120, nombre="Dibujo nuevo"))
        if d is self.d:
            self.poner_doc(self.docs[max(0, i - 1)], False)
        else:
            self.cambio()

    # ------------------------------------------------------------ filtros
    def filtro(self, n):
        if self.li.flot:
            self.fijar()
        f, ps = Z.FILTROS[n]
        d, ori = self.d, QImage(self.d.c.dest)
        if not ps:
            d.antes()
            d.c.dest = Z.filtrar(d, ori, f, [])
            d.recomponer()
            self.li.update()
            return self.cambio()
        v = [p[3] for p in ps] if ps != "curvas" else [[], [], [], []]
        q = QDialog(self)
        q.setWindowTitle(n)
        t = QTimer(q, singleShot=True, interval=90)

        def prueba():
            d.c.dest = Z.filtrar(d, ori, f, v)
            d.recomponer()
            self.li.update()
        t.timeout.connect(prueba)
        if ps == "curvas":
            from apps.darkroom import Curva
            cu = Curva()
            cu.setMinimumSize(360, 300)
            a = foto.a_pil(ori).convert("RGB").histogram() + foto.a_pil(ori).convert("L").histogram()
            cu.h = np.array(a)
            sg = Seg(["RGB", "R", "G", "B"], lambda i: cu.poner(v[i], i), llena=True)
            cu.cambio.connect(lambda p: (v.__setitem__(sg.i, p), t.start()))
            ws = [sg, cu, dim("Clic pone un punto, clic derecho lo quita.")]
        else:
            ws = [Ajuste(p[0], p[1], p[2], p[3], lambda x, k=k: (v.__setitem__(k, x), t.start()), centro=p[1] < 0, ancho=120) for k, p in enumerate(ps)]
        q.setLayout(V(*ws, H(None, btn("Cancelar", None, q.reject), pri("Aplicar", "ok", q.accept)), g=12, m=(20, 18, 20, 16)))
        q.setMinimumWidth(400)
        prueba()
        c = self.li.mapToGlobal(QPoint(40, 40))
        q.move(c)
        ok = q.exec()
        d.c.dest = ori
        if ok:
            d.antes()
            d.c.dest = Z.filtrar(d, ori, f, v)
        d.recomponer()
        self.li.update()
        self.cambio()

    # ------------------------------------------------------------ eventos
    def keyPressEvent(self, e):
        k, m = e.key(), e.modifiers()
        if m & Qt.ControlModifier:
            may = bool(m & Qt.ShiftModifier)
            f = {Qt.Key_Z: self.rehacer if may else self.deshacer, Qt.Key_Y: self.rehacer, Qt.Key_X: lambda: self.copiar(True), Qt.Key_C: lambda: self.copiar(False, may), Qt.Key_V: self.pegar, Qt.Key_A: lambda: self.seleccion("todo"), Qt.Key_D: lambda: self.seleccion(None), Qt.Key_I: lambda: self.seleccion("inv"), Qt.Key_N: (lambda: self.accion(self.d.nueva_capa)) if may else self.nuevo, Qt.Key_J: lambda: self.accion(self.d.duplicar),
                 Qt.Key_O: self.abrir, Qt.Key_S: lambda: self.guardar(may), Qt.Key_E: self.exportar, Qt.Key_W: lambda: self.cerrar_doc(self.docs.index(self.d)), Qt.Key_0: self.li.centrar, Qt.Key_1: lambda: self.li.acercar(1 / self.li.z), Qt.Key_Plus: lambda: self.li.acercar(1.25), Qt.Key_Minus: lambda: self.li.acercar(.8)}.get(k)
            return f() if f else super().keyPressEvent(e)
        if k in (Qt.Key_Delete, Qt.Key_Backspace):
            return self.borrar()
        if k == Qt.Key_X:
            return self.cambiar_colores()
        if k in (Qt.Key_BracketLeft, Qt.Key_BracketRight):
            v = max(1, min(300, round(self.o["tam"] * (1.15 if k == Qt.Key_BracketRight else .87)) + (1 if k == Qt.Key_BracketRight else -1)))
            self._op("tam", v)
            self.a_t.poner(v)
            return self.li.update()
        h = next((x[0] for x in HERR if x[2] == e.text().upper()), None) if e.text() else None
        if h:
            return self.herr(h) or (self.levantar(None) if h == "mascara" else None)
        super().keyPressEvent(e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.abrir_ruta(u.toLocalFile())
