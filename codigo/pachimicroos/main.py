#!/usr/bin/env python3
# PachiMicroOS - Suite de apps minimalistas y libres
# Copyright (C) 2024-2027 [Israel G. Bistrain]
#
# Este programa es software libre: puedes redistribuirlo y/o modificarlo
# bajo los términos de la Licencia Pública General GNU publicada por
# la Fundación para el Software Libre, ya sea la versión 3 de la licencia,
# o cualquier versión posterior.
#
# Este programa se distribuye con la esperanza de que sea útil,
# pero SIN NINGUNA GARANTÍA; ni siquiera la garantía implícita de
# COMERCIALIZACIÓN o ADECUACIÓN PARA UN PROPÓSITO PARTICULAR.
# Consulta la Licencia Pública General GNU para más detalles.
#
# Deberías haber recibido una copia de la Licencia Pública General GNU
# junto con este programa. Si no, consulta <https://www.gnu.org/licenses/>.

import importlib
import os
import sys
import time
import traceback
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=FutureWarning)
from core import grafica  # antes que Qt

SIN_GPU = grafica.prepara()
# WebEngine: evita problemas de GPU en máquinas virtuales y equipos viejos.
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu-compositing --ignore-gpu-blocklist --autoplay-policy=no-user-gesture-required")
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false;qt.webenginecontext*=false;js=false")

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QComboBox, QDialog, QGridLayout, QLabel, QMainWindow, QMenu, QMessageBox,
    QSpinBox, QSystemTrayIcon, QTabBar, QTabWidget, QWidget,
)

from core import bus, consumo, icons, notify, settings, system, theme, tiempo
from core.ascii_art import PACHI
from core.paths import APP_NAME, VERSION, data_dir, migrate_legacy_files, resource
from core.ui import (
    DIAS, MESES, Boton, Fila, H, Icono, Portada, Rejilla, Segmentos, V, btn, caja, card, cuando, dim, h2, ib,
    lab, portada, pri, repolish, scroll, sw, tarea, vaciar,
)

# ------------------------------------------------------------------ catálogo
CATEGORIAS = [
    ("prod", "Productividad y escritura"),
    ("audio", "Audio y música"),
    ("media", "Multimedia y lectura"),
    ("net", "Internet y comunicación"),
    ("jue", "Juegos"),
    ("sys", "Utilidades y sistema"),
]

