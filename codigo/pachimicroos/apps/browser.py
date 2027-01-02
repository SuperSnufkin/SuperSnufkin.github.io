"""Navegador: pestañas normales, verticales y privadas, escudo contra anuncios, lectura, notas por página y marcadores."""
import html
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import quote_plus

from PySide6.QtCore import QSize, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QCursor, QDesktopServices, QIcon, QKeySequence, QShortcut, QStandardItem, QStandardItemModel
from PySide6.QtWebEngineCore import (QWebEngineDownloadRequest, QWebEngineNewWindowRequest, QWebEnginePage, QWebEnginePermission, QWebEngineProfile, QWebEngineScript, QWebEngineSettings)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QCompleter, QFrame, QInputDialog, QLineEdit, QPlainTextEdit, QStackedWidget, QTabBar, QWidget

from core import articulo, bus, icons, theme
from core.buscador import plano
from core.escudo import Escudo, local, ocultar
from core.paths import data_dir, data_file
from core.ui import (Buscar, Fila, H, Icono, Pagina, V, abrir_archivos, bajo, btn, caja, confirma, cuando, dim, guardar_como, h2, ib, lab, menu, scroll, sw, tam, tarea, titulo, vaciar)

DATOS, VIEJO = data_file("navegador.json"), data_file("browser_favoritos.json")
BLOG = ("Mi blog", "https://supersnufkin.github.io/")
FAV = [BLOG, ("Mastodon", "https://joinmastodon.org/es"), ("Art-Games", "https://supersnufkin.github.io/art-games/"), ("Wikipedia", "https://es.wikipedia.org/"), ("Low-Tech Magazine", "https://solar.lowtechmagazine.com/es/")]
MOTORES = {"DuckDuckGo": "https://duckduckgo.com/?q={}", "Startpage": "https://www.startpage.com/sp/search?query={}", "Qwant": "https://www.qwant.com/?q={}", "Brave": "https://search.brave.com/search?q={}", "Wikipedia": "https://es.wikipedia.org/w/index.php?search={}", "Google": "https://www.google.com/search?q={}"}
ATAJOS = {"w": "Wikipedia", "g": "Google", "d": "DuckDuckGo", "s": "Startpage"}
P = QWebEnginePermission.PermissionType
PERMISOS = {P.MediaAudioCapture: "usar tu micrófono", P.MediaVideoCapture: "usar tu cámara", P.MediaAudioVideoCapture: "usar tu cámara y micrófono", P.DesktopVideoCapture: "ver tu pantalla", P.DesktopAudioVideoCapture: "ver y oír tu pantalla",
            P.Geolocation: "saber dónde estás", P.Notifications: "mandarte avisos", P.MouseLock: "tomar el ratón", P.ClipboardReadWrite: "leer lo que copiaste", P.LocalFontsAccess: "ver tus tipografías"}
ICONOS = {"supersnufkin.github.io": "casa", "joinmastodon.org": "mastodon", "es.wikipedia.org": "navegador"}


def a_url(t, motor="DuckDuckGo"):
    """Lo escrito en la barra: dirección si lo parece, búsqueda si no. «w pachi» busca en Wikipedia."""
    t = t.strip()
    if re.match(r"^(https?|file|view-source|about|data|blob|chrome):", t):
        return QUrl(t)
    if t.startswith("/") and os.path.exists(t):
        return QUrl.fromLocalFile(t)
    m = re.match(r"^(\w) (.+)", t)
    if m and m[1] in ATAJOS:
        return QUrl(MOTORES[ATAJOS[m[1]]].format(quote_plus(m[2])))
    if " " not in t and (re.match(r"^(localhost|\d+\.\d+\.\d+\.\d+|\[[\da-f:]+\])(:\d+)?(/|$)", t) or re.match(r"^[\w.-]+\.[a-zA-Zñ]{2,}(:\d+)?([/?#]|$)", t)):
        h = re.split(r"[:/?#]", t)[0]
        return QUrl(("http://" if local(h) else "https://") + t)
    return QUrl(MOTORES[motor].format(quote_plus(t)))


def corta(u):
    return re.sub(r"^https?://(www\.)?", "", u).rstrip("/")


class Pag(QWebEnginePage):
    def __init__(self, perfil, v):
        super().__init__(perfil, v)

    def javaScriptConsoleMessage(self, *a):
        pass


class Hoja(QWidget):
    """Una pestaña: la web y, encima, la vista de lectura."""

    def __init__(self, n, privada=False, url=""):
        super().__init__()
        self.n, self.priv, self.bloq, self.fija, self.pend = n, privada, {}, False, url
        self.tit, self.ic, self.aviso_ = "", QIcon(), None
        self.v, self.lec = QWebEngineView(self), None
        self.p = Pag(n.perfil(privada), self.v)
        self.v.setPage(self.p)
        self.v.setContextMenuPolicy(Qt.CustomContextMenu)
        self.v.customContextMenuRequested.connect(lambda q: n.contexto(self, q))
        self.pila = QStackedWidget()
        self.pila.addWidget(self.v)
        self.bar = V(g=0)
        self.setLayout(V(self.bar, (self.pila, 1), g=0))
        v, p = self.v, self.p
        p.setBackgroundColor(theme.color("bg"))
        v.titleChanged.connect(lambda t: n.cambia(self))
        v.iconChanged.connect(lambda i: n.cambia(self))
        v.urlChanged.connect(lambda u: n.cambia(self, True))
        v.loadStarted.connect(lambda: (self.bloq.clear(), self.avisa(None), n.carga(self, 1)))
        v.loadProgress.connect(lambda k: n.carga(self, k))
        v.loadFinished.connect(lambda ok: n.cargada(self, ok))
        p.linkHovered.connect(lambda u: n.decir(u or n.pie(self)))
        p.recentlyAudibleChanged.connect(lambda _: n.cambia(self))
        p.newWindowRequested.connect(lambda r: n.otra(r, self))
        p.fullScreenRequested.connect(lambda r: n.completa(r, self))
        p.permissionRequested.connect(self._permiso)
        p.certificateError.connect(self._cert)
        p.findTextFinished.connect(lambda r: n.hallado(r))
        p.windowCloseRequested.connect(lambda: n.cerrar(n.hojas.index(self)) if self in n.hojas else None)
        p.pdfPrintingFinished.connect(lambda r, ok: n.decir(f"Guardado en {r}" if ok else "No se pudo guardar el PDF"))
        p.renderProcessTerminated.connect(lambda e, c: self.avisa("La página se cerró por un error.", ("Recargar", v.reload)) if int(e.value) else None)

    def url(self):
        return self.pend or ("" if self.v.url().toString() in ("about:blank", "") else self.v.url().toString())

    def host(self):
        return QUrl(self.url()).host()

    def titulo(self):
        return self.v.title().replace("about:blank", "") or self.tit or corta(self.url()) or "Pestaña nueva"

    def despierta(self):
        """Carga lo pendiente: las pestañas restauradas esperan a que las mires."""
        if self.pend:
            u, self.pend = self.pend, ""
            self.v.load(QUrl(u))
        elif not self.url() and not self.v.title():
            self.inicio()

    def inicio(self):
        self.leer(None)
        self.v.setHtml(self.n.portada(self.priv), QUrl("about:blank"))

    def avisa(self, t, *ops):
        """Franja arriba de la página con una pregunta."""
        vaciar(self.bar)
        if t:
            f = caja(H(Icono("escudo", 16, "warm"), (lab(t, wrap=True), 1), *[btn(n, None, lambda f=f: (self.avisa(None), f()), "warm" if k == 0 else "sec") for k, (n, f) in enumerate(ops)], ib("x", "Cerrar", lambda: self.avisa(None), d=28), m=(14, 7, 10, 7)), "up")
            self.bar.addWidget(f)

    def _permiso(self, r):
        que = PERMISOS.get(r.permissionType())
        if not que:
            return r.deny()
        self.avisa(f"{r.origin().host()} quiere {que}.", ("Permitir", r.grant), ("No", r.deny))

    def _cert(self, e):
        if not e.isOverridable():
            return e.rejectCertificate()
        e.defer()
        self.avisa(f"El certificado de {e.url().host()} no es de fiar: {e.description()}. Alguien podría estar leyendo lo que mandas.", ("Volver", lambda: (e.rejectCertificate(), self.v.back())), ("Entrar de todos modos", e.acceptCertificate))

    def leer(self, h):
        if h is None:
            self.pila.setCurrentIndex(0)
            if self.lec:
                self.lec.setHtml("")
            return
        if not self.lec:
            self.lec = QWebEngineView(self)
            self.lec.setPage(Pag(self.n.perfil(self.priv), self.lec))
            self.lec.page().setBackgroundColor(theme.color("bg"))
            self.lec.urlChanged.connect(lambda u: (self.leer(None), self.v.load(u)) if u.scheme().startswith("http") and u != self.v.url() else None)
            self.pila.addWidget(self.lec)
        self.lec.setHtml(h, self.v.url())
        self.pila.setCurrentIndex(1)

    def leyendo(self):
        return self.pila.currentIndex() == 1


