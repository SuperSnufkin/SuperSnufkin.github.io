"""Visor de Archivos: imágenes, música, video, documentos y texto, sin salir de la carpeta."""
import os

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QMovie, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QPlainTextEdit, QSizePolicy, QStackedWidget, QWidget

from core import archivos as A
from core import bus, settings, theme
from core.ui import Barra, H, Onda, Portada, V, btn, caja, dim, ib, lab, menu, mmss, scroll, tarea, vaciar


class Foto(QWidget):
    """Imagen con acercamiento a la rueda, arrastre y giro."""
    zoom = Signal(float)

    def __init__(self):
        super().__init__()
        self.pm, self.z, self.c, self.de, self.mov, self.txt = None, 0, QPointF(0, 0), None, None, ""
        self.setMinimumSize(80, 80)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def poner(self, pm, txt="", entera=None):
        """entera: medida real, si pm es solo un adelanto más chico."""
        self.pm, self.txt, self.z, self.c = pm, txt, 0, QPointF(0, 0)
        self.real = (entera or pm.width()) if pm else 1
        self.update()
        self.zoom.emit(self.escala())

    def mejora(self, pm):
        """Cambia el adelanto por la imagen completa sin moverla."""
        self.pm = pm
        self.update()

    def pelicula(self, r):
        self.mov = QMovie(r, parent=self)
        self.mov.frameChanged.connect(lambda *_: self.mejora(self.mov.currentPixmap()))
        self.mov.start()

    def quieta(self):
        if self.mov:
            self.mov.stop()
            self.mov.deleteLater()
            self.mov = None

    def _cabe(self):
        """Píxeles de pantalla por píxel de la imagen real para que quepa; nunca la agranda más del doble."""
        if not self.pm or not self.pm.width():
            return 1
        k = self.real / self.pm.width()
        return min(self.width() / (self.pm.width() * k), self.height() / (self.pm.height() * k), 2)

    def escala(self):
        return self.z or self._cabe()

    def acerca(self, f, en=None):
        en = en or QPointF(self.width() / 2, self.height() / 2)
        a = self.escala()
        b = max(min(self._cabe(), 1) * .5, min(16, a * f))
        o = en - QPointF(self.width() / 2, self.height() / 2) - self.c
        self.c += o - o * (b / a)
        self.z = 0 if abs(b - self._cabe()) < self._cabe() * .01 else b
        self._limita()

    def fija(self, z, en=None):
        self.acerca(z / self.escala(), en) if z else self._cabida()

    def _cabida(self):
        self.z, self.c = 0, QPointF(0, 0)
        self._limita()

    def _limita(self):
        if self.pm:
            s = self.escala() * self.real / self.pm.width()
            x, y = max(0, (self.pm.width() * s - self.width()) / 2), max(0, (self.pm.height() * s - self.height()) / 2)
            self.c = QPointF(max(-x, min(x, self.c.x())), max(-y, min(y, self.c.y())))
        self.setCursor(Qt.OpenHandCursor if self.z > self._cabe() else Qt.ArrowCursor)
        self.update()
        self.zoom.emit(self.escala())

    def gira(self, g):
        if self.pm:
            k = self.real / self.pm.width()
            self.pm = self.pm.transformed(QTransform().rotate(g))
            self.real = self.pm.width() * k
            self._cabida()

    def paintEvent(self, e):
        p = QPainter(self)
        if not self.pm or self.pm.isNull():
            p.setPen(theme.color("dim"))
            return p.drawText(self.rect(), Qt.AlignCenter, self.txt or "…")
        s = self.escala() * self.real / self.pm.width()
        w, h = self.pm.width() * s, self.pm.height() * s
        p.setRenderHint(QPainter.SmoothPixmapTransform, self.escala() * self.devicePixelRatioF() < 3)
        p.drawPixmap(QRectF((self.width() - w) / 2 + self.c.x(), (self.height() - h) / 2 + self.c.y(), w, h), self.pm, QRectF(self.pm.rect()))

    def resizeEvent(self, e):
        self._limita()

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if d:
            self.acerca(1.0015 ** d, e.position())
        e.accept()

    def mousePressEvent(self, e):
        self.de = e.position() if e.button() == Qt.LeftButton else None
        e.ignore()

    def mouseMoveEvent(self, e):
        if self.de is not None:
            self.c += e.position() - self.de
            self.de = e.position()
            self._limita()
        e.ignore()

    def mouseReleaseEvent(self, e):
        self.de = None

    def mouseDoubleClickEvent(self, e):
        self.fija(0 if self.z else 1 if self._cabe() < .99 else 2, e.position())


