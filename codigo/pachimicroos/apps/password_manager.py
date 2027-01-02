"""Contraseñas: bóveda cifrada con códigos de un solo uso, generador, revisión y tarjetas, al estilo de Bitwarden y Proton Pass."""
import os
import re
import time
from datetime import datetime
from pathlib import Path

from cryptography.exceptions import InvalidTag
from PySide6.QtCore import QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QInputDialog, QLabel, QLineEdit, QPlainTextEdit, QStackedWidget, QWidget

from core import boveda, bus, theme
from core.boveda import B
from core.paths import data_file
from core.ui import MESES, Ajuste, Buscar, Fila, H, Icono, Pagina, Rejilla, Segmentos, Seg, V, abrir_archivos, btn, cabeza, caja, confirma, dim, guardar_como, h2, ib, lab, menu, pri, scroll, sw, tarea, vaciar

CONF = data_file("contrasenas.json")
TIPOS = {"acceso": ("Acceso", "Accesos", "persona"), "tarjeta": ("Tarjeta", "Tarjetas", "rect"), "nota": ("Nota segura", "Notas seguras", "editor"), "wifi": ("Red Wi-Fi", "Redes Wi-Fi", "radio")}
COLORES = ("#b8a3ff", "#a3e69a", "#d6dadf", "#8fd3ff", "#ffd76a", "#ffb0a8", "#8fe3cf", "#f5b7e0", "#e8c39e")


def fecha(t):
    d = datetime.fromtimestamp(t)
    return f"{d.day} {MESES[d.month - 1][:3].lower()} {d.year}"


class Letra(QWidget):
    """Inicial del sitio sobre un color propio."""

    def __init__(self, n, z=40):
        super().__init__()
        self.n = (re.sub(r"^(https?://)?(www\.)?", "", n or "?")[:1] or "?").upper()
        self.c = COLORES[sum(map(ord, n or "?")) % len(COLORES)]
        self.setFixedSize(z, z)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.c))
        p.drawRoundedRect(self.rect(), 8, 8)
        f = QFont(theme.family())
        f.setPixelSize(int(self.width() * .45))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#141414"))
        p.drawText(self.rect(), Qt.AlignCenter, self.n)


