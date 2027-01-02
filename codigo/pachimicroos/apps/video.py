"""Video: series por temporadas, listas, subtítulos y «seguir viendo»."""
import hashlib
import os
import re
import time
from bisect import bisect_right
from pathlib import Path

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QFontMetrics, QLinearGradient, QPainter, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaMetaData, QMediaPlayer, QVideoSink
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QComboBox, QFrame, QInputDialog, QLabel, QSizePolicy, QWidget

from core import bus, subtitulos, theme
from core.buscador import plano
from core.paths import data_dir, data_file
from core.ui import (Barra, Boton, Fila, H, Icono, Pagina, Portada, Rejilla, Seg, V, abrir_archivos, bajo, btn, cabeza, caja, confirma, dim, elegir_carpeta, ib, lab, menu, mmss, pri, scroll,
                     sw, tarea, vaciar)

EXT = {".mp4", ".mkv", ".avi", ".webm", ".mov", ".m4v", ".ogv", ".mpg", ".mpeg", ".ts", ".m2ts", ".wmv", ".flv", ".3gp"}
DATOS = data_file("video.json")
QML = b"""import QtQuick
import QtMultimedia
Rectangle { color: "black"; VideoOutput { objectName: "v"; anchors.fill: parent } }"""


def carpeta_video():
    for n in ("Vídeos", "Videos"):
        if (Path.home() / n).is_dir():
            return str(Path.home() / n)
    return str(Path.home())


def leer_nombre(ruta):
    """(serie, temporada, episodio, título). Sin patrón de episodio, serie es None."""
    p = Path(ruta)
    n = re.sub(r"[._]+", " ", p.stem)
    m = re.search(r"\b[sS](\d{1,2})\s*[eExX](\d{1,3})\b|\b(\d{1,2})x(\d{2,3})\b|\b[tT](\d{1,2})\s*[eE](\d{1,3})\b", n)
    limpia = lambda s: re.sub(r"\s*[\[(]?\b(1080p|720p|2160p|480p|x26[45]|h ?26[45]|bluray|webrip|web-dl|web|hdtv|dvdrip|brrip)\b.*", "", s, flags=re.I).strip(" -_·[](")
    if m:
        t, e = next((int(a), int(b)) for a, b in (m.group(1, 2), m.group(3, 4), m.group(5, 6)) if a)
        serie = limpia(n[:m.start()])
        if not serie:
            serie = p.parent.parent.name if re.match(r"(temporada|season|t|s)\s*\d+$", p.parent.name, re.I) else p.parent.name
        return serie, t, e, limpia(n[m.end():]) or f"Episodio {e}"
    tp = re.match(r"(?:temporada|season|t|s)\s*(\d+)$", p.parent.name, re.I)
    ep = re.match(r"(?:(?:episodio|capitulo|capítulo|ep|cap)\s*)?(\d{1,3})\b\s*[-.–]?\s*(.*)", n, re.I)
    if tp and ep:
        return p.parent.parent.name, int(tp[1]), int(ep[1]), limpia(ep[2]) or f"Episodio {ep[1]}"
    return None, 0, 0, limpia(n) or p.stem


def escanear(carpetas):
    o = []
    for c in carpetas:
        for d, subs, fs in os.walk(c, followlinks=False):
            subs[:] = sorted(s for s in subs if not s.startswith("."))
            o += [os.path.join(d, f) for f in fs if os.path.splitext(f)[1].lower() in EXT and not f.startswith(".") and "sample" not in f.lower()]
            if len(o) > 20000:
                return o
    return o