# id, nombre, descripción, categoría, módulo, clase
APPS = [
    ("haiku", "Haiku Writer", "Poesía 5-7-5 con plantillas", "prod", "apps.haiku", "HaikuWriter"),
    ("editor", "Editor de texto", "Documentos ODT, PDF y TXT", "prod", "apps.editor", "HackerEditor"),
    ("codigo", "PachiCode", "Editor de código que completa", "prod", "apps.codigo", "PachiCode"),
    ("calendario", "Calendario", "Agenda con notas por fecha", "prod", "apps.calendario", "CalendarioWidget"),
    ("pomodoro", "Pomodoro", "Trabajo, descansos y rachas", "prod", "apps.pomodoro", "PomodoroTimer"),
    ("calculadora", "Calculadora", "Científica con historial", "prod", "apps.calculadora", "CalculadoraWidget"),
    ("ahora", "El Ahora", "Tu ciudad y el mundo, hoy", "prod", "apps.ahora", "ElAhora"),
    ("musica", "Música", "Tu biblioteca, con letras", "audio", "apps.music", "MusicPlayer"),
    ("grabadora", "Grabadora", "Notas de voz y archivo", "audio", "apps.grabadora", "Grabadora"),
    ("pachiband", "PachiBand", "Estudio con 38 instrumentos", "audio", "apps.pachiband", "PachiBand"),
    ("radio", "Radio", "Tus estaciones e historial", "audio", "apps.radio", "RadioWidget"),
    ("video", "Video", "Series, listas y subtítulos", "media", "apps.video", "VideoPlayer"),
    ("pachicut", "PachiCut", "Editor de video completo", "media", "apps.pachicut", "PachiCut"),
    ("lector", "Lector PDF/EPUB", "PDF y EPUB con notas", "media", "apps.reader", "DocumentReader"),
    ("paint", "Paint", "Dibujo con capas", "media", "apps.paint", "MiniPaint"),
    ("darkroom", "Darkroom", "Revelado RAW completo", "media", "apps.darkroom", "DarkroomWidget"),
    ("watermark", "Watermark", "Marca de agua en lote", "media", "apps.watermark", "WatermarkWidget"),
    ("navegador", "Navegador", "Privado, con bloqueo", "net", "apps.browser", "Browser"),
    ("mastodon", "Mastodon", "Tu rincón del Fediverso", "net", "apps.mastodon_client", "MastodonClient"),
    ("rss", "RSS", "Tus fuentes, sin ruido", "net", "apps.rss", "RSSWidget"),
    ("traductor", "Traductor", "En tu equipo, sin internet", "net", "apps.traductor", "Traductor"),
    ("clima", "Clima", "Aquí y ahora, animado", "net", "apps.clima", "ClimaWidget"),
    ("juegos", "Juegos", "NES, Nintendo 64 y ajedrez", "jue", "apps.juegos", "Juegos"),
    ("archivos", "Archivos", "Pestañas, cuadrícula y panel", "sys", "apps.filemanager", "FileManagerWidget"),
    ("contrasenas", "Contraseñas", "Bóveda cifrada y TOTP", "sys", "apps.password_manager", "PasswordManagerWidget"),
    ("terminal", "Terminal", "Tu shell real, en mosaico", "sys", "apps.terminal", "Terminal"),
    ("puente", "Puente", "Archivos y texto con tu teléfono", "sys", "apps.puente", "Puente"),
    ("co2", "Pachi CO2", "Tu huella digital, 2026", "sys", "apps.co2_calculator", "CO2CalculatorWidget"),
]
APP_BY_ID = {a[0]: a for a in APPS}
BLOG = "https://supersnufkin.github.io/"
LINKS = [("Mastodon", "https://mastodon.social/@supersnufkin"), ("Ko-fi", "https://ko-fi.com/supersnufkin"),
         ("Código", "https://git.disroot.org/supersnufkin"), ("GPL v3", "https://www.gnu.org/licenses/gpl-3.0.html")]


def obtener_hora_bistrain():
    """Horario Bistrain: el día se divide en horas de 50 minutos."""
    ahora = time.localtime()
    M = ahora.tm_hour * 60 + ahora.tm_min + ahora.tm_sec / 60.0
    B = M / 50.0
    b_hour = int(B)
    b_min_total = (B - b_hour) * 50
    b_min = int(b_min_total)
    b_sec = int(round((b_min_total - b_min) * 60))
    if b_sec == 60:
        b_sec = 0
        b_min += 1
    if b_min >= 50:
        b_min -= 50
        b_hour += 1
    return f"{b_hour:02}:{b_min:02}:{b_sec:02}"


class Arte(QLabel):
    """El retrato ASCII original."""

    def __init__(self):
        super().__init__("\n".join(PACHI.split("\n")[:-2]))
        self.setStyleSheet("QLabel { font-size: 5px; }")
        self._pintar()
        theme.manager.changed.connect(self._pintar)

    def _pintar(self, *_):
        self.setStyleSheet(f"QLabel {{ font-size: 5px; color: {theme.current()['ac']}; }}")


class Tile(Boton):
    def __init__(self, app_id, name, desc):
        super().__init__(kind="tile")
        self.setAccessibleName(name)
        self.setLayout(H(Icono(app_id, 22), (V(lab(name, "b"), dim(desc, corta=True), g=1), 1), g=12, m=(14, 9, 12, 9)))
        for w in self.findChildren(QLabel):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setProperty("icono", "false")

    def sizeHint(self):
        return QSize(190, max(54, self.layout().sizeHint().height()))

    minimumSizeHint = sizeHint


