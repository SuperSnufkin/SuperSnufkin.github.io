"""Piezas de interfaz de PachiMicroOS 4. Todas las apps se arman con ellas."""
import math
import random
import time
import traceback
import weakref

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QRunnable, QSize, Qt, QThreadPool, Signal, Slot
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSlider, QVBoxLayout, QWidget)

from core import icons, theme

T = theme.current
_iconados = weakref.WeakSet()


def _refrescar(*_):
    for w in list(_iconados):
        try:
            w._pintar_icono()
        except RuntimeError:
            pass


theme.manager.changed.connect(_refrescar)


# ------------------------------------------------------------------ disposición
def _poner(lay, cosas):
    for c in cosas:
        if c is None:
            lay.addStretch(1)
        elif isinstance(c, (int, float)) and not isinstance(c, bool):
            lay.addSpacing(int(c))
        elif isinstance(c, tuple):
            (lay.addWidget if isinstance(c[0], QWidget) else lay.addLayout)(c[0], c[1])
        elif isinstance(c, QWidget):
            lay.addWidget(c)
        else:
            lay.addLayout(c)
    return lay


def V(*cosas, g=8, m=(0, 0, 0, 0)):
    """Columna. None es espacio flexible, un número es espacio fijo y (cosa, n) reparte el sobrante."""
    lay = QVBoxLayout()
    lay.setSpacing(g)
    lay.setContentsMargins(*m)
    return _poner(lay, cosas)


def H(*cosas, g=8, m=(0, 0, 0, 0)):
    lay = QHBoxLayout()
    lay.setSpacing(g)
    lay.setContentsMargins(*m)
    return _poner(lay, cosas)


def caja(lay, fondo=None, ancho=None, role=None):
    w = QFrame()
    w.setLayout(lay)
    if fondo:
        w.setProperty("fondo", fondo)
        w.setAttribute(Qt.WA_StyledBackground)
    if role:
        w.setProperty("role", role)
    if ancho:
        w.setFixedWidth(ancho)
    return w


def card(*cosas, g=8, m=(16, 14, 16, 14)):
    return caja(V(*cosas, g=g, m=m), role="card")


def scroll(w, horizontal=False):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setFrameShape(QFrame.NoFrame)
    if not horizontal:
        s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    s.setWidget(w if isinstance(w, QWidget) else caja(w))
    return s


def vaciar(lay):
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():
            vaciar(it.layout())


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


def rol(w, r):
    w.setProperty("role", r)
    repolish(w)
    return w


# ------------------------------------------------------------------ texto
class Etiqueta(QLabel):
    """QLabel con tamaño y peso relativos al ajuste de letra, que recorta con puntos suspensivos."""

    def __init__(self, texto="", role=None, wrap=False, z=0, w=None, corta=False, fam=None):
        super().__init__()
        self._z, self._w, self._corta, self._todo, self._fam = z, w, corta, str(texto), fam
        if role:
            self.setProperty("role", role)
        self.setWordWrap(wrap)
        self.setTextFormat(Qt.PlainText if corta else Qt.AutoText)
        if corta:
            self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            self.setMinimumWidth(20)
        self._pintar_icono()
        if z or w or fam:
            _iconados.add(self)
        self.setText(texto)

    def _pintar_icono(self):
        if self._z or self._w or self._fam:
            s = f"font-size: {theme.font_size() + self._z}px;"
            if self._w:
                s += f" font-weight: {self._w};"
            if self._fam:
                s += f" font-family: '{self._fam}';"
            self.setStyleSheet(f"QLabel {{ {s} }}")

    def setText(self, t):
        self._todo = str(t)
        if self._corta:
            self._recortar()
        else:
            super().setText(self._todo)

    def texto(self):
        return self._todo

    def _recortar(self):
        t = self.fontMetrics().elidedText(self._todo, Qt.ElideRight, max(self.width(), 20))
        if t != super().text():
            super().setText(t)
        self.setToolTip(self._todo if t != self._todo else "")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._corta:
            self._recortar()

    def changeEvent(self, e):
        super().changeEvent(e)
        if self._corta and e.type() == QEvent.FontChange:
            self._recortar()


lab = Etiqueta


def dim(t="", **k):
    return Etiqueta(t, "dim", **k)


def h2(t):
    return Etiqueta(t, "h2")


