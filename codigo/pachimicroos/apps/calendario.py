"""Calendario: mes, notas con hora y aviso. Lee las notas de la versión 3."""
import datetime as dt
import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QLineEdit, QSizePolicy, QWidget

from core import bus, festivos, notify, theme
from core.paths import data_file
from core.ui import (DIAS, MESES, Buscar, Fila, H, Interruptor, Pagina, V, btn, card, dim, guardar_como, h2, ib, lab, scroll, titulo, vaciar)

RUTA_NOTAS = data_file("calendario.json")


def leer():
    """Notas por fecha AAAA-MM-DD. La versión 3 guardaba un solo texto por día."""
    o = {}
    for k, v in bus.leer_json(RUTA_NOTAS, {}).items():
        d = k
        if "/" in k:
            a = k.split("/")
            d = "-".join(reversed(a)) if len(a[2]) == 4 else k
        o[d] = [dict(t=x, h="", ok=False) for x in v.split("\n") if x.strip()] if isinstance(v, str) else v
    return o


class Mes(QWidget):
    elegido = Signal(object)
    abierto = Signal(object)

    def __init__(self, grande=False):
        super().__init__()
        self.grande, self.dia, self.notas = grande, dt.date.today(), {}
        self.mes = self.dia.replace(day=1)
        self.setMinimumSize(210, 320 if grande else 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding if grande else QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.StrongFocus)

    def ir(self, d):
        self.dia, self.mes = d, d.replace(day=1)
        self.update()
        self.elegido.emit(d)

    def mover(self, n):
        m = self.mes.month - 1 + n
        self.mes = dt.date(self.mes.year + m // 12, m % 12 + 1, 1)
        self.update()

    def _celdas(self):
        ini = self.mes - dt.timedelta(days=self.mes.weekday())
        cab = 26
        an, al = self.width() / 7, (self.height() - cab) / 6
        for i in range(42):
            yield ini + dt.timedelta(days=i), QRectF(i % 7 * an, cab + i // 7 * al, an, al)

    def paintEvent(self, e):
        p, t, hoy = QPainter(self), theme.current(), dt.date.today()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(t["dim"]))
        for i, l in enumerate("LMMJVSD"):
            p.drawText(QRectF(i * self.width() / 7, 0, self.width() / 7, 22), Qt.AlignCenter, l)
        for d, r in self._celdas():
            k, del_mes = d.isoformat(), d.month == self.mes.month
            ns, fe = self.notas.get(k, []), festivos.de(d)
            if self.grande:
                c = r.adjusted(3, 3, -3, -3)
                p.setPen(QPen(QColor(t["ac"]), 1.4) if d == self.dia else Qt.NoPen)
                p.setBrush(QColor(t["up"] if d == self.dia else t["pan"]) if del_mes else Qt.NoBrush)
                p.drawRoundedRect(c, 8, 8)
                q = QRectF(c.x() + 6, c.y() + 5, 24, 20)
            else:
                s = min(r.width(), r.height()) - 2
                q = QRectF(r.center().x() - s / 2, r.center().y() - s / 2, s, s)
            if d == hoy or (d == self.dia and not self.grande):
                p.setPen(Qt.NoPen if d == hoy else QPen(QColor(t["ac"]), 1.4))
                p.setBrush(QColor(t["ac"]) if d == hoy else Qt.NoBrush)
                p.drawRoundedRect(q, 7, 7)
            p.setPen(QColor(t["on"] if d == hoy else t["up2"] if not del_mes else t["warm"] if fe else t["ink"]))
            p.drawText(q, Qt.AlignCenter, str(d.day))
            if not self.grande:
                if ns and d != hoy:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(t["warm"]))
                    p.drawEllipse(QRectF(q.center().x() - 1.5, q.bottom() - 4, 3, 3))
            elif del_mes:
                y = c.y() + 28
                for tx, col in ([(fe, t["warm"])] if fe else []) + [((n["h"] + " " if n.get("h") else "") + n["t"], t["dim"] if n.get("ok") else t["ink"]) for n in ns]:
                    if y + 16 > c.bottom():
                        break
                    p.setPen(QColor(col))
                    p.drawText(QRectF(c.x() + 7, y, c.width() - 12, 16), Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(tx, Qt.ElideRight, int(c.width() - 12)))
                    y += 17

    def mousePressEvent(self, e):
        for d, r in self._celdas():
            if r.contains(e.position()):
                self.ir(d)

    def mouseDoubleClickEvent(self, e):
        self.abierto.emit(self.dia)

    def wheelEvent(self, e):
        self.mover(-1 if e.angleDelta().y() > 0 else 1)
        self.elegido.emit(self.dia)

    def keyPressEvent(self, e):
        n = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_Up: -7, Qt.Key_Down: 7}.get(e.key())
        if n:
            self.ir(self.dia + dt.timedelta(days=n))
        else:
            super().keyPressEvent(e)


