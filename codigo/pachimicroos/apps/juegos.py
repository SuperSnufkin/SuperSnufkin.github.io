"""Juegos: los emuladores de NES y Nintendo 64 con el catálogo de tus juegos, y Ajedrez."""
import json
import os
import re
import struct
import sys
import time
import zipfile
from datetime import datetime

from PySide6.QtCore import QPointF, QProcess, QProcessEnvironment, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QFrame, QInputDialog, QLabel, QSizePolicy, QStackedWidget, QWidget

from core import bus, emulador, theme
from core.mandos import Mandos
from core.paths import data_dir, data_file, memoria, resource
from core.ui import Barra, Buscar, H, Pagina, Portada, Rejilla, Seg, V, abrir_archivos, btn, cabeza, caja, confirma, cuando, dim, elegir_carpeta, falla, ib, lab, menu, pri, scroll, sw, tam, vaciar

CONF = data_file("juegos.json")
EXT = {".nes": "nes", ".unf": "nes", ".n64": "n64", ".z64": "n64", ".v64": "n64"}
CONS = {"nes": "NES", "n64": "Nintendo 64"}
# la ficha de cada emulador mientras no tenga juegos: nombre, qué es, descripción
VACIA = {"nes": ("Nintendo (NES)", "Emulador · Nestopia", "Añade tus archivos .nes y aparecen aquí con su imagen. Guarda momentos, rebobina y juega con teclado o mando."),
         "n64": ("Nintendo 64", "Emulador · mupen64plus", "Añade tus archivos .n64, .z64 o .v64 y aparecen aquí con su imagen. Guarda momentos y juega con teclado o mando.")}
AJE = "Contra Stockfish en seis niveles, de Aprendiz a Maestro, o entre dos personas. Pide pistas, deshaz jugadas y guarda tus partidas."
# botón → (número para el núcleo, teclas, mando)
K = Qt
ACC = {"nes": [("Arriba", 4, [K.Key_W, K.Key_Up], ["carriba", "ly-"]), ("Abajo", 5, [K.Key_S, K.Key_Down], ["cabajo", "ly+"]), ("Izquierda", 6, [K.Key_A, K.Key_Left], ["cizq", "lx-"]), ("Derecha", 7, [K.Key_D, K.Key_Right], ["cder", "lx+"]), ("B", 0, [K.Key_K], ["izq"]), ("A", 8, [K.Key_L], ["abajo"]), ("Select", 2, [K.Key_Shift], ["select"]), ("Start", 3, [K.Key_Return, K.Key_Enter], ["start"]), ("B turbo", 1, [K.Key_I], ["arriba"]), ("A turbo", 9, [K.Key_O], ["der"])],
       "n64": [("Palanca arriba", "ly-", [K.Key_W], ["ly-"]), ("Palanca abajo", "ly+", [K.Key_S], ["ly+"]), ("Palanca izquierda", "lx-", [K.Key_A], ["lx-"]), ("Palanca derecha", "lx+", [K.Key_D], ["lx+"]), ("A", 0, [K.Key_L], ["abajo"]), ("B", 1, [K.Key_K], ["izq"]), ("Z", 12, [K.Key_Space], ["zl"]), ("L", 2, [K.Key_Q], ["l"]), ("R", 13, [K.Key_E], ["r", "zr"]), ("Start", 3, [K.Key_Return, K.Key_Enter], ["start"]),
               ("C arriba", 9, [K.Key_Up], ["ry-", "arriba"]), ("C abajo", 8, [K.Key_Down], ["ry+", "der"]), ("C izquierda", 10, [K.Key_Left], ["rx-"]), ("C derecha", 11, [K.Key_Right], ["rx+"]), ("Cruz arriba", 4, [K.Key_T], ["carriba"]), ("Cruz abajo", 5, [K.Key_G], ["cabajo"]), ("Cruz izquierda", 6, [K.Key_F], ["cizq"]), ("Cruz derecha", 7, [K.Key_H], ["cder"])]}


def tecla(k):
    return {K.Key_Shift: "Mayús", K.Key_Return: "Intro", K.Key_Enter: "Intro", K.Key_Space: "Espacio", K.Key_Up: "↑", K.Key_Down: "↓", K.Key_Left: "←", K.Key_Right: "→", K.Key_Control: "Ctrl", K.Key_Alt: "Alt", K.Key_Tab: "Tab", K.Key_Backspace: "Retroceso"}.get(k) or QKeySequence(k).toString()


def limpio(r):
    """«Juego (USA) [!].nes» → «Juego»."""
    n = os.path.splitext(os.path.basename(r))[0]
    n = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", n).replace("_", " ").strip() or n
    return re.sub(r"^(.*), (The|El|La|Los|Las|A)\b(.*)$", r"\2 \1\3", n)


def ficha(r):
    """Lo que el propio archivo cuenta del juego."""
    con = EXT[os.path.splitext(r)[1].lower()]
    o = [CONS[con], tam(os.path.getsize(r))]
    with open(r, "rb") as f:
        b = f.read(64)
    if con == "nes" and b[:4] == b"NES\x1a":
        if b[6] & 2:
            o.append("guarda partida")
    elif con == "n64" and len(b) == 64:
        if b[:4] == b"\x37\x80\x40\x12":
            b = b"".join(b[i + 1:i + 2] + b[i:i + 1] for i in range(0, 64, 2))
        elif b[:4] == b"\x40\x12\x37\x80":
            b = b"".join(b[i:i + 4][::-1] for i in range(0, 64, 4))
        o.append({"E": "América", "J": "Japón", "P": "Europa", "S": "España", "D": "Alemania", "F": "Francia", "U": "Australia"}.get(chr(b[62]), ""))
    return " · ".join(x for x in o if x)


