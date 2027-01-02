"""Pachi CO2: huella de tu internet con los factores de 2026, a la vista y editables."""
import datetime as dt
import time
from urllib.parse import urljoin

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QDialog, QLineEdit, QWidget

from core import bus, consumo, notify, theme
from core.paths import data_file
from core.ui import (MESES, Ajuste, H, Icono, Linea, Pagina, Rejilla, Seg, Segmentos, V, btn, cabeza, card, dim, guardar_como, h2, lab, pedir, pri, scroll, sw, tarea)

ARCHIVO = data_file("co2.json")
# kWh por GB: Sustainable Web Design v4, operación + fabricación (los mismos valores que usa CO2.js)
PARTES = [("Centros de datos", .055 + .012, "ac"), ("Redes", .059 + .013, "alt"), ("Tus dispositivos", .080 + .081, "warm")]
# g CO2e por kWh: Ember, Global Electricity Review 2026 (datos de 2025)
REDES = {"Promedio mundial": 458, "México": 474}
HABITOS = [("Video", "video", 78), ("Navegación y correo", "web", 14), ("Videollamadas", "llamadas", 12), ("Descargas", "descargas", 10), ("Música", "musica", 6)]
CIFRAS = [("485 TWh", "usaron los centros de datos en 2025"), ("155 TWh", "de ellos fueron para inteligencia artificial"), ("945 TWh", "se proyectan para 2030"),
          ("458 g", "de CO₂e por kWh, promedio mundial 2025"), ("474 g", "de CO₂e por kWh en México")]
FUENTES = [("Modelo Sustainable Web Design v4", "https://sustainablewebdesign.org/estimating-digital-emissions/"), ("Ember, Global Electricity Review 2026", "https://ember-energy.org/app/uploads/2026/04/Global-Electricity-Review-2026.pdf"),
           ("Centros de datos e IA, Our World in Data", "https://ourworldindata.org/how-much-energy-do-data-centers-and-artificial-intelligence-use")]


class Barras(QWidget):
    def __init__(self):
        super().__init__()
        self.d, self.meta = [], 15
        self.setFixedHeight(150)

    def paintEvent(self, e):
        if not self.d:
            return
        p, t = QPainter(self), theme.current()
        m, an = max([x[1] for x in self.d] + [self.meta]) * 1.05 or 1, self.width() / len(self.d)
        f = p.font()
        f.setPixelSize(11)
        p.setFont(f)
        for i, (n, v) in enumerate(self.d):
            h = 105 * v / m
            p.fillRect(QRectF(i * an + 7, 130 - h, an - 14, max(h, 1)), QColor(t["ac"] if i == len(self.d) - 1 else t["up2"]))
            p.setPen(QColor(t["ink"]))
            p.drawText(QRectF(i * an, 113 - h, an, 15), Qt.AlignCenter, f"{v:.1f}" if v else "")
            p.setPen(QColor(t["dim"]))
            p.drawText(QRectF(i * an, 133, an, 15), Qt.AlignCenter, n)
        p.setPen(QPen(QColor(t["warm"]), 1, Qt.DashLine))
        y = int(130 - 105 * self.meta / m)
        p.drawLine(0, y, self.width(), y)


