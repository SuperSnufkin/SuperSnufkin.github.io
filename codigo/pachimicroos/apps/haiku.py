"""Haiku Writer: tres líneas, diez plantillas y exportación a TXT, JPG y PNG."""
import random
import time
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QLineEdit, QSizePolicy, QWidget

from core import bus, silabas, theme
from core.paths import data_file
from core.ui import (Ajuste, Fila, H, Pagina, Rejilla, Seg, V, btn, cabeza, cuando, dim, falla, guardar_como, h2, lab, menu,
                     abrir_archivos, paisaje, pri, scroll, sw, tam, vaciar)

ARCHIVO = data_file("haikus.json")
META = (5, 7, 5)
# nombre: (paisaje o color de fondo, color de letra, familia)
PLANTILLAS = {
    "Niebla": (1, "#1f3d33", "Source Serif 4"), "Papel": ("#efe8da", "#3a332a", "Source Serif 4"),
    "Noche": (2, "#f6edcf", "Source Serif 4"), "Ocaso": (3, "#3c1530", "Source Serif 4"),
    "Máquina": ("#f4f4f0", "#222222", "Special Elite"), "Terminal": ("#040a06", "#3dff7a", "JetBrains Mono"),
    "Costa": (4, "#123a4d", "Literata"), "Jacaranda": (5, "#38163a", "Literata"),
    "Cuaderno": ("#fbfbf7", "#25406b", "Caveat"), "Tinta": ("#111111", "#f2f2f2", "Literata"),
}
FORMATOS = [("1:1", 1080, 1080), ("4:5", 1080, 1350), ("9:16", 1080, 1920), ("16:9", 1920, 1080)]
IDEAS = [("Luna sin prisa", "el perro mira el agua", "nadie lo llama"), ("Cae la lluvia", "sobre la bicicleta", "que nadie guarda"),
         ("Café temprano", "el vapor dibuja un pez", "y se deshace"), ("Radio encendida", "la voz de un marinero", "cruza la sala"),
         ("Hoja en el suelo", "la hormiga la rodea", "como a una roca"), ("Pasa la tarde", "en la ventana abierta", "duerme la gata"),
         ("Viento de enero", "el papalote rojo", "tira del niño"), ("Niebla en el monte", "la tetera murmura", "sin decir nada")]


def dibujar(p, w, h, d):
    """Pinta el haikú a w × h. Se usa igual en pantalla y al exportar."""
    fondo, tinta, fam = PLANTILLAS[d["plantilla"]]
    r = QRectF(0, 0, w, h)
    foto = d.get("_foto")
    if foto is not None:
        s = foto.size().scaled(QSize(int(w), int(h)), Qt.KeepAspectRatioByExpanding)
        p.drawPixmap(QRectF((w - s.width()) / 2, (h - s.height()) / 2, s.width(), s.height()), foto, QRectF(foto.rect()))
        p.fillRect(r, QColor(0, 0, 0, 95))
        tinta = "#ffffff"
    elif isinstance(fondo, int):
        paisaje(p, r, 7, fondo)
    else:
        p.fillRect(r, QColor(fondo))
        if d["plantilla"] == "Cuaderno":
            p.setPen(QColor("#cfdcea"))
            for i in range(1, 30):
                p.drawLine(QPointF(0, h * i / 22), QPointF(w, h * i / 22))
    k = min(w, h) / 1080
    f = QFont(fam)
    f.setPixelSize(max(1, round(d["letra"] * 2.2 * k)))
    p.setFont(f)
    p.setPen(QColor(tinta))
    m, paso = 100 * k, d["letra"] * 2.2 * k * d["espacio"]
    al = {0: Qt.AlignLeft, 1: Qt.AlignHCenter, 2: Qt.AlignRight}[d.get("lado", 0)]
    y = {0: m, 1: (h - paso * 3) / 2, 2: h - m - paso * 3.6}[d.get("alto", 0)]
    for ln in d["lineas"]:
        p.drawText(QRectF(m, y, w - 2 * m, paso * 1.3), al | Qt.AlignVCenter, ln)
        y += paso
    if d.get("firma"):
        f.setPixelSize(max(1, round(38 * k)))
        p.setFont(f)
        if foto is None and isinstance(fondo, int):  # abajo el paisaje siempre es oscuro
            p.setPen(QColor("#f4f1e6"))
        p.drawText(QRectF(m, h - m, w - 2 * m, 50 * k), al | Qt.AlignVCenter, d["firma"])