# ------------------------------------------------------------------ pantalla del emulador
class Pantalla(QWidget):
    """Muestra el juego y manda los botones. El emulador corre en otro proceso."""
    dijo = Signal(dict)
    murio = Signal(int)

    def __init__(self, app):
        super().__init__()
        self.app, self.p, self.m, self.im, self.n, self.asp, self.ap = app, None, None, None, 0, 4 / 3, set()
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(256, 200)
        self.lin = None
        self.pausa = False

    def arranca(self, con, r, carpeta, op):
        self.para()
        self.con, self.ult, self.im, self.n, self.ap, self.pausa = con, (con, r, carpeta, op), None, 0, set(), False
        self.f, self.m = memoria("juego", emulador.TAM)
        os.makedirs(carpeta, exist_ok=True)
        self.p = p = QProcess(self)
        e = QProcessEnvironment.systemEnvironment()
        e.insert("PACHI_LIB", str(resource("lib")))
        p.setProcessEnvironment(e)
        p.setProcessChannelMode(QProcess.ForwardedErrorChannel if os.environ.get("PACHI_JS") else QProcess.SeparateChannels)
        p.readyReadStandardOutput.connect(lambda: self._lee(p))
        p.readyReadStandardError.connect(lambda: setattr(self, "err", bytes(p.readAllStandardError())[-2000:]))
        p.finished.connect(lambda c, s: self._fin(p, c if s == QProcess.NormalExit else -1))
        p.start(sys.executable, ["-E", "-s", emulador.__file__, con, r, self.f, carpeta, json.dumps(op)])
        self.manda_botones()
        self.update()

    def _lee(self, p):
        nuevo = False
        while p.canReadLine():
            try:
                d = json.loads(bytes(p.readLine()))
            except ValueError:
                continue
            if "c" in d:
                nuevo = True
            elif "otra" in d:
                con, r, c, op = self.ult
                QTimer.singleShot(0, lambda: self.arranca(con, r, c, {**op, "grafica": d["otra"]}))
            else:
                self.dijo.emit(d)
        if nuevo and p is self.p:
            self._cuadro()

    def _cuadro(self):
        n, w, h, k, a, self.fps = struct.unpack_from(emulador.FMT, self.m, 0)
        if not w or n == self.n:
            return
        i = emulador.CAB + k * emulador.TOPE
        self.n, self.asp, self.im = n, a or w / h, QImage(self.m[i:i + w * h * 4], w, h, w * 4, QImage.Format_RGB32)
        self.update()

    def _fin(self, p, c):
        if p is self.p:
            self._suelta()
            self.murio.emit(c)
        p.deleteLater()

    def _suelta(self):
        self.p = None
        if self.m:
            self.m.close()
            self.m = None
            try:
                os.unlink(self.f)
            except OSError:
                pass

    def orden(self, *a):
        if self.p:
            self.p.write((json.dumps(a) + "\n").encode())

    def para(self):
        """Guarda y cierra el juego."""
        if self.p:
            p = self.p
            self.orden("pausa", False)
            self.orden("fin")
            p.blockSignals(True)
            p.waitForBytesWritten(300)
            if not p.waitForFinished(3000):
                p.kill()
                p.waitForFinished(500)
            self._suelta()
            p.deleteLater()

    def pon_pausa(self, si):
        self.pausa = si
        self.orden("pausa", si)
        self.update()

    # ------------------------------------------------------------ botones
    def manda_botones(self):
        if not self.m:
            return
        pads = self.app.mandos.todos()
        for j in (0, 1):
            b, ej = 0, {"lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0}
            pad = pads[j] if j < len(pads) else None
            for n, num, _, _ in ACC[self.con]:
                v = 1.0 if j == 0 and any(k in self.ap for k in self.app.teclas(self.con, n)) else 0.0
                if pad:
                    v = max([v, *(pad.valor(x) for x in self.app.botones(self.con, n))])
                if isinstance(num, str):
                    ej[num[:2]] += v if num[2] == "+" else -v
                elif v > .5:
                    b |= 1 << num
            struct.pack_into(emulador.MANDO, self.m, 64 + j * 12, b, *(int(max(-1, min(1, x)) * 32767) for x in ej.values()))

    def event(self, e):
        if e.type() == e.Type.ShortcutOverride and not e.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
            e.accept()
            return True
        if e.type() == e.Type.KeyPress and e.key() in (Qt.Key_Tab, Qt.Key_Backtab):
            self.keyPressEvent(e)
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        k = e.key()
        if k in self.app.todas_teclas.get(getattr(self, "con", ""), ()):
            if not e.isAutoRepeat():
                self.ap.add(k)
                self.manda_botones()
        elif not e.isAutoRepeat() and not self.app.tecla(k, True):
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if not e.isAutoRepeat():
            self.ap.discard(e.key())
            self.manda_botones()
            self.app.tecla(e.key(), False)

    def focusOutEvent(self, e):
        self.ap.clear()
        self.manda_botones()
        self.app.tecla(Qt.Key_Tab, False)
        self.app.tecla(Qt.Key_Backspace, False)

    def mouseDoubleClickEvent(self, e):
        self.app.completa()

    def mousePressEvent(self, e):
        self.setFocus()

    # ------------------------------------------------------------ imagen
    def resizeEvent(self, e):
        self.lin = None

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.black)
        f = self.app.conf["filtro"]
        if self.im is None:
            p.setPen(QColor("#9fb5a6"))
            return p.drawText(self.rect(), Qt.AlignCenter, "Cargando…" if self.p else "")
        w, h = self.width(), self.height()
        an = min(w, h * self.asp)
        al = an / self.asp
        if f == 1 and self.con == "nes" and al >= self.im.height():  # nítido: múltiplos exactos, sin renglones de distinto grueso
            al = al // self.im.height() * self.im.height()
            an = al * self.asp
        r = QRectF(round((w - an) / 2), round((h - al) / 2), round(an), round(al))
        if f == 1:
            p.drawImage(r, self.im)
        else:
            q = self.im.scaled(self.im.width() * 2, self.im.height() * 2) if self.im.width() <= 320 else self.im
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(r, q)
        if f == 0:
            if self.lin is None or self.lin[0] != (r, self.im.height()):
                self.lin = ((r, self.im.height()), self._tubo(r))
            p.drawPixmap(r.topLeft(), self.lin[1])
        if self.pausa:
            p.fillRect(r, QColor(0, 0, 0, 130))
            p.setPen(Qt.white)
            g = QFont(theme.family())
            g.setPixelSize(22)
            g.setBold(True)
            p.setFont(g)
            p.drawText(r, Qt.AlignCenter, "En pausa")

    def _tubo(self, r):
        """Renglones suaves y esquinas oscuras, como una tele de tubo."""
        from PySide6.QtGui import QPainterPath, QRadialGradient
        d = self.devicePixelRatioF()
        pm = QPixmap(QSize(int(r.width() * d), int(r.height() * d)))
        pm.setDevicePixelRatio(d)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        n = 240 if self.im.height() > 300 else self.im.height()
        z = r.height() / n
        if z >= 2:
            for i in range(n):
                p.fillRect(QRectF(0, i * z + z * .62, r.width(), z * .38), QColor(0, 0, 0, 62))
        g = QRadialGradient(r.width() / 2, r.height() / 2, max(r.width(), r.height()) * .72)
        g.setColorAt(.55, QColor(0, 0, 0, 0))
        g.setColorAt(1, QColor(0, 0, 0, 120))
        p.fillRect(QRectF(0, 0, r.width(), r.height()), g)
        c = QPainterPath()
        c.addRect(QRectF(0, 0, r.width(), r.height()))
        c.addRoundedRect(QRectF(0, 0, r.width(), r.height()), 16, 16)
        p.fillPath(c, Qt.black)
        p.end()
        return pm