class Franja(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(20)

    def paintEvent(self, e):
        p, t, x, s = QPainter(self), theme.current(), 0, sum(b for _, b, _ in PARTES)
        for _, b, c in PARTES:
            w = self.width() * b / s
            p.fillRect(QRectF(x, 0, w - 2, 20), QColor(t[c]))
            x += w


class CO2CalculatorWidget(Pagina):
    def __init__(self):
        super().__init__()
        self.d = {"red": "Promedio mundial", "meta": 15.0, "habitos": {}, "intensidad": None, "avisar": True, "avisado": "", **bus.leer_json(ARCHIVO, {})}
        self.red = QComboBox()
        self.red.addItems(list(REDES) + ["Otro valor…"])
        self.red.setCurrentText(self.d["red"] if self.d["red"] in REDES else "Otro valor…")
        self.red.activated.connect(self._red)
        self.per = Seg(["Mes", "Año"], lambda _: self.pinta())
        self.tot, self.sub, self.u, self.tit = lab("", "ac", z=52, w=800), dim(), lab("kg CO₂e", "grande"), h2("Tu internet al mes")
        self.seg, self.m_a, self.m_b = Segmentos(13, paso=10), dim(), dim()
        gr = card(H(self.tit, None, self.per), H(self.tot, V(None, self.u, self.sub, 12, g=2), None, g=14), H(self.m_a, None, self.m_b), self.seg, g=6)
        self.eq = []
        r = Rejilla(180, 12, 3)
        cs = []
        for i, n in (("co2", "árboles"), ("carro", "auto"), ("casa", "hogar")):
            a, b = lab("", z=6, w=800), dim("", wrap=True)
            self.eq.append((a, b))
            cs.append(card(Icono(i, 20), a, b, g=5))
        self.aj, hs = {}, V(g=5)
        for n, k, v in HABITOS:
            a = Ajuste(n, 0, 400, self.d["habitos"].get(k, v), lambda x, k=k: self._habito(k, x), "{:.0f} GB", ancho=150)
            self.aj[k] = a
            hs.addWidget(a)
        self.leg = []
        lg = V(g=6)
        for n, b, c in PARTES:
            v = lab("", "b")
            self.leg.append(v)
            lg.addLayout(H(Icono("cuad", 13, c), lab(n), None, v))
        self.consejo = dim("", wrap=True)
        dos = Rejilla(300, 12, 2)
        self.q = QLineEdit("https://supersnufkin.github.io")
        self.q.returnPressed.connect(self.medir_web)
        self.web = dim("Suma el peso de la página y de lo que carga: imágenes, estilos y programas.", wrap=True)
        izq = V(gr, r, dos, card(h2("Mide una página web"), H((self.q, 1), pri("Medir", "lupa", self.medir_web)), self.web), None, g=12)
        self.hist = Barras()
        cif = V(g=7)
        for i, (a, b) in enumerate(CIFRAS):
            x = lab(a, "ac", z=3, w=800)
            x.setFixedWidth(92)
            cif.addLayout(H(x, (lab(b, wrap=True), 1)))
            if i < len(CIFRAS) - 1:
                cif.addWidget(Linea())
        fm, _ = sw("Contar los datos de este equipo", consumo.leer().get("activo", True), consumo.activar, "Solo cuántos bytes pasan, nunca qué ves.")
        fa, _ = sw("Avisarme al pasar la meta", self.d["avisar"], lambda v: self._op("avisar", v))
        meta = Ajuste("Meta al mes", 1, 80, self.d["meta"], lambda v: (self._op("meta", v), self.pinta()), "{:.0f} kg")
        der = V(card(H(h2("Medido en este equipo"), None, dim("kg CO₂e")), self.hist), card(h2("Numeralia 2026"), cif), card(meta, fm, fa, btn("Factores y fuentes", "acerca", self.factores)), None, g=12)
        s = scroll(der)
        s.setFixedWidth(330)
        self.setLayout(V(cabeza("pachi-co2", self.red, btn("Exportar informe", "baja", self.exportar), pri("Usar lo medido aquí", "pomodoro", self.medir_equipo)), (H((scroll(izq), 1), s, g=14), 1), g=8, m=(20, 8, 20, 14)))
        r.poner(cs)
        dos.poner([card(h2("En qué se va, por mes"), hs), card(h2("Dónde se emite"), Franja(), lg, self.consejo, None, g=10)])
        consumo.muestra()
        self.pinta()

    def _op(self, k, v):
        self.d[k] = v
        bus.guardar_json(ARCHIVO, self.d)

    def intensidad(self):
        return REDES.get(self.d["red"]) or self.d["intensidad"] or 458

    def g_gb(self):
        return sum(b for _, b, _ in PARTES) * self.intensidad()

    def _red(self, i):
        n = self.red.itemText(i)
        if n not in REDES:
            from PySide6.QtWidgets import QInputDialog
            v, ok = QInputDialog.getDouble(self, "Intensidad de tu red", "Gramos de CO₂e por kWh:", self.intensidad(), 0, 1500, 0)
            if not ok:
                return self.red.setCurrentText(self.d["red"] if self.d["red"] in REDES else n)
            self._op("intensidad", v)
        self._op("red", n)
        self.pinta()

    def _habito(self, k, v):
        self.d["habitos"][k] = v
        self._op("habitos", self.d["habitos"])
        self.pinta()

    def pinta(self):
        gb = sum(a.valor() for a in self.aj.values())
        anio = self.per.i == 1
        n = 12 if anio else 1
        kg = gb * n * self.g_gb() / 1000
        self.tit.setText("Tu internet al año" if anio else "Tu internet al mes")
        self.tot.setText(f"{kg:.1f}" if kg < 100 else f"{kg:.0f}")
        self.sub.setText(f"{gb * n:.0f} GB · {self.g_gb():.0f} g por GB")
        meta = self.d["meta"] * n
        self.m_a.setText(f"Meta: {meta:.0f} kg")
        self.m_b.setText(f"{kg - meta:.1f} kg por encima" if kg > meta else f"te quedan {meta - kg:.1f} kg")
        self.seg.poner(kg / max(kg, meta) if kg <= meta else meta / kg)
        ka = kg / n * 12
        self.eq[0][0].setText(f"{max(1, round(ka / 22))} árboles" if ka > 33 else "1 árbol")
        self.eq[0][1].setText("absorben eso en un año, a 22 kg cada uno")
        self.eq[1][0].setText(f"{ka / 46:.1f} %")
        self.eq[1][1].setText("de lo que emite un auto en un año, 4 600 kg")
        self.eq[2][0].setText(f"{ka / 75:.1f} %")
        self.eq[2][1].setText("de lo que emite un hogar en un año, 7 500 kg")
        s = sum(b for _, b, _ in PARTES)
        for v, (_, b, _) in zip(self.leg, PARTES):
            v.setText(f"{kg * b / s:.1f} kg")
        vid = self.aj["video"].valor()
        self.consejo.setText(f"Ver en 720p en vez de 1080p baja el video a cerca de la mitad: unos {vid * .5 * self.g_gb() / 1000:.1f} kg menos al mes." if vid > 5 else "Alargar la vida de tus aparatos es lo que más baja tu parte.")
        ms, hoy = [], dt.date.today()
        dias = consumo.leer()["dias"]
        for i in range(5, -1, -1):
            m = hoy.month - 1 - i
            a, m = hoy.year + m // 12, m % 12 + 1
            ms.append((MESES[m - 1][:3], sum(b for d, b in dias.items() if d.startswith(f"{a}-{m:02}")) / 1e9 * self.g_gb() / 1000))
        self.hist.d, self.hist.meta = ms, self.d["meta"]
        self.hist.update()
        if self.d["avisar"] and ms[-1][1] > self.d["meta"] and self.d["avisado"] != hoy.isoformat()[:7]:
            self._op("avisado", hoy.isoformat()[:7])
            notify.notify("Pachi CO2", f"Este mes ya pasaste tu meta de {self.d['meta']:.0f} kg.")
        self.decir(f"Sustainable Web Design v4 · Ember 2026 · {self.intensidad():.0f} g/kWh")

    def medir_equipo(self):
        d = consumo.muestra()["dias"]
        if not d:
            return self.decir("Todavía no hay datos medidos. Deja PachiMicroOS abierto un rato y vuelve.")
        hoy = dt.date.today()
        ult = {k: v for k, v in d.items() if (hoy - dt.date.fromisoformat(k)).days < 30}
        gb = sum(ult.values()) / 1e9 / max(1, len(ult)) * 30.4
        act = sum(a.valor() for a in self.aj.values()) or 1
        for k, a in self.aj.items():
            a.poner(a.valor() * gb / act)
            self.d["habitos"][k] = a.valor()
        self._op("habitos", self.d["habitos"])
        self.pinta()
        self.decir(f"Según {len(ult)} día{'s' if len(ult) != 1 else ''} medido{'s' if len(ult) != 1 else ''}: {gb:.1f} GB al mes, repartidos como tus hábitos")

    def medir_web(self):
        u = self.q.text().strip()
        if not u:
            return
        if "://" not in u:
            u = "https://" + u
        self.web.setText("Midiendo…")

        def f():
            import requests
            from bs4 import BeautifulSoup
            r = pedir(u, headers={"User-Agent": "Mozilla/5.0 PachiMicroOS/4.0"})
            tot, s, vistos = len(r.content), BeautifulSoup(r.text, "lxml"), set()
            for t, a in (("img", "src"), ("script", "src"), ("link", "href"), ("source", "src"), ("video", "src")):
                for x in s.find_all(t):
                    v = x.get(a)
                    if v and not v.startswith("data:") and (t != "link" or set(x.get("rel") or []) & {"stylesheet", "preload", "icon"}) and not (t == "img" and x.get("loading") == "lazy"):
                        vistos.add(urljoin(r.url, v))
            for v in list(vistos)[:60]:
                try:
                    q = requests.get(v, stream=True, timeout=8, headers={"User-Agent": "Mozilla/5.0 PachiMicroOS/4.0"})
                    n = int(q.headers.get("Content-Length") or 0)
                    tot += n or len(q.content)
                    q.close()
                except requests.RequestException:
                    pass
            return tot, len(vistos) + 1

        def ok(x):
            g = x[0] / 1e9 * self.g_gb()
            self.web.setText(f"{x[0] / 1e6:.2f} MB en {x[1]} archivos · {g:.2f} g por visita · {g:.1f} kg por cada mil visitas" if g >= 1 else f"{x[0] / 1e6:.2f} MB en {x[1]} archivos · {g:.3f} g por visita · {g * 1000:.0f} g por cada mil visitas")
        tarea(f, ok, lambda e: self.web.setText("No pude abrir esa página. Revisa la dirección."), self)

    def factores(self):
        d = QDialog(self)
        d.setWindowTitle("Factores y fuentes")
        fs = [lab("De dónde salen los números", "title"), dim("Energía por cada GB, sumando el uso y la fabricación de los equipos.", wrap=True)]
        for n, b, _ in PARTES:
            fs.append(H(lab(n), None, lab(f"{b:.3f} kWh", "b")))
        fs += [Linea(), H(lab("Tu red eléctrica"), None, lab(f"{self.intensidad():.0f} g por kWh", "b")), H(lab("Resultado"), None, lab(f"{self.g_gb():.0f} g por GB", "ac")), Linea()]
        fs += [btn(n, "enlace", lambda u=u: (d.accept(), bus.abrir("navegador", "ir", u))) for n, u in FUENTES]
        fs += [dim("Son promedios: sirven para comparar y para decidir, no para medir al gramo. La versión 3 usaba 59 g por GB, con un modelo más viejo.", wrap=True), H(None, pri("Listo", "ok", d.accept))]
        d.setLayout(V(*fs, g=10, m=(22, 20, 22, 20)))
        d.setMinimumWidth(460)
        d.exec()

    def exportar(self):
        r = guardar_como(self, "Exportar informe", f"huella-{time.strftime('%Y-%m')}.csv", "Tabla CSV (*.csv)")
        if r:
            self.escribir(r if r.endswith(".csv") else r + ".csv")

    def escribir(self, r):
        import csv
        with open(r, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Concepto", "GB al mes", "kg CO2e al mes"])
            for n, k, _ in HABITOS:
                v = self.aj[k].valor()
                w.writerow([n, round(v, 1), round(v * self.g_gb() / 1000, 2)])
            w.writerow([])
            w.writerow(["Día medido", "GB", "kg CO2e"])
            for d, b in sorted(consumo.leer()["dias"].items()):
                w.writerow([d, round(b / 1e9, 3), round(b / 1e9 * self.g_gb() / 1000, 3)])
            w.writerow([])
            w.writerow(["Factor", f"{self.g_gb():.1f} g por GB", f"{self.intensidad():.0f} g por kWh"])
        self.decir(f"Informe guardado en {r}")
