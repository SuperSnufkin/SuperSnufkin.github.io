"""Mandos de juego por USB o Bluetooth, leídos directo de Linux (/dev/input/js*)."""
import fcntl
import glob
import os
import struct

from PySide6.QtCore import QObject, QSocketNotifier, QTimer, Signal

# dónde está cada botón según el código que reporta Linux
MODERNO = {"abajo": "b304", "der": "b305", "l": "b310", "r": "b311", "zl": "b312", "zr": "b313", "select": "b314", "start": "b315"}
VIEJO = {"arriba": "b288", "der": "b289", "abajo": "b290", "izq": "b291", "l": "b292", "r": "b293", "zl": "b294", "zr": "b295", "select": "b296", "start": "b297"}
XBOX = ("microsoft", "xbox", "x-box", "xinput", "8bitdo", "logitech gamepad", "gamesir")


class Mando:
    def __init__(self, f):
        self.fd = os.open(f, os.O_RDONLY | os.O_NONBLOCK)
        b = bytearray(1)
        fcntl.ioctl(self.fd, 0x80016A11, b)
        self.na = b[0]
        b = bytearray(128)
        fcntl.ioctl(self.fd, 0x80006A13 + (128 << 16), b)
        self.nombre = bytes(b).split(b"\0")[0].decode(errors="replace").strip() or "Mando"
        b = bytearray(64)
        fcntl.ioctl(self.fd, 0x80406A32, b)
        self.ejes = list(b)
        b = bytearray(1024)
        fcntl.ioctl(self.fd, 0x84006A34, b)
        self.bot = struct.unpack("512H", b)
        self.v = {}
        nuevo = 304 in self.bot[:16] or 305 in self.bot[:16]
        m = {k: [x] for k, x in (MODERNO if nuevo else VIEJO).items()}
        if nuevo:
            x = any(n in self.nombre.lower() for n in XBOX)
            m["izq"], m["arriba"] = (["b307"], ["b308"]) if x else (["b308"], ["b307"])
        der = ("a3", "a4") if 3 in self.ejes[:self.na] and 4 in self.ejes[:self.na] else ("a2", "a5")
        if der[0] == "a3":
            m["zl"].append("a2+")
            m["zr"].append("a5+")
        self.gat = {2, 5} if der[0] == "a3" else set()
        m |= {"carriba": ["a17-", "b544"], "cabajo": ["a17+", "b545"], "cizq": ["a16-", "b546"], "cder": ["a16+", "b547"], "lx-": ["a0-"], "lx+": ["a0+"], "ly-": ["a1-"], "ly+": ["a1+"], "rx-": [der[0] + "-"], "rx+": [der[0] + "+"], "ry-": [der[1] + "-"], "ry+": [der[1] + "+"]}
        self.m = m

    def valor(self, n):
        """De 0 a 1. n: un nombre de los de arriba o lo que mandó el aparato («b304», «a1+»)."""
        return max((self.v.get(x, 0) for x in self.m.get(n, [n])), default=0)


class Remoto:
    """Un teléfono que hace de mando: manda nombres de botones, no códigos."""
    DE = {"up": ("carriba",), "down": ("cabajo",), "left": ("cizq",), "right": ("cder",), "a": ("abajo",), "b": ("izq",), "z": ("zl",), "l": ("l",), "r": ("r",), "start": ("start",), "select": ("select",), "cu": ("ry-",), "cd": ("ry+",), "cl": ("rx-",), "cr": ("rx+",)}

    def __init__(self, nombre):
        self.nombre, self.v = nombre, {}

    def boton(self, b, v):
        for n in self.DE.get(b, ()):
            self.v[n] = 1.0 if v else 0.0

    def eje(self, x, y):
        x, y = max(-1.0, min(1.0, float(x))), max(-1.0, min(1.0, float(y)))
        self.v.update({"lx+": max(0, x), "lx-": max(0, -x), "ly+": max(0, y), "ly-": max(0, -y)})

    def valor(self, n):
        return self.v.get(n, 0)


class _Remotos(QObject):
    cambio = Signal()
    lista = Signal()

    def __init__(self):
        super().__init__()
        self.l = {}


remotos = _Remotos()


class Mandos(QObject):
    cambio = Signal()
    crudo = Signal(str)  # para asignar: lo último que se apretó
    lista = Signal()

    def __init__(self, dueño):
        super().__init__(dueño)
        self.l, self.n = {}, {}
        self.t = QTimer(self, interval=2000)
        self.t.timeout.connect(self.busca)
        self.t.start()
        remotos.cambio.connect(self.cambio)
        remotos.lista.connect(self.lista)
        self.busca()

    def todos(self):
        return [self.l[k] for k in sorted(self.l)] + list(remotos.l.values())

    def busca(self):
        antes = set(self.l)
        for f in glob.glob("/dev/input/js*"):
            if f not in self.l:
                try:
                    self.l[f] = m = Mando(f)
                except OSError:
                    continue
                self.n[f] = n = QSocketNotifier(m.fd, QSocketNotifier.Read, self)
                n.activated.connect(lambda *_, f=f: self._lee(f))
        if set(self.l) != antes:
            self.lista.emit()

    def _lee(self, f):
        m, hubo = self.l.get(f), False
        while m:
            try:
                b = os.read(m.fd, 8 * 64)
            except BlockingIOError:
                break
            except OSError:
                b = b""
            if not b:
                self._fuera(f)
                return
            for i in range(0, len(b) - 7, 8):
                _, v, t, n = struct.unpack_from("<IhBB", b, i)
                ini, t = t & 0x80, t & 0x7F
                if t == 1:
                    k = f"b{m.bot[n]}"
                    m.v[k] = v
                    if v and not ini:
                        self.crudo.emit(k)
                elif t == 2:
                    e = m.ejes[n]
                    if e in m.gat:
                        v = (v + 32767) / 65534
                        m.v[f"a{e}+"] = v
                    else:
                        v /= 32767
                        m.v[f"a{e}+"], m.v[f"a{e}-"] = max(0, v), max(0, -v)
                    if abs(v) > .7 and not ini:
                        self.crudo.emit(f"a{e}{'+' if v > 0 else '-'}")
                hubo = True
        if hubo:
            self.cambio.emit()

    def _fuera(self, f):
        self.n.pop(f).setEnabled(False)
        os.close(self.l.pop(f).fd)
        self.lista.emit()
        self.cambio.emit()