# ------------------------------------------------------------------ dibujo del control
class Control(QWidget):
    """El mando de la consola con la tecla que le toca a cada botón."""

    def __init__(self, app):
        super().__init__()
        self.app, self.con = app, "nes"
        self.setFixedHeight(132)

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.setRenderHint(QPainter.Antialiasing)
        T = lambda n: tecla(self.app.teclas(self.con, n)[0])
        W = self.width()
        f = QFont(theme.family())
        f.setBold(True)

        def txt(x, y, s, c=None, z=10):
            f.setPixelSize(z if len(s) < 4 else z - 2)
            p.setFont(f)
            p.setPen(QColor(c or t["ink"]))
            p.drawText(QRectF(x - 40, y - 10, 80, 20), Qt.AlignCenter, s)

        def cruz(x, y, z, ns):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["dim"]))
            p.drawRoundedRect(QRectF(x - z * 1.5, y - z / 2, z * 3, z), 3, 3)
            p.drawRoundedRect(QRectF(x - z / 2, y - z * 1.5, z, z * 3), 3, 3)
            for n, a, b in zip(ns, (0, 0, -1, 1), (-1, 1, 0, 0)):
                txt(x + a * z, y + b * z, T(n), t["bg"])

        def boton(x, y, z, n, c, ct="#fff"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(x, y), z, z)
            txt(x, y, T(n), ct)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["up2"]))
        p.drawRoundedRect(QRectF(0, 4, W, 124), 14, 14)
        p.setBrush(QColor(t["bg"]))
        p.drawRoundedRect(QRectF(10, 14, W - 20, 104), 8, 8)
        if self.con == "nes":
            cruz(58, 64, 19, ("Arriba", "Abajo", "Izquierda", "Derecha"))
            for x, n in ((W * .44 - 20, "Select"), (W * .44 + 20, "Start")):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(t["dim"]))
                p.drawRoundedRect(QRectF(x - 15, 58, 30, 10), 5, 5)
                txt(x, 80, T(n))
                txt(x, 45, n, t["dim"], 9)
            for x, n in ((W - 86, "B"), (W - 42, "A")):
                boton(x, 62, 18, n, "#d8473c")
                txt(x, 94, n, t["dim"])
        else:
            cruz(44, 52, 12, ("Cruz arriba", "Cruz abajo", "Cruz izquierda", "Cruz derecha"))
            x = W * .41
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["up2"]))
            p.drawEllipse(QPointF(x, 64), 31, 31)
            p.setBrush(QColor(t["dim"]))
            p.drawEllipse(QPointF(x, 64), 10, 10)
            for n, a, b in (("Palanca arriba", 0, -1), ("Palanca abajo", 0, 1), ("Palanca izquierda", -1, 0), ("Palanca derecha", 1, 0)):
                txt(x + a * 21, 64 + b * 21, T(n))
            boton(W * .6, 48, 9, "Start", "#d8473c")
            boton(W * .575, 84, 12, "B", "#3f9a54")
            boton(W * .68, 94, 12, "A", "#3b6fd4")
            for n, a, b in (("C arriba", 0, -1), ("C abajo", 0, 1), ("C izquierda", -1, 0), ("C derecha", 1, 0)):
                boton(W - 48 + a * 19, 54 + b * 19, 10, n, "#f0c64a", "#222")
            txt(44, 90, f"L {T('L')}  R {T('R')}", t["dim"], 11)
            txt(44, 106, f"Z {T('Z')}", t["dim"], 11)


