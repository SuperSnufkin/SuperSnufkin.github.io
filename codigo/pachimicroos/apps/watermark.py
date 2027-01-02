"""Watermark: firma tus fotos con texto, imagen o QR, de una en una o por lotes."""
import os
import time
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QStringListModel, Qt, Signal
from PySide6.QtGui import QColor, QFontDatabase, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QColorDialog, QComboBox, QCompleter, QGridLayout, QInputDialog, QPlainTextEdit, QLineEdit, QPushButton, QSizePolicy, QStackedWidget, QWidget)

from core import bus, foto, theme
from core.paths import data_file
from core.ui import (Ajuste, H, Pagina, Portada, Seg, V, abrir_archivos, btn, cabeza, caja, dim, elegir_carpeta, h2, ib, lab, menu, pri, scroll, sw, tam, tarea, vaciar)

DATOS = data_file("watermark.json")
COLORES = ["#ffffff", "#111111", "#ffb02e", "#3dff7a"]


def carpeta_fotos():
    for n in ("Imágenes", "Pictures"):
        if (Path.home() / n).is_dir():
            return Path.home() / n
    return Path.home()


class Lienzo(QWidget):
    """Vista previa grande. La marca se arrastra; con la rueda crece o se encoge."""
    movida = Signal(float, float)
    rueda = Signal(int)

    def __init__(self, app):
        super().__init__()
        self.a, self.im, self.pm, self.r, self.ag = app, None, None, QRectF(), None
        self.setMinimumHeight(260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)

    def zona(self):
        if not self.im:
            return QRectF()
        s = self.im.size().scaled(self.size(), Qt.KeepAspectRatio)
        return QRectF((self.width() - s.width()) / 2, (self.height() - s.height()) / 2, s.width(), s.height())

    def refrescar(self):
        """La marca se dibuja a la resolución de la pantalla para que se vea como va a quedar."""
        if self.im:
            d, z = self.devicePixelRatioF(), self.zona()
            q = self.im.scaled(max(1, round(z.width() * d)), max(1, round(z.height() * d)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_ARGB32_Premultiplied)
            r = foto.marcar(q, self.a.m) if not self.a.ver.i else QRectF()
            self.r = QRectF(z.x() + r.x() / d, z.y() + r.y() / d, r.width() / d, r.height() / d) if r.width() else QRectF()
            self.pm = QPixmap.fromImage(q)
        self.update()

    def resizeEvent(self, e):
        self.refrescar()

    def paintEvent(self, e):
        if not self.pm or not self.im:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(self.zona(), self.pm, QRectF(self.pm.rect()))
        if self.r.width() and (self.underMouse() or self.ag):
            p.setPen(QPen(QColor("white"), 1.2, Qt.DashLine))
            p.drawRect(self.r.adjusted(-5, -5, 5, 5))

    def mousePressEvent(self, e):
        if self.im and not self.a.ver.i and not self.a.m["mosaico"]:
            self.ag = e.position() - self.r.center() if self.r.contains(e.position()) else QPointF(0, 0)
            self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.ag is not None:
            z, c = self.zona(), e.position() - self.ag
            self.movida.emit(min(1, max(0, (c.x() - z.x()) / z.width())), min(1, max(0, (c.y() - z.y()) / z.height())))
        else:
            self.setCursor(Qt.SizeAllCursor if self.r.contains(e.position()) else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        self.ag = None
        self.a.guarda()
        self.update()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def wheelEvent(self, e):
        self.rueda.emit(1 if e.angleDelta().y() > 0 else -1)


class WatermarkWidget(Pagina):
    def __init__(self):
        super().__init__()
        self.d = {"m": {}, "plantillas": {}, "ext": 0, "cal": 92, "lugar": True, "dir": str(carpeta_fotos() / "Con marca"), **bus.leer_json(DATOS, {})}
        self.m = {**foto.MARCA, "texto": f"© {time.strftime('%Y')}", **self.d["m"]}
        self.fs, self.i, self.ocupado = [], -1, False
        self.setAcceptDrops(True)
        self._arma()
        self.poner_marca(self.m)
        self._tira()

    def _arma(self):
        self.pla = QComboBox()
        self.pla.setMinimumWidth(130)
        self.pla.activated.connect(self._plantilla)
        self.pla.setAccessibleName("Plantilla")
        self._plantillas()
        cab = cabeza("watermark", self.pla, btn("Guardar plantilla", None, self._guarda_pla), pri("Añadir fotos", "mas", self.anadir))
        self.ver = Seg(["Con marca", "Original"], lambda _: self.li.refrescar())
        self.li = Lienzo(self)
        self.li.movida.connect(self._libre)
        self.li.rueda.connect(lambda k: self.a_t.s.setValue(self.a_t.s.value() + k * 3))
        self.vac = caja(V(None, lab("Suelta aquí tus fotos", "title"), dim("O ábrelas con el botón. Las originales nunca se modifican: las copias firmadas van a su propia carpeta.", wrap=True), H(pri("Añadir fotos", "mas", self.anadir), None), None, g=12, m=(40, 20, 40, 20)), role="card")
        self.pila = QStackedWidget()
        self.pila.addWidget(self.vac)
        self.pila.addWidget(self.li)
        self.nom = dim("", corta=True)
        self.tl = H(g=10, m=(2, 2, 2, 8))
        self.tira = scroll(self.tl, True)
        self.tira.setFixedHeight(104)
        self.tira.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pie = caja(V(H((self.nom, 1), self.ver), self.tira, g=8))
        izq = V((self.pila, 1), self.pie, g=10)
        # panel de ajustes
        self.tipo = Seg(["Texto", "Imagen", "QR"], self._tipo, llena=True)
        self.tx = QPlainTextEdit()
        self.tx.setFixedHeight(58)
        self.tx.setPlaceholderText("Tu firma")
        self.tx.setAccessibleName("Texto de la marca")
        self.tx.textChanged.connect(lambda: self._op("texto", self.tx.toPlainText()))
        self.fam = QComboBox()
        self.fam.setEditable(True)
        self.fam.setInsertPolicy(QComboBox.NoInsert)
        self.fam.setAccessibleName("Letra")
        self.fam.setMinimumWidth(80)
        fs = [f for f in QFontDatabase.families() if not f.startswith(".")]
        self.fam.addItems(fs)
        c = QCompleter(QStringListModel(fs, self), self)
        c.setFilterMode(Qt.MatchContains)
        c.setCaseSensitivity(Qt.CaseInsensitive)
        self.fam.setCompleter(c)
        self.fam.currentTextChanged.connect(lambda t: t in fs and self._op("fam", t))
        self.est = QComboBox()
        self.est.addItems(["Normal", "Negrita", "Cursiva", "Negrita cursiva"])
        self.est.activated.connect(lambda i: (self._op("negrita", i in (1, 3)), self._op("cursiva", i > 1)))
        self.est.setAccessibleName("Estilo")
        self.b_im = btn("Elegir imagen o logotipo", "img", self._imagen)
        self.n_im = dim("PNG con transparencia queda mejor.", wrap=True)
        self.qr = QLineEdit()
        self.qr.setPlaceholderText("https://…")
        self.qr.textChanged.connect(lambda t: self._op("qr", t))
        self.pt = QStackedWidget()
        for w in (caja(V(self.tx, H((self.fam, 3), (self.est, 2)), None)), caja(V(self.b_im, self.n_im, None)), caja(V(self.qr, dim("Un enlace, un correo o cualquier texto.", wrap=True), None))):
            self.pt.addWidget(w)
        self.pt.setFixedHeight(104)
        g = QGridLayout()
        g.setSpacing(5)
        self.pb = []
        for k, n in enumerate(("arriba a la izquierda", "arriba", "arriba a la derecha", "a la izquierda", "al centro", "a la derecha", "abajo a la izquierda", "abajo", "abajo a la derecha")):
            b = QPushButton()
            b.setFixedHeight(28)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(n.capitalize())
            b.setAccessibleName("Poner " + n)
            b.clicked.connect(lambda _=False, k=k: (self._op("libre", None), self._op("pos", k), self._pos()))
            self.pb.append(b)
            g.addWidget(b, k // 3, k % 3)
        mo, self.s_mo = sw("Repetir en mosaico", False, lambda v: (self._op("mosaico", v), self.a_s.setVisible(v)))
        self.a_s = Ajuste("Separación", 0, 200, 60, lambda v: self._op("sep", v), "{:.0f} %", ancho=82, avalor=46)
        self.a_t = Ajuste("Tamaño", 1, 40, 5, lambda v: self._op("tam", v), "{:.1f} %", 10, ancho=82, avalor=46)
        self.a_o = Ajuste("Opacidad", 5, 100, 85, lambda v: self._op("op", v), "{:.0f} %", ancho=82, avalor=46)
        self.a_g = Ajuste("Giro", -90, 90, 0, lambda v: self._op("giro", v), "{:.0f}°", centro=True, ancho=82, avalor=46)
        self.a_m = Ajuste("Margen", 0, 20, 3, lambda v: self._op("margen", v), "{:.1f} %", 10, ancho=82, avalor=46)
        self.cb = []
        fc = H(lab("Color"), None, g=6)
        for k in COLORES + [None]:
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(k or "Otro color…")
            b.setAccessibleName(f"Color {k}" if k else "Otro color")
            b.clicked.connect(lambda _=False, k=k: self._color(k))
            self.cb.append((b, k))
            fc.addWidget(b)
        so, self.s_so = sw("Sombra", True, lambda v: self._op("sombra", v))
        self.ext = QComboBox()
        self.ext.addItems(["Igual que la foto", "JPG", "PNG", "WebP"])
        self.ext.setCurrentIndex(self.d["ext"])
        self.ext.activated.connect(lambda i: self._dato("ext", i))
        self.ext.setMinimumWidth(80)
        cal = Ajuste("Calidad", 40, 100, self.d["cal"], lambda v: self._dato("cal", int(v)), "{:.0f} %", ancho=82, avalor=46)
        lu, _ = sw("Quitar la ubicación de la foto", self.d["lugar"], lambda v: self._dato("lugar", v))
        self.b_d = btn("", "archivos", self._carpeta)
        self.b_ap = pri("Aplicar", "ok", self.aplicar)
        self.b_ap.setMinimumHeight(42)
        pan = V(self.tipo, self.pt, h2("Posición"), g, mo, self.a_s, h2("Aspecto"), self.a_t, self.a_o, self.a_g, self.a_m, fc, so, 2, h2("Guardar como"), self.ext, cal, lu, self.b_d, None, g=9, m=(0, 0, 6, 0))
        der = caja(V((scroll(pan), 1), self.b_ap, g=10, m=(16, 14, 12, 14)), role="card", ancho=322)
        self.setLayout(V(cab, (H((izq, 1), der, g=14), 1), g=8, m=(20, 8, 20, 14)))
        self._rotulo()

    # ------------------------------------------------------------ marca
    def _op(self, k, v):
        if self.m.get(k) == v and k != "libre":
            return
        self.m[k] = v
        if not getattr(self, "_pone", False):
            self.li.refrescar()
            self.guarda()

    def guarda(self):
        self.d["m"] = self.m
        bus.guardar_json(DATOS, self.d)

    def _dato(self, k, v):
        self.d[k] = v
        self.guarda()

    def poner_marca(self, m):
        """Carga todos los controles con una marca guardada."""
        self._pone = True
        self.m = m = {**foto.MARCA, **m}
        self.tipo.poner(m["tipo"])
        self.pt.setCurrentIndex(m["tipo"])
        self.tx.setPlainText(m["texto"])
        self.fam.setCurrentText(m["fam"])
        self.est.setCurrentIndex(m["negrita"] + 2 * m["cursiva"])
        self.qr.setText(m["qr"])
        for a, k in ((self.a_t, "tam"), (self.a_o, "op"), (self.a_g, "giro"), (self.a_m, "margen"), (self.a_s, "sep")):
            a.poner(m[k])
        self.s_mo.setChecked(m["mosaico"])
        self.s_so.setChecked(m["sombra"])
        self.a_s.setVisible(m["mosaico"])
        self.n_im.setText(os.path.basename(m["imagen"]) or "PNG con transparencia queda mejor.")
        self._pone = False
        self._pos()
        self._colores()
        self.li.refrescar()

    def _tipo(self, i):
        self.pt.setCurrentIndex(i)
        self._op("tipo", i)

    def _pos(self):
        t = theme.current()
        for k, b in enumerate(self.pb):
            on = k == self.m["pos"] and not self.m["libre"]
            b.setChecked(on)
            b.setStyleSheet(f"QPushButton {{ background: {t['ac' if on else 'up']}; border: 0; border-radius: 5px; min-height: 0; padding: 0; }} QPushButton:hover {{ background: {t['ac' if on else 'up2']}; }}")

    def _libre(self, x, y):
        self.m["libre"] = [x, y]
        self._pos()
        self.li.refrescar()

    def _color(self, k):
        if k is None:
            c = QColorDialog.getColor(QColor(self.m["color"]), self, "Color de la marca")
            if not c.isValid():
                return
            k = c.name()
        self._op("color", k)
        self._colores()

    def _colores(self):
        t = theme.current()
        for b, k in self.cb:
            c = k or (self.m["color"] if self.m["color"] not in COLORES else None)
            on = self.m["color"] == c
            f = c or "qconicalgradient(cx:.5,cy:.5,angle:0,stop:0 #f44,stop:.33 #4f4,stop:.66 #48f,stop:1 #f44)"
            b.setStyleSheet(f"QPushButton {{ background: {f}; border: 2px solid {t['ac'] if on else t['line']}; border-radius: 12px; min-height: 0; min-width: 0; padding: 0; }}")

    def _imagen(self):
        f = abrir_archivos(self, "Elegir imagen", carpeta_fotos(), foto.FILTRO + ";;SVG (*.svg)", False)
        if f:
            self.n_im.setText(os.path.basename(f))
            self._op("imagen", f)

    # ------------------------------------------------------------ plantillas
    def _plantillas(self):
        self.pla.clear()
        self.pla.addItem("Plantillas")
        self.pla.addItems(self.d["plantillas"])
        if self.d["plantillas"]:
            self.pla.insertSeparator(self.pla.count())
            self.pla.addItem("Borrar una plantilla…")

    def _plantilla(self, i):
        n = self.pla.itemText(i)
        if n in self.d["plantillas"]:
            self.poner_marca(dict(self.d["plantillas"][n]))
            self.guarda()
        elif i == self.pla.count() - 1 and i > 0:
            n, ok = QInputDialog.getItem(self, "Borrar plantilla", "¿Cuál?", list(self.d["plantillas"]), 0, False)
            if ok:
                del self.d["plantillas"][n]
                self.guarda()
            self._plantillas()

    def _guarda_pla(self):
        n, ok = QInputDialog.getText(self, "Guardar plantilla", "Nombre:", text="Mi firma")
        if ok and n.strip():
            self.d["plantillas"][n.strip()] = dict(self.m)
            self.guarda()
            self._plantillas()
            self.pla.setCurrentText(n.strip())
            self.decir(f"Plantilla «{n.strip()}» guardada")

    # ------------------------------------------------------------ fotos
    def anadir(self):
        self.agregar(abrir_archivos(self, "Añadir fotos", self.d.get("de") or carpeta_fotos(), foto.FILTRO))

    def agregar(self, rs):
        nv = []
        for r in rs:
            if os.path.isdir(r):
                nv += sorted(os.path.join(r, n) for n in os.listdir(r) if n.lower().endswith(foto.EXT))
            elif r.lower().endswith(foto.EXT):
                nv.append(r)
        nv = [r for r in nv if r not in self.fs]
        if not nv:
            return
        self._dato("de", os.path.dirname(nv[0]))
        k = len(self.fs)
        self.fs += nv
        self._tira()
        self.elegir(k)

    def elegir(self, i):
        self.i = i
        r = self.fs[i]
        for k, p in enumerate(self.minis):
            p.sel = k == i
            p.update()
        self.tira.ensureWidgetVisible(self.minis[i])

        def ok(x):
            if self.i < len(self.fs) and self.i >= 0 and self.fs[self.i] == r:
                self.li.im = x[0]
                self.li.refrescar()
                self.nom.setText(f"{os.path.basename(r)} · {x[1]['medida'][0]} × {x[1]['medida'][1]} · {tam(os.path.getsize(r))}")
        tarea(lambda: foto.abrir(r, 2400), ok, lambda e: self.decir(f"No se pudo abrir {os.path.basename(r)}: {e}"), self)

    def _tira(self):
        vaciar(self.tl)
        self.minis = []
        for i, r in enumerate(self.fs):
            p = Portada(r, prop=.66, radio=7)
            p.setFixedSize(128, 84)
            p.setCursor(Qt.PointingHandCursor)
            p.setToolTip(r)
            p.clic.connect(lambda i=i: self.elegir(i))
            p.setContextMenuPolicy(Qt.CustomContextMenu)
            p.customContextMenuRequested.connect(lambda q, p=p, i=i: menu(self, ("Quitar de la lista", "x", lambda: self._quita(i)), ("Quitar todas", "basura", self._vacia), ("Abrir en Darkroom", "darkroom", lambda: bus.abrir("darkroom", "abrir_ruta", self.fs[i]))).exec(p.mapToGlobal(q)))
            tarea(lambda r=r: foto.abrir(r, 256)[0], lambda im, p=p: p.poner(pm=QPixmap.fromImage(im)), None, p)
            self.minis.append(p)
            self.tl.addWidget(p)
        if self.fs:
            self.tl.addWidget(ib("mas", "Añadir fotos", self.anadir, "sec", 44))
        self.tl.addStretch(1)
        self.pila.setCurrentIndex(1 if self.fs else 0)
        self.pie.setVisible(bool(self.fs))
        self._rotulo()

    def _quita(self, i):
        self.fs.pop(i)
        self._tira()
        if self.fs:
            self.elegir(min(i, len(self.fs) - 1))

    def _vacia(self):
        self.fs = []
        self._tira()

    def _rotulo(self):
        n = len(self.fs)
        self.b_ap.setText(f"Aplicar a {n} foto{'s' if n != 1 else ''}" if n else "Aplicar")
        self.b_ap.setEnabled(n > 0)
        d = self.d["dir"].replace(str(Path.home()), "~")
        self.b_d.setText(d if len(d) < 30 else "…" + d[-28:])
        self.b_d.setToolTip("Carpeta donde se guardan: " + self.d["dir"])
        self.decir(f"{n} foto{'s' if n != 1 else ''} · se guardan en {d}")

    def _carpeta(self):
        c = elegir_carpeta(self, "Guardar en", self.d["dir"] if os.path.isdir(self.d["dir"]) else carpeta_fotos())
        if c:
            self._dato("dir", c)
            self._rotulo()

    def aplicar(self):
        if self.ocupado:
            self.ocupado = False  # segundo clic: cancela
            return
        self.ocupado, fs, m, d = True, list(self.fs), dict(self.m), dict(self.d)
        self.b_ap.setText("Cancelar")
        self.b_ap.tono("sec")
        t0 = time.time()

        def f():
            os.makedirs(d["dir"], exist_ok=True)
            hechas, mal = [], []
            for k, r in enumerate(fs):
                if not self.ocupado:
                    break
                self.estado.emit(f"Firmando {k + 1} de {len(fs)}: {os.path.basename(r)}")
                try:
                    q, dt = foto.abrir(r)
                    q = q.convertToFormat(QImage.Format_ARGB32_Premultiplied)
                    foto.marcar(q, m)
                    e = [os.path.splitext(r)[1].lower(), ".jpg", ".png", ".webp"][d["ext"]]
                    b = os.path.join(d["dir"], os.path.splitext(os.path.basename(r))[0])
                    s, n = b + e, 2
                    while os.path.exists(s):
                        s, n = f"{b} ({n}){e}", n + 1
                    foto.guardar(q, s, dt, d["cal"], d["lugar"])
                    hechas.append(s)
                except Exception as x:
                    mal.append((r, x))
            return hechas, mal

        def fin(x):
            self.ocupado = False
            self.b_ap.tono("pri")
            self._rotulo()
            h, mal = x
            self.decir(f"{len(h)} fotos firmadas en {time.time() - t0:.1f} s · {self.d['dir']}" + (f" · {len(mal)} no se pudieron abrir" if mal else ""))
            self.hechas = h
            if h:
                bus.reciente("archivos", "Fotos con marca", "abrir_ruta", h[0])
        tarea(f, fin, lambda e: fin(([], [(None, e)])), self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.agregar([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def closeEvent(self, e):
        self.ocupado = False
        super().closeEvent(e)
