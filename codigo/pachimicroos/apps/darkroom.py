"""Darkroom: el revelado de PachiRAW en el escritorio. Nunca toca la foto original."""
import copy
import json
import math
import os
import threading
import time
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QComboBox, QDialog, QInputDialog, QPushButton, QSizePolicy, QStackedWidget, QWidget

from core import bus, foto, theme
from core import revelado as R
from core.paths import data_file
from core.ui import (Ajuste, Boton, Fila, H, Pagina, Portada, Seg, V, abrir_archivos, btn, cabeza, caja, confirma, dim, elegir_carpeta, h2, ib, lab, menu, pri, scroll, sw, tarea, vaciar)

DATOS = data_file("darkroom.json")
BANDAS = [("Rojos", "#e0483e"), ("Naranjas", "#ea8a2c"), ("Amarillos", "#e3c42e"), ("Verdes", "#4faa46"), ("Aguamarinas", "#2fb3ac"), ("Azules", "#3f74e0"), ("Púrpuras", "#8a5be0"), ("Magentas", "#d24bb0")]
ASPECTOS = [("Libre", 0), ("Original", -1), ("1:1", 1), ("4:5", .8), ("5:4", 1.25), ("3:2", 1.5), ("2:3", 2 / 3), ("16:9", 16 / 9), ("9:16", 9 / 16)]
lim = lambda x, a, b: max(a, min(b, x))
_mas = lambda x: f"{x:+.0f}" if x else "0"


def marca_guardada():
    return {**foto.MARCA, "texto": f"© {time.strftime('%Y')}", **bus.leer_json(data_file("watermark.json"), {}).get("m", {})}


class Histo(QWidget):
    def __init__(self, cb):
        super().__init__()
        self.h, self.cb, self.bn = None, cb, False
        self.setFixedHeight(84)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Clic: marcar lo quemado en rojo y lo hundido en azul")

    def mouseReleaseEvent(self, e):
        self.cb()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(theme.color("bg"))
        p.drawRoundedRect(self.rect(), 7, 7)
        if self.h is None:
            return
        w, h = self.width(), self.height() - 6
        cs = [(768, "#d6d6d6")] if self.bn else [(0, "#d0443e"), (256, "#3d9a4c"), (512, "#4468d8")]
        fs = [[math.sqrt(self.h[o + 2 * i] + self.h[o + 2 * i + 1]) for i in range(128)] for o, _ in cs]
        t = sorted(x for f in fs for x in f[1:-1])
        mx = max(1, t[int(len(t) * .985)] * 1.12)
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        for f, (_, c) in zip(fs, cs):
            q = QPainterPath(QPointF(0, h + 6))
            for i, y in enumerate(f):
                q.lineTo(i / 127 * w, h + 6 - min(1, y / mx) * h)
            q.lineTo(w, h + 6)
            p.setBrush(QColor(c))
            p.drawPath(q)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        tot = max(1, int(self.h[768:].sum()))
        if min(self.h[0], self.h[256], self.h[512]) / tot > .001:
            p.fillRect(0, 0, 9, 9, QColor("#5b8cff"))
        if max(self.h[255], self.h[511], self.h[767]) / tot > .001:
            p.fillRect(w - 9, 0, 9, 9, QColor("#ff5b4d"))


def evalua(p, x):
    """La misma curva suave y sin rebotes que usa el motor."""
    n = len(p)
    if x <= p[0][0]:
        return p[0][1]
    if x >= p[-1][0]:
        return p[-1][1]
    d = [(p[i + 1][1] - p[i][1]) / max(1e-4, p[i + 1][0] - p[i][0]) for i in range(n - 1)]
    m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]
    k = 0
    while k < n - 2 and x > p[k + 1][0]:
        k += 1
    h = max(1e-4, p[k + 1][0] - p[k][0])
    t = (x - p[k][0]) / h
    a, b = t * t, t * t * t
    return lim((2 * b - 3 * a + 1) * p[k][1] + (b - 2 * a + t) * h * m[k] + (3 * a - 2 * b) * p[k + 1][1] + (b - a) * h * m[k + 1], 0, 1)