class Tiras(QTabBar):
    def __init__(self, n):
        super().__init__()
        self.n = n
        self.setExpanding(False)
        self.setMovable(True)
        self.setTabsClosable(True)
        self.setDrawBase(False)
        self.setElideMode(Qt.ElideRight)
        self.setUsesScrollButtons(True)
        self.setIconSize(QSize(16, 16))
        self.setAccessibleName("Pestañas web")

    def tabSizeHint(self, i):
        q = super().tabSizeHint(i)
        q.setWidth(44 if self.n.hojas[i].fija else max(96, min(210, (self.width() or 800) // max(1, self.count()) - 2)) if i < len(self.n.hojas) else 200)
        return q

    def mousePressEvent(self, e):
        i = self.tabAt(e.position().toPoint())
        if i >= 0 and e.button() == Qt.MiddleButton:
            return self.n.cerrar(i)
        if i >= 0 and e.button() == Qt.RightButton:
            return self.n.menu_pestana(i).exec(e.globalPosition().toPoint())
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if self.tabAt(e.position().toPoint()) < 0:
            self.n.nueva()


class Direccion(QLineEdit):
    def focusInEvent(self, e):
        super().focusInEvent(e)
        QTimer.singleShot(0, self.selectAll)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.clearFocus()
            return self.window().findChild(Browser).pinta_url(True)
        super().keyPressEvent(e)


class Browser(Pagina):
    cerrado = False

    def __init__(self):
        super().__init__()
        nuevo = "ses" not in bus.leer_json(DATOS, {})  # la primera vez, aunque el teléfono ya haya dejado favoritos
        self.d = {"fav": [], "hist": [], "baj": [], "notas": {}, "zoom": {}, "ses": [], "cur": 0, "motor": "DuckDuckGo", "anuncios": True, "rastreo": True, "https": True, "galletas": False, "sin": [], "vert": False, "panel": "", "oscuro": False, "total": 0, **bus.leer_json(DATOS, {})}
        if nuevo:
            v = bus.leer_json(VIEJO, {})
            ya = self.d["fav"]
            self.d["fav"] = [dict(n=n, u=u, c="") for n, u in (*FAV, *v.items()) if u not in [x for _, x in FAV] or (n, u) in FAV]
            self.d["fav"] += [f for f in ya if f["u"] not in {x["u"] for x in self.d["fav"]}]
        self.hojas, self.cur, self.cerradas, self._pf, self.ult, self.pc, self.vivas = [], None, [], {}, "", None, []
        self.escudo = Escudo(self.d, self)
        self.escudo.s.bloqueo.connect(self._bloqueo)
        self._arma()
        self.g = QTimer(self, singleShot=True, interval=1500)
        self.g.timeout.connect(self.guarda)
        ses = self.d["ses"]
        for s in ses:
            self.nueva(s["u"], ver=False, tit=s["t"]).fija = s.get("f", False)
        if not ses:
            self.nueva(ver=False)
        self.ver(min(self.d["cur"], len(self.hojas) - 1))
        self._favs()
        self.panel(self.d["panel"])
        for k, f in (("Ctrl+L", lambda: self.dir.setFocus()), ("F6", lambda: self.dir.setFocus()), ("Ctrl+R", self.recargar), ("F5", self.recargar), ("Ctrl+Shift+R", lambda: self.h.v.triggerPageAction(QWebEnginePage.ReloadAndBypassCache)), ("Ctrl+F", self.busca), ("Ctrl+D", self.marca),
                     ("Ctrl+H", lambda: self.panel("historial")), ("Ctrl+J", lambda: self.panel("descargas")), ("Ctrl+B", lambda: self.panel("marcadores")), ("Ctrl+P", self.pdf), ("Ctrl++", lambda: self.zoom(.1)), ("Ctrl+=", lambda: self.zoom(.1)), ("Ctrl+-", lambda: self.zoom(-.1)), ("Ctrl+0", lambda: self.zoom(0)),
                     ("Alt+Left", lambda: self.h.v.back()), ("Alt+Right", lambda: self.h.v.forward()), ("Ctrl+Shift+T", self.reabre), ("Ctrl+Shift+P", lambda: self.nueva(priv=True)), ("F9", self.lectura), ("F12", self.revisar), ("Ctrl+U", self.fuente)):
            QShortcut(QKeySequence(k), self, activated=f, context=Qt.WidgetWithChildrenShortcut)
        theme.manager.changed.connect(self._tema)

    # ------------------------------------------------------------ perfiles
    def perfil(self, priv=False):
        k = "priv" if priv else "normal"
        if k not in self._pf:
            p = QWebEngineProfile(self) if priv else QWebEngineProfile("navegador", self)
            if not priv:
                b = data_dir() / "web"
                p.setPersistentStoragePath(str(b / "navegador"))
                p.setCachePath(str(b / "cache"))
                p.setHttpCacheMaximumSize(250 << 20)
                p.setPersistentCookiesPolicy(QWebEngineProfile.ForcePersistentCookies)
            p.setHttpUserAgent(re.sub(r" ?QtWebEngine/\S+", "", p.httpUserAgent()))
            p.setHttpAcceptLanguage("es-MX,es;q=0.9,en;q=0.7")
            p.setUrlRequestInterceptor(self.escudo)
            p.downloadRequested.connect(self.bajar)
            s = p.settings()
            A = QWebEngineSettings.WebAttribute
            for a, v in ((A.PluginsEnabled, True), (A.PdfViewerEnabled, True), (A.FullScreenSupportEnabled, True), (A.ScrollAnimatorEnabled, True), (A.ScreenCaptureEnabled, True), (A.JavascriptCanOpenWindows, False), (A.DnsPrefetchEnabled, False),
                         (A.WebRTCPublicInterfacesOnly, True), (A.PlaybackRequiresUserGesture, True), (A.ForceDarkMode, self.d["oscuro"]), (A.FocusOnNavigationEnabled, False)):
                s.setAttribute(a, v)
            self._pf[k] = p
            self._guion(p)
        return self._pf[k]

    def _guion(self, p):
        p.scripts().clear()
        if self.d["anuncios"]:
            g = QWebEngineScript()
            g.setName("ocultar")
            g.setSourceCode(ocultar(self.d["sin"]))
            g.setInjectionPoint(QWebEngineScript.DocumentCreation)
            g.setWorldId(QWebEngineScript.ApplicationWorld)
            g.setRunsOnSubFrames(True)
            p.scripts().insert(g)

    def _bloqueo(self, sitio, que):
        self.d["total"] += 1
        for h in self.hojas:
            if h.host() == sitio:
                h.bloq[que] = h.bloq.get(que, 0) + 1
                if h is self.h:
                    self._cuenta()
                return

    # ------------------------------------------------------------ interfaz
    def _arma(self):
        self.tb = Tiras(self)
        self.tb.currentChanged.connect(lambda i: self.ver(i) if 0 <= i < len(self.hojas) else None)
        self.tb.tabCloseRequested.connect(self.cerrar)
        self.tb.tabMoved.connect(self._movida)
        self.b_priv = btn("Privada", "escudo", lambda: self.nueva(priv=True), "ghost", "Pestaña que no deja rastro (Ctrl+Mayús+P)")
        arriba = H(titulo("navegador"), (self.tb, 1), ib("mas", "Pestaña nueva (Ctrl+T)", lambda: self.nueva(), d=32), self.b_priv, g=6, m=(0, 0, 0, 2))
        self.b_a, self.b_s = ib("izq", "Atrás (Alt + ←)", lambda: self.h.v.back()), ib("der", "Adelante (Alt + →)", lambda: self.h.v.forward())
        self.b_r = ib("recargar", "Recargar (Ctrl+R)", self.recargar)
        for b, k in ((self.b_a, -1), (self.b_s, 1)):
            b.setContextMenuPolicy(Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda _, b=b, k=k: self._saltos(b, k))
        self.b_e = ib("escudo", "Protección", lambda: self.panel("proteccion"), d=30, z=16, color="ac")
        self.ic_c = Icono("contrasenas", 14, "dim")
        self.dir = Direccion()
        self.dir.setPlaceholderText("Busca o escribe una dirección")
        self.dir.setAccessibleName("Dirección")
        self.dir.setProperty("plano", True)
        self.dir.setStyleSheet("QLineEdit { background: transparent; border: 0; padding: 0; }")
        self.dir.returnPressed.connect(lambda: self.ir(self.dir.text()))
        self.dir.textEdited.connect(self._sugiere)
        self.mod = QStandardItemModel(self)
        c = QCompleter(self.mod, self)
        c.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        c.setCompletionRole(Qt.UserRole)
        c.setMaxVisibleItems(9)
        c.activated["QModelIndex"].connect(lambda i: self.ir(i.data(Qt.UserRole)))
        self.dir.setCompleter(c)
        self.b_z = btn("100 %", None, lambda: self.zoom(0), "ghost", "Tamaño de la página. Clic: 100 % (Ctrl + y Ctrl −)")
        self.b_l = ib("lector", "Vista de lectura (F9)", self.lectura, d=30, z=16)
        self.b_f = ib("estrella", "Guardar en marcadores (Ctrl+D)", self.marca, d=30, z=16)
        self.b_k = ib("contrasenas", "Usar una contraseña guardada", self.clave, d=30, z=16)
        urlb = caja(H(self.b_e, self.ic_c, (self.dir, 1), self.b_z, self.b_k, self.b_l, self.b_f, g=4, m=(6, 3, 8, 3)), "up")
        urlb.setObjectName("urlb")
        urlb.setStyleSheet("#urlb { border-radius: 19px; }")
        self.b_d = ib("baja", "Descargas (Ctrl+J)", lambda: self.panel("descargas"))
        self.nav = H(self.b_a, self.b_s, self.b_r, (urlb, 1), self.b_d, ib("carpeta" if False else "archivos", "Marcadores (Ctrl+B)", lambda: self.panel("marcadores")), ib("menu", "Menú", self._menu), g=4)
        self.prog = QFrame()
        self.prog.setFixedHeight(2)
        self.fb = H(g=2, m=(4, 0, 4, 2))
        self.w_fb = QWidget()
        self.w_fb.setLayout(self.fb)
        self.pila = QStackedWidget()
        self.q = Buscar("Buscar en la página", lambda t: self._halla(t), lambda t: self._halla(t))
        self.q.setMaximumWidth(300)
        self.t_h = dim("")
        self.w_q = caja(H(self.q, ib("arriba", "Anterior", lambda: self._halla(self.q.text(), True), d=30), ib("abajo", "Siguiente", lambda: self._halla(self.q.text()), d=30), self.t_h, None, ib("x", "Cerrar (Esc)", self.fin_busca, d=30), m=(8, 5, 8, 5)), "pan")
        self.w_q.hide()
        self.pan = V(g=0)
        self.w_pan = caja(self.pan, "pan", 272)
        cen = V(self.w_q, (self.pila, 1), g=0)
        cab = V(arriba, self.nav, self.w_fb, g=4, m=(20, 8, 14, 0))
        self.setLayout(V(cab, self.prog, (H((cen, 1), self.w_pan, g=0), 1), g=0))

    def _tema(self):
        for h in self.hojas:
            h.p.setBackgroundColor(theme.color("bg"))
            if not h.url():
                h.inicio()
        self._pestanas()
        self._favs()

    # ------------------------------------------------------------ pestañas
    @property
    def h(self):
        return self.cur

    def atajo(self, k):
        """Atajos que la ventana principal cede a la app."""
        if k == "Ctrl+T":
            self.nueva()
        elif k == "Ctrl+W":
            self.cerrar(self.hojas.index(self.h))
        elif k in ("Ctrl+Tab", "Ctrl+Shift+Tab"):
            self.ver((self.hojas.index(self.h) + (1 if k == "Ctrl+Tab" else -1)) % len(self.hojas))
        return True

    def nueva(self, url="", priv=False, ver=True, tit="", junto=False):
        url = a_url(url, self.d["motor"]).toString() if url else ""
        h = Hoja(self, priv, url)
        h.tit = tit
        i = self.hojas.index(self.h) + 1 if junto and self.h else len(self.hojas)
        self.hojas.insert(i, h)
        self.pila.addWidget(h)
        self.tb.blockSignals(True)
        self.tb.insertTab(i, "")
        self.tb.blockSignals(False)
        if ver:
            self.ver(i)
            if not url:
                QTimer.singleShot(50, self.dir.setFocus)
        else:
            self._pestanas()
        return h

    def ver(self, i):
        self.cur = h = self.hojas[i]
        self.tb.blockSignals(True)
        self.tb.setCurrentIndex(i)
        self.tb.blockSignals(False)
        self.pila.setCurrentWidget(h)
        h.despierta()
        self.fin_busca()
        self.cambia(h, True)
        self._pestanas()

    def cerrar(self, i):
        h = self.hojas[i]
        if h.url() and not h.priv:
            self.cerradas.append((h.url(), h.titulo()))
        if len(self.hojas) == 1:
            self.nueva(ver=False)
        self.hojas.pop(i)
        self.tb.blockSignals(True)
        self.tb.removeTab(i)
        self.tb.blockSignals(False)
        self.pila.removeWidget(h)
        h.v.stop()
        h.hide()
        h.deleteLater()
        if h is self.cur:
            self.cur = None
            self.ver(min(i, len(self.hojas) - 1))
        if h.priv and not any(x.priv for x in self.hojas) and "priv" in self._pf:
            p = self._pf.pop("priv")  # al cerrar la última privada se va todo su rastro
            QTimer.singleShot(1500, p.deleteLater)
        self._pestanas()
        self.g.start()

    def reabre(self):
        if self.cerradas:
            u, t = self.cerradas.pop()
            self.nueva(u, tit=t)

    def _movida(self, a, b):
        self.hojas.insert(b, self.hojas.pop(a))
        self._pestanas()
        self.g.start()

    def _pestanas(self):
        if self.cerrado:
            return
        t = theme.current()
        for i, h in enumerate(self.hojas):
            if i >= self.tb.count():
                break
            self.tb.setTabText(i, "" if h.fija else h.titulo())
            self.tb.setTabToolTip(i, h.titulo())
            ic = h.v.icon()
            mudo = h.p.isAudioMuted()
            self.tb.setTabIcon(i, icons.icon("vol", t["dim" if mudo else "warm"], 16) if h.p.recentlyAudible() or mudo else ic if not ic.isNull() and h.url() else icons.icon("escudo" if h.priv else "navegador", t["alt" if h.priv else "ac"], 16))
            b = self.tb.tabButton(i, QTabBar.RightSide)
            if b:
                b.setVisible(not h.fija)
        self.tb.setVisible(not self.d["vert"])
        if self.d["panel"] in ("proteccion", "pestanas"):
            self._lista_p()

    def menu_pestana(self, i):
        h = self.hojas[i]

        def otras():
            for x in [x for x in self.hojas if x is not h and not x.fija]:
                self.cerrar(self.hojas.index(x))

        def fija():
            h.fija = not h.fija
            self.tb.moveTab(i, sum(x.fija for x in self.hojas) - 1 if h.fija else sum(x.fija for x in self.hojas))
            self._pestanas()
        return menu(self, ("Pestaña nueva", "mas", lambda: self.nueva()), ("Duplicar", "copiar", lambda: self.nueva(h.url(), h.priv, junto=True)), ("Soltar" if h.fija else "Fijar", "pin", fija), ("Con sonido" if h.p.isAudioMuted() else "Silenciar", "vol", lambda: (h.p.setAudioMuted(not h.p.isAudioMuted()), self._pestanas())),
                    ("Pestañas verticales", "lista", self._vertical, self.d["vert"]), None, ("Cerrar las demás", "x", otras), ("Cerrar", "x", lambda: self.cerrar(i)), ("Reabrir la última", "deshacer", self.reabre if self.cerradas else None))

    def _vertical(self):
        self.d["vert"] = not self.d["vert"]
        self._pestanas()
        if self.d["vert"]:
            self.panel("pestanas", True)
        self.g.start()

    # ------------------------------------------------------------ navegación
    def ir(self, t):
        """Abre una dirección o busca; lo usan también las otras apps."""
        if not str(t).strip():
            return
        u = a_url(str(t), self.d["motor"])
        h = self.h
        h.leer(None)
        h.pend = ""
        h.v.load(u)
        self.dir.setText(u.toString())
        h.v.setFocus()

    def abrir_url(self, t):
        """Abre en pestaña nueva, salvo que la actual esté vacía."""
        u = a_url(str(t), self.d["motor"]).toString()
        for i, h in enumerate(self.hojas):
            if h.url().rstrip("/") == u.rstrip("/"):
                return self.ver(i)
        if self.h.url():
            self.nueva(u)
        else:
            self.ir(u)

    def recargar(self):
        h = self.h
        if self.prog.property("on"):
            return h.v.stop()
        h.leer(None)
        h.v.reload() if h.url() else h.inicio()

    def _saltos(self, b, k):
        y = self.h.v.history()
        l = y.backItems(12)[::-1] if k < 0 else y.forwardItems(12)
        if l:
            bajo(b, menu(self, *[(x.title() or corta(x.url().toString()) or "Inicio", None, lambda x=x: y.goToItem(x)) for x in l]))

    def otra(self, r, h):
        D = QWebEngineNewWindowRequest.DestinationType
        n = self.nueva(priv=h.priv, ver=False, junto=True)
        n.tit = corta(r.requestedUrl().toString())
        r.openIn(n.p)
        if r.destination() != D.InNewBackgroundTab:
            self.ver(self.hojas.index(n))

    def completa(self, r, h):
        """Video a pantalla completa de verdad: la página sale de la ventana y vuelve."""
        r.accept()
        if r.toggleOn() and not self.pc:
            self.pc = QWidget()
            self.pc.setLayout(V((h.v, 1)))
            self.pc.setWindowTitle(h.titulo())
            e = QShortcut(QKeySequence("Esc"), self.pc)
            e.activated.connect(lambda: h.p.triggerAction(QWebEnginePage.ExitFullScreen))
            self.pc.showFullScreen()
        elif not r.toggleOn() and self.pc:
            h.pila.insertWidget(0, h.v)
            h.pila.setCurrentIndex(0)
            self.pc.close()
            self.pc.deleteLater()
            self.pc = None

    # ------------------------------------------------------------ lo que cuenta la página
    def pie(self, h):
        u = QUrl(h.url())
        if not h.url():
            return "Pestaña privada · no guarda historial ni cookies" if h.priv else "Navegador · pestaña nueva"
        return f"{u.host() or corta(h.url())} · " + {"https": "conexión segura", "http": "conexión sin cifrar", "file": "archivo de tu equipo"}.get(u.scheme(), u.scheme()) + (" · privada" if h.priv else "")

    def pinta_url(self, ya=False):
        u = self.h.url()
        if ya or not self.dir.hasFocus():
            self.dir.setText("" if u.startswith("data:") else u if "view-source" in u else corta(u) if u.startswith("https") else u)
            self.dir.setCursorPosition(0)

    def cambia(self, h, url=False):
        if self.cerrado:
            return
        if h not in self.hojas:
            return
        if url and h is self.h:
            u = h.url()
            self.pinta_url()
            s = QUrl(u).scheme()
            self.ic_c.setVisible(bool(u))
            self.ic_c.poner("contrasenas" if s == "https" else "acerca", "dim" if s != "http" else "warm")
            self.ic_c.setToolTip(self.pie(h))
            self.b_a.setEnabled(h.v.history().canGoBack())
            self.b_s.setEnabled(h.v.history().canGoForward())
            m = any(f["u"].rstrip("/") == u.rstrip("/") for f in self.d["fav"]) and bool(u)
            self.b_f.tono("ghost")
            self.b_f._col = "warm" if m else None
            self.b_f._pintar_icono()
            z = self.d["zoom"].get(h.host(), 1)
            if abs(h.v.zoomFactor() - z) > .01:
                h.v.setZoomFactor(z)
            self._z()
            self._lec_b()
            self._cuenta()
            if self.d["panel"] == "proteccion":
                self._nota()
            self.decir(self.pie(h), f"{self.d['total']:,} bloqueos en total".replace(",", " "))
        if url and h.leyendo() and h.lec.url().toString() not in ("", h.url(), "about:blank"):
            h.leer(None)
        self._pestanas()

    def carga(self, h, k):
        if h is not self.h:
            return
        on = k < 100
        self.prog.setProperty("on", on)
        self.b_r.icono("x" if on else "recargar", "Parar" if on else "Recargar (Ctrl+R)")
        a = theme.current()["ac"]
        f = max(.001, min(.999, k / 100))
        self.prog.setStyleSheet(f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {a},stop:{f} {a},stop:{f + .0005} transparent,stop:1 transparent);" if on else "background: transparent;")

    def cargada(self, h, ok):
        self.carga(h, 100)
        u = h.url()
        if h not in self.hojas or not u:
            return
        if not ok and h.v.url().scheme() == "https" and self.d["https"]:
            s = h.host()

            def sin():
                self.escudo.sin_cifrar.add(s)
                h.v.load(QUrl(re.sub("^https", "http", u)))
            h.avisa(f"No se pudo abrir {s}. Si el sitio es viejo quizá no tiene conexión cifrada.", ("Reintentar", h.v.reload), ("Probar sin cifrar", sin))
        if ok and not h.priv and u.startswith("http"):
            self.d["hist"] = [x for x in self.d["hist"] if x[1] != u or time.time() - x[0] > 86400][-6000:] + [[int(time.time()), u, h.titulo()]]
            self.g.start()
            if self.d["panel"] == "historial":
                self._hist()
        if ok and h is self.h:
            h.p.runJavaScript("(document.querySelector('link[type*=\"rss\"],link[type*=\"atom\"]')||{}).href||''", 1, lambda r, h=h: setattr(h, "rss", r))

    # ------------------------------------------------------------ barra de dirección
    def _sugiere(self, t):
        q = plano(t).split()
        self.mod.clear()
        if not q:
            return
        v, o = set(), []
        for n, u, k in [(f["n"], f["u"], 0) for f in self.d["fav"]] + [(h.titulo(), h.url(), 1) for h in self.hojas if h.url() and h is not self.h] + [(x[2], x[1], 2) for x in reversed(self.d["hist"])]:
            p = plano(f"{n} {u}")
            c = corta(u)
            if c not in v and all(w in p for w in q):
                v.add(c)
                o.append((not plano(c).startswith(q[0]), k, n, u))
                if len(o) > 60:
                    break
        c = theme.current()
        for _, k, n, u in sorted(o, key=lambda x: x[:2])[:7]:
            i = QStandardItem(icons.icon(("estrella", "navegador", "calendario")[k], c["warm" if k == 0 else "dim"], 16), f"{n[:60]}  ·  {corta(u)[:70]}")
            i.setData(u, Qt.UserRole)
            self.mod.appendRow(i)
        i = QStandardItem(icons.icon("buscar", c["ac"], 16), f"Buscar «{t}» en {self.d['motor']}")
        i.setData(MOTORES[self.d["motor"]].format(quote_plus(t)), Qt.UserRole)
        self.mod.appendRow(i)

    def zoom(self, d):
        h = self.h
        z = 1 if d == 0 else max(.3, min(4, round(h.v.zoomFactor() + d, 2)))
        (h.lec if h.leyendo() else h.v).setZoomFactor(z)
        if h.host() and not h.leyendo():
            self.d["zoom"].pop(h.host(), None) if z == 1 else self.d["zoom"].update({h.host(): z})
        self._z(z)
        self.g.start()

    def _z(self, z=None):
        z = z or self.h.v.zoomFactor()
        self.b_z.setText(f"{z * 100:.0f} %")
        self.b_z.setVisible(abs(z - 1) > .01)

    # ------------------------------------------------------------ buscar en la página
    def busca(self):
        self.w_q.show()
        self.q.setFocus()
        self.q.selectAll()
        if self.q.text():
            self._halla(self.q.text())

    def _halla(self, t, atras=False):
        v = self.h.lec if self.h.leyendo() else self.h.v
        v.page().findText(t, QWebEnginePage.FindBackward if atras else QWebEnginePage.FindFlag(0))
        if not t:
            self.t_h.setText("")

    def hallado(self, r):
        self.t_h.setText(f"{r.activeMatch()} de {r.numberOfMatches()}" if r.numberOfMatches() else "No aparece" if self.q.text() else "")

    def fin_busca(self):
        if self.w_q.isVisible():
            self.w_q.hide()
            self.h.v.page().findText("")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.w_q.isVisible():
            return self.fin_busca()
        super().keyPressEvent(e)

    # ------------------------------------------------------------ lectura, pdf, fuente
    def _lec_b(self):
        self.b_l._col = "ac" if self.h.leyendo() else None
        self.b_l._pintar_icono()

    def lectura(self):
        h = self.h
        if h.leyendo():
            h.leer(None)
            return self._lec_b()
        if not h.url().startswith(("http", "file")):
            return

        def arma(t):
            u = h.url()

            def ok(r):
                tit, sitio, autor, c = r
                if not c:
                    return self.decir("Esta página no tiene un artículo que se pueda limpiar")
                n = len(articulo.solo_texto(c).split())
                h.leer(articulo.pagina(tit, " · ".join(html.escape(x) for x in (sitio or QUrl(u).host(), autor, f"{max(1, round(n / 220))} min de lectura") if x), c))
                h.texto = f"{tit}. {articulo.solo_texto(c)}"
                self._lec_b()
                self.decir("Vista de lectura · F9 vuelve a la página")
            tarea(lambda: articulo.extraer(t, u), ok, lambda e: self.decir("No se pudo limpiar esta página"), self)
        h.p.toHtml(arma)

    def escuchar(self):
        from core.voz import Voz, idioma
        if getattr(self, "voz", None):
            self.voz.callar()
            self.voz = None
            return self.decir("Lectura en voz alta detenida")

        def di(t):
            t = (t or "").strip()
            if not t:
                return self.decir("No hay texto que leer")
            self.voz = Voz(self)
            self.voz.termino.connect(lambda: setattr(self, "voz", None))
            self.voz.decir(t[:60000], idioma(t))
            self.decir("Leyendo en voz alta · el menú la detiene")
        s = self.h.v.selectedText()
        if s:
            return di(s)
        self.h.p.toHtml(lambda t: tarea(lambda: articulo.extraer(t, self.h.url()), lambda r: di(articulo.solo_texto(r[3])), lambda e: di(""), self))

    def pdf(self):
        r = guardar_como(self, "Guardar página como PDF", Path.home() / (re.sub(r'[/\\:*?"<>|]', " ", self.h.titulo())[:80] + ".pdf"), "PDF (*.pdf)")
        if r:
            (self.h.lec if self.h.leyendo() else self.h.v).page().printToPdf(r)

    def fuente(self):
        if self.h.url().startswith("http"):
            self.nueva("view-source:" + self.h.url(), self.h.priv)

    def revisar(self):
        w = QWebEngineView()
        w.setPage(Pag(self.perfil(self.h.priv), w))
        w.page().setInspectedPage(self.h.p)
        w.setWindowTitle("Inspeccionar · " + self.h.titulo())
        w.resize(1000, 620)
        w.setAttribute(Qt.WA_DeleteOnClose)
        self.vivas.append(w)
        w.destroyed.connect(lambda *_: self.vivas.clear())
        w.show()

    def captura(self):
        """Foto de la parte visible, o de la página completa."""
        h = self.h
        r = guardar_como(self, "Guardar captura", Path.home() / (re.sub(r'[/\\:*?"<>|]', " ", h.titulo())[:80] + ".png"), "PNG (*.png)")
        if r:
            h.v.grab().save(r)
            self.decir(f"Captura en {r}")

    # ------------------------------------------------------------ contraseñas
    def clave(self):
        from core import boveda
        b = boveda.B
        if not b.abierta:
            return bajo(self.b_k, menu(self, ("Abrir la bóveda de Contraseñas", "contrasenas", lambda: bus.abrir("contrasenas"))))
        l = b.del_sitio(self.h.host())
        if not l:
            return bajo(self.b_k, menu(self, (f"Nada guardado para {self.h.host() or 'esta página'}", None, None), ("Guardar una nueva", "mas", lambda: bus.abrir("contrasenas", "nueva_para", self.h.host()))))
        bajo(self.b_k, menu(self, *[(x.get("usuario") or x["sitio"], "contrasenas", lambda x=x: self._llena(x)) for x in l]))

    def _llena(self, x):
        from core import boveda
        js = """((u,c)=>{const v=e=>e&&e.offsetParent!==null&&!e.disabled,s=(e,x)=>{const d=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value');d.set.call(e,x);e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))};
const p=[...document.querySelectorAll('input[type=password]')].find(v),t=[...document.querySelectorAll('input[type=email],input[type=text],input[type=tel],input:not([type])')].filter(v);
let us=p?t.filter(e=>e.compareDocumentPosition(p)&4).pop():t.find(e=>/user|mail|login|usuario|correo/i.test(e.name+e.id+e.autocomplete));if(us&&u)s(us,u);if(p)s(p,c);return !!(p||us)})"""
        self.h.p.runJavaScript(f"{js}({json.dumps(x.get('usuario') or '')},{json.dumps(boveda.B.clave(x))})", 1, lambda ok: self.decir("Datos puestos en la página" if ok else "No encontré dónde escribir el usuario y la contraseña"))

    # ------------------------------------------------------------ marcadores
    def marca(self):
        h = self.h
        u = h.url()
        if not u:
            return
        f = next((f for f in self.d["fav"] if f["u"].rstrip("/") == u.rstrip("/")), None)
        if f:
            return self._edita(f, self.b_f)
        self.d["fav"].append(dict(n=h.titulo()[:80], u=u, c=""))
        self._favs()
        self.cambia(h, True)
        self.decir("En marcadores · otro clic en la estrella lo cambia")

    def _edita(self, f, donde):
        cs = sorted({x["c"] for x in self.d["fav"] if x["c"]})

        def nom():
            t, ok = QInputDialog.getText(self, "Marcador", "Nombre:", text=f["n"])
            if ok and t.strip():
                f["n"] = t.strip()
                self._favs()

        def dirr():
            t, ok = QInputDialog.getText(self, "Marcador", "Dirección:", text=f["u"])
            if ok and t.strip():
                f["u"] = a_url(t).toString()
                self._favs()

        def car(c=None):
            if c is None:
                c, ok = QInputDialog.getText(self, "Carpeta", "Nombre de la carpeta:")
                if not ok:
                    return
            f["c"] = c.strip()
            self._favs()

        def sube(k):
            i = self.d["fav"].index(f)
            self.d["fav"].insert(max(0, i + k), self.d["fav"].pop(i))
            self._favs()
        m = menu(self, ("Cambiar nombre", "lapiz", nom), ("Cambiar dirección", "enlace", dirr), None, *[(f"Mover a {c}", "archivos", lambda c=c: car(c)) for c in cs if c != f["c"]], ("Mover a carpeta nueva…", "mas", car), *([("Sacar de la carpeta", "arriba", lambda: car(""))] if f["c"] else []),
                 None, ("Antes", "izq", lambda: sube(-1)), ("Después", "der", lambda: sube(1)), None, ("Quitar", "basura", lambda: (self.d["fav"].remove(f), self._favs(), self.cambia(self.h, True))))
        bajo(donde, m) if isinstance(donde, QWidget) else m.exec(donde)

    def _ic(self, u):
        h = QUrl(u).host()
        x = next((w for w in self.hojas if w.host() == h and not w.v.icon().isNull()), None)
        r = os.path.join(str(data_dir()), "web", "iconos", h + ".png")
        if x and h and not x.priv:
            if not os.path.exists(r):
                os.makedirs(os.path.dirname(r), exist_ok=True)
                x.v.icon().pixmap(32, 32).save(r)
            return x.v.icon()
        return QIcon(r) if h and os.path.exists(r) else icons.icon(ICONOS.get(h, "navegador"), theme.current()["dim"], 15)

    def _favs(self):
        vaciar(self.fb)
        cs = []
        for f in self.d["fav"]:
            if f["c"]:
                if f["c"] in cs:
                    continue
                cs.append(f["c"])
                b = btn(f["c"], "archivos", None, "ghost")
                b.clicked.connect(lambda _=False, b=b, c=f["c"]: bajo(b, menu(self, *[(x["n"], None, lambda x=x: self.ir(x["u"])) for x in self.d["fav"] if x["c"] == c])))
            else:
                b = btn(f["n"][:24], None, lambda f=f: self.nueva(f["u"]) if QApplication.keyboardModifiers() & Qt.ControlModifier else self.ir(f["u"]), "ghost", f["n"] + "\n" + f["u"])
                b.setIcon(self._ic(f["u"]))
                b.setIconSize(QSize(15, 15))
                b.setText(" " + f["n"][:24])
                b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda q, b=b, f=f: self._edita(f, b.mapToGlobal(q)))
            b.setStyleSheet("QPushButton { padding: 3px 9px; min-height: 20px; }")
            self.fb.addWidget(b)
        self.fb.addStretch()
        self._cabe()
        self.g.start() if hasattr(self, "g") else None
        if self.d["panel"] == "marcadores":
            self.panel("marcadores", True)

    def _cabe(self):
        """Solo los marcadores que caben en la barra; el resto está en el panel."""
        w, x = self.width() - 50 - (272 if self.w_pan.isVisible() else 0) * 0, 0
        for i in range(self.fb.count()):
            b = self.fb.itemAt(i).widget()
            if b:
                x += b.sizeHint().width() + 2
                b.setVisible(x < w)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._cabe()
        self.b_priv.setText("" if self.width() < 820 else "Privada")
        self.w_pan.setVisible(bool(self.d["panel"]) and self.width() > 620)

    # ------------------------------------------------------------ panel derecho
    def panel(self, n, ya=False):
        n = n if ya or n != self.d["panel"] or not self.w_pan.isVisible() else ""
        self.d["panel"] = n
        vaciar(self.pan)
        self.w_pan.setVisible(bool(n) and self.width() > 620)
        if not n:
            return
        {"proteccion": self._p_prot, "marcadores": self._p_marc, "historial": self._p_hist, "descargas": self._p_baj, "pestanas": self._p_pest}[n]()
        if hasattr(self, "g"):
            self.g.start()

    def _monta(self, t, *cosas, der=()):
        self.pan.addWidget(caja(H(lab(t, "b", z=1), None, *der, ib("x", "Cerrar panel", lambda: self.panel(""), d=30), m=(16, 10, 8, 4)), "pan"))
        self.pan.addWidget(scroll(V(*cosas, None, g=10, m=(16, 2, 14, 16))), 1)

    def _p_pest(self):
        self.lp = V(g=2)
        self._monta("Pestañas", self.lp, der=(ib("mas", "Pestaña nueva", lambda: self.nueva(), d=30),))
        self._lista_p()

    def _p_prot(self):
        self.n_b, self.t_b = lab("0", "ac", z=22, w=800), dim("", wrap=True)
        self.l_b = V(g=2)

        def op(k):
            def f(v):
                self.d[k] = v
                if k == "anuncios":
                    for p in self._pf.values():
                        self._guion(p)
                self.g.start()
            return f
        self.w_s, self.s_s = sw("Escudo en este sitio", True, self._sitio)
        self.lp = V(g=2)
        self.nt = QPlainTextEdit()
        self.nt.setPlaceholderText("Lo que escribas aquí se queda ligado a esta página.")
        self.nt.setFixedHeight(92)
        self.nt.textChanged.connect(self._anota)
        self._monta("Protección", self.n_b, self.t_b, self.w_s, *[sw(t, self.d[k], op(k))[0] for t, k in (("Bloquear anuncios", "anuncios"), ("Bloquear rastreadores", "rastreo"), ("Solo HTTPS", "https"), ("Borrar cookies al salir", "galletas"))], btn("Ver lo bloqueado", "lista", self._detalle), 4,
                    H(h2("Pestañas"), None, ib("lista", "Dejarlas solo aquí", self._vertical, d=26, z=14)), self.lp, 4, h2("Notas de esta página"), self.nt, btn("Enviar al editor", "editor", self._al_editor))
        self._cuenta()
        self._nota()
        self._lista_p()

    def _cuenta(self):
        h = self.h
        self.b_e._col = "dim" if h.host() in self.d["sin"] else "ac"
        self.b_e._pintar_icono()
        n = sum(h.bloq.values())
        self.b_e.setToolTip(f"Protección · {n} bloqueos en esta página")
        if self.d["panel"] != "proteccion" or not hasattr(self, "n_b"):
            return
        self.n_b.setText(str(n))
        self.t_b.setText("rastreadores y anuncios bloqueados en esta página" if n != 1 else "rastreador o anuncio bloqueado en esta página")
        self.s_s.blockSignals(True)
        self.s_s.setChecked(h.host() not in self.d["sin"])
        self.s_s.setEnabled(bool(h.host()))
        self.s_s.blockSignals(False)

    def _sitio(self, on):
        s = self.h.host()
        if s:
            self.d["sin"] = [x for x in self.d["sin"] if x != s] + ([] if on else [s])
            for p in self._pf.values():
                self._guion(p)
            self.h.v.reload()
            self.g.start()

    def _detalle(self):
        l = sorted(self.h.bloq.items(), key=lambda x: -x[1])
        menu(self, *[(f"{h}   {n}", None, None) for h, n in l[:30]] or [("Nada bloqueado en esta página", None, None)]).exec(QCursor.pos())

    def _lista_p(self):
        if not hasattr(self, "lp"):
            return
        vaciar(self.lp)
        for i, h in enumerate(self.hojas):
            m = lab("")
            m.setPixmap(self.tb.tabIcon(i).pixmap(15, 15))
            m.setFixedWidth(18)
            f = Fila(m, (lab(h.titulo(), "ac" if h is self.h else None, corta=True), 1), ib("x", "Cerrar", lambda h=h: self.cerrar(self.hojas.index(h)), d=22, z=12), sel=True, m=(8, 5, 4, 5))
            f.marcar(h is self.h)
            f.setToolTip(h.titulo())
            f.clic.connect(lambda h=h: self.ver(self.hojas.index(h)))
            f.menu.connect(lambda q, h=h: self.menu_pestana(self.hojas.index(h)).exec(q))
            self.lp.addWidget(f)

    def _clave_nota(self):
        return self.h.url().split("#")[0]

    def _nota(self):
        t = self.d["notas"].get(self._clave_nota(), "")
        if hasattr(self, "nt") and t != self.nt.toPlainText():
            self.nt.blockSignals(True)
            self.nt.setPlainText(t)
            self.nt.blockSignals(False)

    def _anota(self):
        k, t = self._clave_nota(), self.nt.toPlainText()
        if k and not self.h.priv:
            self.d["notas"].pop(k, None) if not t.strip() else self.d["notas"].update({k: t})
            self.g.start()

    def _al_editor(self):
        h = self.h
        s = h.v.selectedText().strip()
        bus.abrir("editor", "abrir_texto", "\n\n".join(x for x in (f"# {h.titulo()}", h.url(), "> " + s.replace("\n", "\n> ") if s else "", self.nt.toPlainText().strip() if hasattr(self, "nt") else "") if x) + "\n")

    def _fila_u(self, n, u, sub, mas):
        m = lab("")
        m.setPixmap(self._ic(u).pixmap(16, 16))
        m.setFixedWidth(18)
        f = Fila(m, (V(lab(n or corta(u), corta=True), dim(sub, corta=True), g=0), 1), sel=True, m=(8, 5, 8, 5))
        f.setToolTip(f"{n}\n{u}")
        f.clic.connect(lambda: self.nueva(u) if QApplication.keyboardModifiers() & Qt.ControlModifier else self.ir(u))
        f.menu.connect(mas)
        return f

    def _p_marc(self):
        self.lm = V(g=1)
        q = Buscar("Buscar marcador", self._marcs)
        self._monta("Marcadores", q, self.lm, H((btn("Traer", "abajo", self.traer, tip="Importar marcadores de Firefox, Chrome… (HTML)"), 1), (btn("Llevar", "arriba", self.llevar, tip="Guardar tus marcadores en HTML"), 1)))
        self._marcs("")

    def _marcs(self, q):
        vaciar(self.lm)
        q = plano(q)
        for c in ["", *sorted({f["c"] for f in self.d["fav"] if f["c"]})]:
            l = [f for f in self.d["fav"] if f["c"] == c and q in plano(f["n"] + f["u"] + c)]
            if c and l:
                self.lm.addWidget(h2(c))
            for f in l:
                self.lm.addWidget(self._fila_u(f["n"], f["u"], corta(f["u"]), lambda p, f=f: self._edita(f, p)))

    def traer(self, r=None):
        r = r or abrir_archivos(self, "Importar marcadores", Path.home(), "Marcadores (*.html *.htm *.json)", False)
        if not r:
            return
        t, n, car, hay = open(r, encoding="utf-8", errors="replace").read(), 0, [], {f["u"] for f in self.d["fav"]}
        for m in re.finditer(r'<H3[^>]*>(.*?)</H3>|<A [^>]*HREF="([^"]+)"[^>]*>(.*?)</A>|</DL>', t, re.I | re.S):
            if m[1] is not None:
                car.append(html.unescape(m[1]))
            elif m[2]:
                u = html.unescape(m[2])
                if u.startswith("http") and u not in hay:
                    hay.add(u)
                    n += 1
                    self.d["fav"].append(dict(n=html.unescape(re.sub("<.*?>", "", m[3])).strip()[:120] or corta(u), u=u, c=car[-1] if len(car) else ""))
            elif car:
                car.pop()
        self._favs()
        self.decir(f"{n} marcadores nuevos")

    def llevar(self):
        r = guardar_como(self, "Guardar marcadores", Path.home() / "marcadores.html", "HTML (*.html)")
        if not r:
            return
        o = ["<!DOCTYPE NETSCAPE-Bookmark-file-1>", '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">', "<TITLE>Marcadores</TITLE><H1>Marcadores</H1>", "<DL><p>"]
        for c in ["", *sorted({f["c"] for f in self.d["fav"] if f["c"]})]:
            l = [f'<DT><A HREF="{html.escape(f["u"])}">{html.escape(f["n"])}</A>' for f in self.d["fav"] if f["c"] == c]
            o += l if not c else [f"<DT><H3>{html.escape(c)}</H3>", "<DL><p>", *l, "</DL><p>"]
        Path(r).write_text("\n".join(o + ["</DL><p>"]), encoding="utf-8")
        self.decir(f"Marcadores en {r}")

    def _p_hist(self):
        self.hq, self.lh = Buscar("Buscar en el historial", lambda _: self._hist()), V(g=1)
        self._monta("Historial", self.hq, self.lh, der=(ib("basura", "Borrar datos de navegación…", self.borrar, d=30),))
        self._hist()

    def _hist(self):
        vaciar(self.lh)
        q, dia, n = plano(self.hq.text()), "", 0
        for x in reversed(self.d["hist"]):
            if q and q not in plano(x[2] + x[1]):
                continue
            t = cuando(x[0]).split(",")[0] if time.time() - x[0] > 86400 else "Hoy" if time.localtime(x[0]).tm_yday == time.localtime().tm_yday else "Ayer"
            if t != dia:
                dia = t
                self.lh.addWidget(h2(t))
            self.lh.addWidget(self._fila_u(x[2], x[1], f"{time.strftime('%H:%M', time.localtime(x[0]))} · {corta(x[1])}", lambda p, x=x: menu(self, ("Abrir en pestaña nueva", "mas", lambda: self.nueva(x[1])), ("Olvidar esta página", "x", lambda: (self._olvida(lambda y: y[1] == x[1]))), ("Olvidar este sitio", "basura", lambda: self._olvida(lambda y: QUrl(y[1]).host() == QUrl(x[1]).host()))).exec(p)))
            n += 1
            if n >= 150:
                break
        if not n:
            self.lh.addWidget(dim("Nada por aquí." if q else "Las páginas que visites aparecen aquí. Las privadas no.", wrap=True))

    def _olvida(self, f):
        self.d["hist"] = [x for x in self.d["hist"] if not f(x)]
        self._hist()
        self.g.start()

    def borrar(self):
        def b(s):
            if not confirma(self, "Borrar datos", "Se borran el historial " + ("de la última hora" if s else "completo") + (", la caché y las cookies. Tendrás que volver a entrar en tus cuentas." if not s else "."), "Borrar"):
                return
            self.d["hist"] = [x for x in self.d["hist"] if s and x[0] < time.time() - s]
            if not s:
                p = self.perfil()
                p.clearHttpCache()
                p.cookieStore().deleteAllCookies()
                p.clearAllVisitedLinks()
                self.cerradas.clear()
            self.panel("historial", True)
            self.decir("Borrado")
        menu(self, ("Última hora del historial", "pomodoro", lambda: b(3600)), ("Todo: historial, cookies y caché", "basura", lambda: b(0))).exec(QCursor.pos())

    # ------------------------------------------------------------ descargas
    def bajar(self, r):
        c = self.d.get("carpeta") or QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or str(Path.home())
        n = re.sub(r'[/\\:*?"<>|]', "_", r.downloadFileName() or "descarga")
        b, e = os.path.splitext(n)
        k = 1
        while os.path.exists(os.path.join(c, n)):
            k += 1
            n = f"{b} ({k}){e}"
        os.makedirs(c, exist_ok=True)
        r.setDownloadDirectory(c)
        r.setDownloadFileName(n)
        x = dict(n=n, r=os.path.join(c, n), u=r.url().toString()[:500], t=int(time.time()), e="va", z=0)
        self.d["baj"].insert(0, x)
        self.d["baj"] = self.d["baj"][:200]
        r.receivedBytesChanged.connect(lambda: self._avanza(x, r))
        r.stateChanged.connect(lambda _: self._avanza(x, r, True))
        self.vivas.append((x, r))
        r.accept()
        self.panel("descargas", True)
        self.decir(f"Descargando {n}")

    def _avanza(self, x, r, fin=False):
        S = QWebEngineDownloadRequest.DownloadState
        x["z"], x["tot"] = r.receivedBytes(), r.totalBytes()
        if fin:
            x["e"] = {S.DownloadCompleted: "ok", S.DownloadCancelled: "no", S.DownloadInterrupted: "mal"}.get(r.state(), "va")
            if x["e"] == "ok":
                self.decir(f"{x['n']} se descargó")
            self.g.start()
        if self.d["panel"] == "descargas":
            l = getattr(self, "dl", {}).get(id(x))
            if l and not fin:
                l.setText(self._estado_b(x))
            else:
                self.panel("descargas", True)

    def _estado_b(self, x):
        if x["e"] == "va":
            return f"{tam(x['z'])} de {tam(x['tot'])} · {100 * x['z'] // x['tot']} %" if x.get("tot", 0) > 0 else tam(x["z"])
        return {"ok": f"{tam(x['z'])} · {cuando(x['t'])}", "no": "Cancelada", "mal": "Se cortó"}[x["e"]]

    def _p_baj(self):
        self.dl, l = {}, []
        for x in self.d["baj"][:80]:
            r = next((r for y, r in (v for v in self.vivas if isinstance(v, tuple)) if y is x), None)
            if x["e"] == "va" and not r:
                x["e"] = "mal"
            t = self.dl[id(x)] = dim(self._estado_b(x), corta=True)
            b = ib("x", "Cancelar", r.cancel, d=28) if x["e"] == "va" else ib("archivos", "Ver en Archivos", lambda x=x: bus.abrir("archivos", "abrir_ruta", x["r"]), d=28) if x["e"] == "ok" and os.path.exists(x["r"]) else ib("recargar", "Volver a bajar", lambda x=x: self.h.p.download(QUrl(x["u"])), d=28)
            f = Fila(Icono({"ok": "ok", "va": "baja"}.get(x["e"], "x"), 15, "ac" if x["e"] in ("ok", "va") else "warm"), (V(lab(x["n"], corta=True), t, g=0), 1), b, sel=True, m=(8, 5, 4, 5))
            f.setToolTip(x["r"])
            f.doble.connect(lambda x=x: self._abre_b(x))
            f.menu.connect(lambda p, x=x: menu(self, ("Abrir", "play", lambda: self._abre_b(x)), ("Ver en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", x["r"])), ("Copiar enlace", "copiar", lambda: QApplication.clipboard().setText(x["u"])), ("Quitar de la lista", "x", lambda: (self.d["baj"].remove(x), self.panel("descargas", True)))).exec(p))
            l.append(f)
        self._monta("Descargas", *(l or [dim("Lo que descargues aparece aquí.")]), der=(ib("basura", "Vaciar la lista (los archivos se quedan)", lambda: (self.d.update(baj=[x for x in self.d["baj"] if x["e"] == "va"]), self.panel("descargas", True)), d=30),))

    def _abre_b(self, x):
        from core.archivos import abrir_con_pachi
        if os.path.exists(x["r"]) and not abrir_con_pachi(x["r"]):
            QDesktopServices.openUrl(QUrl.fromLocalFile(x["r"]))

    # ------------------------------------------------------------ menús
    def traducir(self, t=None):
        bus.abrir("traductor", "traducir_texto", t or self.h.v.selectedText())

    def contexto(self, h, q):
        r = h.v.lastContextMenuRequest()
        A, o, p = QWebEnginePage, [], h.p
        cp = QApplication.clipboard().setText
        if not r:
            return
        l, s, mm = r.linkUrl().toString(), r.selectedText().strip(), r.mediaUrl()
        T = r.mediaType()
        if l:
            o += [("Abrir en pestaña nueva", "mas", lambda: self.nueva(l, h.priv, ver=False, tit=r.linkText(), junto=True).despierta()), ("Abrir en pestaña privada", "escudo", lambda: self.nueva(l, True)), ("Copiar enlace", "enlace", lambda: cp(l)), ("Descargar enlace", "baja", lambda: p.triggerAction(A.DownloadLinkToDisk)), None]
        if T == T.MediaTypeImage:
            o += [("Ver imagen", "foto" if False else "darkroom", lambda: self.nueva(mm.toString(), h.priv)), ("Guardar imagen", "guardar", lambda: p.triggerAction(A.DownloadImageToDisk)), ("Copiar imagen", "copiar", lambda: p.triggerAction(A.CopyImageToClipboard)), ("Copiar dirección de la imagen", "enlace", lambda: cp(mm.toString())), None]
        elif T in (T.MediaTypeVideo, T.MediaTypeAudio):
            o += [("Reproducir o pausar", "play", lambda: p.triggerAction(A.ToggleMediaPlayPause)), ("Repetir", "rep", lambda: p.triggerAction(A.ToggleMediaLoop)), ("Descargar", "baja", lambda: p.triggerAction(A.DownloadMediaToDisk)), None]
        if r.isContentEditable():
            o += [("Deshacer", "deshacer", lambda: p.triggerAction(A.Undo)), ("Cortar", "x", lambda: p.triggerAction(A.Cut)), ("Copiar", "copiar", lambda: p.triggerAction(A.Copy)), ("Pegar", "pegar", lambda: p.triggerAction(A.Paste)), ("Pegar sin formato", "texto", lambda: p.triggerAction(A.PasteAndMatchStyle)), ("Contraseña guardada", "contrasenas", self.clave), None]
        elif s:
            o += [("Copiar", "copiar", lambda: p.triggerAction(A.Copy))]
        if s:
            o += [(f"Buscar «{s[:24]}{'…' if len(s) > 24 else ''}»", "buscar", lambda: self.nueva(MOTORES[self.d["motor"]].format(quote_plus(s)), h.priv)), ("Traducir", "traductor", lambda: self.traducir(s)), ("Leer en voz alta", "vol", self.escuchar), ("Enviar al editor", "editor", self._al_editor), None]
        if not o:
            o = [("Atrás", "izq", h.v.back if h.v.history().canGoBack() else None), ("Adelante", "der", h.v.forward if h.v.history().canGoForward() else None), ("Recargar", "recargar", h.v.reload), None, ("Vista de lectura", "lector", self.lectura), ("Guardar como PDF…", "guardar", self.pdf), ("Ver código fuente", "terminal", self.fuente)]
        o += [("Inspeccionar", "ajustes", lambda: (self.revisar(), p.triggerAction(A.InspectElement)))]
        menu(self, *o).exec(h.v.mapToGlobal(q))

    def _menu(self):
        h = self.h

        def motor():
            menu(self, *[(m, None, lambda m=m: (self.d.update(motor=m), self.g.start()), m == self.d["motor"]) for m in MOTORES]).exec(QCursor.pos())

        def oscuro():
            self.d["oscuro"] = not self.d["oscuro"]
            for p in self._pf.values():
                p.settings().setAttribute(QWebEngineSettings.WebAttribute.ForceDarkMode, self.d["oscuro"])
            h.v.reload()
            self.g.start()

        def compartir():
            import segno
            import io
            b = io.BytesIO()
            segno.make(h.url(), error="m").save(b, kind="png", scale=6, border=3)
            from PySide6.QtGui import QPixmap
            from PySide6.QtWidgets import QDialog
            d, e, pm = QDialog(self), lab(""), QPixmap()
            pm.loadFromData(b.getvalue())
            e.setPixmap(pm)
            d.setWindowTitle("Abrir en el teléfono")
            d.setLayout(V(e, dim("Apunta la cámara del teléfono a este código.", wrap=True), g=10, m=(18, 18, 18, 18)))
            d.exec()
        rss = getattr(h, "rss", "")
        m = menu(self, ("Pestaña nueva", "mas", lambda: self.nueva(), None, "Ctrl+T"), ("Pestaña privada", "escudo", lambda: self.nueva(priv=True), None, "Ctrl+Shift+P"), None, ("Historial", "calendario", lambda: self.panel("historial", True), None, "Ctrl+H"), ("Marcadores", "estrella", lambda: self.panel("marcadores", True), None, "Ctrl+B"), ("Contraseñas", "contrasenas", lambda: bus.abrir("contrasenas")), None,
                 ("Buscar en la página", "buscar", self.busca, None, "Ctrl+F"), ("Vista de lectura", "lector", self.lectura, None, "F9"), ("Leer en voz alta", "vol", self.escuchar), ("Seguir este sitio en RSS", "rss", (lambda: bus.abrir("rss", "agregar_url", rss)) if rss else None), None,
                 ("Guardar como PDF…", "guardar", self.pdf, None, "Ctrl+P"), ("Guardar captura…", "darkroom", self.captura), ("Abrir en el teléfono (QR)", "tel", compartir if h.url() else None), ("Abrir en el navegador del sistema", "full", (lambda: QDesktopServices.openUrl(QUrl(h.url()))) if h.url() else None), None,
                 ("Páginas oscuras", "luna", oscuro, self.d["oscuro"]), ("Pestañas verticales", "lista", self._vertical, self.d["vert"]), (f"Buscador: {self.d['motor']}", "buscar", motor), ("Borrar datos de navegación…", "basura", self.borrar), ("Herramientas de desarrollo", "terminal", self.revisar, None, "F12"))
        bajo(self.nav.itemAt(self.nav.count() - 1).widget(), m)

    # ------------------------------------------------------------ portada
    def portada(self, priv):
        t = theme.current()
        fs = [f for f in self.d["fav"] if not f["c"]][:10]
        cs = "".join(f'<a href="{html.escape(f["u"])}"><b>{html.escape(f["n"][:1].upper())}</b><span>{html.escape(f["n"])}</span></a>' for f in fs)
        v, rec = set(), []
        for x in reversed(self.d["hist"]):
            s = QUrl(x[1]).host()
            if s not in v and x[1] not in [f["u"] for f in fs]:
                v.add(s)
                rec.append(x)
            if len(rec) == 6:
                break
        rs = "".join(f'<li><a href="{html.escape(x[1])}"><span>{html.escape(x[2][:70] or corta(x[1]))}</span><i>{html.escape(QUrl(x[1]).host())}</i></a>' for x in rec)
        b, _, k = MOTORES[self.d["motor"]].partition("?")
        k = k.split("=")[0]
        cuerpo = "<p class=n>Aquí no se guarda historial, ni cookies, ni búsquedas. Al cerrar la última pestaña privada todo desaparece. Tu proveedor de internet sí puede ver qué sitios visitas.</p>" if priv else f"<div class=f>{cs}</div>" + (f"<h2>Hace poco</h2><ul>{rs}</ul>" if rs else "")
        return f"""<!doctype html><html lang=es><meta charset=utf-8><title>{'Pestaña privada' if priv else 'Pestaña nueva'}</title><style>*{{box-sizing:border-box}}:root{{color-scheme:dark}}
body{{margin:0;background:{t['bg']};color:{t['ink']};font:15px/1.5 "{theme.family()}",monospace;min-height:100vh;display:grid;place-items:center;padding:40px 24px}}
main{{width:min(720px,100%)}} h1{{font-size:26px;margin:0 0 18px}} h1 i{{color:{t['alt' if priv else 'ac']};font-style:normal}} h2{{font-size:13px;color:{t['dim']};margin:30px 0 8px}}
input{{width:100%;background:{t['up']};border:1px solid {t['line']};border-radius:24px;color:inherit;font:inherit;padding:13px 22px;outline:0}} input:focus{{border-color:{t['ac']}}}
.f{{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px;margin-top:22px}} .f a{{display:grid;gap:9px;justify-items:center;padding:16px 8px;border-radius:12px;background:{t['pan']};color:inherit;text-decoration:none;text-align:center;font-size:13px}} .f a:hover,li a:hover{{background:{t['up']}}} a:focus-visible{{outline:2px solid {t['ac']}}}
.f b{{width:42px;height:42px;border-radius:11px;background:{t['up2']};color:{t['ac']};display:grid;place-items:center;font-size:19px}} .f span{{overflow:hidden;text-overflow:ellipsis;max-width:100%}}
ul{{list-style:none;margin:0;padding:0}} li a{{display:flex;gap:14px;justify-content:space-between;padding:8px 12px;border-radius:8px;color:inherit;text-decoration:none}} li span{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} li i{{font-style:normal;color:{t['dim']};font-size:13px;white-space:nowrap}} .n{{color:{t['dim']};max-width:60ch}}</style>
<main><h1><i>~/</i>{'privada' if priv else 'navegador'}</h1><form action="{html.escape(b)}"><input name="{k}" placeholder="Buscar en {self.d['motor']}" aria-label="Buscar" autocomplete=off></form>{cuerpo}</main></html>"""

    # ------------------------------------------------------------ guardar y salir
    def del_telefono(self, u, t):
        from core import sinc
        sinc._fav(self.d["fav"], u, None if t is None else json.loads(t))
        self._favs()

    def guarda(self):
        ab = [h for h in self.hojas if h.url() and not h.priv and not h.url().startswith("data:")]
        self.d["ses"] = [dict(u=h.url(), t=h.titulo(), f=h.fija) for h in ab]
        self.d["cur"] = ab.index(self.h) if self.h in ab else 0
        bus.guardar_json(DATOS, self.d)

    def closeEvent(self, e):
        n = sum(1 for v in self.vivas if isinstance(v, tuple) and v[0]["e"] == "va")
        if n and not confirma(self, "Hay descargas en curso", f"Si cierras se cortan {n} descargas.", "Cerrar"):
            return e.ignore()
        self.guarda()
        if getattr(self, "voz", None):
            self.voz.callar()
        if self.d["galletas"]:
            self.perfil().cookieStore().deleteAllCookies()
        # las páginas se van antes que su perfil, y ya sin avisar de cambios
        self.cerrado = True
        for h in self.hojas:
            for v in (h.v, h.lec):
                if v:
                    v.page().deleteLater()
        e.accept()