class CalendarioWidget(Pagina):
    def __init__(self):
        super().__init__()
        self.notas = leer()
        self.mes = Mes(True)
        self.mes.notas = self.notas
        self.mes.elegido.connect(self._dia)
        self.mes.abierto.connect(lambda _: self.texto.setFocus())
        self.t_mes = lab("", "grande")
        self.t_dia, self.t_info = lab("", "grande", wrap=True), dim(wrap=True)
        self.texto = QLineEdit()
        self.texto.setPlaceholderText("Nota nueva. Ej.: 21:00 Ensayo")
        self.texto.returnPressed.connect(self.agregar)
        self.lista, self.prox = V(g=0), V(g=0)
        lado = card(self.t_dia, self.t_info, H((self.texto, 1), ib("mas", "Añadir nota", self.agregar, "pri")), self.lista, 10, h2("Próximas"), self.prox, None, g=8)
        s = scroll(lado)
        s.setFixedWidth(310)
        cab = H(titulo("calendario"), 10, ib("izq", "Mes anterior", lambda: self._mover(-1)), self.t_mes, ib("der", "Mes siguiente", lambda: self._mover(1)), None,
                Buscar("Buscar en tus notas", self._buscar), btn("Hoy", "calendario", lambda: self.mes.ir(dt.date.today())), btn("Exportar", "baja", self.exportar))
        self.setLayout(V(cab, (H((self.mes, 1), s, g=14), 1), g=10, m=(20, 8, 20, 12)))
        self._avisadas = set()
        self._r = QTimer(self)
        self._r.timeout.connect(self._avisar)
        self._r.start(20000)
        self.mes.ir(dt.date.today())

    def _mover(self, n):
        self.mes.mover(n)
        self._titulo()

    def _titulo(self):
        self.t_mes.setText(f"{MESES[self.mes.mes.month - 1].capitalize()} {self.mes.mes.year}")

    def ir_a(self, k):
        self.mes.ir(dt.date.fromisoformat(k))

    def _dia(self, d):
        self._titulo()
        self.t_dia.setText(f"{DIAS[d.weekday()].capitalize()} {d.day} de {MESES[d.month - 1]}")
        n = (d - dt.date.today()).days
        cu = "hoy" if n == 0 else "mañana" if n == 1 else f"en {n} días" if n > 0 else "ayer" if n == -1 else f"hace {-n} días"
        fe = festivos.de(d)
        self.t_info.setText(f"{cu} · semana {d.isocalendar()[1]} · día {d.timetuple().tm_yday}" + (f"\n{fe}" if fe else ""))
        vaciar(self.lista)
        for x in self.notas.get(d.isoformat(), []):
            i = Interruptor(x.get("ok"), lambda v, x=x: self._hecha(x, v), "Hecha")
            f = Fila((V(lab(x["t"], wrap=True), dim(x["h"]) if x.get("h") else dim("sin hora"), g=1), 1), i, ib("basura", "Borrar nota", lambda x=x: self.borrar(x), d=30, z=15), linea=True)
            self.lista.addWidget(f)
        self._proximas()
        tot = sum(len(v) for v in self.notas.values())
        self.decir(f"{tot} nota{'s' if tot != 1 else ''} guardada{'s' if tot != 1 else ''}")

    def _proximas(self, filtro=""):
        vaciar(self.prox)
        hoy = dt.date.today().isoformat()
        c = 0
        for k in sorted(self.notas):
            if not filtro and k <= hoy:
                continue
            for x in self.notas[k]:
                if filtro and filtro.lower() not in x["t"].lower():
                    continue
                try:
                    d = dt.date.fromisoformat(k)
                except ValueError:
                    continue
                f = Fila((lab(x["t"], corta=True), 1), dim(f"{d.day} {MESES[d.month - 1][:3]}"), linea=True)
                f.clic.connect(lambda d=d: self.mes.ir(d))
                self.prox.addWidget(f)
                c += 1
                if c > 11:
                    return
        if not c:
            self.prox.addWidget(dim("Nada que coincida." if filtro else "Sin notas más adelante."))

    def _buscar(self, t):
        self._proximas(t.strip())

    def agregar(self):
        import re
        t = self.texto.text().strip()
        if not t:
            return
        m = re.match(r"(\d{1,2})[:.](\d{2})\s+(.+)", t)
        h = ""
        if m and int(m[1]) < 24 and int(m[2]) < 60:
            h, t = f"{int(m[1]):02}:{m[2]}", m[3]
        k = self.mes.dia.isoformat()
        self.notas.setdefault(k, []).append(dict(t=t, h=h, ok=False))
        self.notas[k].sort(key=lambda x: x.get("h") or "99")
        self.texto.clear()
        self._guardar()

    def _hecha(self, x, v):
        x["ok"] = v
        bus.guardar_json(RUTA_NOTAS, self.notas)
        self.mes.update()

    def borrar(self, x):
        k = self.mes.dia.isoformat()
        self.notas[k].remove(x)
        if not self.notas[k]:
            del self.notas[k]
        self._guardar()

    def del_telefono(self, *_):
        self.notas = leer()
        self.mes.notas = self.notas
        self.mes.update()
        self._dia(self.mes.dia)

    def _guardar(self):
        bus.guardar_json(RUTA_NOTAS, self.notas)
        self.mes.update()
        self._dia(self.mes.dia)

    def _avisar(self):
        h = time.strftime("%H:%M")
        for x in self.notas.get(dt.date.today().isoformat(), []):
            if x.get("h") == h and not x.get("ok") and id(x) not in self._avisadas:
                self._avisadas.add(id(x))
                notify.notify("Calendario", x["t"])

    def exportar(self):
        r = guardar_como(self, "Exportar notas", "calendario.ics", "Calendario (*.ics);;Texto (*.txt)")
        if not r:
            return
        o = []
        if r.endswith(".txt"):
            for k in sorted(self.notas):
                o += [k] + [f"  {x.get('h', '')} {x['t']}".rstrip() for x in self.notas[k]] + [""]
        else:
            r = r if r.endswith(".ics") else r + ".ics"
            o = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//PachiMicroOS//4.0//ES"]
            for k in sorted(self.notas):
                for n, x in enumerate(self.notas[k]):
                    d = k.replace("-", "")
                    ini = f"DTSTART:{d}T{x['h'].replace(':', '')}00" if x.get("h") else f"DTSTART;VALUE=DATE:{d}"
                    tx = x["t"].replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")
                    o += ["BEGIN:VEVENT", f"UID:{d}-{n}@pachimicroos", f"DTSTAMP:{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}", ini, f"SUMMARY:{tx}", "END:VEVENT"]
            o.append("END:VCALENDAR")
        with open(r, "w", encoding="utf-8", newline="\r\n" if r.endswith(".ics") else None) as f:
            f.write("\n".join(o) + "\n")
        self.decir(f"Exportado a {r}")