class Reloj(QWidget):
    """Lo que le queda al código."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(34, 34)
        self.q, self.p = 30, 30

    def poner(self, q, p):
        self.q, self.p = q, p
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(3, 3, 28, 28)
        p.setPen(QPen(theme.color("up2"), 3.5))
        p.drawEllipse(r)
        p.setPen(QPen(theme.color("warm" if self.q <= 5 else "ac"), 3.5))
        p.drawArc(r, 90 * 16, int(360 * 16 * self.q / self.p))
        f = QFont(theme.family())
        f.setPixelSize(11)
        p.setFont(f)
        p.setPen(theme.color("ink"))
        p.drawText(self.rect(), Qt.AlignCenter, str(self.q))


def pintada(t):
    """La contraseña con números y signos en otro color, para copiarla a mano sin errores."""
    import html
    c = theme.current()
    o = "".join(f"<span style='color:{c['warm'] if x.isdigit() else c['alt'] if not x.isalnum() else c['ink']}'>{html.escape(x) if x != ' ' else '&nbsp;'}</span>" for x in t)
    return f"<span style='font-size:{theme.font_size() + 3}px'>{o}</span>"


class Ficha(QDialog):
    """Crear o editar una entrada."""

    def __init__(self, w, x):
        super().__init__(w)
        self.x, t = dict(x), x.get("tipo", "acceso")
        self.setWindowTitle("Editar" if x.get("id") else "Nueva")
        self.c = {}
        l = V(g=6, m=(22, 20, 22, 18))
        if not x.get("id"):
            ks = list(TIPOS)
            l.addWidget(Seg([TIPOS[k][0] for k in ks], lambda i: self._cambia(ks[i]), ks.index(t), True))
            l.addSpacing(6)
        self.filas = V(g=5)
        l.addLayout(self.filas)
        self.car = QComboBox()
        self.car.setEditable(True)
        self.car.addItems([""] + sorted({y["carpeta"] for y in B.entradas if y.get("carpeta")}))
        self.car.setCurrentText(x.get("carpeta", ""))
        self.car.setAccessibleName("Carpeta")
        l.addWidget(dim("Carpeta (opcional)"))
        l.addWidget(self.car)
        l.addWidget(dim("Notas"))
        self.no = QPlainTextEdit(x.get("notas", ""))
        self.no.setAccessibleName("Notas")
        self.no.setFixedHeight(90)
        l.addWidget(self.no)
        l.addSpacing(6)
        l.addLayout(H(None, btn("Cancelar", None, self.reject), pri("Guardar", "ok", self._ok)))
        self.setLayout(l)
        self.setMinimumWidth(500)
        self._cambia(t)

    def _cambia(self, t):
        for k, w in self.c.items():
            self.x[k] = w.text()
        self.x["tipo"] = t
        self.c = {}
        vaciar(self.filas)
        for k, n, p in {"acceso": [("sitio", "Nombre", "Mastodon"), ("url", "Dirección", "https://mastodon.social"), ("usuario", "Usuario o correo", ""), ("contraseña", "Contraseña", ""), ("totp", "Código de un solo uso: secreto o enlace otpauth://", "opcional")],
                        "tarjeta": [("sitio", "Nombre", "Tarjeta de débito"), ("titular", "Titular", ""), ("numero", "Número", ""), ("vence", "Vence", "MM/AAAA"), ("cvv", "Código de seguridad", "")],
                        "nota": [("sitio", "Título", "")], "wifi": [("sitio", "Nombre de la red", ""), ("contraseña", "Contraseña", ""), ("seguridad", "Seguridad", "WPA")]}[t]:
            e = QLineEdit(self.x.get(k) or "")
            e.setPlaceholderText(p)
            e.setAccessibleName(n)
            self.c[k] = e
            self.filas.addWidget(dim(n))
            if k == "contraseña":
                seg = Segmentos(30)
                seg.setFixedHeight(9)

                def mide(v, seg=seg):
                    seg.poner(min(1, boveda.fuerza(v) / 90))
                e.textChanged.connect(mide)
                mide(e.text())
                self.filas.addLayout(H((e, 1), ib("azar", "Generar una nueva", lambda e=e: e.setText(boveda.generar("azar", 20, mayus=True)[0])), ib("lista", "Generar una frase fácil de recordar", lambda e=e: e.setText(boveda.generar("frase", 5)[0])), g=4))
                self.filas.addWidget(seg)
            else:
                self.filas.addWidget(e)
        self.c["sitio"].setFocus()
        QTimer.singleShot(0, self.adjustSize)

    def _ok(self):
        for k, w in self.c.items():
            self.x[k] = w.text().strip() if k != "contraseña" else w.text()
        self.x["notas"], self.x["carpeta"] = self.no.toPlainText(), self.car.currentText().strip()
        if not self.x["sitio"]:
            self.x["sitio"] = boveda.host_de(self.x.get("url")) or (boveda.de_otpauth(self.x["totp"]) if (self.x.get("totp") or "").startswith("otpauth") else "")
        if not self.x["sitio"]:
            return self.c["sitio"].setFocus()
        if self.x.get("totp"):
            try:
                boveda.totp(self.x["totp"])
            except Exception:
                self.c["totp"].setStyleSheet(f"border: 1px solid {theme.current()['danger']}")
                self.c["totp"].setToolTip("Ese secreto no es válido")
                return self.c["totp"].setFocus()
        self.accept()


class PasswordManagerWidget(Pagina):
    def __init__(self):
        super().__init__()
        self.conf = {"bloqueo": True, "limpia": True, "gen": [0, 5, 1, 0, 20, 1, 1, 6], **bus.leer_json(CONF, {})}
        self.que, self.x, self.visible, self.fil, self.pend, self._copiado = "todo", None, False, {}, None, None
        self.pila = QStackedWidget()
        self.setLayout(V((self.pila, 1)))
        self.bloq = QTimer(self, singleShot=True, interval=5 * 60000)
        self.bloq.timeout.connect(self.bloquear)
        self.limp = QTimer(self, singleShot=True, interval=20000)
        self.limp.timeout.connect(self._limpia)
        self.seg1 = QTimer(self, interval=1000)
        self.seg1.timeout.connect(self._tic)
        self.seg1.start()
        self._vig = None
        self._entrada() if not B.abierta else self._abierta()
        self.decir("Bóveda cifrada en tu equipo · importa de Bitwarden, Proton Pass y Firefox")

    def eventFilter(self, o, e):
        # el reloj de bloqueo cuenta desde la última vez que tocaste la bóveda
        # (mira solo las ventanas: filtrar todo el programa lo cierra al abrir una página web)
        if e.type() in (QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.Wheel) and B.abierta and self.isVisible() and self.conf["bloqueo"]:
            self.bloq.start()
        return False

    def _pon(self, w):
        while self.pila.count():
            v = self.pila.widget(0)
            self.pila.removeWidget(v)
            v.deleteLater()
        self.pila.addWidget(w)

    # ------------------------------------------------------------ entrar
    def _entrada(self):
        nueva = not B.existe
        self.p1, self.p2 = QLineEdit(), QLineEdit()
        for p, t in ((self.p1, "Contraseña maestra"), (self.p2, "Otra vez")):
            p.setEchoMode(QLineEdit.Password)
            p.setPlaceholderText(t)
            p.setAccessibleName(t)
            p.returnPressed.connect(self.entrar)
        self.b_en = pri("Crear bóveda" if nueva else "Abrir", "contrasenas", self.entrar)
        self.av = lab("", "warm", wrap=True)
        fz = Segmentos(30)
        fz.setFixedHeight(9)
        self.p1.textChanged.connect(lambda t: fz.poner(min(1, boveda.fuerza(t) / 80)))
        ver = ib("ojo", "Mostrar", lambda: [p.setEchoMode(QLineEdit.Normal if p.echoMode() == QLineEdit.Password else QLineEdit.Password) for p in (self.p1, self.p2)])
        c = V(H(Icono("contrasenas", 34, "ac"), (V(lab("Crea tu bóveda" if nueva else "Bóveda cerrada", "title"), dim("Elige una contraseña maestra larga que no uses en otro lugar. Si la olvidas nadie podrá abrir la bóveda." if nueva else "Escribe tu contraseña maestra.", wrap=True), g=3), 1), g=16), 4, H((self.p1, 1), ver), g=12, m=(28, 26, 28, 26))
        if nueva:
            for w in (fz, self.p2):
                c.addWidget(w)
            c.addWidget(btn("Sugerir una frase", "azar", self._sugiere, "ghost"))
        c.addWidget(self.av)
        self.av.hide()
        c.addLayout(H(*([btn("Importar una bóveda…", "baja", self._trae_archivo, "ghost")] if nueva else []), None, self.b_en))
        t = caja(c, role="card")
        t.setMaximumWidth(520)
        w = QWidget()
        w.setLayout(V(cabeza("contraseñas"), None, H(None, (t, 6), None), None, None, m=(20, 8, 20, 14)))
        self._pon(w)
        QTimer.singleShot(0, self.p1.setFocus)

    def _sugiere(self):
        t = boveda.generar("frase", 5)[0]
        for p in (self.p1, self.p2):
            p.setText(t)
            p.setEchoMode(QLineEdit.Normal)
        self._avisa("Apúntala en papel y guárdala antes de continuar.")

    def _avisa(self, t):
        self.av.setText(t)
        self.av.show()

    def entrar(self):
        t = self.p1.text()
        if not t or not self.b_en.isEnabled():
            return
        if not B.existe:
            if len(t) < 10:
                return self._avisa("Usa al menos 10 caracteres.")
            if t != self.p2.text():
                return self._avisa("Las dos no son iguales.")
            B.crear(t)
            return self._abierta()
        self.b_en.setEnabled(False)

        def mal(e):
            self.b_en.setEnabled(True)
            self.p1.selectAll()
            self.p1.setFocus()
            self._avisa("Esa no es la contraseña." if isinstance(e, InvalidTag) else f"No se pudo leer la bóveda: {e}")
        tarea(lambda: B.leer(t), lambda r: (B.entrar(r), self._abierta()), mal, self)

    def _trae_archivo(self):
        r = abrir_archivos(self, "Bóveda de PachiMicroOS", Path.home(), "Bóveda (*.pachi);;Todo (*)", False)
        if r:
            import shutil
            shutil.copy2(r, boveda.ARCHIVO)
            os.chmod(boveda.ARCHIVO, 0o600)
            self._entrada()

    def bloquear(self):
        for d in self.findChildren(QDialog):
            d.reject()
        self._limpia()
        self.x, self.fil = None, {}
        B.bloquear()
        self._entrada()
        self.decir("Bóveda cerrada")

    # ------------------------------------------------------------ interfaz
    def _abierta(self):
        if self.conf["bloqueo"]:
            self.bloq.start()
        self.l_l, self.l_e, self.l_d, self.l_r = V(g=2), V(g=2), V(g=0), V()
        s1, self.i1 = sw("Bloquear a los 5 min", self.conf["bloqueo"], lambda v: self._conf("bloqueo", v))
        s2, self.i2 = sw("Borrar portapapeles", self.conf["limpia"], lambda v: self._conf("limpia", v))
        self.cb = Buscar("Buscar en la bóveda", lambda *_: self._lista())
        self.izq = caja(V((scroll(V(self.l_l, 10, h2("Seguridad"), s1, s2, btn("Cambiar maestra", "contrasenas", self.cambia_maestra, "ghost", "Cambiar la contraseña maestra"), None, g=8, m=(0, 0, 8, 0))), 1)), ancho=226)
        self.cen = QWidget()
        self.cen.setLayout(V(self.cb, (scroll(V(self.l_e, None)), 1), g=8))
        self.cen.setMinimumWidth(220)
        self.b_at = btn("Volver a la lista", "izq", self._vuelve, "ghost")
        self.der = scroll(V(H(self.b_at, None), self.l_d, self._generador(), self.l_r, None, g=12, m=(0, 0, 6, 0)))
        w = QWidget()
        w.setLayout(V(cabeza("contraseñas", btn("Importar", "baja", self.importa), btn("Bloquear", "contrasenas", self.bloquear), pri("Nueva", "mas", self.nueva)), (H(self.izq, (self.cen, 3), (self.der, 6), g=16), 1), g=12, m=(20, 8, 20, 14)))
        self._pon(w)
        self.pinta()
        self._ancho()
        if self.pend:
            h, self.pend = self.pend, None
            QTimer.singleShot(0, lambda: self.nueva_para(h))

    def _conf(self, k, v):
        self.conf[k] = v
        bus.guardar_json(CONF, self.conf)
        if k == "bloqueo":
            self.bloq.start() if v else self.bloq.stop()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if B.abierta:
            self._ancho()

    def _ancho(self):
        """En ventanas angostas se ve la lista o la ficha, no las dos."""
        a = self.width()
        self.izq.setVisible(a > 640)
        junto = a > 900
        self.b_at.setVisible(not junto)
        self.cen.setVisible(junto or not self.x)
        self.der.setVisible(junto or bool(self.x))

    def _vuelve(self):
        self.x = None
        self.pinta()
        self._ancho()

    def pinta(self):
        self._lado()
        self._lista()
        self._detalle()
        self._resumen()

    def _filtra(self, k):
        e = B.entradas
        if k == "fav":
            return [x for x in e if x.get("fav")]
        if k in TIPOS:
            return [x for x in e if x["tipo"] == k]
        if isinstance(k, tuple):
            return [x for x in e if x.get("carpeta") == k[1]] if k[0] == "c" else [x for x in e if x["id"] in k[1]]
        return e

    def _lado(self):
        vaciar(self.l_l)

        def fila(i, t, k):
            f = Fila(Icono(i, 16, "ac"), (lab(t, "ac" if self.que == k else None, corta=True), 1), dim(str(len(self._filtra(k)))), sel=self.que == k, m=(10, 8, 10, 8))
            f.clic.connect(lambda: self._ir(k))
            self.l_l.addWidget(f)
        fila("contrasenas", "Todo", "todo")
        fila("estrella", "Favoritos", "fav")
        for k, (_, n, i) in TIPOS.items():
            fila(i, n, k)
        cs = sorted({x["carpeta"] for x in B.entradas if x.get("carpeta")}, key=str.lower)
        if cs:
            self.l_l.addSpacing(8)
            self.l_l.addWidget(h2("Carpetas"))
            for c in cs:
                fila("archivos", c, ("c", c))

    def _ir(self, k):
        self.que = k
        QTimer.singleShot(0, lambda: (self._lado(), self._lista()))

    def _lista(self):
        vaciar(self.l_e)
        b = self.cb.text().lower().split()
        mal = self._problemas()
        l = [x for x in self._filtra(self.que) if all(p in " ".join(str(x.get(k, "")) for k in ("sitio", "usuario", "url", "notas", "carpeta")).lower() for p in b)]
        self.filas = {}
        for x in sorted(l, key=lambda x: (not x.get("fav"), x["sitio"].lower())):
            s = x.get("usuario") or ("termina en " + x["numero"][-4:] if x.get("numero") else "") or TIPOS[x["tipo"]][0].lower()
            p = [n for n, q in mal.items() if x["id"] in q]
            i = Icono("escudo", 15, "warm") if p else Icono("der", 13, "dim")
            i.setToolTip(", ".join(p).capitalize())
            f = Fila(Letra(x["sitio"]), (V(lab(x["sitio"], "b", corta=True), dim(s, corta=True), g=1), 1), i, m=(10, 9, 12, 9), g=12, sel=bool(self.x and self.x["id"] == x["id"]))
            f.clic.connect(lambda x=x: self.abre(x))
            f.doble.connect(lambda x=x: self.copia(x.get("contraseña") or x.get("numero") or "", "Contraseña copiada"))
            f.menu.connect(lambda g, x=x: menu(self, ("Copiar usuario", "persona", lambda: self.copia(x.get("usuario", ""))), ("Copiar contraseña", "contrasenas", lambda: self.copia(x.get("contraseña", ""))), ("Editar", "lapiz", lambda: self.edita(x)), ("Duplicar", "copiar", lambda: B.poner({**x, "id": None, "sitio": x["sitio"] + " (copia)"}) and self.pinta()), None, ("Eliminar", "basura", lambda: self.elimina(x))).exec(g))
            self.filas[x["id"]] = f
            self.l_e.addWidget(f)
        if not l:
            self.l_e.addWidget(dim("Nada con ese nombre." if b else "Tu bóveda está vacía. Crea una entrada con «Nueva» o trae las que tengas con «Importar»." if not B.entradas else "Nada en esta sección.", wrap=True))

    def abre(self, x):
        for i, f in self.filas.items():
            f.marcar(i == x["id"])
        self.x, self.visible = x, False
        self._detalle()
        self._ancho()

    # ------------------------------------------------------------ ficha
    def _detalle(self):
        vaciar(self.l_d)
        self.cod = None
        if self.x:
            self.x = next((y for y in B.entradas if y["id"] == self.x["id"]), None)
        x = self.x
        if not x:
            self.l_d.addWidget(caja(V(lab("Elige una entrada", "b"), dim("Doble clic en la lista copia su contraseña.", wrap=True), g=4, m=(20, 20, 20, 20)), role="card"))
            return
        h = boveda.host_de(x.get("url"))
        b_f = ib("estrella", "Favorito", self._fav, color="warm" if x.get("fav") else None)
        c = V(H(Letra(x["sitio"]), (V(lab(x["sitio"][:40], "title"), dim(h or TIPOS[x["tipo"]][0], corta=True), g=1), 1), b_f, btn("Editar", "lapiz", lambda: self.edita(x)), *([pri("Abrir sitio", "navegador", lambda: bus.abrir("navegador", "abrir_url", x["url"] if "//" in x["url"] else "https://" + x["url"]))] if h else []), g=10), 6, g=0, m=(20, 18, 20, 14))

        def campo(n, w, *bot):
            c.addWidget(Fila((V(dim(n), w, g=3), 1), *bot, linea=True, m=(0, 9, 0, 9)))

        def secreto(n, k, t="Copiada"):
            v = x[k]
            e = QLabel(pintada(v) if self.visible else f"<span style='font-size:{theme.font_size() + 3}px'>{'•' * min(16, max(8, len(v)))}</span>")
            e.setTextFormat(Qt.RichText)
            e.setWordWrap(True)
            if self.visible:
                e.setTextInteractionFlags(Qt.TextSelectableByMouse)
            e.setAccessibleName(n)
            campo(n, e, ib("ojo", "Mostrar u ocultar", self._ojo), ib("copiar", "Copiar", lambda: self.copia(v, t)))
        for k, n in (("usuario", "Usuario"), ("titular", "Titular")):
            if x.get(k):
                campo(n, lab(x[k], z=2, corta=True), ib("copiar", "Copiar", lambda k=k: self.copia(x[k], "Copiado", False)))
        if x.get("numero"):
            secreto("Número", "numero", "Número copiado")
        if x.get("contraseña"):
            secreto("Contraseña", "contraseña", "Contraseña copiada")
        if x.get("vence"):
            campo("Vence", lab(x["vence"], z=2))
        if x.get("cvv"):
            secreto("Código de seguridad", "cvv", "Código copiado")
        if x.get("totp"):
            self.cod, self.rel = lab("", "ac", z=11), Reloj()
            campo("Código de un solo uso", self.cod, self.rel, ib("copiar", "Copiar código", lambda: self.copia(self.cod.text().replace(" ", ""), "Código copiado")))
            self._tic()
        if x["tipo"] == "wifi" and x.get("contraseña"):
            campo("Compartir con un teléfono", self._qr(x))
        if x.get("notas"):
            e = lab(x["notas"], wrap=True)
            e.setTextInteractionFlags(Qt.TextSelectableByMouse)
            campo("Notas", e)
        av = [t for n, t in (("repetidas", "Usas esta misma contraseña en otro sitio."), ("débiles", "Es fácil de adivinar: conviene cambiarla."), ("filtradas", f"Apareció {self.fil.get(x['id'], 0)} veces en filtraciones: cámbiala ya.")) if x["id"] in self._problemas()[n]]
        for t in av:
            c.addWidget(Fila(Icono("escudo", 15, "warm"), (lab(t, "warm", wrap=True), 1), m=(0, 8, 0, 4)))
        c.addSpacing(8)
        c.addLayout(H(dim(f"Cambiada el {fecha(x.get('cambiada', x['creada']))}"), *([btn(f"{len(x['antes'])} anteriores", "rep", self._antes, "ghost")] if x.get("antes") else []), None, dim(f"usada el {fecha(x['usada'])}" if x.get("usada") else "sin usar"), ib("basura", "Eliminar", lambda: self.elimina(x))))
        self.l_d.addWidget(caja(c, role="card"))

    def _qr(self, x):
        import segno
        from PySide6.QtGui import QImage, QPixmap
        e = lambda t: re.sub(r'([\\;,:"])', r"\\\1", t)
        q = segno.make(f"WIFI:T:{e(x.get('seguridad') or 'WPA')};S:{e(x['sitio'])};P:{e(x['contraseña'])};;", error="m")
        m = [list(f) for f in q.matrix_iter(border=2)]
        im = QImage(len(m), len(m), QImage.Format_RGB32)
        for j, f in enumerate(m):
            for i, v in enumerate(f):
                im.setPixelColor(i, j, QColor("#000" if v else "#fff"))
        w = QLabel()
        w.setPixmap(QPixmap.fromImage(im.scaled(150, 150)) if self.visible else QPixmap())
        if not self.visible:
            w.setText("Toca el ojo para ver su código QR")
        return w

    def _ojo(self):
        self.visible = not self.visible
        self._detalle()

    def _fav(self):
        B.poner({**self.x, "fav": not self.x.get("fav")})
        self.pinta()

    def _antes(self):
        menu(self, *[(f"{a[0]}   ·   hasta el {fecha(a[1])}", "copiar", lambda a=a: self.copia(a[0])) for a in self.x["antes"]]).exec(self.cursor().pos())

    def _tic(self):
        a = QApplication.activeWindow()
        v = a and a.windowHandle()
        if v and v is not self._vig:
            self._vig = v
            v.removeEventFilter(self)
            v.installEventFilter(self)
        try:
            if B.abierta and self.cod is not None and self.x and self.isVisible():
                c, q, p = boveda.totp(self.x["totp"])
                self.cod.setText(f"{c[:len(c) // 2]} {c[len(c) // 2:]}")
                self.rel.poner(q, p)
        except Exception:
            self.cod.setText("secreto no válido")

    cod = None

    def copia(self, t, aviso="Copiado", secreto=True):
        if not t:
            return
        from PySide6.QtCore import QMimeData
        m = QMimeData()
        m.setText(t)
        if secreto:  # los historiales de portapapeles (Klipper, CopyQ) lo respetan
            m.setData("x-kde-passwordManagerHint", b"secret")
        QApplication.clipboard().setMimeData(m)
        if self.x:
            B.clave(self.x)
        if secreto and self.conf["limpia"]:
            self._copiado = t
            self.limp.start()
            aviso += " · se borra en 20 s"
        self.decir(aviso)

    def _limpia(self):
        if self._copiado and QApplication.clipboard().text() == self._copiado:
            QApplication.clipboard().clear()
            self.decir("Portapapeles limpio")
        self._copiado = None
        self.limp.stop()

    # ------------------------------------------------------------ cambios
    def nueva(self, x=None):
        d = Ficha(self, x if isinstance(x, dict) else {"tipo": self.que if self.que in TIPOS else "acceso", "carpeta": self.que[1] if isinstance(self.que, tuple) and self.que[0] == "c" else ""})
        if d.exec() and B.abierta:
            self.x = B.poner(d.x)
            self.pinta()
            self._ancho()
            self.decir("Guardada")

    def edita(self, x):
        self.nueva(x)

    def nueva_para(self, host):
        """La llama el Navegador."""
        if not B.abierta:
            self.pend = host
            return
        self.nueva({"tipo": "acceso", "sitio": (host or "").removeprefix("www."), "url": f"https://{host}" if host else "", "contraseña": boveda.generar("azar", 20, mayus=True)[0]})

    def elimina(self, x):
        if confirma(self, "Eliminar", f"Se borra «{x['sitio']}» de la bóveda. No se puede deshacer.", "Eliminar"):
            B.quitar(x)
            self.x = None
            self.pinta()
            self._ancho()

    def _pide(self, t):
        v, ok = QInputDialog.getText(self, "Contraseñas", t, QLineEdit.Password)
        return v if ok else None

    def cambia_maestra(self):
        v = self._pide("Tu contraseña maestra actual:")
        if v is None:
            return
        if not B.comprobar(v):
            return self.decir("Esa no es tu contraseña actual. No se cambió nada")
        n = self._pide("La nueva (mínimo 10 caracteres):")
        if n is None:
            return
        if len(n) < 10 or self._pide("Otra vez:") != n:
            return self.decir("Muy corta o no coinciden. No se cambió nada")
        B.cambiar_clave(n)
        self.decir("Contraseña maestra cambiada")

    def importa(self):
        m = menu(self, ("Importar un archivo…", "baja", self._importa), None, ("Copia cifrada de la bóveda…", "disco", self._copia), ("Exportar sin cifrar (CSV)…", "sube", self._csv))
        m.exec(self.cursor().pos())

    def _importa(self):
        r = abrir_archivos(self, "Bitwarden, Proton Pass, Firefox, Chrome, KeePassXC o Pachi", Path.home(), "Exportaciones (*.json *.csv *.zip *.pachi *.dat *.3.0);;Todo (*)", False)
        if not r:
            return
        try:
            k = self._pide("Contraseña maestra de ese archivo:") if boveda.pide_clave(r) else None
            l = boveda.importar(r, k)
        except InvalidTag:
            return self.decir("Esa no es la contraseña de ese archivo")
        except Exception as e:
            return self.decir(f"No se pudo importar: {e}")
        ya = {(y["sitio"].lower(), y.get("usuario", ""), y.get("contraseña", "")) for y in B.entradas}
        n = 0
        for x in l:
            x = B.completa({k: v for k, v in x.items() if k != "id"})
            if (x["sitio"].lower(), x.get("usuario", ""), x.get("contraseña", "")) not in ya:
                B.entradas.append(x)
                n += 1
        B.guardar()
        self.pinta()
        self.decir(f"{n} importadas{f', {len(l) - n} ya estaban' if n < len(l) else ''}. Borra el archivo que exportaste: no está cifrado")

    def _copia(self):
        r = guardar_como(self, "Copia cifrada", f"boveda {datetime.now():%Y-%m-%d}.pachi", "Bóveda (*.pachi)")
        if r:
            import shutil
            shutil.copy2(boveda.ARCHIVO, r)
            self.decir(f"Copia cifrada en {r}")

    def _csv(self):
        if confirma(self, "Exportar sin cifrar", "Cualquiera que abra ese archivo podrá leer todas tus contraseñas. Úsalo solo para pasarte a otro programa y bórralo después.", "Exportar"):
            v = self._pide("Confirma tu contraseña maestra:")
            if v is None or not B.comprobar(v):
                return self.decir("No se exportó")
            r = guardar_como(self, "Exportar", "contraseñas.csv", "CSV (*.csv)")
            if r:
                boveda.exportar_csv(r)
                self.decir(f"Exportado sin cifrar en {r}")

    # ------------------------------------------------------------ generador y revisión
    def _generador(self):
        g = self.conf["gen"]
        self.g_t = QLabel()
        self.g_t.setTextFormat(Qt.RichText)
        self.g_t.setWordWrap(True)
        self.g_t.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.g_s, self.g_l = Segmentos(40), V(g=10)
        self.g_s.setFixedHeight(9)
        c = V(H(h2("Generador"), None, Seg(["Frase", "Aleatoria", "PIN"], self._g_modo, g[0])), caja(H((self.g_t, 1), ib("rep", "Otra", self._g), ib("copiar", "Copiar", lambda: self.copia(self.g_v)), g=6, m=(16, 10, 10, 10)), "up"), self.g_s, self.g_l, g=10, m=(20, 16, 20, 16))
        self._g_modo(g[0])
        return caja(c, role="card")

    def _g_modo(self, i):
        g = self.conf["gen"]
        g[0] = i
        vaciar(self.g_l)

        def pon(k, v):
            g[k] = int(v)
            self._g()
        s = lambda t, k: sw(t, bool(g[k]), lambda v: pon(k, v))[0]
        if i == 0:
            self.g_l.addWidget(Ajuste("Palabras", 3, 9, g[1], lambda v: pon(1, v)))
            self.g_l.addLayout(H((s("Números", 2), 1), (s("Mayúsculas", 3), 1), g=24))
        elif i == 1:
            self.g_l.addWidget(Ajuste("Largo", 8, 64, g[4], lambda v: pon(4, v)))
            self.g_l.addLayout(H((s("Números", 5), 1), (s("Signos", 6), 1), g=24))
        else:
            self.g_l.addWidget(Ajuste("Cifras", 4, 12, g[7], lambda v: pon(7, v)))
        self._g()

    def _g(self):
        g = self.conf["gen"]
        self.g_v, b = boveda.generar("frase", g[1], bool(g[2]), bool(g[3])) if g[0] == 0 else boveda.generar("azar", g[4], bool(g[5]), True, bool(g[6])) if g[0] == 1 else boveda.generar("pin", g[7])
        self.g_t.setText(pintada(self.g_v))
        self.g_s.poner(min(1, b / 100))
        self.g_s.setToolTip(f"{b:.0f} bits de azar")
        bus.guardar_json(CONF, self.conf)

    def _problemas(self):
        v = {}
        for x in B.entradas:
            if x["tipo"] == "acceso" and x.get("contraseña"):
                v.setdefault(x["contraseña"], []).append(x["id"])
        return {"repetidas": {i for l in v.values() if len(l) > 1 for i in l}, "débiles": {i for c, l in v.items() if boveda.fuerza(c) < 45 for i in l}, "filtradas": {i for i, n in self.fil.items() if n}}

    def _resumen(self):
        vaciar(self.l_r)
        p = self._problemas()
        r = Rejilla(130, 10, 3)
        ws = []
        for n, q in p.items():
            sin = n == "filtradas" and not self.fil
            uno = {"repetidas": "repetida", "débiles": "débil", "filtradas": "filtrada"}[n]
            f = Fila((V(lab("?" if sin else str(len(q)), "warm" if q else "ac", z=10), lab("revisar filtradas" if sin else uno if len(q) == 1 else n, corta=True), g=4), 1), m=(16, 14, 16, 14), sel=True)
            f.setCursor(Qt.PointingHandCursor)
            f.setToolTip("Compara tus contraseñas con filtraciones conocidas sin enviarlas: solo sale un trozo de su huella (Have I Been Pwned)" if sin else "Ver cuáles")
            f.clic.connect(self._filtradas if sin else lambda q=q: self._ir(("ids", q)))
            ws.append(f)
        r.poner(ws)
        self.l_r.addWidget(r)

    def _filtradas(self):
        l = [(x["id"], x["contraseña"]) for x in B.entradas if x["tipo"] == "acceso" and x.get("contraseña")]
        if not l:
            return
        self.decir("Revisando filtraciones conocidas…")

        def rev():
            o, c = {}, {}
            for i, t in l:
                if t not in c:
                    c[t] = boveda.filtrada(t)
                    time.sleep(.05)
                o[i] = c[t]
            return o

        def ok(r):
            self.fil = r
            self.pinta()
            n = sum(bool(v) for v in r.values())
            self.decir(f"{n} aparecen en filtraciones: cámbialas" if n else "Ninguna aparece en filtraciones conocidas")
        tarea(rev, ok, lambda e: self.decir(f"No se pudo revisar: {e}"), self)

    def closeEvent(self, e):
        QApplication.instance().removeEventFilter(self)
        self._limpia()
        if B.abierta:
            B.guardar()
        B.bloquear()
        e.accept()
