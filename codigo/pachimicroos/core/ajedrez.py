"""Ajedrez contra Stockfish o entre dos personas."""
import random

from PySide6.QtCore import QByteArray, QEasingCurve, QPointF, QProcess, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import QApplication, QFileDialog, QSizePolicy, QTextBrowser, QWidget

from core import bus, theme
from core.paths import data_file
from core.ui import H, V, btn, caja, confirma, dim, ib, lab, pri

DATOS = data_file("ajedrez.json")


def mezcla(a, b, f):
    a, b = QColor(a), QColor(b)
    return QColor(*[round(x + (y - x) * f) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])])


class Tablero(QWidget):
    """Cuadro cuadrado que se ajusta al espacio y avisa de teclas y clics."""
    N = 8
    lleno = 1.0

    def __init__(self, j):
        super().__init__()
        self.j = j
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(240, 240)

    def marco(self, cols=None, filas=None):
        c, f = cols or self.N, filas or self.N
        z = int(min(self.width() / c, self.height() / f))
        return QRectF((self.width() - z * c) // 2, (self.height() - z * f) // 2, z * c, z * f), z

    def keyPressEvent(self, e):
        if not self.j.tecla(e):
            super().keyPressEvent(e)

    def letra(self, p, px, negrita=True):
        f = QFont(theme.family())
        f.setPixelSize(max(6, int(px)))
        f.setBold(negrita)
        p.setFont(f)


class Juego(QWidget):
    """Base: tablero a la izquierda, panel a la derecha."""
    estado = Signal(str)
    clave = ""

    def __init__(self):
        super().__init__()
        self.todo = bus.leer_json(DATOS, {})
        self.d = self.todo.get(self.clave, {})

    def guarda(self):
        t = bus.leer_json(DATOS, {})
        t[self.clave] = self.d
        bus.guardar_json(DATOS, t)

    def _forma(self, tab, panel):
        self.tab = tab
        self.setLayout(H((tab, 1), caja(V(*panel, None, g=12, m=(16, 16, 16, 16)), "pan", 280), g=18, m=(20, 4, 20, 16)))
        self.setFocusProxy(tab)

    def tecla(self, e):
        return False

    def cierra(self):
        self.guarda()


# ------------------------------------------------------------------ Ajedrez
class TAjedrez(Tablero):
    N = 8

    def __init__(self, j):
        super().__init__(j)
        self.pz, self.de, self.pos = {}, None, None

    def pieza(self, s, z):
        k = (s, z, self.devicePixelRatioF())
        if k not in self.pz:
            import chess.svg
            from PySide6.QtSvg import QSvgRenderer
            pm = QPixmap(int(z * k[2]), int(z * k[2]))
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            QSvgRenderer(QByteArray(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 45 45">{chess.svg.PIECES[s]}</svg>'.encode())).render(p)
            p.end()
            pm.setDevicePixelRatio(k[2])
            self.pz[k] = pm
        return self.pz[k]

    def xy(self, c):
        x, y = c % 8, 7 - c // 8
        return (7 - x, 7 - y) if self.j.giro else (x, y)

    def casilla(self, q):
        r, z = self.marco()
        x, y = int((q.x() - r.x()) // z), int((q.y() - r.y()) // z)
        if not (0 <= x < 8 and 0 <= y < 8):
            return None
        return (y * 8 + 7 - x) if self.j.giro else (7 - y) * 8 + x

    def paintEvent(self, e):
        import chess
        p, j, t = QPainter(self), self.j, theme.current()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r, z = self.marco()
        b = j.ver()
        cla, osc = mezcla(t["ac"], "#f4f1e6", .72), mezcla(t["ac"], "#33443b", .62)
        u = b.move_stack[-1] if b.move_stack else None
        leg = [m for m in b.legal_moves if m.from_square == self.de] if self.de is not None and j.vivo() else []
        an = j.an.currentValue() if j.an.state() == j.an.State.Running and u else 1
        for c in range(64):
            x, y = self.xy(c)
            q = QRectF(r.x() + x * z, r.y() + y * z, z, z)
            col = cla if (x + y) % 2 == 0 else osc
            if u and c in (u.from_square, u.to_square):
                col = mezcla(col, t["warm"], .45)
            if c == self.de:
                col = mezcla(col, t["ac"], .6)
            p.fillRect(q, col)
            if b.is_check() and c == b.king(b.turn):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(230, 50, 50, 150))
                p.drawEllipse(q.center(), z * .46, z * .46)
            self.letra(p, z * .15)
            p.setPen(osc if (x + y) % 2 == 0 else cla)
            if x == 0:
                p.drawText(q.adjusted(3, 2, 0, 0), Qt.AlignLeft | Qt.AlignTop, str(c // 8 + 1))
            if y == 7:
                p.drawText(q.adjusted(0, 0, -3, -1), Qt.AlignRight | Qt.AlignBottom, "abcdefgh"[c % 8])
        if j.pista:
            x, y = self.xy(j.pista.from_square)
            x2, y2 = self.xy(j.pista.to_square)
            a, d = QPointF(r.x() + (x + .5) * z, r.y() + (y + .5) * z), QPointF(r.x() + (x2 + .5) * z, r.y() + (y2 + .5) * z)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["warm"]))
            v = d - a
            n = (v.x() ** 2 + v.y() ** 2) ** .5
            v /= n
            w = QPointF(-v.y(), v.x()) * z * .07
            k = d - v * z * .35
            flecha = QPolygonF([a + w, k + w, k + w * 2.6, d, k - w * 2.6, k - w, a - w])
        for c, s in b.piece_map().items():
            if c == self.de and self.pos:
                continue
            x, y = self.xy(c)
            if an < 1 and c == u.to_square:
                x0, y0 = self.xy(u.from_square)
                x, y = x0 + (x - x0) * an, y0 + (y - y0) * an
            p.drawPixmap(QPointF(r.x() + x * z, r.y() + y * z), self.pieza(s.symbol(), z))
        if j.pista:
            p.setOpacity(.85)
            p.drawPolygon(flecha)
            p.setOpacity(1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 40, 30, 110))
        for m in leg:
            x, y = self.xy(m.to_square)
            k = QPointF(r.x() + (x + .5) * z, r.y() + (y + .5) * z)
            if b.piece_at(m.to_square):
                p.setBrush(Qt.NoBrush)
                p.setPen(QColor(20, 40, 30, 130))
                for w in range(4):
                    p.drawEllipse(k, z * .46 - w, z * .46 - w)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(20, 40, 30, 110))
            else:
                p.drawEllipse(k, z * .14, z * .14)
        if self.pos and self.de is not None and b.piece_at(self.de):
            p.drawPixmap(self.pos - QPointF(z / 2, z / 2), self.pieza(b.piece_at(self.de).symbol(), z))
        if chess and j.coro:  # elegir en qué se convierte el peón
            p.fillRect(r, QColor(0, 0, 0, 150))
            for i, s in enumerate("qrbn"):
                q = self.caja_c(i, r, z)
                p.setBrush(QColor(t["pan"]))
                p.drawRoundedRect(q, 8, 8)
                p.drawPixmap(q.topLeft(), self.pieza(s.upper() if b.turn else s, z))

    def caja_c(self, i, r, z):
        return QRectF(r.center().x() + (i - 2) * z * 1.06, r.center().y() - z / 2, z, z)

    def mousePressEvent(self, e):
        self.setFocus()
        j, c = self.j, self.casilla(e.position())
        if j.coro:
            r, z = self.marco()
            i = next((i for i in range(4) if self.caja_c(i, r, z).contains(e.position())), None)
            j.corona(i)
            return
        if c is None or not j.vivo():
            return
        b = j.b
        if self.de is not None and j.intenta(self.de, c):
            self.de = None
        else:
            s = b.piece_at(c)
            self.de = c if s and s.color == b.turn and c != self.de else None
            if self.de is not None and e.button() == Qt.LeftButton:
                self.agarra = e.position()
        self.update()

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton and self.de is not None and self.j.vivo() and (self.pos or (e.position() - self.agarra).manhattanLength() > 6):
            self.pos = e.position()
            self.update()

    def mouseReleaseEvent(self, e):
        if self.pos:
            c, self.pos = self.casilla(e.position()), None
            if c is not None and c != self.de and self.j.intenta(self.de, c, False):
                self.de = None
            self.update()


class Ajedrez(Juego):
    """Contra la máquina (Stockfish), con ayuda, o entre dos personas."""
    clave, nombre = "ajedrez", "Ajedrez"
    NIV = ["Aprendiz", "Principiante", "Aficionado", "Club", "Experto", "Maestro"]
    FUE = [(0, 1, 30, .5), (1, 2, 60, .2), (5, 4, 150, 0), (10, 8, 300, 0), (15, 12, 700, 0), (20, 40, 1500, 0)]  # habilidad, profundidad, ms, azar

    def __init__(self):
        super().__init__()
        import chess
        self.ch = chess
        self.b, self.pista, self.coro, self.i, self.pide = chess.Board(), None, None, None, ""
        self.color, self.niv, self.dos = self.d.get("color", True), self.d.get("niv", 1), self.d.get("dos", False)
        self.giro = not self.color
        self.an = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=170)
        self.an.setEasingCurve(QEasingCurve.OutCubic)
        self.an.valueChanged.connect(lambda *_: self.tab.update())
        self.q = QProcess(self)
        self.q.readyReadStandardOutput.connect(self._lee)
        self.l_e = lab("", "b", z=1, wrap=True)
        self.l_c = dim("", wrap=True)
        self.s_n = btn("", "abajo", self._m_nivel)
        self.his = QTextBrowser()
        self.his.setOpenLinks(False)
        self.his.anchorClicked.connect(lambda u: self._va(int(u.toString())))
        self.his.setMinimumHeight(120)
        self._forma(TAjedrez(self), [self.l_e, self.l_c, H(dim("Rival"), (self.s_n, 1)), (self.his, 1), H(ib("ant", "Inicio", lambda: self._va(0)), ib("izq", "Atrás (←)", lambda: self._va(self._pos() - 1)), ib("der", "Adelante (→)", lambda: self._va(self._pos() + 1)), ib("sig", "Última", lambda: self._va(None)), None, ib("rehacer", "Girar tablero (G)", self._gira), ib("baja", "Guardar partida (PGN)", self._pgn), g=2),
                                                          H((btn("Pista", "estrella", self.ayuda, tip="Qué jugaría Stockfish (H)"), 1), (btn("Deshacer", "deshacer", self.deshace, tip="Z"), 1), g=8), pri("Partida nueva", "mas", self._m_nueva)])
        try:
            for u in self.d.get("jug", []):
                self.b.push_uci(u)
        except ValueError:
            self.b = chess.Board()
        self._pinta()
        self._turno()

    def ver(self):
        if self.i is None:
            return self.b
        v = self.b.copy()
        while len(v.move_stack) > self.i:
            v.pop()
        return v

    def vivo(self):
        return self.i is None and not self.b.is_game_over(claim_draw=True) and (self.dos or self.b.turn == self.color) and not self.pide

    def _pos(self):
        return len(self.b.move_stack) if self.i is None else self.i

    def _va(self, n):
        t = len(self.b.move_stack)
        self.i = None if n is None or n >= t else max(0, n)
        self.tab.de = None
        self._pinta()
        self.tab.setFocus()

    # ------------------------------------------------------------ jugar
    def intenta(self, a, c, anima=True):
        m = [x for x in self.b.legal_moves if x.from_square == a and x.to_square == c]
        if not m:
            return False
        if len(m) > 1:
            self.coro = (a, c)
        else:
            self._juega(m[0], anima)
        return True

    def corona(self, i):
        (a, c), self.coro = self.coro, None
        if i is not None:
            self._juega(self.ch.Move(a, c, [self.ch.QUEEN, self.ch.ROOK, self.ch.BISHOP, self.ch.KNIGHT][i]))
        self.tab.update()

    def _juega(self, m, anima=True):
        self.pista = None
        self.b.push(m)
        if anima:
            self.an.stop()
            self.an.start()
        self._pinta()
        self._turno()

    def _turno(self):
        if not self.dos and self.b.turn != self.color and not self.b.is_game_over(claim_draw=True):
            QTimer.singleShot(250, lambda: self._motor("rival"))

    def _motor(self, que):
        from core.system import lib
        if self.pide or self.b.is_game_over(claim_draw=True):
            return
        h, p, ms, az = self.FUE[self.niv] if que == "rival" else (20, 16, 900, 0)
        if que == "rival" and random.random() < az:  # el aprendiz se distrae, pero no regala un mate en una
            l = list(self.b.legal_moves)
            return QTimer.singleShot(350, lambda: self._juega(random.choice(l)))
        if self.q.state() == QProcess.NotRunning:
            self.q.start(lib("pachi-ajedrez"), [])
            if not self.q.waitForStarted(2000):
                return self.estado.emit("No se pudo iniciar el rival")
            self.q.write(b"uci\nsetoption name Hash value 64\n")
        self.pide, self.fen = que, self.b.fen()
        self.q.write(f"setoption name Skill Level value {h}\nposition startpos moves {' '.join(m.uci() for m in self.b.move_stack)}\ngo depth {p} movetime {ms}\n".encode())
        self._pinta()

    def _lee(self):
        while self.q.canReadLine():
            l = bytes(self.q.readLine()).decode().split()
            if l[:1] == ["bestmove"]:
                q, self.pide = self.pide, ""
                if self.fen != self.b.fen() or not q:
                    self._turno()
                    continue
                m = self.ch.Move.from_uci(l[1])
                if m not in self.b.legal_moves:
                    continue
                if q == "rival":
                    self._juega(m)
                else:
                    self.pista = m
                    self._pinta()

    def ayuda(self):
        if self.vivo():
            self._motor("pista")
        self.tab.setFocus()

    def deshace(self):
        if self.pide:
            self.fen = ""
            self.pide = "x"
            self.q.write(b"stop\n")
        for _ in range(1 if self.dos or self.b.turn != self.color else 2):
            if self.b.move_stack:
                self.b.pop()
        self.i, self.pista, self.tab.de = None, None, None
        self._pinta()
        self._turno()
        self.tab.setFocus()

    def nueva(self, color, dos=False):
        if self.pide:
            self.fen, self.pide = "", "x"
            self.q.write(b"stop\n")
        self.color, self.dos, self.giro = color, dos, not color
        self.b.reset()
        self.i, self.pista, self.coro, self.tab.de = None, None, None, None
        self.d.update(color=color, dos=dos)
        self._pinta()
        self._turno()
        self.tab.setFocus()

    def _m_nueva(self):
        from core.ui import menu
        b = self.sender() if isinstance(self.sender(), QWidget) else self
        menu(self, ("Con blancas", None, lambda: self.nueva(True)), ("Con negras", None, lambda: self.nueva(False)), ("Al azar", "azar", lambda: self.nueva(random.random() < .5)), None, ("Dos personas aquí", "persona", lambda: self.nueva(True, True))).exec(b.mapToGlobal(b.rect().topLeft()))

    def _m_nivel(self):
        from core.ui import menu

        def pon(i):
            self.niv = self.d["niv"] = i
            self._pinta()
        menu(self, *[(n, None, lambda i=i: pon(i), i == self.niv) for i, n in enumerate(self.NIV)]).exec(self.s_n.mapToGlobal(self.s_n.rect().bottomLeft()))

    def _gira(self):
        self.giro = not self.giro
        self.tab.update()

    def _pgn(self):
        import datetime

        import chess.pgn
        g = chess.pgn.Game.from_board(self.b)
        yo, el = QApplication.applicationName() and "Yo", f"Stockfish ({self.NIV[self.niv]})" if not self.dos else "Otra persona"
        g.headers.update(Event="PachiMicroOS", Date=datetime.date.today().strftime("%Y.%m.%d"), White=yo if self.color else el, Black=el if self.color else yo)
        r, _ = QFileDialog.getSaveFileName(self, "Guardar partida", "partida.pgn", "Partida de ajedrez (*.pgn)")
        if r:
            with open(r, "w", encoding="utf-8") as f:
                f.write(f"{g}\n")
            self.estado.emit("Partida guardada")

    def _pinta(self):
        b, v = self.b, self.ver()
        o = b.outcome(claim_draw=True)
        quien = "blancas" if b.turn else "negras"
        if o:
            T = self.ch.Termination
            t = {T.CHECKMATE: "Jaque mate", T.STALEMATE: "Tablas por rey ahogado", T.INSUFFICIENT_MATERIAL: "Tablas: no quedan piezas para dar mate", T.THREEFOLD_REPETITION: "Tablas por repetición", T.FIFTY_MOVES: "Tablas por cincuenta jugadas"}.get(o.termination, "Tablas")
            t += ("" if o.winner is None else f". Ganan las {'blancas' if o.winner else 'negras'}" if self.dos else ". ¡Ganaste!" if o.winner == self.color else ". Ganó Stockfish")
        else:
            t = "Stockfish está pensando…" if self.pide == "rival" else "Buscando una pista…" if self.pide == "pista" else f"Juegan las {quien}" if self.dos else "Te toca" + (" · jaque" if b.is_check() else "")
        self.l_e.setText(t)
        val = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 0}
        s = sum(val[p.piece_type] * (1 if p.color == self.color else -1) for p in v.piece_map().values())
        self.l_c.setText("Material parejo" if not s else f"{'Llevas' if s > 0 else 'Te llevan'} {abs(s)} punto{'s' * (abs(s) != 1)} de ventaja" if not self.dos else f"{'Blancas' if s > 0 else 'Negras'} +{abs(s)}")
        self.s_n.setText(self.NIV[self.niv] if not self.dos else "Otra persona")
        self.s_n.setEnabled(not self.dos)
        x, h, c = self.ch.Board(), "", theme.current()
        for k, m in enumerate(b.move_stack):
            if k % 2 == 0:
                h += f"<tr><td style='color:{c['dim']};padding-right:10px'>{k // 2 + 1}.</td>"
            s = x.san(m).translate(str.maketrans("NBRQK", "CATDR"))
            h += f"<td style='padding-right:18px'><a href='{k + 1}' style='text-decoration:none;color:{c['ac'] if k + 1 == self._pos() else c['ink']}'>{s}</a></td>" + ("</tr>" if k % 2 else "")
            x.push(m)
        self.his.setHtml(f"<table>{h}</table>" if h else f"<p style='color:{c['dim']}'>Aquí van quedando las jugadas.</p>")
        if self.i is None:
            self.his.verticalScrollBar().setValue(self.his.verticalScrollBar().maximum())
        self.d["jug"] = [m.uci() for m in b.move_stack]
        self.tab.update()

    def tecla(self, e):
        k = e.key()
        f = {Qt.Key_Left: lambda: self._va(self._pos() - 1), Qt.Key_Right: lambda: self._va(self._pos() + 1), Qt.Key_Home: lambda: self._va(0), Qt.Key_End: lambda: self._va(None), Qt.Key_Z: self.deshace, Qt.Key_H: self.ayuda, Qt.Key_G: self._gira, Qt.Key_N: lambda: confirma(self, "Partida nueva", "La partida de ahora se pierde.", "Empezar") and self.nueva(self.color, self.dos)}.get(k)
        if f:
            f()
        return bool(f)

    def cierra(self):
        super().cierra()
        if self.q.state() != QProcess.NotRunning:
            self.q.write(b"quit\n")
            if not self.q.waitForFinished(600):
                self.q.kill()
