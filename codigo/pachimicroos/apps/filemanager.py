"""Archivos: pestañas, cuadrícula y lista, doble panel, etiquetas, papelera, discos y vista previa."""
import os
import re
import shutil
import time
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QEvent, QFileSystemWatcher, QItemSelection, QItemSelectionModel, QMimeData, QModelIndex, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPixmap, QPolygonF
from PySide6.QtWidgets import QAbstractItemView, QApplication, QCheckBox, QColorDialog, QDialog, QHeaderView, QInputDialog, QLabel, QLineEdit, QListView, QMessageBox, QPlainTextEdit, QStackedWidget, QStyle, QStyledItemDelegate, QTreeView, QWidget

from core import archivos as A
from core import bus, theme
from core.paths import data_file
from core.ui import DIAS, MESES, Buscar, Fila, H, Icono, Pagina, Seg, V, btn, cabeza, caja, confirma, dim, falla, h2, ib, lab, menu, mmss, pri, scroll, tam, tarea, vaciar
from core.visor import Visor

CONF = data_file("archivos.json")
HOME = os.path.expanduser("~")
RUTA, MINI = Qt.UserRole, Qt.UserRole + 1
COL_TIPO = {"img": "#ffb0a8", "raw": "#ffb0a8", "lienzo": "#f5b7e0", "aud": "#ffd76a", "vid": "#c49bff", "lec": "#ff8a7a", "edi": "#8fb8ff", "cod": "#8fd3ff", "comp": "#d6dadf", "rom": "#a3e69a", "otro": "#b9c4bd"}
XDG = {"Escritorio": "DESKTOP", "Documentos": "DOCUMENTS", "Imágenes": "PICTURES", "Música": "MUSIC", "Videos": "VIDEOS", "Descargas": "DOWNLOAD"}
ICO = {"Escritorio": "inicio", "Documentos": "editor", "Imágenes": "darkroom", "Música": "musica", "Videos": "video", "Descargas": "baja"}


def carpetas():
    """Escritorio, Documentos… con el nombre que tengan en este sistema."""
    d = {}
    try:
        with open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or HOME + "/.config", "user-dirs.dirs"), encoding="utf-8") as f:
            d = dict(re.findall(r'^XDG_(\w+)_DIR="(.*)"', f.read(), re.M))
    except OSError:
        pass
    o = []
    for n, k in XDG.items():
        for r in (d.get(k, "").replace("$HOME", HOME), os.path.join(HOME, n), os.path.join(HOME, n.replace("Videos", "Vídeos")), os.path.join(HOME, k.title().replace("Download", "Downloads"))):
            if r and os.path.isdir(r) and os.path.realpath(r) != os.path.realpath(HOME):
                o.append((n, r))
                break
    return o


def cuando(t):
    a, h = time.localtime(t), time.localtime()
    if a[:3] == h[:3]:
        return f"hoy {a.tm_hour}:{a.tm_min:02}"
    if 0 < time.time() - t < 6 * 86400:
        return f"{DIAS[a.tm_wday].lower()} {a.tm_hour}:{a.tm_min:02}"
    return f"{a.tm_mday} {MESES[a.tm_mon - 1][:3].lower()} {a.tm_year}"


class Cosa:
    """Un archivo o carpeta de la lista."""
    __slots__ = ("r", "n", "d", "z", "t", "c", "k", "extra")

    def __init__(self, r, n=None, extra=None):
        self.r, self.n, self.k, self.extra = r, n or os.path.basename(r), None, extra
        try:
            s = os.stat(r)
            self.d, self.z, self.t = os.path.isdir(r), s.st_size, s.st_mtime
        except OSError:  # enlace roto
            self.d, self.z, self.t = False, 0, 0
        self.c = A.clase(r, self.d)


def natural(t):
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", t.lower()) if p]


class Modelo(QAbstractTableModel):
    TIT = ("Nombre", "Tamaño", "Tipo", "Cambiado")
    suelta = Signal(list, str, object)

    def __init__(self, app):
        super().__init__(app)
        self.app, self.l, self.todo, self.fil, self.mini, self.pide = app, [], [], "", {}, set()

    def rowCount(self, p=QModelIndex()):
        return 0 if p.isValid() else len(self.l)

    def columnCount(self, p=QModelIndex()):
        return 4

    def headerData(self, s, o, rol=Qt.DisplayRole):
        return self.TIT[s] if o == Qt.Horizontal and rol == Qt.DisplayRole else None

    def data(self, i, rol=Qt.DisplayRole):
        if not i.isValid() or i.row() >= len(self.l):
            return None
        x, c = self.l[i.row()], i.column()
        if rol in (Qt.DisplayRole, Qt.EditRole):
            return (x.n, ("" if x.k is None else f"{x.k}") if x.d else tam(x.z), A.tipo(x.r, x.d), x.extra or (cuando(x.t) if x.t else "enlace roto"))[c]
        if rol == RUTA:
            return x
        if rol == MINI:
            return self.mini_de(x)
        if rol == Qt.ToolTipRole:
            return x.r if x.n != os.path.basename(x.r) or len(x.n) > 20 else None
        if rol == Qt.TextAlignmentRole and c == 1:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    def setData(self, i, v, rol=Qt.EditRole):
        x = self.l[i.row()]
        return self.app.renombra(x.r, v.strip()) if v.strip() and v != x.n else False

    def flags(self, i):
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsDragEnabled
        if i.isValid() and i.column() == 0:
            f |= Qt.ItemIsEditable
        return f | Qt.ItemIsDropEnabled if not i.isValid() or self.l[i.row()].d else f

    def mimeTypes(self):
        return ["text/uri-list"]

    def mimeData(self, ix):
        m = QMimeData()
        m.setUrls([QUrl.fromLocalFile(self.l[r].r) for r in sorted({i.row() for i in ix})])
        return m

    def supportedDragActions(self):
        return Qt.CopyAction | Qt.MoveAction

    def supportedDropActions(self):
        return Qt.CopyAction | Qt.MoveAction

    def mini_de(self, x):
        """Miniatura si ya está; si no, la pide y avisa al terminar."""
        if x.d:
            if x.k is None and x.r not in self.pide:
                self.pide.add(x.r)
                x.k = ""

                def cuenta():
                    try:
                        return sum(1 for y in os.scandir(x.r) if self.app.conf["ocultos"] or not y.name.startswith("."))
                    except OSError:
                        return None
                tarea(cuenta, lambda n: self._llega(x, k=f"{n} elementos" if n != 1 else "1 elemento" if n is not None else "sin permiso"), None, self)
            return None
        k = (x.r, x.t)
        if k in self.mini:
            return self.mini[k]
        if x.c in ("img", "raw", "lienzo", "aud", "lec") and k not in self.pide and x.z < 400e6:
            self.pide.add(k)
            tarea(lambda: A.mini(x.r), lambda im: self._llega(x, im), None, self)
        elif x.c == "vid" and k not in self.pide:
            self.pide.add(k)
            self.app.cuadros.pedir(x.r, lambda pm, d: self._llega(x, pm))
        return None

    def _llega(self, x, im=None, k=None):
        if k:
            x.k = k
        elif im is not None:
            self.mini[(x.r, x.t)] = im if isinstance(im, QPixmap) else QPixmap.fromImage(im)
            while len(self.mini) > 1500:
                self.mini.pop(next(iter(self.mini)))
        try:
            i = self.l.index(x)
        except ValueError:
            return
        self.dataChanged.emit(self.index(i, 0), self.index(i, 3))

    def poner(self, l, orden, baja, fijo=False):
        self.beginResetModel()
        self.todo, self.pide = l, set()
        self._orden(orden, baja, fijo)
        self.endResetModel()

    def _orden(self, o, baja, fijo):
        l = [x for x in self.todo if not self.fil or all(p in x.n.lower() for p in self.fil.lower().split())]
        if not fijo:
            l.sort(key=lambda x: natural(x.n))
            if o:
                l.sort(key=[None, lambda x: x.z, lambda x: A.tipo(x.r, x.d), lambda x: -x.t][o])
            if baja:
                l.reverse()
            l.sort(key=lambda x: not x.d)
        self.l = l


