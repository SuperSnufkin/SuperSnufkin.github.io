"""El Ahora: tu ciudad y el mundo hoy, con calendario y la ciudad que elijas."""
import datetime as dt
import html
import math
import re
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QComboBox, QWidget

from apps.calendario import Mes, leer
from core import bus, festivos, theme, tiempo
from core.palabras import PALABRAS
from core.paths import data_file
from core.ui import (DIAS, MESES, Buscar, Fila, H, Icono, Pagina, Rejilla, Seg, V, btn, cabeza, card, dim, h2, ib, lab, menu, pedir, scroll, tarea, vaciar)

CIUDADES = data_file("clima_ciudades.json")
FEEDS = {"México": [("Excélsior", "https://www.excelsior.com.mx/rss"), ("BBC Mundo", "https://feeds.bbci.co.uk/mundo/topics/cpzd498zkxgt/rss.xml")],
         "Mundo": [("BBC Mundo", "https://feeds.bbci.co.uk/mundo/rss.xml")],
         "Ciencia": [("BBC Mundo", "https://feeds.bbci.co.uk/mundo/topics/c404v61z99rt/rss.xml"), ("Agencia SINC", "https://www.agenciasinc.es/rss/feed/ultimas_noticias")]}
FASES = ["Luna nueva", "Creciente", "Cuarto creciente", "Gibosa creciente", "Luna llena", "Gibosa menguante", "Cuarto menguante", "Menguante"]
CICLO = 29.530588853


def luna(d=None):
    """Nombre, edad en días y fracción iluminada. Error de unas horas."""
    d = d or dt.datetime.now(dt.timezone.utc)
    e = ((d - dt.datetime(2000, 1, 6, 18, 14, tzinfo=dt.timezone.utc)).total_seconds() / 86400) % CICLO
    return FASES[int(e / CICLO * 8 + .5) % 8], e, (1 - math.cos(2 * math.pi * e / CICLO)) / 2


def poblacion(t=None):
    """ONU, World Population Prospects 2024: 8 161 972 572 a mitad de 2024 y unos 69.6 millones más por año."""
    return 8161972572 + ((t or time.time()) - 1719792000) / 31557600 * 69.6e6


def limpio(t):
    t = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", t or "", flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", "", t)).strip()


class DibujoLuna(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(76, 76)
        self.e = 0

    def paintEvent(self, e):
        p, r = QPainter(self), 34
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(38, 38)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.current()["up2"]))
        p.drawEllipse(QPointF(0, 0), r, r)
        f = self.e / CICLO
        k = math.cos(2 * math.pi * f)  # 1 nueva, -1 llena
        q = QPainterPath(QPointF(0, -r))
        q.arcTo(QRectF(-r, -r, 2 * r, 2 * r), 90, -180 if f < .5 else 180)
        w = abs(k) * r
        creciente = f < .5
        sentido = (180 if k > 0 else -180) * (1 if creciente else -1)
        q.arcTo(QRectF(-w, -r, 2 * w, 2 * r), 270, sentido)
        p.setBrush(QColor("#f4ecd0"))
        p.drawPath(q)


class Arco(QWidget):
    """Recorrido del sol entre la salida y la puesta."""

    def __init__(self):
        super().__init__()
        self.a = self.b = None
        self.setFixedHeight(104)

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.setRenderHint(QPainter.Antialiasing)
        w, y0 = self.width(), 90
        r = QRectF(10, 12, w - 20, 156)
        p.setPen(QPen(QColor(t["line"]), 2, Qt.DotLine))
        p.drawArc(r, 0, 180 * 16)
        p.setPen(QPen(QColor(t["line"]), 1))
        p.drawLine(0, y0, w, y0)
        if self.a:
            f = (time.time() - self.a) / max(1, self.b - self.a)
            d = 0 < f < 1
            g = math.pi * (1 - min(1, max(0, f)))
            c = QPointF(r.center().x() + r.width() / 2 * math.cos(g), r.center().y() - r.height() / 2 * math.sin(g))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["warm"] if d else t["up2"]))
            p.drawEllipse(c, 9, 9)