class Curva(QWidget):
    cambio = Signal(list)

    def __init__(self):
        super().__init__()
        self.p, self.canal, self.ac, self.h = [[0, 0], [1, 1]], 0, -1, None
        self.setMinimumHeight(150)
        self.setToolTip("Clic para poner un punto, arrástralo para moverlo, clic derecho para quitarlo")

    def poner(self, p, canal):
        self.p, self.canal, self.ac = [list(q) for q in p] if len(p) > 1 else [[0, 0], [1, 1]], canal, -1
        self.update()

    def paintEvent(self, e):
        p, w, h = QPainter(self), self.width(), self.height()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(theme.color("bg"))
        p.drawRoundedRect(self.rect(), 7, 7)
        if self.h is not None:
            o = 768 if not self.canal else (self.canal - 1) * 256
            r = [math.sqrt(self.h[o + i * 4:o + i * 4 + 4].sum()) for i in range(64)]
            m = max(1, *r[1:-1])
            q = QPainterPath(QPointF(0, h))
            for i, y in enumerate(r):
                q.lineTo(i / 63 * w, h - min(1, y / m) * h * .85)
            q.lineTo(w, h)
            p.setBrush(theme.color("up"))
            p.drawPath(q)
        p.setPen(QPen(theme.color("line"), 1))
        for i in (1, 2, 3):
            p.drawLine(QPointF(w * i / 4, 0), QPointF(w * i / 4, h))
            p.drawLine(QPointF(0, h * i / 4), QPointF(w, h * i / 4))
        p.setPen(QPen(theme.color("line"), 1, Qt.DashLine))
        p.drawLine(0, h, w, 0)
        c = theme.color("ac") if not self.canal else QColor(["#ff7a6b", "#63cf72", "#7f9cff"][self.canal - 1])
        q = QPainterPath()
        for i in range(w + 1):
            y = h - evalua(self.p, i / w) * h
            q.lineTo(i, y) if i else q.moveTo(0, y)
        p.setPen(QPen(c, 2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(q)
        p.setPen(Qt.NoPen)
        for i, (x, y) in enumerate(self.p):
            p.setBrush(c if i != self.ac else QColor("white"))
            p.drawEllipse(QPointF(lim(x * w, 4, w - 4), lim(h - y * h, 4, h - 4)), 4.5, 4.5)

    def _xy(self, e):
        return lim(e.position().x() / self.width(), 0, 1), lim(1 - e.position().y() / self.height(), 0, 1)

    def mousePressEvent(self, e):
        x, y = self._xy(e)
        d = [math.hypot((a - x) * self.width(), (b - y) * self.height()) for a, b in self.p]
        i = d.index(min(d)) if min(d) < 14 else -1
        if e.button() == Qt.RightButton:
            if 0 < i < len(self.p) - 1:
                self.p.pop(i)
                self._avisa()
            return
        if i < 0 and len(self.p) < R.CP:
            i = next((k for k, q in enumerate(self.p) if q[0] > x), len(self.p) - 1) or 1
            self.p.insert(i, [x, y])
        self.ac = i
        self._avisa()

    def mouseMoveEvent(self, e):
        if self.ac < 0:
            return
        x, y = self._xy(e)
        a = self.p[self.ac - 1][0] + .015 if self.ac else 0
        b = self.p[self.ac + 1][0] - .015 if self.ac < len(self.p) - 1 else 1
        self.p[self.ac] = [lim(x, a, b), y]
        self._avisa()

    def mouseReleaseEvent(self, e):
        self.ac = -1
        self.update()

    def _avisa(self):
        self.update()
        self.cambio.emit([] if self.p == [[0, 0], [1, 1]] else [list(q) for q in self.p])


class Lienzo(QWidget):
    """La foto. Un solo hilo revela y siempre atiende lo último que pediste."""
    listo = Signal(object, object, object, object)

    def __init__(self, app):
        super().__init__()
        self.a, self.z, self.cx, self.cy, self.med = app, 1.0, .5, .5, (1, 1)
        self.im = self.ant = self.mk = None
        self.div, self.ag, self.modo, self.msel, self.ver, self.got = .5, None, None, -1, False, False
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(240, 200)
        self.setMouseTracking(True)
        self.listo.connect(self._llego)
        self.ev, self.ped, self.vivo = threading.Event(), None, True
        threading.Thread(target=self._hilo, daemon=True).start()

    # ------------------------------------------------------------ revelar
    def _hilo(self):
        while self.vivo:
            self.ev.wait()
            self.ev.clear()
            x, self.ped = self.ped, None
            if not x:
                continue
            f, p, W, H, z, tipo = x[0]
            q, h = f.render(p, W, H, z, tipo == 0)
            b = f.render(x[1], W, H, z)[0] if x[1] is not None else None
            if q is not None and self.vivo:
                try:
                    self.listo.emit(f, (q, z), (b, z) if b is not None else None, h)
                except RuntimeError:
                    return

    def _llego(self, f, im, ant, h):
        if f is not self.a.f:
            return
        self.im = (QPixmap.fromImage(im[0]), QRectF(*im[1]))
        self.ant = (QPixmap.fromImage(ant[0]), QRectF(*ant[1])) if ant else None
        if h is not None:
            self.a.nuevo_histo(h, im[0] if im[1] == (0, 0, 1, 1) else None)
        self.update()

    def zona(self):
        """Dónde cae la foto completa dentro del lienzo, en puntos."""
        mg = 26 if self.modo == "encuadre" else 8
        W, H = self.width(), self.height()
        k = min((W - 2 * mg) / self.med[0], (H - 2 * mg) / self.med[1]) * self.z
        w, h = self.med[0] * k, self.med[1] * k
        self.cx = .5 if w <= W else lim(self.cx, W / 2 / w, 1 - W / 2 / w)
        self.cy = .5 if h <= H else lim(self.cy, H / 2 / h, 1 - H / 2 / h)
        return QRectF(W / 2 - self.cx * w, H / 2 - self.cy * h, w, h)

    def escala(self):
        """Píxeles de pantalla por cada píxel de la foto."""
        return self.zona().width() * self.devicePixelRatioF() / self.med[0]

    def revelar(self, medir=False):
        a = self.a
        if not a.f or not a.E:
            return
        sr = self.modo == "encuadre"
        if medir:
            self.med = a.f.medida(R.aplanar(a.E, a.f.jpg, sr))
            self.mk = None
        r, d = self.zona(), self.devicePixelRatioF()
        v = r.intersected(QRectF(self.rect()))
        if v.isEmpty():
            return
        if self.z <= 1.01:
            z, W, H = (0, 0, 1, 1), r.width() * d, r.height() * d
            k = min(1, self.med[0] / W)
            W, H = W * k, H * k
        else:
            z = ((v.x() - r.x()) / r.width(), (v.y() - r.y()) / r.height(), v.width() / r.width(), v.height() / r.height())
            W, H = v.width() * d, v.height() * d
            k = min(1, self.med[0] * z[2] / W)
            W, H = W * k, H * k
        p = R.aplanar(a.E, a.f.jpg, sr, aviso=a.avisar, masc=self.msel if self.ver and self.modo == "mascara" and self.msel >= 0 else None)
        cmp = R.aplanar(a.E, a.f.jpg, sr, antes=True) if a.b_cmp.isChecked() and not self.modo else None
        self.ped = ((a.f, p, max(1, round(W)), max(1, round(H)), z, 0), cmp)
        self.ev.set()
        self.update()

    # ------------------------------------------------------------ dibujo
    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0c0d0c"))
        if not self.im:
            if self.a.f or self.a.i >= 0:
                p.setPen(QColor("#9a9a9a"))
                p.drawText(self.rect(), Qt.AlignCenter, self.a.msg)
            return
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = self.zona()

        def pone(x):
            z = x[1]
            p.drawPixmap(QRectF(r.x() + z.x() * r.width(), r.y() + z.y() * r.height(), z.width() * r.width(), z.height() * r.height()), x[0], QRectF(x[0].rect()))
        pone(self.im)
        if self.a.d["marca"] and self.modo != "encuadre":
            self._marca(p, r)
        v = r.intersected(QRectF(self.rect()))
        if self.ant and self.a.b_cmp.isChecked() and not self.modo:
            x = v.x() + self.div * v.width()
            p.save()
            p.setClipRect(QRectF(v.x(), v.y(), x - v.x(), v.height()))
            pone(self.ant)
            p.restore()
            p.setPen(QPen(QColor("white"), 2))
            p.drawLine(QPointF(x, v.top()), QPointF(x, v.bottom()))
            p.setBrush(QColor("white"))
            p.drawEllipse(QPointF(x, v.center().y()), 15, 15)
            p.setPen(QPen(QColor("#333"), 2))
            for s in (-1, 1):
                p.drawPolyline([QPointF(x + s * 4, v.center().y() - 4), QPointF(x + s * 8, v.center().y()), QPointF(x + s * 4, v.center().y() + 4)])
            f = p.font()
            f.setPixelSize(12)
            p.setFont(f)
            for t, q in (("Antes", QRectF(v.x() + 10, v.y() + 10, 54, 24)), ("Después", QRectF(v.right() - 76, v.y() + 10, 66, 24))):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 150))
                p.drawRoundedRect(q, 5, 5)
                p.setPen(QColor("white"))
                p.drawText(q, Qt.AlignCenter, t)
        if self.modo == "encuadre":
            self._encuadre(p, r)
        elif self.modo == "mascara" and 0 <= self.msel < len(self.a.E["m"]):
            self._mascara(p, r)

    def _marca(self, p, r):
        m = self.a.marca
        if self.mk is None:
            k = min(1, 1600 / max(self.med))
            w, h = self.med[0] * k, self.med[1] * k
            o, c = foto.caja_marca(m, w, h)
            self.mk = (o and QPixmap.fromImage(o), QRectF(c.x() / w, c.y() / h, c.width() / w, c.height() / h)) if o else (None, None)
        if self.mk[0]:
            p.setOpacity(m["op"] / 100)
            c = self.mk[1]
            p.drawPixmap(QRectF(r.x() + c.x() * r.width(), r.y() + c.y() * r.height(), c.width() * r.width(), c.height() * r.height()), self.mk[0], QRectF(self.mk[0].rect()))
            p.setOpacity(1)

    def _encuadre(self, p, r):
        a, b, c, d = self.a.E["r"]
        q = QRectF(r.x() + a * r.width(), r.y() + b * r.height(), (c - a) * r.width(), (d - b) * r.height())
        o = QPainterPath()
        o.addRect(QRectF(self.rect()))
        o.addRect(q)
        p.fillPath(o, QColor(0, 0, 0, 150))
        p.setPen(QPen(QColor("white"), 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawRect(q)
        p.setPen(QPen(QColor(255, 255, 255, 120), 1))
        for t in (1 / 3, 2 / 3):
            p.drawLine(QPointF(q.x() + q.width() * t, q.y()), QPointF(q.x() + q.width() * t, q.bottom()))
            p.drawLine(QPointF(q.x(), q.y() + q.height() * t), QPointF(q.right(), q.y() + q.height() * t))
        p.setPen(QPen(QColor("white"), 4, Qt.SolidLine, Qt.FlatCap))
        l = min(20, q.width() / 3, q.height() / 3)
        for x, sx in ((q.x(), 1), (q.right(), -1)):
            for y, sy in ((q.y(), 1), (q.bottom(), -1)):
                p.drawPolyline([QPointF(x + sx * l, y), QPointF(x, y), QPointF(x, y + sy * l)])

    def _m2v(self, r, x, y):
        """De coordenadas de la máscara (marco completo) a la pantalla (recortada)."""
        a, b, c, d = self.a.E["r"]
        return QPointF(r.x() + (x - a) / (c - a) * r.width(), r.y() + (y - b) / (d - b) * r.height())

    def _v2m(self, r, q):
        a, b, c, d = self.a.E["r"]
        return a + (q.x() - r.x()) / r.width() * (c - a), b + (q.y() - r.y()) / r.height() * (d - b)

    def _asas(self, r):
        m = self.a.E["m"][self.msel]
        if m[0] == 1:
            a, b = self._m2v(r, m[1], m[2]), self._m2v(r, m[3], m[4])
            return [("todo", (a + b) / 2), ("ini", a), ("fin", b)]
        return [("todo", self._m2v(r, m[1], m[2])), ("rx", self._m2v(r, m[1] + m[3], m[2])), ("ry", self._m2v(r, m[1], m[2] + m[4]))]

    def _mascara(self, p, r):
        m, s = self.a.E["m"][self.msel], self._asas(r)
        for c, w in ((QColor(0, 0, 0, 140), 3.2), (QColor("white"), 1.4)):
            p.setPen(QPen(c, w, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            if m[0] == 1:
                a, b = s[1][1], s[2][1]
                n = b - a
                n = QPointF(-n.y(), n.x()) * (3000 / max(1, math.hypot(n.x(), n.y())))
                for q in (a, b):
                    p.drawLine(q - n, q + n)
                p.drawLine(a, b)
            else:
                c0 = s[0][1]
                p.drawEllipse(c0, abs(s[1][1].x() - c0.x()), abs(s[2][1].y() - c0.y()))
        for n, q in s:
            p.setPen(QPen(QColor(0, 0, 0, 160), 1))
            p.setBrush(theme.color("ac") if n == "todo" else QColor("white"))
            p.drawEllipse(q, 6, 6)

    # ------------------------------------------------------------ ratón
    def mousePressEvent(self, e):
        if not self.im or e.button() not in (Qt.LeftButton, Qt.MiddleButton):
            return
        r, q, E = self.zona(), e.position(), self.a.E
        v = r.intersected(QRectF(self.rect()))
        if self.got:
            if r.contains(q):
                self.a.gotero((q.x() - r.x()) / r.width(), (q.y() - r.y()) / r.height())
            return
        if self.modo == "encuadre":
            a, b, c, d = E["r"]
            x, y = (q.x() - r.x()) / r.width(), (q.y() - r.y()) / r.height()
            tx, ty = 14 / r.width(), 14 / r.height()
            h = ("i" if abs(x - a) < tx else "d" if abs(x - c) < tx else "") + ("s" if abs(y - b) < ty else "n" if abs(y - d) < ty else "")
            self.ag = ("rec", h or "m", (x, y), list(E["r"]))
            return
        if self.modo == "mascara" and 0 <= self.msel < len(E["m"]):
            for n, h in reversed(self._asas(r)):
                if (h - q).manhattanLength() < 20:
                    self.ag = ("masc", n, self._v2m(r, q), list(E["m"][self.msel]))
                    return
        if self.ant and self.a.b_cmp.isChecked() and not self.modo and abs(q.x() - (v.x() + self.div * v.width())) < 16:
            self.ag = ("div",)
        elif self.z > 1.01:
            self.ag = ("pan", q, self.cx, self.cy)
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        r, q = self.zona(), e.position()
        v = r.intersected(QRectF(self.rect()))
        if not self.ag:
            self.setCursor(Qt.CrossCursor if self.got else Qt.SplitHCursor if self.ant and self.a.b_cmp.isChecked() and not self.modo and abs(q.x() - (v.x() + self.div * v.width())) < 16 else Qt.OpenHandCursor if self.z > 1.01 else Qt.ArrowCursor)
            return
        k, E = self.ag[0], self.a.E
        if k == "div":
            self.div = lim((q.x() - v.x()) / v.width(), 0, 1)
            self.update()
        elif k == "pan":
            d = q - self.ag[1]
            self.cx, self.cy = self.ag[2] - d.x() / r.width(), self.ag[3] - d.y() / r.height()
            self.revelar()
        elif k == "rec":
            self.a.recorta(self.ag[1], (q.x() - r.x()) / r.width() - self.ag[2][0], (q.y() - r.y()) / r.height() - self.ag[2][1], self.ag[3])
        else:
            x, y = self._v2m(r, q)
            dx, dy, m, o = x - self.ag[2][0], y - self.ag[2][1], E["m"][self.msel], self.ag[3]
            if self.ag[1] == "todo":
                m[1], m[2] = o[1] + dx, o[2] + dy
                if m[0] == 1:
                    m[3], m[4] = o[3] + dx, o[4] + dy
            elif self.ag[1] == "ini":
                m[1], m[2] = x, y
            elif self.ag[1] == "fin":
                m[3], m[4] = x, y
            elif self.ag[1] == "rx":
                m[3] = max(.02, abs(x - m[1]))
            else:
                m[4] = max(.02, abs(y - m[2]))
            self.a.cambio()

    def mouseReleaseEvent(self, e):
        self.ag = None
        self.setCursor(Qt.ArrowCursor)

    def mouseDoubleClickEvent(self, e):
        if self.modo != "encuadre" and not self.got:
            self.acercar(None if self.z > 1.01 else 1.0, e.position())

    def wheelEvent(self, e):
        if self.im:
            self.acercar(self.escala() * (1.25 if e.angleDelta().y() > 0 else .8), e.position())

    def acercar(self, esc, q=None):
        """esc en píxeles de pantalla por píxel de foto; None ajusta a la ventana."""
        q = q or QPointF(self.width() / 2, self.height() / 2)
        r = self.zona()
        x, y = (q.x() - r.x()) / r.width(), (q.y() - r.y()) / r.height()
        b = self.escala() / self.z
        self.z = 1.0 if esc is None else lim(esc / b, 1, 8 / b if b < 8 else 1)
        if self.z < 1.01:
            self.z = 1.0
        w, h = self.zona().width(), self.zona().height()
        self.cx, self.cy = x + (self.width() / 2 - q.x()) / w, y + (self.height() / 2 - q.y()) / h
        self.a.seg_z.poner(0 if self.z == 1 else 1 if abs(self.escala() - 1) < .01 else 2 if abs(self.escala() - 2) < .01 else -1)
        self.a.t_z.setText(f"{self.escala() * 100:.0f} %")
        self.revelar()

    def resizeEvent(self, e):
        self.a.t_re.start(60)


class Seccion(QWidget):
    """Título que abre y cierra su contenido."""

    def __init__(self, nombre, cont, abierta, cb):
        super().__init__()
        self.n, self.w, self.cb = nombre, cont, cb
        self.b = Boton(nombre, "abajo" if abierta else "der", "ghost", self._clic)
        self.b.setStyleSheet("text-align: left; font-weight: bold; padding: 2px 0; min-height: 22px;")
        self.w.setVisible(abierta)
        self.setLayout(V(self.b, cont, g=4, m=(0, 0, 0, 4)))

    def _clic(self):
        v = self.w.isHidden()
        self.w.setVisible(v)
        self.b.icono("abajo" if v else "der")
        self.cb(self.n, v)


class DarkroomWidget(Pagina):
    def __init__(self):
        super().__init__()
        self.d = {"ed": {}, "mios": [], "fotos": [], "sec": ["Luz", "Color"], "marca": False, "exp": {"f": 0, "l": 0, "q": 95, "dir": "", "lugar": True}, **bus.leer_json(DATOS, {})}
        self.fs, self.i, self.f, self.E = [f for f in self.d["fotos"] if os.path.exists(f)], -1, None, None
        self.h, self.pos, self.copia, self.avisar, self.msg, self.ocupado, self.aj = [], 0, None, False, "", False, {}
        self.marca, self.canal, self.banda, self.zg, self.sucio, self.gira = marca_guardada(), 0, 0, 0, False, None
        self.setAcceptDrops(True)
        self.t_re, self.t_h, self.t_g, self.t_mp = (QTimer(self, singleShot=True) for _ in range(4))
        self._arma()
        self.t_re.timeout.connect(lambda: self.li.revelar())
        self.t_h.timeout.connect(self._historia)
        self.t_g.timeout.connect(self._guarda)
        self.t_mp.timeout.connect(self._minis_pre)
        self._tira()
        if self.fs:
            QTimer.singleShot(0, lambda: self.elegir(0))

    # ------------------------------------------------------------ interfaz
    def _arma(self):
        self.b_de, self.b_re = ib("deshacer", "Deshacer (Ctrl+Z)", lambda: self.salta(-1)), ib("rehacer", "Rehacer (Ctrl+Mayús+Z)", lambda: self.salta(1))
        self.b_en = btn("Encuadre", None, lambda: self._modo("encuadre" if self.b_en.isChecked() else None), check=True)
        self.b_co = btn("Copiar ajustes", "copiar", self.copiar)
        self.b_lo = btn("Aplicar al lote", None, self.lote)
        self.b_ex = pri("Exportar", "baja", self.exportar)
        cab = cabeza("darkroom", self.b_de, self.b_re, self.b_en, self.b_co, self.b_lo, self.b_ex)
        # izquierda
        self.lp = V(g=2)
        self.lm = V(g=4)
        self.b_ml, self.b_mr = btn("Lineal", None, lambda: self._masc(1)), btn("Radial", None, lambda: self._masc(2))
        self.izq = caja(V(h2("Preajustes"), (scroll(V(self.lp, None)), 1), btn("Guardar el mío", "mas", self._guarda_pre), 4, h2("Máscaras"), H((self.b_ml, 1), (self.b_mr, 1), g=6), self.lm, g=8, m=(0, 4, 10, 10)), ancho=184)
        # centro
        self.li = Lienzo(self)
        self.vac = caja(V(None, lab("Abre tus fotos", "title"), dim("RAW de Nikon, Canon, Sony, Fujifilm, Panasonic, Olympus, Pentax y más, DNG, JPG, PNG y TIFF. También puedes soltarlas aquí.", wrap=True), H(pri("Abrir fotos", "mas", self.abrir), None), None, g=12, m=(40, 20, 40, 20)))
        self.pila = QStackedWidget()
        self.pila.addWidget(self.vac)
        self.pila.addWidget(self.li)
        self.nom = dim("", corta=True)
        self.b_cmp = btn("Antes y después", None, lambda: self.li.revelar(), check=True)
        self.b_cmp.setChecked(True)
        self.seg_z = Seg(["Ajustar", "100 %", "200 %"], lambda i: self.li.acercar([None, 1.0, 2.0][i]))
        self.t_z = dim("")
        self.tl = H(g=10, m=(2, 2, 2, 6))
        self.tira = scroll(self.tl, True)
        self.tira.setFixedHeight(92)
        self.tira.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pie = caja(V(H((self.nom, 1), self.t_z, self.b_cmp, self.seg_z), self.tira, g=8))
        cen = V((self.pila, 1), self.pie, g=8, m=(0, 0, 0, 8))
        # derecha
        self.histo = Histo(self._avisa)
        self.ex = H(g=6)
        self.der1 = caja(V(self._secciones(), None, g=2))
        self.der2 = self._p_encuadre()
        self.der3 = caja(V(None))
        self.pd = QStackedWidget()
        for w in (self.der1, self.der2, self.der3):
            self.pd.addWidget(scroll(w))
        self.der = caja(V(self.histo, self.ex, (self.pd, 1), g=8, m=(12, 0, 0, 8)), ancho=300)
        self.setLayout(V(cab, (H(self.izq, (cen, 1), self.der, g=8), 1), g=8, m=(20, 8, 20, 4)))
        self._botones()

    def _fila(self, r, div=None, fmt=None):
        n, k, lo, hi, dv = r

        def f(x):
            return f"{x:.0f} K" if k == "te" else f"{x:+.2f}" if dv == 20 else f"{x:+.1f}°" if k == "gi" else f"{x:.1f}" if dv == 10 else f"{x:+.0f}" if lo < 0 and x else f"{x:.0f}"
        a = Ajuste(n, lo, hi, self._v(k), lambda x, k=k: self._pon(k, x), fmt or f, dv, lo < 0 or k == "te", ancho=96, avalor=52)
        self.aj[k] = a
        return a

    def _secciones(self):
        L = V(g=0)

        def sec(n, *cosas):
            L.addWidget(Seccion(n, caja(V(*cosas, g=7, m=(0, 0, 6, 4))), n in self.d["sec"], self._abre_sec))
        self.perf = QComboBox()
        self.perf.setMinimumWidth(70)
        self.perf.addItems(["Perfil " + p.lower() for p in R.PERFILES])
        self.perf.activated.connect(lambda i: self._pon("perfil", i))
        sec("Luz", *[self._fila(r) for r in R.LUZ], H((btn("Automático", None, self.auto), 1), (self.perf, 1), g=6))
        self.luces = QComboBox()
        self.luces.setMinimumWidth(80)
        self.luces.addItems([x[0] for x in R.LUCES])
        self.luces.activated.connect(self._luz)
        self.b_go = ib("gotero", "Toca algo gris o blanco en la foto", lambda: self._gotero_on(self.b_go.isChecked()), "sec", 32, check=True)
        sec("Color", H((self.luces, 1), self.b_go, g=6), *[self._fila(r) for r in R.COLOR])
        self.cur = Curva()
        self.cur.cambio.connect(self._curva)
        self.sc = Seg(["RGB", "R", "G", "B"], self._canal, llena=True)
        sec("Curvas", self.sc, self.cur)
        self.bb = []
        fb = H(g=5)
        for i, (n, c) in enumerate(BANDAS):
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setToolTip(n)
            b.setAccessibleName(n)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=i: self._banda(i))
            self.bb.append(b)
            fb.addWidget(b)
        fb.addStretch(1)
        self.n_b = dim("")
        self.a_b = [Ajuste(n, -100, 100, 0, lambda x, k=k: self._pon(f"{k}{self.banda}", x), _mas, 1, True, 96, 52) for n, k in (("Tono", "h"), ("Saturación", "s"), ("Luz", "l"))]
        sec("Mezcla de 8 colores", fb, self.n_b, *self.a_b)
        l, self.s_bn = sw("Convertir a blanco y negro", False, lambda v: self._pon("bn", 1 if v else 0) or self._al_dia())
        self.filt = QComboBox()
        self.filt.addItems(["Filtro " + x[0].lower() for x in R.FILTROS])
        self.filt.activated.connect(self._filtro)
        self.a_bn = [Ajuste(n, -100, 100, 0, lambda x, i=i: self._pon(f"b{i}", x), _mas, 1, True, 96, 52) for i, (n, _) in enumerate(BANDAS)]
        sec("Blanco y negro", l, self.filt, *self.a_bn)
        self.sz = Seg(["Sombras", "Medios", "Luces"], self._zona, llena=True)
        self.a_g = [Ajuste("Tono", 0, 360, 0, lambda x: self._pon(self._zk() + "h", x), "{:.0f}°", ancho=96, avalor=52), Ajuste("Fuerza", 0, 100, 0, lambda x: self._pon(self._zk() + "s", x), ancho=96, avalor=52), Ajuste("Luz", -100, 100, 0, lambda x: self._pon(self._zk() + "l", x), _mas, 1, True, 96, 52)]
        sec("Gradación de color", self.sz, *self.a_g)
        sec("Efectos", *[self._fila(r) for r in R.EFECTOS])
        sec("Detalle", *[self._fila(r) for r in R.DETALLE], dim("Para juzgar nitidez y ruido mira la foto al 100 %.", wrap=True))
        sec("Óptica", *[self._fila(r) for r in R.OPTICA])
        m, self.s_mk = sw("Poner mi marca al exportar", self.d["marca"], self._mk)
        sec("Marca de agua", m, dim("Usa la misma firma que dejaste en Watermark.", wrap=True), btn("Cambiarla en Watermark", "watermark", lambda: bus.abrir("watermark", "raise_")))
        return L

    def _abre_sec(self, n, v):
        self.d["sec"] = [x for x in self.d["sec"] if x != n] + ([n] if v else [])
        self.t_g.start(600)

    def _p_encuadre(self):
        self.asp = QComboBox()
        self.asp.addItems([a[0] for a in ASPECTOS])
        self.asp.activated.connect(lambda i: self.aspecto(ASPECTOS[i][1]))
        return caja(V(h2("Encuadre"), H(lab("Proporción"), (self.asp, 1)), *[self._fila(r) for r in R.ENCUADRE], H((btn("Girar 90°", "recargar", self.gira90), 1), g=6), H((btn("Espejo ↔", None, lambda: self._espejo("fh")), 1), (btn("Espejo ↕", None, lambda: self._espejo("fv")), 1), g=6), btn("Quitar encuadre", None, self._sin_encuadre), pri("Listo", "ok", lambda: self._modo(None)), None, g=10))

    # ------------------------------------------------------------ valores
    def _v(self, k):
        if not self.E or not self.f:
            return R.DEF.get(k, 0) or (5500 if k == "te" else 0)
        x = self.E["a"].get(k)
        if x is not None:
            return x
        if k == "te" or k == "ma" and not self.E["a"].get("te"):
            return self.f.info[k]
        return R.defecto(k, self.f.jpg)

    def _pon(self, k, x):
        if not self.E:
            return
        a = self.E["a"]
        x = round(x, 3)
        if k in ("te", "ma") and not a.get("te"):
            a["te"], a["ma"] = self.f.info["te"], self.f.info["ma"]
        if k not in ("te", "ma") and x == R.defecto(k, self.f.jpg):
            a.pop(k, None)
        else:
            a[k] = x
        if k in R.GEO:
            self._cabe()
        self.cambio(k in R.GEO)

    def cambio(self, geo=False):
        self.li.revelar(geo)
        self.sucio = True
        self.t_h.start(350)
        self.t_g.start(900)

    def _historia(self):
        s = json.dumps(self.E)
        if self.E and (not self.h or self.h[self.pos] != s):
            self.h = self.h[max(0, self.pos - 90):self.pos + 1] + [s]
            self.pos = len(self.h) - 1
        self._botones()

    def salta(self, n):
        self._historia()
        if 0 <= self.pos + n < len(self.h):
            self.pos += n
            self.E = json.loads(self.h[self.pos])
            self._al_dia()
            self.cambio(True)

    def _botones(self):
        h = self.f is not None
        self.b_de.setEnabled(h and self.pos > 0)
        self.b_re.setEnabled(h and self.pos < len(self.h) - 1)
        for b in (self.b_en, self.b_co, self.b_ex, self.b_ml, self.b_mr, self.der, self.izq):
            b.setEnabled(h)
        self.b_lo.setEnabled(h and len(self.fs) > 1)

    def _guarda(self):
        if self.E and self.i >= 0:
            r = self.fs[self.i]
            if self.E == R.nueva():
                self.d["ed"].pop(r, None)
            else:
                self.d["ed"][r] = self.E
        self.d["fotos"] = self.fs[-300:]
        bus.guardar_json(DATOS, self.d)

    def _al_dia(self):
        """Pone todos los controles según la edición actual."""
        for k, a in self.aj.items():
            a.s._ini = round((self.f.info[k] if k in ("te", "ma") else R.defecto(k, self.f.jpg)) * a.div)
            a.poner(self._v(k))
        self.perf.setVisible(not self.f.jpg)
        self.perf.setCurrentIndex(int(self._v("perfil")))
        te = self.E["a"].get("te")
        self.luces.setCurrentIndex(next((i for i, x in enumerate(R.LUCES) if te and x[1:] == (te, self.E["a"].get("ma", 0))), -1 if te else 0))
        self._canal(self.canal)
        self._banda(self.banda)
        self._zona(self.zg)
        bn = self._v("bn") > .5
        self.s_bn.blockSignals(True)
        self.s_bn.setChecked(bn)
        self.s_bn.blockSignals(False)
        for i, a in enumerate(self.a_bn):
            a.poner(self._v(f"b{i}"))
            a.setEnabled(bn)
        self.filt.setEnabled(bn)
        t = tuple(self._v(k) for k in ("br", "bg", "bb"))
        self.filt.setCurrentIndex(next((i for i, x in enumerate(R.FILTROS) if x[1:4] == t), -1))
        self.asp.setCurrentIndex(next((i for i, x in enumerate(ASPECTOS) if abs(x[1] - self.E["asp"]) < .001), 0))
        self._p_masc()
        self._botones()

    # ------------------------------------------------------------ controles
    def _luz(self, i):
        _, t, m = R.LUCES[i]
        if t:
            self.E["a"].update(te=t, ma=m)
        else:
            self.E["a"].pop("te", None)
            self.E["a"].pop("ma", None)
        self._al_dia()
        self.cambio()

    def _gotero_on(self, v):
        self.li.got = v
        self.b_go.setChecked(v)
        self.decir("Toca en la foto algo que debería ser gris o blanco" if v else self.nom.texto())

    def gotero(self, x, y):
        t, m = self.f.gotero(R.aplanar(self.E, self.f.jpg), x, y)
        self.E["a"].update(te=t, ma=m)
        self._gotero_on(False)
        self._al_dia()
        self.cambio()

    def auto(self):
        for k, x in zip(("ev", "co", "al", "so", "bl", "ne"), self.f.auto(R.aplanar(self.E, self.f.jpg))):
            self._pon(k, x)
        self._al_dia()

    def _canal(self, i):
        self.canal = i
        self.sc.poner(i)
        self.cur.poner(self.E["c"][i] if self.E else [], i)

    def _curva(self, p):
        if self.E:
            self.E["c"][self.canal] = p
            self.cambio()

    def _banda(self, i):
        self.banda = i
        t = theme.current()
        for k, (b, (_, c)) in enumerate(zip(self.bb, BANDAS)):
            b.setStyleSheet(f"QPushButton {{ background: {c}; border: 2px solid {t['ink'] if k == i else c}; border-radius: 12px; min-height: 0; min-width: 0; padding: 0; }}")
        self.n_b.setText(BANDAS[i][0])
        for a, k in zip(self.a_b, "hsl"):
            a.poner(self._v(f"{k}{i}"))

    def _zk(self):
        return ("gs", "gm", "ga")[self.zg]

    def _zona(self, i):
        self.zg = i
        self.sz.poner(i)
        for a, k in zip(self.a_g, "hsl"):
            a.s._ini = R.DEF[self._zk() + k]
            a.poner(self._v(self._zk() + k))

    def _filtro(self, i):
        _, r, g, b, az = R.FILTROS[i]
        for k, x in zip(("br", "bg", "bb", "b5"), (r, g, b, az)):
            self._pon(k, x)
        self._al_dia()

    def _mk(self, v):
        self.d["marca"] = v
        self.marca = marca_guardada()
        self.li.mk = None
        self.li.update()
        self.t_g.start(600)

    def showEvent(self, e):
        super().showEvent(e)
        self.marca = marca_guardada()
        self.li.mk = None

    def _avisa(self):
        self.avisar = not self.avisar
        self.li.revelar()
        self.decir("Rojo: quemado. Azul: sin detalle en sombras." if self.avisar else self.nom.texto())

    def nuevo_histo(self, h, im):
        self.histo.h, self.cur.h = h, h
        self.histo.bn = self._v("bn") > .5 and not any(self._v(k) for k in ("gss", "gms", "gas"))
        self.histo.update()
        self.cur.update()
        if im is not None and self.sucio and not self.avisar and self.li.modo is None and self.i < len(self.minis):
            self.sucio = False
            self.minis[self.i].poner(pm=QPixmap.fromImage(im.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation)))

    # ------------------------------------------------------------ encuadre
    def _modo(self, m):
        self.li.modo = m
        self.b_en.setChecked(m == "encuadre")
        if m != "mascara":
            self.li.msel = -1
        self.pd.setCurrentIndex({None: 0, "encuadre": 1, "mascara": 2}[m])
        if m == "encuadre":
            self.li.z = 1.0
        self._p_masc()
        if self.f:
            self.li.revelar(True)

    def _marco(self):
        w, h = self.f.info["w"], self.f.info["h"]
        return (h, w) if int(self._v("rot")) & 1 else (w, h)

    def _dentro(self, u, v):
        """¿Ese punto del encuadre tiene foto, o cae en una esquina vacía al enderezar?"""
        W, H = self._marco()
        a, D = math.radians(self._v("gi")), math.hypot(W, H) / 2
        X, Y = (u - .5) * W, (v - .5) * H
        x, y = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
        q = max(.2, 1 + (self._v("pv") * .004 * y + self._v("ph") * .004 * x) / D)
        x, y = x / q, y / q
        k = 1 + self._v("di") * .0015 * (x * x + y * y) / (D * D)
        return abs(x * k / W) <= .5008 and abs(y * k / H) <= .5008

    def _ok(self, r):
        ts = [i / 4 for i in range(5)]
        return all(self._dentro(r[0] + (r[2] - r[0]) * t, y) for t in ts for y in (r[1], r[3])) and all(self._dentro(x, r[1] + (r[3] - r[1]) * t) for t in ts for x in (r[0], r[2]))

    def _cabe(self):
        """Encoge el recorte hasta que no queden esquinas vacías."""
        q = self.E.get("rq") or self.E["r"]
        self.E["rq"] = list(q)
        if self._ok(q):
            self.E["r"] = list(q)
            return
        cx, cy, a, b = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2, (q[2] - q[0]) / 2, (q[3] - q[1]) / 2
        if not self._dentro(cx, cy):
            cx = cy = .5
        lo, hi = .05, 1
        for _ in range(18):
            m = (lo + hi) / 2
            if self._ok([cx - a * m, cy - b * m, cx + a * m, cy + b * m]):
                lo = m
            else:
                hi = m
        self.E["r"] = [lim(x, 0, 1) for x in (cx - a * lo, cy - b * lo, cx + a * lo, cy + b * lo)]

    def _razon(self):
        a = self.E["asp"]
        W, H = self._marco()
        return 0 if not a else (W / H if a == -1 else a) * H / W

    def aspecto(self, a):
        self.E["asp"] = a
        k = self._razon()
        if k:
            w, h = (1, 1 / k) if k >= 1 else (k, 1)
            self.E["rq"] = [.5 - w / 2, .5 - h / 2, .5 + w / 2, .5 + h / 2]
        else:
            self.E["rq"] = list(self.E["r"])
        self._cabe()
        self.cambio(True)

    def recorta(self, h, dx, dy, o):
        a, b, c, d = o
        if h == "m":
            dx, dy = lim(dx, -a, 1 - c), lim(dy, -b, 1 - d)
            n = [a + dx, b + dy, c + dx, d + dy]
        else:
            n = list(o)
            if "i" in h:
                n[0] = lim(a + dx, 0, c - .04)
            if "d" in h:
                n[2] = lim(c + dx, a + .04, 1)
            if "s" in h:
                n[1] = lim(b + dy, 0, d - .04)
            if "n" in h:
                n[3] = lim(d + dy, b + .04, 1)
            k = self._razon()
            if k:
                w = n[2] - n[0] if "i" in h or "d" in h else (n[3] - n[1]) * k
                xd, yd = (c - w if "i" in h else a), None
                w = min(w, c if "i" in h else 1 - a)
                al = w / k
                mx = d if "s" in h else 1 - b
                if al > mx:
                    al, w = mx, mx * k
                xd = c - w if "i" in h else a
                yd = d - al if "s" in h else b
                n = [xd, yd, xd + w, yd + al]
        if self._ok(n):
            self.E["r"] = n
            self.E["rq"] = list(n)
            self.li.update()
            self.t_h.start(350)
            self.t_g.start(900)
            self.sucio = True

    def gira90(self):
        self._pon("rot", (int(self._v("rot")) + 1) & 3)
        r = self.E["r"]
        self.E["r"] = [1 - r[3], r[0], 1 - r[1], r[2]]
        self.E["rq"], self.E["asp"] = None, 0
        self._cabe()
        self._al_dia()
        self.cambio(True)

    def _espejo(self, k):
        self._pon(k, 0 if self._v(k) else 1)
        r = self.E["r"]
        self.E["r"] = [1 - r[2], r[1], 1 - r[0], r[3]] if k == "fh" else [r[0], 1 - r[3], r[2], 1 - r[1]]
        self.E["rq"] = None
        self.cambio(True)

    def _sin_encuadre(self):
        for k in ("gi", "pv", "ph", "rot", "fh", "fv"):
            self.E["a"].pop(k, None)
        self.E.update(r=[0, 0, 1, 1], rq=None, asp=0)
        self._al_dia()
        self.cambio(True)

    # ------------------------------------------------------------ máscaras
    def _masc(self, t):
        if len(self.E["m"]) >= R.MM:
            return self.decir("Ya usas las 8 máscaras")
        a, b, c, d = self.E["r"]
        x, y, h = (a + c) / 2, (b + d) / 2, d - b
        self.E["m"].append([1, x, b + h * .1, x, b + h * .5, .5, 0, -.7] + [0] * 8 if t == 1 else [2, x, y, (c - a) * .28, h * .28, .6, 0, .7] + [0] * 8)
        self._elige_masc(len(self.E["m"]) - 1)
        self.cambio()

    def _elige_masc(self, i):
        self.li.msel = i
        self._modo("mascara" if i >= 0 else None)

    def _p_masc(self):
        vaciar(self.lm)
        ms = self.E["m"] if self.E else []
        self.li.msel = min(self.li.msel, len(ms) - 1)
        for i, m in enumerate(ms):
            f = Fila((lab(("Lineal" if m[0] == 1 else "Radial") + f" {i + 1}"), 1), ib("x", "Quitar máscara", lambda i=i: self._quita_masc(i), d=24, z=13), m=(8, 3, 4, 3), sel=i == self.li.msel)
            f.setCursor(Qt.PointingHandCursor)
            f.clic.connect(lambda i=i: self._elige_masc(-1 if self.li.msel == i else i))
            self.lm.addWidget(f)
        self.lm.addWidget(dim(f"{len(ms)} de 8 en uso"))
        if self.li.modo != "mascara" or self.li.msel < 0:
            return
        m = ms[self.li.msel]

        def aj(n, i, lo, hi, dv=1, k=1, fmt=None):
            fmt = fmt or (lambda x: f"{x:+.0f}" if x else "0")
            return Ajuste(n, lo, hi, m[i] * k, lambda x: (m.__setitem__(i, x / k), self.cambio()), fmt, dv, lo < 0, 96, 52)
        v, _ = sw("Ver la zona en rojo", self.li.ver, lambda x: (setattr(self.li, "ver", x), self.li.revelar()))
        n, _ = sw("Invertir", bool(m[6]), lambda x: (m.__setitem__(6, int(x)), self.cambio()))
        w = caja(V(h2(("Lineal" if m[0] == 1 else "Radial") + f" {self.li.msel + 1}"), v, n, aj("Exposición", 7, -4, 4, 20, fmt="{:+.2f}"), aj("Contraste", 8, -100, 100), aj("Altas luces", 9, -100, 100), aj("Sombras", 10, -100, 100), aj("Temperatura", 11, -100, 100), aj("Matiz", 12, -100, 100), aj("Saturación", 13, -100, 100), aj("Claridad", 14, -100, 100),
                   *([aj("Suavidad", 5, 2, 100, 1, 100, "{:.0f}")] if m[0] == 2 else []), dim("Arrastra los puntos sobre la foto.", wrap=True), pri("Listo", "ok", lambda: self._elige_masc(-1)), None, g=9))
        self.pd.widget(2).setWidget(w)

    def _quita_masc(self, i):
        self.E["m"].pop(i)
        self.li.msel = -1
        self._modo(None)
        self.cambio()

    # ------------------------------------------------------------ preajustes
    def _minis_pre(self):
        """Cada preajuste se ve con tu propia foto."""
        vaciar(self.lp)
        if not self.f:
            return
        self.pw, t = [], [("Original", None)] + [(n, {"a": a, "c": None}) for n, a in R.PREAJUSTES] + [tuple(x) for x in self.d["mios"]]
        for i, (n, x) in enumerate(t):
            p = Portada(n, lado=56, prop=.66, radio=5)
            f = Fila(p, (lab(n, corta=True), 1), m=(5, 4, 5, 4), g=8)
            f.setCursor(Qt.PointingHandCursor)
            f.clic.connect(lambda x=x: self.aplicar_pre(x))
            if i > len(R.PREAJUSTES):
                f.menu.connect(lambda q, k=i - len(R.PREAJUSTES) - 1: menu(self, ("Borrar", "basura", lambda: (self.d["mios"].pop(k), self._guarda(), self._minis_pre()))).exec(q))
            self.lp.addWidget(f)
            self.pw.append(p)
        f, jpg, E = self.f, self.f.jpg, copy.deepcopy(self.E)

        def hace():
            w, h = f.medida(R.aplanar(E, jpg))
            k = 168 / max(w, h)
            base = f.render(R.aplanar({**R.nueva(), "r": E["r"], "a": {q: v for q, v in E["a"].items() if q in R.GEO or q in ("te", "ma")}}, jpg), max(1, round(w * k)), max(1, round(h * k)))[0]
            if base is None:
                return []
            g = R.Foto(rgba=base, hilos=2)
            return [g.render(R.aplanar({**R.nueva(), **({"a": x["a"], "c": x.get("c") or [[]] * 4} if x else {})}, True), base.width(), base.height())[0] for _, x in t]
        ps = self.pw
        tarea(hace, lambda o: [p.poner(pm=QPixmap.fromImage(q)) for p, q in zip(ps, o) if q is not None], None, ps[0])

    def aplicar_pre(self, x):
        g = {k: v for k, v in self.E["a"].items() if k in R.GEO or k in ("te", "ma")}
        self.E["a"] = {**g, **(x["a"] if x else {})}
        self.E["c"] = copy.deepcopy(x.get("c") if x and x.get("c") else [[], [], [], []])
        self._al_dia()
        self.cambio(True)

    def _guarda_pre(self):
        n, ok = QInputDialog.getText(self, "Guardar preajuste", "Nombre:")
        if ok and n.strip():
            self.d["mios"].append([n.strip(), {"a": {k: v for k, v in self.E["a"].items() if k not in R.GEO and k not in ("te", "ma")}, "c": copy.deepcopy(self.E["c"])}])
            self._guarda()
            self._minis_pre()

    # ------------------------------------------------------------ fotos
    def abrir(self):
        x = self.d.get("de") or str(Path.home())
        pat = " ".join(f"*{e} *{e.upper()}" for e in R.EXT)
        self.agregar(abrir_archivos(self, "Abrir fotos", x, f"Fotos ({pat})"))

    def abrir_ruta(self, r):
        self.agregar([r])

    def agregar(self, rs):
        nv = []
        for r in rs:
            nv += sorted(os.path.join(r, n) for n in os.listdir(r) if n.lower().endswith(R.EXT)) if os.path.isdir(r) else [r] if r.lower().endswith(R.EXT) else []
        if not nv:
            return
        self.d["de"] = os.path.dirname(nv[0])
        self.fs += [r for r in nv if r not in self.fs]
        self._tira()
        self.elegir(self.fs.index(nv[0]))

    def elegir(self, i):
        if self.E:
            self._guarda()
        self.i, r = i, self.fs[i]
        for k, p in enumerate(self.minis):
            p.sel = k == i
            p.update()
        self.tira.ensureWidgetVisible(self.minis[i])
        self.pila.setCurrentIndex(1)
        v, self.f, self.E = self.f, None, None
        self.li.im = self.li.ant = None
        self.msg = f"Abriendo {os.path.basename(r)}…"
        self.li.update()
        if v:
            tarea(v.cerrar)

        def ok(f):
            if self.i < 0 or self.i >= len(self.fs) or self.fs[self.i] != r:
                return f.cerrar()
            self.f = f
            self.E = {**R.nueva(), **copy.deepcopy(self.d["ed"].get(r, {}))}
            self.h, self.pos, self.sucio = [json.dumps(self.E)], 0, False
            self.li.z, self.li.mk = 1.0, None
            self.seg_z.poner(0)
            self._modo(None)
            self._al_dia()
            n = f.info
            self.nom.setText(f"{os.path.basename(r)} · {n['w'] * n['h'] / 1e6:.0f} MP")
            self._ficha(n)
            self.decir("Motor de PachiRAW · la foto original no se modifica", "JPG · PNG · TIFF 16 bits")
            self.t_mp.start(10)
            bus.reciente("darkroom", os.path.basename(r), "abrir_ruta", r)

        def mal(e):
            self.msg = f"No se pudo abrir {os.path.basename(r)}: {e}"
            self.li.update()
            self._botones()
        tarea(lambda: R.Foto(r), ok, mal, self)

    def _ficha(self, n):
        if self.f.jpg and self.f.datos.get("exif"):
            try:
                from PIL import Image
                x = Image.Exif()
                x.load(self.f.datos["exif"])
                e = x.get_ifd(0x8769)
                n = {"f": e.get(0x829D), "obt": e.get(0x829A), "iso": e.get(0x8827), "mm": e.get(0x920A), "modelo": x.get(0x0110), "marca": x.get(0x010F), "lente": e.get(0xA434)}
            except Exception:
                pass
        vaciar(self.ex)
        o = float(n.get("obt") or 0)
        ts = [f"f/{float(n['f']):.1f}" if n.get("f") else "", (f"1/{1 / o:.0f}" if o < .3 else f"{o:.1f} s") if o else "", f"ISO {n['iso']}" if n.get("iso") else "", f"{float(n['mm']):.0f} mm" if n.get("mm") else ""]
        for k, t in enumerate([t for t in ts if t] or ["sin datos de la toma"]):
            if k:
                self.ex.addStretch(1)
            self.ex.addWidget(dim(t))
        self.histo.setToolTip(" · ".join(str(n[k]) for k in ("marca", "modelo", "lente") if n.get(k)) + "\nClic: marcar lo quemado en rojo y lo hundido en azul")

    def _tira(self):
        vaciar(self.tl)
        self.minis = []
        for i, r in enumerate(self.fs):
            p = Portada(r, prop=.66, radio=7)
            p.setFixedSize(108, 74)
            p.setCursor(Qt.PointingHandCursor)
            p.setToolTip(r)
            p.sel = i == self.i
            p.clic.connect(lambda i=i: self.elegir(i) if i != self.i else None)
            p.setContextMenuPolicy(Qt.CustomContextMenu)
            p.customContextMenuRequested.connect(lambda q, p=p, i=i: menu(self, ("Pegar ajustes", "copiar", (lambda: self.pegar(i)) if self.copia else None), ("Quitar los ajustes", "deshacer", lambda: self._limpia(i)), ("Mostrar en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", self.fs[i])), None, ("Quitar de la tira", "x", lambda: self._quita(i)), ("Vaciar la tira", "basura", self._vacia)).exec(p.mapToGlobal(q)))
            self.minis.append(p)
            self.tl.addWidget(p)
            self._mini(i)
        self.tl.addWidget(ib("mas", "Añadir fotos", self.abrir, "sec", 42))
        self.tl.addStretch(1)
        self.pie.setVisible(bool(self.fs))
        self.pila.setCurrentIndex(1 if self.fs else 0)
        self._botones()

    def _mini(self, i):
        r, p, E = self.fs[i], self.minis[i], copy.deepcopy(self.d["ed"].get(self.fs[i]))

        def f():
            q = R.miniatura(r, 256)
            if E:  # con los ajustes puestos, sobre la miniatura
                g = R.Foto(rgba=q, hilos=1)
                x = R.aplanar({**R.nueva(), **E, "a": {k: v for k, v in E["a"].items() if k not in ("te", "ma", "ev") or r.lower().endswith(foto.EXT)}}, True)
                w, h = g.medida(x)
                q = g.render(x, w, h)[0] or q
            return q
        tarea(f, lambda q: p.poner(pm=QPixmap.fromImage(q)), None, p)

    def _quita(self, i):
        self._guarda()
        self.fs.pop(i)
        self.E, self.i = None, -1
        self._tira()
        if self.fs:
            self.elegir(min(i, len(self.fs) - 1))
        else:
            self._vacia()

    def _vacia(self):
        self._guarda()
        self.fs, self.i, self.E = [], -1, None
        if self.f:
            self.f.cerrar()
        self.f = None
        self.li.im = None
        self._tira()
        self._guarda()

    def copiar(self):
        self.copia = self._para_pegar(self.E)
        self.decir("Ajustes copiados. Pégalos con clic derecho en otra foto de la tira.")

    def _para_pegar(self, E):
        return copy.deepcopy({"a": {k: v for k, v in E["a"].items() if k not in R.GEO}, "c": E["c"], "m": E["m"]})

    def pegar(self, i, c=None):
        c = copy.deepcopy(c or self.copia)
        r = self.fs[i]
        v = self.E if i == self.i else {**R.nueva(), **self.d["ed"].get(r, {})}
        v["a"] = {**{k: x for k, x in v["a"].items() if k in R.GEO}, **c["a"]}
        v["c"], v["m"] = c["c"], c["m"]
        if i == self.i:
            self._al_dia()
            self.cambio(True)
        else:
            self.d["ed"][r] = v
            self._mini(i)
        self.t_g.start(300)

    def _limpia(self, i):
        if i == self.i:
            self.E = R.nueva()
            self._al_dia()
            self.cambio(True)
        else:
            self.d["ed"].pop(self.fs[i], None)
            self._mini(i)
        self.t_g.start(300)

    def lote(self):
        n = len(self.fs) - 1
        if confirma(self, "Aplicar al lote", f"Los ajustes de esta foto reemplazan los de las otras {n}. Su encuadre se conserva.", "Aplicar"):
            c = self._para_pegar(self.E)
            for i in range(len(self.fs)):
                if i != self.i:
                    self.pegar(i, c)
            self.decir(f"Ajustes puestos en {n} fotos")

    # ------------------------------------------------------------ exportar
    def exportar(self):
        self._guarda()
        o = self.d["exp"]
        o["dir"] = o["dir"] or str(Path(self.fs[self.i]).parent / "Reveladas")
        d = QDialog(self)
        d.setWindowTitle("Exportar")
        d.setMinimumWidth(460)
        ls = [0, 4096, 2048, 1350, 1080]
        q = Ajuste("Calidad", 60, 100, o["q"], lambda v: o.update(q=int(v)), "{:.0f} %", ancho=110)
        f = Seg(["JPG", "PNG", "TIFF 16 bits"], lambda i: (o.update(f=i), q.setEnabled(i == 0)), o["f"], llena=True)
        q.setEnabled(o["f"] == 0)
        l = Seg(["Completo", "4096", "2048", "1350", "1080"], lambda i: o.update(l=ls[i]), ls.index(o["l"]), llena=True)
        b = btn(o["dir"], "archivos", lambda: self._dir(b))
        lu, _ = sw("Quitar la ubicación", o["lugar"], lambda v: o.update(lugar=v))
        mk, s = sw("Poner mi marca de agua", self.d["marca"], self._mk)
        s.toggled.connect(lambda v: self.s_mk.setChecked(v))
        n = len(self.fs)
        cu = Seg(["Esta foto", f"Las {n} de la tira"], llena=True)
        d.setLayout(V(h2("Formato"), f, h2("Lado mayor en píxeles"), l, q, h2("Guardar en"), b, lu, mk, *([h2("Cuáles"), cu] if n > 1 else []), 6, H(None, btn("Cancelar", None, d.reject), pri("Exportar", "baja", d.accept)), g=10, m=(22, 18, 22, 18)))
        if d.exec():
            self._guarda()
            self.revelar_a(self.fs if n > 1 and cu.i else [self.fs[self.i]])

    def _dir(self, b):
        c = elegir_carpeta(self, "Guardar en", self.d["exp"]["dir"])
        if c:
            self.d["exp"]["dir"] = c
            b.setText(c)

    def revelar_a(self, rs):
        if self.ocupado:
            return
        self.ocupado, o, ed, mk = True, dict(self.d["exp"]), copy.deepcopy(self.d["ed"]), dict(self.marca) if self.d["marca"] else None
        actual, t0 = (self.fs[self.i], self.f), time.time()
        self.b_ex.setEnabled(False)

        def f():
            os.makedirs(o["dir"], exist_ok=True)
            hechas, mal = [], []
            for k, r in enumerate(rs):
                self.estado.emit(f"Revelando {k + 1} de {len(rs)}: {os.path.basename(r)}")
                try:
                    F = actual[1] if r == actual[0] else R.Foto(r)
                    p = R.aplanar({**R.nueva(), **ed.get(r, {})}, F.jpg)
                    w, h = F.medida(p)
                    if o["l"] and max(w, h) > o["l"]:
                        w, h = round(w * o["l"] / max(w, h)), round(h * o["l"] / max(w, h))
                    b, e, n = os.path.join(o["dir"], os.path.splitext(os.path.basename(r))[0]), (".jpg", ".png", ".tif")[o["f"]], 2
                    s = b + e
                    while os.path.exists(s):
                        s, n = f"{b} ({n}){e}", n + 1
                    if o["f"] == 2:
                        m = None
                        xy = []
                        if mk:
                            m = QImage(w, h, QImage.Format_RGBA8888_Premultiplied)
                            m.fill(0)
                            foto.marcar(m, mk)
                            xy = [(0, 0)]
                        F.tiff(p, s, w, h, m, xy)
                    else:
                        q = F.render(p, w, h)[0].convertToFormat(QImage.Format_ARGB32_Premultiplied)
                        if mk:
                            foto.marcar(q, mk)
                        foto.guardar(q, s, F.datos if F.jpg else {"exif": F.exif()}, o["q"], o["lugar"])
                    if F is not actual[1]:
                        F.cerrar()
                    hechas.append(s)
                except Exception as x:
                    mal.append(f"{os.path.basename(r)}: {x}")
            return hechas, mal

        def fin(x):
            self.ocupado = False
            self._botones()
            self.hechas = x[0]
            self.decir(f"{len(x[0])} foto{'s' if len(x[0]) != 1 else ''} en {time.time() - t0:.1f} s · {o['dir']}" + (f" · no se pudo: {'; '.join(x[1])}" if x[1] else ""))
        tarea(f, fin, lambda e: fin(([], [str(e)])), self)

    # ------------------------------------------------------------ eventos
    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.izq.setVisible(self.width() > 860)
        self.b_lo.setVisible(self.width() > 760)
        self.b_co.setVisible(self.width() > 900)

    def keyPressEvent(self, e):
        if self.f and e.modifiers() & Qt.ControlModifier and e.key() == Qt.Key_Z:
            return self.salta(1 if e.modifiers() & Qt.ShiftModifier else -1)
        if self.f and e.modifiers() & Qt.ControlModifier and e.key() == Qt.Key_E:
            return self.exportar()
        if e.key() == Qt.Key_Escape and self.li.modo:
            return self._modo(None)
        super().keyPressEvent(e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.agregar([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def closeEvent(self, e):
        self._guarda()
        self.li.vivo = False
        self.li.ev.set()
        super().closeEvent(e)