class Asignar(QDialog):
    """Elegir la tecla y el botón del mando para cada acción."""

    def __init__(self, app, con):
        super().__init__(app)
        self.app, self.con, self.esp = app, con, None
        self.setWindowTitle(f"Controles de {CONS[con]}")
        self.resize(560, 620)
        self.f = V(g=6)
        pads = app.mandos.todos()
        self.setLayout(V(dim("Haz clic en un botón y aprieta la tecla o el botón del mando que quieras. Esc cancela.", wrap=True), dim(f"Mando: {pads[0].nombre}" if pads else "No hay un mando conectado; se detecta solo al conectarlo."), (scroll(V(self.f, None)), 1), H(btn("Volver a los de fábrica", "deshacer", self.fabrica), None, pri("Listo", "ok", self.accept)), g=12, m=(18, 16, 18, 16)))
        app.mandos.crudo.connect(self._pad)
        self._pinta()

    def _pinta(self):
        vaciar(self.f)
        NOM = {"carriba": "Cruz ↑", "cabajo": "Cruz ↓", "cizq": "Cruz ←", "cder": "Cruz →", "abajo": "Botón abajo", "arriba": "Botón arriba", "izq": "Botón izquierdo", "der": "Botón derecho", "lx-": "Palanca ←", "lx+": "Palanca →", "ly-": "Palanca ↑", "ly+": "Palanca ↓", "rx-": "Palanca der. ←", "rx+": "Palanca der. →", "ry-": "Palanca der. ↑", "ry+": "Palanca der. ↓", "l": "L", "r": "R", "zl": "Gatillo L", "zr": "Gatillo R", "select": "Select", "start": "Start"}
        for n, *_ in ACC[self.con]:
            k = btn(" o ".join(dict.fromkeys(tecla(x) for x in self.app.teclas(self.con, n))) if self.esp != (n, 0) else "Aprieta una tecla…", None, lambda n=n: self._espera(n, 0), "warm" if self.esp == (n, 0) else "sec")
            b = btn(" o ".join(NOM.get(x, x) for x in self.app.botones(self.con, n)) if self.esp != (n, 1) else "Aprieta el mando…", None, lambda n=n: self._espera(n, 1), "warm" if self.esp == (n, 1) else "sec")
            k.setFixedWidth(150)
            for w in (k, b):
                w.setFocusPolicy(Qt.NoFocus)
            self.f.addLayout(H((lab(n), 1), k, (b, 1), g=10))

    def _espera(self, n, q):
        self.esp = (n, q)
        self._pinta()
        self.setFocus()

    def keyPressEvent(self, e):
        if self.esp and self.esp[1] == 0 and e.key() != Qt.Key_Escape:
            k = self.app.conf["teclas"].setdefault(self.con, {})
            for n, *_ in ACC[self.con]:  # una tecla no puede hacer dos cosas
                t = self.app.teclas(self.con, n)
                if e.key() in t and n != self.esp[0]:
                    k[n] = [x for x in t if x != e.key()] or self.app.teclas(self.con, self.esp[0])[:1]
            k[self.esp[0]] = [e.key()]
            self._hecho()
        elif self.esp:
            self._hecho()
        else:
            super().keyPressEvent(e)

    def _pad(self, x):
        if self.esp and self.esp[1] == 1:
            self.app.conf["mando"].setdefault(self.con, {})[self.esp[0]] = [x]
            self._hecho()

    def _hecho(self):
        self.esp = None
        self.app.cambia_teclas()
        self._pinta()

    def fabrica(self):
        self.app.conf["teclas"].pop(self.con, None)
        self.app.conf["mando"].pop(self.con, None)
        self._hecho()


# ------------------------------------------------------------------ catálogo
class Tarjeta(QFrame):
    """Una ficha del catálogo: imagen, nombre, qué es y de qué trata."""
    clic = Signal()
    menu = Signal(object)

    def __init__(self, c, pm):
        super().__init__()
        self.c = c
        self.setProperty("role", "card")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName(f"{c['n']}. {c['d']}")
        im = Portada(c["n"], pm, prop=.56, radio=8)
        im.setAttribute(Qt.WA_TransparentForMouseEvents)
        d = dim(c["d"], wrap=True)
        d.setAlignment(Qt.AlignTop)
        self.ac = pri(c["b"], "mas" if c.get("vacia") else "play", self.clic.emit)
        self.ac.setFocusPolicy(Qt.NoFocus)
        pie = lab(c.get("pie", ""), "dim", z=-2, corta=True)
        n = lab(c["n"], "b", z=2, wrap=True)
        self.setLayout(V(im, V(lab(c["q"], "ac", z=-2, corta=True), n, d, g=5), None, H((pie, 1), self.ac, g=8), g=11, m=(12, 12, 12, 12)))

    def mouseReleaseEvent(self, e):
        if self.rect().contains(e.position().toPoint()):
            self.clic.emit() if e.button() == Qt.LeftButton else self.menu.emit(e.globalPosition().toPoint())

    def keyPressEvent(self, e):
        self.clic.emit() if e.key() in (Qt.Key_Return, Qt.Key_Space) else super().keyPressEvent(e)


