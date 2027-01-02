"""Editor: documento por páginas con reglas en centímetros, o modo código. ODT, DOCX, PDF, HTML, MD y TXT."""
import math
import os
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QMarginsF, QPointF, QRectF, QSizeF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QGuiApplication, QImage, QKeySequence, QPageLayout, QPageSize, QPainter, QPdfWriter, QPolygonF, QShortcut,
                           QSyntaxHighlighter, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument, QTextDocumentFragment, QTextDocumentWriter, QTextFormat,
                           QTextImageFormat, QTextLength, QTextListFormat, QTextTableFormat)
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFrame, QGraphicsScene, QGraphicsTextItem, QGraphicsView, QInputDialog, QLineEdit, QPlainTextEdit,
                               QStackedWidget, QTabBar, QWidget)

from shiboken6 import isValid

from core import bus, documento, ortografia, sinc, theme
from core.paths import data_file
from core.puente import puente
from core.ui import (Barra, Boton, Fila, H, Interruptor, Pagina, Seg, V, abrir_archivos, aviso, btn, caja, confirma, dim, falla, guardar_como, h2, ib, lab, menu,
                     pri, scroll, sep_v, vaciar)

SESION = data_file("editor_sesion.json")
CM = 96 / 2.54
HOJAS = {"Carta": (21.59, 27.94), "A4": (21.0, 29.7), "Oficio": (21.59, 34.01), "A5": (14.8, 21.0), "Media carta": (13.97, 21.59)}
ESTILOS = [("Cuerpo de texto", 0, 12, False, False), ("Título 1", 1, 24, True, False), ("Título 2", 2, 17, True, False), ("Título 3", 3, 14, True, False),
           ("Cita", 0, 12, False, True), ("Código", 0, 10.5, False, False)]
FUENTE = "Source Serif 4"


class Ortografo(QSyntaxHighlighter):
    def __init__(self, doc):
        super().__init__(doc)
        self.on, self.idioma = True, "es_MX"

    def highlightBlock(self, t):
        if not self.on:
            return
        f = QTextCharFormat()
        f.setUnderlineStyle(QTextCharFormat.SpellCheckUnderline)
        f.setUnderlineColor(QColor("#e5484d"))
        for m in ortografia.PALABRA.finditer(t):
            if not ortografia.bien(m.group(), self.idioma):
                self.setFormat(m.start(), len(m.group()), f)


class Hoja(QGraphicsTextItem):
    """El texto. Pinta también las hojas, el encabezado y el número de página."""
    pegar = Signal()

    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.setTextInteractionFlags(Qt.TextEditorInteraction | Qt.LinksAccessibleByKeyboard)
        self.setDefaultTextColor(QColor("#1b1b1b"))

    def paint(self, p, o, w=None):
        pg, d = self.tab.pg, self.document()
        W, A = pg["ancho"] * CM, pg["alto"] * CM
        n = d.pageCount()
        p.fillRect(QRectF(0, 0, W, n * A), QColor("#fffdf9"))
        o.state &= ~o.state.__class__.State_HasFocus
        super().paint(p, o, w)
        self.tab.margen(p, n, A)
        p.setPen(Qt.NoPen)
        for i in range(1, n):
            p.fillRect(QRectF(-2, i * A - 7, W + 4, 14), theme.color("bg"))

    def keyPressEvent(self, e):
        if e.matches(QKeySequence.Paste):
            self.tab.pegar()
        elif e.key() == Qt.Key_Tab and self.textCursor().currentList():
            self.tab.app.sangria(1)
        elif e.key() == Qt.Key_Backtab:
            self.tab.app.sangria(-1)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and not e.modifiers():
            super().keyPressEvent(e)
            c = self.textCursor()
            if c.blockFormat().headingLevel():  # después de un título se vuelve al texto
                self.tab.app.aplicar_estilo(0)
        else:
            super().keyPressEvent(e)

    def event(self, e):
        if e.type() == QEvent.KeyPress and e.key() in (Qt.Key_Tab, Qt.Key_Backtab):
            self.keyPressEvent(e)
            return True
        return super().event(e)

    def contextMenuEvent(self, e):
        self.tab.contextual(e)


class Vista(QGraphicsView):
    def __init__(self, tab):
        super().__init__()
        self.tab = tab
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        self.setFrameShape(QFrame.NoFrame)
        self.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.setViewportUpdateMode(QGraphicsView.BoundingRectViewportUpdate)
        self.setStyleSheet("QGraphicsView { background: transparent; }")
        self.setAcceptDrops(True)

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            self.tab.app.zoom.setValue(self.tab.app.zoom.value() + (10 if e.angleDelta().y() > 0 else -10))
        else:
            super().wheelEvent(e)

    def scrollContentsBy(self, a, b):
        super().scrollContentsBy(a, b)
        self.tab.reglas()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.tab.reglas()

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        self.tab.item.setFocus()


class Regla(QWidget):
    """Regla en centímetros. El cero está en el margen; los triángulos mueven la sangría."""

    def __init__(self, tab, vertical=False):
        super().__init__()
        self.tab, self.v, self.arr = tab, vertical, None
        self.setFixedWidth(24) if vertical else self.setFixedHeight(24)
        self.setMouseTracking(True)
        self.setToolTip("" if vertical else "Arrastra los triángulos para cambiar la sangría")

    def _geo(self):
        t, v = self.tab, self.tab.vista
        o = v.mapTo(t, v.mapFromScene(QPointF(0, 0)))
        o = self.mapFrom(t, o)
        return (o.y() if self.v else o.x()), v.transform().m11()

    def _marcas(self):
        o, k = self._geo()
        b, pg = self.tab.item.textCursor().blockFormat(), self.tab.pg
        i = o + (pg["izq"] * CM + b.leftMargin() + b.indent() * 40) * k
        return dict(primera=i + b.textIndent() * k, izq=i, der=o + ((pg["ancho"] - pg["der"]) * CM - b.rightMargin()) * k)

    def paintEvent(self, e):
        p, t, pg = QPainter(self), theme.current(), self.tab.pg
        o, k = self._geo()
        lar, m0, m1 = (pg["alto"], pg["sup"], pg["inf"]) if self.v else (pg["ancho"], pg["izq"], pg["der"])
        A = lar * CM * k
        if self.v:  # la regla sigue a la página que está a la vista
            o += math.floor(max(0, self.height() / 2 - o) / A) * A
        largo = self.height() if self.v else self.width()

        def caja_(a, b):
            return QRectF(0, a, 20, b - a) if self.v else QRectF(a, 0, b - a, 20)
        p.fillRect(caja_(o, o + A), QColor(t["up"]))
        p.fillRect(caja_(o + m0 * CM * k, o + A - m1 * CM * k), QColor(t["up2"]))
        f = p.font()
        f.setPixelSize(10)
        p.setFont(f)
        p.setPen(QColor(t["dim"]))
        paso = .5 if k > .6 else 1
        x = -m0
        x = math.ceil(x / paso) * paso
        while x <= lar - m0:
            q = o + (m0 + x) * CM * k
            if -10 < q < largo + 10:
                ent = abs(x - round(x)) < .01
                if ent and (k > .45 or round(x) % 2 == 0):
                    p.save()
                    p.translate(QPointF(8, q) if self.v else QPointF(q, 8))
                    if self.v:
                        p.rotate(-90)
                    p.drawText(QRectF(-14, -7, 28, 13), Qt.AlignCenter, str(abs(round(x))))
                    p.restore()
                    p.drawLine(QPointF(16, q), QPointF(20, q)) if self.v else p.drawLine(QPointF(q, 16), QPointF(q, 20))
                else:
                    p.drawLine(QPointF(17, q), QPointF(20, q)) if self.v else p.drawLine(QPointF(q, 17), QPointF(q, 20))
            x += paso
        if not self.v:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["ac"]))
            m = self._marcas()
            p.drawPolygon(QPolygonF([QPointF(m["primera"] - 5, 0), QPointF(m["primera"] + 5, 0), QPointF(m["primera"], 7)]))
            for c in ("izq", "der"):
                p.drawPolygon(QPolygonF([QPointF(m[c] - 5, 23), QPointF(m[c] + 5, 23), QPointF(m[c], 15)]))

    def mousePressEvent(self, e):
        if self.v:
            return
        x, y = e.position().x(), e.position().y()
        m = self._marcas()
        cerca = [c for c in m if abs(m[c] - x) < 8]
        if cerca:
            self.arr = "primera" if "primera" in cerca and y < 11 else next((c for c in cerca if c != "primera"), "primera")

    def mouseMoveEvent(self, e):
        if not self.arr:
            return
        o, k = self._geo()
        pg, x = self.tab.pg, (e.position().x() - o) / k
        x = round(x / CM * 4) / 4 * CM
        c = self.tab.item.textCursor()
        b = c.blockFormat()
        n, base = QTextBlockFormat(), pg["izq"] * CM + b.indent() * 40
        if self.arr == "izq":
            n.setLeftMargin(max(0, x - base))
        elif self.arr == "primera":
            n.setTextIndent(x - base - b.leftMargin())
        else:
            n.setRightMargin(max(0, (pg["ancho"] - pg["der"]) * CM - x))
        c.mergeBlockFormat(n)
        self.update()

    def mouseReleaseEvent(self, e):
        self.arr = None