class Mini(Portada):
    """Cuadro de la tira de abajo."""

    def __init__(self, r, sel):
        super().__init__(r, lado=72, prop=.7, radio=5)
        self.r, self.act = r, sel
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(os.path.basename(r))

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.act:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QColor(theme.current()["ac"]))
            for i in (.5, 1.5):
                p.drawRoundedRect(QRectF(self.rect()).adjusted(i, i, -i, -i), 5, 5)


class Visor(QWidget):
    cerrado = Signal()
    cambia = Signal(str)  # el archivo que se está viendo, para marcarlo en la carpeta

    def __init__(self, pide_mini):
        """pide_mini(ruta, avisa): manda el QPixmap de la miniatura cuando esté."""
        super().__init__()
        self.pide, self.l, self.i, self.c, self.p, self.q, self.casa = pide_mini, [], 0, "", None, None, None
        self.setObjectName("visor")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setFocusPolicy(Qt.StrongFocus)
        self.nom, self.cta = lab("", "b", z=1, corta=True), dim("")
        self.acc = H(g=6)
        self.b_z = btn("100 %", None, self._m_zoom, tip="Tamaño (0 ajusta, 1 real)")
        self.b_g, self.b_pl, self.b_f = ib("rehacer", "Girar (R)", lambda: self.foto.gira(90)), ib("play", "Pase de fotos (P)", self.pase, check=True), ib("full", "Pantalla completa (F)", self.completa)
        self.arr = caja(H(ib("izq", "Volver a la carpeta (Esc)", self.salir), (V(self.nom, self.cta, g=1), 1), self.b_z, self.b_g, self.b_pl, self.acc, self.b_f, g=8, m=(14, 8, 14, 8)))
        # cuerpos
        self.foto = Foto()
        self.foto.zoom.connect(lambda z: self.b_z.setText(f"{z * 100:.0f} %"))
        self.txt = QPlainTextEdit()
        self.txt.setReadOnly(True)
        self.txt.installEventFilter(self)
        self.por = Portada("pachi", lado=250, radio=14)
        self.a_t, self.a_s = lab("", "title"), dim("")
        for w in (self.a_t, self.a_s):
            w.setAlignment(Qt.AlignCenter)
            w.setWordWrap(True)
        self.onda = Onda(64, cb=lambda f: self.p and self.p.setPosition(int(f * self.p.duration())), ancho=3, hueco=2)
        mu = V(None, H(None, self.por, None), self.a_t, self.a_s, self.onda, None, g=14, m=(40, 0, 40, 0))
        self.vid = QWidget()
        self.vid.setLayout(V())
        self.cen = QStackedWidget()
        for w in (self.foto, self.txt, caja(mu), self.vid):
            self.cen.addWidget(w)
        # mandos de música y video
        self.b_p = ib("play", "Reproducir o pausar (espacio)", self.pausa, "pri", 42, 18)
        self.t_a, self.t_b = dim("0:00"), dim("0:00")
        self.bar = Barra(0, 1000, 0)
        self.bar.sliderMoved.connect(lambda v: self.p and self.p.setPosition(v))
        self.bar.setAccessibleName("Posición")
        self.b_v = ib("vol", "Silenciar (M)", self.silencio)
        self.vol = Barra(0, 100, settings.get("visor_vol") or 80, self._volumen)
        self.vol.setFixedWidth(100)
        self.vol.setAccessibleName("Volumen")
        self.man = caja(H(ib("ant", "Anterior (Re Pág)", lambda: self.mueve(-1)), self.b_p, ib("sig", "Siguiente (Av Pág)", lambda: self.mueve(1)), self.t_a, (self.bar, 1), self.t_b, self.b_v, self.vol, g=8, m=(16, 6, 16, 6)))
        self.tira = H(g=6, m=(14, 6, 14, 6))
        self.s_t = scroll(self.tira, True)
        self.s_t.setFixedHeight(74)
        self.setLayout(V(self.arr, (self.cen, 1), self.man, self.s_t))
        self.t_p = QTimer(self, interval=4000)
        self.t_p.timeout.connect(lambda: self.mueve(1, True))
        self._tema()
        theme.manager.changed.connect(self._tema)

    def _tema(self, *_):
        self.setStyleSheet(f"#visor {{ background: {theme.current()['bg']}; }}")

    # ------------------------------------------------------------ abrir y moverse
    def abrir(self, rutas, r):
        """rutas: lo que hay en la carpeta, en su orden; r: el que se abre."""
        self.l = list(rutas)
        self.i = self.l.index(r) if r in self.l else 0
        self._pinta_tira()
        self._ve()
        self.setFocus()

    def ruta(self):
        return self.l[self.i] if self.l else ""

    def mueve(self, d, vuelta=False):
        j = self.i + d
        if vuelta or self.c == "img":
            j %= max(1, len(self.l))
        if 0 <= j < len(self.l) and j != self.i:
            self.i = j
            self._ve()

    def _ve(self):
        r = self.ruta()
        self._para()
        self.foto.quieta()
        self.c = c = A.clase(r, False)
        self.cambia.emit(r)
        self.nom.setText(os.path.basename(r))
        self._cuenta("")
        vaciar(self.acc)
        for a in A.apps_para(r)[:2 if self.width() > 1000 else 1]:
            self.acc.addWidget(btn(a[0], a[1], lambda a=a: self._manda(a)))
        img, med = c not in ("aud", "vid", "txt"), c in ("aud", "vid")
        if c in ("cod", "edi", "otro") and A.parece_texto(r):
            img = False
            self.cen.setCurrentIndex(1)
            self.txt.setPlainText(A.vista_texto(r, 200000))
        elif med:
            self.cen.setCurrentIndex(2 if c == "aud" else 3)
            self._medio(r, c)
        else:
            self.cen.setCurrentIndex(0)
            self._imagen(r, c)
        for w in (self.b_z, self.b_g):
            w.setVisible(img)
        self.b_pl.setVisible(c == "img")
        self.man.setVisible(med)
        for k in range(self.tira.count()):
            w = self.tira.itemAt(k).widget()
            if isinstance(w, Mini):
                w.act = w.r == r
                w.update()
                if w.act:
                    QTimer.singleShot(0, lambda w=w: self.s_t.ensureWidgetVisible(w, 200, 0))
        self.setFocus()

    def _cuenta(self, t):
        self.cta.setText(f"{self.i + 1} de {len(self.l)}" + (f" · {t}" if t else ""))

    def _manda(self, a):
        """Sigue en la app completa; si era música o video, aquí se calla."""
        r, pos = self.ruta(), self.p.position() if self.p else 0
        if self.isWindow():
            self.completa()
        self.salir()
        A.abrir_en(r, a)
        w = bus.abrir(a[2], None) if pos > 3000 and a[2] in ("musica", "video") else None
        if w is not None:
            QTimer.singleShot(600, lambda: w.p.setPosition(pos))

    def _pinta_tira(self):
        vaciar(self.tira)
        ver = [r for r in self.l if A.clase(r, False) in ("img", "vid", "raw", "lienzo")]
        self.s_t.setVisible(len(ver) > 1)
        for r in ver[:400]:
            m = Mini(r, False)
            m.clic.connect(lambda r=r: (setattr(self, "i", self.l.index(r)), self._ve()))
            self.tira.addWidget(m)
            self.pide(r, lambda pm, m=m: self._mini(m, pm))
        self.tira.addStretch(1)

    @staticmethod
    def _mini(m, pm):
        try:
            if pm is not None:
                m.pm = pm
                m.update()
        except RuntimeError:
            pass

    # ------------------------------------------------------------ imágenes y documentos
    def _imagen(self, r, c):
        self.foto.poner(None)
        sigue = lambda: self.ruta() == r

        def carga():
            if c == "img" and A.ext(r) not in A.SVG:
                from core import foto
                return foto.abrir(r, 2600)
            return A.mini(r, 1800), {}

        def ok(x):
            im, d = x
            if not sigue():
                return
            if im is None or im.isNull():
                return self.foto.poner(None, "Este archivo no tiene vista previa")
            m = d.get("medida") or (im.width(), im.height())
            self.foto.poner(QPixmap.fromImage(im), entera=m[0])
            self._cuenta(f"{m[0]} × {m[1]}" if c == "img" and A.ext(r) not in A.SVG else A.tipo(r))
            if A.ext(r) in (".gif", ".webp") and QMovie(r).frameCount() != 1:
                self.foto.pelicula(r)
            elif m[0] > im.width():  # la grande llega después, sin hacerte esperar
                from core import foto
                tarea(lambda: foto.abrir(r)[0], lambda g: self.foto.mejora(QPixmap.fromImage(g)) if sigue() and self.foto.real == m[0] else None, None, self)
        tarea(carga, ok, lambda e: self.foto.poner(None, "No se pudo abrir") if sigue() else None, self)

    def _m_zoom(self):
        menu(self, ("Ajustar a la ventana", None, lambda: self.foto.fija(0), None, "0"), *[(f"{z * 100:.0f} %", None, lambda z=z: self.foto.fija(z)) for z in (.5, 1, 2, 4)]).exec(self.b_z.mapToGlobal(self.b_z.rect().bottomLeft()))

    def pase(self):
        if self.t_p.isActive():
            self.t_p.stop()
        else:
            self.t_p.start()
        self.b_pl.setChecked(self.t_p.isActive())

    # ------------------------------------------------------------ música y video
    def _medio(self, r, c):
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        if self.p is None:
            self.p, self.sal = QMediaPlayer(self), QAudioOutput(self)
            self.p.setAudioOutput(self.sal)
            self.p.positionChanged.connect(self._pos)
            self.p.durationChanged.connect(lambda d: (self.bar.setRange(0, max(1, d)), self.t_b.setText(mmss(d))))
            self.p.playbackStateChanged.connect(lambda *_: self.b_p.icono("pausa" if self.toca() else "play"))
            self.p.mediaStatusChanged.connect(lambda s: self._sigue() if s == QMediaPlayer.EndOfMedia else None)
            self.p.errorOccurred.connect(lambda e, t: self._cuenta("No se pudo reproducir"))
            self._volumen(self.vol.value())
        if c == "vid":
            if self.q is None:
                self._pantalla()
            self.p.setVideoOutput(self.salida)
        else:
            self.p.setVideoOutput(None)
            self.por.semilla, self.por.pm = os.path.basename(r), None
            self.por.update()
            self.a_t.setText(os.path.splitext(os.path.basename(r))[0])
            self.a_s.setText("")
            self.onda.poner([], 0)
            sigue = lambda: self.ruta() == r

            def llega(x):
                if sigue():
                    d = dict(x[0])
                    self.a_t.setText(d.get("Título") or self.a_t.text())
                    self.a_s.setText(" · ".join(d[k] for k in ("Artista", "Disco") if d.get(k)))
                    if x[1] is not None:
                        self.por.pm = QPixmap.fromImage(x[1])
                        self.por.update()

            def dibuja():
                from apps.grabadora import onda
                return onda(r, 240)[0]
            tarea(lambda: (A.datos(r), A.mini(r, 512)), llega, None, self)
            tarea(dibuja, lambda o: self.onda.poner(o) if sigue() else None, None, self)
        self.p.setSource(QUrl.fromLocalFile(r))
        self.p.play()
        bus.suena(dict(app="archivos", titulo=os.path.splitext(os.path.basename(r))[0], artista="Archivos", pixmap=None, pausa=self.pausa, parar=self.p.pause, estado=lambda: (self.p.position(), self.p.duration(), self.toca())))

    def _pantalla(self):
        from PySide6.QtQml import QQmlComponent
        from PySide6.QtQuickWidgets import QQuickWidget
        from apps.video import QML
        self.q = QQuickWidget()
        self.q.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.q.setClearColor(Qt.black)
        self.q.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.comp = QQmlComponent(self.q.engine())
        self.comp.setData(QML, QUrl())
        self.raiz = self.comp.create()
        self.q.setContent(QUrl(), self.comp, self.raiz)
        self.salida = next(c for c in self.raiz.childItems() if c.objectName() == "v")
        self.vid.layout().addWidget(self.q)
        self.vid.mousePressEvent = lambda e: self.pausa() if e.button() == Qt.LeftButton else None
        self.vid.mouseDoubleClickEvent = lambda e: self.completa()

    def toca(self):
        return bool(self.p) and self.p.playbackState() == self.p.PlaybackState.PlayingState

    def pausa(self):
        if self.p:
            self.p.pause() if self.toca() else self.p.play()

    def _para(self):
        if self.p:
            self.p.stop()
            self.p.setSource(QUrl())
            if bus.actual and bus.actual.get("app") == "archivos":
                bus.suena(None)

    def _sigue(self):
        """Al acabar una canción sigue la próxima canción de la carpeta."""
        j = next((j for j in range(self.i + 1, len(self.l)) if A.clase(self.l[j], False) == "aud"), None)
        if self.c == "aud" and j is not None:
            self.i = j
            QTimer.singleShot(0, self._ve)

    def _pos(self, ms):
        if not self.bar.isSliderDown():
            self.bar.setValue(ms)
        self.t_a.setText(mmss(ms))
        self.onda.poner(f=ms / max(1, self.p.duration()))

    def _volumen(self, v):
        settings.set("visor_vol", v)
        if self.p:
            self.sal.setVolume((v / 100) ** 2)
            self.sal.setMuted(False)

    def silencio(self):
        if self.p:
            self.sal.setMuted(not self.sal.isMuted())
            self.b_v.setToolTip("Con sonido (M)" if self.sal.isMuted() else "Silenciar (M)")

    # ------------------------------------------------------------ ventana y teclas
    def completa(self):
        if self.isWindow():
            self.setWindowFlags(Qt.Widget)
            self.casa.addWidget(self)
            self.casa.setCurrentWidget(self)
            self.show()
        else:
            self.casa = self.parentWidget()
            self.casa.removeWidget(self)
            self.setParent(None)
            self.setWindowFlags(Qt.Window)
            self.setWindowTitle("Visor · PachiMicroOS")
            self.showFullScreen()
        self.s_t.setVisible(not self.isWindow() and self.tira.count() > 2)
        self.setFocus()

    def salir(self):
        if self.isWindow():
            return self.completa()
        self._para()
        self.foto.quieta()
        self.t_p.stop()
        self.b_pl.setChecked(False)
        self.foto.poner(None)
        self.cerrado.emit()

    def closeEvent(self, e):
        if self.isWindow() and self.casa:
            e.ignore()
            self.completa()

    def eventFilter(self, o, e):
        if o is self.txt and e.type() == QEvent.KeyPress and e.key() in (Qt.Key_Escape, Qt.Key_Space, Qt.Key_Left, Qt.Key_Right):
            self.keyPressEvent(e)
            return True
        return False

    def event(self, e):
        if e.type() == QEvent.ShortcutOverride and not e.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
            e.accept()
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        k, med = e.key(), self.c in ("aud", "vid")
        salta = lambda s: self.p.setPosition(max(0, min(self.p.duration(), self.p.position() + s * 1000)))
        f = {Qt.Key_Escape: self.salir, Qt.Key_Backspace: self.salir, Qt.Key_Space: self.pausa if med else self.salir, Qt.Key_F: self.completa, Qt.Key_F11: self.completa, Qt.Key_PageDown: lambda: self.mueve(1), Qt.Key_PageUp: lambda: self.mueve(-1), Qt.Key_Down: lambda: self.mueve(1), Qt.Key_Up: lambda: self.mueve(-1),
             Qt.Key_Right: (lambda: salta(10)) if med else lambda: self.mueve(1), Qt.Key_Left: (lambda: salta(-10)) if med else lambda: self.mueve(-1)}
        if med:
            f[Qt.Key_M] = self.silencio
        else:
            f |= {Qt.Key_Plus: lambda: self.foto.acerca(1.25), Qt.Key_Equal: lambda: self.foto.acerca(1.25), Qt.Key_Minus: lambda: self.foto.acerca(.8), Qt.Key_0: lambda: self.foto.fija(0), Qt.Key_1: lambda: self.foto.fija(1), Qt.Key_R: lambda: self.foto.gira(-90 if e.modifiers() & Qt.ShiftModifier else 90), Qt.Key_P: self.pase}
        if k in f:
            f[k]()
        else:
            super().keyPressEvent(e)