class Inicio(QWidget):
    def __init__(self, launcher):
        super().__init__()
        self.L = launcher
        # héroe
        self.fecha, self.bis = dim(), lab(role="alt")
        self.seguir = pri("Escribir un haikú", "haiku", self._seguir)
        hero = card(H(Arte(), (V(None, lab(f"PachiMicroOS {VERSION}", "ac", z=13, w=800), self.fecha, self.bis, 8,
                                 H(self.seguir, btn("Abrir la radio", "radio", lambda: bus.abrir("radio")), None),
                                 None, g=5), 1), g=28), m=(22, 16, 22, 16))
        izq = V(hero, g=12)
        for cid, cn in CATEGORIAS:
            r = Rejilla(210, 8, 3)
            ts = []
            for a in APPS:
                if a[3] == cid:
                    b = Tile(a[0], a[1], a[2])
                    b.clicked.connect(lambda _=False, i=a[0]: launcher.open_app(i))
                    ts.append(b)
            izq.addLayout(V(h2(cn), r, g=7))
            r.poner(ts)
        izq.addStretch()
        # lateral
        self.cl_ic, self.cl_t, self.cl_d, self.cl_c = Icono("clima", 34, "warm"), lab("–", z=18, w=800), lab("Consultando…", corta=True), dim(corta=True)
        clima = card(H(h2("Ahora en tu ciudad"), None, ib("mapa", "Cambiar de ciudad", lambda: bus.abrir("clima"), d=28, z=15)),
                     H(self.cl_ic, self.cl_t, (V(self.cl_d, self.cl_c, g=1), 1), g=12))
        self.so_p, self.so_t, self.so_a = Portada(0, lado=48), lab("Nada por ahora", "b", corta=True), dim("Elige una canción o una radio", corta=True)
        self.so_b = ib("musica", "Abrir Música", self._pausa, "pri")
        self.so_s = Segmentos(8)
        suena = card(h2("Sonando"), H(self.so_p, (V(None, self.so_t, self.so_a, None, g=1), 1), self.so_b, g=12), self.so_s, g=10)
        self.rec = V(g=0)
        rec = card(h2("Recientes"), self.rec, g=4)
        self.bl_t, self.bl_f = lab("El blog de Snufkin y Pachi", "b", wrap=True), dim("supersnufkin.github.io")
        g = QGridLayout()
        g.setSpacing(8)
        for i, (t, u) in enumerate(LINKS):
            g.addWidget(btn(t, None, lambda u=u: bus.abrir("navegador", "ir", u)), i // 2, i % 2)
        blog = card(h2("Snufkin Adventure Blog"), self.bl_t, self.bl_f,
                    pri("Leer el blog", "enlace", lambda: bus.abrir("navegador", "ir", self.bl_u)), g, g=9)
        self.bl_u = BLOG
        pie = dim("Israel G. Bistrain y Pachi · GNU GPLv3")
        pie.setAlignment(Qt.AlignCenter)
        self.lado = caja(V(clima, suena, rec, blog, pie, None, g=12))
        self.lado.setMinimumWidth(250)
        self.lado.setMaximumWidth(330)
        self.setLayout(V(scroll(H((izq, 3), (self.lado, 1), g=16, m=(20, 8, 20, 16)))))
        bus.bus.recientes.connect(self._recientes)
        bus.bus.sonando.connect(self._sonando)
        self._recientes()
        self._sonando()
        self.tick()
        QTimer.singleShot(300, self._red)

    def resizeEvent(self, e):
        self.lado.setVisible(self.width() > 940)

    def _recientes(self):
        vaciar(self.rec)
        rs = [r for r in bus.recientes() if r["app"] in APP_BY_ID]
        for n, r in enumerate(rs[:5]):
            f = Fila(Icono(r["app"], 16), (lab(r["nombre"], corta=True), 1), dim(cuando(r["t"])), linea=n < min(4, len(rs) - 1), m=(4, 7, 4, 7))
            f.setCursor(Qt.PointingHandCursor)
            f.clic.connect(lambda r=r: bus.abrir(r["app"], r["metodo"], *r["args"]))
            self.rec.addWidget(f)
        if not rs:
            self.rec.addWidget(dim("Aquí aparecerá lo último que abras.", wrap=True))
        self._ult = next((r for r in rs if r["app"] in ("editor", "haiku", "lector", "darkroom", "video")), None)
        if self._ult:
            n = self._ult["nombre"]
            self.seguir.setText(f"Seguir con «{n if len(n) < 26 else n[:24] + '…'}»")
            self.seguir.icono(self._ult["app"])

    def _seguir(self):
        r = self._ult
        bus.abrir(r["app"], r["metodo"], *r["args"]) if r else bus.abrir("haiku")

    def _sonando(self):
        a = bus.actual
        if a:
            self.so_t.setText(a["titulo"])
            self.so_a.setText(a["artista"])
            self.so_p.poner(a["titulo"], a.get("pixmap"))
        self.tick()

    def _pausa(self):
        if bus.actual:
            bus.actual["pausa"]()
            self.tick()
        else:
            bus.abrir("musica")

    def _red(self):
        def pon(d):
            c = d["current"]
            t, k = tiempo.WMO.get(c["weather_code"], ("", "nubes"))
            self.cl_ic.poner(tiempo.ICONO[k])
            self.cl_t.setText(f"{c['temperature_2m']:.0f}°")
            self.cl_d.setText(t)
        self.cl_c.setText(tiempo.ciudad()["nombre"])
        tarea(lambda: tiempo.clima(tiempo.ciudad()), pon, lambda e: self.cl_d.setText("Sin conexión"), self)

        def entrada():
            import re
            from bs4 import BeautifulSoup
            from core.ui import pedir
            for ruta in ("feed.xml", "rss.xml", "index.xml", "atom.xml"):
                try:
                    import feedparser
                    e = feedparser.parse(pedir(BLOG + ruta, timeout=8).content).entries[0]
                    f = time.strftime("%Y-%m-%d", e.get("published_parsed") or e.get("updated_parsed") or time.localtime())
                    return e.title, f, e.link
                except Exception:
                    continue
            from urllib.parse import urljoin
            s = BeautifulSoup(pedir(BLOG, timeout=8).text, "lxml")
            for a in s.select("article a[href], main a[href]"):
                t = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
                if len(t) > 18:
                    return t[:110], "", urljoin(BLOG, a["href"])

        def pon_blog(x):
            if x:
                self.bl_t.setText(x[0])
                self.bl_u = x[2]
                if x[1]:
                    a, m, d = x[1].split("-")
                    self.bl_f.setText(f"{int(d)} de {MESES[int(m) - 1]} de {a}")
        tarea(entrada, pon_blog, None, self)

    def tick(self):
        lt = time.localtime()
        self.fecha.setText(f"{DIAS[lt.tm_wday].capitalize()} {lt.tm_mday} de {MESES[lt.tm_mon - 1]} de {lt.tm_year}")
        self.bis.setText(f"Hora Bistrain  B {obtener_hora_bistrain()}")
        if bus.actual:
            try:
                ms, tot, toca = bus.actual["estado"]()
            except RuntimeError:  # la app que sonaba ya se cerró
                bus.actual = None
                return
            self.so_s.poner(ms / tot if tot else 0)
            self.so_b.icono("pausa" if toca else "play", "Pausar" if toca else "Reproducir")


# --------------------------------------------------------------- Ajustes
class SettingsDialog(QDialog):
    def __init__(self, launcher):
        super().__init__(launcher)
        self.setWindowTitle("Ajustes de PachiMicroOS")
        self.setMinimumWidth(460)
        self.theme = QComboBox()
        for k, v in theme.THEMES.items():
            self.theme.addItem(v["name"], k)
        self.theme.setCurrentIndex(theme.ORDER.index(theme.name()))
        self.theme.currentIndexChanged.connect(lambda _: launcher.set_theme(self.theme.currentData()))
        self.size = QSpinBox()
        self.size.setRange(10, 20)
        self.size.setValue(settings.get("font_size"))
        self.size.setSuffix(" px")
        self.size.valueChanged.connect(self._letra)
        self.lanz, self.z0 = launcher, settings.get("font_size")
        self.reab = btn("Reabrir para aplicarlo", "recargar", self._reabrir)
        self.reab.hide()
        r, _ = sw("Reabrir las pestañas al iniciar", settings.get("restore_tabs"), lambda x: settings.set("restore_tabs", x))
        n, _ = sw("Mostrar avisos del sistema", settings.get("notifications"), lambda x: settings.set("notifications", x))
        a, _ = sw("Usar la ciudad donde estoy", settings.get("city_auto"), lambda x: settings.set("city_auto", x),
                  "La calcula por tu conexión. Si lo apagas, se queda la ciudad que elijas en Clima.")
        self.setLayout(V(lab("Ajustes", "title"), H(lab("Tema"), None, self.theme), V(H((V(lab("Tamaño de la interfaz"), dim("13 es el normal"), g=2), 1), self.size), H(None, self.reab)), r, n, a,
                         dim(f"Tus datos están en {data_dir()}", wrap=True),
                         H(btn("Abrir esa carpeta", "archivos", self._carpeta), None, pri("Listo", "ok", self.accept)), g=16, m=(22, 20, 22, 20)))

    def _carpeta(self):
        self.accept()
        bus.abrir("archivos", "abrir_ruta", str(data_dir()))

    def _letra(self, v):
        settings.set("font_size", v)
        self.reab.setVisible(v != self.z0)

    def _reabrir(self):
        self.accept()
        if self.lanz.close():
            system.reabrir()
            QApplication.instance().quit()


class Muestra(QAbstractButton):
    """Botón redondo con los dos colores de un tema."""

    def __init__(self, clave, cb):
        super().__init__()
        self.k = clave
        self.setFixedSize(24, 24)
        self.setCursor(Qt.PointingHandCursor)
        n = f"Tema {theme.THEMES[clave]['name']}"
        self.setToolTip(n)
        self.setAccessibleName(n)
        self.clicked.connect(lambda: cb(clave))

    def paintEvent(self, e):
        v, t, p = theme.THEMES[self.k], theme.current(), QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sel = self.k == theme.name() or self.hasFocus()
        p.setPen(QPen(QColor(t["ac"] if sel else t["line"]), 2 if sel else 1))
        r = self.rect().adjusted(2, 2, -2, -2)
        p.setBrush(QColor(v["a"]))
        p.drawEllipse(r)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(v["b"]))
        p.drawChord(r.adjusted(2, 2, -2, -2), -135 * 16, 180 * 16)