class Icono(QLabel):
    def __init__(self, nombre, z=18, color="ac"):
        super().__init__()
        self._n, self._tam, self._c = nombre, z, color
        self.setFixedSize(z, z)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        _iconados.add(self)
        self._pintar_icono()

    def poner(self, nombre=None, color=None):
        self._n, self._c = nombre or self._n, color or self._c
        self._pintar_icono()

    def _pintar_icono(self):
        c = self._c if self._c.startswith("#") else T()[self._c]
        self.setPixmap(icons.pixmap(self._n, c, self._tam))


# ------------------------------------------------------------------ botones
class Boton(QPushButton):
    def __init__(self, texto="", icono=None, kind="sec", cb=None, tip=None, z=16, check=False, color=None):
        super().__init__(texto)
        self._n, self._k, self._tam, self._col = icono, kind, z, color
        self.setProperty("kind", kind)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(check)
        if tip:
            self.setToolTip(tip)
        self.setAccessibleName(tip or texto)
        if icono:
            self.setIconSize(QSize(z, z))
            _iconados.add(self)
            if check:
                self.toggled.connect(self._pintar_icono)
            self._pintar_icono()
        if not texto:
            self.setProperty("icono", "true")
        if cb:
            self.clicked.connect(lambda *_: cb())

    def setText(self, t):
        v = "true" if not t else None
        super().setText(t)
        if self.property("icono") != v:
            self.setProperty("icono", v)
            repolish(self)
            if self._n:
                self._pintar_icono()

    def _pintar_icono(self, *_):
        t = T()
        c = {"pri": t["on"], "warm": t["onw"], "rec": "#1d0303", "peligro": t["danger"]}.get(self._k, t["ink"])
        if self._k == "nav":
            c = t["on"] if self.property("active") == "true" else t["ac"]
        elif self._k == "lado":
            c = t["ac"]
        elif self._k == "seg":
            c = t["on"] if self.isChecked() else t["dim"]
        elif self._col:
            c = t.get(self._col, self._col)
        elif self.isCheckable() and self.isChecked():
            c = t["ac"]
        pm = icons.pixmap(self._n, c, self._tam)
        if self.text():  # un poco de aire entre el dibujo y la palabra
            an = QPixmap((self._tam + 6) * 2, self._tam * 2)
            an.fill(Qt.transparent)
            an.setDevicePixelRatio(2)
            p = QPainter(an)
            p.drawPixmap(0, 0, pm)
            p.end()
            pm = an
            self.setIconSize(QSize(self._tam + 6, self._tam))
        self.setIcon(QIcon(pm))

    def icono(self, nombre, tip=None):
        if nombre != self._n:
            self._n = nombre
            self._pintar_icono()
        if tip:
            self.setToolTip(tip)
            self.setAccessibleName(tip)

    def tono(self, kind):
        if kind != self._k:
            self._k = kind
            self.setProperty("kind", kind)
            repolish(self)
            if self._n:
                self._pintar_icono()


def btn(texto, icono=None, cb=None, kind="sec", tip=None, check=False):
    return Boton(texto, icono, kind, cb, tip, check=check)


def pri(texto, icono=None, cb=None, tip=None):
    return Boton(texto, icono, "pri", cb, tip)


def ib(icono, tip, cb=None, kind="ghost", d=36, z=17, check=False, color=None):
    b = Boton("", icono, kind, cb, tip, z, check, color)
    b.setProperty("mini", str(d))
    b.setFixedSize(d, d)
    return b


class Seg(QFrame):
    """Control segmentado: una opción activa a la vez."""
    cambio = Signal(int)

    def __init__(self, opciones, cb=None, cur=0, llena=False):
        super().__init__()
        self.setProperty("role", "seg")
        lay = H(g=2, m=(3, 3, 3, 3))
        self.setLayout(lay)
        self.b = []
        for i, o in enumerate(opciones):
            b = Boton(o, kind="seg", check=True)
            b.setAutoExclusive(True)
            b.setChecked(i == cur)
            b.clicked.connect(lambda _=False, i=i: self._ir(i))
            self.b.append(b)
            lay.addWidget(b, 1 if llena else 0)
        if not llena:
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.i = cur
        if cb:
            self.cambio.connect(cb)

    def minimumSizeHint(self):
        return self.sizeHint() if len(self.b) < 7 else super().minimumSizeHint()

    def _ir(self, i):
        self.i = i
        self.cambio.emit(i)

    def poner(self, i):
        self.i = i
        self.b[i].setChecked(True)


