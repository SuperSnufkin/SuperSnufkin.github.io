"""Clima: animación en caracteres, 12 horas, 7 días y tus ciudades. Datos de Open-Meteo."""
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from core import bus, notify, settings, theme, tiempo
from core.paths import data_file
from core.ui import (Buscar, Fila, H, Icono, Pagina, V, btn, cabeza, card, dim, h2, ib, lab, menu, scroll, tarea, vaciar)

CIUDADES = data_file("clima_ciudades.json")
NUBE = [r"     .--~~~--.      ", r"  .-(         )~--. ", r" (                 )", r"  `--.___.--.___.-' "]
SOL = ["   \\  |  /   ", "    .---.    ", " --( ::: )-- ", "    `---'    ", "   /  |  \\   "]
LUNA = ["   _..._   ", " .::'   `. ", ":::       :", "`::.     .'", "  `':..-'  "]
MINI = {"sol": ("\\|/", "-O-"), "nubes": ("(~~)", ""), "niebla": ("= =", " = "), "lluvia": ("(~~)", "' ' '"), "nieve": ("(~~)", "* * *"), "tormenta": ("(~~)", " /_ ")}


class Cielo(QWidget):
    """Escena en caracteres de ancho fijo. Solo se mueve cuando está a la vista."""

    def __init__(self):
        super().__init__()
        self.k, self.noche, self.fuerza, self.t, self.gotas = "nubes", False, 1.0, 0, []
        self.setMinimumHeight(330)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.r = QTimer(self)
        self.r.timeout.connect(self._tic)

    def poner(self, k, noche=False, fuerza=1.0):
        self.k, self.noche, self.fuerza, self.gotas = k, noche, fuerza, []
        self.update()

    def showEvent(self, e):
        self.r.start(80)

    def hideEvent(self, e):
        self.r.stop()

    def _tic(self):
        self.t += 1
        self.update()

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.setRenderHint(QPainter.Antialiasing)
        q = QPainterPath()
        q.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(q)
        p.fillRect(self.rect(), QColor(t["pan"]))
        f = QFont(theme.family())
        f.setPixelSize(15)
        p.setFont(f)
        cw, ch = p.fontMetrics().horizontalAdvance("M"), 17
        C, F = self.width() // cw + 1, self.height() // ch + 1

        def tx(x, y, s, c):
            p.setPen(QColor(t[c]))
            p.drawText(QPointF(x * cw, (y + 1) * ch - 4), s)
        rnd = random.Random(5)
        suelo = F - 5
        if self.noche:
            for i in range(C * F // 50):
                x, y = rnd.randrange(C), rnd.randrange(suelo)
                if (x * cw > 420 or y * ch > 200) and (self.t // 6 + i * 7) % 23 > 2:  # no encima del texto
                    tx(x, y, "·" if i % 3 else "+", "dim" if i % 4 else "ink")
        if self.k in ("sol", "nubes"):
            x0, arte = C * .68, LUNA if self.noche else SOL
            if self.k == "nubes":
                x0 += 4
            for i, l in enumerate(arte):
                if not self.noche and self.t // 8 % 2 and i in (0, 4):
                    l = l.replace("\\", "'").replace("/", "'")
                tx(x0, 2 + i, l, "ink" if self.noche else "warm")
        if self.k != "sol":
            n = {"nubes": 3, "niebla": 1}.get(self.k, 4)
            for i in range(n):
                x = (rnd.randrange(C + 20) + self.t * (.05 + i * .02) * (1.4 if self.k == "tormenta" else 1)) % (C + 24) - 22
                for j, l in enumerate(NUBE):
                    tx(x, 1 + i % 3 * 2 + j, l, "dim" if i % 2 else "ink")
        if self.k in ("lluvia", "tormenta", "nieve"):
            meta = int(C * F / (22 if self.k != "nieve" else 34) * self.fuerza)
            while len(self.gotas) < meta:
                self.gotas.append([random.random() * C, random.random() * suelo, random.uniform(.7, 1.5)])
            nieve = self.k == "nieve"
            p.setPen(QColor(t["ink" if nieve else "alt"]))
            for g in self.gotas:
                g[1] += g[2] * (.22 if nieve else 1.1)
                g[0] += math.sin(self.t / 9 + g[2] * 9) * .12 if nieve else -.06
                if g[1] > suelo + 2:
                    g[0], g[1] = random.random() * C, 4
                p.drawText(QPointF(g[0] * cw, g[1] * ch), ("*" if g[2] > 1.1 else "·") if nieve else ("|" if g[2] > 1 else "'"))
        if self.k == "tormenta" and self.t % 46 < 5:
            x, y = 20 + (self.t // 46 * 37) % max(1, C - 30), 6
            for s in ("  /", " /", "/__", "  /", " /", "/"):
                tx(x, y, s, "warm")
                y += 1
            if self.t % 46 < 2:
                p.fillRect(self.rect(), QColor(255, 255, 255, 30))
        if self.k == "niebla":
            for y in range(4, suelo + 2, 2):
                d = int(self.t * (.15 if y % 4 else -.1))
                tx(0, y, "".join("~" if (x + d + y * 7) % 19 < 11 else " " for x in range(C)), "dim" if y % 4 else "line")
        # montañas
        m = random.Random(11)
        x = -2
        while x < C:
            h = m.choice((2, 3, 3, 4, 5))
            for i in range(h):
                tx(x + h - 1 - i, F - h + i - 1, "/", "line")
                tx(x + h + i, F - h + i - 1, "\\", "line")
                if self.k == "nieve" and i == 0:
                    tx(x + h - 1, F - h - 1, "^^", "ink")
            a = m.randrange(1, 7)
            tx(x + h * 2, F - 2, "_" * a, "line")
            x += h * 2 + a


class Horas(QWidget):
    def __init__(self):
        super().__init__()
        self.d = []
        self.setFixedHeight(118)

    def paintEvent(self, e):
        if not self.d:
            return
        p, t, n = QPainter(self), theme.current(), len(self.d)
        p.setRenderHint(QPainter.Antialiasing)
        an = self.width() / n
        lo, hi = min(x[1] for x in self.d), max(x[1] for x in self.d)
        ys = [54 - 30 * (x[1] - lo) / max(1, hi - lo) for x in self.d]
        f = p.font()
        f.setPixelSize(11)
        p.setFont(f)
        for i, (h, g, ll) in enumerate(self.d):
            c = (i + .5) * an
            p.fillRect(QRectF(c - an * .2, 98 - ll * .36, an * .4, max(1, ll * .36)), QColor(t["up2"]))
            p.setPen(QColor(t["dim"]))
            p.drawText(QRectF(c - an / 2, 101, an, 15), Qt.AlignCenter, h)
            p.setPen(QColor(t["ink"]))
            p.drawText(QRectF(c - an / 2, ys[i] - 21, an, 15), Qt.AlignCenter, f"{g:.0f}°")
        p.setPen(QPen(QColor(t["ac"]), 2))
        for i in range(n - 1):
            p.drawLine(QPointF((i + .5) * an, ys[i]), QPointF((i + 1.5) * an, ys[i + 1]))
        p.setBrush(QColor(t["ac"]))
        for i in range(n):
            p.drawEllipse(QPointF((i + .5) * an, ys[i]), 2.5, 2.5)


class Rango(QWidget):
    def __init__(self, a, b, lo, hi):
        super().__init__()
        self.v = a, b, lo, hi
        self.setFixedSize(60, 6)

    def paintEvent(self, e):
        p, t, (a, b, lo, hi) = QPainter(self), theme.current(), self.v
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["up2"]))
        p.drawRoundedRect(self.rect(), 3, 3)
        k = self.width() / max(1, hi - lo)
        p.setBrush(QColor(t["ac"]))
        p.drawRoundedRect(QRectF((a - lo) * k, 0, max(6, (b - a) * k), 6), 3, 3)


class ClimaWidget(Pagina):
    def __init__(self):
        super().__init__()
        self.c, self.avisado = tiempo.ciudad(), None
        self.cielo = Cielo()
        self.n_c, self.n_t, self.n_d, self.n_m = lab("", "grande"), lab("–", "ac", z=75, w=800), lab("Consultando…", "grande"), dim()
        self.n_s = dim()
        self.cielo.setLayout(V(H(Icono("mapa", 18, "warm"), self.n_c, self.n_s, None), 10, self.n_t, self.n_d, self.n_m, None, g=3, m=(24, 20, 24, 20)))
        self.horas = Horas()
        self.dat = {}
        fila = H(g=12)
        for k, i, n in (("viento", "radio", "Viento"), ("humedad", "gota", "Humedad"), ("uv", "sol", "Índice UV"), ("aire", "co2", "Calidad del aire")):
            a, b = lab("–", z=6, w=800), dim(" ")
            self.dat[k] = a, b
            fila.addWidget(card(H(Icono(i, 16), h2(n), None), a, b, g=5), 1)
        izq = V((self.cielo, 1), card(H(h2("Próximas 12 horas"), None, dim("línea: temperatura · barras: lluvia")), self.horas), fila, g=12)
        self.dias, self.mias = V(g=0), V(g=0)
        self.av_t, self.av_d = lab("Sin lluvia a la vista", "b"), dim("Te aviso media hora antes si cambia.", wrap=True)
        der = V(card(h2("7 días"), self.dias), card(h2("Mis ciudades"), self.mias, btn("Añadir la que estás viendo", "mas", self.anadir, "ghost")), card(H(Icono("campana", 17, "warm"), (self.av_t, 1)), self.av_d), None, g=12)
        s = scroll(der)
        s.setFixedWidth(330)
        self.q = Buscar("Buscar ciudad", None, self.buscar)
        self.q.setFixedWidth(210)
        self.setLayout(V(cabeza("clima", self.q, ib("mapa", "Usar la ciudad donde estoy", self.ubicar, "sec")), (H((scroll(izq), 1), s, g=14), 1), g=8, m=(20, 8, 20, 14)))
        self.r = QTimer(self)
        self.r.timeout.connect(lambda: self.ver(self.c))
        self.r.start(15 * 60000)
        if settings.get("city_auto"):
            self.ubicar()
        else:
            self.ver(self.c)

    def ubicar(self):
        self.decir("Buscando tu ciudad…")

        def listo(c):
            if c:
                tiempo.fijar(c, auto=True)
                self.ver(c, "tu ciudad actual")
            else:
                self.ver(self.c, "la última que usaste")
        tarea(tiempo.ubicar, listo, lambda e: self.ver(self.c), self)

    def buscar(self, t):
        if not t:
            return

        def listo(r):
            if not r:
                return self.decir(f"No encontré «{t}»")
            if len(r) == 1:
                return self.elegir(r[0])
            menu(self, *[(f"{c['nombre']}, {c['region']}", "mapa", lambda c=c: self.elegir(c)) for c in r]).exec(self.q.mapToGlobal(self.q.rect().bottomLeft()))
        tarea(lambda: tiempo.buscar(t), listo, lambda e: self.decir("No hay conexión para buscar"), self)

    def elegir(self, c):
        tiempo.fijar(c)
        self.q.clear()
        self.ver(c)

    def ver(self, c, sub=""):
        self.c = c
        self.n_c.setText(c["nombre"])
        self.n_s.setText(sub)
        tarea(lambda: tiempo.clima(c), lambda d: self._pinta(d, c), self._sin, self)
        tarea(lambda: tiempo.aire(c), self._aire, None, self)
        self._ciudades()

    def _sin(self, e):
        self.n_d.setText("Sin conexión")
        self.n_m.setText("Revisa tu internet. Lo intento de nuevo en 15 minutos.")
        self.decir("No se pudo consultar Open-Meteo")

    def _aire(self, a):
        v = a.get("us_aqi")
        if v is not None:
            self.dat["aire"][0].setText(f"{v:.0f}")
            self.dat["aire"][1].setText(tiempo.nivel_aire(v)[0])

    def _pinta(self, d, c):
        if c is not self.c:
            return
        a, h, dd = d["current"], d["hourly"], d["daily"]
        t, k = tiempo.WMO.get(a["weather_code"], ("", "nubes"))
        self.cielo.poner(k, not a["is_day"], min(2.2, .7 + a.get("precipitation", 0) * .5))
        self.n_t.setText(f"{a['temperature_2m']:.0f}°")
        self.n_d.setText(t)
        self.n_m.setText(f"máx. {dd['temperature_2m_max'][0]:.0f}° · mín. {dd['temperature_2m_min'][0]:.0f}° · se siente como {a['apparent_temperature']:.0f}°")
        i0 = next((i for i, x in enumerate(h["time"]) if x[:13] >= a["time"][:13]), 0)
        rg = range(i0, min(i0 + 12, len(h["time"])))
        self.horas.d = [(h["time"][i][11:16], h["temperature_2m"][i], h["precipitation_probability"][i] or 0) for i in rg]
        self.horas.update()
        uv = h["uv_index"][i0] or 0
        for q, x, y in (("viento", f"{a['wind_speed_10m']:.0f} km/h", "del " + tiempo.viento(a["wind_direction_10m"])), ("humedad", f"{a['relative_humidity_2m']:.0f} %", f"rocío {a['dew_point_2m']:.0f}°"),
                        ("uv", f"{uv:.0f}", "bajo" if uv < 3 else "moderado" if uv < 6 else "alto" if uv < 8 else "muy alto")):
            self.dat[q][0].setText(x)
            self.dat[q][1].setText(y)
        vaciar(self.dias)
        lo, hi = min(dd["temperature_2m_min"]), max(dd["temperature_2m_max"])
        for i, x in enumerate(dd["time"]):
            n = "hoy" if i == 0 else ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"][time.strptime(x, "%Y-%m-%d").tm_wday]
            kk = tiempo.WMO.get(dd["weather_code"][i], ("", "nubes"))
            m = lab("\n".join(MINI[kk[1]]), "warm" if kk[1] == "sol" else "alt", z=-3)
            m.setFixedWidth(40)
            m.setToolTip(kk[0])
            nn = lab(n, "b" if i == 0 else None)
            nn.setFixedWidth(34)
            self.dias.addWidget(Fila(nn, m, None, dim(f"{dd['temperature_2m_min'][i]:.0f}°"), Rango(dd["temperature_2m_min"][i], dd["temperature_2m_max"][i], lo, hi), lab(f"{dd['temperature_2m_max'][i]:.0f}°"), lab(f"{dd['precipitation_probability_max'][i] or 0:>3} %", "alt"), linea=i < 6, m=(2, 3, 2, 3), alto=40))
        ll = next((i for i in rg if (h["precipitation_probability"][i] or 0) >= 55), None)
        if ll is not None:
            hh = h["time"][ll][11:16]
            self.av_t.setText(f"Lluvia a las {hh}" if ll > i0 else "Lluvia en esta hora")
            self.av_d.setText(f"{h['precipitation_probability'][ll]} % de probabilidad.")
            if ll == i0 + 1 and self.avisado != h["time"][ll]:
                self.avisado = h["time"][ll]
                notify.notify("Clima", f"Puede llover en {c['nombre']} a las {hh}.")
        self.decir(f"Open-Meteo, sin cuenta ni clave · {time.strftime('%H:%M')}")

    def _ciudades(self):
        vaciar(self.mias)
        cs = bus.leer_json(CIUDADES, [])
        for c in cs:
            g, tx = lab("–", "b"), dim("")
            f = Fila((lab(c["nombre"], corta=True), 1), tx, g, linea=True)
            f.setCursor(Qt.PointingHandCursor)
            f.clic.connect(lambda c=c: self.elegir(c))
            f.menu.connect(lambda p, c=c: menu(self, ("Quitar de mis ciudades", "basura", lambda: self._quitar(c))).exec(p))

            def pon(d, g=g, tx=tx):
                g.setText(f"{d['current']['temperature_2m']:.0f}°")
                tx.setText(tiempo.WMO.get(d["current"]["weather_code"], ("", ""))[1])
            tarea(lambda c=c: tiempo.clima(c), pon, None, g)
            self.mias.addWidget(f)

    def anadir(self):
        cs = bus.leer_json(CIUDADES, [])
        if all(c["nombre"] != self.c["nombre"] for c in cs):
            bus.guardar_json(CIUDADES, cs + [self.c])
        self._ciudades()

    def _quitar(self, c):
        bus.guardar_json(CIUDADES, [x for x in bus.leer_json(CIUDADES, []) if x != c])
        self._ciudades()

    def closeEvent(self, e):
        self.r.stop()
        super().closeEvent(e)
