"""Lector: PDF, EPUB, MOBI, CBZ, FB2 y XPS con pestañas, índice, subrayados y lectura en voz alta."""
import os
import re
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEventLoop, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QAbstractScrollArea, QApplication, QComboBox, QDialog, QInputDialog, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QStackedWidget, QTabBar, QToolTip,
                               QTreeWidget, QTreeWidgetItem)

from core import bus, settings, theme, voz
from core.paths import data_file
from core.ui import (Ajuste, Boton, Buscar, Fila, H, Icono, Pagina, Seg, V, abrir_archivos, bajo, btn, cabeza, caja, dim, guardar_como, h2, ib, lab, menu, pri, scroll, sep_v, vaciar)

try:
    import pymupdf
except ImportError:
    import fitz as pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)

EXT = (".pdf", ".epub", ".mobi", ".cbz", ".fb2", ".xps", ".oxps", ".txt")
DATOS, NOTAS = data_file("lector.json"), data_file("lector_notas.json")
COLORES = {"amarillo": "#ffd866", "verde": "#8fe08f", "azul": "#8cc8ff", "rosa": "#ffa3c4"}
FONDOS = [("Papel", "#fbf6e9", "#2a2620"), ("Blanco", "#ffffff", "#111111"), ("Noche", "#15151b", "#c9c7d1"), ("Terminal", "#000600", "#35e06b")]
LETRAS = [("La del libro", ""), ("Con remates", "serif"), ("Sin remates", "sans-serif"), ("Monoespaciada", "monospace")]


class Libro:
    """Un documento abierto y lo que recordamos de él."""

    def __init__(self, ruta, clave=None):
        self.ruta = ruta
        self.d = pymupdf.open(ruta)
        if self.d.needs_pass and not (clave and self.d.authenticate(clave)):
            raise PermissionError("clave")
        self.fluye = self.d.is_reflowable
        self.nombre = os.path.basename(ruta)
        self.titulo = (self.d.metadata or {}).get("title") or os.path.splitext(self.nombre)[0]
        self.p, self.medidas, self.cache, self.giro, self.palabras, self.caja = 0, None, {}, 0, {}, None
        self.marca = None

    def n(self):
        return self.d.page_count

    def acomodar(self, w, h, letra, margen, fam, just=True):
        """Solo libros: reparte el texto en páginas de w × h puntos sin perder el lugar."""
        c = (w, h, letra, margen, fam)
        if not self.fluye or c == self.caja:
            return
        m = self.d.make_bookmark(self.d.location_from_page_number(self.p)) if self.caja else None
        css = f"@page {{ margin: {margen}px; }} body {{ line-height: 1.45; text-align: justify; margin: 0; }} p {{ text-align: justify; margin-bottom: .5em; }} img {{ max-width: 100%; }}"
        if fam:
            css += f" body, p, div, span, li, h1, h2, h3, h4 {{ font-family: {fam} !important; }}"
        pymupdf.mupdf.fz_set_user_css(css)
        self.d.layout(width=w, height=h, fontsize=letra)
        self.caja, self.medidas, self.cache, self.palabras = c, None, {}, {}
        if m is not None:
            try:
                self.p = max(0, self.d.page_number_from_location(self.d.find_bookmark(m)))
            except Exception:
                self.p = min(self.p, self.n() - 1)

    def tam(self, i):
        if self.medidas is None:
            if self.fluye:
                r = self.d[0].rect
                self.medidas = [(r.width, r.height)] * self.n()
            else:
                self.medidas = [(p.rect.width, p.rect.height) for p in self.d]
        return self.medidas[i]

    def girar(self, g):
        if not self.d.is_pdf:
            return False
        self.giro = (self.giro + g) % 360
        for p in self.d:
            p.set_rotation((p.rotation + g) % 360)
        self.medidas, self.cache, self.palabras = None, {}, {}
        return True

    def pal(self, i):
        """Palabras de la página: (QRectF, texto, bloque, línea), en orden de lectura."""
        if i not in self.palabras:
            p = self.d[i]
            m = p.rotation_matrix
            self.palabras[i] = [(pymupdf.Rect(w[:4]) * m, w[4], w[5], w[6]) for w in p.get_text("words")]
            if len(self.palabras) > 30:
                self.palabras.pop(next(iter(self.palabras)))
        return self.palabras[i]


