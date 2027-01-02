"""Radio: tus estaciones, las de Radio Browser, historial de canciones guardado y grabación."""
import math
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QPainter
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import QComboBox, QLineEdit, QSizePolicy, QWidget

from core import bus, settings, theme
from core.buscador import plano
from core.emisora import Emisora, resolver
from core.paths import data_file
from core.ui import (Barra, Buscar, Fila, H, Icono, Pagina, Portada, Rejilla, Seg, V, bajar_imagen, bajo, btn, cabeza, caja, card, confirma, cuando, dim, guardar_como, h2, ib, lab, menu,
                     mmss, pedir, pri, scroll, tarea, vaciar)

DE_CASA = [("Radio Paradise", "Rock clásico", "http://stream.radioparadise.com/rock-128"), ("Radio Swiss Jazz", "Jazz", "http://stream.srg-ssr.ch/m/rsj/mp3_128"), ("LISTEN.moe", "Anime y J-Pop", "https://listen.moe/stream"),
           ("W Radio México", "Noticias MX", "https://playerservices.streamtheworld.com/api/livestream-redirect/WRADIOAAC.aac"), ("Groove Salad", "SomaFM · Electrónica", "https://ice1.somafm.com/groovesalad-128-mp3")]
DATOS, HIST = data_file("radio.json"), data_file("radio_historial.json")
SERVIDORES = ["de1.api.radio-browser.info", "de2.api.radio-browser.info", "fi1.api.radio-browser.info", "nl1.api.radio-browser.info"]
BUSCA_EN = [("YouTube", "https://www.youtube.com/results?search_query={}"), ("Bandcamp", "https://bandcamp.com/search?q={}"), ("Discogs", "https://www.discogs.com/search/?q={}"), ("Wikipedia", "https://es.wikipedia.org/w/index.php?search={}"), ("DuckDuckGo", "https://duckduckgo.com/?q={}")]


def navegar_radios(q):
    """Busca en el directorio libre Radio Browser; si un servidor falla prueba otro."""
    err = OSError("sin servidores")
    for s in SERVIDORES:
        try:
            r = pedir(f"https://{s}/json/stations/search", dict(name=q, limit=40, hidebroken="true", order="clickcount", reverse="true"), 8).json()
            return [dict(n=x["name"].strip()[:80], s=" · ".join(y for y in (x["tags"].split(",")[0].capitalize(), x["country"], f"{x['bitrate']} kbps" if x["bitrate"] else "") if y)[:90], u=x["url_resolved"] or x["url"], img=x["favicon"]) for x in r if x["url"]]
        except Exception as e:
            err = e
    raise err


