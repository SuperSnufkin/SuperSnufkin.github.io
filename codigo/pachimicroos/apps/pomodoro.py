"""Pomodoro: trabajo, descansos, tareas y racha."""
import datetime as dt
import math
import struct
import time
import wave

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtWidgets import QLineEdit, QSizePolicy, QWidget

from core import bus, notify, theme
from core.paths import data_dir, data_file
from core.ui import Ajuste, Fila, H, Pagina, Seg, V, cabeza, card, dim, h2, ib, lab, pri, scroll, sw, vaciar

ARCHIVO = data_file("pomodoro.json")
MODOS = [("Trabajo", "trabajo"), ("Descanso", "corto"), ("Descanso largo", "largo")]


def _campana():
    r = data_dir() / "cache" / "campana.wav"
    if not r.exists():
        r.parent.mkdir(exist_ok=True)
        with wave.open(str(r), "wb") as w:
            w.setparams((1, 2, 22050, 0, "NONE", ""))
            w.writeframes(b"".join(struct.pack("<h", int(9000 * math.exp(-i / 9000) * (math.sin(i * 880 * 6.2832 / 22050) + .5 * math.sin(i * 1320 * 6.2832 / 22050)))) for i in range(33000)))
    return str(r)


class Reloj(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setMinimumSize(250, 250)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def paintEvent(self, e):
        a, t, p = self.app, theme.current(), QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = min(self.width(), self.height(), 420) - 20
        r = QRectF((self.width() - s) / 2, (self.height() - s) / 2, s, s)
        n, f = 60, 1 - a.queda / max(1, a.total)
        p.translate(r.center())
        for i in range(n):
            p.setPen(QPen(QColor(t["ac"] if i < f * n else t["up2"]), 6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(0, int(-s / 2 + 8), 0, int(-s / 2 + 22))
            p.rotate(360 / n)
        p.resetTransform()
        q = p.font()
        q.setPixelSize(int(s * .24))
        q.setBold(True)
        p.setFont(q)
        p.setPen(QColor(t["ac"]))
        p.drawText(r, Qt.AlignCenter, f"{math.ceil(a.queda) // 60:02}:{math.ceil(a.queda) % 60:02}")
        q.setPixelSize(theme.font_size() + 2)
        q.setBold(False)
        p.setFont(q)
        p.setPen(QColor(t["dim"]))
        p.drawText(r.adjusted(0, s * .34, 0, 0), Qt.AlignCenter, f"{MODOS[a.modo][0]} · {a.ciclo % 4 + 1} de 4")


class Semana(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setFixedHeight(120)

    def paintEvent(self, e):
        p, t, hoy = QPainter(self), theme.current(), dt.date.today()
        ds = [hoy - dt.timedelta(days=i) for i in range(6, -1, -1)]
        vs = [sum(x["min"] for x in self.app.d["hechos"] if x["dia"] == d.isoformat()) for d in ds]
        m, an = max(vs + [60]), self.width() / 7
        for i, (d, v) in enumerate(zip(ds, vs)):
            h = 76 * v / m
            p.fillRect(QRectF(i * an + 5, 96 - h, an - 10, max(h, 2)), QColor(t["ac"] if d == hoy else t["up2"]))
            p.setPen(QColor(t["dim"]))
            p.drawText(QRectF(i * an, 100, an, 18), Qt.AlignCenter, "LMMJVSD"[d.weekday()])
            if v:
                p.setPen(QColor(t["ink"]))
                p.drawText(QRectF(i * an, 78 - h, an, 16), Qt.AlignCenter, str(v))


class PomodoroTimer(Pagina):
    def __init__(self):
        super().__init__()
        self.d = {"trabajo": 25, "corto": 5, "largo": 15, "auto": False, "sonido": True, "tareas": [], "hechos": [], **bus.leer_json(ARCHIVO, {})}
        self.modo, self.ciclo, self.fin = 0, 0, None
        self.total = self.queda = self.d["trabajo"] * 60
        self.reloj = Reloj(self)
        self.modos = Seg([m[0] for m in MODOS], self.ir_modo)
        self.b = pri("Empezar", "play", self.alternar)
        self.b.setMinimumWidth(150)
        centro = V(H(None, self.modos, None), (self.reloj, 1), H(None, ib("rep", "Reiniciar", self.reiniciar, "sec"), self.b, ib("sig", "Saltar", lambda: self._siguiente(False), "sec"), None), g=14)
        self.q = QLineEdit()
        self.q.setPlaceholderText("¿En qué vas a trabajar?")
        self.q.returnPressed.connect(self.agregar)
        self.tareas = V(g=0)
        self.t_hoy, self.t_racha, self.t_tot = lab("", z=9, w=800), lab("", z=9, w=800), lab("", z=9, w=800)
        self.semana = Semana(self)
        cifras = H(*[(V(a, dim(b), g=0), 1) for a, b in ((self.t_hoy, "hoy"), (self.t_racha, "días seguidos"), (self.t_tot, "en total"))])
        fa, _ = sw("Empezar lo siguiente solo", self.d["auto"], lambda v: self._op("auto", v))
        fs, _ = sw("Campana al terminar", self.d["sonido"], lambda v: self._op("sonido", v))
        mins = [Ajuste(n, 1, 90 if k == "trabajo" else 45, self.d[k], lambda v, k=k: self._min(k, v), "{:.0f} min", ancho=112, avalor=52) for n, k in MODOS]
        lado = V(card(h2("Tareas"), H((self.q, 1), ib("mas", "Añadir tarea", self.agregar, "pri")), self.tareas), card(h2("Tu semana, en minutos"), cifras, self.semana), card(h2("Duración"), *mins, fa, fs), None, g=12)
        s = scroll(lado)
        s.setFixedWidth(350)
        self.setLayout(V(cabeza("pomodoro"), (H((centro, 1), s, g=18), 1), g=8, m=(20, 8, 20, 14)))
        self.snd = QSoundEffect(self)
        self.snd.setSource(QUrl.fromLocalFile(_campana()))
        self.t = QTimer(self)
        self.t.timeout.connect(self._tic)
        self._pinta_tareas()
        self._cifras()

    def _op(self, k, v):
        self.d[k] = v
        self._guardar()

    def _guardar(self):
        bus.guardar_json(ARCHIVO, self.d)

    def _min(self, k, v):
        self._op(k, int(v))
        if self.fin is None and MODOS[self.modo][1] == k:
            self.reiniciar()

    def alternar(self):
        if self.fin is None:
            self.fin = time.monotonic() + self.queda
            self.t.start(200)
        else:
            self.queda, self.fin = max(0, self.fin - time.monotonic()), None
            self.t.stop()
        self._boton()

    def _boton(self):
        self.b.setText("Pausar" if self.fin else "Empezar" if self.queda == self.total else "Seguir")
        self.b.icono("pausa" if self.fin else "play")
        self.reloj.update()

    def reiniciar(self):
        self.fin = None
        self.t.stop()
        self.total = self.queda = self.d[MODOS[self.modo][1]] * 60
        self._boton()

    def ir_modo(self, m):
        self.modo = m
        self.modos.poner(m)
        self.reiniciar()

    def _tic(self):
        self.queda = max(0, self.fin - time.monotonic())
        self.reloj.update()
        self.decir(f"{MODOS[self.modo][0]}: quedan {math.ceil(self.queda / 60)} min")
        if self.queda <= 0:
            self._siguiente(True)

    def _siguiente(self, terminado):
        if terminado:
            if self.d["sonido"]:
                self.snd.play()
            if self.modo == 0:
                tarea = next((x["t"] for x in self.d["tareas"] if x.get("act") and not x.get("ok")), "")
                self.d["hechos"].append(dict(dia=dt.date.today().isoformat(), h=time.strftime("%H:%M"), min=self.d["trabajo"], t=tarea))
                for x in self.d["tareas"]:
                    if x.get("act"):
                        x["n"] = x.get("n", 0) + 1
                self._guardar()
                self._cifras()
                self._pinta_tareas()
            notify.notify("Pomodoro", "Toca descansar un rato." if self.modo == 0 else "Se acabó el descanso. A lo tuyo.")
        if self.modo == 0:
            self.ciclo += 1
            self.ir_modo(2 if self.ciclo % 4 == 0 else 1)
        else:
            self.ir_modo(0)
        if terminado and self.d["auto"]:
            self.alternar()

    def agregar(self):
        t = self.q.text().strip()
        if t:
            self.d["tareas"].append(dict(t=t, n=0, ok=False, act=not any(x.get("act") for x in self.d["tareas"])))
            self.q.clear()
            self._guardar()
            self._pinta_tareas()

    def _pinta_tareas(self):
        vaciar(self.tareas)
        for x in self.d["tareas"]:
            f = Fila(ib("ok", "Marcar como hecha", lambda x=x: self._cambia(x, "ok"), "sec", 28, 14, color="ac" if x.get("ok") else "up2"),
                     (lab(x["t"], "dim" if x.get("ok") else None, corta=True), 1), dim(f"{x.get('n', 0)} ✕ {self.d['trabajo']}"),
                     ib("basura", "Borrar tarea", lambda x=x: self._cambia(x, None), d=28, z=14), sel=bool(x.get("act") and not x.get("ok")), linea=True, m=(4, 5, 2, 5))
            f.setToolTip("Haz clic para trabajar en esta")
            f.clic.connect(lambda x=x: self._cambia(x, "act"))
            self.tareas.addWidget(f)
        if not self.d["tareas"]:
            self.tareas.addWidget(dim("Apunta una cosa y empieza el reloj.", wrap=True))

    def _cambia(self, x, k):
        if k is None:
            self.d["tareas"].remove(x)
        elif k == "ok":
            x["ok"] = not x.get("ok")
        else:
            for y in self.d["tareas"]:
                y["act"] = y is x
        self._guardar()
        self._pinta_tareas()

    def _cifras(self):
        hs, hoy = self.d["hechos"], dt.date.today()
        dias = {x["dia"] for x in hs}
        n, d = 0, hoy if hoy.isoformat() in dias else hoy - dt.timedelta(days=1)
        while d.isoformat() in dias:
            n, d = n + 1, d - dt.timedelta(days=1)
        m = sum(x["min"] for x in hs)
        self.t_hoy.setText(str(sum(x["dia"] == hoy.isoformat() for x in hs)))
        self.t_racha.setText(str(n))
        self.t_tot.setText(f"{m // 60} h" if m >= 60 else f"{m} min")
        self.semana.update()
        self.decir(f"{len(hs)} pomodoros terminados")

    def closeEvent(self, e):
        self.t.stop()
        self._guardar()
        super().closeEvent(e)