def teñir(im, fondo):
    """Cambia el papel de la página. Noche y Terminal invierten la luz y conservan algo del color."""
    if fondo == 1:
        return im
    a = np.frombuffer(im.constBits(), np.uint8).reshape(im.height(), im.bytesPerLine())[:, :im.width() * 3].reshape(im.height(), im.width(), 3)
    b, t = (np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32) for c in FONDOS[fondo][1:])
    if fondo == 0:
        lut = (np.arange(256, dtype=np.float32)[:, None] * b / 255).astype(np.uint8)
        o = np.stack([lut[a[..., k], k] for k in range(3)], -1)
    else:
        l = (a.astype(np.uint16) @ np.array([77, 150, 29], np.uint16) >> 8).astype(np.uint8)
        lut = (t + (b - t) * (np.arange(256, dtype=np.float32)[:, None] / 255)).astype(np.int16)
        o = lut[l]
        if fondo == 2:
            o = np.clip(o + (a.astype(np.int16) - l[..., None]) * 3 // 4, 0, 255)
        o = o.astype(np.uint8)
    o = np.ascontiguousarray(o)
    return QImage(o.data, im.width(), im.height(), im.width() * 3, QImage.Format_RGB888).copy()


class Vista(QAbstractScrollArea):
    pagina = Signal(int)
    zoomo = Signal(float)
    elegido = Signal(object, str)

    def __init__(self, app):
        super().__init__()
        self.a, self.l, self.z, self.modo, self.ajuste, self.r = app, None, 1.0, 1, "pagina", []
        self.sel, self.de, self.hall, self.hall_i, self.mano = None, None, [], -1, None
        self.leyendo = None
        self.setFrameShape(self.Shape.NoFrame)
        self.viewport().setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.verticalScrollBar().setSingleStep(40)
        self.verticalScrollBar().valueChanged.connect(self._rodo)
        self.t = QTimer(self)
        self.t.setSingleShot(True)
        self.t.timeout.connect(self._dibuja_una)
        self.tr = QTimer(self)
        self.tr.setSingleShot(True)
        self.tr.timeout.connect(self.acomodar)

    # ------------------------------------------------------------ disposición
    def abrir(self, l):
        self.l, self.sel, self.hall, self.hall_i = l, None, [], -1
        self.acomodar()
        self.ir(l.p, l_fr=getattr(l, "fr", 0))

    def acomodar(self):
        l = self.l
        if not l:
            return
        vw, vh = self.viewport().width(), self.viewport().height()
        o = self.a.o
        if l.fluye:
            w = min(620, (vw - 50) // 2) if self.modo == 1 else min(720, vw - 50)
            if w / self.z < 120:
                return
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                l.acomodar(w / self.z, max(260, vh - 40) / self.z, o["letra"], o["margen"] / self.z, LETRAS[o["fam"]][1])
            finally:
                QApplication.restoreOverrideCursor()
            self.ajuste = None
        n = l.n()
        if self.ajuste:
            i = min(l.p, n - 1)
            w, h = l.tam(i)
            if self.modo == 1 and i + 1 < n and n > 1:
                w += l.tam(i + 1)[0] + 2
            self.z = max(.1, min(6, (vw - 40) / w if self.ajuste == "ancho" else min((vw - 40) / w, (vh - 36) / h)))
        self.zoomo.emit(self.z)
        self.r, y, g = [], 18, 14
        if self.modo == 2:
            ms = [l.tam(i) for i in range(n)]
            an = max(m[0] for m in ms) * self.z
            for i, (w, h) in enumerate(ms):
                self.r.append((i, QRectF(max(20, (vw - w * self.z) / 2), y, w * self.z, h * self.z)))
                y += h * self.z + g
            alto = y + 4
        else:
            i = l.p - (l.p % 2 if self.modo == 1 else 0)
            ps = [q for q in ((i, i + 1) if self.modo == 1 else (i,)) if q < n]
            ms = [l.tam(q) for q in ps]
            an = sum(m[0] for m in ms) * self.z + 2 * (len(ms) - 1)
            alto = max(m[1] for m in ms) * self.z
            x, y = max(20, (vw - an) / 2), max(18, (vh - alto) / 2)
            for q, (w, h) in zip(ps, ms):
                self.r.append((q, QRectF(x, y, w * self.z, h * self.z)))
                x += w * self.z + 2
            alto += 36
        vb, hb = self.verticalScrollBar(), self.horizontalScrollBar()
        vb.blockSignals(True)
        vb.setRange(0, max(0, int(alto - vh)))
        vb.setPageStep(vh)
        vb.blockSignals(False)
        hb.setRange(0, max(0, int(an + 40 - vw)))
        hb.setPageStep(vw)
        self.viewport().update()
        self.t.start(0)

    def ir(self, i, y=None, l_fr=0):
        if not self.l:
            return
        i = max(0, min(self.l.n() - 1, i))
        self.l.p = i
        if self.modo != 2:
            self.acomodar()
        vb = self.verticalScrollBar()
        r = next((r for q, r in self.r if q == i), None)
        if r is not None:
            vb.blockSignals(True)
            vb.setValue(int(r.y() - 18 + (y * self.z - 60 if y else l_fr * r.height())) if self.modo == 2 or y else 0)
            vb.blockSignals(False)
        self.viewport().update()
        self.t.start(0)
        self.pagina.emit(i)

    def paso(self, k):
        self.ir(self.l.p - (self.l.p % 2 if self.modo == 1 else 0) + k * (2 if self.modo == 1 else 1))

    def _rodo(self, v):
        if self.modo == 2 and self.l:
            m = v + self.viewport().height() * .35
            i = next((q for q, r in self.r if r.bottom() >= m), self.l.n() - 1)
            rr = self.r[i][1]
            self.l.fr = max(0, (v + 18 - rr.y()) / rr.height())
            if i != self.l.p:
                self.l.p = i
                self.pagina.emit(i)
        self.viewport().update()
        self.t.start(0)

    def visibles(self):
        v = QRectF(self.viewport().rect()).translated(self.horizontalScrollBar().value(), self.verticalScrollBar().value())
        return [(i, r) for i, r in self.r if r.intersects(v)]

    def zoom(self, z, ajuste=None):
        self.ajuste = ajuste
        if ajuste is None:
            self.z = max(.2, min(6, z))
        fr = getattr(self.l, "fr", 0) if self.l else 0
        self.acomodar()
        if self.l:
            self.ir(self.l.p, l_fr=fr)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.tr.start(120)

    # ------------------------------------------------------------ dibujo
    def _llave(self):
        return round(self.z * self.devicePixelRatioF(), 3), self.a.o["fondo"]

    def _dibuja_una(self):
        """Dibuja las páginas de una en una para que la interfaz no se trabe."""
        if not self.l:
            return
        k, c = self._llave(), self.l.cache
        vis = [i for i, _ in self.visibles()]
        for i in vis + [max(vis or [0]) + 1]:
            if i < self.l.n() and (i not in c or c[i][0] != k):
                z = min(k[0], (36e6 / max(1, np.prod(self.l.tam(i)))) ** .5)
                try:
                    pm = self.l.d[i].get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
                    im = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGB888).copy()
                except Exception:
                    im = QImage(8, 8, QImage.Format_RGB888)
                    im.fill(Qt.white)
                c[i] = (k, QPixmap.fromImage(teñir(im, k[1])))
                while len(c) > 14:
                    c.pop(next(q for q in c if q not in vis or len(vis) > 13))
                self.viewport().update()
                self.t.start(0)
                return

    def paintEvent(self, e):
        p, t = QPainter(self.viewport()), theme.current()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.viewport().rect(), QColor(t["bg"]).lighter(160) if QColor(t["bg"]).lightness() > 20 else QColor("#181b19"))
        if not self.l:
            return
        p.translate(-self.horizontalScrollBar().value(), -self.verticalScrollBar().value())
        for i, r in self.visibles():
            p.fillRect(r.translated(0, 3).adjusted(-1, 0, 1, 1), QColor(0, 0, 0, 90))
            p.fillRect(r, QColor(FONDOS[self.a.o["fondo"]][1]))
            c = self.l.cache.get(i)
            if c:
                p.drawPixmap(r, c[1], QRectF(c[1].rect()))
            osc = self.a.o["fondo"] > 1
            p.setPen(Qt.NoPen)
            p.setCompositionMode(QPainter.CompositionMode_Screen if osc else QPainter.CompositionMode_Multiply)
            for nota, rs in self.a.notas_en(i):
                q = QColor(COLORES[nota.get("c", "amarillo")])
                if osc:
                    q = q.darker(260)
                p.setBrush(q)
                self._pinta(p, rs, r)
            p.setBrush(QColor("#ffb347") if not osc else QColor("#7a4a00"))
            for j, (q, x) in enumerate(self.hall):
                if q == i:
                    p.setBrush(QColor("#ff8a3d" if j == self.hall_i else "#ffe08a") if not osc else QColor("#b05a10" if j == self.hall_i else "#6b5410"))
                    p.drawRect(self._a_vista(x, r))
            if self.sel and self.sel[0] == i:
                p.setBrush(QColor("#a8d1ff") if not osc else QColor("#1d4a80"))
                self._pinta(p, self._lineas(self.sel), r)
            if self.leyendo and self.leyendo[0] == i:
                p.setBrush(QColor("#d9f2d9") if not osc else QColor("#12401f"))
                self._pinta(p, self.leyendo[1], r)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            if self.l.fluye:
                p.setPen(QColor(FONDOS[self.a.o["fondo"]][2]))
                f = p.font()
                f.setPixelSize(11)
                p.setFont(f)
                p.setOpacity(.6)
                p.drawText(QRectF(r.x(), r.bottom() - 28, r.width(), 18), Qt.AlignCenter, str(i + 1))
                p.setOpacity(1)

    def _pinta(self, p, rs, r):
        """Una sola figura por marca: donde se enciman dos renglones no se oscurece."""
        q = QPainterPath()
        q.setFillRule(Qt.WindingFill)
        for x in rs:
            q.addRect(self._a_vista(x, r))
        p.drawPath(q)

    def _a_vista(self, x, r):
        return QRectF(r.x() + x.x0 * self.z, r.y() + x.y0 * self.z, x.width * self.z, x.height * self.z)

    # ------------------------------------------------------------ selección
    def _en(self, pos):
        q = QPointF(pos) + QPointF(self.horizontalScrollBar().value(), self.verticalScrollBar().value())
        for i, r in self.visibles():
            if r.contains(q):
                return i, (q.x() - r.x()) / self.z, (q.y() - r.y()) / self.z
        return None

    def _palabra(self, i, x, y, cerca=False):
        m, mj = 1e9, None
        for j, (r, *_) in enumerate(self.l.pal(i)):
            if r.x0 <= x <= r.x1 and r.y0 <= y <= r.y1:
                return j
            if cerca:
                d = max(r.y0 - y, 0, y - r.y1) * 4 + max(r.x0 - x, 0, x - r.x1)
                if d < m:
                    m, mj = d, j
        return mj if cerca else None

    def _lineas(self, s):
        """Une las palabras elegidas en un rectángulo por renglón."""
        i, a, b = s
        o, ult = [], None
        for r, _, bl, ln in self.l.pal(i)[min(a, b):max(a, b) + 1]:
            if ult == (bl, ln):
                o[-1] = o[-1] | r
            else:
                o.append(pymupdf.Rect(r))
            ult = (bl, ln)
        return o

    def texto_sel(self):
        if not self.sel:
            return ""
        i, a, b = self.sel
        o, ult = "", None
        for _, w, bl, ln in self.l.pal(i)[min(a, b):max(a, b) + 1]:
            if ult and ult != (bl, ln) and o.endswith("-"):
                o = o[:-1] + w
            else:
                o += (" " if o else "") + w
            ult = (bl, ln)
        return o

    def _enlace(self, e):
        for k in self.l.d[e[0]].get_links():
            r = pymupdf.Rect(k["from"]) * self.l.d[e[0]].rotation_matrix
            if r.x0 <= e[1] <= r.x1 and r.y0 <= e[2] <= r.y1:
                return k
        return None

    def mousePressEvent(self, e):
        self.setFocus()
        if not self.l:
            return
        if e.button() == Qt.MiddleButton or e.button() == Qt.LeftButton and self.a.o.get("mano"):
            self.mano = e.position(), self.horizontalScrollBar().value(), self.verticalScrollBar().value()
            self.viewport().setCursor(Qt.ClosedHandCursor)
            return
        if e.button() != Qt.LeftButton:
            return
        x = self._en(e.position())
        self.sel, self.de = None, None
        if x:
            self.de = (*x, self._enlace(x))
        self.viewport().update()

    def mouseMoveEvent(self, e):
        if not self.l:
            return
        if self.mano:
            d = e.position() - self.mano[0]
            self.horizontalScrollBar().setValue(int(self.mano[1] - d.x()))
            self.verticalScrollBar().setValue(int(self.mano[2] - d.y()))
            return
        x = self._en(e.position())
        if e.buttons() & Qt.LeftButton and self.de:
            if x and x[0] == self.de[0]:
                a, b = self._palabra(*self.de[:3], True), self._palabra(*x, True)
                if a is not None and (abs(x[1] - self.de[1]) + abs(x[2] - self.de[2])) * self.z > 5:
                    self.sel = (x[0], a, b)
                    self.viewport().update()
            return
        k = self._enlace(x) if x else None
        nota = next((n for n, rs in self.a.notas_en(x[0]) if any(q.contains(pymupdf.Point(x[1], x[2])) for q in rs)), None) if x and not k else None
        self.viewport().setCursor(Qt.PointingHandCursor if k or nota else Qt.OpenHandCursor if self.a.o.get("mano") else Qt.IBeamCursor if x and self._palabra(*x) is not None else Qt.ArrowCursor)
        if nota and nota.get("n"):
            QToolTip.showText(e.globalPosition().toPoint(), nota["n"], self)

    def mouseReleaseEvent(self, e):
        if self.mano:
            self.mano = None
            self.viewport().unsetCursor()
            return
        if e.button() != Qt.LeftButton or not self.l:
            return
        if self.sel:
            self.elegido.emit(e.globalPosition().toPoint(), self.texto_sel())
        elif self.de and self.de[3]:
            k = self.de[3]
            if k.get("uri"):
                self.a.seguir(k["uri"])
            elif k.get("page", -1) >= 0:
                self.a.volver_a.append(self.l.p)
                self.ir(k["page"], k["to"].y if k.get("to") and self.modo == 2 else None)
        elif self.de:
            n = next((n for n, rs in self.a.notas_en(self.de[0]) if any(q.contains(pymupdf.Point(self.de[1], self.de[2])) for q in rs)), None)
            if n:
                self.a.menu_nota(n).exec(e.globalPosition().toPoint())
        self.de = None

    def mouseDoubleClickEvent(self, e):
        x = self._en(e.position()) if self.l else None
        j = self._palabra(*x) if x else None
        if j is not None:
            self.sel, self.de = (x[0], j, j), (*x, None)
            self.viewport().update()

    def contextMenuEvent(self, e):
        self.a.menu_vista().exec(e.globalPos())

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if not self.l:
            return
        if e.modifiers() & Qt.ControlModifier:
            self.a.acercar(1.1 if d > 0 else 1 / 1.1)
        elif self.modo == 2 or self.verticalScrollBar().maximum() > 0 and not (d < 0 and self.verticalScrollBar().value() == self.verticalScrollBar().maximum() or d > 0 and self.verticalScrollBar().value() == 0):
            super().wheelEvent(e)
        elif abs(d) >= 60 and time.time() - getattr(self, "_w", 0) > .12:
            self._w = time.time()
            self.paso(1 if d < 0 else -1)

    def keyPressEvent(self, e):
        k, vb = e.key(), self.verticalScrollBar()
        if not self.l:
            return super().keyPressEvent(e)
        if k in (Qt.Key_Right, Qt.Key_PageDown) or k == Qt.Key_Space and not e.modifiers():
            if k != Qt.Key_Right and vb.value() < vb.maximum():
                vb.setValue(vb.value() + int(self.viewport().height() * .9))
            else:
                self.paso(1)
        elif k in (Qt.Key_Left, Qt.Key_PageUp, Qt.Key_Backspace) or k == Qt.Key_Space:
            if k not in (Qt.Key_Left, Qt.Key_Backspace) and vb.value() > 0:
                vb.setValue(vb.value() - int(self.viewport().height() * .9))
            elif k == Qt.Key_Backspace and self.a.volver_a:
                self.ir(self.a.volver_a.pop())
            else:
                self.paso(-1)
        elif k == Qt.Key_Home:
            self.ir(0)
        elif k == Qt.Key_End:
            self.ir(self.l.n() - 1)
        elif k == Qt.Key_Escape and self.isWindow():
            self.a.pantalla()
        elif k == Qt.Key_F11:
            self.a.pantalla()
        elif k == Qt.Key_C and e.modifiers() & Qt.ControlModifier:
            QApplication.clipboard().setText(self.texto_sel())
            self.a.decir("Copiado")
        else:
            super().keyPressEvent(e)


