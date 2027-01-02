"""Emulador de terminal: amplía pyte con pantalla alterna, historial, ratón, pegado seguro y cambio de tamaño sin perder texto."""
import codecs
import copy
import re
from collections import deque

import pyte
from pyte.screens import Cursor, Margins

# lo que pyte no entiende y ensuciaría la pantalla
_RARO = re.compile(r"\x1b\[\?[\d;]*u|\x1b[P_^X][^\x1b]*(?:\x1b(?!\\)[^\x1b]*)*\x1b\\|\x1b\[[<=>][\d;:]*[ -/]*[@-~]|\x1b\[[\d;]* [@-~]|\x1b[=>]")
_FORMA = re.compile(r"\x1b\[(\d*) q")
_DOSP = re.compile(r"\x1b\[[\d;]*:[\d;:]*m")
_COLA = re.compile(r"\x1b(?:[P_^X][^\x1b]*(?:\x1b(?!\\)[^\x1b]*)*\x1b?|\[[<=>?\d;: ]*|)$")


def _subp(m):
    """4:3 (subrayado ondulado) y 38:2::r:g:b a la forma que pyte conoce."""
    o = []
    for p in m[0][2:-1].split(";"):
        q = p.split(":")
        if q[0] in ("38", "48") and len(q) > 2:
            o += [q[0], q[1], *([x or "0" for x in q[-3:]] if q[1] == "2" else q[2:3])]
        elif q[0] not in ("58",):
            o.append("24" if q[0] == "4" and q[1:] == ["0"] else q[0])
    return "\x1b[" + ";".join(o) + "m"


class Flujo(pyte.Stream):
    """Órdenes que le faltan a pyte y usan vim, less, tmux y htop."""
    csi = {**pyte.Stream.csi, "S": "scroll_up", "T": "scroll_down", "b": "repite", "s": "guarda_cursor", "u": "vuelve_cursor"}
    events = pyte.Stream.events | {"scroll_up", "scroll_down", "repite", "guarda_cursor", "vuelve_cursor"}