class Ondas(QWidget):
    """Adorno que se mueve mientras la estación suena."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.on, self.t, self.r = False, 0, QTimer(self)
        self.r.timeout.connect(self._tic)

    def poner(self, on):
        self.on = on
        self.r.start(60) if on and self.isVisible() else self.r.stop()
        self.update()

    def showEvent(self, e):
        self.poner(self.on)

    def hideEvent(self, e):
        self.r.stop()

    def _tic(self):
        self.t += 1
        self.update()

    def paintEvent(self, e):
        p, c = QPainter(self), QColor(theme.current()["ac" if self.on else "up2"])
        for i in range(self.width() // 5):
            v = abs(math.sin(i * .37 + self.t * .11) * math.sin(i * .13 - self.t * .07)) if self.on else .05
            h = max(2, v * 34)
            p.fillRect(i * 5, int(18 - h / 2), 3, int(h), c)


class RadioWidget(Pagina):
    def __init__(self):
        super().__init__()
        self.d = {"mias": [], "fav": [], "vol": 70, "quita": [], **bus.leer_json(DATOS, {})}
        lim = time.time() - 30 * 86400
        self.h = [x for x in bus.leer_json(HIST, []) if x["t"] > lim or x.get("g")]
        self.cur, self.tema, self.res, self.quiere, self.desde = None, "", None, False, 0
        self.em = Emisora()
        self.em.titulo.connect(self._titulo)
        self.em.info.connect(self._info)
        self.em.fallo.connect(self._fallo)
        self.sal = QAudioOutput(self)
        self.p = QMediaPlayer(self)
        self.p.setAudioOutput(self.sal)
        self.p.playbackStateChanged.connect(lambda _: self._pinta())
        self.p.mediaStatusChanged.connect(self._medio)
        self.p.errorOccurred.connect(lambda e, t="": self._fallo(t) if e != QMediaPlayer.NoError and self.quiere else None)
        self._arma()
        self._volumen(self.d["vol"])
        self._estaciones()
        self._historial()
        self._carga(next((e for e in self.todas() if e["u"] == self.d.get("ult")), self.todas()[0]))
        self.r = QTimer(self)
        self.r.timeout.connect(self._tic)
        self.r.start(1000)

    def _guarda(self):
        bus.guardar_json(DATOS, self.d)

    def todas(self):
        return [dict(n=n, s=s, u=u, img="") for n, s, u in DE_CASA if u not in self.d["quita"]] + self.d["mias"] or [dict(n=n, s=s, u=u, img="") for n, s, u in DE_CASA]

    def _arma(self):
        self.q = Buscar("Buscar en Radio Browser", lambda t: None if t else self._suelta_res(), self.buscar)
        self.q.setFixedWidth(240)
        self.por = Portada(lado=150, radio=10)
        self.ic_v, self.viv = Icono("radio", 14, "dim"), dim("")
        self.nom, self.can = lab("", z=12, w=800, corta=True), lab("", "ac", z=2, corta=True)
        self.can.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.ond = Ondas()
        self.b_p = ib("play", "Escuchar o parar (espacio)", self.toggle_radio, "pri", 44, 19)
        self.b_f = ib("cora", "Añadir a favoritas", lambda: self._fav(self.cur), "sec", 44)
        self.b_b = btn("Buscar canción", "buscar", lambda: self._busca_tema(self.tema, self.b_b))
        self.b_g = btn("Grabar", "grabadora", self.grabar)
        for b in (self.b_b, self.b_g):
            b.setMinimumHeight(44)
        self.s_v = Barra(0, 100, self.d["vol"], self._volumen)
        self.s_v.setMaximumWidth(130)
        self.s_v.setMinimumWidth(60)
        self.s_v.setAccessibleName("Volumen")
        self.b_s = ib("vol", "Silenciar", self._mudo, d=32)
        ahora = caja(H(self.por, (V(H(self.ic_v, self.viv, None), self.nom, self.can, self.ond, None, H(self.b_p, self.b_f, self.b_b, self.b_g, None, self.b_s, (self.s_v, 1)), g=5), 1), g=22, m=(18, 18, 18, 18)), role="card")
        self.t_e = h2("Estaciones")
        self.seg = Seg(["Todas", "Favoritas", "Mías"], lambda _: self._estaciones())
        self.b_x = btn("Volver a mis estaciones", "izq", lambda: (self.q.clear(), self._suelta_res()))
        self.b_x.hide()
        self.rej = Rejilla(215, 10)
        self.i_n, self.i_u = QLineEdit(), QLineEdit()
        self.i_n.setPlaceholderText("Nombre de la estación")
        self.i_u.setPlaceholderText("https://…/stream.mp3, .pls o .m3u8")
        for i in (self.i_n, self.i_u):
            i.returnPressed.connect(self.anadir)
        ana = card(lab("Añadir estación", "b"), dim("Pega la dirección de la transmisión o búscala arriba en Radio Browser, el directorio libre.", wrap=True), self.i_n, self.i_u,
                   H(btn("Probar", "play", lambda: self.i_u.text().strip() and self.oir(dict(n=self.i_n.text().strip() or "Prueba", s="Sin guardar", u=self._url(), img=""))), pri("Guardar estación", "mas", self.anadir), None), g=10)
        izq = V(ahora, H(self.t_e, None, self.b_x, self.seg), self.rej, ana, None, g=12)
        self.hq = Buscar("Canción, artista o estación", lambda _: self._historial())
        self.hl = V(g=0)
        self.cuanto = QComboBox()
        self.cuanto.addItems(["Todo, 30 días", "Hoy", "Me gustan"])
        self.cuanto.activated.connect(lambda _: self._historial())
        der = caja(V(H(h2("Historial"), None, ib("baja", "Guardar como CSV", self.exportar, d=30), ib("basura", "Vaciar historial", self._vacia, d=30)), self.hq, self.cuanto, (scroll(V(self.hl, None)), 1), g=8, m=(16, 12, 12, 12)), role="card", ancho=330)
        self.setLayout(V(cabeza("radio", self.q), (H((scroll(izq), 1), der, g=14), 1), g=8, m=(20, 8, 20, 14)))

    # ------------------------------------------------------------ estaciones
    def _suelta_res(self):
        if self.res is not None:
            self.res = None
            self._estaciones()

    def buscar(self, q):
        if not q:
            return
        self.decir(f"Buscando «{q}» en Radio Browser…")

        def ok(r):
            self.res = r
            self._estaciones()
            self.decir(f"{len(r)} estaciones para «{q}»")
        tarea(lambda: navegar_radios(q), ok, lambda e: self.decir("No hay conexión con Radio Browser"), self)

    def _estaciones(self):
        b = self.res is not None
        self.b_x.setVisible(b)
        self.seg.setVisible(not b)
        self.t_e.setText("Resultados" if b else "Estaciones")
        l = self.res if b else [e for e in self.todas() if self.seg.i == 0 or (e["u"] in self.d["fav"] if self.seg.i == 1 else e in self.d["mias"])]
        ws = []
        for e in l:
            sel = bool(self.cur) and e["u"] == self.cur["u"]
            p = Portada(e["n"], lado=46, radio=7)
            if e.get("img", "").startswith("http"):
                bajar_imagen(e["img"], lambda pm, p=p: p.poner(pm=pm), p, 200)
            der = ib("mas", "Guardar en mis estaciones", lambda e=e: self.guardar(e), d=30) if b and e["u"] not in [x["u"] for x in self.todas()] else Icono("vol" if sel and self.suena() else "play", 16)
            f = Fila(p, (V(lab(e["n"], "ac" if sel else "b", corta=True, w=700), dim(e["s"], corta=True), g=1), 1), der, m=(10, 8, 10, 8), sel=True)
            f.setCursor(Qt.PointingHandCursor)
            f.setToolTip(e["n"])
            f.clic.connect(lambda e=e: self.toggle_radio() if self.cur and e["u"] == self.cur["u"] else self.oir(e))
            f.menu.connect(lambda q, e=e: self._menu(e).exec(q))
            ws.append(f)
        if not ws:
            ws = [dim("Radio Browser no tiene estaciones con ese nombre." if b else "Toca el corazón de una estación para verla aquí." if self.seg.i == 1 else "Las que añadas aparecen aquí.", wrap=True)]
        self.rej.poner(ws)

    def _menu(self, e):
        mia = any(x["u"] == e["u"] for x in self.d["mias"])
        o = [("Escuchar", "play", lambda: self.oir(e)), ("Quitar de favoritas" if e["u"] in self.d["fav"] else "Añadir a favoritas", "cora", lambda: self._fav(e)), ("Copiar dirección", "copiar", lambda: self._copia(e["u"]))]
        if self.res is None:
            o += [None, ("Borrar estación" if mia else "Ocultar estación", "basura", lambda: self._borra(e))]
        if self.d["quita"]:
            o.append(("Recuperar las ocultas", "recargar", lambda: (self.d["quita"].clear(), self._guarda(), self._estaciones())))
        return menu(self, *o)

    def _copia(self, t):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(t)
        self.decir("Copiado")

    def _borra(self, e):
        if any(x["u"] == e["u"] for x in self.d["mias"]):
            self.d["mias"] = [x for x in self.d["mias"] if x["u"] != e["u"]]
        else:
            self.d["quita"].append(e["u"])
        self._guarda()
        self._estaciones()

    def _url(self):
        u = self.i_u.text().strip()
        return u if "://" in u else "http://" + u

    def anadir(self):
        if not self.i_u.text().strip():
            return self.decir("Falta la dirección de la transmisión")
        self.guardar(dict(n=self.i_n.text().strip() or self._url().split("/")[2], s="Añadida por ti", u=self._url(), img=""))
        self.i_n.clear()
        self.i_u.clear()

    def guardar(self, e):
        if e["u"] not in [x["u"] for x in self.todas()]:
            self.d["mias"].append(dict(e))
            self._guarda()
        self.decir(f"{e['n']} está en tus estaciones")
        self._estaciones()

    def _fav(self, e):
        if not e:
            return
        f = self.d["fav"]
        f.remove(e["u"]) if e["u"] in f else f.append(e["u"])
        if e["u"] in f:
            self.guardar(e)
        self._guarda()
        self._estaciones()
        self._pinta()

    # ------------------------------------------------------------ sonido
    def suena(self):
        return self.quiere and self.p.playbackState() == QMediaPlayer.PlayingState

    def _carga(self, e):
        self.cur, self.tema = e, ""
        self.por.poner(e["n"], None)
        if e.get("img", "").startswith("http"):
            bajar_imagen(e["img"], lambda pm: self.cur is e and self.por.poner(pm=pm), self.por, 300)
        self.nom.setText(e["n"])
        self.can.setText(e["s"])
        self._pinta()

    def oir(self, e):
        """Cambia de estación y la pone a sonar."""
        self.parar()
        self._carga(e)
        self.quiere, self.desde = True, time.time()
        self.d["ult"] = e["u"]
        self._guarda()
        self.viv.setText("Conectando…")
        self.decir(f"Conectando con {e['n']}…")

        def listo(x):
            if self.cur is not e or not self.quiere:
                return
            u, hls = x
            self.p.setSource(QUrl(u if hls else self.em.preparar(u)))
            self.p.play()
            bus.reciente("radio", e["n"], "oir", e)
            self._anuncia()
            self._estaciones()
        tarea(lambda: resolver(e["u"]), listo, lambda x: self._fallo("la estación no contesta"), self)

    def _anuncia(self):
        bus.suena(dict(app="radio", titulo=self.tema or self.cur["n"], artista=self.cur["n"] if self.tema else "Radio", pixmap=self.por.pm, pausa=self.toggle_radio, parar=self.parar,
                       estado=lambda: (int((time.time() - self.desde) * 1000), 0, self.suena())))

    def parar(self):
        self.quiere = False
        if self.em.arch:
            self.grabar()
        self.em.parar()
        self.p.stop()
        self.p.setSource(QUrl())
        self._pinta()

    def toggle_radio(self):
        if self.quiere:
            self.parar()
            self.decir("Radio en pausa")
            self._estaciones()
        else:
            self.oir(self.cur)

    def _medio(self, s):
        if s == QMediaPlayer.EndOfMedia and self.quiere:
            QTimer.singleShot(1500, lambda: self.quiere and self.oir(self.cur))  # se cortó: se reconecta
        elif s in (QMediaPlayer.BufferedMedia, QMediaPlayer.LoadedMedia) and self.quiere:
            self.decir(f"Conectado a {self.cur['n']}")

    def _fallo(self, t):
        self.parar()
        self.viv.setText("Sin señal")
        self.decir(f"No se pudo oír {self.cur['n']}: {t}")
        self._estaciones()

    def _info(self, i):
        self.kb = i["kbps"]
        self._pinta()

    kb = ""

    def _pinta(self):
        s = self.suena()
        self.b_p.icono("pausa" if self.quiere else "play", "Parar" if self.quiere else "Escuchar")
        self.ic_v.poner(color="danger" if s else "dim")
        self.viv.setText(("En vivo" + (f" · {self.kb} kbps" if self.kb else "")) if s else "Conectando…" if self.quiere else "Lista para escuchar")
        self.ond.poner(s)
        f = bool(self.cur) and self.cur["u"] in self.d["fav"]
        self.b_f._col = "ac" if f else None
        self.b_f._pintar_icono()
        self.b_f.setToolTip("Quitar de favoritas" if f else "Añadir a favoritas")
        self.b_g.setEnabled(s or self.em.arch is not None)
        self.b_b.setEnabled(bool(self.tema))
        bus.bus.sonando.emit()

    def _volumen(self, v):
        self.sal.setVolume((v / 100) ** 1.8)
        if self.sal.isMuted():
            self._mudo()
        if v != self.d["vol"]:
            self.d["vol"] = v
            self._guarda()

    def _mudo(self):
        m = not self.sal.isMuted()
        self.sal.setMuted(m)
        self.b_s._col = "danger" if m else None
        self.b_s._pintar_icono()

    # ------------------------------------------------------------ grabar
    def grabar(self):
        if self.em.arch:
            r = self.em.dejar_de_grabar()
            self.b_g.setText("Grabar")
            self.b_g.tono("sec")
            self.decir(f"Guardado en {r}. También aparece en la Grabadora.")
            return
        from apps.grabadora import carpeta
        d = Path((settings.get("grabadora") or {}).get("dir") or carpeta())
        if not self.em.tipo:
            return self.decir("Esta estación no se puede grabar")
        n = "".join(c for c in self.cur["n"] if c not in '/\\:*?"<>|')
        self.em.grabar(str(d / f"{n} {time.strftime('%Y-%m-%d %H.%M.%S')}.{self.em.extension()}"))
        self.g0 = time.time()
        self.b_g.tono("rec")

    def _tic(self):
        if self.em.arch:
            self.b_g.setText(mmss((time.time() - self.g0) * 1000))

    # ------------------------------------------------------------ canciones
    def _titulo(self, t):
        if not self.cur or not self.quiere or t == self.tema:
            return
        self.tema = t
        self.can.setText(t)
        self._pinta()
        self._anuncia()
        if not (self.h and self.h[0]["c"] == t and self.h[0]["e"] == self.cur["n"]):
            self.h.insert(0, dict(t=time.time(), c=t, e=self.cur["n"]))
            self.h = self.h[:5000]
            bus.guardar_json(HIST, self.h)
            self._historial()

    def _historial(self):
        q, k = plano(self.hq.text()), self.cuanto.currentIndex()
        hoy = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        l = [x for x in self.h if q in plano(x["c"] + " " + x["e"]) and (k == 0 or (x["t"] >= hoy if k == 1 else x.get("g")))]
        vaciar(self.hl)
        for x in l[:150]:
            a = dim(cuando(x["t"]))
            a.setFixedWidth(46)
            g = ib("cora", "Me gusta", lambda x=x: self._gusta(x), d=28, z=15, color="ac" if x.get("g") else None)
            b = ib("enlace", "Buscar esta canción", None, d=28, z=15)
            b.clicked.connect(lambda _=False, x=x, b=b: self._busca_tema(x["c"], b))
            self.hl.addWidget(Fila(a, (V(lab(x["c"], corta=True), dim(x["e"], corta=True), g=1), 1), g, b, linea=True, g=6, m=(2, 7, 2, 7)))
        if not l:
            self.hl.addWidget(dim("Nada con ese nombre." if q else "Las canciones que suenen se guardan aquí 30 días. Las que marques con corazón se quedan.", wrap=True))
        elif len(l) > 150:
            self.hl.addWidget(dim(f"y {len(l) - 150} más: usa el buscador"))

    def _gusta(self, x):
        x["g"] = not x.get("g")
        bus.guardar_json(HIST, self.h)
        self._historial()

    def _busca_tema(self, t, b):
        if not t:
            return
        from urllib.parse import quote_plus
        bajo(b, menu(self, *[(f"En {n}", "buscar", lambda u=u: bus.abrir("navegador", "ir", u.format(quote_plus(t)))) for n, u in BUSCA_EN], None, ("Copiar título", "copiar", lambda: self._copia(t))))

    def _vacia(self):
        if self.h and confirma(self, "Vaciar historial", "¿Borrar las canciones guardadas? Las marcadas con corazón se quedan.", "Vaciar"):
            self.h = [x for x in self.h if x.get("g")]
            bus.guardar_json(HIST, self.h)
            self._historial()

    def exportar(self):
        r = guardar_como(self, "Guardar historial", "historial-de-radio.csv", "Tabla CSV (*.csv)")
        if r:
            import csv
            with open(r, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(["Fecha", "Canción", "Estación", "Me gusta"])
                w.writerows([time.strftime("%Y-%m-%d %H:%M", time.localtime(x["t"])), x["c"], x["e"], "sí" if x.get("g") else ""] for x in self.h)
            self.decir(f"Historial guardado en {r}")

    def keyPressEvent(self, e):
        self.toggle_radio() if e.key() == Qt.Key_Space else super().keyPressEvent(e)

    def closeEvent(self, e):
        self.parar()
        self.em.cerrar()
        super().closeEvent(e)
