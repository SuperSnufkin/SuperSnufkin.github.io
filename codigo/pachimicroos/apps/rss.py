"""RSS: tus fuentes, sin ruido. Lectura limpia, texto completo, podcasts y guardadas para leer sin conexión."""
import html
import os
import re
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QInputDialog, QLabel, QSplitter, QWidget

from core import articulo, bus, theme
from core.fuentes import Base
from core.paths import data_dir
from core.ui import MESES, Barra, Buscar, Fila, H, Icono, Pagina, Seg, V, abrir_archivos, bajar_imagen, bajo, btn, cabeza, caja, confirma, dim, guardar_como, h2, ib, lab, menu, mmss, pri, scroll, tarea, vaciar


def dia(t):
    d, h = datetime.fromtimestamp(t), datetime.now()
    n = (h.date() - d.date()).days
    return "hoy" if n <= 0 else "ayer" if n == 1 else f"hace {n} días" if n < 7 else f"{d.day} {MESES[d.month - 1][:3].lower()}" + (f" {d.year}" if d.year != h.year else "")


def icono_de(n):
    n = n.lower()
    for k, i in (("fsf", "escudo"), ("gnu", "terminal"), ("trisquel", "co2"), ("low-tech", "sol"), ("podcast", "vol"), ("foto", "darkroom"), ("music", "musica"), ("músic", "musica"), ("video", "video"), ("youtube", "video"), ("snufkin", "estrella"), ("blog", "lapiz")):
        if k in n:
            return i
    return "rss"