class Interruptor(QAbstractButton):
    def __init__(self, on=False, cb=None, tip=""):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(bool(on))
        self.setFixedSize(38, 22)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(tip)
        if cb:
            self.toggled.connect(cb)

    def paintEvent(self, e):
        t, p = T(), QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        p.setPen(QPen(QColor(t["warm"]), 1.5) if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor(t["ac"] if on else t["up2"]))
        p.drawRoundedRect(QRectF(1, 1, 36, 20), 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["on"] if on else t["ink"]))
        p.drawEllipse(QRectF(20 if on else 4, 4, 14, 14))


def sw(texto, on, cb, sub=None):
    """Fila con interruptor. Devuelve (layout, interruptor)."""
    s = Interruptor(on, cb, texto)
    izq = V(lab(texto), dim(sub, wrap=True), g=1) if sub else lab(texto, wrap=True)
    return H((izq, 1), s, g=10), s


class Barra(QSlider):
    """Deslizador que salta al punto donde haces clic; con doble clic vuelve al valor inicial."""

    def __init__(self, lo, hi, val, cb=None, centro=False, orient=Qt.Horizontal):
        super().__init__(orient)
        self.setRange(lo, hi)
        self.setValue(val)
        self._ini = val
        if centro:
            self.setProperty("centro", "true")
        if cb:
            self.valueChanged.connect(cb)

    def _en(self, e):
        if self.orientation() == Qt.Horizontal:
            f = (e.position().x() - 7) / max(1, self.width() - 14)
        else:
            f = 1 - (e.position().y() - 7) / max(1, self.height() - 14)
        self.setValue(round(self.minimum() + min(1, max(0, f)) * (self.maximum() - self.minimum())))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self.sliderPressed.emit()
            self._en(e)
            self.sliderMoved.emit(self.value())

    def mouseMoveEvent(self, e):
        if self.isSliderDown():
            self._en(e)
            self.sliderMoved.emit(self.value())

    def mouseReleaseEvent(self, e):
        if self.isSliderDown():
            self.setSliderDown(False)

    def mouseDoubleClickEvent(self, e):
        self.setValue(self._ini)
        self.sliderReleased.emit()

    def wheelEvent(self, e):
        e.ignore()  # que la rueda mueva el panel, no los ajustes


class Ajuste(QWidget):
    """Nombre, deslizador y valor en una fila."""
    cambio = Signal(float)

    def __init__(self, nombre, lo, hi, val, cb=None, fmt="{:.0f}", div=1, centro=False, ancho=86, avalor=58):
        super().__init__()
        self.div, self.fmt = div, fmt
        self.s = Barra(round(lo * div), round(hi * div), round(val * div), self._mueve, centro)
        self.s.setAccessibleName(nombre)
        self.v = lab("")
        self.v.setFixedWidth(avalor)
        self.v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        n = lab(nombre, corta=True)
        n.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        n.setFixedWidth(ancho)
        self.setLayout(H(n, (self.s, 1), self.v))
        self._txt()
        if cb:
            self.cambio.connect(cb)

    def valor(self):
        return self.s.value() / self.div

    def _txt(self):
        self.v.setText(self.fmt(self.valor()) if callable(self.fmt) else self.fmt.format(self.valor()))

    def _mueve(self, _):
        self._txt()
        self.cambio.emit(self.valor())

    def poner(self, x):
        """Cambia el valor sin avisar."""
        self.s.blockSignals(True)
        self.s.setValue(round(x * self.div))
        self.s.blockSignals(False)
        self._txt()
        self.s.update()


