"""Terminal: varias a la vez en pestañas y mosaico, a la manera de kitty, más un botón para la de tu sistema."""
import os
import re
import shutil
import signal
import subprocess
import time

from PySide6.QtCore import QEvent, QPoint, QRectF, QSocketNotifier, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QApplication, QFrame, QInputDialog, QScrollBar, QSplitter, QStackedWidget, QWidget

from core import bus, theme
from core.paths import data_file
from core.pantalla import Pantalla
from core.system import clean_env
from core.ui import Buscar, Fila, H, Icono, Pagina, V, btn, cabeza, caja, confirma, dim, ib, lab, menu, pri, vaciar

CONF = data_file("terminal.json")
SISTEMA = ("x-terminal-emulator", "xfce4-terminal", "konsole", "gnome-terminal", "kgx", "ptyxis", "mate-terminal", "qterminal", "tilix", "lxterminal", "kitty", "alacritty", "foot", "wezterm", "xterm")
FORMAS = ("Uno y dos", "Columnas", "Filas", "Cuadrícula", "Solo uno")
BASE = ("black", "red", "green", "brown", "blue", "magenta", "cyan", "white")
# negro rojo verde amarillo azul magenta cian blanco, y sus brillantes
GAMAS = {"Tema": None, "Clásica": "#000000 #cd3131 #0dbc79 #e5e510 #2472c8 #bc3fbc #11a8cd #e5e5e5 #666666 #f14c4c #23d18b #f5f543 #3b8eea #d670d6 #29b8db #ffffff".split(),
         "Gruvbox": "#282828 #cc241d #98971a #d79921 #458588 #b16286 #689d6a #a89984 #928374 #fb4934 #b8bb26 #fabd2f #83a598 #d3869b #8ec07c #ebdbb2".split(),
         "Nord": "#3b4252 #bf616a #a3be8c #ebcb8b #81a1c1 #b48ead #88c0d0 #e5e9f0 #4c566a #bf616a #a3be8c #ebcb8b #81a1c1 #b48ead #8fbcbb #eceff4".split()}
URL = re.compile(r"https?://[^\s<>\"'`|\\^{}]+[^\s<>\"'`|\\^{}.,;:!?)\]]")
ESP = {Qt.Key_Up: "A", Qt.Key_Down: "B", Qt.Key_Right: "C", Qt.Key_Left: "D", Qt.Key_Home: "H", Qt.Key_End: "F"}
TIL = {Qt.Key_Insert: 2, Qt.Key_Delete: 3, Qt.Key_PageUp: 5, Qt.Key_PageDown: 6, Qt.Key_F5: 15, Qt.Key_F6: 17, Qt.Key_F7: 18, Qt.Key_F8: 19, Qt.Key_F9: 20, Qt.Key_F10: 21, Qt.Key_F11: 23, Qt.Key_F12: 24}
F14 = {Qt.Key_F1: "P", Qt.Key_F2: "Q", Qt.Key_F3: "R", Qt.Key_F4: "S"}


def terminal_del_sistema():
    return next((t for t in SISTEMA if shutil.which(t, path=clean_env().get("PATH"))), None)


def gama(n):
    if GAMAS.get(n):
        return GAMAS[n]
    t = theme.current()
    osc = QColor(t["bg"]).lightness() < 128
    return [QColor(t["bg"]).lighter(150).name() if osc else "#1d1d1d", "#ff6b6b", "#5fd97a", "#ffb04d", "#6fa8ff", "#d68bff", "#4fd6e0", "#d5ded8", t["dim"], "#ff8f8f", "#8ff0a4", "#ffd27a", "#9cc4ff", "#e6b3ff", "#8ceaf0", "#ffffff"]