class Juegos(Pagina):
    FIL = ["Todo", "NES", "Nintendo 64", "Ajedrez"]

    def __init__(self):
        super().__init__()
        self.conf = {"roms": {}, "vistos": {}, "filtro": 0, "vol": 80, "sigue": True, "nitidez": 2, "sin_parpadeo": False, "forzar": False, "teclas": {}, "mando": {}, **bus.leer_json(CONF, {})}
        self.mandos = Mandos(self)
        self.act, self.aje, self.desde, self.fuera = None, None, 0, None
        self.carp = str(data_dir() / "juegos")
        self.setAcceptDrops(True)
        self._arma()
        self.mandos.cambio.connect(self.pan.manda_botones)
        self.mandos.lista.connect(self._mando)
        self.cambia_teclas()
        self._catalogo()

    def _arma(self):
        # catálogo
        self.seg = Seg(self.FIL, lambda *_: self._catalogo())
        self.q = Buscar("Buscar un juego", lambda *_: self._catalogo())
        self.q.setMaximumWidth(220)
        self.rej = Rejilla(262, 14, 5)
        b = pri("Añadir juegos", "mas", lambda: menu(self, ("Archivos .nes, .n64, .z64, .v64 o .zip…", "editor", self.anade), ("Una carpeta entera…", "archivos", self.anade_carpeta)).exec(b.mapToGlobal(b.rect().bottomLeft())))
        self.cat = QWidget()
        self.cat.setLayout(V(V(cabeza("juegos", self.q, b), H(self.seg, None), g=10, m=(20, 8, 20, 0)), (scroll(V(self.rej, None, m=(20, 4, 20, 16))), 1), g=10))
        # sala: donde se juega
        self.s_n, self.s_d = lab("", "b", z=2, corta=True), dim("", corta=True)
        self.b_fu = ib("full", "Pantalla completa (F11)", self.completa)
        self.s_b = H(g=6)
        self.pan = Pantalla(self)
        self.pan.dijo.connect(self._dijo)
        self.pan.murio.connect(self._murio)
        self.b_pa = ib("pausa", "Pausa (P)", self.pausa, "pri", 40)
        self.b_re = ib("ant", "Rebobinar (mantén Retroceso)", None)
        self.b_re.pressed.connect(lambda: self.pan.orden("atras", True))
        self.b_re.released.connect(lambda: (self.pan.orden("atras", False), self.pan.setFocus()))
        self.b_tu = ib("sig", "Más rápido (mantén Tab)", None)
        self.b_tu.pressed.connect(lambda: self.pan.orden("turbo", True))
        self.b_tu.released.connect(lambda: (self.pan.orden("turbo", False), self.pan.setFocus()))
        self.b_fi = btn("", "abajo", self._m_filtro)
        self.vol = Barra(0, 100, self.conf["vol"], lambda v: (self.conf.update(vol=v), self.pan.orden("vol", v)))
        self.vol.setFixedWidth(90)
        self.vol.setAccessibleName("Volumen")
        self.bar = caja(H(self.b_pa, self.b_re, self.b_tu, btn("Guardar", "baja", lambda: self.pan.orden("guarda", "1"), tip="Guarda este momento (F2)"), btn("Cargar", "sube", lambda: self.pan.orden("carga", "1"), tip="Vuelve al último momento guardado (F4)"), None, ib("vol", "Silenciar (M)", self._mudo), self.vol, self.b_fi, g=6, m=(12, 8, 12, 8)))
        self.l_m = V(g=6)
        self.l_pad, self.ctl = dim("", wrap=True), Control(self)
        self.l_op = V(g=8)
        self.lat = caja(V((scroll(V(lab("Momentos guardados", "b"), self.l_m, lab("Control", "b"), self.ctl, H((self.l_pad, 1), btn("Asignar", None, self._asigna)), lab("Opciones", "b"), self.l_op, dim("P pausa · F2 guarda · F4 carga\nRetroceso rebobina · Tab acelera\nF11 pantalla completa", wrap=True), None, g=12, m=(0, 0, 6, 0))), 1), m=(14, 14, 8, 12)), "pan", 310)
        self.emu = QWidget()
        self.izq = QWidget()
        self.izq.setLayout(V((self.pan, 1), self.bar))
        self.emu.setLayout(H((self.izq, 1), self.lat, m=(0, 0, 0, 0)))
        self.cue = QStackedWidget()
        self.cue.addWidget(self.emu)
        self.sala = QWidget()
        self.sala.setLayout(V(H(ib("izq", "Volver al catálogo", self.volver), (V(self.s_n, self.s_d, g=1), 1), self.s_b, self.b_fu, g=10, m=(16, 8, 16, 8)), (self.cue, 1)))
        self.pag = QStackedWidget()
        self.pag.addWidget(self.cat)
        self.pag.addWidget(self.sala)
        self.setLayout(V(self.pag))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.lat.setVisible(self.width() > 860)
        self.vol.setVisible(self.width() > 700)

    # ------------------------------------------------------------ catálogo
    def _fichas(self):
        v = self.conf["vistos"]
        pie = lambda i: f"jugado {cuando(v[i]['t'])}" if i in v else "sin jugar"
        hay = {EXT.get(os.path.splitext(r)[1].lower()) for r in self.conf["roms"]}
        for con, (n, q, d) in VACIA.items():
            if con not in hay:
                yield dict(id=con, tipo=2 if con == "nes" else 3, n=n, q=q, d=d, pm=None, vacia=True, b="Añadir juegos", pie="sin juegos")
        u = bus.leer_json(data_file("ajedrez.json"), {}).get("ajedrez", {})
        yield dict(id="ajedrez", tipo=4, n="Ajedrez", q="Juego de mesa · 1 o 2 personas", d=AJE, pm=None, b="Seguir" if u.get("jug") else "Jugar", pie=f"partida en la jugada {len(u['jug']) // 2 + 1}" if u.get("jug") else pie("ajedrez"))
        for r, x in self.conf["roms"].items():
            con = EXT.get(os.path.splitext(r)[1].lower())
            hay = os.path.exists(r)
            base = self._base(r)
            pm = x.get("cara") or next((f"{base}.{k}.jpg" for k in ("auto", "1", "2", "3", "4") if os.path.exists(f"{base}.{k}.jpg")), None)
            s = v.get(r, {}).get("s", 0)
            yield dict(id=r, tipo=2 if con == "nes" else 3, n=x.get("n") or limpio(r), q=x.get("q") or CONS[con], d=x.get("d") or "Aún sin descripción. Clic derecho para escribir la tuya.", pm=pm, rom=r, con=con, b="Seguir" if os.path.exists(base + ".auto.est") and self.conf["sigue"] else "Jugar",
                       pie=("el archivo ya no está" if not hay else pie(r)) + (f" · {s / 3600:.0f} h" if s >= 3600 else f" · {s / 60:.0f} min" if s >= 60 else ""))

    def _base(self, r):
        return os.path.join(self.carp, os.path.splitext(os.path.basename(r))[0])

    def _catalogo(self):
        f, q = self.seg.i and self.seg.i + 1, self.q.text().lower().strip()
        todo = list(self._fichas())
        l = [c for c in todo if (not f or c["tipo"] == f) and all(p in f"{c['n']} {c['q']} {c['d']}".lower() for p in q.split())]
        t = self.conf["vistos"]
        if not f:  # lo que jugaste hace poco va primero
            l.sort(key=lambda c: -t.get(c["id"], {}).get("t", 0))
        ws = []
        for c in l:
            w = Tarjeta(c, self._cara(c))
            w.clic.connect(lambda c=c: self.jugar(c))
            w.menu.connect(lambda g, c=c: self._menu(c, g))
            ws.append(w)
        if not ws:
            ws = [dim("Ningún juego se llama así.")]
        self.rej.poner(ws)
        n = len(self.conf["roms"])
        self.decir(f"{n} juego{'s' * (n != 1)} de tus consolas y ajedrez" if n else "Añade tus juegos de NES y Nintendo 64 con el botón o arrástralos aquí", "Nestopia para NES · mupen64plus para Nintendo 64")

    def _cara(self, c):
        if c["id"] == "ajedrez":
            return self._cara_ajedrez()
        if c["pm"]:
            return QPixmap(c["pm"])
        if c["tipo"] in (2, 3):  # un cartucho con su nombre mientras no haya imagen del juego
            pm = QPixmap(520, 292)
            t = theme.current()
            pm.fill(QColor(t["up2"]))
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#8d9490" if c["tipo"] == 2 else "#5a615d"))
            p.drawRoundedRect(QRectF(130, 24, 260, 268), 14 if c["tipo"] == 2 else 60, 14 if c["tipo"] == 2 else 60)
            p.setBrush(QColor(t["pan"]))
            p.drawRoundedRect(QRectF(152, 74, 216, 150), 8, 8)
            p.setPen(QColor(t["ac"]))
            f = QFont(theme.family())
            f.setPixelSize(22)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(160, 80, 200, 138), Qt.AlignCenter | Qt.TextWordWrap, c["n"][:60])
            p.end()
            return pm
        return None

    def _cara_ajedrez(self):
        import chess.svg
        from PySide6.QtCore import QByteArray
        from PySide6.QtSvg import QSvgRenderer
        from core.ajedrez import mezcla
        t = theme.current()
        pm = QPixmap(528, 296)
        p = QPainter(pm)
        for i in range(32):
            p.fillRect(i % 8 * 66, i // 8 * 74, 66, 74, mezcla(t["ac"], "#f4f1e6", .72) if (i + i // 8) % 2 == 0 else mezcla(t["ac"], "#33443b", .62))
        for s, x, y in (("K", 3, 2), ("q", 5, 1), ("N", 2, 1), ("P", 4, 3), ("p", 6, 2), ("b", 1, 0), ("R", 1, 3)):
            QSvgRenderer(QByteArray(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 45 45">{chess.svg.PIECES[s]}</svg>'.encode())).render(p, QRectF(x * 66 - 2, y * 74 + 2, 70, 70))
        p.end()
        return pm

    def _menu(self, c, g):
        l = [(c["b"], "mas" if c.get("vacia") else "play", lambda: self.jugar(c))]
        if c.get("rom"):
            r = c["rom"]

            def pon(k, v):
                self.conf["roms"][r][k] = v
                self._guarda()
                self._catalogo()

            def texto():
                t, ok = QInputDialog.getMultiLineText(self, c["n"], "De qué trata:", self.conf["roms"][r].get("d", ""))
                ok and pon("d", t.strip())

            def nombre(k, tit, v):
                t, ok = QInputDialog.getText(self, c["n"], tit, text=v)
                ok and pon(k, t.strip())

            def cara():
                f = abrir_archivos(self, "Imagen de la tarjeta", os.path.dirname(r), "Imágenes (*.png *.jpg *.jpeg *.webp)", False)
                f and pon("cara", f)

            def quita():
                if confirma(self, "Quitar del catálogo", f"«{c['n']}» sale del catálogo. El archivo y tus partidas guardadas se quedan donde están.", "Quitar"):
                    self.conf["roms"].pop(r)
                    self._guarda()
                    self._catalogo()
            l += [("Jugar desde el principio", "recargar", lambda: self.jugar(c, True)), None, ("Escribir la descripción…", "lapiz", texto), ("Cambiar el nombre…", "B", lambda: nombre("n", "Nombre:", c["n"])), ("Cambiar el tipo…", "lista", lambda: nombre("q", "Tipo (por ejemplo: Plataformas · 1985):", c["q"])), ("Elegir su imagen…", "darkroom", cara), None, ("Mostrar en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", r)), ("Quitar del catálogo", "x", quita)]
        menu(self, *l).exec(g)

    def anade(self):
        self.mete(abrir_archivos(self, "Añadir juegos", os.path.expanduser("~"), "Juegos (*.nes *.n64 *.z64 *.v64 *.unf *.zip *.NES *.N64 *.Z64 *.V64 *.ZIP)"))

    def anade_carpeta(self):
        d = elegir_carpeta(self, "Carpeta con juegos", os.path.expanduser("~"))
        if d:
            self.mete([os.path.join(a, f) for a, _, fs in os.walk(d) for f in fs if os.path.splitext(f)[1].lower() in EXT][:2000])

    def mete(self, rs):
        n = []
        for r in rs or []:
            e = os.path.splitext(r)[1].lower()
            if e == ".zip":
                try:
                    with zipfile.ZipFile(r) as z:
                        for i in z.infolist():
                            if os.path.splitext(i.filename)[1].lower() in EXT and i.file_size < 130e6:
                                os.makedirs(self.carp + "/roms", exist_ok=True)
                                s = os.path.join(self.carp, "roms", os.path.basename(i.filename))
                                with open(s, "wb") as f:
                                    f.write(z.read(i))
                                n.append(s)
                except (OSError, zipfile.BadZipFile) as x:
                    falla(self, "No se pudo abrir el zip", x)
            elif e in EXT and os.path.isfile(r):
                n.append(os.path.abspath(r))
        for r in n:
            if r not in self.conf["roms"]:
                self.conf["roms"][r] = {"q": ficha(r)}
        if n:
            self._guarda()
            self._catalogo()
            self.decir(f"{len(n)} juego{'s' * (len(n) != 1)} en el catálogo")
        return n

    def dragEnterEvent(self, e):
        if any(os.path.splitext(u.toLocalFile())[1].lower() in {*EXT, ".zip"} for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.mete([u.toLocalFile() for u in e.mimeData().urls()])

    # ------------------------------------------------------------ jugar
    def abrir_ruta(self, r):
        n = self.mete([r])
        if n:
            self.jugar(next(c for c in self._fichas() if c["id"] == n[0]))

    def jugar(self, c, nuevo=False):
        if c.get("vacia"):
            return self.anade()
        if c.get("rom") and not os.path.exists(c["rom"]):
            return falla(self, "No encuentro el juego", f"Ya no está en {c['rom']}")
        self._cierra()
        self.act, self.desde = c, time.time()
        self.conf["vistos"].setdefault(c["id"], {})["t"] = time.time()
        self._guarda()
        self.s_n.setText(c["n"])
        self.s_d.setText(c["q"])
        vaciar(self.s_b)
        self.pag.setCurrentWidget(self.sala)
        bus.reciente("juegos", c["n"], "abrir_id", c["id"])
        if c.get("rom"):
            self.cue.setCurrentWidget(self.emu)
            self.ctl.con = c["con"]
            self.ctl.update()
            self.b_re.setVisible(c["con"] == "nes")
            self.pan.arranca(c["con"], c["rom"], self.carp, self._op(nuevo))
            self.s_b.addWidget(ib("recargar", "Reiniciar la consola", lambda: confirma(self, "Reiniciar", "El juego vuelve a empezar; lo que no hayas guardado se pierde.", "Reiniciar") and self.pan.orden("reinicia")))
            self._momentos()
            self._opciones()
            self._mando()
            self.pan.setFocus()
            bus.suena(dict(app="juegos", titulo=c["n"], artista=CONS[c["con"]], pixmap=None, pausa=self.pausa, parar=lambda: self.pausa(True), estado=lambda: (0, 0, bool(self.pan.p) and not self.pan.pausa)))
        else:
            from core.ajedrez import Ajedrez
            self.aje = Ajedrez()
            self.aje.estado.connect(self.decir)
            self.cue.addWidget(self.aje)
            self.cue.setCurrentWidget(self.aje)
            self.aje.tab.setFocus()
        self.decir(c["n"], "Nestopia" if c.get("con") == "nes" else "mupen64plus" if c.get("con") else "")

    def abrir_id(self, i):
        c = next((c for c in self._fichas() if c["id"] == i), None)
        if c:
            self.jugar(c)

    def _op(self, nuevo=False):
        k = self.conf
        return dict(vol=k["vol"], auto="auto", sigue=k["sigue"] and not nuevo, nitidez=k["nitidez"], sin_parpadeo=k["sin_parpadeo"], forzar=k["forzar"])

    def _dijo(self, d):
        if "e" in d:
            self.decir(d["e"])
            if d.get("fin"):
                self.volver()
                falla(self, "No se pudo jugar", d["e"])
        elif "g" in d and d["g"] != "auto":
            self.decir(f"Momento {d['g']} guardado")
            self._momentos()
        elif "a" in d:
            self.decir("Sigues donde te quedaste" if d["a"] == "auto" else f"Momento {d['a']} cargado")
        elif "listo" in d and self.act and self.act["con"] == "n64":
            self.s_d.setText(f"{self.act['q']} · dibuja {'el procesador' if d['grafica'] == 'procesador' else d['grafica'].split(' (')[0]}")

    def _murio(self, c):
        if c and self.act:
            self.volver()
            falla(self, "El juego se cerró solo", "El emulador falló con este archivo. PachiMicroOS sigue bien; si vuelve a pasar, prueba otra copia del juego.")

    def _cierra(self):
        if self.fuera:
            self.completa()
        if not self.act:
            return
        if self.act.get("rom"):
            self.pan.para()
            if bus.actual and bus.actual.get("app") == "juegos":
                bus.suena(None)
        if self.aje:
            self.aje.cierra()
            self.aje.deleteLater()
            self.aje = None
        v = self.conf["vistos"].setdefault(self.act["id"], {})
        v["s"] = v.get("s", 0) + time.time() - self.desde
        self.act = None
        self._guarda()

    def volver(self):
        self._cierra()
        self.pag.setCurrentWidget(self.cat)
        self._catalogo()

    # ------------------------------------------------------------ mientras juegas
    def pausa(self, si=None):
        if self.pan.p:
            self.pan.pon_pausa(not self.pan.pausa if si is None or not isinstance(si, bool) else si)
            self.b_pa.icono("play" if self.pan.pausa else "pausa", "Seguir (P)" if self.pan.pausa else "Pausa (P)")
            self.pan.setFocus()

    def _mudo(self):
        self._m = not getattr(self, "_m", False)
        self.pan.orden("mudo", self._m)
        self.pan.setFocus()

    def tecla(self, k, baja):
        """Teclas del emulador que no son del mando."""
        if k in (Qt.Key_Backspace, Qt.Key_Tab):
            self.pan.orden("atras" if k == Qt.Key_Backspace else "turbo", baja)
            return True
        f = {Qt.Key_P: self.pausa, Qt.Key_F2: lambda: self.pan.orden("guarda", "1"), Qt.Key_F4: lambda: self.pan.orden("carga", "1"), Qt.Key_F11: self.completa, Qt.Key_M: self._mudo, Qt.Key_Escape: self.completa if self.fuera else self.pausa}.get(k)
        if f and baja:
            f()
        return bool(f)

    def completa(self):
        w = self.pan if self.act and self.act.get("rom") else self.aje
        if self.fuera:
            w, lay = self.fuera
            self.fuera = None
            w.removeEventFilter(self)
            w.setWindowFlags(Qt.Widget)
            lay.insertWidget(0, w, 1) if w is self.pan else (self.cue.addWidget(w), self.cue.setCurrentWidget(w))
            w.show()
        elif w:
            self.fuera = (w, self.izq.layout() if w is self.pan else None)
            (self.cue.removeWidget(w) if w is not self.pan else None)
            w.setParent(None)
            w.setWindowFlags(Qt.Window)
            w.setWindowTitle(f"{self.act['n']} · PachiMicroOS")
            w.installEventFilter(self)
            w.showFullScreen()
        if w:
            w.setFocus()

    def eventFilter(self, o, e):
        if self.fuera and o is self.fuera[0]:
            if e.type() == e.Type.Close:
                e.ignore()
                self.completa()
                return True
            if o is not self.pan and e.type() == e.Type.ShortcutOverride and e.key() in (Qt.Key_F11,):
                self.completa()
                return True
        return False

    def atajo(self, k):
        return False

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_F11 and self.act:
            self.completa()
        else:
            super().keyPressEvent(e)

    def _momentos(self):
        vaciar(self.l_m)
        if not self.act or not self.act.get("rom"):
            return
        b = self._base(self.act["rom"])
        for k in "1234":
            hay = os.path.exists(f"{b}.{k}.est")
            im = QLabel()
            im.setFixedSize(64, 48)
            im.setStyleSheet(f"background: {theme.current()['up']}; border-radius: 4px;")
            if hay and os.path.exists(f"{b}.{k}.jpg"):
                im.setPixmap(QPixmap(f"{b}.{k}.jpg").scaled(64, 48, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
            self.l_m.addLayout(H(im, (V(lab(f"Momento {k}", "b"), dim(datetime.fromtimestamp(os.path.getmtime(f"{b}.{k}.est")).strftime("%d/%m · %H:%M") if hay else "vacío", z=-2), g=1), 1), ib("baja", "Guardar aquí", lambda k=k: (self.pan.orden("guarda", k), self.pan.setFocus()), "sec", 32), *([ib("play", "Seguir desde aquí", lambda k=k: (self.pan.orden("carga", k), self.pan.setFocus()), "pri", 32)] if hay else []), g=8))

    def _opciones(self):
        vaciar(self.l_op)
        self.b_fi.setText(["Tubo suave", "Nítido", "Suave"][self.conf["filtro"]])

        def sw_(t, k, sub=None, otra=False):
            l, s = sw(t, self.conf[k], lambda v: (self.conf.update({k: v}), self._guarda(), self._reabre() if otra else None, self.pan.setFocus()), sub)
            self.l_op.addLayout(l)
        sw_("Seguir donde me quedé", "sigue", "Al abrir el juego otra vez")
        if self.act["con"] == "nes":
            sw_("Sin parpadeo de personajes", "sin_parpadeo", "Quita el límite de la consola", True)
        else:
            self.l_op.addLayout(H((dim("Nitidez"), 1), Seg(["1×", "2×", "3×", "4×"], lambda i: (self.conf.update(nitidez=i + 1), self._guarda(), self._reabre()), self.conf["nitidez"] - 1)))

    def _reabre(self):
        """Aplica una opción que el emulador solo lee al arrancar, sin perder dónde ibas."""
        if self.act and self.act.get("rom"):
            self.pan.arranca(self.act["con"], self.act["rom"], self.carp, {**self._op(), "sigue": True})
            self.pan.setFocus()

    def _m_filtro(self):
        def pon(i):
            self.conf["filtro"] = i
            self._guarda()
            self.b_fi.setText(["Tubo suave", "Nítido", "Suave"][i])
            self.pan.update()
            self.pan.setFocus()
        menu(self, *[(n, None, lambda i=i: pon(i), self.conf["filtro"] == i) for i, n in enumerate(("Tubo suave", "Nítido", "Suave"))]).exec(self.b_fi.mapToGlobal(self.b_fi.rect().topLeft()))

    # ------------------------------------------------------------ controles
    def teclas(self, con, n):
        return self.conf["teclas"].get(con, {}).get(n) or next([int(k) for k in t] for a, _, t, _ in ACC[con] if a == n)

    def botones(self, con, n):
        return self.conf["mando"].get(con, {}).get(n) or next(b for a, _, _, b in ACC[con] if a == n)

    def cambia_teclas(self):
        self.todas_teclas = {con: {k for n, *_ in l for k in self.teclas(con, n)} for con, l in ACC.items()}
        self.ctl.update()
        self._guarda()

    def _mando(self):
        l = self.mandos.todos()
        self.l_pad.setText((f"Mando: {l[0].nombre[:40]}" + (f"\nJugador 2: {l[1].nombre[:40]}" if len(l) > 1 else "")) if l else "Teclado. Si conectas un mando se usa solo; el segundo es el jugador 2.")

    def _asigna(self):
        self.pausa(True)
        Asignar(self, self.ctl.con).exec()
        self.pausa(False)

    def _guarda(self):
        bus.guardar_json(CONF, self.conf)

    def hideEvent(self, e):
        if not self.fuera and self.pan.p and not self.pan.pausa:
            self.pausa(True)

    def closeEvent(self, e):
        self._cierra()
        self._guarda()
        e.accept()