class Mini(QLabel):
    def __init__(self, url, z=52):
        super().__init__()
        self.setFixedSize(z, z)
        bajar_imagen(url, self._pon, self, 320)

    def _pon(self, p):
        r, z = self.devicePixelRatioF(), self.width()
        q = p.scaled(int(z * r), int(z * r), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        o = QPixmap(int(z * r), int(z * r))
        o.fill(Qt.transparent)
        g = QPainter(o)
        g.setRenderHint(QPainter.Antialiasing)
        c = QPainterPath()
        c.addRoundedRect(0, 0, o.width(), o.height(), 7 * r, 7 * r)
        g.setClipPath(c)
        g.drawPixmap((o.width() - q.width()) // 2, (o.height() - q.height()) // 2, q)
        g.end()
        o.setDevicePixelRatio(r)
        self.setPixmap(o)


class Hoja(QWebEnginePage):
    """Solo muestra; los enlaces se abren en el Navegador."""
    enlace = Signal(str)

    def acceptNavigationRequest(self, u, tipo, principal):
        if tipo == QWebEnginePage.NavigationTypeLinkClicked:
            self.enlace.emit(u.toString())
            return False
        return True


class RSSWidget(Pagina):
    va = Signal(float)

    def __init__(self):
        super().__init__()
        self.b = Base()
        self.que, self.sin, self.e, self.filas, self.l, self.voz, self.trad, self.comp = "todo", True, None, {}, [], None, {}, False
        self.conf = bus.leer_json(self._arch(), {"letra": 18})
        self._arma()
        self.va.connect(lambda f: self.decir(f"Actualizando… {f * 100:.0f} %"))
        self.pinta()
        self.t = QTimer(self, interval=30 * 60000)
        self.t.timeout.connect(self.actualiza)
        self.t.start()
        f = self.b.fuentes()
        if not f or min(x["visto"] for x in f) < time.time() - 15 * 60:
            QTimer.singleShot(200, self.actualiza)
        theme.manager.changed.connect(self._muestra)

    def _arch(self):
        return os.path.join(str(data_dir()), "rss.json")

    # ------------------------------------------------------------ interfaz
    def _arma(self):
        self.bus_t = QTimer(self, singleShot=True, interval=220)
        self.bus_t.timeout.connect(self._lista)
        self.cb = Buscar("Buscar entradas", lambda *_: self.bus_t.start())
        self.l_f = V(g=2)
        izq = QWidget()
        izq.setLayout(V(self.cb, (scroll(V(self.l_f, None)), 1), g=8))
        izq.setMinimumWidth(170)
        self.seg = Seg(["Sin leer", "Todas"], lambda i: (setattr(self, "sin", not i), self._lista()))
        self.l_e = V(g=2)
        self.sc = scroll(V(self.l_e, None, m=(0, 0, 6, 0)))
        self.sc.verticalScrollBar().valueChanged.connect(self._rueda)
        self.hasta = 0
        cen = QWidget()
        cen.setLayout(V(H(self.seg, None, btn("Marcar leídas", "ok", self.marca_todo, "ghost")), (self.sc, 1), g=8))
        cen.setMinimumWidth(270)
        # lectura
        self.pf = QWebEngineProfile(self)
        self.hoja = Hoja(self.pf, self)
        s = self.hoja.settings()
        s.setAttribute(QWebEngineSettings.JavascriptEnabled, False)
        s.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
        s.setAttribute(QWebEngineSettings.PlaybackRequiresUserGesture, True)
        self.hoja.setBackgroundColor(theme.color("pan"))
        self.hoja.enlace.connect(lambda u: bus.abrir("navegador", "abrir_url", u))
        self.ver = QWebEngineView()
        self.ver.setPage(self.hoja)
        self.ver.setContextMenuPolicy(Qt.NoContextMenu)
        self.meta = dim("", corta=True)
        self.b_s, self.b_v, self.b_t = ib("estrella", "Guardar para leer sin conexión (S)", self.guarda), ib("vol", "Escuchar (V)", self.oye), ib("traductor", "Traducir", self.traduce)
        self.b_c = ib("lector", "Traer el artículo completo (C)", self.completo)
        self.b_m = ib("puntos", "Más", None)
        self.b_m.clicked.connect(lambda: self._mas().exec(self.b_m.mapToGlobal(self.b_m.rect().bottomLeft())))
        self.acc = caja(H((self.meta, 1), self.b_s, self.b_v, self.b_t, self.b_c, ib("mastodon", "Compartir en Mastodon", self.comparte), ib("navegador", "Abrir en el Navegador (O)", lambda: self.e and bus.abrir("navegador", "abrir_url", self.e["enlace"])), self.b_m, g=2, m=(28, 10, 14, 0)))
        # podcast
        self.sal = QAudioOutput(self)
        self.med = QMediaPlayer(self)
        self.med.setAudioOutput(self.sal)
        self.med.positionChanged.connect(self._pos)
        self.med.playbackStateChanged.connect(lambda s: self.p_b.icono("pausa" if s == QMediaPlayer.PlayingState else "play"))
        self.med.errorOccurred.connect(lambda e, t: self.decir(f"No se pudo reproducir: {t}"))
        self.p_b = ib("play", "Reproducir", self._play, "pri")
        self.p_h = Barra(0, 1000, 0, lambda v: self.med.setPosition(int(v / 1000 * max(1, self.med.duration()))))
        self.p_t, self.p_v = dim("0:00"), btn("1×", None, self._vel, "ghost")
        self.p_v.setMinimumWidth(64)
        self.pod = caja(H(ib("ant", "15 s atrás", lambda: self.med.setPosition(max(0, self.med.position() - 15000))), self.p_b, ib("sig", "30 s adelante", lambda: self.med.setPosition(self.med.position() + 30000)), (self.p_h, 1), self.p_t, self.p_v, ib("baja", "Descargar el audio", self._baja_pod), g=6, m=(20, 8, 14, 10)), "up")
        self.pod.hide()
        der = caja(V(self.acc, (self.ver, 1), self.pod, g=4, m=(0, 0, 0, 6)), role="card")
        der.setMinimumWidth(320)
        self.sp = QSplitter()
        self.sp.setChildrenCollapsible(False)
        self.sp.setHandleWidth(16)
        self.sp.setStyleSheet("QSplitter::handle { background: transparent; }")
        for w, k in ((izq, 0), (cen, 0), (der, 1)):
            self.sp.addWidget(w)
            self.sp.setStretchFactor(self.sp.count() - 1, k)
        self.sp.setSizes(self.conf.get("anchos") or [220, 330, 620])
        self.izq = izq
        self.b_a = btn("Actualizar", "rep", self.actualiza)
        self.setLayout(V(cabeza("rss", self.b_a, btn("Importar OPML", "baja", self.importa), pri("Añadir fuente", "mas", self.anade)), (self.sp, 1), g=12, m=(20, 8, 20, 14)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.izq.setVisible(self.width() > 820)

    def _mas(self):
        e = self.e
        return menu(self, ("Marcar como no leída", "rss", lambda: self._lee(False)), ("Copiar enlace", "copiar", lambda: QApplication.clipboard().setText(e["enlace"]) if e else None), ("Enviar al editor", "editor", lambda: bus.abrir("editor", "abrir_texto", f"{e['titulo']}\n{e['enlace']}\n\n" + articulo.solo_texto(self._html())) if e else None), ("Guardar como PDF…", "disco", self.pdf), None,
                    ("Letra más grande", "mas", lambda: self._letra(1)), ("Letra más pequeña", "menos", lambda: self._letra(-1)), None, ("Exportar mis fuentes (OPML)…", "sube", self.exporta))

    def _letra(self, d):
        self.conf["letra"] = min(30, max(13, self.conf["letra"] + d))
        self._muestra()

    def pinta(self):
        self._lado()
        self._lista()

    def _lado(self):
        vaciar(self.l_f)
        c, fs = self.b.cuentas(), self.b.fuentes()

        def fila(i, t, n, k, men=None, tip="", mal=False):
            on = self.que == k
            f = Fila(Icono(i, 16, "danger" if mal else "ac"), (lab(t, "ac" if on else None, corta=True), 1), dim(str(n) if n else ""), m=(10, 8, 10, 8), sel=on)
            f.clic.connect(lambda: self._ir(k))
            if men:
                f.menu.connect(men)
            f.setToolTip(tip or t)
            self.l_f.addWidget(f)
        fila("rss", "Todo", c["todo"], "todo")
        fila("estrella", "Guardadas", c["guardadas"], "guardadas")
        fila("vol", "Podcasts", c["podcasts"], "podcasts")
        self.l_f.addSpacing(8)
        self.l_f.addWidget(h2("Mis fuentes"))
        for f in fs:
            fila(icono_de(f["nombre"]), f["nombre"], f["n"], ("f", f["id"]), lambda p, f=f: self._menu_f(f).exec(p), f["falla"] and f"No respondió: {f['falla']}" or f["url"], bool(f["falla"]))
        if not fs:
            self.l_f.addWidget(dim("Añade la dirección de cualquier blog o noticiero.", wrap=True))
        cs = sorted({f["carpeta"] for f in fs if f["carpeta"]}, key=str.lower)
        if cs:
            self.l_f.addSpacing(8)
            self.l_f.addWidget(h2("Carpetas"))
            for c in cs:
                fila("archivos", c, sum(f["n"] for f in fs if f["carpeta"] == c), ("c", c))
        self.nf = len(fs)

    def _menu_f(self, f):
        cs = sorted({x["carpeta"] for x in self.b.fuentes() if x["carpeta"]})

        def cambia(c, v):
            self.b.x(f"UPDATE fuente SET {c}=? WHERE id=?", v, f["id"])
            self.pinta()

        def pide(c, t):
            v, ok = QInputDialog.getText(self, "Fuente", t, text=f[c] or "")
            if ok and (v.strip() or c == "carpeta"):
                cambia(c, v.strip())
        return menu(self, ("Cambiar nombre…", "lapiz", lambda: pide("nombre", "Nombre")), *[(f"A la carpeta «{c}»", "ok" if c == f["carpeta"] else "archivos", lambda c=c: cambia("carpeta", "" if c == f["carpeta"] else c)) for c in cs], ("Nueva carpeta…", "mas", lambda: pide("carpeta", "Carpeta")),
                    ("Traer siempre el artículo completo", "lector", lambda: cambia("completo", 0 if f["completo"] else 1), bool(f["completo"])), ("Copiar dirección", "copiar", lambda: QApplication.clipboard().setText(f["url"])), None, ("Quitar fuente", "basura", lambda: self._quita(f)))

    def del_telefono(self, *_):
        self.pinta()

    def _quita(self, f):
        if confirma(self, "Quitar fuente", f"Se quita «{f['nombre']}» con sus entradas, también las guardadas.", "Quitar"):
            self.b.x("DELETE FROM fuente WHERE id=?", f["id"])
            self.que = "todo"
            self.pinta()

    def _ir(self, k):
        self.que = k
        QTimer.singleShot(0, self.pinta)

    def _lista(self):
        self.l = self.b.entradas(self.que, self.sin, self.cb.text().strip(), guarda=self.e and self.e["id"])
        vaciar(self.l_e)
        self.filas, self.hasta = {}, 0
        self._mas_filas()
        if not self.l:
            self.l_e.addWidget(dim("Estás al día." if self.sin and not self.cb.text() else "Nada por aquí.", wrap=True))
        self.sc.verticalScrollBar().setValue(0)
        self.decir(f"{self.nf} fuentes · guardadas para leer sin conexión", "Siguiente J · Anterior K")

    def _rueda(self, v):
        if self.sc.verticalScrollBar().maximum() - v < 500 and self.hasta < len(self.l):
            self._mas_filas()

    def _mas_filas(self):
        for e in self.l[self.hasta:self.hasta + 40]:
            self._fila(e)
        self.hasta = min(len(self.l), self.hasta + 40)

    def _fila(self, e):
        p = lab("●", "ac" if not e["leida"] else "dim", z=-3)
        p.setFixedWidth(12)
        if e["leida"]:
            p.setText("")
        t = lab(e["titulo"], "dim" if e["leida"] else "b", wrap=True)
        t.setMaximumHeight(t.fontMetrics().lineSpacing() * 3 + 4)
        f = Fila(V(p, None, m=(0, 2, 0, 0)), (V(t, dim(f"{e['nombre'][:30]} · {dia(e['fecha'])}" + (f" · {mmss(e['dura'] * 1000)}" if e["dura"] else "") + (" · guardada" if e["guardada"] else ""), corta=True), g=3), 1), *([V(Mini(e["imagen"]), None)] if e["imagen"] else []), sel=bool(self.e and self.e["id"] == e["id"]), m=(10, 11, 10, 11))
        f.p, f.t = p, t
        f.clic.connect(lambda i=e["id"]: self.abre(i))
        f.menu.connect(lambda g, i=e["id"]: (self.abre(i), self._mas().exec(g)))
        self.filas[e["id"]] = f
        self.l_e.addWidget(f)

    # ------------------------------------------------------------ leer
    def abre(self, i):
        if self.e and self.e["id"] in self.filas:
            self.filas[self.e["id"]].marcar(False)
        self._calla()
        self.e, self.comp = self.b.entrada(i), False
        e = self.e
        if not e:
            return
        self.comp = bool(e["completo"])
        if i in self.filas:
            self.filas[i].marcar(True)
            self.sc.ensureWidgetVisible(self.filas[i], 0, 60)
        self._lee(True)
        self._muestra()
        self.pod.setVisible(bool(e["audio"]))
        if not e["completo"] and e["enlace"].startswith("http") and not e["audio"] and (e["siempre"] or len(e["texto"]) < 500):
            self.completo(solo=True)  # muchas fuentes solo mandan un resumen

    def _lee(self, v):
        e = self.e
        if not e or bool(e["leida"]) == v:
            return
        e["leida"] = int(v)
        self.b.x("UPDATE entrada SET leida=? WHERE id=?", int(v), e["id"])
        f = self.filas.get(e["id"])
        if f:
            f.p.setText("" if v else "●")
            f.t.setProperty("role", "dim" if v else "b")
            f.t.style().unpolish(f.t)
            f.t.style().polish(f.t)
        QTimer.singleShot(0, self._lado)

    def _html(self):
        e = self.e
        return (self.comp and e["completo"]) or e["html"] or ""

    def _muestra(self, *_):
        self.hoja.setBackgroundColor(theme.color("pan"))
        e = self.e
        ex = f"body{{background:{theme.current()['pan']};padding:14px 28px 60px}} main{{max-width:{40 * self.conf['letra']}px}}"
        for b in (self.b_s, self.b_v, self.b_t, self.b_c, self.b_m):
            b.setEnabled(bool(e))
        if not e:
            self.acc.hide()
            return self._carga(f"<!doctype html><meta charset=utf-8><body style='background:{theme.current()['pan']};color:{theme.current()['dim']};font:16px Literata,serif;display:grid;place-items:center;height:90vh;margin:0'><p>Elige una entrada para leerla aquí.</p>")
        self.acc.show()
        h = self._html()
        tit = e["titulo"]
        if e["id"] in self.trad:
            tit, h = self.trad[e["id"]]
        m = max(1, round(len(re.sub("<[^>]+>", "", h).split()) / 220))
        self.meta.setText(f"{e['nombre']} · {dia(e['fecha'])} · {m} min" + (" · traducido" if e["id"] in self.trad else ""))
        sub = html.escape(e["autor"] or "")
        if e["imagen"] and "<img" not in h[:3000] and not e["audio"]:
            h = f'<img src="{html.escape(e["imagen"])}" alt="">' + h
        self.b_s._col = "warm" if e["guardada"] else None
        self.b_s._pintar_icono()
        self.b_c._col = "ac" if self.comp else None
        self.b_c._pintar_icono()
        self._carga(articulo.pagina(tit, sub, self.b.con_fotos(e, h), 720, self.conf["letra"], extra=ex))

    def _carga(self, h):
        f = Path(str(data_dir())) / "cache" / "rss.html"  # por archivo: setHtml no admite artículos grandes
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(h, encoding="utf-8")
        self.hoja.load(QUrl.fromLocalFile(str(f)))

    def completo(self, solo=False):
        e = self.e
        if not e:
            return
        if e["completo"]:
            if not solo:
                self.comp = not self.comp
                self._muestra()
            return
        if not e["enlace"].startswith("http"):
            return
        self.decir("Trayendo el artículo completo…")

        def ok(t):
            e["completo"] = t
            if e is self.e:
                if solo and len(t) < len(e["html"]):
                    return self.decir("")
                self.comp = True
                self.trad.pop(e["id"], None)
                self._muestra()
                self.decir("Artículo completo")
        tarea(lambda: self.b.texto_completo(e), ok, lambda x: self.decir("" if solo else f"No se pudo: {x}"), self)

    def guarda(self):
        e = self.e
        if not e:
            return
        e["guardada"] = int(not e["guardada"])
        self.b.x("UPDATE entrada SET guardada=? WHERE id=?", e["guardada"], e["id"])
        self._muestra()
        self._lado()
        self.decir("Guardada con sus imágenes para leer sin conexión" if e["guardada"] else "Ya no está guardada")
        if e["guardada"]:
            tarea(lambda: self.b.guarda_fotos(dict(e)), None, None, self)
        else:
            import shutil
            shutil.rmtree(self.b.carpeta(e["id"]), ignore_errors=True)

    def _calla(self):
        if self.voz:
            self.voz.callar()
            self.voz = None
        self.b_v.icono("vol")

    def oye(self):
        if self.voz or not self.e:
            return self._calla()
        from core.voz import Voz, idioma
        e = self.e
        tit, h = self.trad.get(e["id"]) or (e["titulo"], self._html())
        t = f"{tit}.\n\n{articulo.solo_texto(h)}"
        self.voz = Voz(self)
        self.voz.termino.connect(self._calla)
        self.b_v.icono("stop")
        self.voz.decir(t[:60000], idioma(t))

    def traduce(self):
        e = self.e
        if not e:
            return
        if self.trad.pop(e["id"], None):
            return self._muestra()
        from core import traduce
        h = self._html()
        de = traduce.detectar(articulo.solo_texto(h) or e["titulo"])
        self.decir(f"Traduciendo del {traduce.nombre(de).lower()} en tu equipo…")

        def ok(r):
            self.trad[e["id"]] = r
            if e is self.e:
                self._muestra()
            self.decir("Traducido sin conexión. Pulsa otra vez para ver el original")
        tarea(lambda: (traduce.traducir(e["titulo"], de), traduce.en_html(h, de)), ok, lambda x: self.decir(str(x)), self)

    def comparte(self):
        if self.e:
            bus.abrir("mastodon", "redactar", f"{self.e['titulo']}\n\n{self.e['enlace']}")

    def pdf(self):
        if not self.e:
            return
        r = guardar_como(self, "Guardar PDF", re.sub(r'[\\/:*?"<>|]', "", self.e["titulo"])[:80] + ".pdf", "PDF (*.pdf)")
        if not r:
            return
        e, h = self.e, self._html()
        claro = "body{background:#fff!important;color:#111!important;padding:0} .sub,figcaption,blockquote{color:#555!important} a{color:#114!important} pre{background:#f3f3f3!important}"
        p = Hoja(self.pf, self)
        p.settings().setAttribute(QWebEngineSettings.JavascriptEnabled, False)
        p.settings().setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
        f = Path(str(data_dir())) / "cache" / "rss_pdf.html"
        f.write_text(articulo.pagina(e["titulo"], f"{html.escape(e['nombre'])} · {dia(e['fecha'])} · {html.escape(e['enlace'])}", self.b.con_fotos(e, h), 900, 15, extra=claro), encoding="utf-8")
        p.loadFinished.connect(lambda ok: p.printToPdf(r))
        p.pdfPrintingFinished.connect(lambda _, ok: (self.decir(f"Guardado en {r}" if ok else "No se pudo guardar el PDF"), p.deleteLater()))
        p.load(QUrl.fromLocalFile(str(f)))

    # ------------------------------------------------------------ podcast
    def _play(self):
        e = self.e
        if self.med.playbackState() == QMediaPlayer.PlayingState and (self.pid == e["id"] or self.sender() is not self.p_b):
            return self.med.pause()
        if getattr(self, "pid", None) != e["id"]:
            self.pid = e["id"]
            f = self._audio(e)
            self.med.setSource(QUrl.fromLocalFile(f) if os.path.exists(f) else QUrl(e["audio"]))
            if e["va"] > 5:
                QTimer.singleShot(600, lambda: self.med.setPosition(int(e["va"] * 1000)))
        self.med.play()
        bus.suena(dict(titulo=e["titulo"], artista=e["nombre"], app="rss", pausa=self._play, parar=self.med.pause, estado=lambda: (self.med.position(), self.med.duration(), self.med.playbackState() == QMediaPlayer.PlayingState)))

    pid = None

    def _audio(self, e):
        return os.path.join(self.b.carpeta(e["id"]), "audio" + (os.path.splitext(QUrl(e["audio"]).path())[1] or ".mp3"))

    def _pos(self, p):
        d = self.med.duration()
        if self.e and self.e["id"] == self.pid:
            self.p_h.blockSignals(True)
            self.p_h.setValue(int(p / max(1, d) * 1000))
            self.p_h.blockSignals(False)
            self.p_t.setText(f"{mmss(p)} / {mmss(d)}")
        if abs(p / 1000 - getattr(self, "_va", 0)) > 10 and p:
            self._va = p / 1000
            self.b.x("UPDATE entrada SET va=? WHERE id=?", 0 if d and p > d - 20000 else self._va, self.pid)

    def _vel(self):
        v = [1, 1.25, 1.5, 1.75, 2, .75]
        n = v[(v.index(self.med.playbackRate()) + 1) % 6 if self.med.playbackRate() in v else 0]
        self.med.setPlaybackRate(n)
        self.p_v.setText(f"{n:g}×")

    def _baja_pod(self):
        e = self.e
        f = self._audio(e)
        if os.path.exists(f):
            return self.decir("Ya está descargado: se oye sin conexión")
        self.decir("Descargando el audio…")

        def baja():
            from core.ui import pedir
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with pedir(e["audio"], stream=True, timeout=30) as r, open(f + ".part", "wb") as s:
                for t in r.iter_content(1 << 18):
                    s.write(t)
            os.replace(f + ".part", f)
        tarea(baja, lambda _: self.decir("Descargado: se oye sin conexión"), lambda x: self.decir(f"No se pudo descargar: {x}"), self)

    # ------------------------------------------------------------ fuentes
    def actualiza(self):
        if not self.b_a.isEnabled():
            return
        self.b_a.setEnabled(False)

        def fin(r):
            self.b_a.setEnabled(True)
            n, mal = r
            self._lado()
            if n or not self.l:
                v = self.sc.verticalScrollBar().value()
                self._lista()
                self.sc.verticalScrollBar().setValue(v)
            self.decir((f"{n} entradas nuevas" if n > 1 else "1 entrada nueva" if n else "Sin novedades") + (f" · no respondieron: {', '.join(mal)}" if mal else ""))
        tarea(lambda: self.b.trae_todo(self.va.emit), fin, lambda e: (self.b_a.setEnabled(True), self.decir(str(e))), self)

    def anade(self):
        u, ok = QInputDialog.getText(self, "Añadir fuente", "Dirección del blog, noticiero, podcast o RSS:" + " " * 30)
        if ok and u.strip():
            self.agregar_url(u)

    def agregar_url(self, u):
        """También lo llama el Navegador."""
        self.decir("Buscando la fuente…")

        def ok(f):
            self.que = ("f", f["id"])
            self.pinta()
            self.decir(f"Ahora sigues a {f['nombre']}")
        tarea(lambda: self.b.agregar(u), ok, lambda e: self.decir(f"No se pudo añadir: {e}"), self)

    def importa(self):
        r = abrir_archivos(self, "Importar OPML", Path.home(), "OPML (*.opml *.xml);;Todo (*)", False)
        if r:
            try:
                n = self.b.importa(r)
            except Exception as e:
                return self.decir(f"Ese archivo no se pudo leer: {e}")
            self.pinta()
            self.decir(f"{n} fuentes importadas")
            self.actualiza()

    def exporta(self):
        r = guardar_como(self, "Exportar mis fuentes", "mis-fuentes.opml", "OPML (*.opml)")
        if r:
            Path(r).write_text(self.b.opml(), encoding="utf-8")
            self.decir(f"Guardado en {r}")

    def marca_todo(self):
        ids = [e["id"] for e in self.b.entradas(self.que, True, self.cb.text().strip(), 100000) if not e["leida"]]
        for i in range(0, len(ids), 500):
            self.b.x(f"UPDATE entrada SET leida=1 WHERE id IN ({','.join(map(str, ids[i:i + 500]))})")
        self.pinta()
        self.decir(f"{len(ids)} marcadas como leídas", "")

    # ------------------------------------------------------------ teclado
    def _mueve(self, d):
        ids = [e["id"] for e in self.l]
        if not ids:
            return
        i = ids.index(self.e["id"]) + d if self.e and self.e["id"] in ids else 0
        if 0 <= i < len(ids):
            while i >= self.hasta:
                self._mas_filas()
            self.abre(ids[i])

    def keyPressEvent(self, e):
        f = {Qt.Key_J: lambda: self._mueve(1), Qt.Key_K: lambda: self._mueve(-1), Qt.Key_S: self.guarda, Qt.Key_V: self.oye, Qt.Key_C: self.completo, Qt.Key_T: self.traduce, Qt.Key_M: lambda: self.e and self._lee(not self.e["leida"]), Qt.Key_O: lambda: self.e and bus.abrir("navegador", "abrir_url", self.e["enlace"])}.get(e.key())
        if f and not e.modifiers():
            return f()
        super().keyPressEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFocus()

    def closeEvent(self, e):
        self._calla()
        self.med.stop()
        if bus.actual and bus.actual.get("app") == "rss":
            bus.suena(None)
        self.conf["anchos"] = self.sp.sizes()
        bus.guardar_json(self._arch(), self.conf)
        self.ver.setPage(None)
        self.hoja.deleteLater()
        e.accept()
