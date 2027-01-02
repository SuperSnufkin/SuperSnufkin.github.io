"""PachiCut: piezas de la interfaz. Motor en otro proceso, vista previa, rueda y curva de color, opciones con imagen."""
import json
import math
import os
import struct
import sys
import tempfile

from PySide6.QtCore import QObject, QPointF, QProcess, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QConicalGradient, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QColorDialog, QFrame, QSizePolicy, QWidget

from core import cutmotor, theme
from core.cutmodelo import COLORES, Texto, curva, curva_de_color, de_rueda, largo, lim, pose_en
from core.cuttexto import medida
from core.paths import memoria
from core.ui import H, Icono, V, lab


class Maquina(QObject):
    """La vista previa, el taller y los trabajos largos, cada uno en su proceso."""
    evento = Signal(dict)
    cuadro = Signal()

    def __init__(self, padre):
        super().__init__(padre)
        self.v = self.t = self.m = None
        self.trab, self.cola, self.listas = {}, [], False

    def enciende(self):
        if self.v:
            return
        self.f, self.m = memoria("cut", cutmotor.TAM)
        self.v, self.t, self.fallas = self._proc("vista", self.f), self._proc("taller"), 0

    def _proc(self, *a, mod=cutmotor, fin=None):
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.ForwardedErrorChannel if os.environ.get("PACHI_JS") else QProcess.SeparateChannels)
        p.err = b""
        p.readyReadStandardOutput.connect(lambda: self._lee(p))
        p.readyReadStandardError.connect(lambda: setattr(p, "err", (p.err + bytes(p.readAllStandardError()))[-3000:]))
        p.finished.connect(lambda c, s: self._fin(p, c, fin))
        p.start(sys.executable, ["-E", "-s", "-W", "ignore", mod.__file__, *a])
        return p

    def _lee(self, p):
        c = False
        while p.canReadLine():
            try:
                d = json.loads(bytes(p.readLine()))
            except ValueError:
                continue
            if "c" in d:
                c = True
            else:
                self.evento.emit(d)
        if c:
            self.cuadro.emit()

    def _fin(self, p, c, fin):
        if p is self.v:  # el motor murió (un archivo raro, la tarjeta de video): se levanta otra vez
            self.fallas += 1
            self.v = self._proc("vista", self.f) if self.fallas < 4 else None
            self.evento.emit(dict(ev="motor", ok=bool(self.v), t=p.err.decode(errors="replace").strip().split("\n")[-1]))
        elif p is self.t:
            self.t = self._proc("taller")
        elif fin:
            fin(c)
        p.deleteLater()

    def vista(self, *a):
        self.v and self.v.write((json.dumps(a) + "\n").encode())

    def taller(self, *a):
        self.t and self.t.write((json.dumps(a) + "\n").encode())

    def imagen(self):
        n, w, h, k, pos, toca = struct.unpack_from(cutmotor.FMT, self.m, 0)
        if not w:
            return None, 0, False
        i = cutmotor.CAB + k * cutmotor.TOPE
        return QImage(self.m[i:i + w * h * 4], w, h, w * 4, QImage.Format_RGBX8888), pos, bool(toca)

    def trabajo(self, que, job, mod=cutmotor):
        """Exportar o transcribir. Con el mismo nombre, el anterior se cancela."""
        self.cancela(que)
        f, r = tempfile.mkstemp(suffix=".json", prefix="pachi-")
        with os.fdopen(f, "w") as g:
            json.dump(job, g)

        def fin(c):
            os.path.exists(r) and os.unlink(r)
            if self.trab.pop(que, None) and c:
                self.evento.emit(dict(ev={"exporta": "expfin", "voz": "subsfin"}[que], error="El proceso se cerró antes de terminar. ¿Hay memoria y espacio suficientes?"))
        self.trab[que] = self._proc(*([que] if mod is cutmotor else []), r, mod=mod, fin=fin)

    def cancela(self, que):
        p = self.trab.pop(que, None)
        if p:
            p.blockSignals(True)
            p.kill()
            p.waitForFinished(1000)
            return True

    def ligera(self, src):
        """Copias ligeras, una a la vez."""
        if src not in self.cola and not os.path.exists(cutmotor.ruta_ligera(src)):
            self.cola.append(src)
            len(self.cola) == 1 and self._sig()

    def _sig(self):
        if self.cola:
            def fin(c):
                self.trab.pop("ligera", None)
                self.cola and self.cola.pop(0)
                self._sig()
            self.trab["ligera"] = self._proc("ligera", self.cola[0], fin=fin)

    def apaga(self):
        self.cola = []
        v, t, self.v, self.t = self.v, self.t, None, None
        for q in list(self.trab):
            self.cancela(q)
        for p in (v, t):
            if p:
                p.write(b'["fin"]\n')
                p.waitForBytesWritten(200)
                if not p.waitForFinished(1500):
                    p.kill()
                    p.waitForFinished(500)
        if self.m:
            self.m.close()
            self.m = None
            os.path.exists(self.f) and os.unlink(self.f)