class DocumentReader(Pagina):
    def __init__(self):
        super().__init__()
        self.o = {"fondo": 0, "letra": 16, "margen": 46, "fam": 0, "modo": 1, "color": "amarillo", "izq": True, "der": True, **(settings.get("lector") or {})}
        self.d, self.nts = bus.leer_json(DATOS, {}), bus.leer_json(NOTAS, {})
        self.libros, self.l, self.volver_a, self._nc = [], None, [], {}
        self.setAcceptDrops(True)
        self.tabs = QTabBar()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setElideMode(Qt.ElideMiddle)
        self.tabs.currentChanged.connect(self._cambia)
        self.tabs.tabCloseRequested.connect(self.cerrar)
        self.tabs.tabMoved.connect(lambda a, b: self.libros.insert(b, self.libros.pop(a)))
        self.v = Vista(self)
        self.v.modo = self.o["modo"]
        self.v.pagina.connect(self._pagina)
        self.v.zoomo.connect(lambda z: self.b_z.setText(f"{z * 100:.0f} %"))
        self.v.elegido.connect(self._elegido)
        self._arma()
        self._recientes()
        self._al_dia()

    # ------------------------------------------------------------ interfaz
    def _arma(self):
        self.b_iz = ib("lista", "Índice y páginas", lambda: self._op("izq", self.b_iz.isChecked()) or self._al_dia(), check=True)
        self.b_iz.setChecked(self.o["izq"])
        self.i_p = QLineEdit()
        self.i_p.setFixedWidth(54)
        self.i_p.setAlignment(Qt.AlignCenter)
        self.i_p.setAccessibleName("Página")
        self.i_p.returnPressed.connect(lambda: self.i_p.text().strip().isdigit() and (self.v.ir(int(self.i_p.text()) - 1), self.v.setFocus()))
        self.t_n = dim("")
        self.b_z = Boton("100 %", None, "ghost", lambda: bajo(self.b_z, menu(self, ("Página entera", None, lambda: self.v.zoom(1, "pagina")), ("Ancho de página", None, lambda: self.v.zoom(1, "ancho")), None, *[(f"{z} %", None, lambda z=z: self.v.zoom(z / 100)) for z in (50, 75, 100, 125, 150, 200, 300, 400)])), "Tamaño")
        self.seg = Seg(["Una", "Dos", "Continua"], self._modo, self.o["modo"])
        self.b_sub = ib("lapiz", "Subrayar lo que selecciones", lambda: self._op("auto", self.b_sub.isChecked()), check=True)
        self.b_sub.setChecked(bool(self.o.get("auto")))
        self.q = Buscar("Buscar en el libro", None, self._busca)
        self.q.setMinimumWidth(110)
        self.q.setMaximumWidth(200)
        self.q.textChanged.connect(lambda t: None if t else self._busca(""))
        self.t_q = dim("")
        self.b_de = ib("texto", "Notas y lectura", lambda: self._op("der", self.b_de.isChecked()) or self._al_dia(), check=True)
        self.b_de.setChecked(self.o["der"])
        self.b_mas = ib("puntos", "Más", lambda: bajo(self.b_mas, self.menu_vista()))
        self.barra = caja(H(self.b_iz, ib("izq", "Página anterior", lambda: self.l and self.v.paso(-1), d=30), self.i_p, self.t_n, ib("der", "Página siguiente", lambda: self.l and self.v.paso(1), d=30), sep_v(), ib("menos", "Alejar", lambda: self.acercar(1 / 1.15), d=28, z=14), self.b_z, ib("mas", "Acercar", lambda: self.acercar(1.15), d=28, z=14), self.seg,
                            None, self.b_sub, ib("pin", "Marcar esta página", self.marcar), (self.q, 1), self.t_q, self.b_de, ib("full", "Pantalla completa (F11)", self.pantalla), self.b_mas, g=4))
        self.s_i = Seg(["Índice", "Páginas"], self._lado, llena=True)
        self.toc = QTreeWidget()
        self.toc.setHeaderHidden(True)
        self.toc.setColumnCount(2)
        self.toc.setProperty("plano", "true")
        self.toc.setIndentation(14)
        self.toc.itemClicked.connect(lambda it: self.v.ir(it.data(0, Qt.UserRole)))
        self.mini = QListWidget()
        self.mini.setProperty("plano", "true")
        self.mini.setViewMode(QListWidget.IconMode)
        self.mini.setIconSize(QSize(92, 128))
        self.mini.setGridSize(QSize(104, 156))
        self.mini.setResizeMode(QListWidget.Adjust)
        self.mini.setMovement(QListWidget.Static)
        self.mini.setUniformItemSizes(True)
        self.mini.itemClicked.connect(lambda it: self.v.ir(self.mini.row(it)))
        self.mini.verticalScrollBar().valueChanged.connect(lambda _: self._tm.start(40))
        self._tm = QTimer(self)
        self._tm.setSingleShot(True)
        self._tm.timeout.connect(self._minis)
        self.pila = QStackedWidget()
        self.pila.addWidget(self.toc)
        self.pila.addWidget(self.mini)
        self.rec = V(g=0)
        self.izq = caja(V(self.s_i, (self.pila, 3), h2("Abiertos hace poco"), (scroll(V(self.rec, None)), 1), g=8, m=(0, 10, 10, 6)), "pan", 236)
        self.nl = V(g=0)
        self.f_b = []
        fs = [H(g=6), H(g=6)]
        for i, (n, a, b) in enumerate(FONDOS):
            x = Boton(n, None, "sec", lambda i=i: self._fondo(i))
            x.setMinimumHeight(36)
            self.f_b.append(x)
            fs[i // 2].addWidget(x, 1)
        self.fam = QComboBox()
        self.fam.addItems([n for n, _ in LETRAS])
        self.fam.setCurrentIndex(self.o["fam"])
        self.fam.activated.connect(lambda i: self._op("fam", i) or self.v.acomodar())
        self._te = QTimer(self)
        self._te.setSingleShot(True)
        self._te.timeout.connect(lambda: self.v.acomodar() or (self.l and self.v.ir(self.l.p)))
        self.a_l = Ajuste("Letra", 10, 30, self.o["letra"], lambda v: self._op("letra", int(v)) or self._te.start(250), ancho=54, avalor=30)
        self.a_m = Ajuste("Margen", 10, 110, self.o["margen"], lambda v: self._op("margen", int(v)) or self._te.start(250), ancho=54, avalor=30)
        self.b_voz = btn("Leer en voz alta", "vol", self.leer_voz)
        self.solo_libro = caja(V(self.a_l, self.a_m, self.fam, g=8))
        self.der = caja(V(h2("Notas y subrayados"), (scroll(V(self.nl, None)), 1), btn("Exportar notas", "baja", self.exportar), 6, h2("Lectura"), fs[0], fs[1], self.solo_libro, self.b_voz, g=8, m=(12, 10, 12, 10)), "pan", 232)
        self.vacio = caja(V(None, lab("Abre un libro o un documento", "title"), dim("PDF, EPUB, MOBI, CBZ, FB2 y XPS. También puedes soltar el archivo aquí.", wrap=True), H(pri("Abrir", "mas", self.open_file), None), None, g=12, m=(40, 20, 40, 20)))
        self.cen = QStackedWidget()
        self.cen.addWidget(self.vacio)
        self.cen.addWidget(self.v)
        self.cub = H((self.cen, 1))
        self.setLayout(V(caja(V(cabeza("lector", pri("Abrir", "mas", self.open_file)), self.tabs, self.barra, g=6, m=(20, 8, 20, 6))), (H(self.izq, (self.cub, 1), self.der, g=0, m=(20, 0, 0, 0)), 1), g=0))
        self._fondos()

    def _op(self, k, v):
        self.o[k] = v
        settings.set("lector", self.o)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._al_dia()

    def _al_dia(self):
        h = self.l is not None
        self.barra.setVisible(h)
        self.tabs.setVisible(h)
        self.cen.setCurrentIndex(1 if h else 0)
        self.izq.setVisible(self.o["izq"] and self.width() > 700 or not h)
        self.der.setVisible(h and self.o["der"] and self.width() > 900)
        self.solo_libro.setVisible(h and self.l.fluye)
        self.s_i.setVisible(h)
        self.pila.setVisible(h)

    def _fondos(self):
        for i, b in enumerate(self.f_b):
            n, a, c = FONDOS[i]
            b.setStyleSheet(f"QPushButton {{ background: {a}; color: {c}; border: 2px solid {theme.current()['ac'] if i == self.o['fondo'] else a}; border-radius: 7px; }}")

    def _fondo(self, i):
        self._op("fondo", i)
        self._fondos()
        self.v.viewport().update()
        self.v.t.start(0)

    def _modo(self, i):
        self._op("modo", i)
        self.v.modo = i
        self.v.ajuste = "ancho" if i == 2 else "pagina"
        if self.l:
            self.v.zoom(1, self.v.ajuste) if not self.l.fluye else self.v.acomodar()
            self.v.ir(self.l.p)

    def acercar(self, k):
        if not self.l:
            return
        if self.l.fluye:
            v = max(10, min(30, round(self.o["letra"] * k) + (0 if round(self.o["letra"] * k) != self.o["letra"] else 1 if k > 1 else -1)))
            self.a_l.poner(v)
            self._op("letra", v)
            self._te.start(120)
        else:
            self.v.zoom(self.v.z * k)

    # ------------------------------------------------------------ abrir y cerrar
    def open_file(self):
        u = self.d.get("_dir") or str(Path.home())
        for f in abrir_archivos(self, "Abrir documento", u, "Documentos (" + " ".join("*" + e for e in EXT) + ");;Todos (*)"):
            self.abrir_ruta(f)

    def abrir_ruta(self, r):
        r = os.path.abspath(r)
        for i, l in enumerate(self.libros):
            if l.ruta == r:
                return self.tabs.setCurrentIndex(i)
        clave = None
        while True:
            try:
                l = Libro(r, clave)
                break
            except PermissionError:
                clave, ok = QInputDialog.getText(self, "Documento protegido", "Contraseña:" if clave is None else "No es esa. Contraseña:", QLineEdit.Password)
                if not ok:
                    return
            except Exception as e:
                return self.decir(f"No se pudo abrir {os.path.basename(r)}: {e}")
        x = self.d.get(r, {})
        l.p = x.get("p", 0)
        l.fr = x.get("fr", 0)
        l.marca = x.get("loc")
        self.d["_dir"] = os.path.dirname(r)
        self.libros.append(l)
        self.tabs.blockSignals(True)
        i = self.tabs.addTab(l.titulo[:40] if l.fluye else l.nombre)
        self.tabs.setTabToolTip(i, r)
        self.tabs.blockSignals(False)
        self.tabs.setCurrentIndex(i)
        if self.l is not l:
            self._cambia(i)
        bus.reciente("lector", l.titulo, "abrir_ruta", r)

    def _cambia(self, i):
        self._guarda_lugar()
        self.callar()
        self.l = self.libros[i] if 0 <= i < len(self.libros) else None
        self._al_dia()
        if not self.l:
            self.v.l = None
            return self._recientes()
        l = self.l
        QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
        if l.fluye and l.marca and not l.caja:  # el lugar de un libro es capítulo y avance: sirve aunque cambie la letra
            self.v.l = l
            self.v.acomodar()
            c, f = l.marca
            try:
                l.p = l.d.page_number_from_location((c, int(f * l.d.chapter_page_count(c))))
            except Exception:
                l.p = 0
        l.p = min(l.p, l.n() - 1)
        self.v.ajuste = None if l.fluye else "ancho" if self.v.modo == 2 else "pagina"
        if l.fluye:
            self.v.z = 1.0
        self.v.abrir(l)
        self._indice()
        self._pinta_notas()
        self._recientes()
        if self.pila.currentIndex():
            self._lado(1)
        self.v.setFocus()

    def cerrar(self, i):
        self._guarda_lugar()
        l = self.libros.pop(i)
        if self.v.l is l:
            self.v.l = self.l = None
        self.tabs.blockSignals(True)
        self.tabs.removeTab(i)
        self.tabs.blockSignals(False)
        l.d.close()
        self._cambia(self.tabs.currentIndex())

    def _guarda_lugar(self):
        l = self.l
        if not l or l.d.is_closed:
            return
        x = dict(p=l.p, n=l.n(), fr=round(getattr(l, "fr", 0), 3), t=time.time(), tit=l.titulo)
        if l.fluye:
            c, p = l.d.location_from_page_number(l.p)
            x["loc"] = [c, p / max(1, l.d.chapter_page_count(c)) + 1e-6]
        self.d[l.ruta] = x
        bus.guardar_json(DATOS, self.d)

    def _recientes(self):
        vaciar(self.rec)
        rs = sorted(((r, x) for r, x in self.d.items() if r[0] != "_" and os.path.exists(r)), key=lambda x: -x[1]["t"])[:12]
        for r, x in rs:
            f = Fila(Icono("lector", 15), (lab(x.get("tit") or os.path.basename(r), corta=True), 1), dim(f"{100 * (x['p'] + 1) // max(1, x['n'])} %"), m=(4, 6, 4, 6), g=8)
            f.setCursor(Qt.PointingHandCursor)
            f.setToolTip(r)
            f.clic.connect(lambda r=r: self.abrir_ruta(r))
            self.rec.addWidget(f)
        if not rs:
            self.rec.addWidget(dim("Tus libros quedan aquí con la página donde vas.", wrap=True))

    # ------------------------------------------------------------ navegación
    def _pagina(self, i):
        n = self.l.n()
        self.i_p.setText(str(i + 1))
        self.t_n.setText(f"de {n}")
        try:
            w = len(self.l.pal(i))
        except Exception:
            w = 0
        self.l.ritmo = .8 * getattr(self.l, "ritmo", w) + .2 * w
        m = int((n - i - 1) * self.l.ritmo / 220)
        self.decir(f"{self.l.nombre} · {100 * (i + 1) // n} %" + (f" · faltan unos {m // 60} h {m % 60} min de lectura" if m >= 60 else f" · faltan unos {m} min de lectura" if m else ""))
        it = None
        for j in range(self.toc.topLevelItemCount()):
            it = self._hasta(self.toc.topLevelItem(j), i) or it
        if it:
            self.toc.blockSignals(True)
            self.toc.setCurrentItem(it)
            self.toc.blockSignals(False)
        if self.pila.currentIndex():
            self.mini.setCurrentRow(i)

    def _hasta(self, it, p):
        if it.data(0, Qt.UserRole) > p:
            return None
        o = it
        for k in range(it.childCount()):
            o = self._hasta(it.child(k), p) or o
        return o

    def _indice(self):
        self.toc.clear()
        pila = [(0, self.toc.invisibleRootItem())]
        for niv, t, p, *_ in self.l.d.get_toc():
            while pila[-1][0] >= niv:
                pila.pop()
            it = QTreeWidgetItem(pila[-1][1], [t.strip(), str(p)])
            it.setData(0, Qt.UserRole, max(0, p - 1))
            it.setToolTip(0, t)
            it.setTextAlignment(1, Qt.AlignRight)
            pila.append((niv, it))
        h = self.toc.header()
        h.setStretchLastSection(False)
        h.setSectionResizeMode(0, h.ResizeMode.Stretch)
        h.setSectionResizeMode(1, h.ResizeMode.ResizeToContents)
        if self.toc.topLevelItemCount() < 12:
            self.toc.expandAll()
        if not self.toc.topLevelItemCount():
            it = QTreeWidgetItem(["Sin índice", ""])
            it.setData(0, Qt.UserRole, 0)
            it.setDisabled(True)
            self.toc.addTopLevelItem(it)
        self.mini.clear()
        self._pagina(self.l.p)

    def _lado(self, i):
        self.pila.setCurrentIndex(i)
        if i and self.l:
            if self.mini.count() != self.l.n():
                self.mini.clear()
                v = QPixmap(92, 128)
                v.fill(QColor(FONDOS[self.o["fondo"]][1]))
                for k in range(self.l.n()):
                    self.mini.addItem(QListWidgetItem(QIcon(v), str(k + 1)))
            self.mini.setCurrentRow(self.l.p)
            self._tm.start(30)

    def _minis(self):
        """Dibuja las miniaturas que se ven, de a pocas."""
        if not self.l or not self.pila.currentIndex():
            return
        vis = self.mini.viewport().rect()
        for k in range(self.mini.count()):
            it = self.mini.item(k)
            if not it.data(Qt.UserRole) and self.mini.visualItemRect(it).intersects(vis):
                w, h = self.l.tam(k)
                z = min(184 / w, 256 / h)
                pm = self.l.d[k].get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
                it.setIcon(QIcon(QPixmap.fromImage(teñir(QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGB888).copy(), self.o["fondo"]))))
                it.setData(Qt.UserRole, True)
                return self._tm.start(0)

    def seguir(self, u):
        if u.startswith(("http://", "https://")):
            bus.abrir("navegador", "ir", u)
        else:
            self.decir(f"Enlace: {u}")

    def _busca(self, q):
        self.v.hall, self.v.hall_i, self._bq = [], -1, q
        self.t_q.setText("")
        self.v.viewport().update()
        if not q or not self.l:
            return
        if getattr(self, "_ya", None) == (q, self.l.ruta, self.l.caja) and self._hz:
            self.v.hall = self._hz
            self._salta(1)
            return
        l, self._hz, self._ya = self.l, [], (q, self.l.ruta, self.l.caja)
        orden = list(range(l.p, l.n())) + list(range(l.p))
        ido = [False]

        def sigue():
            if self.l is not l or self._bq != q:
                return
            t = time.time()
            while orden and time.time() - t < .03:
                i = orden.pop(0)
                m = l.d[i].rotation_matrix
                self._hz += [(i, r * m) for r in l.d[i].search_for(q)]
            self.v.hall = self._hz
            if self._hz and not ido[0]:
                ido[0] = True
                self.v.hall_i = 0
                self.v.ir(self._hz[0][0], self._hz[0][1].y0 if self.v.modo == 2 else None)
            self.t_q.setText(f"{self.v.hall_i + 1}/{len(self._hz)}" + ("…" if orden else "") if self._hz else "buscando…" if orden else "nada")
            if orden:
                QTimer.singleShot(0, sigue)
        sigue()

    def _salta(self, k):
        h = self.v.hall
        if h:
            self._hi = (getattr(self, "_hi", 0) + k) % len(h)
            self.v.hall_i = self._hi
            self.v.ir(h[self._hi][0], h[self._hi][1].y0 if self.v.modo == 2 else None)
            self.t_q.setText(f"{self._hi + 1}/{len(h)}")

    # ------------------------------------------------------------ notas
    def _mias(self):
        return self.nts.setdefault(self.l.ruta, []) if self.l else []

    def notas_en(self, i):
        """[(nota, rectángulos)] de una página. En libros se buscan por su texto, porque la página cambia."""
        o = []
        if not self.l:
            return o
        cap = self.l.d.location_from_page_number(i)[0] if self.l.fluye else None
        for n in self.nts.get(self.l.ruta, []):
            if not n.get("q"):
                continue
            if not self.l.fluye:
                if n["p"] == i:
                    m = pymupdf.Matrix(self.l.giro) if self.l.giro else None
                    o.append((n, [pymupdf.Rect(r) for r in n["r"]] if m is None else []))
            elif n.get("cap") == cap:
                k = (id(n), i, self.l.caja)
                if k not in self._nc:
                    ps = self.l.pal(i)
                    tx = [w[1] for w in ps]
                    q = n["q"].split()
                    rs = []
                    for a in range(len(tx)):
                        if tx[a] == q[0] and (tx[a:a + len(q)] == q or len(tx) - a < len(q) and tx[a:] == q[:len(tx) - a] and len(tx) - a > 2):
                            sv, self.v.l = self.v.l, self.l
                            rs = self.v._lineas((i, a, min(len(tx), a + len(q)) - 1))
                            self.v.l = sv
                            break
                    if not rs and len(q) > 4:  # la cola de un subrayado que empezó en la página anterior
                        for c in range(len(q) - 3, 0, -1):
                            if tx[:len(q) - c] == q[c:]:
                                rs = self.v._lineas((i, 0, len(q) - c - 1))
                                break
                    self._nc[k] = rs
                if self._nc[k]:
                    o.append((n, self._nc[k]))
        return o

    def _elegido(self, pos, t):
        if not t:
            return
        if self.b_sub.isChecked():
            return self.subrayar(self.o["color"])
        m = menu(self, *[(f"Subrayar en {c}", None, lambda c=c: self.subrayar(c)) for c in COLORES], ("Subrayar y anotar…", "lapiz", lambda: self.subrayar(self.o["color"], True)), None, ("Copiar", "copiar", lambda: QApplication.clipboard().setText(t)), ("Traducir", "traductor", lambda: bus.abrir("traductor", "traducir_texto", t)),
                 ("Buscar en la web", "navegador", lambda: bus.abrir("navegador", "ir", t[:200])))
        for a, c in zip(m.actions(), COLORES.values()):
            p = QPixmap(14, 14)
            p.fill(QColor(c))
            a.setIcon(QIcon(p))
        m.exec(pos)

    def subrayar(self, color, anotar=False):
        if not self.v.sel:
            return
        i = self.v.sel[0]
        n = dict(p=i, c=color, q=self.v.texto_sel(), t=time.time(), r=[[round(x, 2) for x in r] for r in self.v._lineas(self.v.sel)])
        if self.l.fluye:
            # las palabras tal como están, para volver a encontrarlas al cambiar la letra
            a, b = sorted(self.v.sel[1:])
            n.update(q=" ".join(w[1] for w in self.l.pal(i)[a:b + 1]), cap=self.l.d.location_from_page_number(i)[0])
        self._op("color", color)
        self._mias().append(n)
        self.v.sel = None
        if anotar:
            self._edita(n)
        self._guarda_notas()

    def marcar(self):
        if not self.l:
            return
        i, ms = self.l.p, self._mias()
        for n in ms:
            if not n.get("q") and self._pag(n) == i:
                ms.remove(n)
                break
        else:
            n = dict(p=i, c="azul", q="", n="", t=time.time())
            if self.l.fluye:
                c, p = self.l.d.location_from_page_number(i)
                n.update(cap=c, f=p / max(1, self.l.d.chapter_page_count(c)) + 1e-6)
            ms.append(n)
        self._guarda_notas()

    def _pag(self, n):
        """Página actual de una nota."""
        if not self.l.fluye or "cap" not in n:
            return n["p"]
        try:
            tot = self.l.d.chapter_page_count(n["cap"])
            if n.get("q"):
                ini = self.l.d.page_number_from_location((n["cap"], 0))
                for i in range(ini, ini + tot):
                    if any(x is n for x, _ in self.notas_en(i)):
                        return i
            return self.l.d.page_number_from_location((n["cap"], min(tot - 1, int(n.get("f", 0) * tot))))
        except Exception:
            return n["p"]

    def _guarda_notas(self):
        self.nts = {k: v for k, v in self.nts.items() if v}
        bus.guardar_json(NOTAS, self.nts)
        self._pinta_notas()
        self.v.viewport().update()

    def _pinta_notas(self):
        vaciar(self.nl)
        for n in sorted(self.nts.get(self.l.ruta, []), key=lambda n: n["p"]):
            p = self._pag(n)
            c = lab("■")
            c.setStyleSheet(f"color: {COLORES[n.get('c', 'amarillo')]};")
            tx = (n.get("n") or "") + ("\n" if n.get("n") and n.get("q") else "") + (f"«{n['q'][:110]}{'…' if len(n['q']) > 110 else ''}»" if n.get("q") else "" if n.get("n") else "página marcada")
            f = Fila(linea=True, m=(2, 7, 2, 8))
            l = lab(tx, wrap=True)
            l.setTextFormat(Qt.PlainText)
            f.layout().addLayout(V(H(c, dim(f"página {p + 1}"), None, g=6), l, g=3))
            f.setCursor(Qt.PointingHandCursor)
            f.clic.connect(lambda p=p: self.v.ir(p))
            f.menu.connect(lambda q, n=n: self.menu_nota(n).exec(q))
            self.nl.addWidget(f)
        if not self.nl.count():
            self.nl.addWidget(dim("Selecciona un texto para subrayarlo. Con el alfiler marcas la página.", wrap=True))

    def menu_nota(self, n):
        return menu(self, ("Editar nota…", "lapiz", lambda: self._edita(n) or self._guarda_notas()), ("Copiar texto", "copiar", lambda: QApplication.clipboard().setText(n.get("q") or n.get("n", ""))), *[(f"Color {c}", None, lambda c=c: n.update(c=c) or self._guarda_notas()) for c in COLORES], None,
                    ("Borrar", "basura", lambda: (self._mias().remove(n), self._guarda_notas())))

    def _edita(self, n):
        d = QDialog(self)
        d.setWindowTitle("Nota")
        e = QPlainTextEdit(n.get("n", ""))
        e.setMinimumSize(380, 140)
        d.setLayout(V(*([dim(f"«{n['q'][:200]}»", wrap=True)] if n.get("q") else []), e, H(None, btn("Cancelar", None, d.reject), pri("Guardar", "ok", d.accept)), g=10, m=(18, 16, 18, 16)))
        e.setFocus()
        if d.exec():
            n["n"] = e.toPlainText().strip()

    def exportar(self):
        if not self.nts.get(self.l.ruta):
            return self.decir("Este documento todavía no tiene notas")
        f = "Texto Markdown (*.md);;Texto (*.txt)" + (";;PDF con los subrayados (*.pdf)" if self.l.d.is_pdf else "")
        r = guardar_como(self, "Exportar notas", str(Path(self.l.ruta).with_name(Path(self.l.ruta).stem + " - notas.md")), f)
        if r:
            self.escribir_notas(r)

    def escribir_notas(self, r):
        ns = sorted(self.nts[self.l.ruta], key=self._pag)
        if r.lower().endswith(".pdf"):
            d = pymupdf.open(self.l.ruta)  # copia nueva: tu original queda como estaba
            if d.needs_pass:
                return self.decir("Un PDF con contraseña no se puede exportar así")
            for n in ns:
                if n.get("q"):
                    pg = d[n["p"]]  # la página tiene que seguir viva mientras se edita su anotación
                    a = pg.add_highlight_annot([pymupdf.Rect(x) * pg.derotation_matrix for x in n["r"]])
                    a.set_colors(stroke=[int(COLORES[n["c"]][i:i + 2], 16) / 255 for i in (1, 3, 5)])
                    a.set_info(content=n.get("n", ""))
                    a.update()
            d.save(r, garbage=3, deflate=True)
        else:
            md = r.lower().endswith(".md")
            o = [f"# {self.l.titulo}\n" if md else self.l.titulo + "\n"]
            for n in ns:
                o.append(f"{'**' if md else ''}Página {self._pag(n) + 1}{'**' if md else ''}\n" + (f"{'> ' if md else ''}{n['q']}\n" if n.get("q") else "") + (f"{n['n']}\n" if n.get("n") else ""))
            Path(r).write_text("\n".join(o), "utf-8")
        self.decir(f"Notas guardadas en {r}")

    # ------------------------------------------------------------ más
    def menu_vista(self):
        h = self.l is not None
        return menu(self, ("Copiar el texto de esta página", "copiar", lambda: QApplication.clipboard().setText(self.l.d[self.l.p].get_text())), ("Guardar esta página como imagen…", "img", self._imagen), ("Girar a la derecha", "recargar", (lambda: self.l.girar(90) and (self.v.acomodar(), self.v.ir(self.l.p))) if h and self.l.d.is_pdf else None),
                    ("Mover con la mano", None, lambda: self._op("mano", not self.o.get("mano")), bool(self.o.get("mano"))), None, ("Imprimir…", None, self.imprimir, None, "Ctrl+P"), ("Mostrar en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", self.l.ruta)), ("Datos del documento", "acerca", self._datos), None, ("Pantalla completa", "full", self.pantalla))

    def _imagen(self):
        r = guardar_como(self, "Guardar página", str(Path.home() / f"{Path(self.l.ruta).stem}-{self.l.p + 1}.png"), "PNG (*.png);;JPG (*.jpg)")
        if r:
            self.l.d[self.l.p].get_pixmap(dpi=200, alpha=False).save(r)
            self.decir(f"Página guardada en {r}")

    def _datos(self):
        from core.ui import aviso, tam
        m = self.l.d.metadata or {}
        o = [("Título", m.get("title")), ("Autoría", m.get("author")), ("Formato", m.get("format")), ("Páginas", self.l.n()), ("Tamaño", tam(os.path.getsize(self.l.ruta))), ("Creado con", m.get("creator")), ("Carpeta", os.path.dirname(self.l.ruta))]
        aviso(self, self.l.nombre, "\n".join(f"{a}: {b}" for a, b in o if b))

    def imprimir(self):
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter
        pr = QPrinter(QPrinter.HighResolution)
        pr.setDocName(self.l.titulo)
        pr.setFromTo(1, self.l.n())
        d = QPrintDialog(pr, self)
        d.setMinMax(1, self.l.n())
        if not d.exec():
            return
        a, b = (pr.fromPage(), pr.toPage()) if pr.fromPage() else (1, self.l.n())
        p = QPainter(pr)
        for i in range(a - 1, b):
            if i > a - 1:
                pr.newPage()
            z = min(pr.resolution(), 300) / 72
            pm = self.l.d[i].get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
            im = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format_RGB888)
            v = QRectF(p.viewport())
            k = min(v.width() / pm.width, v.height() / pm.height)
            p.drawImage(QRectF((v.width() - pm.width * k) / 2, 0, pm.width * k, pm.height * k), im)
        p.end()

    def pantalla(self):
        if not self.l:
            return
        if self.v.isWindow():
            self.v.setWindowFlags(Qt.Widget)
            self.cen.addWidget(self.v)
            self.cen.setCurrentWidget(self.v)
        else:
            self.v.setParent(None)
            self.v.setWindowFlags(Qt.Window)
            self.v.showFullScreen()
        self.v.show()
        self.v.setFocus()

    # ------------------------------------------------------------ voz
    def leer_voz(self):
        if getattr(self, "hab", None):
            return self.callar()
        if not self.l:
            return
        try:
            self.hab = voz.Voz(self)
        except OSError as e:
            return self.decir(f"La voz no está disponible: {e}")
        self.hab.termino.connect(self._sigue_voz)
        self.b_voz.setText("Dejar de leer")
        self.b_voz.icono("stop")
        self.b_voz.tono("warm")
        self._parr, self._pv = [], self.l.p
        if self.v.sel:
            i, a, b = self.v.sel
            self._carga_voz(min(a, b))
        else:
            self._carga_voz(0)
        self._sigue_voz()

    def _carga_voz(self, desde):
        """Arma frases de la página, recordando dónde está cada una para irlas marcando."""
        ps, self._parr, ini = self.l.pal(self._pv), [], desde
        for j in range(desde, len(ps)):
            fin = re.search(r"[.!?…:;][»\"”)]*$", ps[j][1]) and j - ini > 5 or j == len(ps) - 1 or ps[j + 1][2] != ps[j][2] or j - ini > 45
            if fin:
                self._parr.append((ini, j))
                ini = j + 1

    def _sigue_voz(self):
        if not getattr(self, "hab", None):
            return
        while not self._parr:
            self._pv += 1
            if self._pv >= self.l.n():
                return self.callar()
            self._carga_voz(0)
        a, b = self._parr.pop(0)
        sel, self.v.sel = self.v.sel, (self._pv, a, b)
        t = self.v.texto_sel()
        self.v.leyendo = (self._pv, self.v._lineas(self.v.sel))
        self.v.sel = None if sel and sel[0] == self._pv else sel
        if not any(i == self._pv for i, _ in self.v.visibles()):
            self.v.ir(self._pv)
        self.v.viewport().update()
        self.hab.decir(t)

    def callar(self):
        if getattr(self, "hab", None):
            self.hab.callar()
            self.hab = None
            self.v.leyendo = None
            self.b_voz.setText("Leer en voz alta")
            self.b_voz.icono("vol")
            self.b_voz.tono("sec")
            self.v.viewport().update()

    # ------------------------------------------------------------ eventos
    def keyPressEvent(self, e):
        if e.modifiers() & Qt.ControlModifier and self.l:
            f = {Qt.Key_F: lambda: (self.q.setFocus(), self.q.selectAll()), Qt.Key_Plus: lambda: self.acercar(1.15), Qt.Key_Minus: lambda: self.acercar(1 / 1.15), Qt.Key_0: lambda: self.v.zoom(1, "pagina"), Qt.Key_P: self.imprimir, Qt.Key_O: self.open_file, Qt.Key_D: self.marcar, Qt.Key_W: lambda: self.cerrar(self.tabs.currentIndex())}.get(e.key())
            if f:
                return f()
        if e.key() == Qt.Key_F3:
            return self._salta(-1 if e.modifiers() & Qt.ShiftModifier else 1)
        super().keyPressEvent(e)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.toLocalFile().lower().endswith(EXT):
                self.abrir_ruta(u.toLocalFile())

    def closeEvent(self, e):
        self._guarda_lugar()
        self.callar()
        super().closeEvent(e)