class Pantalla(pyte.Screen):
    def __init__(self, cols, filas, escribe, tope=10000):
        self.hist, self.tirados, self.otra, self.priv, self.forma = deque(maxlen=tope), 0, None, set(), None
        self.escribe, self.campana, self._resto = escribe, False, ""
        super().__init__(cols, filas)
        self.flujo = Flujo(self)
        self.flujo.use_utf8 = False  # así se respetan los juegos de líneas antiguos
        self.dec = codecs.getincrementaldecoder("utf-8")("replace")

    def entra(self, b):
        t = self._resto + self.dec.decode(b)
        m = _COLA.search(t[-4096:])
        self._resto = ""
        if m and m[0]:
            k = len(t) - len(m[0])
            t, self._resto = t[:k], t[k:]
        for m in _FORMA.finditer(t):
            self.forma = int(m[1] or 0)
        self.flujo.feed(_DOSP.sub(_subp, _RARO.sub("", t)))

    def write_process_input(self, data):
        self.escribe(data.encode())

    def bell(self, *a):
        self.campana = True

    def reset(self):
        self.otra = None
        self.priv = set()
        super().reset()

    # historial
    def _guarda(self, l):
        if self.otra is None:
            if len(self.hist) == self.hist.maxlen:
                self.tirados += 1
            self.hist.append(l)

    def index(self):
        t, b = self.margins or Margins(0, self.lines - 1)
        if self.cursor.y == b and t == 0:
            self._guarda(self.buffer[0])
        super().index()

    def erase_in_display(self, how=0, *a, **k):
        if how == 3:
            self.tirados += len(self.hist)
            self.hist.clear()
            return
        if how == 2 and self.otra is None:  # lo que borra «clear» se puede volver a ver subiendo
            n = max((y for y, l in self.buffer.items() if any(c.data.strip() for c in l.values())), default=-1)
            for y in range(n + 1):
                self._guarda(copy.copy(self.buffer[y]))
        super().erase_in_display(how, *a, **k)

    def scroll_up(self, n=1, *a, **k):
        t, b = self.margins or Margins(0, self.lines - 1)
        for _ in range(min(n or 1, b - t + 1)):
            if t == 0:
                self._guarda(self.buffer[0])
            for y in range(t, b):
                self.buffer[y] = self.buffer[y + 1]
            self.buffer.pop(b, None)
        self.dirty.update(range(self.lines))

    def scroll_down(self, n=1, *a, **k):
        t, b = self.margins or Margins(0, self.lines - 1)
        for _ in range(min(n or 1, b - t + 1)):
            for y in range(b, t, -1):
                self.buffer[y] = self.buffer[y - 1]
            self.buffer.pop(t, None)
        self.dirty.update(range(self.lines))

    def repite(self, n=1, *a, **k):
        x = self.cursor.x - 1
        if x >= 0:
            self.draw(self.buffer[self.cursor.y][x].data * min(n or 1, self.columns * self.lines))

    def guarda_cursor(self, *a, **k):
        self.save_cursor()

    def vuelve_cursor(self, *a, **k):
        self.restore_cursor()

    def resize(self, lines=None, columns=None):
        lines, columns = lines or self.lines, columns or self.columns
        if (lines, columns) == (self.lines, self.columns):
            return
        if lines < self.lines:
            n = max(0, self.cursor.y - lines + 1)
            for _ in range(n):  # las de arriba pasan al historial
                self._guarda(self.buffer[0])
                for y in range(self.lines - 1):
                    self.buffer[y] = self.buffer[y + 1]
                self.buffer.pop(self.lines - 1, None)
            self.cursor.y -= n
            for y in range(lines, self.lines):
                self.buffer.pop(y, None)
        elif self.otra is None and self.hist:
            n = min(lines - self.lines, len(self.hist))
            for y in range(self.lines - 1, -1, -1):
                self.buffer[y + n] = self.buffer[y]
            for y in range(n - 1, -1, -1):
                self.buffer[y] = self.hist.pop()
            self.cursor.y += n
        self.lines, self.columns, self.margins = lines, columns, None
        self.tabstops = set(range(8, columns, 8))
        self.cursor.x = min(self.cursor.x, columns - 1)
        self.cursor.y = min(self.cursor.y, lines - 1)
        self.dirty.update(range(lines))

    # modos privados: pantalla alterna, ratón, pegado
    def set_mode(self, *modos, **k):
        if k.get("private"):
            self.priv.update(modos)
            if {47, 1047, 1049} & set(modos) and self.otra is None:
                self.otra = (self.buffer, copy.copy(self.cursor), self.margins)
                self.buffer = copy.copy(self.buffer)
                self.buffer.clear()
                self.margins = None
                self.dirty.update(range(self.lines))
            modos = [m for m in modos if m not in (3, 47, 1047, 1049)]
        super().set_mode(*modos, **k)

    def reset_mode(self, *modos, **k):
        if k.get("private"):
            self.priv.difference_update(modos)
            if {47, 1047, 1049} & set(modos) and self.otra is not None:
                self.buffer, c, self.margins = self.otra
                self.otra = None
                h = self.cursor.hidden
                self.cursor = Cursor(min(c.x, self.columns - 1), min(c.y, self.lines - 1))
                self.cursor.attrs, self.cursor.hidden = c.attrs, h
                self.dirty.update(range(self.lines))
            modos = [m for m in modos if m not in (3, 47, 1047, 1049)]
        super().reset_mode(*modos, **k)

    def report_device_attributes(self, mode=0, **k):
        if mode == 0 and not k.get("private"):
            self.write_process_input("\x1b[?62;22c")

    def select_graphic_rendition(self, *a, private=False):
        if not private:
            super().select_graphic_rendition(*a)

    # lectura: líneas absolutas, contando historial
    def total(self):
        return len(self.hist) + self.lines

    def linea(self, i):
        h = len(self.hist)
        return self.hist[i] if i < h else self.buffer[i - h]

    def texto(self, i):
        l = self.linea(i)
        return "".join(l[x].data for x in range(max(l, default=-1) + 1)) if l else ""

    def sigue(self, i):
        """La línea llena hasta el borde continúa en la de abajo."""
        return bool(self.linea(i).get(self.columns - 1) and self.linea(i)[self.columns - 1].data.strip())