class Segmentos(QWidget):
    """Barra de progreso en bloques. Con cb, se hace clic para saltar."""

    def __init__(self, h=10, cb=None, paso=8):
        super().__init__()
        self.f, self.cb, self.paso = 0.0, cb, paso
        self.setFixedHeight(h if not cb else max(h, 18))
        self._h = h
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if cb:
            self.setCursor(Qt.PointingHandCursor)

    def poner(self, f):
        self.f = min(1.0, max(0.0, f))
        self.update()

    def paintEvent(self, e):
        t, p = T(), QPainter(self)
        n = max(1, (self.width() + 2) // self.paso)
        an = (self.width() + 2) / n
        on, y = self.f * n, (self.height() - self._h) / 2
        for i in range(n):
            c = t["ac"] if i < int(on) else t["warm"] if i == int(on) and 0 < self.f < 1 else t["up2"]
            p.fillRect(QRectF(i * an, y, an - 2, self._h), QColor(c))

    def mousePressEvent(self, e):
        if self.cb:
            self.cb(min(1, max(0, e.position().x() / max(1, self.width()))))

    def mouseMoveEvent(self, e):
        self.mousePressEvent(e)


class Linea(QWidget):
    """Separador punteado."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(1)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(QPen(theme.color("hair"), 1, Qt.DashLine))
        p.drawLine(0, 0, self.width(), 0)


def sep_v():
    f = QFrame()
    f.setProperty("role", "linea")
    f.setFixedSize(1, 20)
    return f


class Buscar(QLineEdit):
    def __init__(self, pista, cb=None, enter=None, icono="buscar"):
        super().__init__()
        self.setPlaceholderText(pista)
        self.setAccessibleName(pista)
        self.setClearButtonEnabled(True)
        self._n = icono
        self._a = QAction(self)
        self.addAction(self._a, QLineEdit.LeadingPosition)
        _iconados.add(self)
        self._pintar_icono()
        if cb:
            self.textChanged.connect(cb)
        if enter:
            self.returnPressed.connect(lambda: enter(self.text().strip()))

    def _pintar_icono(self):
        self._a.setIcon(icons.icon(self._n, T()["dim"], 16))


class Fila(QFrame):
    """Fila clicable de una lista."""
    clic = Signal()
    doble = Signal()
    menu = Signal(object)

    def __init__(self, *cosas, g=10, m=(8, 7, 8, 7), sel=False, linea=False, alto=None):
        super().__init__()
        self._sel, self._linea, self._en = sel, linea, False
        self.setLayout(H(*cosas, g=g, m=m))
        self.setAttribute(Qt.WA_Hover)
        if alto:
            self.setFixedHeight(alto)

    def marcar(self, s):
        if s != self._sel:
            self._sel = s
            self.update()

    def event(self, e):
        if e.type() in (QEvent.HoverEnter, QEvent.HoverLeave):
            self._en = e.type() == QEvent.HoverEnter
            self.update()
        return super().event(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self._sel or self._en:
            p.setPen(Qt.NoPen)
            p.setBrush(theme.color("up" if self._sel else "pan"))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0, 0, 0, -1), 8, 8)
        elif self._linea:
            p.setPen(QPen(theme.color("hair"), 1, Qt.DashLine))
            p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clic.emit()

    def mousePressEvent(self, e):
        e.accept()

    def mouseDoubleClickEvent(self, e):
        self.doble.emit()

    def contextMenuEvent(self, e):
        self.menu.emit(e.globalPos())


class Rejilla(QWidget):
    """Cuadrícula que reparte sus piezas según el ancho disponible."""

    def __init__(self, minimo=170, g=10, max_col=99, cuadrar=True):
        super().__init__()
        self.minimo, self.g, self.max_col, self.cuadrar, self.items, self._alto = minimo, g, max_col, cuadrar, [], 0
        p = self.sizePolicy()
        p.setVerticalPolicy(QSizePolicy.Fixed)
        self.setSizePolicy(p)
        self.setMinimumWidth(min(minimo, 120))

    def poner(self, ws):
        for w in self.items:
            if w not in ws:
                w.hide()
                w.deleteLater()
        self.items = list(ws)
        for w in self.items:
            w.setParent(self)
            w.show()
        self.acomodar()

    def columnas(self):
        if len(self.items) == 1 and isinstance(self.items[0], QLabel):
            return 1  # un aviso ocupa todo el ancho
        return max(1, min(self.max_col, int((self.width() + self.g) // (self.minimo + self.g))))

    def acomodar(self):
        n = self.columnas()
        an = (self.width() - self.g * (n - 1)) // n
        y = 0
        for i in range(0, len(self.items), n):
            fila = self.items[i:i + n]
            hs = []
            for w in fila:
                h = w.heightForWidth(an) if w.hasHeightForWidth() else -1
                if h < 0 and w.layout() is not None and w.layout().hasHeightForWidth():
                    h = w.layout().totalHeightForWidth(an)
                hs.append(max(h, w.minimumSizeHint().height(), w.minimumHeight()) if h > 0 else
                          max(w.sizeHint().height(), w.minimumHeight()))
            alto = max(hs)
            for j, w in enumerate(fila):
                w.setGeometry(j * (an + self.g), y, an, alto if self.cuadrar else hs[j])
            y += alto + self.g
        y = max(0, y - self.g)
        if y != self._alto:
            self._alto = y
            self.setFixedHeight(y)

    def resizeEvent(self, e):
        self.acomodar()

    def event(self, e):
        if e.type() == QEvent.LayoutRequest:
            self.acomodar()
        return super().event(e)


# ------------------------------------------------------------------ páginas
def titulo(nombre):
    w = Etiqueta("", "title")
    w.setTextFormat(Qt.RichText)

    def pinta():
        QLabel.setText(w, f"<span style='color:{T()['ac']}'>~/</span>{nombre}")
    w._pintar_icono = pinta
    _iconados.add(w)
    pinta()
    return w


def cabeza(nombre, *der, izq=()):
    return H(titulo(nombre), *izq, None, *der, m=(0, 0, 0, 4))


class Pagina(QWidget):
    """Base de las apps: avisa a la barra de estado y guarda el ritmo de márgenes."""
    estado = Signal(str)
    estado_der = Signal(str)
    _ult, _der = "", ""

    def decir(self, t, der=None):
        self._ult = t
        self.estado.emit(t)
        if der is not None:
            self._der = der
            self.estado_der.emit(der)


# ------------------------------------------------------------------ segundo plano
class _Aviso(QObject):
    """Vive en el hilo de la interfaz: sus ranuras siempre corren ahí."""
    ok = Signal(object)
    mal = Signal(object)

    def __init__(self):
        super().__init__()
        self.f_ok = self.f_mal = None
        self.ok.connect(self._bien, Qt.QueuedConnection)
        self.mal.connect(self._error, Qt.QueuedConnection)

    @Slot(object)
    def _bien(self, r):
        self.f_ok(r)

    @Slot(object)
    def _error(self, e):
        self.f_mal(e)


class _Tarea(QRunnable):
    def __init__(self, f):
        super().__init__()
        self.f, self.s = f, _Aviso()

    def run(self):
        try:
            r = self.f()
        except Exception as e:
            self._emitir(self.s.mal, e)
            return
        self._emitir(self.s.ok, r)

    @staticmethod
    def _emitir(s, x):
        try:
            s.emit(x)
        except RuntimeError:
            pass  # la ventana ya se cerró


_vivas = set()


def tarea(f, ok=None, mal=None, dueño=None):
    """Ejecuta f fuera de la interfaz y entrega el resultado a ok (o el error a mal)."""
    t = _Tarea(f)
    t.setAutoDelete(False)
    ref = weakref.ref(dueño) if dueño is not None else None

    def vivo():
        if ref is None:
            return True
        import shiboken6
        d = ref()
        return d is not None and shiboken6.isValid(d)

    def fin(r, g):
        _vivas.discard(t)
        if g and vivo():
            try:
                g(r)
            except Exception:
                traceback.print_exc()
    t.s.f_ok = lambda r: fin(r, ok)
    t.s.f_mal = lambda e: fin(e, mal)
    _vivas.add(t)
    QThreadPool.globalInstance().start(t)
    return t


AGENTE = {"User-Agent": "PachiMicroOS/4.0"}


def pedir(url, params=None, timeout=12, **k):
    import requests
    r = requests.get(url, params=params, timeout=timeout, headers={**AGENTE, **k.pop("headers", {})}, **k)
    r.raise_for_status()
    return r


def bajar_imagen(url, cb, dueño=None, lado=None):
    """Baja una imagen (con caché en disco) y entrega un QPixmap."""
    import hashlib
    from PySide6.QtGui import QImage

    from core.paths import data_dir
    f = data_dir() / "cache" / "img" / hashlib.sha1(url.encode()).hexdigest()

    def trabajo():
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            d = pedir(url).content
            f.write_bytes(d)
        im = QImage.fromData(f.read_bytes())
        if lado and not im.isNull() and max(im.width(), im.height()) > lado:
            im = im.scaled(lado, lado, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        return im
    tarea(trabajo, lambda im: None if im.isNull() else cb(QPixmap.fromImage(im)), None, dueño)


# ------------------------------------------------------------------ diálogos
def aviso(w, tit, txt):
    QMessageBox.information(w, tit, txt)


def falla(w, tit, e):
    QMessageBox.warning(w, tit, str(e))


def confirma(w, tit, txt, si="Sí, continuar"):
    m = QMessageBox(QMessageBox.Question, tit, txt, parent=w)
    a = m.addButton(si, QMessageBox.AcceptRole)
    m.addButton("Cancelar", QMessageBox.RejectRole)
    m.exec()
    return m.clickedButton() is a


def menu(w, *ops):
    """Cada opción es (texto, icono, función) o None para un separador."""
    m = QMenu(w)
    for o in ops:
        if o is None:
            m.addSeparator()
            continue
        a = m.addAction(o[0])
        if o[1]:
            a.setIcon(icons.icon(o[1], T()["ac"], 16))
        if o[2]:
            a.triggered.connect(lambda _=False, f=o[2]: f())
        else:
            a.setEnabled(False)
        if len(o) > 3 and o[3] is not None:
            a.setCheckable(True)
            a.setChecked(o[3])
        if len(o) > 4:
            a.setShortcut(o[4])
    return m


def bajo(b, m):
    """Despliega un menú debajo de un botón."""
    m.exec(b.mapToGlobal(b.rect().bottomLeft()))


def abrir_archivos(w, tit, carpeta, filtro, varios=True):
    f = QFileDialog.getOpenFileNames if varios else QFileDialog.getOpenFileName
    return f(w, tit, str(carpeta), filtro)[0]


def guardar_como(w, tit, ruta, filtro):
    return QFileDialog.getSaveFileName(w, tit, str(ruta), filtro)[0]


def elegir_carpeta(w, tit, carpeta):
    return QFileDialog.getExistingDirectory(w, tit, str(carpeta))


# ------------------------------------------------------------------ formato
def tam(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or u == "TB":
            return f"{n:.0f} {u}" if u in ("B", "KB") or n >= 100 else f"{n:.1f} {u}"
        n /= 1000


def mmss(ms):
    s = int(ms // 1000)
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def cuando(t):
    """Hora si es de hoy, «ayer», o día y mes."""
    a, h = time.localtime(t), time.localtime()
    if a[:3] == h[:3]:
        return time.strftime("%H:%M", a)
    if time.localtime(time.time() - 86400)[:3] == a[:3]:
        return "ayer"
    return f"{a.tm_mday} {MESES[a.tm_mon - 1][:3]}" + ("" if a.tm_year == h.tm_year else f" {a.tm_year}")


# ------------------------------------------------------------------ paisajes
PALETAS = [("#f2cf78", "#f5a35c", "#f4a98a", "#a47a50", "#4f7a4f", "#1f5245"),
           ("#cfe5d3", "#a5ccb1", "#fdf6e3", "#6f9f80", "#3e745c", "#1f4438"),
           ("#16213f", "#2b4a73", "#f6edcf", "#1f3a5f", "#182c4d", "#0b1730"),
           ("#ffd89c", "#ff9d6a", "#fff0cc", "#c45b4a", "#7d2f45", "#3c1530"),
           ("#8fd0ea", "#cfe8f2", "#fff1cf", "#5f95ab", "#2e6a82", "#183d50"),
           ("#f4b3a6", "#e58b8f", "#fbd9b9", "#9d4c68", "#6a2b52", "#38163a"),
           ("#d9d9d9", "#b5b5b5", "#f4f4f4", "#8b8b8b", "#5a5a5a", "#333333")]


def paisaje(p, r, semilla=0, paleta=None):
    """Dibuja un paisaje por capas. Sirve de portada cuando un archivo no trae la suya."""
    rnd = random.Random(str(semilla))
    c = PALETAS[rnd.randrange(6) if paleta is None else paleta % len(PALETAS)]
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setClipRect(r, Qt.IntersectClip)
    p.setPen(Qt.NoPen)
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    p.fillRect(r, QColor(c[0]))
    p.fillRect(QRectF(x, y + h * .37, w, h * .63), QColor(c[1]))
    d = min(w, h) * .2
    p.setBrush(QColor(c[2]))
    p.drawEllipse(QPointF(x + w * rnd.uniform(.18, .8), y + h * .31), d / 2, d / 2)
    for k, base in enumerate((.56, .7, .85)):
        a, f, s = h * rnd.uniform(.05, .12), rnd.uniform(.7, 1.5), rnd.uniform(0, 6)
        q = QPainterPath(QPointF(x, y + h))
        for i in range(25):
            q.lineTo(x + w * i / 24, y + h * base + a * math.sin(s + f * i / 24 * 6.28))
        q.lineTo(x + w, y + h)
        p.fillPath(q, QColor(c[3 + k]))
    p.restore()


def portada(lado, semilla=0, pm=None, radio=6, alto=None):
    """Miniatura cuadrada con esquinas redondas: la imagen dada, o un paisaje."""
    alto = alto or lado
    o = QPixmap(lado * 2, alto * 2)
    o.fill(Qt.transparent)
    p = QPainter(o)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    q = QPainterPath()
    q.addRoundedRect(QRectF(0, 0, lado * 2, alto * 2), radio * 2, radio * 2)
    p.setClipPath(q)
    if pm is not None and not pm.isNull():
        s = pm.scaled(lado * 2, alto * 2, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        p.drawPixmap(QPointF((lado * 2 - s.width()) / 2, (alto * 2 - s.height()) / 2), s)
    else:
        paisaje(p, QRectF(0, 0, lado * 2, alto * 2), semilla)
    p.end()
    o.setDevicePixelRatio(2)
    return o


class Portada(QWidget):
    """Imagen que llena su hueco. Si no hay imagen dibuja un paisaje propio de ese nombre."""
    clic = Signal()

    def __init__(self, semilla=0, pm=None, lado=None, prop=1.0, radio=8):
        super().__init__()
        self.semilla, self.pm, self.prop, self.radio, self.sel, self.avance = semilla, pm, prop, radio, False, None
        if lado:
            self.setFixedSize(lado, round(lado * prop))
        else:
            p = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            p.setHeightForWidth(True)
            self.setSizePolicy(p)

    def heightForWidth(self, w):
        return round(w * self.prop)

    def sizeHint(self):
        return QSize(160, round(160 * self.prop))

    def minimumSizeHint(self):
        return QSize(20, 20)

    def poner(self, semilla=None, pm=None):
        self.semilla, self.pm = self.semilla if semilla is None else semilla, pm
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        if self.sel:
            p.setPen(QPen(theme.color("ac"), 2))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), self.radio + 2, self.radio + 2)
            r.adjust(4, 4, -4, -4)
        q = QPainterPath()
        q.addRoundedRect(r, self.radio, self.radio)
        p.setClipPath(q)
        if self.pm is not None and not self.pm.isNull():
            s = self.pm.size().scaled(r.size().toSize(), Qt.KeepAspectRatioByExpanding)
            p.drawPixmap(QRectF(r.center().x() - s.width() / 2, r.center().y() - s.height() / 2, s.width(), s.height()),
                         self.pm, QRectF(self.pm.rect()))
        else:
            paisaje(p, r, self.semilla)
        if self.avance is not None:
            p.fillRect(QRectF(r.x(), r.bottom() - 4, r.width(), 4), QColor(0, 0, 0, 120))
            p.fillRect(QRectF(r.x(), r.bottom() - 4, r.width() * self.avance, 4), theme.color("ac"))

    def mouseReleaseEvent(self, e):
        self.clic.emit()


class Onda(QWidget):
    """Forma de onda en barras, con la parte ya sonada en color."""

    def __init__(self, h=30, datos=(), cb=None, ancho=2, hueco=2):
        super().__init__()
        self.datos, self.f, self.cb, self.an, self.hu = list(datos), 0.0, cb, ancho, hueco
        self.setFixedHeight(h)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def poner(self, datos=None, f=None):
        if datos is not None:
            self.datos = list(datos)
        if f is not None:
            self.f = f
        self.update()

    def paintEvent(self, e):
        p, t = QPainter(self), T()
        n = max(1, self.width() // (self.an + self.hu))
        m = len(self.datos)
        for i in range(n):
            if m:
                a, b = i * m // n, max(i * m // n + 1, (i + 1) * m // n)
                v = max(self.datos[a:b] or [0])
            else:
                v = 0
            h = max(2, min(1, v) * (self.height() - 2))
            p.fillRect(QRectF(i * (self.an + self.hu), (self.height() - h) / 2, self.an, h),
                       QColor(t["ac"] if i / n < self.f else t["up2"]))

    def mousePressEvent(self, e):
        if self.cb:
            self.cb(min(1, max(0, e.position().x() / max(1, self.width()))))