class Lienzo(QWidget):
    """Vista previa. Lo elegido se mueve, se agranda y se gira con el ratón."""
    talla = Signal(int, int)

    def __init__(self, ed):
        super().__init__()
        self.ed, self.im, self.g, self.asp = ed, None, None, 16 / 9
        self.setMinimumSize(220, 130)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.tm = QTimer(self, singleShot=True, interval=60, timeout=self._avisa)

    def _avisa(self):
        r, d = self.marco(), self.devicePixelRatioF()
        self.talla.emit(round(r.width() * d), round(r.height() * d))

    def resizeEvent(self, e):
        self.tm.start()

    def marco(self):
        m = 0 if self.isWindow() else 10
        W, H = self.width() - 2 * m, self.height() - 2 * m
        w = min(W, H * self.asp)
        return QRectF((self.width() - w) / 2, (self.height() - w / self.asp) / 2, w, w / self.asp)

    def caja(self, k, o):
        """Centro, tamaño y giro en píxeles de la vista."""
        e, M = self.ed.e, self.marco()
        W, H = M.width(), M.height()
        if k in ("text", "sub"):
            s = e.p["subs"]["style"] if k == "sub" else o
            x = Texto(o, s, e.texto_sub(o) if k == "sub" else None)
            w, h = medida(x, W, H)
            return M.center().x() + x.x * W, M.center().y() + x.y * H, w, h, x.giro
        p, q, c = pose_en(o, self.ed.t - e.inicio(k, o)), e.p["media"].get(o["src"], {}), o.get("crop") or [0, 0, 0, 0]
        w, h = q.get("w") or 16, q.get("h") or 9
        if (o.get("q") or 0) % 2:
            w, h = h, w
        w, h = w * (1 - c[0] - c[2]), h * (1 - c[1] - c[3])
        z = (max if k == "clip" and o.get("fit") == "fill" else min)(W / w, H / h) * p["s"]
        return M.center().x() + p["x"] * W, M.center().y() + p["y"] * H, w * z, h * z, p["r"]

    def _elegido(self):
        ed = self.ed
        o = ed.e and ed.e.busca(ed.sel)
        if not o or ed.toca or ed.sel[0] in ("audio", "fx"):
            return None
        k = ed.sel[0]
        s = ed.e.inicio(k, o)
        return (k, o) if s - 1 <= ed.t <= s + largo(k, o) + 1 else None

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.fillRect(self.rect(), Qt.black if self.isWindow() else QColor(t["bg"]))
        M = self.marco()
        p.fillRect(M, Qt.black)
        if self.im:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(M, self.im)
        q = self._elegido()
        if not q:
            return
        x, y, w, h, r = self.caja(*q)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(x, y)
        p.rotate(r)
        p.setPen(QPen(QColor(t["ac"]), 1.6))
        b = QRectF(-w / 2, -h / 2, w, h)
        p.drawRect(b)
        p.setBrush(QColor(t["ac"]))
        p.setPen(QPen(QColor(t["bg"]), 1.5))
        for c in (b.topLeft(), b.topRight(), b.bottomLeft(), b.bottomRight()):
            p.drawEllipse(c, 5.5, 5.5)
        p.setPen(QPen(QColor(t["ac"]), 1.6))
        d = self._asa((x, y, w, h, r))
        p.drawLine(QPointF(0, -h / 2), QPointF(0, -h / 2 + d))
        p.drawEllipse(QPointF(0, -h / 2 + d), 5, 5)
        if self.g and self.g.get("guia"):
            p.resetTransform()
            p.setPen(QPen(QColor(t["warm"]), 1.2, Qt.DashLine))
            for i, v in enumerate(self.g["guia"]):
                if v:
                    p.drawLine(QPointF(M.center().x(), M.y()), QPointF(M.center().x(), M.bottom())) if i == 0 else p.drawLine(QPointF(M.x(), M.center().y()), QPointF(M.right(), M.center().y()))

    def _asa(self, c):
        """El punto para girar va arriba del marco, o adentro si arriba no cabe."""
        return -22 if c[1] - c[3] / 2 > 30 else 22

    def _local(self, q, c):
        x, y, w, h, r = c
        a = math.radians(-r)
        dx, dy = q.x() - x, q.y() - y
        return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)

    def _parte(self, q):
        s = self._elegido()
        if s:
            c = self.caja(*s)
            u, v = self._local(q, c)
            w, h = c[2] / 2, c[3] / 2
            if math.hypot(u, v + h - self._asa(c)) < 11:
                return "gira"
            if abs(abs(u) - w) < 10 and abs(abs(v) - h) < 10:
                return "talla"
        return None

    def _bajo(self, q):
        e, t = self.ed.e, self.ed.t
        for k in ("text", "sub", "over"):
            for o in reversed(e.lista(k)):
                if o["start"] <= t < o["start"] + largo(k, o):
                    c = self.caja(k, o)
                    u, v = self._local(q, c)
                    if abs(u) < c[2] / 2 + 6 and abs(v) < c[3] / 2 + 6:
                        return k, o["id"]
        i = e.clip_en(t)
        return ("clip", e.p["clips"][i]["id"]) if i >= 0 else None

    def _lee(self, k, o):
        if k in ("text", "sub"):
            s = self.ed.e.p["subs"]["style"] if k == "sub" else o
            return dict(x=s.get("x") or 0, y=s.get("y") or 0, r=s.get("r") or 0, s=s.get("size", 54))
        return pose_en(o, self.ed.t - self.ed.e.inicio(k, o))

    def _pon(self, k, o, **n):
        if k in ("text", "sub"):
            s = self.ed.e.p["subs"]["style"] if k == "sub" else o
            if "s" in n:
                n["size"] = lim(round(n.pop("s")), 8, 400)
            s.update(n)
        else:
            if "s" in n:
                n["s"] = lim(n["s"], .05, 8)
            self.ed.e.pon_pose(k, o, self.ed.t, **n)
        self.ed.vivo()

    def mousePressEvent(self, e):
        if not self.ed.e or e.button() not in (Qt.LeftButton, Qt.RightButton):
            return
        if self.ed.toca:
            return self.ed.pausa()
        q = e.position()
        m = self._parte(q)
        if not m:
            b = self._bajo(q)
            if b and b != self.ed.sel and not (b[0] == "clip" and self.ed.sel and self.ed.sel[0] == "sub"):
                self.ed.elige(b)
        s = self._elegido()
        if e.button() == Qt.RightButton:
            return s and self.ed.menu_de(*s, e.globalPosition().toPoint())
        if s:
            self.g = dict(m=m or "mueve", q=q, s=s, p=self._lee(*s), c=self.caja(*s))

    def mouseMoveEvent(self, e):
        q, g = e.position(), self.g
        if not g:
            m = self._parte(q) if self.ed.e else None
            return self.setCursor({"gira": Qt.CrossCursor, "talla": Qt.SizeFDiagCursor}.get(m, Qt.ArrowCursor))
        if not g.get("on") and (q - g["q"]).manhattanLength() < 4:
            return
        g["on"] = True
        M, c, p = self.marco(), QPointF(g["c"][0], g["c"][1]), g["p"]
        if g["m"] == "mueve":
            x, y = p["x"] + (q.x() - g["q"].x()) / M.width(), p["y"] + (q.y() - g["q"].y()) / M.height()
            g["guia"] = [abs(x) < .012, abs(y) < .015]
            self._pon(*g["s"], x=0 if g["guia"][0] else x, y=0 if g["guia"][1] else y)
        elif g["m"] == "talla":
            a, b = g["q"] - c, q - c
            self._pon(*g["s"], s=p["s"] * max(.05, math.hypot(b.x(), b.y()) / max(4, math.hypot(a.x(), a.y()))))
        else:
            r = math.degrees(math.atan2(q.x() - c.x(), c.y() - q.y()))
            for z in (-180, -90, 0, 90, 180):
                r = z if abs(r - z) < 4 else r
            self._pon(*g["s"], r=round(r, 1))

    def mouseReleaseEvent(self, e):
        g, self.g = self.g, None
        if g and g.get("on"):
            self.ed.hecho()
            self.ed.panel()

    def mouseDoubleClickEvent(self, e):
        self.ed.abre_ajustes() if self._elegido() and not self.isWindow() else self.ed.completa()

    def wheelEvent(self, e):
        s = self._elegido()
        if s and e.modifiers() & Qt.ControlModifier:
            self._pon(*s, s=self._lee(*s)["s"] * 1.0012 ** e.angleDelta().y())
            self.ed.luego()
        elif self.ed.e:
            self.ed.ir(self.ed.t - (1 if e.angleDelta().y() > 0 else -1) * 1000 / self.ed.e.p["fps"])