def dibuja_icono(p, r, x, conf, et=True):
    """Carpeta de color o papel con su extensión, centrado en r."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    z = min(r.width() * .8, r.height())
    if x.d:
        w, h = z * 1.15, z * .8
        q = QRectF(r.center().x() - w / 2 + .5, r.center().y() - h / 2 + .5, w, h)
        c = QColor(conf["colores"].get(x.r) or theme.current()["ac"])
        f = QPainterPath()
        k = w * .05
        f.addRoundedRect(QRectF(q.x(), q.y(), w, h), k, k)
        os_ = QColor(c).darker(260 if c.lightness() > 90 else 180)
        s = QPainterPath()
        s.addRoundedRect(QRectF(q.x(), q.y(), w * .46, h * .4), k, k)
        s.addRoundedRect(QRectF(q.x(), q.y() + h * .16, w, h * .5), k, k)
        p.fillPath(s.simplified(), os_)
        b = QPainterPath()
        b.addRoundedRect(QRectF(q.x(), q.y() + h * .32, w, h * .68), k, k)
        p.fillPath(b, c)
    else:
        w, h = z * .72, z * .94
        q = QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h)
        d = w * .34
        p.setBrush(theme.color("up2"))
        p.drawPolygon(QPolygonF([q.topLeft(), QPointF(q.right() - d, q.y()), QPointF(q.right(), q.y() + d), q.bottomRight(), q.bottomLeft()]))
        p.setBrush(theme.color("dim"))
        p.drawPolygon(QPolygonF([QPointF(q.right() - d, q.y()), QPointF(q.right() - d, q.y() + d), QPointF(q.right(), q.y() + d)]))
        e = A.ext(x.n)[1:].upper()[:5]
        if e and z > 30:
            t = QRectF(q.x(), q.y() + h * .58, w, h * .24)
            p.setBrush(QColor(COL_TIPO[x.c]))
            p.drawRect(t)
            g = QFont(theme.family())
            g.setBold(True)
            g.setPixelSize(max(7, int(h * (.17 if len(e) < 5 else .14))))
            p.setFont(g)
            p.setPen(QColor("#141414"))
            p.drawText(t, Qt.AlignCenter, e)
        elif e:
            p.fillRect(QRectF(q.x(), q.y() + h * .56, w, h * .26), QColor(COL_TIPO[x.c]))
    if et and os.path.islink(x.r):
        p.setBrush(theme.color("bg"))
        p.drawEllipse(QRectF(r.center().x() + z * .2, r.center().y() + z * .2, z * .28, z * .28))
        from core import icons
        icons.icon("enlace", theme.current()["ink"]).paint(p, QRect(int(r.center().x() + z * .24), int(r.center().y() + z * .24), int(z * .2), int(z * .2)))
    p.restore()


class Dibujo(QStyledItemDelegate):
    """Pinta la cuadrícula y la primera columna de la lista."""

    def __init__(self, panel, lista):
        super().__init__(panel)
        self.p, self.lista = panel, lista

    def sizeHint(self, o, i):
        if self.lista:
            return QSize(10, theme.font_size() + 19)
        z = self.p.app.conf["zoom"]
        return QSize(z + 38, z + QFontMetrics(self.p.cua.font()).lineSpacing() * 3 + 16)

    def _imagen(self, p, r, pm):
        d = p.device().devicePixelRatioF()
        q = pm.size().scaled(r.size().toSize(), Qt.KeepAspectRatio)
        if pm.width() < q.width():
            q = pm.size()
        k = QRectF(0, 0, q.width(), q.height())
        k.moveCenter(r.center())
        g = pm.scaled(int(q.width() * d), int(q.height() * d), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        c = QPainterPath()
        c.addRoundedRect(k, 5, 5)
        p.setClipPath(c)
        p.drawPixmap(k, g, QRectF(g.rect()))
        p.restore()

    def paint(self, p, o, i):
        x = i.data(RUTA)
        if x is None:
            return
        sel, en = bool(o.state & QStyle.State_Selected), bool(o.state & QStyle.State_MouseOver)
        cor = self.p.app.corte and x.r in self.p.app.corte
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        if cor:
            p.setOpacity(.45)
        ets = [self.p.app.et.d[t][0] for t in self.p.app.et.de(x.r)]
        if self.lista:
            r = QRectF(o.rect)
            if sel or en:
                p.fillRect(r, theme.color("up" if sel else "pan"))
            f = QFont(o.font)
            p.setFont(f)
            if i.column():
                p.setPen(theme.color("dim"))
                p.drawText(r.adjusted(8, 0, -10, 0), int(Qt.AlignVCenter | (Qt.AlignRight if i.column() == 1 else Qt.AlignLeft)), o.fontMetrics.elidedText(str(i.data() or ""), Qt.ElideRight, int(r.width()) - 18))
            else:
                k = QRectF(r.x() + 8, r.y() + 4, r.height() - 4, r.height() - 8)
                pm = i.data(MINI)
                self._imagen(p, k, pm) if pm else dibuja_icono(p, k, x, self.p.app.conf, False)
                p.setPen(theme.color("ac" if sel else "ink"))
                w = int(r.width() - k.width() - 30 - 12 * len(ets))
                t = o.fontMetrics.elidedText(x.n, Qt.ElideMiddle, w)
                p.drawText(QRectF(k.right() + 10, r.y(), w + 4, r.height()), Qt.AlignVCenter, t)
                self._puntos(p, ets, k.right() + 18 + o.fontMetrics.horizontalAdvance(t), r.center().y() - 4)
        else:
            z = self.p.app.conf["zoom"]
            r = QRectF(o.rect).adjusted(3, 3, -3, -3)
            if sel or en:
                p.setPen(theme.color("ac") if sel else Qt.NoPen)
                p.setBrush(theme.color("up" if sel else "pan"))
                p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), 10, 10)
            k = QRectF(r.center().x() - z * .6, r.y() + 10, z * 1.2, z * .86)
            k = k.intersected(r.adjusted(8, 0, -8, 0))
            pm = i.data(MINI)
            self._imagen(p, k, pm) if pm else dibuja_icono(p, k, x, self.p.app.conf)
            f = QFont(o.font)
            p.setFont(f)
            m = QFontMetrics(f)
            a = int(r.width()) - 12
            p.setPen(theme.color("ac" if sel else "ink"))
            ls = self._lineas(x.n, m, a)
            y = k.bottom() + 8
            for l in ls:
                p.drawText(QRectF(r.x(), y, r.width(), m.lineSpacing()), Qt.AlignHCenter, l)
                y += m.lineSpacing()
            if len(ls) == 1:
                g = QFont(f)
                g.setPixelSize(max(9, theme.font_size() - 2))
                p.setFont(g)
                p.setPen(theme.color("dim"))
                p.drawText(QRectF(r.x(), y + 2, r.width(), m.lineSpacing()), Qt.AlignHCenter, x.extra or (x.k or "") if x.d else tam(x.z))
            self._puntos(p, ets, r.right() - 6 - 12 * len(ets), r.y() + 8)
        p.restore()

    @staticmethod
    def _lineas(t, m, a):
        if m.horizontalAdvance(t) <= a:
            return [t]
        k = len(t)
        while k > 1 and m.horizontalAdvance(t[:k]) > a:
            k -= 1
        j = max(t[:k].rfind(c) for c in " -_.")
        k = j + 1 if j > k * .5 else k
        return [t[:k], m.elidedText(t[k:], Qt.ElideMiddle, a)]

    @staticmethod
    def _puntos(p, ets, x, y):
        p.setPen(Qt.NoPen)
        for c in ets:
            p.setBrush(QColor(c))
            p.drawEllipse(QRectF(x, y, 8, 8))
            x += 12

    def createEditor(self, w, o, i):
        e = QLineEdit(w)
        QTimer.singleShot(0, lambda: e.setSelection(0, len(os.path.splitext(i.data(Qt.EditRole))[0]) if not i.data(RUTA).d else 999))
        return e

    def updateEditorGeometry(self, e, o, i):
        r = o.rect
        h = e.sizeHint().height()
        e.setGeometry(QRect(r.x() + (r.height() + 8 if self.lista else 4), r.center().y() - h // 2 if self.lista else r.y() + int(self.p.app.conf["zoom"] * .86) + 14, max(150, r.width() - (r.height() + 10 if self.lista else 8)), h))


class _Vista:
    """Lo común a la cuadrícula y la lista: soltar archivos, clic derecho, entrar."""

    def _prepara(self, panel, lista):
        self.pn = panel
        self.setItemDelegate(Dibujo(panel, lista))
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda p: panel.app.menu_de(panel, self.indexAt(p), self.viewport().mapToGlobal(p)))
        self.doubleClicked.connect(panel.entra)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setMouseTracking(True)
        self.setFrameShape(self.Shape.NoFrame)
        self.viewport().installEventFilter(panel)

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()

    def dragMoveEvent(self, e):
        d = self._donde(e)
        if not e.mimeData().hasUrls() or not d or any(u.toLocalFile() == d for u in e.mimeData().urls()):
            return e.ignore()
        e.setDropAction(self._accion(e, d))
        e.accept()

    def _donde(self, e):
        i = self.indexAt(e.position().toPoint())
        x = i.data(RUTA) if i.isValid() else None
        return x.r if x and x.d else self.pn.ruta if self.pn.real else None

    @staticmethod
    def _accion(e, d):
        """Como en cualquier escritorio: en el mismo disco mueve, a otro copia; Ctrl copia, Mayús mueve."""
        if e.modifiers() & Qt.ControlModifier:
            return Qt.CopyAction
        if e.modifiers() & Qt.ShiftModifier:
            return Qt.MoveAction
        try:
            return Qt.MoveAction if os.stat(e.mimeData().urls()[0].toLocalFile()).st_dev == os.stat(d).st_dev else Qt.CopyAction
        except OSError:
            return Qt.CopyAction

    def dropEvent(self, e):
        d = self._donde(e)
        rs = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        a = self._accion(e, d) if d else None
        e.setDropAction(Qt.CopyAction)  # el traslado lo hace Archivos, no el origen
        e.accept()
        if rs and d and not (a == Qt.MoveAction and all(os.path.dirname(r) == d for r in rs)):
            QTimer.singleShot(0, lambda: self.pn.app.pasa(rs, d, a == Qt.MoveAction))


class Cuadricula(_Vista, QListView):
    def __init__(self, panel):
        super().__init__()
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Snap)
        self.setResizeMode(QListView.Adjust)
        self.setUniformItemSizes(True)
        self.setLayoutMode(QListView.Batched)
        self.setBatchSize(300)
        self.setSelectionRectVisible(True)
        self._prepara(panel, False)

    def resizeEvent(self, e):
        self.acomoda()
        super().resizeEvent(e)

    def acomoda(self):
        """Reparte el ancho sobrante entre columnas."""
        s = self.itemDelegate().sizeHint(None, None)
        w = self.viewport().width() - 4
        self.setGridSize(QSize(w // max(1, w // s.width()), s.height()))


class Lista(_Vista, QTreeView):
    def __init__(self, panel):
        super().__init__()
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAllColumnsShowFocus(True)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._prepara(panel, True)
        h = self.header()
        h.setSectionsClickable(True)
        h.setSortIndicatorShown(True)
        h.sectionClicked.connect(panel.ordena)
        h.setStretchLastSection(False)

    def setModel(self, m):
        super().setModel(m)
        h = self.header()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for i, w in ((1, 96), (2, 170), (3, 130)):
            h.resizeSection(i, w)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.setColumnHidden(2, self.width() < 640)
        self.setColumnHidden(3, self.width() < 420)


class Panel(QWidget):
    """Una carpeta a la vista, con su historial."""
    activo = Signal()
    cambia = Signal()
    sel = Signal()

    def __init__(self, app, ruta):
        super().__init__()
        self.app, self.ruta, self.atras, self.adel, self.real, self.turno, self.otra = app, "", [], [], True, 0, None
        self.m = Modelo(app)
        self.cua, self.lis = Cuadricula(self), Lista(self)
        self.pila = QStackedWidget()
        for v in (self.cua, self.lis):
            v.setModel(self.m)
            self.pila.addWidget(v)
        self.lis.setSelectionModel(self.cua.selectionModel())
        self.cua.selectionModel().selectionChanged.connect(lambda *_: (self.activo.emit(), self.sel.emit()))
        self.vacio = dim("", wrap=True)
        self.vacio.setAlignment(Qt.AlignCenter)
        self.tit = dim("", corta=True)
        self.tit.hide()
        self.ba = caja(H((dim("Lo que borras espera aquí.", wrap=True), 1), btn("Restaurar", "deshacer", lambda: app.restaura()), btn("Vaciar papelera", "basura", app.vacia_papelera, "peligro"), g=8, m=(14, 8, 10, 8)), "pan")
        self.ba.hide()
        self.setLayout(V(self.tit, self.ba, self.vacio, (self.pila, 1), g=4))
        self.ojo = QFileSystemWatcher(self)
        self.t = QTimer(self, singleShot=True, interval=350)
        self.t.timeout.connect(self.relee)
        self.ojo.directoryChanged.connect(lambda *_: self.t.start())
        self.modo()
        self.ir(ruta, False)

    def eventFilter(self, o, e):
        if e.type() == QEvent.MouseButtonPress:
            self.activo.emit()
            if e.button() in (Qt.BackButton, Qt.ForwardButton):
                self.vuelve() if e.button() == Qt.BackButton else self.avanza()
                return True
            if e.button() == Qt.MiddleButton:
                x = self.vista().indexAt(e.position().toPoint()).data(RUTA)
                if x and x.d:
                    self.app.nueva(x.r, False)
                return True
        if e.type() == QEvent.Wheel and e.modifiers() & Qt.ControlModifier:
            self.app.zoom(8 if e.angleDelta().y() > 0 else -8)
            return True
        return False

    def vista(self):
        return self.pila.currentWidget()

    def modo(self):
        self.pila.setCurrentIndex(self.app.conf["modo"])

    def nombre(self):
        r = self.ruta
        return {"papelera:": "Papelera", "recientes:": "Recientes", HOME: "Carpeta personal", "/": "Sistema"}.get(r) or (r.split(":", 1)[1] if r.startswith("etiqueta:") else f"Buscar «{r.split(':', 2)[1]}»" if r.startswith("buscar:") else os.path.basename(r.rstrip("/")))

    def ir(self, r, hist=True, marca=None):
        r = r if ":" in r.split("/")[0] else os.path.abspath(r)
        self.real = r.startswith("/")
        if self.real and not os.path.isdir(r):
            return self.app.decir(f"Ya no existe {r}")
        if hist and self.ruta and self.ruta != r:
            self.atras.append(self.ruta)
            self.adel.clear()
        self.ruta, self.m.fil = r, ""
        if self.ojo.directories():
            self.ojo.removePaths(self.ojo.directories())
        if self.real:
            self.ojo.addPath(r)
        self.ba.setVisible(r == "papelera:")
        self.cambia.emit()
        self.relee(marca or [], True)

    def relee(self, marca=None, nuevo=False):
        if not nuevo and self.vista().state() == QAbstractItemView.EditingState:
            return self.t.start()  # estás escribiendo un nombre: se relee al terminar
        self.turno += 1
        k, r, oc = self.turno, self.ruta, self.app.conf["ocultos"]
        mar = set(marca if marca is not None else [x.r for x in self.elegidos()])
        v = self.vista().verticalScrollBar().value()

        def lee():
            if r == "papelera:":
                return [Cosa(x["aqui"], os.path.basename(x["de"]), "borrado " + cuando(x["t"])) for x in A.papelera()]
            if r == "recientes:":
                return [Cosa(x) for x in dict.fromkeys(a for y in bus.recientes() for a in y["args"] if isinstance(a, str) and a.startswith("/") and os.path.isfile(a))]
            if r.startswith("etiqueta:"):
                return [Cosa(x) for x in self.app.et.rutas(r.split(":", 1)[1])]
            if r.startswith("buscar:"):
                _, q, d = r.split(":", 2)
                q, o, t = q.lower().split(), [], time.time()
                for a, ds, fs in os.walk(d):
                    ds[:] = [x for x in ds if oc or not x.startswith(".")]
                    o += [Cosa(os.path.join(a, x)) for x in ds + fs if (oc or not x.startswith(".")) and all(p in x.lower() for p in q)]
                    if len(o) > 3000 or self.turno != k or time.time() - t > 40:
                        break
                return o
            return [Cosa(x.path, x.name) for x in os.scandir(r) if oc or not x.name.startswith(".")]

        def ok(l):
            if k != self.turno:
                return
            vie = {(x.r, x.t): x.k for x in self.m.todo}
            for x in l:
                x.k = vie.get((x.r, x.t))
            self.m.poner(l, self.app.conf["orden"], self.app.conf["baja"], r in ("papelera:", "recientes:"))
            self.vacio.setText("" if self.m.l else {"papelera:": "La papelera está vacía.", "recientes:": "Lo que abras con las apps de Pachi aparece aquí."}.get(r, "No hay nada con ese nombre." if r.startswith("buscar:") else "Carpeta vacía."))
            self.vacio.setVisible(not self.m.l)
            if mar:
                self.marca(mar)
            if not nuevo:
                self.vista().verticalScrollBar().setValue(v)
            self.app.pinta_estado()
        if nuevo:
            self.vacio.hide()
        tarea(lee, ok, lambda e: k == self.turno and (self.m.poner([], 0, False), self.vacio.setText("No tienes permiso para ver esta carpeta." if isinstance(e, PermissionError) else str(e)), self.vacio.show()), self)

    def marca(self, rs):
        s = QItemSelection()
        pr = None
        for i, x in enumerate(self.m.l):
            if x.r in rs:
                j = self.m.index(i, 0)
                s.select(j, self.m.index(i, 3))
                pr = pr or j
        self.cua.selectionModel().select(s, QItemSelectionModel.ClearAndSelect)
        if pr:
            self.cua.selectionModel().setCurrentIndex(pr, QItemSelectionModel.NoUpdate)
            self.vista().scrollTo(pr)

    def elegidos(self):
        return [self.m.l[r] for r in sorted({i.row() for i in self.cua.selectionModel().selectedIndexes()}) if r < len(self.m.l)]

    def rutas(self):
        return [x.r for x in self.elegidos()]

    def filtra(self, t):
        self.m.fil = t
        self.m.poner(self.m.todo, self.app.conf["orden"], self.app.conf["baja"], self.ruta in ("papelera:", "recientes:"))
        self.app.pinta_estado()

    def ordena(self, c):
        self.app.ordena(c)

    def entra(self, i=None):
        for x in ([i.data(RUTA)] if i is not None and i.isValid() else self.elegidos())[:12]:
            if self.ruta == "papelera:":
                return self.app.decir("Restáuralo para poder abrirlo")
            if x.d:
                return self.ir(x.r)
            self.app.abre(x.r)

    def vuelve(self):
        if self.atras:
            r, a = self.atras.pop(), self.ruta
            self.adel.append(a)
            self.ir(r, False, [a])

    def avanza(self):
        if self.adel:
            self.atras.append(self.ruta)
            self.ir(self.adel.pop(), False)

    def sube(self):
        if self.real and self.ruta != "/":
            self.ir(os.path.dirname(self.ruta), True, [self.ruta])
        elif self.ruta.startswith("buscar:"):
            self.ir(self.ruta.split(":", 2)[2])


class FileManagerWidget(Pagina):
    va = Signal(float)

    def __init__(self, *_, **__):
        super().__init__()
        self.conf = {"modo": 0, "zoom": 92, "orden": 0, "baja": False, "ocultos": False, "info": True, "doble": False, "colores": {}, "marcas": [], "pest": [], **bus.leer_json(CONF, {})}
        self.et, self.corte, self.desh, self.pes, self.i, self.pan, self.trab, self.alto = A.Etiquetas(), set(), [], [], 0, None, False, [False]
        self._cua = None
        self._arma()
        for r in [r for r in self.conf["pest"] if os.path.isdir(r)] or [dict(carpetas()).get("Escritorio", HOME)]:
            self.nueva(r, False)
        self.ver(0)
        self.va.connect(lambda f: self.decir(f"{self.que} {f * 100:.0f} %"))
        self.td = QTimer(self, interval=4000)
        self.td.timeout.connect(self._discos)
        self.td.start()
        self._lado()
        self._discos()

    @property
    def cuadros(self):
        """Quien saca un cuadro de cada video; se crea solo si hay videos."""
        if self._cua is None:
            from apps.video import Miniaturas
            self._cua = Miniaturas(self)
        return self._cua

    # ------------------------------------------------------------ interfaz
    def _arma(self):
        self.l_p = H(g=4)
        self.b_a, self.b_d, self.b_s = ib("izq", "Atrás (Alt+←)", lambda: self.pan.vuelve()), ib("der", "Adelante (Alt+→)", lambda: self.pan.avanza()), ib("arriba", "Subir (Alt+↑)", lambda: self.pan.sube())
        self.mig = H(g=0, m=(8, 0, 8, 0))
        self.ruta = QLineEdit()
        self.ruta.setAccessibleName("Ruta")
        self.ruta.returnPressed.connect(self._escrita)
        self.ruta.editingFinished.connect(lambda: self.p_r.setCurrentIndex(0))
        self.p_r = QStackedWidget()
        m = caja(self.mig, "up")
        m.setStyleSheet('QFrame[fondo="up"] { border-radius: 8px; }')
        m.mousePressEvent = lambda e: self.escribe_ruta()
        m.setCursor(Qt.IBeamCursor)
        self.p_r.addWidget(m)
        self.p_r.addWidget(self.ruta)
        self.p_r.setFixedHeight(38)
        self.cb = Buscar("Buscar aquí", lambda *_: self.pan.filtra(self.cb.text()), self._busca)
        self.cb.setToolTip("Escribe para filtrar; Intro busca también en las subcarpetas")
        self.cb.setMinimumWidth(120)
        self.cb.setMaximumWidth(200)
        self.b_m = [ib("cuad", "Cuadrícula (Ctrl+1)", lambda: self.modo(0)), ib("lista", "Lista (Ctrl+2)", lambda: self.modo(1)), ib("dividir", "Doble panel (F3)", self.doble)]
        self.b_o = btn("Nombre", "abajo", None)
        self.b_o.clicked.connect(lambda: self._m_orden().exec(self.b_o.mapToGlobal(self.b_o.rect().bottomLeft())))
        b_n = pri("Nueva", "mas", lambda: menu(self, ("Carpeta", "archivos", self.carpeta_nueva, None, "Ctrl+Shift+N"), ("Archivo de texto", "editor", self.texto_nuevo), ("Desde el portapapeles", "copiar", self.pega_contenido)).exec(b_n.mapToGlobal(b_n.rect().bottomLeft())))
        self.b_u, self.b_h = ib("deshacer", "Deshacer (Ctrl+Z)", self.deshacer), ib("ojo", "Mostrar ocultos (Ctrl+H)", self.ocultos)
        self.b_i = ib("acerca", "Panel de detalles (F11)", self.info)
        self.l_l, self.l_disc, self.l_i = V(g=1), V(g=1), V(g=8)
        self.lado = caja(V((scroll(V(self.l_l, self.l_disc, None, m=(0, 0, 4, 0))), 1), m=(10, 8, 4, 8)), "pan", 232)
        self.der = caja(V((scroll(V(self.l_i, None, m=(0, 0, 4, 0))), 1), m=(14, 14, 8, 12)), "pan", 258)
        self.cen = QStackedWidget()
        self.b_x = btn("Cancelar", "x", lambda: self.alto.__setitem__(0, True), "ghost")
        self.b_x.hide()
        self.exp = QWidget()
        self.exp.setLayout(V(V(cabeza("archivos", self.b_x, self.b_u, self.b_h, self.b_i, btn("Abrir terminal aquí", "terminal", lambda: bus.abrir("terminal", "abrir_en", self.pan.ruta if self.pan.real else HOME))), H(self.l_p, ib("mas", "Pestaña nueva (Ctrl+T)", lambda: self.nueva(self.pan.ruta), d=32), None, g=4),
                           H(self.b_a, self.b_d, self.b_s, (self.p_r, 1), self.cb, *self.b_m, self.b_o, b_n, g=5), g=8, m=(20, 8, 20, 0)), (H(self.lado, (self.cen, 1), self.der), 1), g=12))
        self.todo = QStackedWidget()
        self.todo.addWidget(self.exp)
        self.vis = Visor(self._mini_para)
        self.vis.cerrado.connect(self._cierra_visor)
        self.vis.cambia.connect(lambda r: self.pan.marca([r]))
        self.todo.addWidget(self.vis)
        self.setLayout(V(self.todo))

    def _mini_para(self, r, avisa):
        """Miniatura para la tira del visor: la de la cuadrícula o una nueva."""
        pm = next((v for (q, _), v in self.pan.m.mini.items() if q == r), None)
        if pm is not None:
            avisa(pm)
        elif A.clase(r, False) == "vid":
            self.cuadros.pedir(r, lambda pm, d: avisa(pm))
        else:
            tarea(lambda: A.mini(r), lambda im: avisa(im and QPixmap.fromImage(im)), None, self)

    def mira(self, r):
        """Ve el archivo aquí mismo; las flechas pasan a los demás que se pueden ver."""
        VE = ("img", "raw", "lienzo", "aud", "vid")
        c = A.clase(r, False)
        l = [x.r for x in self.pan.m.l if not x.d and x.c in VE] if c in VE else [x.r for x in self.pan.m.l if not x.d]
        self.todo.setCurrentWidget(self.vis)
        self.vis.abrir(l if r in l else [r], r)

    def _cierra_visor(self):
        self.todo.setCurrentWidget(self.exp)
        self.pan.vista().setFocus()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._ancho()

    def _ancho(self):
        self.lado.setVisible(self.width() > 720)
        self.der.setVisible(self.conf["info"] and self.width() > 880)
        self.b_o.setVisible(self.width() > 860)
        if self.pan and (self.width() < 860) != getattr(self, "_est", False):
            self._est = self.width() < 860
            self._cambio(self.pan)

    # ------------------------------------------------------------ pestañas
    def nueva(self, r=None, ver=True):
        w = QWidget()
        a, b = Panel(self, r or HOME), None
        w.setLayout(H((a, 1), g=10, m=(8, 8, 8, 8)))
        self.pes.append(dict(w=w, a=a, b=b, act=a))
        self.cen.addWidget(w)
        self._liga(a, self.pes[-1])
        if self.conf["doble"]:
            self._doble(self.pes[-1])
        self.ver(len(self.pes) - 1) if ver else self._pestanas()

    def _liga(self, p, t):
        p.activo.connect(lambda: self._activa(t, p))
        p.cambia.connect(lambda: self._cambio(p))
        p.sel.connect(lambda: p is self.pan and self.pinta_estado())

    def _activa(self, t, p):
        if t["act"] is not p or self.pan is not p:
            t["act"] = self.pan = p
            self._cambio(p)
            self.pinta_estado()

    def _doble(self, t):
        t["b"] = Panel(self, t["a"].ruta)
        t["w"].layout().addWidget(t["b"], 1)
        self._liga(t["b"], t)
        for p in (t["a"], t["b"]):
            p.tit.show()

    def doble(self):
        self.conf["doble"] = not self.conf["doble"]
        for t in self.pes:
            if self.conf["doble"] and not t["b"]:
                self._doble(t)
            elif not self.conf["doble"] and t["b"]:
                if t["act"] is t["b"]:
                    t["a"].ir(t["b"].ruta)
                t["b"].hide()
                t["b"].deleteLater()
                t["b"], t["act"] = None, t["a"]
                t["a"].tit.hide()
        self.ver(self.i)

    def ver(self, i):
        self.i = max(0, min(i, len(self.pes) - 1))
        t = self.pes[self.i]
        self.pan = t["act"]
        self.cen.setCurrentWidget(t["w"])
        self._cambio(self.pan)
        self.pinta_estado()
        self.pan.vista().setFocus()

    def cerrar(self, i):
        if len(self.pes) == 1:
            return self.pan.ir(HOME)
        t = self.pes.pop(i)
        self.cen.removeWidget(t["w"])
        t["w"].deleteLater()
        self.ver(self.i - (i < self.i))

    def _pestanas(self):
        vaciar(self.l_p)
        for i, t in enumerate(self.pes):
            x = ib("x", "Cerrar (Ctrl+W)", lambda i=i: self.cerrar(i), d=24, z=12)
            f = Fila(lab(t["act"].nombre()[:22], "ac" if i == self.i else "dim"), x, m=(14, 4, 6, 4), g=6, sel=i == self.i, alto=34)
            f.clic.connect(lambda i=i: self.ver(i))
            f.menu.connect(lambda p, i=i: menu(self, ("Duplicar", "copiar", lambda: self.nueva(self.pes[i]["act"].ruta)), ("Cerrar las demás", "x", lambda: [self.cerrar(j) for j in range(len(self.pes) - 1, -1, -1) if j != i])).exec(p))
            self.l_p.addWidget(f)

    def atajo(self, k):
        if k == "Ctrl+T":
            self.nueva(self.pan.ruta)
        elif k == "Ctrl+W":
            if len(self.pes) == 1:
                return False
            self.cerrar(self.i)
        elif k in ("Ctrl+Tab", "Ctrl+Shift+Tab"):
            if len(self.pes) == 1:
                return False
            self.ver((self.i + (1 if k == "Ctrl+Tab" else -1)) % len(self.pes))
        else:
            return False
        return True

    def _cambio(self, p):
        """La carpeta activa cambió: ruta, botones y barra lateral."""
        self._pestanas()
        for t in self.pes:
            for q in (t["a"], t["b"]):
                if q and t["b"]:
                    q.tit.setText(("● " if q is self.pan else "○ ") + q.nombre())
        if p is not self.pan:
            return
        self.cb.blockSignals(True)
        self.cb.setText("" if not p.ruta.startswith("buscar:") else p.ruta.split(":", 2)[1]) if hasattr(self.cb, "setText") else None
        self.cb.blockSignals(False)
        vaciar(self.mig)
        ps = []
        if p.real:
            r = p.ruta
            if r == HOME or r.startswith(HOME + "/"):
                ps.append(("Carpeta personal", HOME))
                b, q = HOME, r[len(HOME):]
            else:
                ps.append(("Sistema", "/"))
                b, q = "", r
            for x in q.strip("/").split("/"):
                if x:
                    b += "/" + x
                    ps.append((x, b))
        else:
            ps.append((p.nombre(), p.ruta))
        if len(ps) > 1 and self.width() < 860:
            ps = ps[-1:]
        if len(ps) > 4:
            ps = [ps[0], ("…", ps[-4][1]), *ps[-3:]]
        for i, (n, r) in enumerate(ps):
            b = btn(n if len(n) < 26 else n[:24] + "…", None, lambda r=r: self.pan.ir(r), "ghost", r)
            b.setMinimumWidth(1)
            b.setFixedHeight(28)
            b.setStyleSheet("padding: 0 6px; min-height: 26px;")
            self.mig.addWidget(b)
            if i < len(ps) - 1:
                self.mig.addWidget(dim("/"))
        self.mig.addStretch()
        self.b_a.setEnabled(bool(p.atras))
        self.b_d.setEnabled(bool(p.adel))
        self.b_s.setEnabled(p.real and p.ruta != "/" or p.ruta.startswith("buscar:"))
        for i, b in enumerate(self.b_m):
            self._kind(b, i == self.conf["modo"] if i < 2 else self.conf["doble"])
        self.b_o.setText(("Nombre", "Tamaño", "Tipo", "Cambiado")[self.conf["orden"]])
        self._lado()

    @staticmethod
    def _kind(b, on):
        from core.ui import repolish
        b.setProperty("kind", "pri" if on else "")
        b._col = "on" if on else None
        b._pintar_icono()
        repolish(b)

    def escribe_ruta(self):
        self.ruta.setText(self.pan.ruta if self.pan.real else HOME)
        self.p_r.setCurrentIndex(1)
        self.ruta.setFocus()
        self.ruta.selectAll()

    def _escrita(self):
        r = os.path.expanduser(self.ruta.text().strip().removeprefix("file://"))
        self.p_r.setCurrentIndex(0)
        self.abrir_ruta(r) if os.path.exists(r) else self.decir(f"No existe {r}")
        self.pan.vista().setFocus()

    def _busca(self, *_):
        t = self.cb.text().strip().replace(":", " ")
        if t:
            d = self.pan.ruta if self.pan.real else self.pan.ruta.split(":", 2)[2] if self.pan.ruta.startswith("buscar:") else HOME
            self.pan.ir(f"buscar:{t}:{d}")

    def abrir_ruta(self, r):
        """Muestra una carpeta, o la de un archivo con él seleccionado."""
        d = r if os.path.isdir(r) else os.path.dirname(r)
        if self.pan.ruta != d and self.pan.atras:
            self.nueva(d)
        self.pan.ir(d, True, None if os.path.isdir(r) else [os.path.abspath(r)])

    # ------------------------------------------------------------ barra lateral
    def _lado(self):
        vaciar(self.l_l)
        act = self.pan.ruta if self.pan else ""

        def fila(i, t, r, men=None, color="ac"):
            f = Fila(Icono(i, 16, color) if i else self._punto(color), (lab(t, "ac" if act == r else None, corta=True), 1), m=(10, 7, 8, 7), sel=act == r)
            f.clic.connect(lambda: self.pan.ir(r))
            f.menu.connect(men or (lambda p: menu(self, ("Abrir en pestaña nueva", "mas", lambda: self.nueva(r))).exec(p)))
            f.setToolTip(r if r.startswith("/") else t)
            if r.startswith("/") or r.startswith("etiqueta:") or r == "papelera:":
                self._recibe(f, r)
            self.l_l.addWidget(f)
        self.l_l.addWidget(h2("Lugares"))
        fila("inicio", "Carpeta personal", HOME)
        for n, r in carpetas():
            fila(ICO[n], n, r)
        for r in self.conf["marcas"]:
            if os.path.isdir(r):
                fila("archivos", os.path.basename(r), r, lambda p, r=r: menu(self, ("Abrir en pestaña nueva", "mas", lambda: self.nueva(r)), ("Quitar de Lugares", "x", lambda: self.marca_lugar(r))).exec(p))
        fila("pomodoro", "Recientes", "recientes:")
        fila("basura", "Papelera", "papelera:", lambda p: menu(self, ("Vaciar papelera", "basura", self.vacia_papelera)).exec(p))
        self.l_l.addSpacing(8)
        self.l_l.addWidget(H_w(h2("Etiquetas"), None, ib("mas", "Etiqueta nueva", self.etiqueta_nueva, d=24, z=12)))
        for t, (c, _) in self.et.d.items():
            fila(None, t, "etiqueta:" + t, lambda p, t=t: menu(self, ("Cambiar color…", "gota", lambda: self._color_et(t)), ("Cambiar nombre…", "lapiz", lambda: self._nombre_et(t)), ("Quitar etiqueta", "basura", lambda: (self.et.quita(t), self._lado(), self.pan.relee()))).exec(p), c)
        self.l_l.addSpacing(8)

    @staticmethod
    def _punto(c):
        w = QLabel()
        w.setFixedSize(16, 16)
        w.setStyleSheet(f"background: {c}; border-radius: 5px; margin: 3px;")
        return w

    def _recibe(self, f, r):
        """Se puede soltar archivos sobre un lugar, una etiqueta o la papelera."""
        f.setAcceptDrops(True)
        f.dragEnterEvent = lambda e: (e.acceptProposedAction(), f.marcar(True)) if e.mimeData().hasUrls() else e.ignore()
        f.dragLeaveEvent = lambda e: f.marcar(self.pan.ruta == r)

        def cae(e):
            rs = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            a = _Vista._accion(e, r) if r.startswith("/") else None
            e.setDropAction(Qt.CopyAction)
            e.accept()
            if r == "papelera:":
                QTimer.singleShot(0, lambda: self.a_papelera(rs))
            elif r.startswith("etiqueta:"):
                self.et.pon(r.split(":", 1)[1], rs)
                QTimer.singleShot(0, self._tras_et)
            else:
                QTimer.singleShot(0, lambda: self.pasa(rs, r, a == Qt.MoveAction))
        f.dropEvent = cae

    def _tras_et(self):
        self._lado()
        self.pan.vista().viewport().update()
        self._detalle()

    _ult_d = None

    def _discos(self):
        if not self.isVisible() and self._ult_d is not None:
            return
        tarea(lambda: (A.discos(), A.sin_montar(), A.de_red()), self._pinta_d, None, self)

    def _pinta_d(self, r):
        ds, sm, red = r
        k = str([(d["ruta"], round(d["uso"])) for d in ds] + [d["dev"] for d in sm] + red) + (self.pan.ruta if self.pan else "") + str(theme.current()["ac"])
        if k == self._ult_d:
            return
        self._ult_d = k
        vaciar(self.l_disc)
        self.l_disc.addWidget(h2("Dispositivos"))
        for d in ds:
            f = Fila(Icono("usb" if d["usb"] else "disco", 16, "ac"), (lab(d["nombre"], "ac" if self.pan.ruta == d["ruta"] else None, corta=True), 1), dim(f"{d['uso']:.0f} %"), *([ib("sube", "Expulsar", lambda d=d: self._expulsa(d), d=26, z=13)] if d["usb"] else []), m=(10, 7, 8, 7), sel=self.pan.ruta == d["ruta"])
            f.clic.connect(lambda d=d: self.pan.ir(d["ruta"]))
            f.setToolTip(d["ruta"])
            self._recibe(f, d["ruta"])
            self.l_disc.addWidget(f)
        for d in sm:
            f = Fila(Icono("usb", 16, "dim"), (lab(d["nombre"], "dim", corta=True), 1), dim(tam(d["tam"])), m=(10, 7, 8, 7))
            f.setToolTip("Clic para montar")
            f.clic.connect(lambda d=d: (self.decir(f"Montando {d['nombre']}…"), tarea(lambda: A.montar(d["dev"]), lambda r: (self.pan.ir(r), self._discos()), lambda e: self.decir(f"No se pudo montar: {e}"), self)))
            self.l_disc.addWidget(f)
        for d in red:
            f = Fila(Icono("nube", 16, "ac"), (lab(d["nombre"], corta=True), 1), m=(10, 7, 8, 7))
            f.clic.connect(lambda d=d: self.pan.ir(d["ruta"]))
            self.l_disc.addWidget(f)
        if shutil.which("gio"):
            f = Fila(Icono("nube", 16, "dim"), (lab("Conectar una nube…", "dim", corta=True), 1), m=(10, 7, 8, 7))
            f.clic.connect(self._nube)
            self.l_disc.addWidget(f)

    def _expulsa(self, d):
        for t in self.pes:
            for p in (t["a"], t["b"]):
                if p and p.ruta.startswith(d["ruta"]):
                    p.ir(HOME, False)
        self.decir(f"Expulsando {d['nombre']}…")
        tarea(lambda: A.expulsar(d["dev"]), lambda _: (self.decir(f"Ya puedes desconectar {d['nombre']}"), self._discos()), lambda e: self.decir(f"No se pudo expulsar: {e}"), self)

    def _nube(self):
        d = QDialog(self)
        d.setWindowTitle("Conectar una nube o carpeta de red")
        s, u, c, q = QLineEdit("davs://cloud.disroot.org/remote.php/webdav"), QLineEdit(), QLineEdit(), Seg(["Disroot", "SFTP", "Windows"], lambda i: s.setText(("davs://cloud.disroot.org/remote.php/webdav", "sftp://servidor/home", "smb://equipo/carpeta")[i]))
        c.setEchoMode(QLineEdit.Password)
        d.setLayout(V(q, dim("Dirección"), s, dim("Usuario"), u, dim("Contraseña (no se guarda)"), c, H(None, btn("Cancelar", None, d.reject), pri("Conectar", "nube", d.accept)), g=8, m=(20, 18, 20, 16)))
        d.resize(440, 250)
        if d.exec():
            r = s.text().strip()
            if u.text().strip() and "@" not in r:
                from urllib.parse import quote
                r = r.replace("://", f"://{quote(u.text().strip())}@", 1)
            p = c.text()
            self.decir("Conectando…")
            tarea(lambda: A.conectar(r, p), lambda x: (self.pan.ir(x), self._discos()), lambda e: self.decir(f"No se pudo conectar: {e}"), self)

    def marca_lugar(self, r):
        m = self.conf["marcas"]
        m.remove(r) if r in m else m.append(r)
        self._lado()

    # ------------------------------------------------------------ etiquetas
    def etiqueta_nueva(self, rs=None):
        n, ok = QInputDialog.getText(self, "Etiqueta nueva", "Nombre:")
        n = n.strip().replace(",", " ").replace(":", " ")
        if ok and n:
            self.et.pon(n, rs if isinstance(rs, list) else [])
            self._tras_et()

    def _color_et(self, t):
        c = QColorDialog.getColor(QColor(self.et.d[t][0]), self, "Color de la etiqueta", QColorDialog.DontUseNativeDialog)
        if c.isValid():
            self.et.d[t][0] = c.name()
            self.et.guarda()
            self._tras_et()

    def _nombre_et(self, t):
        n, ok = QInputDialog.getText(self, "Etiqueta", "Nombre:", text=t)
        n = n.strip().replace(",", " ").replace(":", " ")
        if ok and n and n not in self.et.d:
            c, rs = self.et.d[t][0], self.et.rutas(t)
            self.et.quita(t)
            self.et.pon(n, rs)
            self.et.d[n][0] = c
            self.et.guarda()
            self._tras_et()

    def _m_etiquetas(self, rs):
        return [(("✓ " if all(t in self.et.de(r) for r in rs) else "") + t, "estrella", lambda t=t: (self.et.pon(t, rs, not all(t in self.et.de(r) for r in rs)), self._tras_et())) for t in self.et.d] + [None, ("Etiqueta nueva…", "mas", lambda: self.etiqueta_nueva(rs))]

    # ------------------------------------------------------------ vistas
    def modo(self, i):
        self.conf["modo"] = i
        for t in self.pes:
            for p in (t["a"], t["b"]):
                if p:
                    p.modo()
        self._cambio(self.pan)

    def zoom(self, d):
        self.conf["zoom"] = max(48, min(220, self.conf["zoom"] + d))
        for t in self.pes:
            for p in (t["a"], t["b"]):
                if p:
                    p.cua.acomoda()

    def ordena(self, c):
        if self.conf["orden"] == c:
            self.conf["baja"] = not self.conf["baja"]
        else:
            self.conf["orden"], self.conf["baja"] = c, c == 1
        self.pan.lis.header().setSortIndicator(c, Qt.DescendingOrder if self.conf["baja"] else Qt.AscendingOrder)
        for t in self.pes:
            for p in (t["a"], t["b"]):
                if p:
                    s = p.rutas()
                    p.m.poner(p.m.todo, self.conf["orden"], self.conf["baja"], p.ruta in ("papelera:", "recientes:"))
                    p.marca(s)
        self.b_o.setText(Modelo.TIT[c])

    def _m_orden(self):
        return menu(self, *[(t, None, lambda i=i: self.ordena(i), i == self.conf["orden"]) for i, t in enumerate(Modelo.TIT)], None, ("Al revés", None, lambda: self.ordena(self.conf["orden"]), self.conf["baja"]), None, ("Iconos más grandes", "mas", lambda: self.zoom(24)), ("Iconos más pequeños", "menos", lambda: self.zoom(-24)))

    def ocultos(self):
        self.conf["ocultos"] = not self.conf["ocultos"]
        self.b_h._col = "ac" if self.conf["ocultos"] else None
        self.b_h._pintar_icono()
        for t in self.pes:
            for p in (t["a"], t["b"]):
                if p:
                    p.relee()
        self.decir("Se ven los archivos ocultos" if self.conf["ocultos"] else "Archivos ocultos escondidos")

    def info(self):
        self.conf["info"] = not self.conf["info"]
        self._ancho()

    def decir(self, t, der=None, estado=False):
        """Los avisos duran unos segundos; después vuelve la cuenta de la carpeta."""
        if not estado:
            self.hasta = time.time() + 4
            QTimer.singleShot(4200, self.pinta_estado)
        super().decir(t, der)

    hasta = 0

    def pinta_estado(self):
        p = self.pan
        if not p:
            return
        l, s = p.m.l, p.elegidos()
        t = f"{len(l)} elemento{'s' * (len(l) != 1)}"
        if s:
            z = sum(x.z for x in s if not x.d)
            t += f" · {len(s)} seleccionado{'s' * (len(s) != 1)}" + (f", {tam(z)}" if z else "")
        if p.real:
            try:
                t += f" · {tam(shutil.disk_usage(p.ruta).free)} libres"
            except OSError:
                pass
        if not self.trab and time.time() > self.hasta:
            self.decir(t, "Ctrl+rueda cambia el tamaño" if not self.conf["modo"] else "", True)
        self.t_d = getattr(self, "t_d", None) or QTimer(self, singleShot=True, interval=90)
        if not self.t_d.receivers("2timeout()"):
            self.t_d.timeout.connect(self._detalle)
        self.t_d.start()

    # ------------------------------------------------------------ detalles
    def _detalle(self):
        vaciar(self.l_i)
        p = self.pan
        s = p.elegidos()
        if len(s) != 1:
            n = s or p.m.l
            self.l_i.addWidget(lab(f"{len(s)} seleccionados" if s else p.nombre()[:28], "b", z=2))
            self.l_i.addWidget(dim(f"{sum(x.d for x in n)} carpetas · {sum(not x.d for x in n)} archivos\n{tam(sum(x.z for x in n if not x.d))} en archivos", wrap=True))
            if s and p.ruta != "papelera:":
                self._acciones(s)
            return
        x = s[0]
        im = QLabel()
        im.setAlignment(Qt.AlignCenter)
        im.setFixedHeight(168)
        im.setStyleSheet("border-radius: 8px;")
        self.l_i.addWidget(im)

        def pinta(q=None):
            d = self.devicePixelRatioF()
            o = QPixmap(int(228 * d), int(168 * d))
            o.setDevicePixelRatio(d)
            o.fill(Qt.transparent)
            g = QPainter(o)
            g.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            if q is not None:
                z = q.size().scaled(228, 168, Qt.KeepAspectRatio)
                k = QRectF((228 - z.width()) / 2, (168 - z.height()) / 2, z.width(), z.height())
                c = QPainterPath()
                c.addRoundedRect(k, 8, 8)
                g.setClipPath(c)
                g.drawImage(k, q)
            elif texto:
                g.setPen(Qt.NoPen)
                g.setBrush(theme.color("up"))
                g.drawRoundedRect(QRectF(0, 0, 228, 168), 8, 8)
                f = QFont(theme.family())
                f.setPixelSize(9)
                g.setFont(f)
                g.setPen(theme.color("ink"))
                g.setClipRect(QRectF(10, 8, 208, 152))
                g.drawText(QRectF(10, 8, 208 if x.c == "edi" else 2000, 152), Qt.TextWordWrap if x.c == "edi" else 0, texto)
            else:
                dibuja_icono(g, QRectF(54, 24, 120, 120), x, self.conf)
            if x.c in ("aud", "vid"):
                from core import icons
                g.setClipping(False)
                g.setPen(Qt.NoPen)
                g.setBrush(theme.color("ac"))
                g.drawEllipse(QPointF(114, 84), 23, 23)
                g.drawPixmap(QPointF(105, 75), icons.pixmap("play", theme.current()["on"], 20))
            g.end()
            im.setPixmap(o)
        texto = A.vista_texto(x.r, 1500).replace("\t", "    ") if not x.d and x.c in ("cod", "edi", "otro") and A.parece_texto(x.r) else ""
        if not x.d and p.ruta != "papelera:":
            im.setCursor(Qt.PointingHandCursor)
            im.setToolTip("Ver aquí (espacio)")
            im.mousePressEvent = lambda e: self.mira(x.r)
        pinta()
        fs = V(g=5)
        n = lab(x.n, "b", z=1, wrap=True)
        n.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.l_i.addWidget(n)
        self.l_i.addLayout(fs)

        def dato(a, b):
            v = lab(b, wrap=True)
            e = dim(a)
            e.setFixedWidth(84)
            fs.addLayout(H(V(e, None), (v, 1), g=8))
        dato("Tipo", A.tipo(x.r, x.d))
        if not x.d:
            dato("Tamaño", tam(x.z))
        elif x.k:
            dato("Contiene", x.k)
        if x.t:
            dato("Cambiado", cuando(x.t))
        if os.path.islink(x.r):
            dato("Enlace a", os.readlink(x.r))
        if p.ruta == "papelera:":
            o = next((y for y in A.papelera() if y["aqui"] == x.r), None)
            if o:
                dato("Estaba en", os.path.dirname(o["de"]).replace(HOME, "~"))
            self.l_i.addWidget(btn("Restaurar", "deshacer", self.restaura))
            self.l_i.addWidget(btn("Borrar para siempre", "basura", self.borra_ya, "peligro"))
            return
        if not x.d:
            k = x.r

            def llega(r):
                e = self.pan.elegidos()
                if len(e) == 1 and e[0].r == k:
                    for a, b in r[0]:
                        dato(a, b)
                    if r[1] is not None:
                        pinta(r[1])
            if x.c == "vid":
                def cuadro(pm, d):
                    e = self.pan.elegidos()
                    if len(e) == 1 and e[0].r == k:
                        if pm is not None:
                            pinta(pm.toImage())
                        if d:
                            dato("Duración", mmss(d))
                self.cuadros.pedir(k, cuadro)
            tarea(lambda: (A.datos(x.r), A.mini(x.r, 512) if x.z < 400e6 else None), llega, None, self)
        ets = self.et.de(x.r)
        m = ib("mas", "Poner o quitar etiquetas", lambda: menu(self, *self._m_etiquetas([x.r])).exec(m.mapToGlobal(m.rect().bottomLeft())), d=26, z=12)
        fi = H(dim("Etiquetas"), *[btn(t, None, lambda t=t: self.pan.ir("etiqueta:" + t)) for t in ets[:2]], *([dim(f"+{len(ets) - 2}")] if len(ets) > 2 else []), m, None, g=6)
        self.l_i.addLayout(fi)
        self._acciones(s)

    def _acciones(self, s):
        rs = [x.r for x in s]
        add = lambda t, i, f: self.l_i.addWidget(btn(t, i, f))
        if len(s) == 1 and not s[0].d:
            if s[0].c in ("img", "raw", "lienzo", "aud", "vid"):
                self.l_i.addWidget(pri({"aud": "Escuchar aquí", "vid": "Ver aquí"}.get(s[0].c, "Ver en grande"), "play" if s[0].c in ("aud", "vid") else "ojo", lambda: self.mira(rs[0])))
            for a in A.apps_para(rs[0])[:3]:
                add(a[0], a[1], lambda a=a: A.abrir_en(rs[0], a))
            if s[0].c == "comp":
                add("Extraer aquí", "sube", lambda: self.extrae(rs[0]))
        elif all(x.c == "img" for x in s):
            add("Poner marca de agua", "watermark", lambda: bus.abrir("watermark", "agregar", rs))
        if len(s) > 1 and any(x.c == "vid" for x in s) and all(x.c in ("vid", "img", "aud") for x in s):
            add("Hacer un video en PachiCut", "pachicut", lambda: bus.abrir("pachicut", "abrir_ruta", rs))
        if len(s) > 1:
            add("Renombrar en lote", "lapiz", self.lote)
        add("Comprimir", "archivos", lambda: self.comprime(rs))
        add("Enviar al teléfono", "tel", lambda: bus.abrir("puente", "enviar", rs))

    # ------------------------------------------------------------ menú
    def menu_de(self, p, i, g):
        p.activo.emit()
        x = i.data(RUTA) if i.isValid() else None
        if x and x.r not in p.rutas():
            p.marca([x.r])
        rs = p.rutas() if x else []
        if p.ruta == "papelera:":
            return menu(self, *([("Restaurar", "deshacer", self.restaura), ("Borrar para siempre", "basura", self.borra_ya), None] if rs else []), ("Vaciar papelera", "basura", self.vacia_papelera)).exec(g)
        if not x:
            self.cua_clear(p)
            return menu(self, ("Carpeta nueva", "archivos", self.carpeta_nueva), ("Archivo de texto nuevo", "editor", self.texto_nuevo), None, ("Pegar", "copiar", self.pega), ("Seleccionar todo", "selec", p.vista().selectAll), None, ("Abrir terminal aquí", "terminal", lambda: bus.abrir("terminal", "abrir_en", p.ruta)),
                        ("Quitar de Lugares" if p.ruta in self.conf["marcas"] else "Añadir a Lugares", "pin", lambda: self.marca_lugar(p.ruta)), ("Propiedades", "acerca", lambda: self.propiedades(p.ruta))).exec(g)
        uno = len(rs) == 1
        l = [("Abrir", "play", p.entra)] + ([("Vista previa", "ojo", self.vistazo, None, "Space")] if uno and not x.d else [])
        if uno and x.d:
            l += [("Abrir en pestaña nueva", "mas", lambda: self.nueva(x.r)), ("Abrir terminal aquí", "terminal", lambda: bus.abrir("terminal", "abrir_en", x.r)), ("Color de la carpeta…", "gota", lambda: self._color(x.r)), ("Quitar de Lugares" if x.r in self.conf["marcas"] else "Añadir a Lugares", "pin", lambda: self.marca_lugar(x.r))]
        elif uno:
            l += [(a[0], a[1], lambda a=a: A.abrir_en(x.r, a)) for a in A.apps_para(x.r)[:4]] + [("Abrir con otro programa…", "ajustes", lambda: self.abre_con(x.r, g))]
            if x.c == "comp":
                l.append(("Extraer aquí", "sube", lambda: self.extrae(x.r)))
        o = self._otro()
        l += [None, ("Cortar", "recorte", lambda: self.copia(True), None, "Ctrl+X"), ("Copiar", "copiar", self.copia, None, "Ctrl+C"), *([("Pegar dentro", "copiar", lambda: self.pega(x.r))] if uno and x.d else []), *([(f"Copiar a «{o.nombre()[:20]}»", "dividir", lambda: self.pasa(rs, o.ruta, False), None, "F5"), (f"Mover a «{o.nombre()[:20]}»", "dividir", lambda: self.pasa(rs, o.ruta, True), None, "F6")] if o and o.real else []),
              ("Duplicar", "capas", lambda: self.pasa(rs, os.path.dirname(rs[0]), False)), ("Copiar ruta", "enlace", lambda: QApplication.clipboard().setText("\n".join(rs))), None,
              ("Cambiar nombre", "lapiz", self.f2, None, "F2"), ("Etiquetas…", "estrella", lambda: menu(self, *self._m_etiquetas(rs)).exec(g)), ("Comprimir…", "archivos", lambda: self.comprime(rs)), ("Enviar al teléfono", "tel", lambda: bus.abrir("puente", "enviar", rs)), None,
              ("Mover a la papelera", "basura", lambda: self.a_papelera(rs), None, "Del"), ("Propiedades", "acerca", lambda: self.propiedades(rs[0]))]
        menu(self, *l).exec(g)

    @staticmethod
    def cua_clear(p):
        p.cua.clearSelection()

    def _otro(self):
        t = self.pes[self.i]
        return (t["b"] if t["act"] is t["a"] else t["a"]) if t["b"] else None

    def _color(self, r):
        c = QColorDialog.getColor(QColor(self.conf["colores"].get(r, theme.current()["ac"])), self, "Color de la carpeta", QColorDialog.DontUseNativeDialog)
        if c.isValid():
            self.conf["colores"][r] = c.name()
            self.pan.vista().viewport().update()

    def abre(self, r):
        if r.lower().endswith(".appimage") or os.access(r, os.X_OK) and A.clase(r, False) == "otro" and not A.parece_texto(r):
            if confirma(self, "Ejecutar programa", f"«{os.path.basename(r)}» es un programa. Ábrelo solo si confías en quien te lo dio.", "Ejecutar"):
                try:
                    os.chmod(r, os.stat(r).st_mode | 0o100)
                    A.lanzar('"' + r.replace('"', '\\"') + '"', r)
                except OSError as e:
                    falla(self, "No se pudo ejecutar", e)
            return
        c = A.clase(r, False)
        if c == "comp":
            return self.extrae(r)
        if c in ("img", "aud", "vid"):
            return self.mira(r)
        if not A.abrir_con_pachi(r):
            from core.system import open_url
            open_url(r)
            self.decir("Abierto con el programa de tu sistema")

    def abre_con(self, r, g):
        l = A.programas(r)
        menu(self, *[(n, "ajustes", lambda e=e: A.lanzar(e, r)) for n, e in l], *([None] if l else []), ("El que use tu sistema", "play", lambda: __import__("core.system", fromlist=["x"]).open_url(r))).exec(g)

    # ------------------------------------------------------------ hacer y deshacer
    def _haz(self, que, f, ok, mal="No se pudo"):
        """Una operación larga a la vez, con avance y Cancelar."""
        if self.trab:
            return self.decir("Espera a que termine lo anterior")
        self.trab, self.que, self.alto = True, que, [False]
        alto, ult = self.alto, [0]
        QTimer.singleShot(500, lambda: self.trab and alto is self.alto and self.b_x.show())

        def av(v):
            if time.time() - ult[0] > .12:
                ult[0] = time.time()
                self.va.emit(v)

        def fin(r=None, e=None):
            self.trab = False
            self.b_x.hide()
            self._relee()
            if e is not None:
                return self.decir("Cancelado" if isinstance(e, A.Cancelado) else f"{mal}: {e.strerror.lower() + ' · ' + os.path.basename(str(e.filename)) if isinstance(e, OSError) and e.strerror and e.filename else e}")
            ok(r)
        tarea(lambda: f(av, lambda: alto[0]), fin, lambda e: fin(e=e), self)

    def _relee(self):
        for t in self.pes:
            for p in (t["a"], t["b"]):
                if p:
                    p.relee()

    def _deshace(self, t, f):
        self.desh.append((t, f))
        del self.desh[:-30]

    def deshacer(self):
        if not self.desh:
            return self.decir("Nada que deshacer")
        t, f = self.desh.pop()
        try:
            f()
            self.decir(f"Deshecho: {t}")
        except OSError as e:
            self.decir(f"No se pudo deshacer: {e}")
        self._relee()

    def pasa(self, rs, d, mueve=False):
        """Copia o mueve con aviso si ya hay cosas con ese nombre."""
        if not os.access(d, os.W_OK):
            return self.decir("No tienes permiso para escribir en esa carpeta")
        ch, mismo = "ambos", all(os.path.dirname(r) == d for r in rs)
        c = [os.path.basename(r) for r in rs if os.path.lexists(os.path.join(d, os.path.basename(r)))]
        if c and not mismo:
            q = QMessageBox(self)
            q.setWindowTitle("Ya existen")
            q.setText(f"En «{os.path.basename(d) or '/'}» ya hay {'un archivo llamado «' + c[0] + '»' if len(c) == 1 else f'{len(c)} con el mismo nombre'}.")
            q.setInformativeText("Si reemplazas, lo anterior va a la papelera.")
            a, b, o = q.addButton("Conservar ambos", QMessageBox.AcceptRole), q.addButton("Reemplazar", QMessageBox.DestructiveRole), q.addButton("Omitir", QMessageBox.NoRole)
            q.addButton("Cancelar", QMessageBox.RejectRole)
            q.setDefaultButton(a)
            q.exec()
            ch = {a: "ambos", b: "reemplaza", o: "omite"}.get(q.clickedButton())
            if not ch:
                return

        def ok(h):
            if mueve:
                for a, b in h:
                    self.et.movido(a, b)

                def atras():
                    for a, b in h:
                        A.pasar([b], os.path.dirname(a), True)
                        self.et.movido(b, a)
                self._deshace(f"mover {len(h)}", atras)
            else:
                self._deshace(f"copiar {len(h)}", lambda: A.a_papelera([b for _, b in h if os.path.lexists(b)]))
            if h and self.pan.ruta == d:
                self.pan.relee([b for _, b in h])
            self.decir(f"{len(h)} {'movido' if mueve else 'copiado'}{'s' * (len(h) != 1)}")
        self._haz("Moviendo…" if mueve else "Copiando…", lambda av, para: A.pasar(rs, d, mueve, ch, av, para), ok)

    def copia(self, corta=False):
        rs = self.pan.rutas()
        if not rs:
            return
        m = QMimeData()
        us = [QUrl.fromLocalFile(r) for r in rs]
        m.setUrls(us)
        m.setText("\n".join(rs))
        m.setData("x-special/gnome-copied-files", (("cut" if corta else "copy") + "\n" + "\n".join(bytes(u.toEncoded()).decode() for u in us)).encode())
        m.setData("application/x-kde-cutselection", b"1" if corta else b"0")
        QApplication.clipboard().setMimeData(m)
        self.corte = set(rs) if corta else set()
        self.pan.vista().viewport().update()
        self.decir(f"{len(rs)} para {'mover' if corta else 'copiar'}: pega donde los quieras")

    def pega(self, d=None):
        m = QApplication.clipboard().mimeData()
        d = d if isinstance(d, str) else self.pan.ruta
        if not d.startswith("/"):
            return
        rs = [u.toLocalFile() for u in m.urls() if u.isLocalFile()]
        if not rs:
            return self.pega_contenido(d)
        cut = bytes(m.data("x-special/gnome-copied-files")).startswith(b"cut") or bytes(m.data("application/x-kde-cutselection")) == b"1"
        self.pasa([r for r in rs if os.path.lexists(r)], d, cut)
        if cut:
            self.corte = set()
            QApplication.clipboard().clear()

    def pega_contenido(self, d=None):
        """Una imagen o un texto copiado se vuelve archivo."""
        d, m = d if isinstance(d, str) else self.pan.ruta, QApplication.clipboard()
        if not d.startswith("/"):
            return
        if not m.image().isNull():
            r = A.libre(d, time.strftime("imagen %Y-%m-%d.png"))
            m.image().save(r)
        elif m.text():
            r = A.libre(d, "texto pegado.txt")
            Path(r).write_text(m.text(), encoding="utf-8")
        else:
            return self.decir("El portapapeles está vacío")
        self.pan.relee([r])

    def a_papelera(self, rs=None):
        rs = rs or self.pan.rutas()
        if not rs:
            return

        def ok(h):
            self._deshace(f"borrar {len(rs)}", lambda: A.restaurar({b for _, b in h}))
            self.decir(f"{len(rs)} a la papelera · Ctrl+Z los devuelve")
        self._haz("Borrando…", lambda *_: A.a_papelera(rs), ok, "No se pudo mover a la papelera")

    def borra_ya(self):
        rs = self.pan.rutas()
        if rs and confirma(self, "Borrar para siempre", f"Se {'borra «' + self.pan.elegidos()[0].n + '»' if len(rs) == 1 else f'borran {len(rs)} elementos'} sin pasar por la papelera. No se puede deshacer.", "Borrar"):
            self._haz("Borrando…", lambda *_: A.borrar(rs), lambda _: self.decir(f"{len(rs)} borrados"))

    def restaura(self):
        rs = set(self.pan.rutas())
        if rs:
            self._haz("Restaurando…", lambda *_: A.restaurar(rs), lambda l: self.decir(f"{len(l)} de vuelta en su lugar"))

    def vacia_papelera(self):
        l = A.papelera()
        if l and confirma(self, "Vaciar papelera", f"Se borran {len(l)} elementos para siempre.", "Vaciar"):
            self._haz("Vaciando…", lambda *_: A.borrar([x["aqui"] for x in l]), lambda _: self.decir("Papelera vacía"))

    def renombra(self, a, n):
        b = os.path.join(os.path.dirname(a), n)
        if "/" in n or n in (".", "..") or os.path.lexists(b):
            self.decir("Ya hay algo con ese nombre" if os.path.lexists(b) else "Ese nombre no es válido")
            return False
        try:
            os.rename(a, b)
        except OSError as e:
            self.decir(f"No se pudo cambiar el nombre: {e.strerror}")
            return False
        self.et.movido(a, b)
        if a in self.conf["colores"]:
            self.conf["colores"][b] = self.conf["colores"].pop(a)
        self._deshace("cambiar nombre", lambda: (os.rename(b, a), self.et.movido(b, a)))
        self.pan.relee([b])
        return True

    def f2(self):
        s = self.pan.elegidos()
        if len(s) > 1:
            return self.lote()
        if s and self.pan.ruta != "papelera:":
            i = self.pan.m.index(self.pan.m.l.index(s[0]), 0)
            self.pan.vista().setCurrentIndex(i)
            self.pan.vista().edit(i)

    def lote(self):
        rs = self.pan.rutas()
        d = QDialog(self)
        d.setWindowTitle(f"Renombrar {len(rs)}")
        pa, bu, po, ini = QLineEdit("{nombre}"), QLineEdit(), QLineEdit(), QLineEdit("1")
        cj = Seg(["Igual", "minúsculas", "MAYÚSCULAS", "Primera"], lambda _: pinta())
        v = QPlainTextEdit()
        v.setReadOnly(True)
        v.setMinimumHeight(190)
        ini.setFixedWidth(64)
        ok = pri("Renombrar", "ok", d.accept)
        r = [[]]

        def pinta(*_):
            r[0] = A.renombrar_lote(rs, pa.text() or "{nombre}", bu.text(), po.text(), int(ini.text() or 1) if ini.text().isdigit() else 1, cj.i)
            v.setPlainText("\n".join(f"{os.path.basename(a)}  →  {b}" for a, b in r[0]))
            rep = len({b for _, b in r[0]}) < len(r[0])
            ok.setEnabled(not rep)
            ok.setToolTip("Quedarían dos con el mismo nombre: usa {n}" if rep else "")
        for e in (pa, bu, po, ini):
            e.textChanged.connect(pinta)
        ins = lambda t: lambda: pa.insert(t)
        d.setLayout(V(dim("Nombre nuevo"), H((pa, 1), btn("Nombre", None, ins("{nombre}")), btn("Número", None, ins("{nn}")), btn("Fecha", None, ins("{fecha}")), g=6), H(dim("Buscar"), (bu, 1), dim("poner"), (po, 1), dim("desde"), ini, g=8), cj, v, H(None, btn("Cancelar", None, d.reject), ok), g=10, m=(20, 18, 20, 16)))
        d.resize(620, 430)
        pinta()
        if d.exec():
            try:
                h = A.aplicar_lote(r[0])
            except OSError as e:
                return self.decir(f"No se renombró: {e}")
            for a, b in h:
                self.et.movido(a, b)
            self._deshace(f"renombrar {len(h)}", lambda: A.aplicar_lote([(b, os.path.basename(a)) for a, b in h]))
            self.pan.relee([b for _, b in h])
            self.decir(f"{len(h)} con nombre nuevo")

    def _nuevo(self, n, f):
        if not self.pan.real:
            return
        r = A.libre(self.pan.ruta, n)
        try:
            f(r)
        except OSError as e:
            return self.decir(f"No se pudo crear: {e.strerror}")
        self._deshace("crear", lambda: A.a_papelera([r]))
        self.pan.relee([r])
        QTimer.singleShot(300, self.f2)

    def carpeta_nueva(self):
        self._nuevo("Carpeta nueva", os.mkdir)

    def texto_nuevo(self):
        self._nuevo("Nota.txt", lambda r: open(r, "x").close())

    def comprime(self, rs):
        b = os.path.basename(rs[0]) if len(rs) == 1 else os.path.basename(os.path.dirname(rs[0])) or "archivos"
        d = QDialog(self)
        d.setWindowTitle("Comprimir")
        n, f = QLineEdit(os.path.splitext(b)[0] if os.path.isfile(rs[0]) and len(rs) == 1 else b), Seg(["zip", "tar.gz", "tar.xz"])
        d.setLayout(V(dim("Nombre"), H((n, 1), f), dim("zip lo abre cualquiera; tar.xz ocupa menos.", wrap=True), H(None, btn("Cancelar", None, d.reject), pri("Comprimir", "ok", d.accept)), g=10, m=(20, 18, 20, 16)))
        d.resize(460, 150)
        if d.exec() and n.text().strip():
            s = A.libre(os.path.dirname(rs[0]), n.text().strip().replace("/", "-") + "." + ("zip", "tar.gz", "tar.xz")[f.i])
            self._haz("Comprimiendo…", lambda av, para: A.comprimir(rs, s, av, para), lambda _: (self._deshace("comprimir", lambda: A.a_papelera([s])), self.pan.relee([s]), self.decir(f"{os.path.basename(s)} · {tam(os.path.getsize(s))}")))

    def extrae(self, r):
        d = os.path.dirname(r)
        self._haz("Extrayendo…", lambda av, para: A.extraer(r, d, av, para), lambda s: (self._deshace("extraer", lambda: A.a_papelera([s])), self.pan.relee([s]), self.decir(f"Extraído en «{os.path.basename(s)}»")), "No se pudo extraer")

    def propiedades(self, r):
        import grp
        import pwd
        s = os.lstat(r)
        d = QDialog(self)
        d.setWindowTitle("Propiedades")
        l = V(lab(os.path.basename(r) or "/", "title", wrap=True), g=8, m=(22, 20, 22, 18))

        def dato(a, b):
            v = b if isinstance(b, QWidget) else lab(b, wrap=True)
            if hasattr(v, "setTextInteractionFlags"):
                v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            e = dim(a)
            e.setFixedWidth(100)
            l.addLayout(H(e, (v, 1), g=8))
            return v

        def nom(f, n):
            try:
                return f(n)[0]
            except KeyError:
                return str(n)
        es = os.path.isdir(r)
        dato("Tipo", A.tipo(r, es))
        dato("Carpeta", os.path.dirname(r))
        z = dato("Tamaño", "calculando…" if es else f"{tam(s.st_size)} ({s.st_size:,} bytes)".replace(",", " "))
        vivo = [False]
        if es:
            tarea(lambda: A.peso([r], lambda: vivo[0]), lambda x: z.setText(f"{tam(x[0])} en {x[1]} archivos"), None, z)
        dato("Cambiado", time.strftime("%d/%m/%Y %H:%M:%S", time.localtime(s.st_mtime)))
        dato("Dueño", f"{nom(pwd.getpwuid, s.st_uid)} · grupo {nom(grp.getgrgid, s.st_gid)}")
        cs = {}
        for i, q in enumerate(("Yo", "Grupo", "Otros")):
            f = H(g=14)
            for j, n in enumerate(("leer", "escribir", "entrar" if es else "ejecutar")):
                c = QCheckBox(n)
                b = 1 << (8 - i * 3 - j)
                c.setChecked(bool(s.st_mode & b))
                c.setEnabled(s.st_uid == os.getuid() and not os.path.islink(r))
                cs[b] = c
                f.addWidget(c)
            f.addStretch()
            e = dim(q)
            e.setFixedWidth(100)
            l.addLayout(H(e, (f, 1), g=8))
        if not es:
            hu = btn("Calcular huella SHA-256", "escudo", lambda: tarea(lambda: A.huella(r), lambda h: (hu.hide(), dato_h.setText(h), dato_h.show()), None, hu), "ghost")
            dato_h = lab("", wrap=True)
            dato_h.setTextInteractionFlags(Qt.TextSelectableByMouse)
            dato_h.hide()
            l.addWidget(hu)
            l.addWidget(dato_h)
        l.addLayout(H(None, pri("Listo", "ok", d.accept)))
        d.setLayout(l)
        d.setMinimumWidth(480)
        d.exec()
        vivo[0] = True
        m = sum(b for b, c in cs.items() if c.isChecked())
        if m != s.st_mode & 0o777:
            try:
                os.chmod(r, m)
                self.decir("Permisos cambiados")
            except OSError as e:
                self.decir(f"No se pudieron cambiar los permisos: {e.strerror}")

    def vistazo(self):
        """Espacio: ver sin abrir otra app."""
        s = self.pan.elegidos()
        if len(s) == 1 and not s[0].d and self.pan.ruta != "papelera:":
            self.mira(s[0].r)

    def event(self, e):
        # Qt ofrece antes la tecla como atajo: se reserva para la lista, no para la ventana
        if e.type() == QEvent.ShortcutOverride and self._tecla(e, True):
            e.accept()
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        if not self._tecla(e):
            super().keyPressEvent(e)

    def _tecla(self, e, solo=False):
        if self.todo.currentWidget() is self.vis or isinstance(QApplication.focusWidget(), (QLineEdit, QPlainTextEdit)):
            return False
        m = e.modifiers() & ~Qt.KeypadModifier
        o = self._otro()
        C, S, L = Qt.ControlModifier, Qt.ShiftModifier, Qt.AltModifier
        f = {(Qt.Key_F2, 0): self.f2, (Qt.Key_Delete, 0): self.a_papelera if self.pan.ruta != "papelera:" else self.borra_ya, (Qt.Key_Delete, S): self.borra_ya, (Qt.Key_C, C): self.copia, (Qt.Key_X, C): lambda: self.copia(True), (Qt.Key_V, C): self.pega, (Qt.Key_Z, C): self.deshacer, (Qt.Key_H, C): self.ocultos, (Qt.Key_L, C): self.escribe_ruta,
             (Qt.Key_F, C): lambda: self.cb.setFocus(), (Qt.Key_N, C | S): self.carpeta_nueva, (Qt.Key_1, C): lambda: self.modo(0), (Qt.Key_2, C): lambda: self.modo(1), (Qt.Key_F3, 0): self.doble, (Qt.Key_F11, 0): self.info, (Qt.Key_Return, 0): self.pan.entra, (Qt.Key_Enter, 0): self.pan.entra, (Qt.Key_Backspace, 0): self.pan.sube, (Qt.Key_Left, L): self.pan.vuelve, (Qt.Key_Right, L): self.pan.avanza, (Qt.Key_Up, L): self.pan.sube,
             (Qt.Key_Space, 0): self.vistazo, (Qt.Key_Plus, C): lambda: self.zoom(16), (Qt.Key_Minus, C): lambda: self.zoom(-16), (Qt.Key_F5, 0): (lambda: self.pasa(self.pan.rutas(), o.ruta, False)) if o and o.real and self.pan.rutas() else self.pan.relee, (Qt.Key_F6, 0): (lambda: self.pasa(self.pan.rutas(), o.ruta, True)) if o and o.real and self.pan.rutas() else None}
        for (k, n), g in f.items():
            if e.key() == k and m == (Qt.KeyboardModifiers(n) if n else Qt.NoModifier) and g:
                if not solo:
                    g()
                return True
        return False

    def eventFilter(self, o, e):
        return False

    def showEvent(self, e):
        super().showEvent(e)
        for t in self.pes:
            for p in (t["a"], t["b"]):
                if p:
                    for v in (p.cua, p.lis):
                        v.installEventFilter(self._puente())
        self.pan.vista().setFocus()

    def _puente(self):
        """Las vistas se quedan con teclas como Intro o Espacio: aquí se las quitamos."""
        if not hasattr(self, "_pt"):
            from PySide6.QtCore import QObject
            s = self

            class P(QObject):
                def eventFilter(self, o, e):
                    if e.type() == QEvent.KeyPress and o.state() != QAbstractItemView.EditingState:
                        return s._tecla(e)
                    if e.type() == QEvent.ShortcutOverride and s._tecla(e, True):
                        e.accept()
                        return True
                    return False
            self._pt = P(self)
        return self._pt

    def hideEvent(self, e):
        # al cambiar de pestaña la música sigue; el video se detiene
        if self.vis.c == "vid" and self.todo.currentWidget() is self.vis and self.vis.toca():
            self.vis.pausa()

    def closeEvent(self, e):
        self.alto[0] = True
        self.vis._para()
        self.conf["pest"] = [t["act"].ruta for t in self.pes if t["act"].real][:12]
        bus.guardar_json(CONF, self.conf)
        e.accept()


def H_w(*c):
    w = QWidget()
    w.setLayout(H(*c))
    return w
