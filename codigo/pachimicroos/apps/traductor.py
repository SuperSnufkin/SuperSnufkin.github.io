"""Traductor: texto, documentos e imágenes, todo dentro de tu equipo con los modelos libres de Mozilla."""
import os
import time
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QPlainTextEdit, QStackedWidget, QWidget

from core import bus, foto, theme, traduce
from core.paths import data_file
from core.ui import Barra, Buscar, Fila, H, Icono, Pagina, Rejilla, Seg, V, abrir_archivos, btn, cabeza, caja, confirma, dim, guardar_como, h2, ib, lab, menu, pri, scroll, tam, tarea, vaciar

DATOS = data_file("traductor.json")
MAX = 20000


class Campo(QPlainTextEdit):
    suelta = Signal(str)

    def __init__(self, pista, leer=False):
        super().__init__()
        self.setPlaceholderText(pista)
        self.setAccessibleName(pista)
        self.setReadOnly(leer)
        self.setStyleSheet("QPlainTextEdit { background: transparent; border: 0; padding: 0; }")
        self.setMinimumWidth(180)
        self._letra()
        self.textChanged.connect(self._letra)
        theme.manager.changed.connect(self._letra)

    def _letra(self):
        """Poco texto se ve grande; mucho, normal."""
        n = len(self.toPlainText())
        f = self.font()
        z = theme.font_size() + (7 if n < 140 else 4 if n < 500 else 1)
        if f.pointSizeF() != z * .75:
            f.setPointSizeF(z * .75)
            self.setFont(f)
            self.document().setDefaultFont(f)

    def insertFromMimeData(self, m):
        f = [u.toLocalFile() for u in m.urls() if u.isLocalFile()]
        self.suelta.emit(f[0]) if f and not self.isReadOnly() else super().insertFromMimeData(m)


class Lamina(QWidget):
    """La foto con cada párrafo leído marcado, o con la traducción encima."""

    def __init__(self):
        super().__init__()
        self.im, self.l, self.tr, self.ver = None, [], [], True
        self.setMinimumSize(240, 200)

    def poner(self, im, l=(), tr=()):
        self.im, self.l, self.tr = im, l, tr
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if self.im is None:
            p.setPen(theme.color("dim"))
            p.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, "Abre o suelta aquí la foto de un letrero,\nuna página o una captura.\nTambién puedes pegarla con Ctrl+V.")
            return
        k = min(self.width() / self.im.width(), self.height() / self.im.height())
        x0, y0 = (self.width() - self.im.width() * k) / 2, (self.height() - self.im.height() * k) / 2
        p.drawImage(QRectF(x0, y0, self.im.width() * k, self.im.height() * k), self.im)
        for i, (_, (x, y, w, h)) in enumerate(self.l):
            r = QRectF(x0 + x * k - 4, y0 + y * k - 3, w * k + 8, h * k + 6)
            if self.ver and i < len(self.tr):
                f = p.font()
                z = 40
                while z > 7:  # la letra más grande que quepa
                    f.setPixelSize(z)
                    p.setFont(f)
                    if p.boundingRect(r.adjusted(4, 2, -4, -2), Qt.TextWordWrap, self.tr[i]).height() <= r.height() + 2:
                        break
                    z -= 1
                r.setHeight(max(r.height(), p.boundingRect(r.adjusted(4, 2, -4, -2), Qt.TextWordWrap, self.tr[i]).height() + 6))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(8, 14, 12, 232))
                p.drawRoundedRect(r, 5, 5)
                p.setPen(QColor("#ffffff"))
                p.drawText(r.adjusted(4, 2, -4, -2), Qt.TextWordWrap | Qt.AlignVCenter, self.tr[i])
            else:
                p.setPen(theme.color("ac"))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r, 5, 5)