class Miniaturas(QWidget):
    """Saca un cuadro y la duración de cada video, de uno en uno y sin estorbar."""

    def __init__(self, dueño):
        super().__init__(dueño)
        self.hide()
        self.cola, self.cb, self.act, self.quieto = [], {}, None, False
        self.p = self.s = None
        self.lim = QTimer(self)
        self.lim.setSingleShot(True)
        self.lim.timeout.connect(lambda: self._fin(None))

    @staticmethod
    def archivo(r):
        try:
            k = f"{r}{os.stat(r).st_mtime_ns}"
        except OSError:
            k = r
        return data_dir() / "cache" / "videos" / (hashlib.sha1(k.encode()).hexdigest() + ".jpg")

    def pedir(self, r, cb):
        f = self.archivo(r)
        if f.exists():
            pm = QPixmap(str(f))
            return cb(pm, None) if not pm.isNull() else None
        self.cb.setdefault(r, []).append(cb)
        if r not in self.cola and r != self.act:
            self.cola.append(r)
        QTimer.singleShot(0, self._sig)

    def _sig(self):
        if self.act or not self.cola or self.quieto:
            return
        self.act = self.cola.pop(0)
        if not os.path.exists(self.act):
            return self._fin(None)
        self.salto = False
        self.p, self.s = QMediaPlayer(self), QVideoSink(self)
        self.p.setVideoSink(self.s)
        self.p.mediaStatusChanged.connect(self._medio)
        self.p.errorOccurred.connect(lambda *_: self._fin(None))
        self.s.videoFrameChanged.connect(self._cuadro)
        self.lim.start(9000)
        self.p.setSource(QUrl.fromLocalFile(self.act))

    def _medio(self, m):
        if m == QMediaPlayer.LoadedMedia and not self.salto:
            self.salto = True
            self.obj = min(self.p.duration() // 8, 240000)
            self.p.play()
            if self.obj > 1500 and self.p.isSeekable():
                self.p.setPosition(self.obj)
            else:
                self.obj = 0
        elif m == QMediaPlayer.InvalidMedia:
            self._fin(None)

    def _cuadro(self, c):
        if self.s and self.salto and c.isValid() and (c.startTime() < 0 or c.startTime() / 1000 >= self.obj - 3000):
            self.s.videoFrameChanged.disconnect()
            self._fin(c.toImage())

    def _fin(self, im):
        self.lim.stop()
        r, d = self.act, self.p.duration() if self.p else 0
        if self.p:
            p, s, self.p, self.s = self.p, self.s, None, None
            QTimer.singleShot(0, lambda: (p.stop(), p.deleteLater(), s.deleteLater()))
        pm = None
        if im is not None and not im.isNull():
            im = im.scaled(480, 270, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            f = self.archivo(r)
            f.parent.mkdir(parents=True, exist_ok=True)
            im.save(str(f), "JPG", 84)
            pm = QPixmap.fromImage(im)
        for cb in self.cb.pop(r, []):
            try:
                cb(pm, d)
            except RuntimeError:
                pass
        self.act = None
        QTimer.singleShot(30, self._sig)


class Mandos(QFrame):
    """Controles sobre la imagen, con un degradado para que se lean siempre."""

    def __init__(self, lay, arriba=False):
        super().__init__()
        self.arriba = arriba
        self.setLayout(lay)

    def paintEvent(self, e):
        p, g = QPainter(self), QLinearGradient(0, 0, 0, self.height())
        a, b = QColor(0, 0, 0, 215), QColor(0, 0, 0, 0)
        g.setColorAt(0, a if self.arriba else b)
        g.setColorAt(1, b if self.arriba else a)
        p.fillRect(self.rect(), g)


class Linea(Barra):
    """Barra de tiempo con lo cargado y la marca de la entrada."""
    cargado, marca = 0.0, 0.0

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        p.setRenderHint(QPainter.Antialiasing)
        w, y, r = self.width() - 14, self.height() / 2, self.maximum() or 1
        p.setPen(Qt.NoPen)
        for x, c in ((1, QColor(255, 255, 255, 50)), (self.cargado, QColor(255, 255, 255, 90)), (self.value() / r, QColor(t["ac"]))):
            p.setBrush(c)
            p.drawRoundedRect(QRectF(7, y - 2, w * min(1, x), 4), 2, 2)
        if self.marca:
            p.fillRect(QRectF(7 + w * self.marca - 1, y - 5, 2, 10), QColor(t["warm"]))
        p.setBrush(QColor(t["ac"]))
        p.drawEllipse(QPointF(7 + w * self.value() / r, y), 7, 7)


class Pantalla(QWidget):
    """El video con sus mandos. Puede salirse a pantalla completa o a una ventana pequeña."""

    def __init__(self, app):
        super().__init__()
        self.a = app
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAutoFillBackground(True)
        self.setStyleSheet("Pantalla { background: black; }")
        self.q = QQuickWidget(self)
        self.q.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.q.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.q.setClearColor(Qt.black)
        from PySide6.QtQml import QQmlComponent
        self.comp = QQmlComponent(self.q.engine())
        self.comp.setData(QML, QUrl())
        self.raiz = self.comp.create()
        self.q.setContent(QUrl(), self.comp, self.raiz)
        self.salida = next(c for c in self.raiz.childItems() if c.objectName() == "v")
        self.vacio = Portada("pachi-video", radio=0)
        self.vacio.setParent(self)
        self.sub = QLabel("", self)
        self.sub.setAlignment(Qt.AlignCenter)
        self.sub.setWordWrap(True)
        self.sub.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.sub.hide()
        self.arr = self.aba = None
        self.ocio = QTimer(self)
        self.ocio.setSingleShot(True)
        self.ocio.timeout.connect(self._esconde)
        self.clics = QTimer(self)
        self.clics.setSingleShot(True)
        self.clics.timeout.connect(app.toggle_play_pause)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return min(int(w * 9 / 16), max(300, self.a.height() - 290))

    def sizePolicy(self):
        p = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        p.setHeightForWidth(True)
        return p

    def resizeEvent(self, e):
        r = self.rect()
        self.q.setGeometry(r)
        self.vacio.setGeometry(r)
        if self.arr:
            self.arr.setGeometry(0, 0, r.width(), 84)
            h = self.aba.sizeHint().height()
            self.aba.setGeometry(0, r.height() - h, r.width(), h)
        self.pon_sub(self.sub.text())

    def pon_sub(self, t):
        if t != self.sub.text() or not t:
            self.sub.setText(t)
        self.sub.setVisible(bool(t))
        if t:
            z = max(15, int(self.height() / 22 * self.a.d["sub_z"] / 100))
            self.sub.setStyleSheet(f"QLabel {{ font-size: {z}px; font-weight: 700; color: white; background: rgba(0,0,0,165); border-radius: 6px; padding: 4px 12px; }}")
            f = self.sub.font()
            f.setPixelSize(z)
            f.setBold(True)
            w = max(QFontMetrics(f).horizontalAdvance(l) for l in t.split("\n")) + 34
            self.sub.setFixedWidth(min(w, int(self.width() * .86)))
            self.sub.setFixedHeight(self.sub.heightForWidth(self.sub.width()))
            b = self.aba.height() if self.aba and self.aba.isVisible() else int(self.height() * .06)
            self.sub.move((self.width() - self.sub.width()) // 2, self.height() - b - self.sub.height() - 8)

    def asoma(self):
        if self.aba and not self.aba.isVisible():
            self.arr.show()
            self.aba.show()
            self.pon_sub(self.sub.text())
        self.unsetCursor()
        self.ocio.start(2800)

    def _esconde(self):
        if self.a.toca() and not self.aba.underMouse():
            self.arr.hide()
            self.aba.hide()
            self.pon_sub(self.sub.text())
            if self.isWindow():
                self.setCursor(Qt.BlankCursor)

    def mouseMoveEvent(self, e):
        self.asoma()
        if e.buttons() & Qt.LeftButton and self.isWindow() and not self.isFullScreen():
            self.clics.stop()
            self.windowHandle().startSystemMove()

    def leaveEvent(self, e):
        self.ocio.start(500)

    def mousePressEvent(self, e):
        self.setFocus()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clics.start(220)

    def mouseDoubleClickEvent(self, e):
        self.clics.stop()
        self.a.toggle_fullscreen()
        e.accept()
        QTimer.singleShot(0, self.clics.stop)

    def contextMenuEvent(self, e):
        self.a.menu_video().exec(e.globalPos())

    def wheelEvent(self, e):
        if self.isWindow():
            self.a.vol.setValue(self.a.vol.value() + (4 if e.angleDelta().y() > 0 else -4))
            self.asoma()
        else:
            e.ignore()

    def keyPressEvent(self, e):
        if not self.a.tecla(e):
            super().keyPressEvent(e)

    def closeEvent(self, e):
        if self.isWindow():
            e.ignore()
            self.a.regresar()


class VideoPlayer(Pagina):
    def __init__(self):
        super().__init__()
        self.d = {"carpetas": [], "pos": {}, "listas": {}, "intro": {}, "vol": 80, "sigue": True, "salta": True, "recuerda": True, "sub_z": 100, "sub_on": True, **bus.leer_json(DATOS, {})}
        self.arch, self.series, self.sueltos = [], {}, []
        self.cur, self.ctx, self.subs, self.sub_i, self.sub_f, self.sub_d, self._min_t = None, None, [], [], None, 0, 0
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.sal = QAudioOutput(self)
        self.p = QMediaPlayer(self)
        self.p.setAudioOutput(self.sal)
        self.mini = Miniaturas(self)
        self.pan = Pantalla(self)
        self.p.setVideoOutput(self.pan.salida)
        self._arma()
        self.p.positionChanged.connect(self._pos)
        self.p.durationChanged.connect(self._dura)
        self.p.playbackStateChanged.connect(self._estado)
        self.p.mediaStatusChanged.connect(self._medio)
        self.p.errorOccurred.connect(self._error)
        self.p.metaDataChanged.connect(self._meta)
        self._volumen(self.d["vol"])
        self._pinta_bib()
        self._panel()
        if not self.d["carpetas"] and carpeta_video() != str(Path.home()):
            self.d["carpetas"] = [carpeta_video()]
        self.escanear()

    def _arma(self):
        self.b_c = btn("Carpetas", "archivos", self._menu_carpetas)
        cab = cabeza("video", self.b_c, pri("Abrir video", "mas", self.open_file))
        b = "#ffffff"
        I = lambda i, t, f, d=34: ib(i, t, f, d=d, color=b)
        self.v_t, self.v_s = lab("", z=3, w=800, corta=True), lab("", corta=True)
        for w in (self.v_t, self.v_s):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.pan.arr = Mandos(V(self.v_t, self.v_s, None, g=1, m=(18, 14, 18, 10)), True)
        self.pan.arr.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.tl = Linea(0, 1000, 0)
        self.tl.setMinimumHeight(20)
        self.tl.setAccessibleName("Tiempo")
        self.tl.sliderMoved.connect(lambda v: self.p.setPosition(v))
        self.t_a, self.t_b = lab("0:00"), lab("0:00")
        self.b_p = ib("play", "Reproducir o pausar (espacio)", self.toggle_play_pause, "pri", 42, 18)
        self.b_v = I("vol", "Silenciar (M)", self._mudo)
        self.vol = Barra(0, 100, self.d["vol"], self._volumen)
        self.vol.setFixedWidth(84)
        self.vol.setAccessibleName("Volumen")
        self.b_vel = Boton("1×", None, "ghost", lambda: bajo(self.b_vel, self._menu_vel()), "Velocidad")
        self.b_sub = Boton("Subtítulos", "subt", "ghost", lambda: bajo(self.b_sub, self._menu_sub()), "Subtítulos (S)", color=b)
        self.b_aud = Boton("Audio", None, "ghost", lambda: bajo(self.b_aud, self._menu_aud()), "Pista de audio")
        a10, d10 = Boton("10", "deshacer", "ghost", lambda: self.saltar(-10000), "Atrás 10 segundos (←)", color=b), Boton("10", "rehacer", "ghost", lambda: self.saltar(10000), "Adelante 10 segundos (→)", color=b)
        self.extra = [self.b_sub, self.b_aud, self.b_vel]
        self.chicos = [a10, d10, self.vol, self.b_v]
        self.pan.aba = Mandos(V(H(self.t_a, (self.tl, 1), self.t_b, g=10), H(self.b_p, I("ant", "Anterior (P)", lambda: self.vecino(-1)), a10, d10, I("sig", "Siguiente (N)", lambda: self.vecino(1)), self.b_v, self.vol, None, self.b_vel, self.b_sub, self.b_aud,
                                  I("darkroom", "Guardar este cuadro (C)", self.foto), I("dividir", "Ventana pequeña, siempre encima (W)", self.ventanita), I("full", "Pantalla completa (F)", self.toggle_fullscreen), g=3), g=4, m=(16, 26, 14, 12)))
        for w in (self.pan.arr, self.pan.aba):
            w.setParent(self.pan)
            w.setStyleSheet("QLabel { color: white; } QPushButton[kind=\"ghost\"] { color: white; background: transparent; } QPushButton[kind=\"ghost\"]:hover { background: rgba(255,255,255,40); }")
        self.pan.aba.setMouseTracking(True)
        self.seg = Seg(["Seguir viendo", "Series", "Videos", "Listas"], lambda _: self._pinta_bib())
        self.rej = Rejilla(168, 12)
        self.hueco = V()
        self.hueco.addWidget(self.pan)
        izq = scroll(V(self.hueco, H(self.seg, None, btn("Nueva lista", "mas", self.nueva_lista, "ghost")), self.rej, None, g=12))
        self.p_t, self.p_s = lab("", z=3, w=800, corta=True), dim("", corta=True)
        self.temp = QComboBox()
        self.temp.activated.connect(lambda _: self._episodios())
        self.b_or = ib("lista", "Opciones de esta serie o lista", lambda: bajo(self.b_or, self._menu_ctx()))
        self.ep = V(g=4)
        a, _ = sw("Seguir con el siguiente", self.d["sigue"], lambda v: self._op("sigue", v))
        s, _ = sw("Saltar la entrada", self.d["salta"], lambda v: self._op("salta", v))
        r, _ = sw("Recordar dónde me quedé", self.d["recuerda"], lambda v: self._op("recuerda", v))
        self.der = caja(V(self.p_t, self.p_s, H(self.temp, None, self.b_or), (scroll(V(self.ep, None)), 1), a, s, r, g=8, m=(16, 14, 12, 14)), role="card", ancho=318)
        self.setLayout(V(cab, (H((izq, 1), self.der, g=14), 1), g=8, m=(20, 8, 20, 14)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.der.setVisible(self.width() > 820)
        self.pan.updateGeometry()

    def _op(self, k, v):
        self.d[k] = v
        self._guarda()

    def _guarda(self):
        bus.guardar_json(DATOS, self.d)

    # ------------------------------------------------------------ biblioteca
    def _menu_carpetas(self):
        bajo(self.b_c, menu(self, ("Añadir carpeta…", "mas", self._mas_carpeta), ("Volver a escanear", "recargar", self.escanear), *([None] if self.d["carpetas"] else []),
                            *[(f"Quitar {c.replace(str(Path.home()), '~')}", "basura", lambda c=c: (self.d["carpetas"].remove(c), self._guarda(), self.escanear())) for c in self.d["carpetas"]]))

    def _mas_carpeta(self):
        c = elegir_carpeta(self, "Carpeta con videos", carpeta_video())
        if c and c not in self.d["carpetas"]:
            self.d["carpetas"].append(c)
            self._guarda()
            self.escanear()

    def escanear(self):
        cs = list(self.d["carpetas"])
        self.decir("Buscando videos…")
        tarea(lambda: escanear(cs), self._listo, None, self)

    def _listo(self, rs):
        self.arch, self.series, self.sueltos = rs, {}, []
        for r in rs:
            s, t, e, n = leer_nombre(r)
            if s:
                self.series.setdefault(s, []).append((t, e, n, r))
            else:
                self.sueltos.append((n, r))
        for s in self.series.values():
            s.sort()
        self.sueltos.sort(key=lambda x: plano(x[0]))
        self.decir(f"{len(rs)} videos, {len(self.series)} series" if rs else "Añade una carpeta o abre un video")
        self._pinta_bib()
        if self.cur:
            self._contexto(self.cur)
            self._panel()

    def _prog(self, r):
        """(fracción vista, visto entero)"""
        x = self.d["pos"].get(r)
        if not x or not x.get("d"):
            return 0, False
        return x["p"] / x["d"], bool(x.get("v"))

    def _pinta_bib(self):
        k, ws = self.seg.i, []
        if k == 0:
            vis, hechas = sorted(self.d["pos"].items(), key=lambda x: -x[1].get("t", 0)), set()
            for r, x in vis:
                s = leer_nombre(r)
                if x.get("v") or not x.get("p") or s[0] in hechas or not os.path.exists(r):
                    continue
                if s[0]:
                    hechas.add(s[0])
                f = mmss(x["d"] - x["p"]) if x.get("d") else ""
                ws.append(self._ficha(r, s[0] or s[3], (f"T{s[1]} E{s[2]} · " if s[0] else "") + f"faltan {f}", lambda r=r: self.load_file(r), x["p"] / max(1, x.get("d", 1))))
                if len(ws) >= 12:
                    break
        elif k == 1:
            for s, eps in sorted(self.series.items(), key=lambda x: plano(x[0])):
                sin = [e for e in eps if not self._prog(e[3])[1]]
                e = sin[0] if sin else eps[0]
                ws.append(self._ficha(eps[0][3], s, f"{len(eps)} episodios · {len(sin)} sin ver" if sin else f"{len(eps)} episodios · vista", lambda e=e: self.load_file(e[3]), 1 - len(sin) / len(eps) if len(sin) < len(eps) else None))
        elif k == 2:
            ws = [self._ficha(r, n, os.path.basename(os.path.dirname(r)), lambda r=r: self.load_file(r), self._prog(r)[0] or None) for n, r in self.sueltos[:300]]
        else:
            for n, rs in self.d["listas"].items():
                vivos = [r for r in rs if os.path.exists(r)]
                ws.append(self._ficha(vivos[0] if vivos else None, n, f"lista · {len(rs)} video{'s' if len(rs) != 1 else ''}", lambda n=n: self.abrir_lista(n), menu_de=lambda n=n: self._menu_lista(n)))
        if not ws:
            ws = [dim(["Lo que dejes a medias aparece aquí para seguirlo.", "Los archivos con nombres como «Serie S01E02» se ordenan solos por temporada.", "Añade una carpeta con videos desde el botón Carpetas.", "Arma listas con los videos que quieras, en el orden que quieras."][k], wrap=True)]
        self.rej.poner(ws)

    def _ficha(self, r, t, s, f, avance=None, menu_de=None):
        p = Portada(t, prop=9 / 16)
        p.avance = avance
        w = Fila(m=(0, 0, 0, 4))
        w.layout().addLayout(V(p, lab(t, "b", corta=True), dim(s, corta=True), g=3))
        w.setCursor(Qt.PointingHandCursor)
        w.clic.connect(f)
        p.setAttribute(Qt.WA_TransparentForMouseEvents)
        w.menu.connect(lambda q: (menu_de() if menu_de else self._menu_archivo(r)).exec(q))
        if r:
            self.mini.pedir(r, lambda pm, d: p.poner(pm=pm) if pm else None)
        return w

    def _menu_archivo(self, r):
        v = self._prog(r)[1]
        m = menu(self, ("Reproducir", "play", lambda: self.load_file(r)), ("Desde el principio", "rep", lambda: self.load_file(r, True)), ("Marcar como no visto" if v else "Marcar como visto", "ojo", lambda: self._visto(r, not v)), None)
        s = m.addMenu("Añadir a una lista")
        for n in self.d["listas"]:
            s.addAction(n, lambda n=n: self._a_lista(n, [r]))
        s.addAction("Nueva lista…", lambda: self.nueva_lista([r]))
        m.addAction("Quitar de Seguir viendo", lambda: (self.d["pos"].pop(r, None), self._guarda(), self._pinta_bib()))
        m.addAction("Editar en PachiCut", lambda: bus.abrir("pachicut", "abrir_ruta", r))
        m.addAction("Mostrar en Archivos", lambda: bus.abrir("archivos", "abrir_ruta", r))
        return m

    def _visto(self, r, v):
        x = self.d["pos"].setdefault(r, {"p": 0, "d": 1})
        x.update(v=v, p=0, t=time.time())
        self._guarda()
        self._pinta_bib()
        self._episodios()

    # ------------------------------------------------------------ listas
    def nueva_lista(self, rs=()):
        n, ok = QInputDialog.getText(self, "Nueva lista", "Nombre:")
        n = n.strip()
        if not ok or not n:
            return
        rs = list(rs) or abrir_archivos(self, f"Videos para «{n}»", carpeta_video(), "Videos (" + " ".join("*" + e for e in sorted(EXT)) + ")")
        self.d["listas"].setdefault(n, [])
        self._a_lista(n, rs)
        self.seg.poner(3)
        self._pinta_bib()

    def _a_lista(self, n, rs):
        self.d["listas"][n] += [r for r in rs if r not in self.d["listas"][n]]
        self._guarda()
        self.decir(f"«{n}»: {len(self.d['listas'][n])} videos")
        if self.ctx and self.ctx[0] == "lista" and self.ctx[1] == n:
            self._panel()

    def _menu_lista(self, n):
        return menu(self, ("Reproducir", "play", lambda: self.abrir_lista(n)), ("Añadir videos…", "mas", lambda: self._a_lista(n, abrir_archivos(self, "Añadir", carpeta_video(), "Videos (" + " ".join("*" + e for e in sorted(EXT)) + ")"))),
                    ("Borrar lista", "basura", lambda: confirma(self, "Borrar lista", f"¿Borrar «{n}»? Los videos no se borran.", "Borrar") and (self.d["listas"].pop(n), self._guarda(), self._pinta_bib())))

    def abrir_lista(self, n):
        self.ctx = ("lista", n)
        rs = [r for r in self.d["listas"][n] if os.path.exists(r)]
        if not rs:
            self._panel()
            return self.decir("Los videos de esta lista ya no están")
        self.load_file(next((r for r in rs if not self._prog(r)[1]), rs[0]), ctx=self.ctx)

    # ------------------------------------------------------------ panel de episodios
    def _contexto(self, r):
        s = leer_nombre(r)
        if s[0] and s[0] in self.series:
            self.ctx = ("serie", s[0])
        elif not (self.ctx and self.ctx[0] == "lista" and r in self.d["listas"].get(self.ctx[1], [])):
            d = os.path.dirname(r)
            self.ctx = ("carpeta", d)

    def _items(self):
        """[(temporada, número, título, ruta)] de la serie, lista o carpeta abierta."""
        if not self.ctx:
            return []
        k, n = self.ctx
        if k == "serie":
            return self.series.get(n, [])
        if k == "lista":
            return [(1, i + 1, leer_nombre(r)[3], r) for i, r in enumerate(self.d["listas"].get(n, []))]
        try:
            rs = sorted((e.path for e in os.scandir(n) if e.is_file() and os.path.splitext(e.name)[1].lower() in EXT), key=lambda x: [int(a) if a.isdigit() else a for a in re.split(r"(\d+)", plano(x))])
        except (OSError, TypeError):
            rs = [self.cur] if self.cur else []
        return [(1, i + 1, leer_nombre(r)[3], r) for i, r in enumerate(rs)]

    def _panel(self):
        its = self._items()
        self.temp.clear()
        for t in sorted({i[0] for i in its}):
            self.temp.addItem(f"Temporada {t}", t)
        self.temp.setVisible(bool(self.ctx) and self.ctx[0] == "serie")
        self.b_or.setVisible(bool(self.ctx))
        if not self.ctx:
            self.p_t.setText("Nada abierto")
            self.p_s.setText("Elige un video de la biblioteca")
        else:
            k, n = self.ctx
            self.p_t.setText(os.path.basename(n) if k == "carpeta" else n)
            c = os.path.dirname(its[0][3]) if its else n if k == "carpeta" else ""
            self.p_s.setText(f"lista · {len(its)} videos" if k == "lista" else c.replace(str(Path.home()), "~"))
            a = next((i[0] for i in its if i[3] == self.cur), None)
            if a is not None:
                self.temp.setCurrentIndex(self.temp.findData(a))
        self._episodios()

    def _episodios(self):
        vaciar(self.ep)
        t = self.temp.currentData()
        its = [i for i in self._items() if not self.ctx or self.ctx[0] != "serie" or i[0] == t]
        for _, n, tit, r in its[:250]:
            f, v = self._prog(r)
            sel = r == self.cur
            p = Portada(r, lado=94, prop=.57, radio=6)
            p.setAttribute(Qt.WA_TransparentForMouseEvents)
            p.avance = 1 if v else f or None
            x = self.d["pos"].get(r, {})
            info = dim("", corta=True)

            def pon(pm, d, p=p, info=info, x=x, v=v, f=f, r=r):
                if pm:
                    p.poner(pm=pm)
                if d and "d" not in x:
                    self.d["pos"].setdefault(r, {}).update(d=d, p=0)
                d = d or x.get("d", 0)
                info.setText((mmss(d) + " · " if d > 1 else "") + ("visto" if v else f"sigue en {mmss(x['p'])}" if f > .01 else "sin ver"))
            pon(None, None)
            w = Fila(p, (V(None, lab(f"{n}. {tit}", "ac" if sel else "b", corta=True, w=700), info, None, g=2), 1), *([Icono("ok", 15)] if v else []), sel=sel, m=(7, 5, 7, 5))
            w.setCursor(Qt.PointingHandCursor)
            w.clic.connect(lambda r=r: self.load_file(r, ctx=self.ctx))
            w.menu.connect(lambda q, r=r: self._menu_ep(r).exec(q))
            self.mini.pedir(r, pon)
            self.ep.addWidget(w)

    def _menu_ep(self, r):
        m = self._menu_archivo(r)
        if self.ctx[0] == "lista":
            n = self.ctx[1]
            l = self.d["listas"][n]
            i = l.index(r)

            def mueve(k):
                l.insert(max(0, i + k), l.pop(i))
                self._guarda()
                self._episodios()
            m.addSeparator()
            m.addAction("Subir en la lista", lambda: mueve(-1))
            m.addAction("Bajar en la lista", lambda: mueve(1))
            m.addAction("Quitar de la lista", lambda: (l.remove(r), self._guarda(), self._episodios()))
        return m

    def _menu_ctx(self):
        its = self._items()
        rs = [i[3] for i in its]

        def todos(v):
            for r in rs:
                self.d["pos"].setdefault(r, {"p": 0, "d": 1}).update(v=v, p=0)
            self._guarda()
            self._episodios()
            self._pinta_bib()
        o = [("La entrada termina en este momento", "pin", self._marca_intro if self.cur else None), ("Olvidar el fin de la entrada", "x", self._sin_intro if self.d["intro"].get(str(self.ctx)) else None), None,
             ("Marcar todo como visto", "ok", lambda: todos(True)), ("Marcar todo como no visto", "ojo", lambda: todos(False)), None, ("Guardar como lista…", "lista", lambda: self.nueva_lista(rs))]
        return menu(self, *o)

    def _marca_intro(self):
        self.d["intro"][str(self.ctx)] = self.p.position()
        self._guarda()
        self._pinta_intro()
        self.decir(f"Los siguientes empezarán en {mmss(self.p.position())}")

    def _sin_intro(self):
        self.d["intro"].pop(str(self.ctx), None)
        self._guarda()
        self._pinta_intro()

    def _pinta_intro(self):
        d = self.p.duration()
        self.tl.marca = self.d["intro"].get(str(self.ctx), 0) / d if d else 0
        self.tl.update()

    # ------------------------------------------------------------ reproducción
    def open_file(self):
        fs = abrir_archivos(self, "Abrir video", carpeta_video(), "Videos (" + " ".join("*" + e for e in sorted(EXT)) + ");;Todos (*)")
        if fs:
            self.load_file(fs[0])

    def abrir_ruta(self, r):
        self.load_file(r)

    def load_file(self, r, inicio=False, ctx=None):
        if not os.path.exists(r):
            return self.decir("Ese video ya no está")
        self._recuerda()
        self.mini.quieto = True
        QTimer.singleShot(2500, self._mini_sigue)
        self.cur = r
        self.ctx = ctx or self.ctx
        self._contexto(r) if not ctx or ctx[0] != "lista" else None
        s = leer_nombre(r)
        self.v_t.setText(s[3])
        self.v_s.setText(f"{s[0]} · T{s[1]} E{s[2]}" if s[0] else os.path.basename(os.path.dirname(r)))
        x = self.d["pos"].get(r, {})
        intro = self.d["intro"].get(str(self.ctx), 0) if self.d["salta"] else 0
        ini = 0 if inicio else x.get("p", 0) if self.d["recuerda"] and not x.get("v") else 0
        self.al_abrir = ini if ini > 5000 else intro
        self.subs, self.sub_i, self.sub_f, self.sub_d = [], [], None, 0
        self.pan.pon_sub("")
        for f in subtitulos.de_video(r)[:1]:
            self._carga_sub(f)
        self.pan.vacio.hide()
        self.p.setSource(QUrl.fromLocalFile(r))
        self.p.play()
        self.pan.asoma()
        self.pan.setFocus()
        bus.reciente("video", s[3] if not s[0] else f"{s[0]} T{s[1]} E{s[2]}", "load_file", r)
        bus.suena(dict(app="video", titulo=s[3], artista=s[0] or "Video", pixmap=None, pausa=self.toggle_play_pause, parar=self.p.pause, estado=lambda: (self.p.position(), self.p.duration(), self.toca())))
        self._panel()

    def _mini_sigue(self):
        self.mini.quieto = False
        self.mini._sig()

    def toca(self):
        return self.p.playbackState() == QMediaPlayer.PlayingState

    def toggle_play_pause(self):
        if not self.cur:
            return self.open_file()
        self.p.pause() if self.toca() else self.p.play()
        self.pan.asoma()

    def saltar(self, d):
        self.p.setPosition(max(0, min(self.p.duration(), self.p.position() + d)))
        self.pan.asoma()

    def vecino(self, k):
        rs = [i[3] for i in self._items()]
        if self.cur in rs and 0 <= rs.index(self.cur) + k < len(rs):
            self.load_file(rs[rs.index(self.cur) + k], k > 0 and self._prog(rs[rs.index(self.cur) + k])[1], self.ctx)
            return True
        self.decir("No hay más videos en esta lista")
        return False

    def _medio(self, s):
        if s == QMediaPlayer.LoadedMedia and getattr(self, "al_abrir", 0):
            if self.al_abrir < self.p.duration() - 3000:
                self.p.setPosition(self.al_abrir)
            self.al_abrir = 0
        elif s == QMediaPlayer.EndOfMedia:
            self.d["pos"][self.cur] = {"p": 0, "d": self.p.duration(), "v": True, "t": time.time()}
            self._guarda()
            if self.d["sigue"]:
                QTimer.singleShot(0, lambda: self.vecino(1) or self._episodios())
            else:
                self._episodios()
            self._pinta_bib()

    def _dura(self, d):
        self.tl.setRange(0, max(1, d))
        self.t_b.setText(mmss(d))
        self._pinta_intro()

    def _pos(self, ms):
        if not self.tl.isSliderDown():
            self.tl.blockSignals(True)
            self.tl.setValue(ms)
            self.tl.blockSignals(False)
            self.tl.update()
        self.t_a.setText(mmss(ms))
        if self.subs and self.d["sub_on"]:
            m = ms + self.sub_d
            i = bisect_right(self.sub_i, m) - 1
            t = ""
            for j in (i - 1, i):  # dos líneas pueden traslaparse
                if 0 <= j and self.subs[j][0] <= m < self.subs[j][1]:
                    t += ("\n" if t else "") + self.subs[j][2]
            if t != self.pan.sub.text():
                self.pan.pon_sub(t)
        if abs(ms - self._min_t) > 5000:
            self._min_t = ms
            self._recuerda(False)

    def _recuerda(self, disco=True):
        """Guarda el punto donde vas. A menos de 3 % del final cuenta como visto."""
        d, p = self.p.duration(), self.p.position()
        if self.cur and d > 0 and p > 3000:
            v = p > d * .97
            self.d["pos"][self.cur] = {"p": 0 if v else p, "d": d, "v": v, "t": time.time()}
            if len(self.d["pos"]) > 3000:
                for r in sorted(self.d["pos"], key=lambda r: self.d["pos"][r].get("t", 0))[:500]:
                    del self.d["pos"][r]
            self._guarda()

    def _estado(self, _):
        self.b_p.icono("pausa" if self.toca() else "play")
        if not self.toca():
            self._recuerda()
            self.pan.arr.show()
            self.pan.aba.show()
            self._pinta_bib() if self.seg.i == 0 else None
        else:
            self.pan.ocio.start(2800)
        bus.bus.sonando.emit()

    def _meta(self):
        m = self.p.metaData()
        z, c = m.value(QMediaMetaData.Resolution), m.stringValue(QMediaMetaData.VideoCodec)
        if z and z.isValid():
            self.decir(f"{z.width()} × {z.height()} · {c}")
        for w, n in ((self.b_aud, len(self.p.audioTracks())),):
            w.setVisible(n > 1)

    def _error(self, e, t=""):
        if e != QMediaPlayer.NoError:
            self.decir(f"No se pudo abrir {os.path.basename(self.cur or '')}: {t or 'formato no compatible'}")

    def _volumen(self, v):
        self.sal.setVolume((v / 100) ** 1.8)
        self.sal.setMuted(False)
        self.b_v._col = "#ffffff"
        self.b_v._pintar_icono()
        if v != self.d["vol"]:
            self._op("vol", v)

    def _mudo(self):
        m = not self.sal.isMuted()
        self.sal.setMuted(m)
        self.b_v._col = "danger" if m else "#ffffff"
        self.b_v._pintar_icono()

    # ------------------------------------------------------------ menús
    def _menu_vel(self):
        def pon(v):
            self.p.setPlaybackRate(v)
            self.b_vel.setText(f"{v:g}×")
        return menu(self.pan, *[(f"{v:g}×", None, lambda v=v: pon(v), abs(v - self.p.playbackRate()) < .01) for v in (.5, .75, 1, 1.25, 1.5, 1.75, 2)])

    def _pista(self, m, i):
        l = m.value(QMediaMetaData.Language)
        t = m.stringValue(QMediaMetaData.Title)
        from PySide6.QtCore import QLocale
        n = QLocale.languageToString(l) if l else ""
        return t or n or f"Pista {i + 1}"

    def _menu_sub(self):
        act = self.p.activeSubtitleTrack()
        o = [("Sin subtítulos", None, self._sin_sub, act < 0 and not (self.subs and self.d["sub_on"]))]
        o += [(f"{self._pista(m, i)} (en el video)", None, lambda i=i: self._sub_interno(i), act == i) for i, m in enumerate(self.p.subtitleTracks())]
        o += [(os.path.basename(f), None, lambda f=f: self._carga_sub(f, True), self.sub_f == f and self.d["sub_on"]) for f in (subtitulos.de_video(self.cur) if self.cur else [])]
        o += [None, ("Abrir archivo de subtítulos…", "archivos", self._abre_sub), ("Adelantar medio segundo", None, lambda: self._retraso(500)), ("Atrasar medio segundo", None, lambda: self._retraso(-500)), ("Letra más grande", None, lambda: self._sub_tam(15)), ("Letra más chica", None, lambda: self._sub_tam(-15))]
        return menu(self.pan, *o)

    def _sub_tam(self, k):
        self._op("sub_z", max(55, min(220, self.d["sub_z"] + k)))
        self.pan.pon_sub(self.pan.sub.text())

    def _retraso(self, k):
        self.sub_d += k
        self.decir(f"Subtítulos: {self.sub_d / 1000:+.1f} s")

    def _sin_sub(self):
        self._op("sub_on", False)
        self.p.setActiveSubtitleTrack(-1)
        self.pan.pon_sub("")

    def _sub_interno(self, i):
        self._sin_sub()
        self.p.setActiveSubtitleTrack(i)

    def _carga_sub(self, f, prende=False):
        try:
            self.subs = subtitulos.leer(f)
        except OSError as e:
            return self.decir(f"No se pudieron abrir los subtítulos: {e}")
        self.sub_i, self.sub_f = [s[0] for s in self.subs], f
        if prende:
            self.p.setActiveSubtitleTrack(-1)
            self._op("sub_on", True)

    def _abre_sub(self):
        f = abrir_archivos(self, "Abrir subtítulos", os.path.dirname(self.cur or carpeta_video()), "Subtítulos (*.srt *.vtt *.ass *.ssa)", False)
        if f:
            self._carga_sub(f, True)

    def _menu_aud(self):
        return menu(self.pan, *[(self._pista(m, i), None, lambda i=i: self.p.setActiveAudioTrack(i), self.p.activeAudioTrack() == i) for i, m in enumerate(self.p.audioTracks())])

    def menu_video(self):
        return menu(self.pan, ("Pausar" if self.toca() else "Reproducir", "pausa" if self.toca() else "play", self.toggle_play_pause), ("Guardar este cuadro", "darkroom", self.foto), ("Ventana pequeña", "dividir", self.ventanita), ("Pantalla completa", "full", self.toggle_fullscreen), None,
                    ("La entrada termina aquí", "pin", self._marca_intro if self.ctx else None), ("Abrir subtítulos…", "subt", self._abre_sub))

    def foto(self):
        s = self.p.videoSink()
        im = s.videoFrame().toImage() if s else None
        if im is None or im.isNull():
            return self.decir("No hay imagen que guardar")
        d = next((Path.home() / n for n in ("Imágenes", "Pictures") if (Path.home() / n).is_dir()), Path.home())
        r = str(d / f"{Path(self.cur).stem[:60]} {mmss(self.p.position()).replace(':', '-')}.png")
        im.save(r)
        self.decir(f"Cuadro guardado en {r}")
        return r

    # ------------------------------------------------------------ ventanas
    def toggle_fullscreen(self):
        if self.pan.isWindow() and self.pan.isFullScreen():
            return self.regresar()
        self._suelta(Qt.Window)
        self.pan.showFullScreen()
        self.pan.setFocus()

    def ventanita(self):
        if self.pan.isWindow():
            return self.regresar()
        self._suelta(Qt.Window | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        for w in self.extra + self.chicos:
            w.hide()
        g = self.screen().availableGeometry()
        self.pan.setGeometry(g.right() - 500, g.bottom() - 300, 480, 270)
        self.pan.show()

    def _suelta(self, flags):
        self.pan.setParent(None)
        self.pan.setWindowFlags(flags)
        self.pan.setWindowTitle("Video · PachiMicroOS")
        self.pan.installEventFilter(self)

    def regresar(self):
        self.pan.removeEventFilter(self)
        self.pan.unsetCursor()
        self.pan.setWindowFlags(Qt.Widget)
        self.hueco.addWidget(self.pan)
        for w in self.extra[::2] + self.chicos:
            w.show()
        self.b_sub.show()
        self.b_vel.show()
        self.b_aud.setVisible(len(self.p.audioTracks()) > 1)
        self.pan.show()
        self.pan.setFocus()

    def eventFilter(self, o, e):
        if o is self.pan and e.type() == QEvent.KeyPress and e.key() == Qt.Key_Escape and self.pan.isWindow():
            self.regresar()
            return True
        return super().eventFilter(o, e)

    def tecla(self, e):
        k = e.key()
        f = {Qt.Key_Space: self.toggle_play_pause, Qt.Key_K: self.toggle_play_pause, Qt.Key_Left: lambda: self.saltar(-10000), Qt.Key_Right: lambda: self.saltar(10000), Qt.Key_F: self.toggle_fullscreen, Qt.Key_M: self._mudo, Qt.Key_N: lambda: self.vecino(1), Qt.Key_P: lambda: self.vecino(-1),
             Qt.Key_Up: lambda: self.vol.setValue(self.vol.value() + 5), Qt.Key_Down: lambda: self.vol.setValue(self.vol.value() - 5), Qt.Key_C: self.foto, Qt.Key_W: self.ventanita, Qt.Key_S: lambda: self._op("sub_on", not self.d["sub_on"]) or self.pan.pon_sub(""),
             Qt.Key_Comma: lambda: self.saltar(-40), Qt.Key_Period: lambda: self.saltar(40)}.get(k)
        if f and not e.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
            f()
            self.pan.asoma()
            return True
        return False

    def keyPressEvent(self, e):
        if not self.tecla(e):
            super().keyPressEvent(e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            r = u.toLocalFile()
            if r.lower().endswith(subtitulos.EXT):
                self._carga_sub(r, True)
            elif os.path.isdir(r) and r not in self.d["carpetas"]:
                self.d["carpetas"].append(r)
                self._guarda()
                self.escanear()
            elif os.path.splitext(r)[1].lower() in EXT:
                self.load_file(r)

    def closeEvent(self, e):
        self._recuerda()
        self.mini.cola = []
        self.p.stop()
        if self.pan.isWindow():
            self.pan.removeEventFilter(self)
            self.pan.deleteLater()
        super().closeEvent(e)