class BarraPestanas(QTabBar):
    """Inicio siempre es la primera pestaña: ni se cierra ni se mueve."""

    def mousePressEvent(self, e):
        i = self.tabAt(e.position().toPoint())
        self.setMovable(i != 0)
        if e.button() == Qt.MiddleButton and i > 0:
            self.tabCloseRequested.emit(i)
            return
        super().mousePressEvent(e)


# --------------------------------------------------------------- Lanzador
class Launcher(QMainWindow):
    def __init__(self):
        super().__init__()
        bus.launcher = self
        self.setWindowTitle(f"{APP_NAME} {VERSION}")
        self.setWindowIcon(QIcon(str(resource("pachimicroos_icon.png"))))
        d = self.screen().availableSize()
        self.resize(min(1400, d.width() - 20), min(880, d.height() - 50))
        self.setMinimumSize(760, 520)
        self.nav_buttons, self.tab_ids = {}, {}
        self.tabs = QTabWidget()
        self.barra = BarraPestanas()
        self.tabs.setTabBar(self.barra)
        self.tabs.setTabsClosable(True)
        self.tabs.setDocumentMode(True)
        self.barra.setDrawBase(False)
        self.barra.setIconSize(QSize(16, 16))
        self.barra.setElideMode(Qt.ElideRight)
        self.barra.tabMoved.connect(self._moviendo)
        self.tabs.tabCloseRequested.connect(self.cerrar_pestania)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.setCornerWidget(caja(H(ib("mas", "Abrir otra app (Ctrl+T)", self.show_palette), ib("tel", "Puente con tu teléfono", lambda: self.open_app("puente")), g=2, m=(4, 5, 14, 0))))
        self.est, self.est_d = dim(corta=True), dim()
        pie = caja(H((self.est, 1), self.est_d, m=(18, 0, 18, 0)), "pan")
        pie.setFixedHeight(30)
        self.setCentralWidget(caja(H(self._lateral(), (V((self.tabs, 1), pie, g=0), 1), g=0), "bg"))
        for k, f in (("Ctrl+K", self.show_palette), ("Ctrl+,", self.show_settings), ("Ctrl+T", self.show_palette),
                     ("Ctrl+W", lambda: self.cerrar_pestania(self.tabs.currentIndex())),
                     ("Ctrl+Tab", lambda: self._girar(1)), ("Ctrl+Shift+Tab", lambda: self._girar(-1))):
            # las apps con pestañas propias (Navegador, Archivos, Terminal) se quedan con estos atajos
            QShortcut(QKeySequence(k), self, activated=lambda k=k, f=f: getattr(self.tabs.currentWidget(), "atajo", lambda _: False)(k) or f())
        self._setup_tray()
        if settings.get("puente_siempre"):
            QTimer.singleShot(1500, lambda: self.oye_puente().enciende())
        consumo.iniciar(self)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        theme.manager.changed.connect(self.refresh_icons)
        self.open_app("inicio")
        if settings.get("restore_tabs"):
            for i in settings.get("open_tabs") or []:
                if i in APP_BY_ID:
                    self.open_app(i, quiet=True)
        cur = settings.get("current_tab")
        self.open_app(cur if cur in self.tab_ids.values() else "inicio")
        self.refresh_icons()
        self.tick()
        if settings.get("city_auto"):
            tarea(tiempo.ubicar, self._ubicado, None, self)

    def _ubicado(self, c):
        if c and settings.get("city_auto") and c["nombre"] != settings.get("city_name"):
            tiempo.fijar(c, auto=True)
            for w, i in self.tab_ids.items():
                if i == "inicio":
                    w._red()

    # ---------------------------------------------------------- barra lateral
    def _lateral(self):
        logo = QLabel()
        logo.setPixmap(portada(34, pm=QPixmap(str(resource("pachimicroos_icon.png"))), radio=8))
        q = btn("Buscar en todo", "buscar", self.show_palette)
        q.setLayout(H(None, dim("Ctrl K"), m=(0, 0, 10, 0)))
        q.setStyleSheet("QPushButton { text-align: left; }")
        arr = V(H(logo, (V(lab("PachiMicroOS", z=2, w=800), dim(f"v{VERSION} · {len(APPS)} apps libres"), g=0), 1), g=10), 6, q, g=6, m=(12, 14, 12, 8))
        nav = V(self._nav("inicio", "Inicio"), g=0, m=(12, 0, 12, 8))
        for cid, cn in CATEGORIAS:
            e = lab(cn.upper(), "h2", z=-3)
            e.setContentsMargins(10, 9, 0, 3)
            nav.addWidget(e)
            for a in APPS:
                if a[3] == cid:
                    nav.addWidget(self._nav(a[0], a[1], a[2]))
        nav.addStretch()
        self.clock, self.clock_b = lab("00:00:00", z=7, w=800), lab("", "alt", w=700)
        self.muestras = [Muestra(k, self.set_theme) for k in theme.ORDER]
        aba = V(H(self.clock, None, self.clock_b), H(*self.muestras, None, g=3),
                H((btn("Ajustes", "ajustes", self.show_settings), 1), (btn("Acerca", "acerca", self.show_about), 1), g=6), g=9, m=(12, 8, 12, 14))
        self.nav_s = nav_s = scroll(nav)
        w = caja(V(arr, (nav_s, 1), aba, g=0), "pan")
        w.setFixedWidth(234)
        return w

    def _nav(self, i, t, tip=None):
        b = Boton(t, i, "nav", lambda: self.open_app(i), tip, 17)
        b.setProperty("active", "false")
        self.nav_buttons[i] = b
        return b

    # ----------------------------------------------------------- tema/iconos
    def refresh_icons(self, *_):
        t = theme.current()
        for i in range(self.tabs.count()):
            sel = i == self.tabs.currentIndex()
            self.tabs.setTabIcon(i, icons.icon(self.tab_ids.get(self.tabs.widget(i), "acerca"), t["ac"] if sel else t["dim"], 16))
        for m in self.muestras:
            m.update()

    def set_theme(self, key):
        theme.apply(key)
        settings.set("theme", key)

    def tick(self):
        self.clock.setText(time.strftime("%H:%M:%S"))
        self.clock_b.setText("B " + obtener_hora_bistrain()[:5])
        w = self.tabs.currentWidget()
        if isinstance(w, Inicio):
            w.tick()

    # -------------------------------------------------------------- pestañas
    def _girar(self, d):
        self.tabs.setCurrentIndex((self.tabs.currentIndex() + d) % max(1, self.tabs.count()))

    def _moviendo(self, a, b):
        if 0 in (a, b) and self.tab_ids.get(self.tabs.widget(0)) != "inicio":
            for i in range(self.tabs.count()):
                if self.tab_ids.get(self.tabs.widget(i)) == "inicio":
                    self.barra.moveTab(i, 0)
                    return

    def open_app(self, app_id, quiet=False):
        for w, i in self.tab_ids.items():
            if i == app_id:
                self.tabs.setCurrentWidget(w)
                return w
        name = "Inicio" if app_id == "inicio" else APP_BY_ID[app_id][1]
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if app_id == "inicio":
                widget = Inicio(self)
            else:
                widget = getattr(importlib.import_module(APP_BY_ID[app_id][4]), APP_BY_ID[app_id][5])()
        except Exception as e:
            traceback.print_exc()
            QApplication.restoreOverrideCursor()
            if not quiet:
                QMessageBox.warning(self, "No se pudo abrir", f"No se pudo abrir {name}:\n\n{type(e).__name__}: {e}")
            return None
        QApplication.restoreOverrideCursor()
        self.tab_ids[widget] = app_id
        for s, e in (("estado", self.est), ("estado_der", self.est_d)):
            if hasattr(widget, s):
                getattr(widget, s).connect(lambda t, w=widget, e=e: e.setText(t) if self.tabs.currentWidget() is w else None)
        idx = self.tabs.addTab(widget, name)
        self.tabs.setCurrentIndex(idx)
        if app_id == "inicio":
            for lado in (QTabBar.RightSide, QTabBar.LeftSide):
                self.barra.setTabButton(idx, lado, None)
            p = Icono("pin", 13, "warm")
            self.barra.setTabButton(idx, QTabBar.RightSide, p)
        return widget

    def cerrar_pestania(self, index):
        widget = self.tabs.widget(index)
        # close() dispara closeEvent: las apps detienen su audio/video ahí.
        if widget is None or self.tab_ids.get(widget) == "inicio" or not widget.close():
            return
        if bus.actual and bus.actual.get("app") == self.tab_ids.get(widget):
            bus.suena(None)
        self.tabs.removeTab(index)
        self.tab_ids.pop(widget, None)
        widget.deleteLater()

    def _on_tab_changed(self, index):
        w = self.tabs.widget(index)
        cur = self.tab_ids.get(w)
        for i, b in self.nav_buttons.items():
            a = "true" if i == cur else "false"
            if b.property("active") != a:
                b.setProperty("active", a)
                repolish(b)
                b._pintar_icono()
            if i == cur:
                QTimer.singleShot(0, lambda b=b: self.nav_s.ensureWidgetVisible(b, 0, 60))
        self.refresh_icons()
        self.est.setText(getattr(w, "_ult", "") or "Listo")
        self.est_d.setText(getattr(w, "_der", "") or f"PachiMicroOS {VERSION} · GNU GPLv3")

    # ------------------------------------------------------- diálogos varios
    def show_palette(self):
        from core.buscador import Buscador
        ac = [(f"Tema {v['name']}", "tema", lambda k=k: self.set_theme(k)) for k, v in theme.THEMES.items()]
        ac += [("Inicio", "inicio", lambda: self.open_app("inicio")), ("Ajustes", "ajustes", self.show_settings), ("Acerca de PachiMicroOS", "acerca", self.show_about)]
        d = Buscador(self, APPS, ac)
        g = self.geometry()
        d.move(g.center().x() - d.width() // 2, g.top() + 90)
        d.show()
        d.q.setFocus()

    def show_settings(self):
        SettingsDialog(self).exec()

    def show_about(self):
        m = QMessageBox(self)
        m.setWindowTitle("Acerca de PachiMicroOS")
        m.setIconPixmap(QIcon(str(resource("pachimicroos_icon.png"))).pixmap(72, 72))
        m.setTextFormat(Qt.RichText)
        m.setText(f"<h2>PachiMicroOS {VERSION}</h2><p>{len(APPS)} apps libres en una sola ventana.</p>"
                  "<p>Hecho por Israel G. Bistrain y Pachi. GNU GPLv3.</p>"
                  f"<p><a href='{BLOG}'>Snufkin Adventure Blog</a><br>"
                  "<a href='https://mastodon.social/@supersnufkin'>@supersnufkin@mastodon.social</a><br>"
                  "<a href='https://ko-fi.com/supersnufkin'>Invítame un café</a></p>"
                  "<p>Usa Qt, FFmpeg, MuPDF, LibRaw, Nestopia, mupen64plus, los modelos de Mozilla, Monaco, Jedi y muchas más. "
                  "Las licencias están en la carpeta <i>licencias</i>.</p>")
        m.setTextInteractionFlags(Qt.TextBrowserInteraction)
        m.exec()

    # ---- puente con el teléfono: avisa aunque su pestaña esté cerrada
    def oye_puente(self):
        from core.puente import puente
        if not getattr(self, "_puente", None):
            self._puente = puente
            puente.s.llego.connect(self._del_telefono, Qt.QueuedConnection)
        return puente

    def _del_telefono(self, que, dato):
        if que == "texto":
            copia = settings.get("puente_copia") is not False
            if copia:
                QApplication.clipboard().setText(dato)
            notify.notify("Texto del teléfono", ("Ya está copiado: " if copia else "") + dato[:120])
        else:
            notify.notify("Llegó un archivo del teléfono", os.path.basename(dato))

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(QIcon(str(resource("pachimicroos_icon.png"))), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu(self)
        for t, f in (("Mostrar PachiMicroOS", self.showNormal), ("Salir", self.close)):
            a = QAction(t, self)
            a.triggered.connect(f)
            menu.addAction(a)
        self.tray.setContextMenu(menu)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        notify.init(self.tray)

    def closeEvent(self, event):
        ids = [self.tab_ids.get(self.tabs.widget(i)) for i in range(self.tabs.count())]
        # La bóveda de contraseñas nunca se reabre sola.
        # En la autoprueba (_no_save) no se tocan los ajustes del usuario.
        if not getattr(self, "_no_save", False):
            settings.set("open_tabs", [i for i in ids if i and i != "contrasenas"])
            settings.set("current_tab", self.tab_ids.get(self.tabs.currentWidget(), "inicio"))
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            if w is not None and not w.close():
                event.ignore()
                return
        self.timer.stop()
        self.tray.hide()
        event.accept()


def main():
    system.use_bundled_libs()
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    # El tamaño elegido agranda toda la interfaz pareja, no solo las letras (13 = 100 %).
    z = settings.get("font_size") or 13
    if z != 13 and "QT_SCALE_FACTOR" not in os.environ:
        os.environ["QT_SCALE_FACTOR"] = f"{z / 13:.4f}"
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    QApplication.setApplicationName(APP_NAME)
    QApplication.setApplicationVersion(VERSION)
    QApplication.setDesktopFileName("pachimicroos")
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(resource("pachimicroos_icon.png"))))
    migrate_legacy_files()
    system.install()
    theme.load_fonts()
    theme.apply(settings.get("theme"))
    if "--autoprueba" in sys.argv:
        from core.selftest import SelfTest
        rest = sys.argv[sys.argv.index("--autoprueba") + 1:]
        only = rest[1].split(",") if len(rest) > 1 else None
        _test = SelfTest(app, Launcher, rest[0] if rest else None, only)  # noqa: F841
        sys.exit(app.exec())
    launcher = Launcher()
    launcher.show()
    for ruta in (a for a in sys.argv[1:] if os.path.exists(a)):
        bus.abrir("archivos", "abrir_ruta", os.path.abspath(ruta))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