class Traductor(Pagina):
    def __init__(self):
        super().__init__()
        self.d = {"de": "", "a": "en", "hist": [], "cerca": ["es", "en"], **bus.leer_json(DATOS, {})}
        self.turno, self.det, self.voz, self.doc, self.img, self.baja = 0, "", None, None, None, {}
        self.setAcceptDrops(True)
        self._arma()
        self.t = QTimer(self, singleShot=True, interval=350)
        self.t.timeout.connect(self.traducir)
        self.g = QTimer(self, singleShot=True, interval=2500)
        self.g.timeout.connect(self._recuerda)
        self._lenguas()
        self._historial()
        self._palabras()
        self._idiomas()
        self.decir("Sin conexión · el texto no sale de tu equipo", "Modelos de Mozilla")

    # ------------------------------------------------------------ interfaz
    def _arma(self):
        self.modo = Seg(["Texto", "Documento", "Imagen"], self._modo)
        self.s_de, self.s_a = H(g=0), H(g=0)
        b_c = ib("rep", "Intercambiar idiomas", self.cambia, "pri", 38)
        self.barra = H((caja(H(self.s_de, None)), 1), b_c, (caja(H(None, self.s_a)), 1), g=10)
        self.o = Campo("Escribe o pega el texto")
        self.o.textChanged.connect(self._escribe)
        self.o.suelta.connect(self.abrir_ruta)
        self.r = Campo("Aquí aparece la traducción", True)
        self.cta = dim(f"0 / {MAX}")
        self.b_v1, self.b_v2 = ib("vol", "Escuchar", lambda: self._oye(self.o.toPlainText(), self._de(), self.b_v1)), ib("vol", "Escuchar la traducción", lambda: self._oye(self.r.toPlainText(), self.d["a"], self.b_v2))
        self.b_e = ib("estrella", "Guardar en favoritas", self._estrella)
        cop = lambda w: (QApplication.clipboard().setText(w.toPlainText()), self.decir("Copiado"))
        izq = caja(V((self.o, 1), H(self.b_v1, ib("copiar", "Copiar", lambda: cop(self.o)), ib("archivos", "Abrir un archivo…", self.abrir), ib("x", "Limpiar", self.o.clear), None, self.cta, g=4), g=6, m=(18, 16, 14, 10)), role="card")
        der = caja(V((self.r, 1), H(self.b_v2, ib("copiar", "Copiar la traducción", lambda: cop(self.r)), self.b_e, None, btn("Enviar al editor", "editor", lambda: bus.abrir("editor", "abrir_texto", self.r.toPlainText()), "ghost"), g=4), g=6, m=(18, 16, 14, 10)), "up")
        der.setStyleSheet('QFrame[fondo="up"] { border-radius: 12px; }')
        for w in (izq, der):
            w.setMinimumHeight(230)
        self.l_h, self.l_p, self.l_i = V(g=0), V(g=0), V(g=0)
        self.rj = Rejilla(300, 26, 3)
        self.rj.poner([caja(V(H(h2("Historial"), None, ib("basura", "Borrar el historial (las favoritas se quedan)", self._borra_h, d=26, z=13)), self.l_h, None, g=4)),
                       caja(V(h2("Mis palabras"), self.l_p, btn("Añadir palabra", "mas", self._nueva_p, "ghost"), None, g=4)), caja(V(h2("Idiomas"), self.l_i, btn("Ver todos", "lista", self._todos, "ghost"), None, g=4))])
        texto = scroll(V(H((izq, 1), (der, 1), g=12), 6, self.rj, None, g=8, m=(0, 0, 6, 0)))
        # documento
        self.d_n, self.d_s = lab("Ningún documento", "b", z=3, corta=True), dim("Texto, Markdown, subtítulos, HTML, EPUB, Word (.docx), OpenDocument (.odt) y PDF.", wrap=True)
        self.d_b = Barra(0, 1000, 0)
        self.d_b.setEnabled(False)
        self.d_b.hide()
        self.b_doc = pri("Traducir y guardar…", "traductor", self.documento)
        self.b_doc.setEnabled(False)
        self.d_r = H(g=8)
        doc = V(None, H(None, (caja(V(H(Icono("editor", 40, "ac"), (V(self.d_n, self.d_s, g=4), 1), g=18), self.d_b, H(btn("Elegir documento…", "archivos", self.abrir), self.b_doc, None), self.d_r, g=16, m=(28, 26, 28, 24)), role="card"), 6), None), None, None)
        # imagen
        self.lam, self.i_r = Lamina(), Campo("El texto de la imagen, traducido", True)
        self.b_ver = btn("Traducción encima", "ojo", lambda: (setattr(self.lam, "ver", self.b_ver.isChecked()), self.lam.update()), check=True)
        self.b_ver.setChecked(True)
        ima = H((caja(V((self.lam, 1), H(btn("Abrir imagen…", "darkroom", self.abrir), btn("Pegar", "copiar", self._pega), self.b_ver, None), g=10, m=(14, 14, 14, 12)), role="card"), 3), (caja(V((self.i_r, 1), H(ib("copiar", "Copiar", lambda: cop(self.i_r)), ib("vol", "Escuchar", lambda: self._oye(self.i_r.toPlainText(), self.d["a"])), None, btn("Enviar al editor", "editor", lambda: bus.abrir("editor", "abrir_texto", self.i_r.toPlainText()), "ghost")), g=6, m=(18, 16, 14, 10)), role="card"), 2), g=12)
        self.pila = QStackedWidget()
        for l in (None, doc, ima):
            if l is None:
                self.pila.addWidget(texto)
            else:
                w = QWidget()
                w.setLayout(l)
                self.pila.addWidget(w)
        self.setLayout(V(cabeza("traductor", self.modo), self.barra, (self.pila, 1), g=12, m=(20, 8, 20, 14)))

    def _modo(self, i):
        self.pila.setCurrentIndex(i)

    def _lenguas(self):
        """Los idiomas que más usas, a la vista; el resto en el menú."""
        c = [k for k in dict.fromkeys([*self.d["cerca"], "es", "en"]) if k in traduce.NOMBRES][:3]
        for k in (self.d["de"], self.d["a"]):
            if k and k not in c:
                c = [k] + c[:2]
        c = sorted(c, key=list(traduce.NOMBRES).index)
        for lay, cur, det, pon in ((self.s_de, self.d["de"], True, self._pon_de), (self.s_a, self.d["a"], False, self._pon_a)):
            vaciar(lay)
            ks = ([""] if det else []) + c
            s = Seg([("Detectar" if not k else traduce.nombre(k)) for k in ks] + ["Más"], None, ks.index(cur))
            b = s

            def elige(i, ks=ks, cur=cur, pon=pon, b=b):
                if i < len(ks):
                    return pon(ks[i])
                b.poner(ks.index(cur))
                inst = [k for k in traduce.idiomas() if traduce.instalado(k)]
                menu(self, *[(traduce.nombre(k), "ok" if k == cur else None, lambda k=k: pon(k)) for k in inst if k not in ks], None, ("Descargar otro idioma…", "baja", self._todos)).exec(b.mapToGlobal(b.rect().bottomRight()))
            s._cb = elige
            lay.addWidget(s)
            for j, x in enumerate(s.findChildren(type(self.b_e))):
                x.clicked.disconnect()
                x.clicked.connect(lambda _=False, j=j, s=s, e=elige: (s.poner(j), e(j)))

    def _usa(self, k):
        if k:
            self.d["cerca"] = [k] + [x for x in self.d["cerca"] if x != k][:5]

    def _pon_de(self, k):
        if k and k == self.d["a"]:
            self.d["a"] = self.d["de"] or ("en" if k == "es" else "es")
        self.d["de"] = k
        self._usa(k)
        self._tras()

    def _pon_a(self, k):
        if k == self._de():
            self.d["de"] = self.d["a"]
        self.d["a"] = k
        self._usa(k)
        self._tras()

    def _tras(self):
        QTimer.singleShot(0, self._lenguas)
        if self.modo.i == 2 and self.img:
            self._lee_img()
        else:
            self.traducir()

    def _de(self):
        return self.d["de"] or self.det or "es"

    def cambia(self):
        de, a, r = self._de(), self.d["a"], self.r.toPlainText()
        self.d["de"], self.d["a"] = a, de
        if r:
            self.o.setPlainText(r)
        self._tras()

    # ------------------------------------------------------------ texto
    def _escribe(self):
        t = self.o.toPlainText()
        n = len(t)
        if n > MAX:
            self.decir(f"Solo se traducen los primeros {MAX} caracteres; para más, usa Documento")
        self.cta.setText(f"{n} / {MAX}")
        self.t.start()

    def traducir(self):
        t = self.o.toPlainText()[:MAX]
        self.turno += 1
        k = self.turno
        if not t.strip():
            self.r.clear()
            return
        if not self.d["de"]:
            self.det = traduce.detectar(t)
            if self.det == self.d["a"]:  # escribiste en el idioma de llegada
                self.d["a"] = "en" if self.det == "es" else "es"
                self._lenguas()
        de, a = self._de(), self.d["a"]
        for x in (de, a):
            if not traduce.instalado(x):
                self.r.setPlainText("")
                return self.decir(f"Para traducir {traduce.nombre(x).lower()} descárgalo una vez en Idiomas")
        q = time.time()

        def ok(r):
            if k != self.turno:
                return
            self.r.setPlainText(r)
            self._marca()
            self.g.start()
            self.decir(f"{'Detectado: ' + traduce.nombre(de) + ' · ' if not self.d['de'] else ''}sin conexión · {time.time() - q:.1f} s".capitalize(), "Modelos de Mozilla")
        tarea(lambda: traduce.traducir(t, de, a) if k == self.turno else "", ok, lambda e: self.decir(str(e)), self)

    def traducir_texto(self, t):
        """Lo llaman las otras apps."""
        self.modo.poner(0)
        self._modo(0)
        self.d["de"] = ""
        self._lenguas()
        self.o.setPlainText(t)

    def _oye(self, t, k, b=None):
        if self.voz:
            self.voz.callar()
            self.voz = None
            return self.decir("En silencio")
        if not t.strip():
            return
        from core.voz import VOCES, Voz
        if k not in VOCES:
            return self.decir(f"No hay voz incluida en {traduce.nombre(k).lower()}")
        self.voz = Voz(self)
        self.voz.termino.connect(lambda: setattr(self, "voz", None))
        self.voz.decir(t[:20000], k)

    # ------------------------------------------------------------ historial
    def _guarda(self):
        bus.guardar_json(DATOS, self.d)

    def _recuerda(self):
        o, r = self.o.toPlainText().strip(), self.r.toPlainText().strip()
        if not o or not r or len(o) > 2000:
            return
        h = self.d["hist"]
        ya = next((x for x in h if x["o"] == o and x["a"] == self.d["a"]), None)
        if ya:
            h.remove(ya)
        elif h and not h[0].get("f") and (o.startswith(h[0]["o"]) or h[0]["o"].startswith(o)):
            h.pop(0)  # seguías escribiendo lo mismo
        h.insert(0, dict(o=o, r=r, de=self._de(), a=self.d["a"], f=bool(ya and ya.get("f"))))
        self.d["hist"] = [x for i, x in enumerate(h) if i < 60 or x.get("f")]
        self._guarda()
        self._historial()
        self._marca()

    def _marca(self):
        o = self.o.toPlainText().strip()
        on = any(x["o"] == o and x["a"] == self.d["a"] and x.get("f") for x in self.d["hist"])
        self.b_e._col = "warm" if on else None
        self.b_e._pintar_icono()

    def _estrella(self, x=None):
        if x is None:
            self._recuerda()
            x = next((x for x in self.d["hist"] if x["o"] == self.o.toPlainText().strip()), None)
        if x:
            x["f"] = not x.get("f")
            self._guarda()
            self._historial()
            self._marca()

    def _borra_h(self):
        self.d["hist"] = [x for x in self.d["hist"] if x.get("f")]
        self._guarda()
        self._historial()

    def _historial(self):
        vaciar(self.l_h)
        for x in sorted(self.d["hist"][:60], key=lambda x: not x.get("f"))[:6]:
            f = Fila((V(lab(x["o"].replace("\n", " · "), corta=True), dim(x["r"].replace("\n", " · "), corta=True), g=1), 1), ib("estrella", "Favorita", lambda x=x: self._estrella(x), d=30, z=15, color="warm" if x.get("f") else "dim"), linea=True, m=(4, 7, 0, 7))
            f.setToolTip(f"{traduce.nombre(x['de'])} → {traduce.nombre(x['a'])}")

            def abre(x=x):
                self.d.update(de=x["de"], a=x["a"])
                self._lenguas()
                self.o.setPlainText(x["o"])
            f.clic.connect(abre)
            self.l_h.addWidget(f)
        if not self.d["hist"]:
            self.l_h.addWidget(dim("Lo que traduzcas queda aquí, solo en tu equipo.", wrap=True))

    # ------------------------------------------------------------ mis palabras
    def _palabras(self):
        vaciar(self.l_p)
        g = traduce.glosario()
        for x in g[:8]:
            f = Fila((lab(x["o"], corta=True), 1), Icono("der", 12, "dim"), (lab(x["t"], "ac", corta=True), 1), linea=True, m=(4, 9, 4, 9))
            f.setToolTip(f"{traduce.nombre(x['de'])} → {traduce.nombre(x['a'])} · clic para cambiarla")
            f.clic.connect(lambda x=x: self._nueva_p(x))
            f.menu.connect(lambda p, x=x: menu(self, ("Cambiar", "lapiz", lambda: self._nueva_p(x)), ("Quitar", "basura", lambda: self._quita_p(x))).exec(p))
            self.l_p.addWidget(f)
        if len(g) > 8:
            self.l_p.addWidget(dim(f"y {len(g) - 8} más"))
        if not g:
            self.l_p.addWidget(dim("Enséñale cómo traduces tú una palabra: siempre usará la tuya.", wrap=True))

    def _quita_p(self, x):
        bus.guardar_json(traduce.PALABRAS, [y for y in traduce.glosario() if y != x])
        self._palabras()
        self.traducir()

    def _nueva_p(self, x=None):
        x = x if isinstance(x, dict) else None
        d = QDialog(self)
        d.setWindowTitle("Mis palabras")
        o, t = QLineEdit(x["o"] if x else self.o.textCursor().selectedText()), QLineEdit(x["t"] if x else self.r.textCursor().selectedText())
        de, a = (x["de"], x["a"]) if x else (self._de(), self.d["a"])
        o.setPlaceholderText(traduce.nombre(de))
        t.setPlaceholderText(traduce.nombre(a))
        d.setLayout(V(lab(f"De {traduce.nombre(de).lower()} a {traduce.nombre(a).lower()}", "b"), H((o, 1), Icono("der", 14, "dim"), (t, 1)), H(*([btn("Quitar", "basura", lambda: d.done(2))] if x else []), None, btn("Cancelar", None, d.reject), pri("Guardar", "ok", d.accept)), g=14, m=(20, 18, 20, 16)))
        d.resize(440, 150)
        k = d.exec()
        if k == 2:
            return self._quita_p(x)
        if k and o.text().strip() and t.text().strip():
            bus.guardar_json(traduce.PALABRAS, [dict(o=o.text().strip(), t=t.text().strip(), de=de, a=a)] + [y for y in traduce.glosario() if y != x and (y["o"].lower(), y["de"], y["a"]) != (o.text().strip().lower(), de, a)])
            self._palabras()
            self.traducir()

    # ------------------------------------------------------------ idiomas
    def _fila_i(self, k, otra=None):
        s, b = traduce.instalado(k), self.baja.get(k)
        e = dim(f"{b * 100:.0f} %" if b is not None else "incluido" if k in ("es", "en") else "instalado" if s else f"descargar · {tam(traduce.peso(k) * .78)}")
        f = Fila(Icono("ok" if s else "baja", 14, "ac" if s else "dim"), (lab(traduce.nombre(k), corta=True), 1), e, linea=True, m=(4, 9, 4, 9))
        if not s and b is None:
            f.setCursor(Qt.PointingHandCursor)
            f.clic.connect(lambda: self.instala(k, otra))
        elif s and k not in ("es", "en"):
            f.menu.connect(lambda p: menu(self, ("Quitar de este equipo", "basura", lambda: self._quita_i(k, otra))).exec(p))
            f.setToolTip("Clic derecho para quitarlo")
        f._e = e
        return f

    def _idiomas(self):
        vaciar(self.l_i)
        self.fi = {}
        l = traduce.idiomas()
        for k in ([k for k in l if traduce.instalado(k)] + [k for k in l if not traduce.instalado(k)])[:5]:
            self.fi[k] = self._fila_i(k)
            self.l_i.addWidget(self.fi[k])

    def _quita_i(self, k, otra=None):
        if confirma(self, "Quitar idioma", f"Se borra {traduce.nombre(k).lower()} de este equipo. Puedes volver a descargarlo.", "Quitar"):
            traduce.quitar(k)
            if k in (self.d["de"], self.d["a"]):
                self.d.update(de="", a="en")
                self._lenguas()
            self._idiomas()
            if otra:
                otra()

    def instala(self, k, otra=None):
        from PySide6.QtCore import QObject

        class S(QObject):
            va = Signal(float)
        s = S(self)
        self.baja[k] = 0.0

        def pinta(f):
            self.baja[k] = f
            w = self.fi.get(k)
            try:
                w and w._e.setText(f"{f * 100:.0f} %")
            except RuntimeError:
                pass
            self.decir(f"Descargando {traduce.nombre(k).lower()} de Mozilla · {f * 100:.0f} %")
        s.va.connect(pinta)
        ult = [0]

        def av(f):
            if f - ult[0] > .02:
                ult[0] = f
                s.va.emit(f)

        def fin(t):
            self.baja.pop(k, None)
            self._idiomas()
            self._usa(k)
            self._lenguas()
            self.decir(t)
            if otra:
                otra()
            self.traducir()
        self._idiomas()
        if otra:
            otra()
        tarea(lambda: traduce.instalar(k, av), lambda _: fin(f"{traduce.nombre(k)} listo para usarse sin conexión"), lambda e: fin(f"No se pudo descargar: {e}"), self)

    def _todos(self):
        d = QDialog(self)
        d.setWindowTitle("Idiomas")
        l = V(g=0)

        def pinta(*_):
            try:
                vaciar(l)
            except RuntimeError:
                return
            t = q.text().lower()
            for k in traduce.idiomas():
                if t in traduce.nombre(k).lower():
                    l.addWidget(self._fila_i(k, pinta))
        q = Buscar("Buscar idioma", pinta)
        d.setLayout(V(dim("Cada idioma se descarga una sola vez de los servidores de Mozilla. Después funciona sin internet.", wrap=True), q, (scroll(V(l, None)), 1), g=10, m=(18, 16, 14, 14)))
        pinta()
        d.resize(420, 560)
        d.exec()

    # ------------------------------------------------------------ archivos
    def abrir(self):
        i = self.modo.i
        r = abrir_archivos(self, "Abrir", self.d.get("dir") or Path.home(), foto.FILTRO if i == 2 else "Documentos (*.txt *.md *.srt *.vtt *.html *.htm *.epub *.docx *.odt *.pdf);;Todo (*)", False)
        if r:
            self.d["dir"] = os.path.dirname(r)
            self.abrir_ruta(r)

    def abrir_ruta(self, r):
        e = os.path.splitext(r)[1].lower()
        if e in foto.EXT or e in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"):
            self.modo.poner(2)
            self._modo(2)
            try:
                q = foto.abrir(r)[0]
            except Exception as x:
                return self.decir(f"No se pudo abrir: {x}")
            self.img = q
            return self._lee_img()
        if self.modo.i == 0 and e in (".txt", ".md") and os.path.getsize(r) < MAX:
            with open(r, encoding="utf-8", errors="replace") as f:
                return self.o.setPlainText(f.read())
        self.modo.poner(1)
        self._modo(1)
        self.doc = r
        self.d_n.setText(os.path.basename(r))
        self.d_s.setText(f"{tam(os.path.getsize(r))} · el original no se toca" + (" · de un PDF sale una página HTML" if e == ".pdf" else ""))
        self.b_doc.setEnabled(True)
        vaciar(self.d_r)

    def documento(self, sal=None):
        b, e = os.path.splitext(self.doc)
        a = self.d["a"]
        sal = sal or guardar_como(self, "Guardar traducción", f"{b}.{a}{'.html' if e.lower() == '.pdf' else e}", "Documento (*)")
        if not sal:
            return
        from PySide6.QtCore import QObject

        class S(QObject):
            va = Signal(float)
        s = S(self)
        s.va.connect(lambda f: self.d_b.setValue(int(f * 1000)))
        self.d_b.setValue(0)
        self.d_b.show()
        self.b_doc.setEnabled(False)
        vaciar(self.d_r)
        q = time.time()

        def fin(x=None):
            self.d_b.hide()
            self.b_doc.setEnabled(True)
            if x:
                return self.decir(f"No se pudo traducir: {x}")
            self.decir(f"Traducido en {time.time() - q:.0f} s")
            k = os.path.splitext(sal)[1].lower()
            self.d_r.addWidget(pri("Abrir", "play", lambda: bus.abrir("lector", "abrir_ruta", sal) if k in (".epub", ".pdf") else bus.abrir("navegador", "abrir_url", "file://" + sal) if k in (".html", ".htm") else bus.abrir("editor", "abrir_archivo", sal)))
            self.d_r.addWidget(btn("Ver en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", sal)))
            self.d_r.addStretch()
        self.decir("Traduciendo el documento…")
        de = self.d["de"] or None
        tarea(lambda: traduce.documento(self.doc, sal, de, a, s.va.emit), lambda _: fin(), fin, self)

    # ------------------------------------------------------------ imagen
    def _pega(self):
        q = QApplication.clipboard().image()
        if q.isNull():
            return self.decir("No hay una imagen copiada")
        self.img = q
        self._lee_img()

    def keyPressEvent(self, e):
        from PySide6.QtGui import QKeySequence
        if self.modo.i == 2 and e.matches(QKeySequence.Paste):
            return self._pega()
        super().keyPressEvent(e)

    def _lee_img(self):
        q, a = self.img, self.d["a"]
        self.turno += 1
        k = self.turno
        self.lam.poner(q)
        self.i_r.clear()
        self.decir("Leyendo la imagen…")
        im, de = foto.a_pil(q), self.d["de"]

        def lee():
            l = traduce.leer_imagen(im, (de,) if de else ("es", "en"))
            if not l:
                return [], [], a, de
            d = de or traduce.detectar(" ".join(t for t, _ in l))
            x = a if d != a else ("en" if d == "es" else "es")
            return l, traduce.lista([t for t, _ in l], d, x), x, d

        def ok(r):
            if k != self.turno:
                return
            l, t, x, d = r
            self.lam.poner(q, l, t)
            self.i_r.setPlainText("\n\n".join(t))
            self.decir(f"Del {traduce.nombre(d).lower()} al {traduce.nombre(x).lower()} · leído con Tesseract en tu equipo" if l else "No encontré texto en la imagen")
        tarea(lee, ok, lambda e: self.decir(f"No se pudo leer: {e}"), self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dropEvent(self, e):
        u = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if u:
            self.abrir_ruta(u[0])

    def closeEvent(self, e):
        if self.g.isActive():
            self._recuerda()
        if self.voz:
            self.voz.callar()
        self._guarda()
        e.accept()