class Opcion(QFrame):
    """Una opción con su imagen de muestra."""
    clic = Signal()

    def __init__(self, nombre, icono=None, sel=False, alto=52):
        super().__init__()
        self.pm, self.sel, self.ico, self.alto, self.n = None, sel, icono, alto, nombre
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAccessibleName(nombre)
        self.setMinimumHeight(alto + 22)
        self.setToolTip(nombre)

    def sizeHint(self):
        return QSize(84, self.alto + 22)

    minimumSizeHint = sizeHint

    def pon(self, b64):
        if b64:
            from PySide6.QtCore import QByteArray
            p = QPixmap()
            p.loadFromData(QByteArray.fromBase64(b64.encode()))
            self.pm = p
            self.update()

    def marca(self, s):
        self.sel = s
        self.update()

    def paintEvent(self, e):
        from core import icons
        p, t = QPainter(self), theme.current()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(1, 1, self.width() - 2, self.alto - 2)
        c = QPainterPath()
        c.addRoundedRect(r, 7, 7)
        p.fillPath(c, QColor(t["up"]))
        if self.pm:
            p.save()
            p.setClipPath(c)
            k = max(r.width() / self.pm.width(), r.height() / self.pm.height())
            w, h = self.pm.width() * k, self.pm.height() * k
            p.drawPixmap(QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h), self.pm, QRectF(self.pm.rect()))
            p.restore()
        elif self.ico:
            i = icons.pixmap(self.ico, t["ac"] if self.sel else t["dim"], 20)
            p.drawPixmap(QPointF(r.center().x() - 10, r.center().y() - 10), i)
        if self.sel or self.hasFocus():
            p.setPen(QPen(QColor(t["ac"]), 2.2 if self.sel else 1))
            p.drawPath(c)
        p.setPen(QColor(t["ac"] if self.sel else t["ink"]))
        f = self.font()
        f.setPixelSize(11)
        p.setFont(f)
        p.drawText(QRectF(0, self.alto + 2, self.width(), 18), Qt.AlignHCenter | Qt.AlignTop, p.fontMetrics().elidedText(self.n, Qt.ElideRight, self.width()))

    def mouseReleaseEvent(self, e):
        if self.rect().contains(e.position().toPoint()) and e.button() == Qt.LeftButton:
            self.clic.emit()

    def keyPressEvent(self, e):
        self.clic.emit() if e.key() in (Qt.Key_Return, Qt.Key_Space) else super().keyPressEvent(e)


