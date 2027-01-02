"""Puente: archivos y texto entre la computadora y el teléfono, por el wifi de casa y sin cuentas."""
import os
import re
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QLabel, QPlainTextEdit, QProgressBar

from core import archivos, bus, settings, sinc
from core.puente import APK, PUERTO, abre_cortafuegos, cortafuegos, destino, direcciones, enviar, orden_cortafuegos, puente
from core.mandos import remotos
from core.ui import (Fila, H, Icono, Pagina, V, abrir_archivos, aviso, btn, cabeza, caja, card, confirma, cuando, dim, elegir_carpeta, falla, h2, ib, lab, menu, pri, scroll, sw, tam, tarea, vaciar)

ICONO = {"img": "img", "raw": "darkroom", "aud": "musica", "vid": "video", "lec": "lector"}


class Puente(Pagina):
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.cur, self.uniendo, self.espera = None, False, []
        self.izq, self.der = V(g=12), V(g=12)
        self.av = card(g=8)
        self.barra, self.b_t = QProgressBar(), dim()
        self.c_bar = card(self.b_t, self.barra, g=8)
        self.c_bar.hide()
        self.b_on = btn("", "puente", self.conmuta)
        iz = scroll(caja(self.izq))
        iz.setFixedWidth(330)
        self.setLayout(V(cabeza("puente", ib("archivos", "Carpeta de lo recibido", self.carpeta), ib("ajustes", "Opciones", self.opciones), self.b_on), (H(iz, (scroll(caja(V(self.av, self.c_bar, self.der, None, g=12))), 1), g=14), 1), g=8, m=(20, 8, 20, 14)))
        puente.s.cambio.connect(self.cambio, Qt.QueuedConnection)
        puente.s.avance.connect(self.avance, Qt.QueuedConnection)
        remotos.lista.connect(self.cambio)
        self._t = QTimer(self, singleShot=True, interval=60)
        self._t.timeout.connect(self.pinta)
        self._r = QTimer(self, interval=5000)  # quién sigue conectado y si cambió la red
        self._r.timeout.connect(self.late)
        self._r.start()
        self._firma = None
        if bus.launcher:
            bus.launcher.oye_puente()
        if settings.get("puente_activo") is not False:
            puente.enciende()
        self.pinta()

    # ---- estado
    def cambio(self):
        self._t.start()

    def late(self):
        f = (tuple(direcciones()), tuple(puente.conectado(t["id"]) for t in puente.tels))
        if f != self._firma:
            self._firma = f
            self.pinta()

    def avance(self, n, a, t):
        self.c_bar.setVisible(bool(n))
        if n:
            self.b_t.setText(f"Recibiendo {n} · {tam(a)} de {tam(t)}")
            self.barra.setMaximum(1000)
            self.barra.setValue(int(1000 * a / t) if t else 0)

    def conmuta(self):
        if puente.activo:
            puente.apaga()
            settings.set("puente_activo", False)
        else:
            settings.set("puente_activo", True)
            puente.enciende()
        self.pinta()

    def tel(self):
        """El teléfono elegido: el que se tocó, el conectado o el último visto."""
        ts = puente.tels
        t = next((t for t in ts if t["id"] == self.cur), None)
        return t or max(ts, key=lambda t: (puente.conectado(t["id"]), t["visto"]), default=None)

    # ---- pintar
    def pinta(self):
        ts, t, on = puente.tels, self.tel(), puente.activo
        if t and self.espera:  # lo que se quiso mandar antes de unir el teléfono
            e, self.espera = self.espera, []
            self.manda(e)
        if self.uniendo and len(ts) > self.uniendo - 1:
            self.uniendo = False
        self.b_on.setText("Encendido" if on else "Encender")
        self.b_on.tono("sec" if on else "pri")
        self.b_on.setToolTip("Apagar el puente" if on else "")
        vaciar(self.izq)
        vaciar(self.der)
        ds = direcciones()
        if not on:
            self.izq.addWidget(card(Icono("puente", 30), lab("El puente está apagado", "b"), dim(puente.error or "Enciéndelo para pasar archivos y texto con tu teléfono.", wrap=True), pri("Encender", "puente", self.conmuta), g=10))
        elif not ds:
            self.izq.addWidget(card(Icono("puente", 30), lab("Sin red", "b"), dim("Conecta la computadora al mismo wifi que tu teléfono.", wrap=True), g=10))
        elif not ts or self.uniendo:
            self.izq.addWidget(self._qr(ds))
        if ts:
            f = V(g=2)
            for x in ts:
                c = puente.conectado(x["id"])
                w = Fila(Icono("tel", 20, "ac" if c else "dim"), (V(lab(x["nombre"], "b", corta=True), dim(("Conectado" if c else f"Visto {cuando(x['visto']).lower()}") + (" · cifrado" if x.get("app") else " · navegador")), g=1), 1), ib("puntos", "Opciones del teléfono", lambda _=0, x=x: self.m_tel(x)), sel=x is t and len(ts) > 1, m=(8, 6, 2, 6))
                w.clic.connect(lambda i=x["id"]: (setattr(self, "cur", i), self.cambio()))
                f.addWidget(w)
            self.izq.addWidget(card(h2("Tus teléfonos"), f, *([btn("Unir otro teléfono", "mas", self.otro)] if on and ds and not self.uniendo else []), g=8))
        self.izq.addStretch(1)
        self._avisos(on, ds, ts)
        self._derecha(t, on)
        n = sum(puente.conectado(x["id"]) for x in ts)
        self.decir("Apagado" if not on else f"{n} {'teléfono conectado' if n == 1 else 'teléfonos conectados'}" if n else "Listo" if ts else "Esperando a que unas un teléfono", f"{ds[0][0]}:{PUERTO}" if on and ds else "")

    def _qr(self, ds):
        import segno
        ip = settings.get("puente_ip")
        ip = ip if ip in [d[0] for d in ds] else ds[0][0]
        m = [bytes(r) for r in segno.make(puente.url(ip), error="l").matrix]
        n, k, b = len(m), 5, 3
        im = QImage(n + 2 * b, n + 2 * b, QImage.Format_RGB32)
        im.fill(Qt.white)
        for y, r in enumerate(m):
            for x, v in enumerate(r):
                if v:
                    im.setPixel(x + b, y + b, 0xFF000000)
        q = QLabel()
        px = self.devicePixelRatioF()
        pm = QPixmap.fromImage(im.scaled(int(im.width() * k * px), int(im.height() * k * px)))
        pm.setDevicePixelRatio(px)
        q.setPixmap(pm)
        q.setAlignment(Qt.AlignCenter)
        q.setAccessibleName("Código QR para unir el teléfono")
        c = puente.codigo
        L = [h2("Une tu teléfono"), q, dim("Con el teléfono en el mismo wifi, abre la cámara y apunta al código. Sirve una sola vez.", wrap=True),
             H(V(dim("¿Sin cámara? Abre en el teléfono"), lab(f"http://{ip}:{PUERTO}", "b"), g=1)), H(V(dim("y escribe este código"), lab(f"{c[:4]} {c[4:]}", "b", z=5), g=1))]
        if len(ds) > 1:
            L.append(btn(f"Otra red ({len(ds)})", "puente", lambda: menu(self, *[(f"{a} · {n}", "ok" if a == ip else None, lambda a=a: (settings.set("puente_ip", a), self.pinta())) for a, _, n in ds]).exec(self.cursor().pos())))
        if self.uniendo:
            L.append(btn("Cancelar", "x", lambda: (setattr(self, "uniendo", False), self.pinta())))
        return card(*L, g=10)

    def _avisos(self, on, ds, ts):
        """El cortafuegos de MX, Fedora u openSUSE puede no dejar entrar al teléfono."""
        vaciar(self.av.layout())
        f = on and ds and not settings.get("puente_cortafuegos") and not any(t.get("visto", 0) > t["desde"] + 5 for t in ts) and cortafuegos()
        self.av.setVisible(bool(f))
        if f:
            self.av.layout().addLayout(H(Icono("escudo", 22, "warm"), (V(lab("El cortafuegos de la computadora está encendido", "b"), dim("Puede que el teléfono no logre entrar. Dale permiso solo a tu red de casa; te pedirá tu contraseña.", wrap=True), g=2), 1), btn("Ver la orden", "terminal", lambda: self._orden(f)), pri("Permitir", "escudo", lambda: self._permite(f)), g=10))

    def _orden(self, f):
        aviso(self, "Lo que se va a ejecutar", orden_cortafuegos(f).replace(" && ", "\n\n"))

    def _permite(self, f):
        self.decir("Esperando tu contraseña…")
        tarea(lambda: abre_cortafuegos(f), lambda ok: (self.pinta(), self.decir("El teléfono ya puede entrar" if ok else "Cancelado")), lambda e: falla(self, "Cortafuegos", e), self)

    def _derecha(self, t, on):
        ok = bool(t) and on
        a = card(Icono("sube", 34), lab(f"Suelta aquí archivos para «{t['nombre']}»" if t else "Suelta aquí archivos para tu teléfono", "b", wrap=True), dim("También carpetas: se mandan en un .zip. O usa «Enviar al teléfono» en Archivos." if t else "Primero une un teléfono con el código de la izquierda.", wrap=True),
                 H(pri("Enviar archivos…", "sube", self.elige), btn("Pegar texto", "copiar", self.pega), btn("Escribir…", "texto", self.escribe), None), g=10, m=(20, 20, 20, 18))
        for b in a.findChildren(type(self.b_on)):
            b.setEnabled(ok)
        self.der.addWidget(a)
        if t and t.get("sinc"):
            self.der.addWidget(self._juntos(t, on))
        mias = [x for x in reversed(puente.lista) if t and x["para"] == t["id"]]
        if mias:
            f = V(g=0)
            for i, x in enumerate(mias):
                f.addWidget(Fila(Icono("texto" if x["que"] == "texto" else self._icono(x["ruta"]), 18), (lab(" ".join(x["texto"].split())[:200] if x["que"] == "texto" else x["nombre"], corta=True), 1),
                                 dim("En su lista" if x["que"] == "texto" else "Ya lo bajó" if x["listo"] else tam(x["tam"])), ib("x", "Quitar", lambda _=0, x=x: puente.quita(x["id"], x["para"])), linea=i < len(mias) - 1, m=(4, 2, 0, 2)))
            self.der.addWidget(card(h2("Para el teléfono"), f, g=6))
        f = V(g=0)
        for i, x in enumerate(puente.hist[:40]):
            tx = x["que"] == "texto"
            url = tx and re.fullmatch(r"https?://\S+", x["dato"])
            hay = tx or os.path.exists(x["dato"])
            w = Fila(Icono("enlace" if url else "texto" if tx else self._icono(x["dato"]), 18, "ac" if hay else "dim"), (V(lab(" ".join(x["dato"].split())[:300] if tx else os.path.basename(x["dato"]), corta=True), dim(f"{x['de']} · {cuando(x['t']).lower()}" + ("" if hay else " · ya no está en su carpeta")), g=1), 1),
                     *([ib("copiar", "Copiar", lambda _=0, x=x: self.copia(x["dato"]))] if tx else []), ib("puntos", "Más", lambda _=0, x=x: self.m_rec(x)), linea=i < len(puente.hist) - 1, m=(4, 5, 0, 5))
            w.clic.connect(lambda x=x: self.abre(x))
            w.menu.connect(lambda _, x=x: self.m_rec(x))
            f.addWidget(w)
        if not puente.hist:
            f.addWidget(dim("Lo que mandes desde el teléfono aparecerá aquí y se guardará en " + self._corto(destino()) + ".", wrap=True))
        self.der.addWidget(card(H(h2("Recibido"), None, *([ib("basura", "Vaciar la lista (los archivos se quedan)", self.vacia)] if puente.hist else [])), f, g=6))

    def _juntos(self, t, on):
        """Lo que está igual en los dos lados, sus copias y los mandos."""
        try:
            n = len([e for e in os.scandir(sinc.textos()) if e.name.endswith(".html")])
        except OSError:
            n = 0
        c, hay = sinc.copias(t["nombre"]), bool(t.get("copia"))
        man = [x.nombre for x in remotos.l.values()]
        return card(h2(f"Igual aquí y en «{t['nombre']}»"),
                    Fila(Icono("editor", 18), (V(lab("Textos, código, haikús, calendario, favoritos y fuentes", "b", wrap=True), dim(f"Puestos al día {cuando(t['sinc']).lower()}. Las contraseñas nunca se comparten.", wrap=True), g=1), 1), btn(f"{n} {'texto' if n == 1 else 'textos'}", "editor", lambda: menu(self, *([(e[:-5], "editor", lambda e=e: bus.abrir("editor", "abrir_archivo", os.path.join(sinc.textos(), e))) for e in sorted(os.listdir(sinc.textos()), key=lambda e: -os.path.getmtime(os.path.join(sinc.textos(), e))) if e.endswith(".html") and not e.startswith(".")][:25] if n else [("Aún no hay textos", None, lambda: None)])).exec(self.cursor().pos())), linea=True, m=(4, 6, 0, 6)),
                    Fila(Icono("img", 18), (V(lab("Copias de seguridad", "b"), dim(f"Última {cuando(t['copia']).lower()} · {self._corto(c)}" if hay else "Enciéndelas en el teléfono: Puente, Copias de seguridad.", wrap=True), g=1), 1), *([btn("Ver copias", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", c))] if hay else []), linea=True, m=(4, 6, 0, 6)),
                    Fila(Icono("juegos", 18, "ac" if man else "dim"), (V(lab("Mando", "b"), dim("Jugando: " + ", ".join(man) if man else "El teléfono maneja juegos, PachiBand, la música y las páginas del Lector.", wrap=True), g=1), 1), linea=False, m=(4, 6, 0, 6)), g=6)

    @staticmethod
    def _corto(r):
        c = os.path.expanduser("~")
        return "~" + r[len(c):] if r.startswith(c) else r

    @staticmethod
    def _icono(r):
        return ICONO.get(archivos.clase(r, False), "editor")

    # ---- teléfonos
    def otro(self):
        puente.nueva_clave()
        self.uniendo = len(puente.tels) + 1
        self.pinta()

    def m_tel(self, x):
        menu(self, ("Cambiar nombre…", "lapiz", lambda: self._nombre(x)), ("Desunir", "x", lambda: confirma(self, "Desunir", f"«{x['nombre']}» ya no podrá mandar ni recibir nada.", "Desunir") and puente.desune(x["id"]))).exec(self.cursor().pos())

    def _nombre(self, x):
        n, ok = QInputDialog.getText(self, "Nombre del teléfono", "Nombre:", text=x["nombre"])
        if ok:
            puente.renombra(x["id"], n)

    # ---- mandar
    def enviar(self, rutas):
        """Lo llaman Archivos y PachiCut."""
        rutas = [r for r in rutas if os.path.exists(r)]
        if not rutas:
            return
        if not puente.activo:
            settings.set("puente_activo", True)
            puente.enciende()
        if self.tel():
            self.manda(rutas)
        else:
            self.espera += rutas
            self.pinta()
            self.decir(f"Une tu teléfono y se {'mandará' if len(self.espera) == 1 else 'mandarán ' + str(len(self.espera)) + ' archivos'}")

    def manda(self, rutas):
        t = self.tel()
        if any(os.path.isdir(r) for r in rutas):
            self.decir("Comprimiendo la carpeta…")
        v = puente.conectado(t["id"])
        tarea(lambda: enviar(t["id"], rutas), lambda _: self.decir(f"En la lista de «{t['nombre']}»" + ("" if v else ": la verá al abrir Puente en el teléfono")), lambda e: falla(self, "No se pudo enviar", e), self)

    def elige(self):
        r = abrir_archivos(self, "Enviar al teléfono", settings.get("puente_de") or os.path.expanduser("~"), "Todos (*)")
        if r:
            settings.set("puente_de", os.path.dirname(r[0]))
            self.enviar(r)

    def texto(self, x):
        if x.strip():
            puente.manda(self.tel()["id"], "texto", texto=x.strip()[:200_000])
            self.decir("Texto enviado")

    def pega(self):
        m = QApplication.clipboard().mimeData()
        fs = [u.toLocalFile() for u in m.urls() if u.isLocalFile()]
        if fs:
            return self.enviar(fs)
        if m.hasImage():
            d = os.path.join(destino(), time.strftime("Imagen %Y-%m-%d %H.%M.%S.png"))
            QImage(QApplication.clipboard().image()).save(d)
            return self.enviar([d])
        if m.text().strip():
            return self.texto(m.text())
        self.decir("No hay nada copiado")

    def escribe(self):
        d = QDialog(self)
        d.setWindowTitle("Enviar texto")
        e = QPlainTextEdit()
        e.setPlaceholderText("Escribe o pega algo…")
        d.setLayout(V((e, 1), H(None, btn("Cancelar", None, d.reject), pri("Enviar", "sube", d.accept)), g=12, m=(16, 16, 16, 16)))
        d.resize(460, 280)
        if d.exec():
            self.texto(e.toPlainText())

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        fs = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if fs:
            self.enviar(fs)
        elif self.tel():
            self.texto(e.mimeData().text())

    # ---- recibido
    def copia(self, x):
        QApplication.clipboard().setText(x)
        self.decir("Copiado")

    def abre(self, x):
        if x["que"] == "texto":
            if re.fullmatch(r"https?://\S+", x["dato"]):
                return bus.abrir("navegador", "abrir_url", x["dato"])
            return self.copia(x["dato"])
        if not os.path.exists(x["dato"]):
            return self.decir("Ese archivo ya no está en su carpeta")
        if not archivos.abrir_con_pachi(x["dato"]):
            bus.abrir("archivos", "abrir_ruta", x["dato"])

    def m_rec(self, x):
        q = ("Quitar de la lista", "x", lambda: self._olvida(x))
        if x["que"] == "texto":
            ops = [("Copiar", "copiar", lambda: self.copia(x["dato"])), ("Abrir en el Editor", "editor", lambda: bus.abrir("editor", "abrir_texto", x["dato"])), ("Traducir", "traductor", lambda: bus.abrir("traductor", "traducir_texto", x["dato"]))]
        elif os.path.exists(x["dato"]):
            ops = [(a[0], a[1], lambda a=a: archivos.abrir_en(x["dato"], a)) for a in archivos.apps_para(x["dato"])] + [None, ("Mostrar en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", x["dato"]))]
        else:
            ops = []
        menu(self, *ops, *([None] if ops else []), q).exec(self.cursor().pos())

    def _olvida(self, x):
        puente.hist.remove(x)
        puente._guarda()
        self.pinta()

    def vacia(self):
        puente.hist.clear()
        puente._guarda()
        self.pinta()

    def carpeta(self):
        bus.abrir("archivos", "abrir_ruta", destino())

    def opciones(self):
        d = QDialog(self)
        d.setWindowTitle("Opciones del puente")
        c = dim(self._corto(destino()), wrap=True)

        def cambia():
            r = elegir_carpeta(d, "Carpeta para lo recibido", destino())
            if r:
                settings.set("puente_carpeta", r)
                c.setText(self._corto(r))
                self.pinta()
        a, _ = sw("Encenderlo al abrir PachiMicroOS", bool(settings.get("puente_siempre")), lambda v: settings.set("puente_siempre", v), "Para recibir sin abrir esta app.")
        b, _ = sw("Copiar el texto que llegue", settings.get("puente_copia") is not False, lambda v: settings.set("puente_copia", v), "Queda listo para pegar.")
        L = [a, b, H((V(lab("Carpeta de lo recibido", "b"), c, g=1), 1), btn("Cambiar…", "archivos", cambia)),
             dim("Con PachiMicroOS para Android, todo va cifrado entre el teléfono y esta computadora. Desde el navegador del teléfono va sin cifrar por tu wifi: úsalo solo en redes de confianza.", wrap=True)]
        if APK.exists():
            L.insert(3, H((V(lab("App para Android", "b"), dim("El código QR ya la ofrece. También puedes guardarla y pasarla tú."), g=1), 1), btn("Guardar APK…", "baja", self._apk)))
        d.setLayout(V(*L, H(None, pri("Listo", "ok", d.accept)), g=16, m=(20, 18, 20, 16)))
        d.setMinimumWidth(480)
        d.exec()

    def _apk(self):
        import shutil

        from core.ui import guardar_como
        r = guardar_como(self, "Guardar la app", os.path.join(os.path.expanduser("~"), "puente-pachi.apk"), "Android (*.apk)")
        if r:
            shutil.copyfile(APK, r)
            self.decir("Guardada en " + self._corto(r))