class Dato(QWidget):
    def __init__(self, icono, nombre, color="ac"):
        super().__init__()
        self.v, self.d = lab("…", z=6, w=800, corta=True), dim("", wrap=True)
        self.setLayout(V(card(H(Icono(icono, 16, color), h2(nombre), None), self.v, self.d, None, g=6)))

    def poner(self, v, d=""):
        self.v.setText(v)
        self.d.setText(d)


class ElAhora(Pagina):
    def __init__(self):
        super().__init__()
        self.ciu, self.otra, self.fecha = tiempo.ciudad(), None, dt.date.today()
        self.combo = QComboBox()
        self.combo.setMinimumWidth(190)
        self.combo.activated.connect(self._elige)
        self.q = Buscar("Otra ciudad", None, self._busca)
        self.q.setFixedWidth(170)
        self.mes = Mes()
        self.mes.setFixedHeight(216)
        self.mes.notas = leer()
        self.mes.elegido.connect(self._dia)
        self.t_mes = lab("", "b")
        cal = card(H(ib("izq", "Mes anterior", lambda: self._mes(-1), d=30), None, self.t_mes, None, ib("der", "Mes siguiente", lambda: self._mes(1), d=30)), self.mes, H(btn("Hoy", None, lambda: self.mes.ir(dt.date.today())), btn("Abrir calendario", "calendario", self._abre_cal), None))
        self.d_t, self.d_l = h2(""), V(g=0)
        self.p_t, self.p_d = lab("", "grande"), dim("", wrap=True)
        self.hoy_l = V(g=0)
        izq = V(cal, card(self.d_t, self.d_l, g=4), card(h2("Palabra del día"), self.p_t, self.p_d), None, g=12)
        self.clima, self.aire, self.sismo = Dato("clima", "Clima", "warm"), Dato("nube", "Calidad del aire"), Dato("rayo", "Último sismo", "warm")
        self.pob, self.peso, self.luz = Dato("persona", "Población mundial"), Dato("tabla", "Peso y dólar"), Dato("co2", "Electricidad")
        self.luz.poner("474 g CO₂/kWh", "México en 2025, según Ember. El promedio mundial fue 458.")
        self.lu, self.lu_t, self.lu_d = DibujoLuna(), lab("", "grande"), dim("", wrap=True)
        self.sol, self.s_a, self.s_b, self.s_d = Arco(), lab(""), lab(""), dim("")
        r1, r2, r3 = Rejilla(210, 12, 3), Rejilla(280, 12, 2), Rejilla(210, 12, 3)
        self.cmp = V(g=0)
        self.cmp_w = card(H(h2("Comparar"), None, ib("x", "Dejar de comparar", lambda: self._comparar(None), d=28, z=14)), self.cmp)
        self.cmp_w.hide()
        self.seg = Seg(list(FEEDS), lambda _: self._noticias())
        self.not_l = V(g=0)
        der = V(r1, self.cmp_w, r2, r3, card(H(h2("Noticias"), None, self.seg), self.not_l), card(h2("Un día como hoy"), self.hoy_l), None, g=12)
        iz = scroll(izq)
        iz.setFixedWidth(318)
        self.setLayout(V(cabeza("ahora", self.q, self.combo, btn("Comparar ciudad", "mas", self._menu_comparar), ib("recargar", "Actualizar", self.actualizar, "sec")), (H(iz, (scroll(der), 1), g=12), 1), g=8, m=(20, 8, 20, 14)))
        r1.poner([self.clima, self.aire, self.sismo])
        r2.poner([card(H(self.lu, (V(h2("Luna"), self.lu_t, self.lu_d, None, g=4), 1), g=16)), card(h2("Sol"), self.sol, H(self.s_a, None, self.s_d, None, self.s_b))])
        r3.poner([self.pob, self.peso, self.luz])
        self.r = QTimer(self)
        self.r.timeout.connect(self._vivo)
        self.r.start(1000)
        self._n = 0
        self._combo()
        self.mes.ir(self.fecha)
        self.actualizar()

    # ------------------------------------------------------------ ciudad
    def _ciudades(self):
        cs = [self.ciu] + [c for c in bus.leer_json(CIUDADES, []) if c["nombre"] != self.ciu["nombre"]]
        return cs

    def _combo(self):
        self.combo.clear()
        for c in self._ciudades():
            self.combo.addItem(c["nombre"], c)

    def _elige(self, i):
        self._pone(self.combo.itemData(i))

    def _pone(self, c):
        self.ciu = c
        tiempo.fijar(c)
        cs = bus.leer_json(CIUDADES, [])
        if all(x["nombre"] != c["nombre"] for x in cs):
            bus.guardar_json(CIUDADES, cs + [c])
        self._combo()
        self.actualizar()

    def _busca(self, t, luego=None):
        def ok(r):
            self.q.clear()
            if r:
                menu(self, *[(f"{c['nombre']}, {c['region']}", "mapa", lambda c=c: (luego or self._pone)(c)) for c in r]).exec(self.q.mapToGlobal(self.q.rect().bottomLeft()))
            else:
                self.decir(f"No encontré «{t}»")
        if t:
            tarea(lambda: tiempo.buscar(t), ok, lambda e: self.decir("No hay conexión para buscar"), self)

    def _menu_comparar(self):
        from PySide6.QtWidgets import QInputDialog
        cs = [c for c in self._ciudades()[1:]]

        def otra():
            t, ok = QInputDialog.getText(self, "Comparar ciudad", "¿Con qué ciudad?")
            if ok and t:
                self._busca(t, self._comparar)
        menu(self, *[(c["nombre"], "mapa", lambda c=c: self._comparar(c)) for c in cs], *([None] if cs else []), ("Buscar otra…", "buscar", otra)).exec(self.combo.mapToGlobal(self.combo.rect().bottomLeft()))

    def _comparar(self, c):
        self.otra = c
        self.cmp_w.setVisible(bool(c))
        if not c:
            return

        def f():
            return [(x, tiempo.clima(x)) for x in (self.ciu, c)]

        def ok(r):
            vaciar(self.cmp)
            fs = [("", [x["nombre"] for x, _ in r])]
            ah = time.time()
            hs = [time.strftime("%H:%M", time.gmtime(ah + d["utc_offset_seconds"])) for _, d in r]
            fs += [("Hora", hs), ("Ahora", [f"{d['current']['temperature_2m']:.0f}°, {tiempo.WMO.get(d['current']['weather_code'], ('',))[0].lower()}" for _, d in r]),
                   ("Máx. y mín.", [f"{d['daily']['temperature_2m_max'][0]:.0f}° / {d['daily']['temperature_2m_min'][0]:.0f}°" for _, d in r]), ("Humedad", [f"{d['current']['relative_humidity_2m']:.0f} %" for _, d in r]),
                   ("Sale el sol", [d["daily"]["sunrise"][0][11:] for _, d in r]), ("Se pone", [d["daily"]["sunset"][0][11:] for _, d in r])]
            for i, (n, v) in enumerate(fs):
                k = dim(n)
                k.setFixedWidth(110)
                self.cmp.addWidget(Fila(k, *[(lab(x, None if i else "b", corta=True), 1) for x in v], linea=i < len(fs) - 1))
        tarea(f, ok, lambda e: self.decir("No se pudo comparar: sin conexión"), self)

    # ------------------------------------------------------------ día
    def _mes(self, n):
        self.mes.mover(n)
        self._titulo()

    def _titulo(self):
        self.t_mes.setText(f"{MESES[self.mes.mes.month - 1].capitalize()} {self.mes.mes.year}")

    def _abre_cal(self):
        bus.abrir("calendario", "ir_a", self.fecha.isoformat())

    def _dia(self, d):
        self.fecha = d
        self._titulo()
        self.d_t.setText(f"{DIAS[d.weekday()].capitalize()} {d.day} de {MESES[d.month - 1]}")
        vaciar(self.d_l)
        fe = festivos.de(d)
        fs = [(fe, "festivo", "warm")] if fe else []
        fs += [(x["t"], x.get("h") or "nota", "alt") for x in self.mes.notas.get(d.isoformat(), [])]
        bis = 366 if d.year % 4 == 0 and (d.year % 100 or d.year % 400 == 0) else 365
        fs.append((f"Semana {d.isocalendar()[1]} · día {d.timetuple().tm_yday} de {bis}", "", None))
        for i, (a, b, c) in enumerate(fs):
            self.d_l.addWidget(Fila((lab(a, wrap=True), 1), lab(b, c or "dim"), linea=i < len(fs) - 1, m=(2, 7, 2, 7)))
        p = PALABRAS[d.toordinal() % len(PALABRAS)]
        self.p_t.setText(p[0])
        self.p_d.setText(p[1])
        n, e, il = luna(dt.datetime(d.year, d.month, d.day, 12, tzinfo=dt.timezone.utc) if d != dt.date.today() else None)
        self.lu.e = e
        self.lu.update()
        self.lu_t.setText(n)
        fa = lambda o: d + dt.timedelta(days=(o - e) % CICLO)
        ll, nv = fa(CICLO / 2), fa(0)
        self.lu_d.setText(f"{il * 100:.0f} % iluminada\nLlena: {ll.day} de {MESES[ll.month - 1]}\nNueva: {nv.day} de {MESES[nv.month - 1]}")
        vaciar(self.hoy_l)
        self.hoy_l.addWidget(dim("Consultando Wikipedia…"))

        def ok(r, d=d):
            if d != self.fecha:
                return
            vaciar(self.hoy_l)
            for i, x in enumerate(r):
                a = lab(str(x["year"]), "ac", w=700)
                a.setFixedWidth(52)
                f = Fila(a, (lab(x["text"], wrap=True), 1), linea=i < len(r) - 1)
                u = next((p["content_urls"]["desktop"]["page"] for p in x.get("pages", []) if "content_urls" in p), None)
                if u:
                    f.setCursor(Qt.PointingHandCursor)
                    f.clic.connect(lambda u=u: bus.abrir("navegador", "ir", u))
                self.hoy_l.addWidget(f)

        def mal(e):
            vaciar(self.hoy_l)
            self.hoy_l.addWidget(dim("Necesita conexión."))
        tarea(lambda: sorted(pedir(f"https://es.wikipedia.org/api/rest_v1/feed/onthisday/events/{d.month}/{d.day}").json()["events"][:40:5], key=lambda x: x["year"])[-7:], ok, mal, self)

    # ------------------------------------------------------------ datos
    def _vivo(self):
        self._n += 1
        self.pob.v.setText(f"{poblacion():,.0f}".replace(",", " "))
        if self._n % 60 == 0:
            self.sol.update()
        if self._n % 900 == 0:
            self.actualizar()

    def actualizar(self):
        c = self.ciu
        self.pob.poner(f"{poblacion():,.0f}".replace(",", " "), "Estimación en vivo con la proyección de la ONU de 2024.")
        self.decir("Consultando…")

        def cl(d):
            a, x = d["current"], d["daily"]
            t, _ = tiempo.WMO.get(a["weather_code"], ("", ""))
            self.clima.poner(f"{a['temperature_2m']:.0f}° · {t.lower()}", f"Máxima {x['temperature_2m_max'][0]:.0f}°, mínima {x['temperature_2m_min'][0]:.0f}°. Lluvia: {x['precipitation_probability_max'][0] or 0} %.")
            o = d["utc_offset_seconds"]
            ep = lambda s: dt.datetime.fromisoformat(s + ":00+00:00").timestamp() - o
            self.sol.a, self.sol.b = ep(x["sunrise"][0]), ep(x["sunset"][0])
            self.sol.update()
            self.s_a.setText("sale " + x["sunrise"][0][11:])
            self.s_b.setText("se pone " + x["sunset"][0][11:])
            m = int((self.sol.b - self.sol.a) / 60)
            self.s_d.setText(f"{m // 60} h {m % 60} min de luz")
            self.decir(f"Actualizado a las {time.strftime('%H:%M')} · {c['nombre']}")
        sin = lambda w: (lambda e: w.poner("Sin datos", "No se pudo consultar. Revisa tu conexión."))
        tarea(lambda: tiempo.clima(c), cl, lambda e: (sin(self.clima)(e), self.decir("Sin conexión")), self)

        def ai(a):
            n, k = tiempo.nivel_aire(a["us_aqi"])
            self.aire.poner(f"{a['us_aqi']:.0f} · {n}", f"{k} PM2.5: {a['pm2_5']:.0f} µg/m³.")
        tarea(lambda: tiempo.aire(c), ai, sin(self.aire), self)

        def si():
            f = pedir("https://earthquake.usgs.gov/fdsnws/event/1/query", dict(format="geojson", latitude=c["lat"], longitude=c["lon"], maxradiuskm=500, minmagnitude=2.5, limit=1, orderby="time",
                                                                            starttime=(dt.date.today() - dt.timedelta(days=90)).isoformat())).json()["features"]
            return f[0]["properties"] if f else None

        def sp(x):
            if not x:
                return self.sismo.poner("Ninguno", "Sin sismos de 2.5 o más a 500 km en 90 días, según USGS.")
            h = (time.time() * 1000 - x["time"]) / 3.6e6
            self.sismo.poner(f"M {x['mag']:.1f} · hace {h:.0f} h" if h < 48 else f"M {x['mag']:.1f} · hace {h / 24:.0f} días", x["place"])
        tarea(si, sp, sin(self.sismo), self)

        def pe(x):
            a, b = x
            self.peso.poner(f"${a['rates']['MXN']:.2f} por dólar", f"Un euro: ${b['rates']['MXN']:.2f}. Banco Central Europeo, {a['date']}.")
        tarea(lambda: tuple(pedir("https://api.frankfurter.dev/v1/latest", dict(base=m, symbols="MXN")).json() for m in ("USD", "EUR")), pe, sin(self.peso), self)
        self._noticias()

    def _noticias(self):
        k = list(FEEDS)[self.seg.i]

        def f():
            import feedparser
            o = []
            for n, u in FEEDS[k]:
                try:
                    for e in feedparser.parse(pedir(u).content).entries[:6]:
                        t = e.get("published_parsed")
                        o.append((limpio(e.title), n, time.time() - (__import__("calendar").timegm(t) if t else time.time()), e.get("link", "")))
                except Exception:
                    continue
            if not o:
                raise OSError("sin noticias")
            return sorted(o, key=lambda x: x[2])[:8]

        def ok(r):
            if k != list(FEEDS)[self.seg.i]:
                return
            vaciar(self.not_l)
            for i, (t, n, s, u) in enumerate(r):
                h = f"{s / 60:.0f} min" if s < 3600 else f"{s / 3600:.0f} h" if s < 86400 else f"{s / 86400:.0f} d"
                w = Fila((lab(t, wrap=True), 1), dim(f"{n} · {h}"), linea=i < len(r) - 1)
                w.setCursor(Qt.PointingHandCursor)
                w.clic.connect(lambda u=u: bus.abrir("navegador", "ir", u))
                self.not_l.addWidget(w)

        def mal(e):
            vaciar(self.not_l)
            self.not_l.addWidget(dim("No se pudieron traer las noticias. Revisa tu conexión."))
        tarea(f, ok, mal, self)

    def closeEvent(self, e):
        self.r.stop()
        super().closeEvent(e)