class Lienzo(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setMinimumSize(260, 260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def paintEvent(self, e):
        _, a, b = FORMATOS[self.app.formato.i]
        k = min(self.width() / a, self.height() / b)
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        p.translate((self.width() - a * k) / 2, 0)
        p.scale(k, k)
        p.setClipRect(0, 0, a, b)
        dibujar(p, a, b, self.app.datos())


class Mini(QWidget):
    def __init__(self, app, nombre):
        super().__init__()
        self.app, self.n = app, nombre
        self.setMinimumHeight(104)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(f"Plantilla {nombre}")

    def sizeHint(self):
        return QSize(96, 112)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sel = self.app.plantilla == self.n and self.app.foto is None
        h = self.height() - 20
        p.save()
        p.setClipRect(3, 3, self.width() - 6, h - 4)
        p.translate(3, 3)
        dibujar(p, self.width() - 6, h - 4, {**self.app.datos(), "plantilla": self.n, "_foto": None, "firma": "", "letra": 46, "alto": 0, "lado": 0})
        p.restore()
        t = theme.current()
        p.setPen(QColor(t["ac"] if sel else t["ink"]))
        p.drawText(QRectF(0, h, self.width(), 20), Qt.AlignCenter, self.n)
        if sel:
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(1, 1, self.width() - 2, h), 6, 6)

    def mouseReleaseEvent(self, e):
        self.app.elegir(self.n)


class Silabas(QWidget):
    """Una raya por sílaba esperada; las que sobran salen en ámbar."""

    def __init__(self, meta):
        super().__init__()
        self.meta, self.n = meta, 0
        self.setFixedHeight(4)

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        n = max(self.meta, self.n)
        an = (self.width() + 4) / n
        for i in range(n):
            p.fillRect(QRectF(i * an, 0, an - 4, 4), QColor(t["warm"] if i >= self.meta else t["ac"] if i < self.n else t["up2"]))


class HaikuWriter(Pagina):
    def __init__(self):
        super().__init__()
        self.plantilla, self.foto, self.id = "Niebla", None, None
        self.lineas, self.cuentas, self.rayas = [], [], []
        izq = V(g=6)
        for i, n in enumerate(("Primera línea", "Segunda línea", "Tercera línea")):
            q = QLineEdit()
            q.setAccessibleName(n)
            q.setStyleSheet("QLineEdit { font-size: 17px; min-height: 42px; }")
            q.setMaxLength(60)
            q.textChanged.connect(self._cambio)
            if i < 2:
                q.returnPressed.connect(lambda i=i: self.lineas[i + 1].setFocus())
            c, s = dim(), Silabas(META[i])
            self.lineas.append(q)
            self.cuentas.append(c)
            self.rayas.append(s)
            izq.addLayout(V(H(dim(n), None, c), q, s, g=6))
            izq.addSpacing(6)
        self.firma = QLineEdit()
        self.firma.setPlaceholderText("Firma")
        self.firma.textChanged.connect(self._cambio)
        izq.addWidget(self.firma)
        izq.addLayout(H(btn("Dame una idea", "rayo", self.idea), btn("Copiar", "copiar", self.copiar), None))
        fs, self.sin = sw("Unir vocales entre palabras", True, lambda _: self._cambio(), "La sinalefa cuenta «niebla en» como dos sílabas.")
        izq.addLayout(fs)
        izq.addSpacing(8)
        izq.addWidget(h2("Mis haikus"))
        self.lista = V(g=0)
        izq.addLayout(self.lista)
        izq.addStretch()
        # centro
        self.formato = Seg([f[0] for f in FORMATOS], self._cambio)
        self.medida = dim()
        self.lienzo = Lienzo(self)
        # derecha
        r = Rejilla(92, 8, 2)
        self.minis = [Mini(self, n) for n in PLANTILLAS]
        self.b_foto = btn("Usar una foto mía", "img", self.usar_foto)
        self.letra = Ajuste("Letra", 18, 60, 35, self._cambio, "{:.0f} px", ancho=60)
        self.espacio = Ajuste("Espacio", 1.1, 2.6, 1.65, self._cambio, "{:.2f}", 20, ancho=60)
        self.lado = Seg(["Izq.", "Centro", "Der."], self._cambio, llena=True)
        self.alto = Seg(["Arriba", "Medio", "Abajo"], self._cambio, llena=True)
        der = V(h2("Plantilla"), r, self.b_foto, self.letra, self.espacio, h2("Lugar del texto"), self.lado, self.alto, None, g=9)
        r.poner(self.minis)
        col_i, col_d = scroll(izq), scroll(der)
        col_i.setMinimumWidth(250)
        col_d.setFixedWidth(232)
        self.setLayout(V(cabeza("haiku", btn("Nuevo", "mas", self.nuevo_haiku), btn("TXT", "baja", self.exportar_txt),
                                btn("JPG", "baja", lambda: self.exportar_imagen("jpg")), pri("PNG", "baja", lambda: self.exportar_imagen("png"))),
                         (H((col_i, 3), (V((self.lienzo, 1), H(self.formato, None, self.medida)), 4), col_d, g=20), 1), g=8, m=(20, 8, 20, 12)))
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self.guardar)
        h = self._todos()
        self.cargar(h[0]) if h else self._vacio()

    # ------------------------------------------------------------ datos
    def _todos(self):
        return bus.leer_json(ARCHIVO, [])

    def datos(self):
        return dict(lineas=[q.text() for q in self.lineas], firma=self.firma.text(), plantilla=self.plantilla, letra=self.letra.valor(),
                    espacio=self.espacio.valor(), lado=self.lado.i, alto=self.alto.i, _foto=self.foto)

    def _vacio(self):
        self.id = None
        for q, t in zip(self.lineas, IDEAS[-1]):
            q.setPlaceholderText(t)
        self._cambio()
        self._pintar_lista()

    def _cambio(self, *_):
        tot, bien = 0, True
        for q, c, s, m in zip(self.lineas, self.cuentas, self.rayas, META):
            n = silabas.linea(q.text(), self.sin.isChecked())
            s.n = n
            s.update()
            c.setText(f"{n} de {m}" + (" ✓" if n == m else ""))
            tot, bien = tot + n, bien and n == m
        self.decir(f"5-7-5 completo · {tot} sílabas" if bien else f"{tot} de 17 sílabas")
        _, a, b = FORMATOS[self.formato.i]
        self.medida.setText(f"{a} × {b} px")
        self.lienzo.update()
        for m in self.minis:
            m.update()
        if hasattr(self, "_t"):
            self._t.start(700)

    def guardar(self):
        if not any(q.text().strip() for q in self.lineas):
            return
        todos = self._todos()
        d = {k: v for k, v in self.datos().items() if k != "_foto"}
        ant = next((h for h in todos if h["id"] == self.id), None)
        if ant and {k: ant.get(k) for k in d} == d:
            return
        self.id = self.id or int(time.time() * 1000)
        d.update(id=self.id, t=time.time())
        bus.guardar_json(ARCHIVO, [d] + [h for h in todos if h["id"] != self.id])
        bus.reciente("haiku", d["lineas"][0] or "Haikú", "cargar_id", self.id)
        self._pintar_lista()

    def _pintar_lista(self):
        vaciar(self.lista)
        for h in self._todos()[:60]:
            f = Fila((lab(h["lineas"][0] or "(sin primera línea)", corta=True), 1), dim(cuando(h["t"])), linea=True, sel=h["id"] == self.id)
            f.setCursor(Qt.PointingHandCursor)
            f.clic.connect(lambda h=h: self.cargar(h))
            f.menu.connect(lambda p, h=h: menu(self, ("Abrir", "haiku", lambda: self.cargar(h)), ("Borrar", "basura", lambda: self.borrar(h))).exec(p))
            self.lista.addWidget(f)
        if not self._todos():
            self.lista.addWidget(dim("Se guardan solos mientras escribes.", wrap=True))

    def borrar(self, h):
        bus.guardar_json(ARCHIVO, [x for x in self._todos() if x["id"] != h["id"]])
        if h["id"] == self.id:
            self.nuevo_haiku()
        self._pintar_lista()

    def cargar(self, h):
        if self._t.isActive():
            self._t.stop()
            self.guardar()
        self.id, self.foto = h["id"], None
        self.plantilla = h.get("plantilla") if h.get("plantilla") in PLANTILLAS else "Niebla"
        ws = self.lineas + [self.firma, self.letra.s, self.espacio.s]
        for w in ws:
            w.blockSignals(True)
        for q, t in zip(self.lineas, h["lineas"]):
            q.setText(t)
        self.firma.setText(h.get("firma", ""))
        for w in ws:
            w.blockSignals(False)
        self.letra.poner(h.get("letra", 35))
        self.espacio.poner(h.get("espacio", 1.65))
        self.lado.poner(h.get("lado", 0))
        self.alto.poner(h.get("alto", 0))
        self._cambio()
        self._t.stop()
        self._pintar_lista()

    def del_telefono(self, i, t):
        if self._t.isActive():  # lo que se está escribiendo aquí manda
            return self._pintar_lista()
        if str(self.id) == str(i):
            self.cargar_id(self.id) if t is not None else self._suelta()
        self._pintar_lista()

    def _suelta(self):
        self.id = None
        for q in self.lineas:
            q.clear()
        self._t.stop()

    def cargar_id(self, i):
        h = next((h for h in self._todos() if h["id"] == i), None)
        if h:
            self.cargar(h)

    # ------------------------------------------------------------ acciones
    def nuevo_haiku(self):
        self._t.stop()
        self.guardar()
        self.id, self.foto = None, None
        for q in self.lineas:
            q.clear()
        self._vacio()
        self._t.stop()
        self.lineas[0].setFocus()

    def idea(self):
        if any(q.text().strip() for q in self.lineas):
            self.nuevo_haiku()
        for q, t in zip(self.lineas, random.choice(IDEAS)):
            q.setText(t)

    def copiar(self):
        QGuiApplication.clipboard().setText("\n".join(q.text() for q in self.lineas))
        self.decir("Haikú copiado")

    def elegir(self, n):
        self.plantilla, self.foto = n, None
        self._cambio()

    def usar_foto(self):
        f = abrir_archivos(self, "Elige una foto", Path.home(), "Imágenes (*.jpg *.jpeg *.png *.webp *.bmp)", False)
        if f:
            pm = QPixmap(f)
            if pm.isNull():
                return falla(self, "No se pudo abrir", "Esa imagen no se puede leer.")
            self.foto = pm if max(pm.width(), pm.height()) < 2400 else pm.scaled(2400, 2400, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._cambio()

    def _nombre(self, ext):
        n = "".join(c for c in (self.lineas[0].text() or "haiku") if c.isalnum() or c in " -").strip() or "haiku"
        return Path.home() / f"{n}.{ext}"

    def exportar_txt(self):
        r = guardar_como(self, "Guardar como TXT", self._nombre("txt"), "Texto (*.txt)")
        if r:
            self.escribir_txt(r if r.lower().endswith(".txt") else r + ".txt")

    def escribir_txt(self, r):
        Path(r).write_text("\n".join(q.text() for q in self.lineas) + (f"\n\n{self.firma.text()}" if self.firma.text() else "") + "\n", encoding="utf-8")
        self.decir(f"Guardado en {r}")

    def exportar_imagen(self, ext):
        r = guardar_como(self, f"Guardar como {ext.upper()}", self._nombre(ext), f"{ext.upper()} (*.{ext})")
        if r:
            self.escribir_imagen(r if r.lower().endswith("." + ext) else f"{r}.{ext}")

    def escribir_imagen(self, r):
        _, a, b = FORMATOS[self.formato.i]
        im = QImage(a, b, QImage.Format_RGB32)
        p = QPainter(im)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        dibujar(p, a, b, self.datos())
        p.end()
        if im.save(r, None, 95):
            self.decir(f"Guardado en {r} · {tam(Path(r).stat().st_size)}")
        else:
            falla(self, "No se pudo guardar", f"No se pudo escribir en {r}")

    def closeEvent(self, e):
        self._t.stop()
        self.guardar()
        super().closeEvent(e)