class Vista(QWidget):
    """Un shell real con su pantalla."""
    cambio = Signal()
    fin = Signal()
    foco = Signal()

    def __init__(self, app, dir_=None, orden=None):
        super().__init__()
        self.app, self.off, self.sel, self.ancla, self.cache, self.vista, self.halla, self.hi, self.comp, self.muerta = app, 0, None, None, {}, True, [], -1, "", False
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_InputMethodEnabled)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMouseTracking(True)
        self.setCursor(Qt.IBeamCursor)
        self.setMinimumSize(120, 60)
        self.setAcceptDrops(True)
        self.sb = QScrollBar(Qt.Vertical, self)
        self.sb.setCursor(Qt.ArrowCursor)
        self.sb.valueChanged.connect(self._baja)
        self.cola, self.p = b"", None
        self.s = Pantalla(80, 24, self.escribe, app.conf["historial"])
        self.letra()
        self.par = QTimer(self, interval=550)
        self.par.timeout.connect(self._parpadea)
        self.t_p = QTimer(self, singleShot=True, interval=16)
        self.t_p.timeout.connect(self._refresca)
        self._lanza(dir_, orden)
        theme.manager.changed.connect(self._tema)

    def _lanza(self, d, orden):
        from ptyprocess import PtyProcess
        env = {**clean_env(), "TERM": "xterm-256color", "COLORTERM": "truecolor", "TERM_PROGRAM": "PachiMicroOS"}
        env.pop("LINES", None)
        env.pop("COLUMNS", None)
        sh = self.app.conf["shell"] or env.get("SHELL") or shutil.which("bash") or "/bin/sh"
        self.shell = sh if shutil.which(sh) else "/bin/sh"
        self.p = PtyProcess.spawn([self.shell, *(["-c", orden] if orden else [])], cwd=d if d and os.path.isdir(d) else os.path.expanduser("~"), env=env, dimensions=(self.s.lines, self.s.columns))
        os.set_blocking(self.p.fd, False)
        self.n = QSocketNotifier(self.p.fd, QSocketNotifier.Read, self)
        self.n.activated.connect(self._lee)
        self.nw = QSocketNotifier(self.p.fd, QSocketNotifier.Write, self)
        self.nw.setEnabled(False)
        self.nw.activated.connect(self._vacia)

    # ------------------------------------------------------------ proceso
    def _lee(self, *_):
        t, h = time.perf_counter(), self.s.tirados + len(self.s.hist)
        while time.perf_counter() - t < .012:  # un ratito y se devuelve el mando a la ventana
            try:
                b = os.read(self.p.fd, 8192)
            except BlockingIOError:
                break
            except OSError:
                b = b""
            if not b:
                return self._termina()
            self.s.entra(b)
        if self.off:  # si estás leyendo más arriba, el texto no se mueve
            self.off = min(len(self.s.hist), self.off + self.s.tirados + len(self.s.hist) - h)
        if self.s.campana:
            self.s.campana = False
            self.app.suena(self)
        if not self.t_p.isActive():
            self.t_p.start()

    def _termina(self):
        self.n.setEnabled(False)
        self.nw.setEnabled(False)
        self.muerta = True
        self._refresca()
        self.fin.emit()

    def escribe(self, b):
        if self.muerta or self.p is None:
            return
        self.cola += b
        self._vacia()

    def _vacia(self, *_):
        try:
            while self.cola:
                n = os.write(self.p.fd, self.cola[:4096])
                self.cola = self.cola[n:]
        except BlockingIOError:
            pass
        except OSError:
            self.cola = b""
        self.nw.setEnabled(bool(self.cola))

    def frente(self):
        """(pid, nombre) del programa que está al frente."""
        try:
            g = os.tcgetpgrp(self.p.fd)
            with open(f"/proc/{g}/comm") as f:
                return g, f.read().strip()
        except OSError:
            return self.p.pid, os.path.basename(self.shell)

    def ocupada(self):
        return not self.muerta and self.frente()[0] != self.p.pid

    def dir(self):
        try:
            return os.readlink(f"/proc/{self.p.pid}/cwd")
        except OSError:
            return os.path.expanduser("~")

    def titulo(self):
        d = self.dir()
        h = os.path.expanduser("~")
        return f"{self.frente()[1]} · {'~' + d[len(h):] if d == h or d.startswith(h + '/') else d}"

    def matar(self):
        self.n.setEnabled(False)
        self.nw.setEnabled(False)
        if not self.muerta:
            self.muerta = True
            for s in (signal.SIGHUP, signal.SIGCONT):
                try:
                    os.killpg(os.getpgid(self.p.pid), s)
                    g = os.tcgetpgrp(self.p.fd)
                    os.killpg(g, s)
                except OSError:
                    pass
        try:
            self.p.close(force=True)
        except Exception:
            pass

    # ------------------------------------------------------------ medidas
    def letra(self):
        fam = self.app.conf["letra"] or theme.family()
        f = QFont(fam)
        f.setStyleHint(QFont.Monospace)
        f.setPixelSize(self.app.conf["tam"] or theme.font_size() + 1)
        f.setHintingPreference(QFont.PreferFullHinting)
        m = QFontMetricsF(f)
        a = m.horizontalAdvance("M")
        self.cw = max(4, round(a))
        f.setLetterSpacing(QFont.AbsoluteSpacing, self.cw - a)
        self.f, self.ch, self.asc = f, max(8, round(m.ascent() + m.descent() * 1.1)), round(m.ascent())
        self.ff = {}
        for b in (0, 1):
            for i in (0, 1):
                g = QFont(f)
                g.setBold(bool(b))
                g.setItalic(bool(i))
                g.setLetterSpacing(QFont.AbsoluteSpacing, 0)
                g.setLetterSpacing(QFont.AbsoluteSpacing, self.cw - QFontMetricsF(g).horizontalAdvance("M"))
                self.ff[(b, i)] = g
        self._tema()
        self._mide()

    def _tema(self, *_):
        t = theme.current()
        self.g = gama(self.app.conf["gama"])
        b = QColor(t["bg"])
        self.bg, self.ink = (b.darker(140) if b.lightness() < 60 else b.darker(170)), theme.color("ink")
        self.cols = {n: QColor(c) for n, c in zip(BASE, self.g)}
        self.cols.update({"bright" + n: QColor(c) for n, c in zip(BASE, self.g[8:])})
        self.cols.update({"brightyellow": QColor(self.g[11]), "bfightmagenta": QColor(self.g[13])})
        self.cache.clear()
        self.update()

    def resizeEvent(self, e):
        self.sb.setGeometry(self.width() - 10, 0, 10, self.height())
        self._mide()

    def _mide(self):
        c, l = max(8, (self.width() - 26) // self.cw), max(2, (self.height() - 14) // self.ch)
        if (l, c) != (self.s.lines, self.s.columns):
            self.s.resize(l, c)
            self.off, self.sel = 0, None
            if self.p and not self.muerta:
                try:
                    self.p.setwinsize(l, c)
                except OSError:
                    pass
        self.cache.clear()
        self._refresca()

    def _refresca(self):
        h = len(self.s.hist)
        self.sb.blockSignals(True)
        self.sb.setRange(0, h)
        self.sb.setPageStep(self.s.lines)
        self.sb.setValue(h - self.off)
        self.sb.blockSignals(False)
        self.sb.setVisible(h > 0 and self.s.otra is None)
        for y in self.s.dirty:
            self.cache.pop(y, None)
        self.s.dirty.clear()
        self.update()

    def _baja(self, v):
        self.off = len(self.s.hist) - v
        self.update()

    def mueve(self, n):
        self.off = max(0, min(len(self.s.hist), self.off + n))
        self._refresca()

    # ------------------------------------------------------------ dibujo
    def color(self, n, fondo=False):
        if n == "default":
            return self.bg if fondo else self.ink
        c = self.cols.get(n)
        if c is None:
            c = self.cols[n] = QColor("#" + n) if re.fullmatch("[0-9a-f]{6}", n) else self.ink
        return c

    def _trozos(self, l):
        """Una línea partida en tramos del mismo estilo: [(columna, celdas, texto, estilo)]."""
        o, n = [], self.s.columns
        x, fin = 0, max(l, default=-1) + 1
        while x < min(fin, n):
            c = l[x]
            e = c[1:]
            t, x0, raro = c.data, x, False
            x += 1
            raro = len(t) == 1 and ord(t) > 0x2e7f or len(t) != 1
            while x < min(fin, n):
                d = l[x]
                if d[1:] != e or d.data == "" and not raro or d.data and (ord(d.data[0]) > 0x2e7f or len(d.data) > 1 or raro):
                    break
                t += d.data
                x += 1
            o.append((x0, x - x0, t, e))
        return o

    def paintEvent(self, ev):
        p = QPainter(self)
        r = ev.rect()
        p.fillRect(r, self.bg)
        s, cw, ch, h = self.s, self.cw, self.ch, len(self.s.hist)
        y0 = h - self.off
        sel = self._rango()
        for y in range(s.lines):
            py = 7 + y * ch
            if py + ch < r.top() or py > r.bottom():
                continue
            i = y0 + y
            k = i - h
            tr = self.cache.get(k) if k >= 0 else None
            if tr is None:
                tr = self._trozos(s.linea(i))
                if k >= 0:
                    self.cache[k] = tr
            for x, n, t, (fg, bg, neg, ita, sub, tac, inv, *_) in tr:
                a, b = self.color(fg), self.color(bg, True)
                if neg and fg in BASE and self.app.conf["brillo"]:
                    a = self.color("bright" + fg)
                if inv:
                    a, b = b, a
                if b is not self.bg:
                    p.fillRect(13 + x * cw, py, n * cw, ch, b)
                if t.strip():
                    p.setFont(self.ff[(int(neg), int(ita))])
                    p.setPen(a)
                    if len(t) == 1 and "\u2500" <= t <= "\u259f" or t[0] in "─│█▀▄▌▐░▒▓━┃═║" and len(set(t)) == 1 and t[0] in "█▀▄▌▐─━":
                        self._bloque(p, 13 + x * cw, py, t, a)
                    else:
                        p.drawText(QPoint(13 + x * cw, py + self.asc), t)
                if sub or tac:
                    p.setPen(a)
                    yy = py + (self.asc + 2 if sub else int(self.asc * .65))
                    p.drawLine(13 + x * cw, yy, 12 + (x + n) * cw, yy)
            # selección y búsqueda
            ii = i + s.tirados
            if sel and sel[0][0] <= ii <= sel[1][0]:
                a = sel[0][1] if ii == sel[0][0] else 0
                b = sel[1][1] if ii == sel[1][0] else s.columns
                c = QColor(theme.current()["ac"])
                c.setAlpha(80)
                p.fillRect(13 + a * cw, py, (b - a) * cw, ch, c)
            for j, (l, a, b) in enumerate(self.halla):
                if l == ii:
                    c = QColor(theme.current()["warm"])
                    c.setAlpha(170 if j == self.hi else 80)
                    p.fillRect(13 + a * cw, py, (b - a) * cw, ch, c)
        # cursor
        cy = s.cursor.y + self.off
        if cy < s.lines and not s.cursor.hidden and not self.muerta:
            q = QRectF(13 + min(s.cursor.x, s.columns - 1) * cw, 7 + cy * ch, cw, ch)
            c = theme.color("ac")
            f = {1: 0, 2: 0, 3: 1, 4: 1, 5: 2, 6: 2}.get(s.forma, self.app.conf["cursor"])
            if not self.hasFocus():
                p.setPen(c)
                p.drawRect(q.adjusted(0, 0, -1, -1))
            elif self.vista or self.comp:
                if f == 0:
                    p.fillRect(q, c)
                    d = s.buffer[s.cursor.y][min(s.cursor.x, s.columns - 1)]
                    if d.data.strip():
                        p.setFont(self.ff[(int(d.bold), int(d.italics))])
                        p.setPen(self.bg)
                        p.drawText(QPoint(int(q.x()), int(q.y()) + self.asc), d.data)
                else:
                    p.fillRect(QRectF(q.x(), q.bottom() - 2, cw, 2) if f == 1 else QRectF(q.x(), q.y(), 2, ch), c)
            if self.comp:
                p.fillRect(QRectF(q.x(), q.y(), cw * len(self.comp), ch), theme.color("up2"))
                p.setPen(self.ink)
                p.drawText(QPoint(int(q.x()), int(q.y()) + self.asc), self.comp)
        if self.muerta:
            p.setFont(self.f)
            p.setPen(theme.color("dim"))
            p.drawText(self.rect().adjusted(0, 0, -16, -8), Qt.AlignRight | Qt.AlignBottom, "terminó · Intro para empezar otra")

    def _bloque(self, p, x, y, t, c):
        """Líneas y bloques dibujados a mano, para que las cajas de los programas queden unidas."""
        w, h = self.cw, self.ch
        d = t[0]
        R = {"█": (0, 0, 1, 1), "▀": (0, 0, 1, .5), "▄": (0, .5, 1, .5), "▌": (0, 0, .5, 1), "▐": (.5, 0, .5, 1), **{chr(0x2581 + i): (0, 1 - (i + 1) / 8, 1, (i + 1) / 8) for i in range(7)}, **{chr(0x2589 + i): (0, 0, 1 - (i + 1) / 8, 1) for i in range(7)}}
        L = {"─": "lr", "│": "ud", "┌": "rd", "┐": "ld", "└": "ru", "┘": "lu", "├": "udr", "┤": "udl", "┬": "lrd", "┴": "lru", "┼": "lrud", "╭": "rd", "╮": "ld", "╰": "ru", "╯": "lu", "╴": "l", "╵": "u", "╶": "r", "╷": "d", "━": "LR", "┃": "UD", "┏": "RD", "┓": "LD", "┗": "RU", "┛": "LU", "┣": "UDR", "┫": "UDL", "┳": "LRD", "┻": "LRU", "╋": "LRUD"}
        for k in range(len(t)):
            X = x + k * w
            if d in R:
                a, b, e, f = R[d]
                p.fillRect(QRectF(X + a * w, y + round(b * h), e * w, h - round(b * h) if b + f == 1 else round(f * h)), c)
            elif d in "░▒▓":
                q = QColor(c)
                q.setAlpha({"░": 64, "▒": 128, "▓": 192}[d])
                p.fillRect(X, y, w, h, q)
            elif d in L:
                g = 2 if L[d].isupper() else 1
                mx, my = X + w // 2, y + h // 2
                for z in L[d].lower():
                    p.fillRect(*{"l": (X, my, w // 2 + g, g), "r": (mx, my, w - w // 2, g), "u": (mx, y, g, h // 2 + g), "d": (mx, my, g, h - h // 2)}[z], c)
            else:
                p.drawText(QPoint(X, y + self.asc), d)

    def _parpadea(self):
        if self.hasFocus() and self.app.conf["parpadeo"] and self.isVisible():
            self.vista = not self.vista
            self.update(0, 7 + (self.s.cursor.y + self.off) * self.ch - 1, self.width(), self.ch + 2)

    def _despierta(self):
        self.vista = True
        self.par.start()

    def focusInEvent(self, e):
        self._despierta()
        self.foco.emit()
        if 1004 in self.s.priv:
            self.escribe(b"\x1b[I")
        self.update()

    def focusOutEvent(self, e):
        self.par.stop()
        if 1004 in self.s.priv:
            self.escribe(b"\x1b[O")
        self.update()

    # ------------------------------------------------------------ teclado
    def event(self, e):
        if e.type() == QEvent.ShortcutOverride and not self.muerta:
            e.accept()  # aquí Ctrl+W, Ctrl+K o «/» son del shell
            return True
        if e.type() == QEvent.KeyPress and e.key() in (Qt.Key_Tab, Qt.Key_Backtab):
            self.keyPressEvent(e)
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        k, m = e.key(), e.modifiers()
        if self.app.tecla(k, m):
            return
        if self.muerta:
            if k in (Qt.Key_Return, Qt.Key_Enter):
                self.app.renace(self)
            return
        b = self.codigo(k, m, e.text())
        if b:
            self._despierta()
            if self.off:
                self.off = 0
                self._refresca()
            self.sel = None
            self.app.teclea(self, b)

    def codigo(self, k, m, t):
        """Lo que una tecla le manda al programa."""
        c, a, s = bool(m & Qt.ControlModifier), bool(m & Qt.AltModifier), bool(m & Qt.ShiftModifier)
        n = 1 + s + 2 * a + 4 * c
        if k in ESP:
            return (f"\x1b[1;{n}{ESP[k]}" if n > 1 else f"\x1b{'O' if 1 in self.s.priv else '['}{ESP[k]}").encode()
        if k in F14:
            return (f"\x1b[1;{n}{F14[k]}" if n > 1 else f"\x1bO{F14[k]}").encode()
        if k in TIL:
            return f"\x1b[{TIL[k]}{f';{n}' if n > 1 else ''}~".encode()
        e = b"\x1b" if a else b""
        if k in (Qt.Key_Return, Qt.Key_Enter):
            return e + b"\r"
        if k == Qt.Key_Backspace:
            return e + (b"\x08" if c else b"\x7f")
        if k == Qt.Key_Backtab or k == Qt.Key_Tab and s:
            return b"\x1b[Z"
        if k == Qt.Key_Tab:
            return e + b"\t"
        if k == Qt.Key_Escape:
            return e + b"\x1b"
        if c:
            if Qt.Key_A <= k <= Qt.Key_Z:
                return e + bytes([k - 64])
            x = {Qt.Key_Space: 0, Qt.Key_2: 0, Qt.Key_At: 0, Qt.Key_BracketLeft: 27, Qt.Key_3: 27, Qt.Key_Backslash: 28, Qt.Key_4: 28, Qt.Key_BracketRight: 29, Qt.Key_5: 29, Qt.Key_6: 30, Qt.Key_Slash: 31, Qt.Key_Underscore: 31, Qt.Key_Minus: 31, Qt.Key_7: 31}.get(k)
            if x is not None:
                return e + bytes([x])
        return e + t.encode() if t else b""

    def inputMethodEvent(self, e):
        self.comp = e.preeditString()
        if e.commitString():
            self.app.teclea(self, e.commitString().encode())
        self.update()

    def inputMethodQuery(self, q):
        if q == Qt.ImCursorRectangle:
            return QRectF(13 + self.s.cursor.x * self.cw, 7 + self.s.cursor.y * self.ch, self.cw, self.ch).toRect()
        return super().inputMethodQuery(q)

    def pega(self, t):
        t = t.replace("\r\n", "\r").replace("\n", "\r")
        if not t:
            return
        if 2004 in self.s.priv:
            t = "\x1b[200~" + t.replace("\x1b", "") + "\x1b[201~"
        elif "\r" in t.rstrip("\r") and not confirma(self, "Pegar varias líneas", "Cada línea se ejecutará en cuanto la pegues:\n\n" + t.replace("\r", "\n")[:500], "Pegar"):
            return
        self.app.teclea(self, t.encode())

    # ------------------------------------------------------------ ratón
    def _celda(self, p):
        """(línea absoluta, columna)."""
        y = max(0, min(self.s.lines - 1, int((p.y() - 7) // self.ch)))
        return len(self.s.hist) - self.off + y + self.s.tirados, max(0, min(self.s.columns, round((p.x() - 13) / self.cw))), max(0, min(self.s.columns - 1, int((p.x() - 13) // self.cw))), y

    def _raton(self, e, b, suelta=False, mueve=False):
        """Pasa el ratón al programa si lo pidió (htop, vim, mc…). Con Mayús siempre es para seleccionar."""
        v = self.s.priv & {1000, 1002, 1003}
        if not v or e.modifiers() & Qt.ShiftModifier or self.off:
            return False
        if mueve and not (1003 in v or 1002 in v and b != 3):
            return True
        _, _, x, y = self._celda(e.position())
        b += 32 * mueve + 8 * bool(e.modifiers() & Qt.AltModifier) + 16 * bool(e.modifiers() & Qt.ControlModifier)
        if 1006 in self.s.priv:
            self.escribe(f"\x1b[<{b};{x + 1};{y + 1}{'m' if suelta else 'M'}".encode())
        elif x < 222 and y < 222:
            self.escribe(b"\x1b[M" + bytes([32 + (3 if suelta else b), 33 + x, 33 + y]))
        return True

    BOT = {Qt.LeftButton: 0, Qt.MiddleButton: 1, Qt.RightButton: 2}

    def mousePressEvent(self, e):
        self.setFocus()
        if e.button() == Qt.LeftButton and e.modifiers() & Qt.ControlModifier:
            u = self._url(e.position())
            if u:
                return bus.abrir("navegador", "abrir_url", u)
        if e.button() in self.BOT and self._raton(e, self.BOT[e.button()]):
            return
        if e.button() == Qt.LeftButton:
            l, c, _, _ = self._celda(e.position())
            if e.modifiers() & Qt.ShiftModifier and self.ancla:
                self.sel = (self.ancla, (l, c))
            else:
                self.ancla, self.sel = (l, c), None
            if getattr(self, "_tri", 0) > time.time():
                self.sel = ((l, 0), (l, self.s.columns))
            self.update()
        elif e.button() == Qt.MiddleButton:
            self.pega(QGuiApplication.clipboard().text(QGuiApplication.clipboard().Mode.Selection) or QGuiApplication.clipboard().text())
        elif e.button() == Qt.RightButton:
            self.app.menu_de(self, e.globalPosition().toPoint(), self._url(e.position()))

    def mouseDoubleClickEvent(self, e):
        if e.button() != Qt.LeftButton or self._raton(e, 0):
            return
        l, _, c, _ = self._celda(e.position())
        t = self._celdas(l)
        a = b = c
        ok = lambda x: 0 <= x < len(t) and (t[x] == "" or re.match(r"[\w./~@:%+#?=&-]", t[x]))
        while ok(a - 1):
            a -= 1
        while ok(b):
            b += 1
        self.ancla, self.sel = (l, a), ((l, a), (l, max(b, a + 1)))
        self._tri = time.time() + .4
        self._copia_sel()
        self.update()

    def mouseMoveEvent(self, e):
        b = next((v for k, v in self.BOT.items() if e.buttons() & k), 3)
        if self._raton(e, b, mueve=True):
            return self.setCursor(Qt.ArrowCursor)
        if e.buttons() & Qt.LeftButton and self.ancla:
            if e.position().y() < 0:
                self.mueve(1)
            elif e.position().y() > self.height():
                self.mueve(-1)
            l, c, _, _ = self._celda(e.position())
            self.sel = (self.ancla, (l, c)) if (l, c) != self.ancla else None
            self.update()
        self.setCursor(Qt.PointingHandCursor if e.modifiers() & Qt.ControlModifier and self._url(e.position()) else Qt.IBeamCursor)

    def mouseReleaseEvent(self, e):
        if e.button() in self.BOT and self._raton(e, self.BOT[e.button()], True):
            return
        if e.button() == Qt.LeftButton and self.sel:
            self._copia_sel()

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if e.modifiers() & Qt.ControlModifier:
            return self.app.zoom(1 if d > 0 else -1)
        if not d or self._raton(e, 64 if d > 0 else 65):
            return
        if self.s.otra is not None:  # less, man, vim: la rueda son flechas
            return self.escribe((self.codigo(Qt.Key_Up if d > 0 else Qt.Key_Down, Qt.NoModifier, "")) * 3)
        self.mueve(round(d / 40) or (1 if d > 0 else -1))

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        import shlex
        f = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        self.pega(" ".join(map(shlex.quote, f)) + " " if f else e.mimeData().text())
        self.setFocus()

    # ------------------------------------------------------------ texto
    def _rango(self):
        return tuple(sorted(self.sel)) if self.sel else None

    def _celdas(self, l):
        i = l - self.s.tirados
        if not 0 <= i < self.s.total():
            return []
        q = self.s.linea(i)
        return [q[x].data if x in q else " " for x in range(self.s.columns)]

    def elegido(self):
        r = self._rango()
        if not r:
            return ""
        o = ""
        for l in range(r[0][0], r[1][0] + 1):
            a, b = r[0][1] if l == r[0][0] else 0, r[1][1] if l == r[1][0] else self.s.columns
            t = "".join(self._celdas(l)[a:b])
            i = l - self.s.tirados
            o += t.rstrip() if b == self.s.columns else t
            if l < r[1][0] and not (0 <= i < self.s.total() and self.s.sigue(i)):
                o += "\n"
        return o

    def _copia_sel(self):
        c = QGuiApplication.clipboard()
        if self.sel and c.supportsSelection():
            c.setText(self.elegido(), c.Mode.Selection)

    def _url(self, p):
        l, _, c, _ = self._celda(p)
        i = l - self.s.tirados
        if not 0 <= i < self.s.total():
            return None
        a = i
        while a and self.s.sigue(a - 1) and i - a < 6:
            a -= 1
        t, n = "", a
        while n < self.s.total() and n - a < 12:
            t += "".join((x or " ")[:1] for x in self._celdas(n + self.s.tirados))
            if not self.s.sigue(n):
                break
            n += 1
        k = (i - a) * self.s.columns + c
        return next((m[0] for m in URL.finditer(t) if m.start() <= k < m.end()), None)

    def busca(self, t):
        self.halla, self.hi = [], -1
        if t:
            for i in range(self.s.total()):
                q = "".join((x or "\0")[:1] for x in self._celdas(i + self.s.tirados)).lower()
                k = q.find(t.lower())
                while k >= 0:
                    self.halla.append((i + self.s.tirados, k, k + len(t)))
                    k = q.find(t.lower(), k + 1)
            self.hi = len(self.halla)
            self.siguiente(-1)
        self.update()
        return len(self.halla)

    def siguiente(self, d):
        if self.halla:
            self.hi = (self.hi + d) % len(self.halla)
            i = self.halla[self.hi][0] - self.s.tirados
            self.off = max(0, min(len(self.s.hist), len(self.s.hist) - i + self.s.lines // 2))
            self._refresca()

    def todo(self):
        o = ""
        for i in range(self.s.total()):
            o += self.s.texto(i).rstrip() + ("" if self.s.sigue(i) else "\n")
        return o.strip("\n") + "\n"


class Marco(QFrame):
    """Un panel del mosaico: su barra con nombre y la terminal."""

    def __init__(self, app, v):
        super().__init__()
        self.v, self.app = v, app
        v.marco = self
        self.t = dim("", corta=True)
        self.t.setTextFormat(Qt.PlainText)
        self.b = caja(H(Icono("terminal", 13, "ac"), (self.t, 1), ib("rect", "Agrandar (Ctrl+Mayús+Z)", lambda: app.solo(v), d=24, z=11), ib("x", "Cerrar (Ctrl+Mayús+W)", lambda: app.quita(v), d=24, z=11), g=8, m=(12, 2, 6, 2)), "pan")
        self.b.setFixedHeight(28)
        self.b.setStyleSheet('QFrame[fondo="pan"] { border-top-left-radius: 8px; border-top-right-radius: 8px; }')
        self.setLayout(V(self.b, (v, 1), m=(1, 1, 1, 6)))
        self.pinta()

    def pinta(self, t=None):
        if t is not None:
            self.t.setText(t)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        act = self.app.v is self.v
        p.setPen(QPen(theme.color("ac" if act else "line"), 1))
        p.setBrush(self.v.bg)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 9, 9)


class Terminal(Pagina):
    def __init__(self):
        super().__init__()
        self.conf = {"gama": "Tema", "tam": 0, "letra": "", "cursor": 0, "parpadeo": True, "brillo": True, "historial": 10000, "shell": "", "forma": 0, "sesion": [], **bus.leer_json(CONF, {})}
        self.pes, self.i, self.v, self.difunde = [], 0, None, False
        self._arma()
        for s in self.conf["sesion"][:8]:
            self.nueva(s["dirs"][0] if s["dirs"] else None, s.get("nombre"), s.get("forma", 0), ver=False)
            for d in s["dirs"][1:6]:
                self._anade(self.pes[-1], d)
        if not self.pes:
            self.nueva(ver=False)
        self.ver(0)
        self.t = QTimer(self, interval=1200)
        self.t.timeout.connect(self._titulos)
        self.t.start()
        self._titulos()
        theme.manager.changed.connect(lambda *_: [v.letra() for v in self.todas()])

    def _arma(self):
        self.sis = terminal_del_sistema()
        self.b_f = btn(FORMAS[0], "abajo", None, tip="Acomodo de los paneles (Ctrl+Mayús+L)")
        self.b_f.clicked.connect(lambda: menu(self, *[(n, None, lambda i=i: self.forma(i), i == self.pes[self.i]["forma"]) for i, n in enumerate(FORMAS)]).exec(self.b_f.mapToGlobal(self.b_f.rect().bottomLeft())))
        self.l_p = H(g=4)
        self.b_aj = ib("ajustes", "Ajustes", lambda: self._ajustes().exec(self.b_aj.mapToGlobal(self.b_aj.rect().bottomLeft())), "")
        self.q = Buscar("Buscar en la terminal", lambda *_: self.q_n.setText(f"{self.v.busca(self.q.text()) or 'nada'}" if self.q.text() else ""), lambda *_: self.v.siguiente(-1))
        self.q_n = dim("")
        self.w_q = caja(H((self.q, 1), self.q_n, ib("arriba", "Anterior", lambda: self.v.siguiente(-1), d=30), ib("abajo", "Siguiente", lambda: self.v.siguiente(1), d=30), ib("x", "Cerrar (Esc)", self._fin_busca, d=30), g=4))
        self.w_q.hide()
        self.q.installEventFilter(self)
        self.cen = QStackedWidget()
        at = H(g=8)
        for k, n in (("Ctrl Mayús T", "terminal nueva"), ("Ctrl Mayús Intro", "dividir"), ("Ctrl Mayús F", "buscar"), ("Ctrl + rueda", "tamaño de letra")):
            e = lab(k, "b", z=-2)
            e.setStyleSheet(f"background: {theme.current()['up']}; border-radius: 4px; padding: 3px 6px;")
            at.addWidget(e)
            at.addWidget(dim(n))
            at.addSpacing(12)
        at.addStretch()
        self.ay = caja(at)
        self.setLayout(V(cabeza("terminal", self.b_f, pri("Abrir terminal del sistema", "terminal", self.del_sistema, f"Abre {self.sis}" if self.sis else "No encontré ninguna instalada")), H(self.l_p, ib("mas", "Terminal nueva (Ctrl+Mayús+T)", lambda: self.nueva(self.v.dir()), d=32), None, ib("dividir", "Dividir (Ctrl+Mayús+Intro)", self.divide, ""), ib("buscar", "Buscar (Ctrl+Mayús+F)", self._busca, ""), self.b_aj, g=5), self.w_q, (self.cen, 1), self.ay, g=10, m=(20, 8, 20, 10)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.ay.setVisible(self.width() > 860 and self.height() > 480)

    # ------------------------------------------------------------ pestañas y paneles
    def todas(self):
        return [v for t in self.pes for v in t["l"]]

    def _crea(self, d=None, orden=None):
        v = Vista(self, d, orden)
        v.fin.connect(lambda: QTimer.singleShot(0, lambda: self._acabo(v)))
        v.foco.connect(lambda: self._activa(v))
        Marco(self, v)
        return v

    def nueva(self, d=None, nombre=None, forma=None, ver=True, orden=None):
        w = QWidget()
        w.setLayout(V())
        v = self._crea(d, orden)
        self.pes.append(dict(w=w, l=[v], act=v, nombre=nombre, forma=self.conf["forma"] if forma is None else forma, aviso=False))
        self.cen.addWidget(w)
        self._acomoda(self.pes[-1])
        if ver:
            self.ver(len(self.pes) - 1)
        return v

    def _anade(self, t, d=None):
        v = self._crea(d)
        t["l"].append(v)
        t["act"] = v
        if t["forma"] == 4:
            t["forma"] = 0
        self._acomoda(t)
        return v

    def divide(self):
        t = self.pes[self.i]
        if len(t["l"]) >= 9:
            return self.decir("Nueve paneles por pestaña; abre otra")
        v = self._anade(t, self.v.dir())
        self._activa(v)
        v.setFocus()

    def _acomoda(self, t):
        """Reparte los paneles según la forma elegida; los bordes se arrastran."""
        lay, l, f = t["w"].layout(), t["l"], t["forma"]
        for v in l:
            v.marco.setParent(t["w"])
        viejo = lay.takeAt(0)
        if viejo and viejo.widget():
            viejo.widget().hide()
            viejo.widget().deleteLater()

        def caj(ori, ws):
            s = QSplitter(ori)
            s.setHandleWidth(8)
            s.setChildrenCollapsible(False)
            s.setStyleSheet("QSplitter::handle { background: transparent; }")
            for w in ws:
                s.addWidget(w)
            s.setSizes([1000] * len(ws))
            return s
        m = [v.marco for v in l]
        Ho, Ve = Qt.Horizontal, Qt.Vertical
        if f == 4:
            r = caj(Ho, [t["act"].marco])
        elif len(m) == 1 or f == 1:
            r = caj(Ho, m)
        elif f == 2:
            r = caj(Ve, m)
        elif f == 0:
            r = caj(Ho, [m[0], caj(Ve, m[1:])])
            r.setSizes([1150, 1000])
        else:
            n = round(len(m) ** .5 + .49)
            r = caj(Ve, [caj(Ho, m[i:i + n]) for i in range(0, len(m), n)])
        lay.addWidget(r)
        for v in l:
            v.marco.setVisible(f != 4 or v is t["act"])
        self.b_f.setText(FORMAS[self.pes[self.i]["forma"]] if self.pes else "")

    def forma(self, i):
        self.pes[self.i]["forma"] = self.conf["forma"] = i
        self._acomoda(self.pes[self.i])
        self.v.setFocus()

    def solo(self, v):
        t = self.pes[self.i]
        t["act"] = self.v = v
        if t["forma"] == 4:
            t["forma"] = t.pop("antes", 0)
        else:
            t["antes"], t["forma"] = t["forma"], 4
        self._acomoda(t)
        v.setFocus()

    def _activa(self, v):
        t = next((t for t in self.pes if v in t["l"]), None)
        if not t:
            return
        a, t["act"], self.v = self.v, v, v
        for x in (a, v):
            try:
                x and x.marco.update()
            except RuntimeError:
                pass
        self._estado()

    def ver(self, i):
        self.i = max(0, min(i, len(self.pes) - 1))
        t = self.pes[self.i]
        t["aviso"] = False
        self.cen.setCurrentWidget(t["w"])
        self._activa(t["act"])
        t["act"].setFocus()
        self.b_f.setText(FORMAS[t["forma"]])
        self._pestanas()

    def _nombre(self, i):
        t = self.pes[i]
        return f"{i + 1}: {t['nombre'] or t['act'].frente()[1]}"

    def _pestanas(self):
        vaciar(self.l_p)
        for i, t in enumerate(self.pes):
            f = Fila(lab(self._nombre(i)[:24], "ac" if i == self.i else "warm" if t["aviso"] else "dim"), ib("x", "Cerrar", lambda i=i: self.cerrar(i), d=24, z=12), m=(14, 4, 6, 4), g=6, sel=i == self.i, alto=34)
            f.clic.connect(lambda i=i: self.ver(i))
            f.doble.connect(lambda i=i: self._renombra(i))
            f.menu.connect(lambda p, i=i: menu(self, ("Cambiar nombre…", "lapiz", lambda: self._renombra(i)), ("Mover a la izquierda", "izq", lambda: self._mueve(i, -1)), ("Mover a la derecha", "der", lambda: self._mueve(i, 1)), None, ("Cerrar", "x", lambda: self.cerrar(i))).exec(p))
            self.l_p.addWidget(f)
        self._noms = [self._nombre(i) for i in range(len(self.pes))]
        self._estado()

    def _renombra(self, i):
        n, ok = QInputDialog.getText(self, "Nombre de la pestaña", "Nombre (vacío: el del programa)", text=self.pes[i]["nombre"] or "")
        if ok:
            self.pes[i]["nombre"] = n.strip() or None
            self._pestanas()

    def _mueve(self, i, d):
        j = i + d
        if 0 <= j < len(self.pes):
            self.pes[i], self.pes[j] = self.pes[j], self.pes[i]
            self.ver(j)

    def _titulos(self):
        if not self.isVisible():
            return
        for v in self.pes[self.i]["l"]:
            v.marco.pinta(v.titulo() if not v.muerta else "terminó")
        if [self._nombre(i) for i in range(len(self.pes))] != getattr(self, "_noms", None):
            self._pestanas()

    def _estado(self):
        if self.pes:
            n, k = len(self.todas()), len(self.pes[self.i]["l"])
            t = self.pes[self.i]["nombre"]
            self.decir(f"{n} terminal{'es' * (n != 1)}" + (f" · {k} paneles en {'«' + t + '»' if t else 'esta pestaña'}" if k > 1 else "") + (" · ESCRIBIENDO EN TODAS" if self.difunde else ""), f"sistema: {os.path.basename(os.path.realpath(shutil.which(self.sis))) if self.sis else 'sin terminal instalada'}")

    def _acabo(self, v):
        """El shell terminó. Con «exit» se cierra el panel; el último se queda, listo para otro."""
        t = next((t for t in self.pes if v in t["l"]), None)
        if t and (len(t["l"]) > 1 or len(self.pes) > 1) and not v.p.isalive() and v.p.exitstatus == 0:
            self.quita(v, True)

    def renace(self, v):
        t = next(t for t in self.pes if v in t["l"])
        n = self._crea(v.dir())
        t["l"][t["l"].index(v)] = n
        t["act"] = n
        v.marco.setParent(None)
        v.matar()
        v.marco.deleteLater()
        self._acomoda(t)
        self._activa(n)
        n.setFocus()

    def quita(self, v, ya=False):
        if not ya and v.ocupada() and not confirma(self, "Cerrar terminal", f"«{v.frente()[1]}» sigue trabajando y se detendrá.", "Cerrar"):
            return
        t = next((t for t in self.pes if v in t["l"]), None)
        if not t:
            return
        if len(t["l"]) == 1:
            return self.cerrar(self.pes.index(t), True)
        t["l"].remove(v)
        v.matar()
        v.marco.hide()
        v.marco.setParent(None)
        v.marco.deleteLater()
        t["act"] = t["l"][-1]
        if self.v is v:
            self.v = t["act"]
        self._acomoda(t)
        if t is self.pes[self.i]:
            self._activa(t["act"])
            t["act"].setFocus()

    def cerrar(self, i, ya=False):
        t = self.pes[i]
        oc = [v for v in t["l"] if v.ocupada()]
        if not ya and oc and not confirma(self, "Cerrar pestaña", f"«{oc[0].frente()[1]}» sigue trabajando y se detendrá.", "Cerrar"):
            return
        for v in t["l"]:
            v.matar()
        self.pes.pop(i)
        self.cen.removeWidget(t["w"])
        t["w"].deleteLater()
        self.v = None
        if not self.pes:
            return self.nueva()
        self.ver(self.i - (i < self.i))

    def suena(self, v):
        """Campana: marca la pestaña si no la estás viendo."""
        t = next((t for t in self.pes if v in t["l"]), None)
        if t and (t is not self.pes[self.i] or not self.isVisible()):
            t["aviso"] = True
            self._pestanas()

    # ------------------------------------------------------------ lo que piden otras apps
    def abrir_en(self, d):
        v = self.v
        if v and len(self.pes) == 1 and len(self.pes[0]["l"]) == 1 and not v.ocupada() and not v.s.hist and v.dir() == os.path.expanduser("~"):
            self.nueva(d)
            self.cerrar(0, True)
        else:
            self.nueva(d)

    def del_sistema(self):
        if not self.sis:
            return self.decir("No encontré una terminal instalada en tu sistema; usa estas")
        try:
            subprocess.Popen([self.sis], cwd=self.v.dir(), env=clean_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            self.decir(f"Abriendo {self.sis}…")
        except OSError as e:
            self.decir(f"No se pudo abrir: {e}")

    # ------------------------------------------------------------ teclas y menús
    def teclea(self, v, b):
        for x in self.pes[self.i]["l"] if self.difunde else [v]:
            x.escribe(b)

    def tecla(self, k, m):
        m &= ~Qt.KeypadModifier
        C, S = Qt.ControlModifier, Qt.ShiftModifier
        if m == C | S:
            f = {Qt.Key_T: lambda: self.nueva(self.v.dir()), Qt.Key_Return: self.divide, Qt.Key_Enter: self.divide, Qt.Key_W: lambda: self.quita(self.v), Qt.Key_F: self._busca, Qt.Key_C: self.copia, Qt.Key_V: lambda: self.v.pega(QApplication.clipboard().text()), Qt.Key_L: lambda: self.forma((self.pes[self.i]["forma"] + 1) % len(FORMAS)), Qt.Key_Z: lambda: self.solo(self.v),
                 Qt.Key_Right: lambda: self._va(1), Qt.Key_Left: lambda: self._va(-1), Qt.Key_Down: lambda: self._va(1), Qt.Key_Up: lambda: self._va(-1), Qt.Key_BracketRight: lambda: self._va(1), Qt.Key_BracketLeft: lambda: self._va(-1), Qt.Key_Plus: lambda: self.zoom(1), Qt.Key_Equal: lambda: self.zoom(1), Qt.Key_Asterisk: lambda: self.zoom(1), Qt.Key_Underscore: lambda: self.zoom(-1), Qt.Key_Minus: lambda: self.zoom(-1), Qt.Key_Backspace: lambda: self.zoom(0),
                 Qt.Key_E: self._enlaces, Qt.Key_PageUp: lambda: self.v.mueve(self.v.s.lines), Qt.Key_PageDown: lambda: self.v.mueve(-self.v.s.lines), Qt.Key_Home: lambda: self.v.mueve(10 ** 9), Qt.Key_End: lambda: self.v.mueve(-10 ** 9), Qt.Key_Tab: lambda: self.ver((self.i - 1) % len(self.pes)), Qt.Key_Backtab: lambda: self.ver((self.i - 1) % len(self.pes))}.get(k)
        elif m == S:
            f = {Qt.Key_PageUp: lambda: self.v.mueve(self.v.s.lines - 1), Qt.Key_PageDown: lambda: self.v.mueve(1 - self.v.s.lines), Qt.Key_Insert: lambda: self.v.pega(QApplication.clipboard().text())}.get(k)
        elif m == C:
            f = {Qt.Key_Tab: lambda: self.ver((self.i + 1) % len(self.pes)), Qt.Key_Plus: lambda: self.zoom(1)}.get(k)
        elif m == Qt.AltModifier and Qt.Key_1 <= k <= Qt.Key_9 and k - Qt.Key_1 < len(self.pes):
            f = lambda: self.ver(k - Qt.Key_1)
        else:
            f = None
        if f:
            f()
        return bool(f)

    def _va(self, d):
        t = self.pes[self.i]
        v = t["l"][(t["l"].index(self.v) + d) % len(t["l"])]
        t["act"] = v
        if t["forma"] == 4:
            self._acomoda(t)
        v.setFocus()
        self._activa(v)

    def copia(self):
        t = self.v.elegido()
        if t:
            QApplication.clipboard().setText(t)
            self.decir("Copiado")

    def zoom(self, d):
        self.conf["tam"] = max(8, min(40, (self.conf["tam"] or theme.font_size() + 1) + d)) if d else 0
        for v in self.todas():
            v.letra()

    def menu_de(self, v, g, url=None):
        self._activa(v)
        m = menu(self, *([("Abrir enlace", "navegador", lambda: bus.abrir("navegador", "abrir_url", url)), ("Copiar enlace", "enlace", lambda: QApplication.clipboard().setText(url)), None] if url else []), ("Copiar", "copiar", self.copia if v.sel else None, None, "Ctrl+Shift+C"), ("Pegar", "editor", lambda: v.pega(QApplication.clipboard().text()), None, "Ctrl+Shift+V"), *([("Buscar en el Navegador", "buscar", lambda: bus.abrir("navegador", "abrir_url", v.elegido())), ("Traducir", "traductor", lambda: bus.abrir("traductor", "traducir_texto", v.elegido()))] if v.sel else []), None,
                 ("Dividir", "dividir", self.divide, None, "Ctrl+Shift+Return"), ("Ver esta carpeta en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", v.dir())), ("Abrir la salida en el Editor", "editor", lambda: bus.abrir("editor", "abrir_texto", v.todo())), ("Escribir en todos los paneles", "lapiz", self._difunde, self.difunde), None, ("Limpiar pantalla e historial", "x", lambda: (v.s.erase_in_display(3), v.escribe(b"\x0c"))), ("Cerrar", "x", lambda: self.quita(v), None, "Ctrl+Shift+W"))
        m.exec(g)

    def _difunde(self):
        self.difunde = not self.difunde
        self._estado()

    def _enlaces(self):
        """Todos los enlaces a la vista, para abrirlos sin ratón."""
        v = self.v
        h = len(v.s.hist) - v.off
        t = "".join(v.s.texto(i) + ("" if v.s.sigue(i) else "\n") for i in range(h, h + v.s.lines))
        l = list(dict.fromkeys(URL.findall(t)))[:20]
        menu(self, *([(f"{i + 1}. {u[:80]}", "enlace", lambda u=u: bus.abrir("navegador", "abrir_url", u)) for i, u in enumerate(l)] or [("No hay enlaces a la vista", None, None)])).exec(v.mapToGlobal(QPoint(20, 20)))

    def _ajustes(self):
        from PySide6.QtWidgets import QMenu
        c = self.conf

        def pon(k, v):
            c[k] = v
            for x in self.todas():
                x.letra()
        m = QMenu(self)

        def sub(n, k, l):
            s = menu(m, *[(t, None, lambda v=v: pon(k, v), c[k] == v) for t, v in l])
            s.setTitle(n)
            m.addMenu(s)
        sub("Colores", "gama", [(n, n) for n in GAMAS])
        sub("Letra", "letra", [("La del tema", "")] + [(f, f) for f in QFontDatabase.families() if QFontDatabase.isFixedPitch(f) and not f.startswith(".")][:24])
        sub("Cursor", "cursor", [("Bloque", 0), ("Subrayado", 1), ("Barra", 2)])
        sub("Historial", "historial", [("2 000 líneas", 2000), ("10 000 líneas", 10000), ("50 000 líneas", 50000)])
        try:
            with open("/etc/shells") as f:
                sh = sorted({x.strip() for x in f if x.startswith("/") and os.path.exists(x.strip())})
        except OSError:
            sh = []
        sub("Shell para las nuevas", "shell", [("El de tu usuario", "")] + [(s, s) for s in sh])
        m.addSeparator()
        for t, k in (("Cursor que parpadea", "parpadeo"), ("Negritas en color brillante", "brillo")):
            a = m.addAction(t, lambda k=k: pon(k, not c[k]))
            a.setCheckable(True)
            a.setChecked(c[k])
        a = m.addAction("Escribir en todos los paneles", self._difunde)
        a.setCheckable(True)
        a.setChecked(self.difunde)
        return m

    def _busca(self):
        self.w_q.show()
        self.q.setFocus()
        self.q.selectAll()

    def _fin_busca(self):
        self.w_q.hide()
        self.v.busca("")
        self.v.setFocus()

    def eventFilter(self, o, e):
        if o is self.q and e.type() == QEvent.KeyPress and e.key() == Qt.Key_Escape:
            self._fin_busca()
            return True
        return False

    def atajo(self, k):
        if k in ("Ctrl+Tab", "Ctrl+Shift+Tab") and len(self.pes) > 1:
            self.ver((self.i + (1 if k == "Ctrl+Tab" else -1)) % len(self.pes))
            return True
        return False

    def showEvent(self, e):
        super().showEvent(e)
        if self.v:
            QTimer.singleShot(0, self.v.setFocus)

    def closeEvent(self, e):
        oc = [v for v in self.todas() if v.ocupada()]
        if oc and self.isVisible() and not confirma(self, "Cerrar Terminal", f"«{oc[0].frente()[1]}» sigue trabajando y se detendrá.", "Cerrar"):
            return e.ignore()
        self.conf["sesion"] = [dict(nombre=t["nombre"], forma=t["forma"] if t["forma"] != 4 else t.get("antes", 0), dirs=[v.dir() for v in t["l"]]) for t in self.pes]
        bus.guardar_json(CONF, self.conf)
        self.t.stop()
        for v in self.todas():
            v.matar()
        e.accept()