class Letra(Opcion):
    """Opción que muestra una tipografía."""

    def __init__(self, nombre, archivo, sel):
        super().__init__(nombre, None, sel, 44)
        self.a = archivo

    def paintEvent(self, e):
        from core.cuttexto import letra
        super().paintEvent(e)
        p, t = QPainter(self), theme.current()
        f = letra(self.a, 24)
        f.setPixelSize(24)
        p.setFont(f)
        p.setPen(QColor(t["ac"] if self.sel else t["ink"]))
        p.drawText(QRectF(0, 0, self.width(), self.alto), Qt.AlignCenter, "Ag")


class Muestras(QWidget):
    """Fila de colores; el último abre el selector completo."""
    cambio = Signal(str)

    def __init__(self, v, cb, nada=False):
        super().__init__()
        self.v, self.l = (v or "").lower(), ([""] if nada else []) + COLORES
        if self.v and self.v not in self.l:
            self.l = self.l + [self.v]
        self.setFixedHeight(64)
        self.setCursor(Qt.PointingHandCursor)
        self.cambio.connect(cb)

    def _r(self, i):
        n = max(1, (self.width() + 4) // 32)
        return QRectF(i % n * 32 + 1, i // n * 32 + 1, 26, 26)

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.setRenderHint(QPainter.Antialiasing)
        for i, c in enumerate(self.l + ["+"]):
            r = self._r(i)
            p.setPen(QPen(QColor(t["ac"]), 2.4) if c == self.v else QPen(QColor(t["line"]), 1))
            if c == "+":
                g = QConicalGradient(r.center(), 0)
                for k in range(7):
                    g.setColorAt(k / 6, QColor.fromHsvF(k / 6 % 1, .8, 1))
                p.setBrush(g)
            else:
                p.setBrush(QColor(c or t["bg"]))
            p.drawEllipse(r)
            if not c:
                p.setPen(QPen(QColor(t["danger"]), 2))
                p.drawLine(r.topRight() + QPointF(-5, 5), r.bottomLeft() + QPointF(5, -5))

    def mousePressEvent(self, e):
        for i, c in enumerate(self.l + ["+"]):
            if self._r(i).contains(e.position()):
                if c == "+":
                    q = QColorDialog.getColor(QColor(self.v or "#ffffff"), self, "Elegir color")
                    if not q.isValid():
                        return
                    c = q.name()
                    self.l += [c] if c not in self.l else []
                self.v = c
                self.update()
                return self.cambio.emit(c)


class Rueda(QWidget):
    """Rueda de color de sombras, medios o luces. Doble clic la centra."""
    cambio = Signal()

    def __init__(self, v):
        super().__init__()
        self.v = v
        p = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        p.setHeightForWidth(True)
        self.setSizePolicy(p)
        self.setMinimumSize(70, 70)

    def heightForWidth(self, w):
        return w

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.setRenderHint(QPainter.Antialiasing)
        d = min(self.width(), self.height()) - 4
        r = QRectF((self.width() - d) / 2, 2, d, d)
        g = QConicalGradient(r.center(), 0)
        for k in range(13):  # rojo a la derecha y verde abajo, como mueve los colores
            g.setColorAt(k / 12, QColor.fromHsvF((1 - k / 12) % 1, .62, .95))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(r)
        p.setBrush(QColor(t["up"]))
        p.drawEllipse(r.adjusted(6, 6, -6, -6))
        p.setPen(QPen(QColor(t["line"]), 1))
        p.drawLine(QPointF(r.center().x(), r.y() + 10), QPointF(r.center().x(), r.bottom() - 10))
        p.drawLine(QPointF(r.x() + 10, r.center().y()), QPointF(r.right() - 10, r.center().y()))
        x, y = curva_de_color(self.v)
        p.setPen(QPen(QColor(t["ink"]), 2.4))
        p.setBrush(QColor(t["bg"]))
        p.drawEllipse(r.center() + QPointF(x * d, y * d), 6, 6)

    def _m(self, e):
        d = min(self.width(), self.height()) - 4
        self.v[:3] = de_rueda((e.position().x() - self.width() / 2) / d, (e.position().y() - 2 - d / 2) / d)
        self.update()
        self.cambio.emit()

    mousePressEvent = mouseMoveEvent = _m

    def mouseDoubleClickEvent(self, e):
        self.v[:3] = [0, 0, 0]
        self.update()
        self.cambio.emit()


class Curva(QWidget):
    """Curva de tono: clic agrega un punto; arrastrarlo fuera lo quita."""
    cambio = Signal()

    def __init__(self, cs):
        super().__init__()
        self.cs, self.c, self.i = cs, 0, -1
        self.setFixedHeight(210)

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor(t["bg"]))
        p.setPen(QPen(QColor(t["line"]), 1))
        for i in range(1, 4):
            p.drawLine(W * i // 4, 0, W * i // 4, H)
            p.drawLine(0, H * i // 4, W, H * i // 4)
        for k in [*[k for k in range(4) if k != self.c and self.cs[k]], self.c]:
            c = QColor([t["ink"], "#ff6a5a", "#5fd67a", "#6aa5ff"][k])
            c.setAlpha(255 if k == self.c else 90)
            f, q = curva(self.cs[k]), QPainterPath()
            for i in range(65):
                x, y = W * i / 64, H - H * f(i / 64)
                q.lineTo(x, y) if i else q.moveTo(x, y)
            p.setPen(QPen(c, 2.4))
            p.setBrush(Qt.NoBrush)
            p.drawPath(q)
        v = self.cs[self.c] or [0, 0, 1, 1]
        p.setPen(QPen(QColor(t["bg"]), 1.5))
        p.setBrush(QColor(t["ink"]))
        for x, y in zip(v[::2], v[1::2]):
            p.drawEllipse(QPointF(lim(W * x, 7, W - 7), lim(H - H * y, 7, H - 7)), 6, 6)

    def mousePressEvent(self, e):
        a, q = e.position().x() / self.width(), 1 - e.position().y() / self.height()
        v = list(self.cs[self.c] or [0, 0, 1, 1])
        d = [(math.hypot(v[k] - a, v[k + 1] - q), k) for k in range(0, len(v), 2)]
        m, self.i = min(d)
        if m > .07:
            self.i = next((k for k in range(0, len(v), 2) if v[k] >= a), len(v))
            v[self.i:self.i] = [lim(a, 0, 1), lim(q, 0, 1)]
        self.cs[self.c] = v
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        v, i = self.cs[self.c], self.i
        if i < 0 or not v or not e.buttons():
            return
        a, q = e.position().x() / self.width(), 1 - e.position().y() / self.height()
        if (q < -.2 or q > 1.2) and 0 < i < len(v) - 2:
            del v[i:i + 2]
            self.i = -1
        else:
            v[i] = lim(a, v[i - 2] + .02 if i else 0, v[i + 2] - .02 if i < len(v) - 2 else 1)
            v[i + 1] = lim(q, 0, 1)
        self.update()
        self.cambio.emit()

    def mouseReleaseEvent(self, e):
        self.i = -1


class Herr(QFrame):
    """Botón de herramienta: icono arriba, nombre abajo."""
    clic = Signal()

    def __init__(self, nombre, icono):
        super().__init__()
        self.on = None
        self.i, self.l = Icono(icono, 19), lab(nombre, z=-4, corta=True)
        for w in (self.i, self.l):
            w.setAlignment(Qt.AlignCenter)
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setLayout(V(H(None, self.i, None), self.l, g=3, m=(0, 7, 0, 6)))
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setAccessibleName(nombre)

    def marca(self, s):
        if s != self.on:
            self.on = s
            self.i.poner(color="on" if s else "ac")
            self.l.setStyleSheet(f"color: {theme.current()['on' if s else 'ink']}; background: transparent;")
            self.update()

    def paintEvent(self, e):
        if self.on or self.underMouse() or self.hasFocus():
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(theme.color("ac" if self.on else "up"))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)

    def enterEvent(self, e):
        self.update()

    leaveEvent = enterEvent

    def mouseReleaseEvent(self, e):
        self.clic.emit()

    def keyPressEvent(self, e):
        self.clic.emit() if e.key() in (Qt.Key_Return, Qt.Key_Space) else super().keyPressEvent(e)


def fila(*ws):
    return H(*[(w, 1) for w in ws], g=6)