class Codigo(QPlainTextEdit):
    """Modo código: números de línea y colores con Pygments."""

    def __init__(self):
        super().__init__()
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.num = _Numeros(self)
        self.blockCountChanged.connect(self._margen)
        self.updateRequest.connect(self._rueda)
        self._margen()

    def _ancho(self):
        return 18 + self.fontMetrics().horizontalAdvance("9") * max(3, len(str(self.blockCount())))

    def _margen(self, *_):
        self.setViewportMargins(self._ancho(), 0, 0, 0)

    def _rueda(self, r, dy):
        self.num.scroll(0, dy) if dy else self.num.update(0, r.y(), self.num.width(), r.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        r = self.contentsRect()
        self.num.setGeometry(r.left(), r.top(), self._ancho(), r.height())

    def keyPressEvent(self, e):
        c = self.textCursor()
        if e.key() == Qt.Key_Tab and not c.hasSelection():
            c.insertText("    ")
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            l = c.block().text()
            s = l[:len(l) - len(l.lstrip())]
            super().keyPressEvent(e)
            self.textCursor().insertText(s + ("    " if l.rstrip().endswith((":", "{")) else ""))
        elif e.key() in (Qt.Key_Tab, Qt.Key_Backtab):
            a, b = c.selectionStart(), c.selectionEnd()
            c.beginEditBlock()
            bl, fin = self.document().findBlock(a), self.document().findBlock(b)
            while bl.isValid() and bl.blockNumber() <= fin.blockNumber():
                q = QTextCursor(bl)
                if e.key() == Qt.Key_Tab:
                    q.insertText("    ")
                else:
                    for _ in range(min(4, len(bl.text()) - len(bl.text().lstrip(" ")))):
                        q.deleteChar()
                bl = bl.next()
            c.endEditBlock()
        else:
            super().keyPressEvent(e)


class _Numeros(QWidget):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed = ed

    def paintEvent(self, e):
        p, ed = QPainter(self), self.ed
        p.setFont(ed.font())
        b = ed.firstVisibleBlock()
        y = ed.blockBoundingGeometry(b).translated(ed.contentOffset()).top() + ed.viewport().geometry().top() - ed.contentsRect().top()
        act = ed.textCursor().blockNumber()
        while b.isValid() and y < self.height():
            p.setPen(theme.color("ac" if b.blockNumber() == act else "dim"))
            h = ed.blockBoundingRect(b).height()
            p.drawText(QRectF(0, y, self.width() - 10, h), Qt.AlignRight | Qt.AlignVCenter, str(b.blockNumber() + 1))
            y += h
            b = b.next()


class Colores(QSyntaxHighlighter):
    def __init__(self, doc, lexer):
        super().__init__(doc)
        self.lexer = lexer

    def highlightBlock(self, t):
        from pygments.token import Comment, Keyword, Name, Number, String
        if self.lexer is None or len(t) > 4000:
            return
        # las cadenas y comentarios de varias líneas se siguen con el estado del bloque
        pend, i = self.previousBlockState(), 0
        for n, (a, b) in enumerate((('"""', '"""'), ("'''", "'''"), ("/*", "*/")), 1):
            if pend == n:
                f = t.find(b)
                fin = len(t) if f < 0 else f + len(b)
                self._f(0, fin, "dim", True)
                if f < 0:
                    return self.setCurrentBlockState(n)
                i = fin
        self.setCurrentBlockState(0)
        for pos, tk, v in self.lexer.get_tokens_unprocessed(t[i:]):
            c = "dim" if tk in Comment else "warm" if tk in String else "alt" if tk in Keyword else "ac" if tk in Name.Function or tk in Name.Class or tk in Name.Decorator or tk in Name.Tag else "warm" if tk in Number else None
            if c:
                self._f(pos + i, len(v), c, tk in Comment)
        for n, (a, b) in enumerate((('"""', '"""'), ("'''", "'''"), ("/*", "*/")), 1):
            k = t.find(a, i)
            if k >= 0 and t.find(b, k + 3) < 0 and t[i:].count(a) % 2:
                self._f(k, len(t) - k, "dim", True)
                self.setCurrentBlockState(n)

    def _f(self, a, n, c, cur=False):
        f = QTextCharFormat()
        f.setForeground(theme.color(c))
        f.setFontItalic(cur)
        self.setFormat(a, n, f)


class Documento(QWidget):
    """Una pestaña: documento por páginas o código."""
    cambio = Signal()

    def __init__(self, app, ruta=None, codigo=False):
        super().__init__()
        self.app, self.ruta, self.codigo = app, ruta, codigo
        self.pg = dict(hoja="Carta", ancho=21.59, alto=27.94, izq=2.5, der=2.5, sup=2.0, inf=2.0, encabezado="", numerar=False)
        if codigo:
            self.ed = Codigo()
            self.doc = self.ed.document()
            self.col = Colores(self.doc, None)
            self._lexer()
            self.ed.cursorPositionChanged.connect(app.al_mover)
            self.setLayout(V(self.ed))
        else:
            self.item = Hoja(self)
            self.doc = self.item.document()
            self.doc.setUndoRedoEnabled(True)
            self.doc.setDocumentMargin(0)
            f = QFont(FUENTE)
            f.setPointSizeF(12)
            self.doc.setDefaultFont(f)
            self.orto = Ortografo(self.doc)
            self.esc = QGraphicsScene(self)
            self.esc.addItem(self.item)
            self.vista = Vista(self)
            self.vista.setScene(self.esc)
            self.rh, self.rv = Regla(self), Regla(self, True)
            self.setLayout(V(H(24, (self.rh, 1), g=0), (H(self.rv, (self.vista, 1), g=0), 1), g=0))
            self.esc.changed.connect(lambda _: self.reglas())
            self.doc.cursorPositionChanged.connect(lambda _: app.al_mover())
            self.doc.documentLayout().pageCountChanged.connect(lambda _: self._escena())
            self.hoja()
            ortografia.cargar("es_MX", lambda o=self.orto: isValid(o) and QTimer.singleShot(0, o, o.rehighlight))
        self.doc.contentsChanged.connect(self.cambio)
        self.doc.setModified(False)
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(app.refrescar)
        self.cambio.connect(lambda: self._t.start(350))

    # --- hoja
    def hoja(self):
        g = self.pg
        mod = self.doc.isModified()
        self.doc.setPageSize(QSizeF(g["ancho"] * CM, g["alto"] * CM))
        f = self.doc.rootFrame().frameFormat()
        f.setLeftMargin(g["izq"] * CM)
        f.setRightMargin(g["der"] * CM)
        f.setTopMargin(g["sup"] * CM)
        f.setBottomMargin(g["inf"] * CM)
        self.doc.rootFrame().setFrameFormat(f)
        self.doc.setModified(mod)
        self._escena()

    def _escena(self):
        g = self.pg
        self.esc.setSceneRect(-14, -10, g["ancho"] * CM + 28, self.doc.pageCount() * g["alto"] * CM + 30)
        self.reglas()

    def reglas(self):
        if not self.codigo:
            self.rh.update()
            self.rv.update()

    def margen(self, p, n, A):
        """Encabezado y número de página, igual en pantalla y en el PDF."""
        g = self.pg
        if not (g["encabezado"] or g["numerar"]):
            return
        f = QFont(FUENTE)
        f.setPixelSize(12)  # en píxeles de hoja: así mide igual en pantalla y en el PDF
        p.setFont(f)
        p.setPen(QColor("#6b6b6b"))
        W = g["ancho"] * CM
        for i in range(n):
            if g["encabezado"]:
                p.drawText(QRectF(g["izq"] * CM, i * A + g["sup"] * CM * .35, W - (g["izq"] + g["der"]) * CM, 20), Qt.AlignRight, g["encabezado"])
            if g["numerar"]:
                p.drawText(QRectF(0, (i + 1) * A - g["inf"] * CM * .62, W, 20), Qt.AlignHCenter, str(i + 1))

    # --- cursor
    def cursor(self):
        return self.ed.textCursor() if self.codigo else self.item.textCursor()

    def poner_cursor(self, c):
        (self.ed if self.codigo else self.item).setTextCursor(c)
        self.ver_cursor()

    def ver_cursor(self):
        if self.codigo:
            return self.ed.ensureCursorVisible()
        c = self.item.textCursor()
        r = self.doc.documentLayout().blockBoundingRect(c.block())
        l = c.block().layout().lineForTextPosition(c.position() - c.block().position())
        if l.isValid():
            r = QRectF(r.x(), r.y() + l.y(), 10, l.height())
        self.vista.ensureVisible(r, 20, 60)

    def foco(self):
        if self.codigo:
            self.ed.setFocus()
        else:
            self.vista.setFocus()
            self.item.setFocus()

    def _lexer(self):
        from pygments.lexers import get_lexer_for_filename
        from pygments.util import ClassNotFound
        try:
            self.col.lexer = get_lexer_for_filename(self.ruta or "x.txt")
        except ClassNotFound:
            self.col.lexer = None
        self.col.rehighlight()

    # --- portapapeles
    def pegar(self, plano=False):
        m, c = QGuiApplication.clipboard().mimeData(), self.cursor()
        if self.codigo:
            return self.ed.paste()
        if m.hasImage() and not m.hasHtml() and not plano:
            return self.imagen(QImage(m.imageData()))
        if m.hasHtml() and not plano:
            c.insertFragment(QTextDocumentFragment.fromHtml(m.html()))
        elif m.hasText():
            c.insertText(m.text())
        self.ver_cursor()

    def copiar(self, cortar=False):
        if self.codigo:
            return self.ed.cut() if cortar else self.ed.copy()
        c = self.cursor()
        if c.hasSelection():
            from PySide6.QtCore import QMimeData
            m = QMimeData()
            m.setHtml(c.selection().toHtml())
            m.setText(c.selection().toPlainText())
            QGuiApplication.clipboard().setMimeData(m)
            if cortar:
                c.removeSelectedText()

    def imagen(self, im, ancho=None):
        if im.isNull():
            return
        n = f"img{time.time_ns()}.png"
        if im.width() > 2200:
            im = im.scaledToWidth(2200, Qt.SmoothTransformation)
        self.doc.addResource(QTextDocument.ImageResource, QUrl(n), im)
        f = QTextImageFormat()
        f.setName(n)
        g = self.pg
        f.setWidth(min(ancho or im.width(), (g["ancho"] - g["izq"] - g["der"]) * CM - 2))
        self.cursor().insertImage(f)

    def html(self):
        """HTML con las imágenes dentro, para la sesión y para exportar."""
        import base64
        from PySide6.QtCore import QBuffer, QByteArray
        h, b = self.doc.toHtml(), self.doc.begin()
        vistos = set()
        while b.isValid():
            it = b.begin()
            while not it.atEnd():
                f = it.fragment().charFormat()
                if f.isImageFormat():
                    vistos.add(f.toImageFormat().name())
                it += 1
            b = b.next()
        for n in vistos:
            if not n.startswith("data:"):
                im = self.doc.resource(QTextDocument.ImageResource, QUrl(n))
                if im is not None and not im.isNull():
                    a = QByteArray()
                    q = QBuffer(a)
                    q.open(QBuffer.WriteOnly)
                    im.save(q, "PNG")
                    h = h.replace(f'"{n}"', f'"data:image/png;base64,{base64.b64encode(bytes(a)).decode()}"')
        return h

    def contextual(self, e):
        c = self.cursor()
        if not c.hasSelection():
            p = self.doc.documentLayout().hitTest(e.pos(), Qt.FuzzyHit)
            c.setPosition(max(0, p))
            self.item.setTextCursor(c)
            c.select(QTextCursor.WordUnderCursor)
        pal, ops = c.selectedText(), []
        if pal and self.orto.on and ortografia.PALABRA.fullmatch(pal) and not ortografia.bien(pal, self.orto.idioma):
            ops += [(s, "ok", lambda s=s: c.insertText(s)) for s in ortografia.sugerencias(pal, self.orto.idioma)]
            ops += [(f"Añadir «{pal}» al diccionario", "mas", lambda: (ortografia.aprender(pal), self.orto.rehighlight())), None]
        ops += [("Cortar", None, lambda: self.copiar(True)), ("Copiar", "copiar", self.copiar), ("Pegar", None, self.pegar), ("Pegar sin formato", None, lambda: self.pegar(True))]
        if self.cursor().currentTable():
            ops += [None] + self.app.ops_tabla()
        ops += [None, ("Traducir selección", "traductor", lambda: bus.abrir("traductor", "traducir_texto", self.cursor().selectedText().replace("\u2029", "\n")))] if self.cursor().hasSelection() else []
        menu(self, *ops).exec(e.screenPos())


class HackerEditor(Pagina):
    def __init__(self):
        super().__init__()
        self._mudo = False
        self.ruta_l, self.guardado = lab("", "grande"), dim()
        self.pest = QTabBar()
        self.pest.setDrawBase(False)
        self.pest.setTabsClosable(True)
        self.pest.setMovable(True)
        self.pest.setExpanding(False)
        self.docs = QStackedWidget()
        self.pest.currentChanged.connect(self._ir)
        self.pest.tabCloseRequested.connect(self.cerrar)
        self.pest.tabMoved.connect(self._movida)
        # barra 1
        B = lambda i, t, f, **k: ib(i, t, f, d=32, z=16, **k)
        b1 = H(B("mas", "Documento nuevo (Ctrl+N)", self.nuevo), B("archivos", "Abrir (Ctrl+O)", self.abrir), B("guardar", "Guardar (Ctrl+S)", self.guardar), sep_v(),
               B("deshacer", "Deshacer (Ctrl+Z)", lambda: self.d().doc.undo()), B("rehacer", "Rehacer (Ctrl+Mayús+Z)", lambda: self.d().doc.redo()), sep_v(),
               B("lupa", "Buscar y reemplazar (Ctrl+F)", self.ver_busqueda), B("texto", "Quitar formato", self.sin_formato), sep_v(),
               B("img", "Insertar imagen", self.insertar_imagen), B("tabla", "Insertar tabla", self.insertar_tabla), B("enlace", "Insertar enlace", self.insertar_enlace), None,
               btn("TXT", "baja", lambda: self.exportar("txt")), btn("ODT", "baja", lambda: self.exportar("odt")), pri("PDF", "baja", lambda: self.exportar("pdf")), g=3)
        # barra 2
        self.c_est, self.c_fam, self.c_tam, self.c_int = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.c_est.addItems([e[0] for e in ESTILOS])
        self.c_est.activated.connect(self.aplicar_estilo)
        fams = [f for f in QFontDatabase.families() if not f.startswith(".")]
        prim = [f for f in (FUENTE, "Literata", "Inter", "JetBrains Mono", "Special Elite", "Caveat", "Liberation Serif", "DejaVu Sans") if f in fams]
        self.c_fam.addItems(prim + [f for f in fams if f not in prim])
        self.c_fam.setMaximumWidth(190)
        self.c_fam.textActivated.connect(lambda f: self.formato(lambda x: x.setFontFamilies([f])))
        self.c_tam.setEditable(True)
        self.c_tam.setFixedWidth(74)
        self.c_tam.addItems([str(x) for x in (8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 36, 48, 72)])
        self.c_tam.textActivated.connect(self._tam)
        self.c_tam.lineEdit().returnPressed.connect(lambda: self._tam(self.c_tam.currentText()))
        self.c_int.addItems(["1", "1.15", "1.5", "2"])
        self.c_int.setToolTip("Interlineado")
        self.c_int.setFixedWidth(74)
        self.c_int.textActivated.connect(lambda t: self.parrafo(lambda b: b.setLineHeight(float(t) * 100, QTextBlockFormat.ProportionalHeight.value)))
        C = lambda i, t, f: ib(i, t, f, d=32, z=16, check=True)
        self.bN, self.bI, self.bU = C("B", "Negrita (Ctrl+B)", self.negrita), C("I", "Cursiva (Ctrl+I)", self.cursiva), C("U", "Subrayado (Ctrl+U)", self.subrayado)
        self.bal = [C(i, t, lambda a=a: self.alinear(a)) for i, t, a in (("ali", "A la izquierda", Qt.AlignLeft), ("alc", "Centrado", Qt.AlignHCenter), ("ald", "A la derecha", Qt.AlignRight), ("alj", "Justificado", Qt.AlignJustify))]
        self.b2 = caja(H(self.c_est, self.c_fam, self.c_tam, sep_v(), self.bN, self.bI, self.bU, B("gota", "Color de letra", self.color), B("lapiz", "Resaltar", self.resaltar), sep_v(), *self.bal, sep_v(),
                         B("lista", "Lista", lambda: self.lista(QTextListFormat.ListDisc)), B("der", "Más sangría", lambda: self.sangria(1)), B("izq", "Menos sangría", lambda: self.sangria(-1)), self.c_int, None, g=3))
        # búsqueda
        self.q, self.r = QLineEdit(), QLineEdit()
        self.q.setPlaceholderText("Buscar")
        self.r.setPlaceholderText("Reemplazar por")
        self.q.returnPressed.connect(self.sig)
        self.q.textChanged.connect(self._marcar)
        self.may, self.q_n = QCheckBox("Mayúsculas"), dim()
        self.bus_ = caja(H((self.q, 1), ib("arriba", "Anterior", lambda: self.sig(True), "sec"), ib("abajo", "Siguiente", self.sig, "sec"), self.q_n, (self.r, 1), btn("Reemplazar", None, self.reemplazar), btn("Todo", None, self.reemplazar_todo), self.may,
                           ib("x", "Cerrar búsqueda", lambda: self.bus_.hide())))
        self.bus_.hide()
        # panel
        self.panel = QStackedWidget()
        self.esq = V(g=1)
        self.info = {k: lab("") for k in ("Palabras", "Caracteres", "Párrafos", "Páginas", "Lectura")}
        p1 = V(self.esq, 14, h2("Documento"), *[H(dim(k), None, v) for k, v in self.info.items()], None, g=7)
        p2 = V(*[Boton(e[0], kind="lado", cb=lambda i=i: self.aplicar_estilo(i)) for i, e in enumerate(ESTILOS)], None, g=3)
        self.panel.addWidget(scroll(p1))
        self.panel.addWidget(scroll(p2))
        self.panel.addWidget(scroll(self._panel_pagina()))
        lado = caja(V(Seg(["Esquema", "Estilos", "Página"], self.panel.setCurrentIndex, llena=True), (self.panel, 1), g=10, m=(14, 0, 0, 0)))
        lado.setFixedWidth(262)
        self.lado = lado
        # pie
        self.cod = Interruptor(False, self._modo_codigo, "Modo código")
        self.zoom = Barra(50, 250, 100, self._zoom)
        self.zoom.setFixedWidth(120)
        self.zoom_l = dim("100 %")
        self.b_tel = btn("Textos del teléfono", "tel", lambda: menu(self, *self._textos()).exec(self.b_tel.mapToGlobal(self.b_tel.rect().bottomLeft())), "ghost")
        pie = H(None, dim("Modo código"), self.cod, 12, self.zoom, self.zoom_l)
        self.setLayout(V(H(self.ruta_l, self.guardado, None, self.b_tel, self.pest), self._menus(), b1, self.b2, self.bus_, (H((self.docs, 1), lado, g=0), 1), pie, g=5, m=(18, 6, 18, 6)))
        for k, f in (("Ctrl+N", self.nuevo), ("Ctrl+O", self.abrir), ("Ctrl+S", self.guardar), ("Ctrl+Shift+S", self.guardar_como), ("Ctrl+F", self.ver_busqueda), ("Ctrl+H", self.ver_busqueda), ("F3", self.sig),
                     ("Ctrl+B", self.negrita), ("Ctrl+I", self.cursiva), ("Ctrl+U", self.subrayado), ("Ctrl+P", self.imprimir), ("Ctrl+G", self.ir_linea), ("Ctrl+Shift+V", lambda: self.d().pegar(True)),
                     ("Ctrl+Shift+Z", lambda: self.d().doc.redo())):
            s = QShortcut(QKeySequence(k), self, activated=f)
            s.setContext(Qt.WidgetWithChildrenShortcut)
        self._a = QTimer(self)
        self._a.timeout.connect(self.guardar_sesion)
        self._a.start(8000)
        self._s = QTimer(self, interval=1500)
        self._s.timeout.connect(self._solo)
        self._s.start()
        self._restaurar()

    # ------------------------------------------------------------ menús
    def _menus(self):
        M = [("Archivo", lambda: [("Nuevo documento", "mas", self.nuevo), ("Nuevo archivo de código", "terminal", lambda: self._nueva(Documento(self, None, True))), ("Abrir…", "archivos", self.abrir), None, ("Guardar", "guardar", self.guardar), ("Guardar como…", None, self.guardar_como),
                                  None, *[(f"Exportar a {x.upper()}", "baja", lambda x=x: self.exportar(x)) for x in ("pdf", "odt", "txt", "html", "md")], None, ("Imprimir…", None, self.imprimir)]),
             ("Editar", lambda: [("Deshacer", "deshacer", lambda: self.d().doc.undo()), ("Rehacer", "rehacer", lambda: self.d().doc.redo()), None, ("Cortar", None, lambda: self.d().copiar(True)), ("Copiar", "copiar", lambda: self.d().copiar()), ("Pegar", None, lambda: self.d().pegar()),
                                 ("Pegar sin formato", None, lambda: self.d().pegar(True)), None, ("Buscar y reemplazar", "lupa", self.ver_busqueda), ("Ir a la línea…", None, self.ir_linea)]),
             ("Ver", lambda: [("Panel lateral", "lista", lambda: self.lado.setVisible(not self.lado.isVisible())), ("Ajustar al ancho", None, self.ajustar), ("Tamaño real", None, lambda: self.zoom.setValue(100)), ("Revisar ortografía", "ok", self._orto)]),
             ("Insertar", lambda: [("Imagen…", "img", self.insertar_imagen), ("Tabla…", "tabla", self.insertar_tabla), ("Enlace…", "enlace", self.insertar_enlace), ("Salto de página", None, self.salto), ("Línea horizontal", "linea", lambda: self.d().cursor().insertHtml("<hr/><p></p>")),
                                   ("Fecha de hoy", "calendario", self.fecha)]),
             ("Formato", lambda: [("Negrita", "B", self.negrita), ("Cursiva", "I", self.cursiva), ("Subrayado", "U", self.subrayado), ("Tachado", None, lambda: self.formato(lambda f: f.setFontStrikeOut(not self.d().cursor().charFormat().fontStrikeOut()))),
                                  ("Superíndice", None, lambda: self._indice(QTextCharFormat.AlignSuperScript)), ("Subíndice", None, lambda: self._indice(QTextCharFormat.AlignSubScript)), None, ("Lista con viñetas", "lista", lambda: self.lista(QTextListFormat.ListDisc)),
                                  ("Lista numerada", None, lambda: self.lista(QTextListFormat.ListDecimal)), None, ("Quitar formato", "texto", self.sin_formato)]),
             ("Estilos", lambda: [(e[0], None, lambda i=i: self.aplicar_estilo(i)) for i, e in enumerate(ESTILOS)]),
             ("Tabla", lambda: [("Insertar tabla…", "tabla", self.insertar_tabla), None, *self.ops_tabla()]),
             ("Herramientas", lambda: [("Traducir selección", "traductor", self._traducir), ("Contar palabras", None, self._contar), ("Insertar índice de títulos", "lista", self.indice), ("Idioma: español", None, lambda: self._idioma("es_MX")), ("Idioma: inglés", None, lambda: self._idioma("en_US"))]),
             ("Ayuda", lambda: [("Atajos de teclado", "acerca", self._atajos)])]
        h = H(g=0)
        for t, f in M:
            b = Boton(t, kind="ghost")
            b.setStyleSheet("QPushButton { min-height: 26px; padding: 0 9px; }")
            b.clicked.connect(lambda _=False, b=b, f=f: menu(self, *f()).exec(b.mapToGlobal(b.rect().bottomLeft())))
            h.addWidget(b)
        h.addStretch()
        return h

    def _atajos(self):
        aviso(self, "Atajos", "Ctrl+N nuevo · Ctrl+O abrir · Ctrl+S guardar\nCtrl+B negrita · Ctrl+I cursiva · Ctrl+U subrayado\nCtrl+F buscar · F3 siguiente · Ctrl+G ir a la línea\nCtrl+Mayús+V pegar sin formato\nCtrl y rueda del ratón cambia el zoom")

    def _panel_pagina(self):
        self.pg_w = {}
        hoja = QComboBox()
        hoja.addItems(list(HOJAS) + ["A medida"])
        hoja.currentTextChanged.connect(self._hoja)
        self.pg_w["hoja"] = hoja
        self.pg_ori = Seg(["Vertical", "Horizontal"], lambda _: self._hoja(self.pg_w["hoja"].currentText()), llena=True)
        fs = [H(dim("Tamaño"), (hoja, 1)), self.pg_ori, h2("Márgenes, en cm")]
        for k, n in (("izq", "Izquierdo"), ("der", "Derecho"), ("sup", "Superior"), ("inf", "Inferior")):
            s = QDoubleSpinBox()
            s.setRange(0, 8)
            s.setSingleStep(.25)
            s.setSuffix(" cm")
            s.valueChanged.connect(lambda v, k=k: self._pg(k, v))
            self.pg_w[k] = s
            fs.append(H(dim(n), None, s))
        e = QLineEdit()
        e.setPlaceholderText("Encabezado")
        e.textEdited.connect(lambda t: self._pg("encabezado", t))
        n = QCheckBox("Numerar páginas")
        n.toggled.connect(lambda v: self._pg("numerar", v))
        self.pg_w.update(encabezado=e, numerar=n)
        return V(*fs, h2("Encabezado y pie"), e, n, None, g=9)

    def _pg(self, k, v):
        d = self.d()
        if self._mudo or d.codigo:
            return
        d.pg[k] = v
        d.hoja()
        d.item.update()
        d.doc.setModified(True)

    def _hoja(self, n):
        if self._mudo or n not in HOJAS or self.d().codigo:
            return
        a, b = HOJAS[n]
        if self.pg_ori.i:
            a, b = b, a
        d = self.d()
        d.pg.update(hoja=n, ancho=a, alto=b)
        d.hoja()

    # ------------------------------------------------------------ pestañas
    def d(self) -> Documento:
        return self.docs.currentWidget()

    def _nueva(self, d, ir=True):
        self.docs.addWidget(d)
        self.pest.addTab("")
        i = self.pest.count() - 1
        d.cambio.connect(lambda: self._titulos())
        d.doc.modificationChanged.connect(lambda _: self._titulos())
        if ir:
            self.pest.setCurrentIndex(i)
            self._ir(i)
        self._titulos()
        return d

    def _titulos(self):
        for i in range(self.pest.count()):
            d = self.docs.widget(i)
            self.pest.setTabText(i, (os.path.basename(d.ruta) if d.ruta else "Sin título") + (" •" if d.doc.isModified() else ""))
        self.pest.setVisible(self.pest.count() > 1)
        d = self.d()
        if d:
            r = d.ruta.replace(str(Path.home()), "~") if d.ruta else "Sin título"
            self.ruta_l.setText(r if len(r) < 60 else "…" + r[-58:])
            if d.doc.isModified():
                self.guardado.setText("sin guardar")

    def _movida(self, a, b):
        w = self.docs.widget(a)
        self.docs.removeWidget(w)
        self.docs.insertWidget(b, w)
        self.docs.setCurrentIndex(self.pest.currentIndex())

    def _ir(self, i):
        if i < 0 or i >= self.docs.count():
            return
        self.docs.setCurrentIndex(i)
        d = self.d()
        self._mudo = True
        self.cod.setChecked(d.codigo)
        for k, w in self.pg_w.items():
            v = d.pg[k]
            w.setCurrentText(v) if k == "hoja" else w.setText(v) if k == "encabezado" else w.setChecked(v) if k == "numerar" else w.setValue(v)
        self.pg_ori.poner(int(d.pg["ancho"] > d.pg["alto"]))
        self._mudo = False
        self.b2.setVisible(not d.codigo)
        self._zoom(self.zoom.value())
        self._titulos()
        self.refrescar()
        self.al_mover()

    def nuevo(self):
        self._nueva(Documento(self)).foco()
        self.aplicar_estilo(0)
        self.d().doc.setModified(False)

    def cerrar(self, i):
        d = self.docs.widget(i)
        if d.doc.isModified() and not d.doc.isEmpty() and not confirma(self, "Cerrar sin guardar", "Este documento tiene cambios sin guardar.", "Cerrar sin guardar"):
            return
        self.docs.removeWidget(d)
        self.pest.removeTab(i)
        d.deleteLater()
        if not self.docs.count():
            self.nuevo()
        self._ir(self.pest.currentIndex())

    def _modo_codigo(self, v):
        if self._mudo or self.d().codigo == v:
            return
        d = self.d()
        if v and not d.doc.isEmpty() and d.doc.isModified() and not confirma(self, "Pasar a modo código", "El modo código guarda solo el texto, sin formato ni imágenes."):
            self._mudo = True
            self.cod.setChecked(False)
            self._mudo = False
            return
        n, i, t = Documento(self, d.ruta, v), self.pest.currentIndex(), d.doc.toPlainText()
        n.ed.setPlainText(t) if v else n.cursor().insertText(t)
        n.doc.setModified(d.doc.isModified())
        self.docs.removeWidget(d)
        self.docs.insertWidget(i, n)
        d.deleteLater()
        n.cambio.connect(self._titulos)
        self._ir(i)

    # ------------------------------------------------------------ abrir y guardar
    def abrir(self):
        for f in abrir_archivos(self, "Abrir documentos", Path.home(), "Documentos (*.odt *.docx *.txt *.md *.html *.htm *.rtf *.py *.js *.css *.json *.sh);;Todos (*)"):
            self.abrir_archivo(f)

    def abrir_archivo(self, f):
        for i in range(self.docs.count()):
            if self.docs.widget(i).ruta == f:
                return self.pest.setCurrentIndex(i)
        ext = Path(f).suffix.lower()
        suyo = sinc.es_texto(f)
        try:
            if ext in (".odt", ".docx", ".md") or suyo:
                d = Documento(self, f)
                if ext == ".odt":
                    h, pg = documento.odt_a_html(f)
                    d.pg.update(pg)
                    d.pg["hoja"] = next((n for n, (a, b) in HOJAS.items() if abs(min(a, b) - min(d.pg["ancho"], d.pg["alto"])) < .15 and abs(max(a, b) - max(d.pg["ancho"], d.pg["alto"])) < .15), "A medida")
                    d.doc.setHtml(h)
                elif suyo:
                    d.doc.setHtml(Path(f).read_text(encoding="utf-8", errors="replace"))
                    d.visto = sinc.lee("texto/" + Path(f).name)[1]
                elif ext == ".docx":
                    d.doc.setHtml(documento.docx_a_html(f))
                else:
                    d.doc.setMarkdown(Path(f).read_text(encoding="utf-8", errors="replace"))
                self._tinta(d)
                d.hoja()
            else:
                b = Path(f).read_bytes()
                if b"\0" in b[:4000]:
                    return falla(self, "No se puede abrir", f"{Path(f).name} no es un archivo de texto.")
                if len(b) > 20_000_000:
                    return falla(self, "No se puede abrir", "El archivo pasa de 20 MB.")
                t = b.decode("utf-8", "strict") if _utf8(b) else b.decode("cp1252", "replace")
                d = Documento(self, f, ext in documento.CODIGO)
                d.ed.setPlainText(t) if d.codigo else d.cursor().insertText(t)
        except Exception as e:
            return falla(self, "No se pudo abrir", f"{Path(f).name}: {e}")
        d.doc.clearUndoRedoStacks()
        v = self.d()
        self._nueva(d)
        d.doc.setModified(False)
        if v is not None and not v.ruta and v.doc.isEmpty():
            self.cerrar(self.docs.indexOf(v))
        self.guardado.setText("abierto")
        bus.reciente("editor", Path(f).name, "abrir_archivo", f)

    def _tinta(self, d):
        """El texto importado sin color explícito usa la tinta de la hoja, no la del tema."""
        d.item.setDefaultTextColor(QColor("#1b1b1b"))

    def abrir_texto(self, texto, titulo=None):
        d = self.d()
        if d is None or not d.doc.isEmpty() or d.codigo:
            self.nuevo()
        self.d().cursor().insertText(texto)
        self.d().foco()

    def guardar(self):
        d = self.d()
        if not d.ruta or Path(d.ruta).suffix.lower() in (".docx", ".rtf"):
            return self.guardar_como()
        return self._escribir(d, d.ruta)

    def guardar_como(self):
        d = self.d()
        r = guardar_como(self, "Guardar como", Path(d.ruta).with_suffix(".odt") if d.ruta and not d.codigo else d.ruta or Path.home() / self._sugerido(".txt" if d.codigo else ".odt"), "Todos (*)" if d.codigo else "ODT (*.odt);;Texto (*.txt);;Markdown (*.md);;HTML (*.html)")
        if not r:
            return False
        if not Path(r).suffix:
            r += ".txt" if d.codigo else ".odt"
        d.ruta = r
        if d.codigo:
            d._lexer()
        return self._escribir(d, r)

    def _sugerido(self, ext):
        t = self.d().doc.begin().text().strip()[:50]
        return ("".join(c for c in t if c.isalnum() or c in " -_") or "Documento") + ext

    # ------------------------------------------------------------ los textos que también están en el teléfono
    def _textos(self):
        import os as o
        try:
            l = sorted((e for e in o.scandir(sinc.textos()) if e.name.endswith(".html")), key=lambda e: -e.stat().st_mtime)[:25]
        except OSError:
            l = []
        d = self.d()
        return [("Texto nuevo para los dos…", "mas", self.texto_nuevo), *([("Pasar este documento a los textos del teléfono", "tel", self.texto_pasa)] if d and not d.codigo and not sinc.es_texto(d.ruta) and not d.doc.isEmpty() else []),
                *([None] if l else []), *[(e.name[:-5], "editor", lambda r=e.path: self.abrir_archivo(r)) for e in l]]

    def _texto_libre(self, n):
        n = sinc.limpio(n)[:80]
        r, i = os.path.join(sinc.textos(), n + ".html"), 2
        while os.path.exists(r):
            r, i = os.path.join(sinc.textos(), f"{n} {i}.html"), i + 1
        os.makedirs(sinc.textos(), exist_ok=True)
        return r

    def texto_nuevo(self):
        n, ok = QInputDialog.getText(self, "Texto para los dos", "Título:")
        if ok and n.strip():
            self.nuevo()
            self.d().ruta = self._texto_libre(n)
            self._escribir(self.d(), self.d().ruta)
            self._titulos()
            self.d().foco()

    def texto_pasa(self):
        d = self.d()
        d.ruta = self._texto_libre(Path(d.ruta).stem if d.ruta else self._sugerido(""))
        self._escribir(d, d.ruta)
        self.decir("Ya está en tus textos: el teléfono lo verá con el Puente encendido")

    def _solo(self):
        """Los textos compartidos se guardan solos, como en el teléfono."""
        for i in range(self.docs.count()):
            d = self.docs.widget(i)
            if not d.codigo and sinc.es_texto(d.ruta) and d.doc.isModified():
                self._escribir(d, d.ruta, solo=True)

    def del_telefono(self, r, t):
        """El teléfono cambió un texto que está abierto aquí."""
        d = next((self.docs.widget(i) for i in range(self.docs.count()) if self.docs.widget(i).ruta == r), None)
        if not d or d.codigo:
            return
        if d.doc.isModified():  # lo de aquí no se pierde: queda en otro archivo
            d.ruta = self._texto_libre(Path(r).stem + " (computadora)")
            self._escribir(d, d.ruta)
            return self.decir("El teléfono cambió este texto al mismo tiempo: lo tuyo quedó en una copia")
        if t is None:
            d.ruta = None
            d.doc.setModified(True)
            return self._titulos()
        p, v = d.cursor().position(), d.vista.verticalScrollBar().value()
        d.doc.setHtml(t)
        self._tinta(d)
        d.hoja()
        c = d.cursor()
        c.setPosition(min(p, max(0, d.doc.characterCount() - 1)))
        d.poner_cursor(c)
        d.vista.verticalScrollBar().setValue(v)
        d.visto = sinc.lee("texto/" + Path(r).name)[1]
        d.doc.setModified(False)
        self.guardado.setText(f"del teléfono {time.strftime('%H:%M')}")

    def _escribir(self, d, r, copia=False, solo=False):
        ext, tmp = Path(r).suffix.lower(), r + ".tmp"
        suyo = sinc.es_texto(r) and not d.codigo
        try:
            if ext == ".odt":
                w = QTextDocumentWriter(tmp, b"ODF")
                if not w.write(self._limpio(d)):
                    raise OSError(f"no se pudo escribir en {r}")
                niv, b = [], d.doc.begin()
                while b.isValid():
                    niv.append(b.blockFormat().headingLevel())
                    b = b.next()
                documento.pagina_en_odt(tmp, d.pg, d.pg["encabezado"], d.pg["numerar"], niv)
            elif ext == ".pdf":
                self._pdf(d, tmp)
            else:
                t = documento.html_limpio(d.html()) if suyo else d.html() if ext in (".html", ".htm") and not d.codigo else d.doc.toMarkdown() if ext == ".md" and not d.codigo else d.doc.toPlainText()
                Path(tmp).write_text(t + ("" if t.endswith("\n") or not t else "\n"), encoding="utf-8")
            os.replace(tmp, r)
            if suyo:
                d.visto = sinc.lee("texto/" + Path(r).name)[1]
                puente.toca_luego()
        except Exception as e:
            if solo:
                self.guardado.setText("sin guardar")
                return False
            falla(self, "No se pudo guardar", e)
            return False
        if not copia:
            d.doc.setModified(False)
            self.guardado.setText(f"guardado {time.strftime('%H:%M')}")
            if not solo:
                bus.reciente("editor", Path(r).name, "abrir_archivo", r)
            self._titulos()
        if not solo:
            self.decir(f"Guardado en {r}")
        return True

    def _limpio(self, d):
        return d.doc

    def exportar(self, ext):
        d = self.d()
        r = guardar_como(self, f"Exportar a {ext.upper()}", Path(d.ruta).with_suffix("." + ext) if d.ruta else Path.home() / self._sugerido("." + ext), f"{ext.upper()} (*.{ext})")
        if r:
            self._escribir(d, r if r.lower().endswith("." + ext) else f"{r}.{ext}", copia=True)

    def _pdf(self, d, r):
        w = QPdfWriter(r)
        w.setResolution(300)
        w.setCreator("PachiMicroOS 4.0")
        w.setTitle(Path(d.ruta).stem if d.ruta else self._sugerido(""))
        g = d.pg
        w.setPageLayout(QPageLayout(QPageSize(QSizeF(g["ancho"] * 10, g["alto"] * 10), QPageSize.Millimeter, "", QPageSize.ExactMatch), QPageLayout.Portrait, QMarginsF(0, 0, 0, 0)))
        self._pintar(d, w, w.newPage)

    def _pintar(self, d, disp, nueva):
        doc, g = d.doc, d.pg
        if d.codigo:  # copia paginada para imprimir
            doc = QTextDocument()
            f = QFont("JetBrains Mono")
            f.setPointSizeF(9)
            f.setPixelSize(12)
            doc.setDefaultFont(f)
            doc.setPlainText(d.doc.toPlainText())
            doc.setPageSize(QSizeF(g["ancho"] * CM, g["alto"] * CM))
            doc.setDocumentMargin(1.5 * CM)
        orto = getattr(d, "orto", None)
        on = orto and orto.on
        if on:  # los subrayados de ortografía no se imprimen
            orto.on = False
            orto.rehighlight()
        W, A = g["ancho"] * CM, g["alto"] * CM
        p = QPainter(disp)
        k = disp.width() / W
        from PySide6.QtGui import QAbstractTextDocumentLayout, QPalette
        for i in range(doc.pageCount()):
            if i:
                nueva()
            p.save()
            p.scale(k, k)
            p.translate(0, -i * A)
            c = QAbstractTextDocumentLayout.PaintContext()
            c.clip = QRectF(0, i * A, W, A)
            c.palette.setColor(QPalette.Text, QColor("#1b1b1b"))
            p.setClipRect(c.clip)
            doc.documentLayout().draw(p, c)
            p.restore()
            p.save()
            p.scale(k, k)
            p.translate(0, -i * A)
            p.setClipRect(QRectF(0, i * A, W, A))
            d.margen(p, doc.pageCount(), A)
            p.restore()
        p.end()
        if on:
            orto.on = True
            orto.rehighlight()

    def imprimir(self):
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter
        pr = QPrinter(QPrinter.HighResolution)
        pr.setFullPage(True)
        if QPrintDialog(pr, self).exec():
            self._pintar(self.d(), pr, pr.newPage)

    # ------------------------------------------------------------ formato
    def formato(self, f, palabra=True):
        d = self.d()
        if d.codigo:
            return
        x = QTextCharFormat()
        f(x)
        c = d.cursor()
        if not c.hasSelection():
            q = QTextCursor(c)
            q.select(QTextCursor.WordUnderCursor)
            if palabra and q.selectionStart() < c.position() < q.selectionEnd():
                q.mergeCharFormat(x)
        c.mergeCharFormat(x)
        d.item.setTextCursor(c)
        d.foco()
        self.al_mover()

    def negrita(self):
        n = self.d().cursor().charFormat().fontWeight() < 600
        self.formato(lambda f: f.setFontWeight(QFont.Bold if n else QFont.Normal))

    def cursiva(self):
        n = not self.d().cursor().charFormat().fontItalic()
        self.formato(lambda f: f.setFontItalic(n))

    def subrayado(self):
        n = not self.d().cursor().charFormat().fontUnderline()
        self.formato(lambda f: f.setFontUnderline(n))

    def _indice(self, a):
        n = self.d().cursor().charFormat().verticalAlignment() != a
        self.formato(lambda f: f.setVerticalAlignment(a if n else QTextCharFormat.AlignNormal))

    def _tam(self, t):
        try:
            v = min(400, max(4, float(t.replace(",", "."))))
        except ValueError:
            return
        self.formato(lambda f: f.setFontPointSize(v))

    def color(self):
        c = QColorDialog.getColor(QColor("#1b1b1b"), self, "Color de letra")
        if c.isValid():
            self.formato(lambda f: f.setForeground(c))

    def resaltar(self):
        act = self.d().cursor().charFormat().background().style() != Qt.NoBrush
        self.formato(lambda f: f.setBackground(Qt.transparent if act else QColor("#ffe27a")))

    def parrafo(self, f):
        d = self.d()
        if d.codigo:
            return
        b = QTextBlockFormat()
        f(b)
        c = d.cursor()
        c.mergeBlockFormat(b)
        d.foco()
        d.reglas()
        self.al_mover()

    def alinear(self, a):
        self.parrafo(lambda b: b.setAlignment(a))

    def sangria(self, n):
        c = self.d().cursor()
        l = c.currentList()
        if l:
            f = QTextListFormat(l.format())
            f.setIndent(max(1, f.indent() + n))
            c.createList(f)
        else:
            i = max(0, c.blockFormat().indent() + n)
            self.parrafo(lambda b: b.setIndent(i))

    def lista(self, estilo):
        c = self.d().cursor()
        if c.currentList() and c.currentList().format().style() == estilo:
            b = c.block()
            c.currentList().remove(b)
            self.parrafo(lambda f: f.setIndent(0))
        else:
            c.createList(estilo)
        self.d().foco()

    def sin_formato(self):
        c = self.d().cursor()
        if not c.hasSelection():
            c.select(QTextCursor.BlockUnderCursor)
        c.setCharFormat(QTextCharFormat())

    def aplicar_estilo(self, i):
        d = self.d()
        if d.codigo:
            return
        n, niv, t, neg, cur = ESTILOS[i]
        b, f = QTextBlockFormat(), QTextCharFormat()
        b.setHeadingLevel(niv)
        b.setTopMargin(14 if niv else 0)
        b.setBottomMargin(6 if niv else 8)
        b.setLeftMargin(CM if n == "Cita" else 0)
        b.setLineHeight(100 if niv or n == "Código" else 150, QTextBlockFormat.ProportionalHeight.value)
        f.setFontFamilies(["JetBrains Mono" if n == "Código" else FUENTE])
        f.setFontPointSize(t)
        f.setFontWeight(QFont.Bold if neg else QFont.Normal)
        f.setFontItalic(cur)
        c = d.cursor()
        c.beginEditBlock()
        c.mergeBlockFormat(b)
        q = QTextCursor(c)
        if not c.hasSelection():
            q.select(QTextCursor.BlockUnderCursor)
        q.mergeCharFormat(f)
        c.mergeBlockCharFormat(f)
        c.endEditBlock()
        c.setCharFormat(f) if not c.hasSelection() else None
        d.item.setTextCursor(c)
        d.foco()
        self.al_mover()

    def al_mover(self):
        """Pone la barra de formato de acuerdo con el cursor."""
        d = self.d()
        if d is None or self._mudo:
            return
        c = d.cursor()
        if not d.codigo:
            f, b = c.charFormat(), c.blockFormat()
            self.bN.setChecked(f.fontWeight() >= 600)
            self.bI.setChecked(f.fontItalic())
            self.bU.setChecked(f.fontUnderline())
            al = b.alignment() & Qt.AlignHorizontal_Mask
            for w, a in zip(self.bal, (Qt.AlignLeft, Qt.AlignHCenter, Qt.AlignRight, Qt.AlignJustify)):
                w.setChecked(bool(al == a or (a == Qt.AlignLeft and not al)))
            self.c_est.setCurrentIndex(b.headingLevel() if b.headingLevel() < 4 else 3)
            fam = (f.fontFamilies() or [d.doc.defaultFont().family()])
            self.c_fam.setCurrentText(fam[0] if fam else "")
            self.c_tam.setEditText(f"{f.fontPointSize() or d.doc.defaultFont().pointSizeF():g}")
            self.c_int.setCurrentText(f"{b.lineHeight() / 100:g}" if b.lineHeight() else "1")
            d.rh.update()
            d.ver_cursor()
            pag = int(d.doc.documentLayout().blockBoundingRect(c.block()).top() // (d.pg["alto"] * CM)) + 1
            self.decir(f"Página {pag} de {d.doc.pageCount()} · {'Español (México)' if d.orto.idioma == 'es_MX' else 'Inglés'}")
        else:
            d.ed.num.update()
            self.decir(f"Línea {c.blockNumber() + 1}, columna {c.positionInBlock() + 1} · {d.col.lexer.name if d.col.lexer else 'Texto'} · UTF-8")

    def refrescar(self):
        """Esquema y conteo."""
        d = self.d()
        if d is None:
            return
        t = d.doc.toPlainText()
        pal = len(t.split())
        for k, v in (("Palabras", pal), ("Caracteres", len(t)), ("Párrafos", sum(1 for x in t.split("\n") if x.strip())), ("Páginas", 1 if d.codigo else d.doc.pageCount())):
            self.info[k].setText(f"{v:,}".replace(",", " "))
        self.info["Lectura"].setText(f"{max(1, round(pal / 210))} min")
        vaciar(self.esq)
        b, hay = d.doc.begin(), 0
        while b.isValid() and hay < 200:
            n = b.blockFormat().headingLevel()
            tx = b.text().strip()
            if d.codigo and tx.startswith(("def ", "class ", "function ", "async def ")):
                n = 1 if not b.text()[:1].isspace() else 2
            if n and tx:
                w = Fila((lab(tx, corta=True), 1), m=(6 + (n - 1) * 14, 6, 6, 6))
                w.clic.connect(lambda p=b.position(): self._saltar(p))
                self.esq.addWidget(w)
                hay += 1
            b = b.next()
        if not hay:
            self.esq.addWidget(dim("Usa Título 1, 2 y 3 y aquí aparece el índice del documento.", wrap=True))

    def _saltar(self, p):
        c = self.d().cursor()
        c.setPosition(p)
        self.d().poner_cursor(c)
        self.d().foco()

    # ------------------------------------------------------------ insertar
    def insertar_imagen(self):
        f = abrir_archivos(self, "Insertar imagen", Path.home(), "Imágenes (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.svg)", False)
        if f and not self.d().codigo:
            self.d().imagen(QImage(f))

    def insertar_tabla(self):
        if self.d().codigo:
            return
        t, ok = QInputDialog.getText(self, "Insertar tabla", "Filas × columnas:", QLineEdit.Normal, "3 × 3")
        if ok:
            import re
            n = [int(x) for x in re.findall(r"\d+", t)][:2]
            if len(n) == 2:
                self.tabla(min(n[0], 200), min(n[1], 20))

    def tabla(self, f, c):
        x = QTextTableFormat()
        x.setCellPadding(5)
        x.setCellSpacing(0)
        x.setBorder(1)
        x.setBorderCollapse(True)
        x.setBorderBrush(QColor("#9a9a9a"))
        x.setWidth(QTextLength(QTextLength.PercentageLength, 100))
        x.setColumnWidthConstraints([QTextLength(QTextLength.PercentageLength, 100 / c)] * c)
        self.d().cursor().insertTable(f, c, x)

    def ops_tabla(self):
        t = self.d().cursor().currentTable() if not self.d().codigo else None
        cel = t.cellAt(self.d().cursor()) if t else None
        f = lambda g: (g if t else None)
        return [("Fila arriba", None, f(lambda: t.insertRows(cel.row(), 1))), ("Fila abajo", None, f(lambda: t.insertRows(cel.row() + 1, 1))), ("Columna a la izquierda", None, f(lambda: t.insertColumns(cel.column(), 1))),
                ("Columna a la derecha", None, f(lambda: t.insertColumns(cel.column() + 1, 1))), ("Unir celdas", None, f(lambda: t.mergeCells(self.d().cursor()))), ("Borrar fila", "basura", f(lambda: t.removeRows(cel.row(), 1))),
                ("Borrar columna", "basura", f(lambda: t.removeColumns(cel.column(), 1)))]

    def insertar_enlace(self):
        c = self.d().cursor()
        u, ok = QInputDialog.getText(self, "Insertar enlace", "Dirección:", QLineEdit.Normal, "https://")
        if ok and u and not self.d().codigo:
            f = QTextCharFormat()
            f.setAnchor(True)
            f.setAnchorHref(u)
            f.setForeground(QColor("#1a5fb4"))
            f.setFontUnderline(True)
            c.mergeCharFormat(f) if c.hasSelection() else c.insertText(u, f)

    def salto(self):
        c = self.d().cursor()
        b = QTextBlockFormat(c.blockFormat())
        b.setPageBreakPolicy(QTextFormat.PageBreak_AlwaysBefore)
        c.insertBlock(b)
        self.d().poner_cursor(c)

    def fecha(self):
        from core.ui import MESES
        a = time.localtime()
        self.d().cursor().insertText(f"{a.tm_mday} de {MESES[a.tm_mon - 1]} de {a.tm_year}")

    def indice(self):
        d, b, o = self.d(), self.d().doc.begin(), []
        while b.isValid():
            n = b.blockFormat().headingLevel()
            if n and b.text().strip():
                p = int(d.doc.documentLayout().blockBoundingRect(b).top() // (d.pg["alto"] * CM)) + 1
                o.append("    " * (n - 1) + b.text().strip() + f"  ·  {p}")
            b = b.next()
        if o:
            d.cursor().insertText("\n".join(o) + "\n")
        else:
            self.decir("No hay títulos todavía. Marca alguno con el estilo Título 1.")

    # ------------------------------------------------------------ buscar
    def ver_busqueda(self):
        self.bus_.show()
        s = self.d().cursor().selectedText()
        if s and "\u2029" not in s:
            self.q.setText(s)
        self.q.setFocus()
        self.q.selectAll()

    def _op_b(self, atras=False):
        o = QTextDocument.FindFlag(0)
        if atras:
            o |= QTextDocument.FindBackward
        if self.may.isChecked():
            o |= QTextDocument.FindCaseSensitively
        return o

    def _marcar(self, t=""):
        t = self.q.text()
        x = self.d().doc.toPlainText()
        n = (x.count(t) if self.may.isChecked() else x.lower().count(t.lower())) if t else 0
        self.q_n.setText(f"{n} veces" if n != 1 else "1 vez")

    def sig(self, atras=False):
        d, t = self.d(), self.q.text()
        if not t:
            return False
        c = d.doc.find(t, d.cursor(), self._op_b(atras))
        if c.isNull():
            q = QTextCursor(d.doc)
            if atras:
                q.movePosition(QTextCursor.End)
            c = d.doc.find(t, q, self._op_b(atras))
        if c.isNull():
            self.decir(f"No encontré «{t}»")
            return False
        d.poner_cursor(c)
        return True

    def reemplazar(self):
        c, t = self.d().cursor(), self.q.text()
        s = c.selectedText()
        if t and (s == t if self.may.isChecked() else s.lower() == t.lower()):
            c.insertText(self.r.text())
        self.sig()

    def reemplazar_todo(self):
        d, t, n = self.d(), self.q.text(), 0
        if not t:
            return
        c = QTextCursor(d.doc)
        c.beginEditBlock()
        while True:
            q = d.doc.find(t, c, self._op_b())
            if q.isNull():
                break
            p = q.selectionStart()
            q.insertText(self.r.text())
            c.setPosition(p + len(self.r.text()))
            n += 1
        c.endEditBlock()
        self._marcar()
        self.decir(f"{n} cambio{'s' if n != 1 else ''}")

    def ir_linea(self):
        n, ok = QInputDialog.getInt(self, "Ir a la línea", "Línea:", 1, 1, self.d().doc.blockCount())
        if ok:
            self._saltar(self.d().doc.findBlockByNumber(n - 1).position())

    # ------------------------------------------------------------ varios
    def _zoom(self, v):
        self.zoom_l.setText(f"{v} %")
        d = self.d()
        if d is None:
            return
        if d.codigo:
            f = QFont("JetBrains Mono")
            f.setPixelSize(round(14 * v / 100))
            d.ed.setStyleSheet(f"QPlainTextEdit {{ font-family: '{theme.family()}'; font-size: {f.pixelSize()}px; }}")
            d.ed._margen()
        else:
            d.vista.resetTransform()
            d.vista.scale(v / 100, v / 100)
            d.reglas()

    def ajustar(self):
        d = self.d()
        if not d.codigo:
            self.zoom.setValue(int((d.vista.width() - 30) / (d.pg["ancho"] * CM) * 100))

    def _orto(self):
        d = self.d()
        if not d.codigo:
            d.orto.on = not d.orto.on
            d.orto.rehighlight()
            self.decir("Ortografía activada" if d.orto.on else "Ortografía apagada")

    def _idioma(self, i):
        d = self.d()
        if not d.codigo:
            d.orto.idioma = i
            ortografia.cargar(i, lambda: QTimer.singleShot(0, d.orto, d.orto.rehighlight))

    def _traducir(self):
        t = self.d().cursor().selectedText().replace("\u2029", "\n") or self.d().doc.toPlainText()
        bus.abrir("traductor", "traducir_texto", t)

    def _contar(self):
        s = self.d().cursor().selectedText()
        t = s or self.d().doc.toPlainText()
        aviso(self, "Palabras", f"{'Selección' if s else 'Documento'}: {len(t.split())} palabras, {len(t)} caracteres, {len(t.replace(' ', ''))} sin espacios.")

    # ------------------------------------------------------------ sesión
    def guardar_sesion(self):
        o = []
        for i in range(self.docs.count()):
            d = self.docs.widget(i)
            x = dict(path=d.ruta, codigo=d.codigo, pg=d.pg)
            if d.doc.isModified() or not d.ruta:
                if d.doc.isEmpty():
                    continue
                x["content" if d.codigo else "html"] = d.doc.toPlainText() if d.codigo else d.html()
            o.append(x)
        if o != getattr(self, "_ses", None):
            self._ses = o
            bus.guardar_json(SESION, o)

    def _restaurar(self):
        for x in bus.leer_json(SESION, []):
            r = x.get("path")
            if "html" in x or x.get("content"):  # lo que quedó sin guardar
                d = Documento(self, r, x.get("codigo", "html" not in x and bool(r)))
                d.pg.update(x.get("pg") or {})
                if d.codigo:
                    d.ed.setPlainText(x["content"])
                elif "html" in x:
                    d.doc.setHtml(x["html"])
                else:
                    d.cursor().insertText(x["content"])
                if not d.codigo:
                    d.hoja()
                self._nueva(d)
                d.doc.setModified(True)
            elif r and os.path.exists(r):
                self.abrir_archivo(r)
        if not self.docs.count():
            self.nuevo()

    def closeEvent(self, e):
        self._a.stop()
        self._s.stop()
        self._solo()
        self.guardar_sesion()  # nada se pierde: lo no guardado vuelve al abrir
        super().closeEvent(e)


def _utf8(b):
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False
