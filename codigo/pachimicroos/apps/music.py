"""Música: biblioteca por carpetas, álbumes y artistas, letras de LRCLIB, listas y ecualizador."""
import hashlib
import os
import random
import re
import time
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QRect, QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPixmap, QPixmapCache
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import QAbstractItemView, QInputDialog, QLabel, QListView, QListWidget, QListWidgetItem, QStackedWidget, QStyle, QStyledItemDelegate

from core import bus, ecualizador, icons, settings, theme
from core.buscador import plano
from core.paths import data_dir, data_file
from core.ui import (Ajuste, Barra, Buscar, H, Pagina, Portada, Seg, Segmentos, V, abrir_archivos, bajo, btn, cabeza, caja, confirma, dim, elegir_carpeta,
                     guardar_como, ib, lab, menu, mmss, pedir, portada, pri, scroll, tarea, vaciar)

EXT = {".mp3", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac", ".wav", ".wma", ".aif", ".aiff", ".ape", ".wv", ".mka"}
BIB = data_file("musica_biblioteca.json")
VISTAS = ["Canciones", "Álbumes", "Artistas", "Carpetas", "Géneros", "Listas"]
CLAVE = {1: "al", 2: "ar", 3: "c", 4: "g"}
SIN = {"al": "Sin álbum", "ar": "Artista desconocido", "g": "Sin género"}
FAV, NUEVAS = "Me gusta", "Añadidas hace poco"


# ------------------------------------------------------------------ biblioteca
def carpeta_musica():
    for n in ("Música", "Music"):
        if (Path.home() / n).is_dir():
            return str(Path.home() / n)
    return str(Path.home())


def _caratula(f, ruta):
    """Devuelve los bytes de la portada: la incrustada o la imagen de la carpeta."""
    try:
        if getattr(f, "pictures", None):
            return f.pictures[0].data
        t = f.tags or {}
        for k in t.keys():
            if k.startswith("APIC"):
                return t[k].data
        if "covr" in t:
            return bytes(t["covr"][0])
        if "metadata_block_picture" in t:
            import base64

            from mutagen.flac import Picture
            return Picture(base64.b64decode(t["metadata_block_picture"][0])).data
    except Exception:
        pass
    d = Path(ruta).parent
    for n in ("cover", "folder", "front", "portada", "album"):
        for e in (".jpg", ".jpeg", ".png", ".webp"):
            for q in (d / (n + e), d / (n.capitalize() + e)):
                if q.exists():
                    return q.read_bytes()
    return None


def leer_cancion(r, st=None):
    import mutagen
    st = st or os.stat(r)
    p = Path(r)
    c = dict(r=r, t=p.stem, ar=SIN["ar"], al=SIN["al"], g=SIN["g"], n=0, d=0, p="", a="", m=st.st_mtime, c=str(p.parent))
    m = re.match(r"^(\d{1,3})[\s._-]+(.+)$", p.stem)
    if m:
        c["n"], c["t"] = int(m[1]), m[2]
    try:
        e, f = mutagen.File(r, easy=True), mutagen.File(r)
    except Exception:
        return c
    if f is None:
        return c
    c["d"] = int(getattr(f.info, "length", 0) * 1000)

    def g(k):
        try:
            v = (e.tags or {}).get(k)
            return str(v[0]).strip() if v else ""
        except Exception:
            return ""
    c["t"], c["ar"], c["al"], c["g"] = g("title") or c["t"], g("artist") or c["ar"], g("album") or c["al"], g("genre") or c["g"]
    c["aa"], c["a"] = g("albumartist"), g("date")[:4]
    n = re.match(r"\d+", g("tracknumber"))
    dn = re.match(r"\d+", g("discnumber"))
    c["n"] = int(n[0]) + (1000 * (int(dn[0]) - 1) if dn and int(dn[0]) > 1 else 0) if n else c["n"]
    b = _caratula(f, r)
    if b:
        h = data_dir() / "cache" / "portadas" / (hashlib.sha1(b).hexdigest() + ".jpg")
        if not h.exists():
            try:
                import io

                from PIL import Image
                h.parent.mkdir(parents=True, exist_ok=True)
                im = Image.open(io.BytesIO(b)).convert("RGB")
                im.thumbnail((640, 640))
                im.save(h, quality=88)
            except Exception:
                return c
        c["p"] = str(h)
    return c


def escanear(carpetas, viejas, aviso=None):
    """Recorre las carpetas. Solo lee etiquetas de archivos nuevos o cambiados."""
    antes, o, vistos = {c["r"]: c for c in viejas}, [], set()
    for raiz in carpetas:
        for d, subs, fs in os.walk(raiz, followlinks=True):
            real = os.path.realpath(d)
            if real in vistos:
                subs[:] = []
                continue
            vistos.add(real)
            subs[:] = [s for s in subs if not s.startswith(".")]
            for n in fs:
                if os.path.splitext(n)[1].lower() in EXT and not n.startswith("."):
                    r = os.path.join(d, n)
                    try:
                        st = os.stat(r)
                    except OSError:
                        continue
                    c = antes.get(r)
                    o.append(c if c and c["m"] == st.st_mtime else leer_cancion(r, st))
                    if aviso and len(o) % 50 == 0:
                        aviso(len(o))
    return o


# ------------------------------------------------------------------ letras
def _letra_archivo(h):
    return data_dir() / "letras" / (hashlib.sha1(h.encode()).hexdigest() + ".txt")


def leer_lrc(t):
    """[(ms o None, línea)]"""
    o = []
    for l in t.splitlines():
        ts = re.findall(r"\[(\d+):(\d+(?:[.:]\d+)?)\]", l)
        x = re.sub(r"\[[^\]]*\]", "", l).strip()
        for m, s in ts:
            o.append((int((int(m) * 60 + float(s.replace(":", "."))) * 1000), x))
    if o:
        return sorted(o)
    return [(None, l.strip()) for l in t.splitlines()]


def buscar_letra(c, enlinea=True):
    """(texto, origen): archivo .lrc junto a la canción, guardada, incrustada o LRCLIB."""
    q = Path(c["r"]).with_suffix(".lrc")
    if q.exists():
        return q.read_text("utf-8", "replace"), "archivo .lrc"
    f = _letra_archivo(c["r"])
    if f.exists():
        return f.read_text("utf-8"), "LRCLIB, guardada"
    try:
        import mutagen
        t = (mutagen.File(c["r"]) or {}).tags or {}
        for k in t.keys():
            if k.startswith("USLT") and str(t[k]).strip():
                return str(t[k]), "incrustada en el archivo"
        for k in ("lyrics", "unsyncedlyrics", "\xa9lyr"):
            if k in t and str(t[k][0]).strip():
                return str(t[k][0]), "incrustada en el archivo"
    except Exception:
        pass
    if not enlinea:
        return None, ""
    r = opciones_letra(f"{c['t']} {c['ar'] if c['ar'] != SIN['ar'] else ''}", c)
    if not r:
        return None, ""
    t = r[0].get("syncedLyrics") or r[0].get("plainLyrics") or ""
    guardar_letra(c, t)
    return t, "LRCLIB"


def opciones_letra(q, c):
    """Resultados de LRCLIB, primero los de duración parecida y con tiempos."""
    r = [x for x in pedir("https://lrclib.net/api/search", dict(q=q.strip())).json() if x.get("syncedLyrics") or x.get("plainLyrics")]
    d = c["d"] / 1000
    return sorted(r, key=lambda x: (min(abs((x.get("duration") or 0) - d), 30) if d else 0) - (4 if x.get("syncedLyrics") else 0))


def guardar_letra(c, t):
    f = _letra_archivo(c["r"])
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(t, "utf-8")


# ------------------------------------------------------------------ listas
def mini(c, lado):
    k = f"mus{c.get('p') or c['al']}{lado}"
    pm = QPixmapCache.find(k)
    if pm is None or pm.isNull():
        pm = portada(lado, c["al"] if c["al"] != SIN["al"] else c["r"], QPixmap(c["p"]) if c.get("p") else None, 5 if lado < 60 else 8)
        QPixmapCache.insert(k, pm)
    return pm


class Modelo(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.d = []

    def rowCount(self, _=None):
        return len(self.d)

    def data(self, i, rol=Qt.DisplayRole):
        if rol == Qt.DisplayRole:
            x = self.d[i.row()]
            return x.get("t", "")
        return None

    def poner(self, d):
        self.beginResetModel()
        self.d = d
        self.endResetModel()


class DibujaCancion(QStyledItemDelegate):
    def __init__(self, app):
        super().__init__(app)
        self.a = app

    def sizeHint(self, o, i):
        return QSize(200, max(46, theme.font_size() * 2 + 20))

    def paint(self, p, o, i):
        t, c, a = theme.current(), self.a.modelo.d[i.row()], self.a
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r, suena = o.rect.adjusted(0, 1, -4, -1), a.cur and a.cur["r"] == c["r"]
        en = bool(o.state & QStyle.State_MouseOver)
        if suena or o.state & QStyle.State_Selected or en:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["up" if suena or o.state & QStyle.State_Selected else "pan"]))
            p.drawRoundedRect(r, 8, 8)
        f = QFont(theme.family())
        f.setPixelSize(theme.font_size() - 1)
        p.setFont(f)
        n = QRect(r.x() + 4, r.y(), 34, r.height())
        if suena or en:
            p.drawPixmap(n.center().x() - 7, n.center().y() - 7, icons.pixmap("vol" if suena and a.toca() else "play", t["ac"], 15))
        else:
            p.setPen(QColor(t["dim"]))
            p.drawText(n, Qt.AlignCenter, str(c["n"] % 1000 or i.row() + 1) if a.por_disco else str(i.row() + 1))
        p.drawPixmap(r.x() + 46, r.center().y() - 15, mini(c, 32))
        x0, ancho = r.x() + 90, r.width() - 90 - 110
        al = ancho > 420
        w1 = int(ancho * .58) if al else ancho
        y = r.center().y()
        g = QFont(f)
        g.setPixelSize(theme.font_size())
        g.setBold(True)
        p.setFont(g)
        p.setPen(QColor(t["ac" if suena else "ink"]))
        p.drawText(QRect(x0, y - 19, w1 - 8, 20), Qt.AlignVCenter, QFontMetrics(g).elidedText(c["t"], Qt.ElideRight, w1 - 8))
        p.setFont(f)
        p.setPen(QColor(t["dim"]))
        m = QFontMetrics(f)
        p.drawText(QRect(x0, y, w1 - 8, 18), Qt.AlignVCenter, m.elidedText(c["ar"], Qt.ElideRight, w1 - 8))
        if al:
            p.drawText(QRect(x0 + w1, r.y(), ancho - w1 - 8, r.height()), Qt.AlignVCenter, m.elidedText(c["al"], Qt.ElideRight, ancho - w1 - 8))
        gusta = c["r"] in a.fav
        if gusta or en:
            p.drawPixmap(r.right() - 98, y - 7, icons.pixmap("cora", t["ac" if gusta else "dim"], 15))
        p.drawText(QRect(r.right() - 70, r.y(), 60, r.height()), Qt.AlignVCenter | Qt.AlignRight, mmss(c["d"]) if c["d"] else "")
        p.restore()


class DibujaGrupo(QStyledItemDelegate):
    def __init__(self, app):
        super().__init__(app)
        self.a = app

    def sizeHint(self, o, i):
        v = self.a.grupos_v
        ut = v.viewport().width() - 2
        n = max(2, ut // 166)
        an = ut // n
        return QSize(an, an - 12 + theme.font_size() * 2 + 22)

    def paint(self, p, o, i):
        t, x = theme.current(), self.a.grupos.d[i.row()]
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = o.rect
        lado = r.width() - 14
        q = QRectF(r.x() + 4, r.y() + 4, lado, lado)
        if x.get("icono"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["up"]))
            p.drawRoundedRect(q, 8, 8)
            p.drawPixmap(int(q.center().x()) - 22, int(q.center().y()) - 22, icons.pixmap(x["icono"], t["ac"], 44))
        else:
            p.drawPixmap(int(q.x()), int(q.y()), mini(x["c"], int(lado)))
        sel = x["k"] == self.a.grupo
        if sel or o.state & QStyle.State_MouseOver:
            from PySide6.QtGui import QPen
            p.setPen(QPen(QColor(t["ac" if sel else "line"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(q.adjusted(-2, -2, 2, 2), 10, 10)
        f = QFont(theme.family())
        f.setPixelSize(theme.font_size())
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(t["ac" if sel else "ink"]))
        y = int(q.bottom()) + 5
        p.drawText(QRect(int(q.x()), y, int(lado), 19), Qt.AlignVCenter, QFontMetrics(f).elidedText(x["t"], Qt.ElideRight, int(lado)))
        f.setBold(False)
        f.setPixelSize(theme.font_size() - 1)
        p.setFont(f)
        p.setPen(QColor(t["dim"]))
        p.drawText(QRect(int(q.x()), y + 18, int(lado), 17), Qt.AlignVCenter, QFontMetrics(f).elidedText(x["s"], Qt.ElideRight, int(lado)))
        p.restore()


class ListaV(QListView):
    def __init__(self, modelo, dibujo, rejilla=False):
        super().__init__()
        self.setModel(modelo)
        self.setItemDelegate(dibujo)
        self.setMouseTracking(True)
        self.setProperty("plano", "true")
        self.setFrameShape(QListView.NoFrame)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        if rejilla:
            self.setViewMode(QListView.IconMode)
            self.setResizeMode(QListView.Adjust)
            self.setMovement(QListView.Static)
            self.setSelectionMode(QAbstractItemView.NoSelection)
        else:
            self.setSelectionMode(QAbstractItemView.ExtendedSelection)
            self.setUniformItemSizes(True)


class Letra(QLabel):
    def __init__(self, t, ms, app):
        super().__init__(t or " ")
        self.ms, self.a = ms, app
        self.setWordWrap(True)
        self.encender(False)
        if ms is not None:
            self.setCursor(Qt.PointingHandCursor)

    def encender(self, on):
        t = theme.current()
        plana = self.ms is None
        self.setStyleSheet(f"font-size: {theme.font_size() + (1 if plana else 2)}px; padding: 4px 0; font-weight: {700 if on else 400}; color: {t['ac' if on else 'ink' if plana else 'dim']};")

    def mouseReleaseEvent(self, e):
        if self.ms is not None:
            self.a.p.setPosition(self.ms)


class MusicPlayer(Pagina):
    def __init__(self):
        super().__init__()
        self.b = {"carpetas": [], "canciones": [], "listas": {}, "fav": [], **bus.leer_json(BIB, {})}
        self.fav, self.por_r = set(self.b["fav"]), {}
        self.o = {"vol": 70, "azar": False, "rep": 0, "eq": [0] * 10, **(settings.get("musica") or {})}
        self.cola, self.cur, self.grupo, self.por_disco, self.hist = [], None, None, False, []
        self.letra, self.l_i, self.dormir_a = [], -1, None
        self.setAcceptDrops(True)
        self.salida = QAudioOutput(self)
        self.p = QMediaPlayer(self)
        self.p.setAudioOutput(self.salida)
        self.eq = ecualizador.Ecualizador(self.p, self.salida)
        self.p.positionChanged.connect(self._pos)
        self.p.playbackStateChanged.connect(self._estado)
        self.p.mediaStatusChanged.connect(self._medio)
        self.p.errorOccurred.connect(self._error)
        self._arma()
        self._volumen(self.o["vol"])
        self.eq.poner(self.o["eq"])
        self._indexa()
        self.ver(1)
        if not self.b["carpetas"]:
            self.b["carpetas"] = [carpeta_musica()] if carpeta_musica() != str(Path.home()) else []
        self._rotulo()
        if self.b["carpetas"]:
            self.escanear()
        self.r = QTimer(self)
        self.r.timeout.connect(self._duerme)
        self.r.start(1000)

    # ------------------------------------------------------------ interfaz
    def _arma(self):
        self.b_carp = btn("Elegir carpeta", "archivos", self._menu_carpetas)
        cab = cabeza("música", self.b_carp, btn("Volver a escanear", "recargar", self.escanear))
        self.seg = Seg(VISTAS, self.ver, 1)
        self.q = Buscar("Buscar en tu música", lambda _: self._espera.start(140))
        self.q.setMinimumWidth(150)
        self.q.setMaximumWidth(260)
        self._espera = QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.timeout.connect(self.filtrar)
        self.modelo, self.grupos = Modelo(), Modelo()
        self.lista = ListaV(self.modelo, DibujaCancion(self))
        self.lista.doubleClicked.connect(lambda i: self._desde(i.row()))
        self.lista.clicked.connect(self._clic)
        self.lista.customContextMenuRequested.connect(self._menu_cancion)
        self.grupos_v = ListaV(self.grupos, DibujaGrupo(self), True)
        self.grupos_v.clicked.connect(lambda i: self._grupo(self.grupos.d[i.row()]["k"]))
        self.grupos_v.doubleClicked.connect(lambda i: self._desde(0))
        self.grupos_v.customContextMenuRequested.connect(self._menu_grupo)
        self.t_g = lab("", "h2", corta=True)
        self.b_nl = btn("Nueva lista", "mas", self.nueva_lista)
        self.vacio = caja(V(None, lab("Tu música va aquí", "title"), dim("Elige la carpeta donde la guardas. PachiMicroOS lee las etiquetas y las portadas; tus archivos no se tocan.", wrap=True),
                            H(pri("Elegir carpeta", "mas", self.anadir_carpeta), None), None, g=12, m=(30, 20, 60, 20)))
        self.cont = QStackedWidget()
        self.cont.addWidget(caja(V((self.grupos_v, 5), H((self.t_g, 1), self.b_nl, btn("Aleatorio", "azar", lambda: self._desde(None)), pri("Reproducir", "play", lambda: self._desde(0))), (self.lista, 6), g=8)))
        self.cont.addWidget(self.vacio)
        izq = V(cab, H(self.seg, None, self.q), (self.cont, 1), g=8, m=(20, 8, 14, 8))
        # panel derecho
        self.b_cora = ib("cora", "Me gusta", lambda: self._gusta(self.cur))
        self.por = Portada(prop=.72, radio=10)
        self.n_t, self.n_s = lab("Nada sonando", "grande", corta=True), dim("", corta=True)
        self.let_l = V(g=0)
        self.let_s = scroll(caja(V(self.let_l, None)))
        self.let_o = dim("", corta=True)
        pl = caja(V((self.let_s, 1), H((self.let_o, 1), ib("lupa", "Buscar otra letra", self._otra_letra, d=30, z=15)), g=4))
        self.cola_l = QListWidget()
        self.cola_l.setProperty("plano", "true")
        self.cola_l.setDragDropMode(QAbstractItemView.InternalMove)
        self.cola_l.itemDoubleClicked.connect(lambda it: self.reproducir(it.data(Qt.UserRole), self._cola_r()))
        self.cola_l.model().rowsMoved.connect(lambda *_: setattr(self, "cola", self._cola_r()))
        pc = caja(V((self.cola_l, 1), H(btn("Guardar como lista", "lista", self._cola_lista), btn("Vaciar", None, self._vacia_cola), None), g=6))
        self.bandas = []
        eqs = H(g=2)
        for i, f in enumerate(ecualizador.BANDAS):
            s = Barra(-12, 12, self.o["eq"][i], lambda _: self._eq(), True, Qt.Vertical)
            s._ini = 0
            s.setMinimumHeight(130)
            s.setAccessibleName(f"{f} hercios")
            e = dim(f"{f // 1000}k" if f >= 1000 else str(f), z=-2)
            e.setAlignment(Qt.AlignCenter)
            self.bandas.append(s)
            eqs.addLayout(V(H(None, s, None), e, g=2))
        self.vel = Ajuste("Velocidad", .5, 2, 1, self.p.setPlaybackRate, "{:.2f}×", 20, True)
        ps = V(g=12)
        ps.addLayout(H(lab("Ecualizador", "b"), None, btn("Ajustes", "abajo", self._eq_menu)))
        ps.addLayout(eqs)
        ps.addWidget(self.vel)
        ps.addStretch(1)
        self.pan = QStackedWidget()
        for w in (pl, pc, scroll(caja(ps))):
            self.pan.addWidget(w)
        self.s_pan = Seg(["Letra", "Cola", "Sonido"], self._panel)
        der = caja(V(H(self.s_pan, None, self.b_cora), self.por, V(self.n_t, self.n_s, g=2), (self.pan, 1), g=10, m=(16, 12, 16, 10)), "pan", 326)
        self.der = der
        # barra de reproducción
        self.m_p = Portada(lado=42, radio=5)
        self.b_t, self.b_s = lab("Nada sonando", "b", corta=True), dim("Elige una canción", corta=True)
        self.b_az = ib("azar", "Aleatorio", lambda: self._op("azar", self.b_az.isChecked()), check=True)
        self.b_az.setChecked(self.o["azar"])
        self.b_rep = ib("rep", "", self._repetir)
        self.b_play = ib("play", "Reproducir o pausar (espacio)", self.play_pause, "pri", 42, 18)
        self.seg_p = Segmentos(9, lambda f: self.p.setPosition(int(f * self.p.duration())))
        self.t_a, self.t_b = dim("0:00"), dim("0:00")
        self.b_pan = ib("lista", "Letra, cola y sonido", lambda: None, check=True)
        self.b_pan.setChecked(True)
        self.b_pan.toggled.connect(der.setVisible)
        self.b_dor = ib("luna", "Apagar en un rato", self._menu_dormir)
        self.b_vol = ib("vol", "Silenciar", self._silencio)
        self.s_vol = Barra(0, 100, self.o["vol"], self._volumen)
        self.s_vol.setFixedWidth(100)
        self.s_vol.setAccessibleName("Volumen")
        ctr = V(H(None, self.b_az, ib("ant", "Anterior", self.prev_song), self.b_play, ib("sig", "Siguiente", self.next_song), self.b_rep, None, g=6), H(self.t_a, (self.seg_p, 1), self.t_b), g=2)
        barra = caja(H((H(self.m_p, (V(self.b_t, self.b_s, g=1), 1), g=11), 3), (ctr, 5), (H(None, self.b_pan, self.b_dor, self.b_vol, self.s_vol, g=4), 3), g=16, m=(18, 8, 18, 8)), "up")
        self.setLayout(V((H((izq, 1), der, g=0), 1), barra, g=0))
        self._pinta_rep()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        a = self.width() > 1000
        if a != getattr(self, "_an", True):  # al cruzar el límite, se acomoda solo
            self._an = a
            self.b_pan.setChecked(a)

    def _op(self, k, v):
        self.o[k] = v
        settings.set("musica", self.o)

    def _guarda(self):
        self.b["fav"] = [r for r in self.b["fav"] if r in self.fav] + [r for r in self.fav if r not in self.b["fav"]]
        bus.guardar_json(BIB, self.b)

    # ------------------------------------------------------------ biblioteca
    def _indexa(self):
        alb = {}
        for c in self.b["canciones"]:
            c["_"] = plano(f"{c['t']} {c['ar']} {c['al']} {c['g']} {os.path.basename(c['c'])}")
            if c["p"]:
                alb.setdefault((c["c"], c["al"]), c["p"])
        for c in self.b["canciones"]:  # si una canción no trae portada usa la de su álbum
            c["p"] = c["p"] or alb.get((c["c"], c["al"]), "")
        self.por_r = {c["r"]: c for c in self.b["canciones"]}

    def _rotulo(self):
        cs = self.b["carpetas"]
        n = cs[0].replace(str(Path.home()), "~") if cs else ""
        self.b_carp.setText("Elegir carpeta" if not cs else n if len(cs) == 1 else f"{n} y {len(cs) - 1} más")
        self.cont.setCurrentIndex(0 if cs or self.b["canciones"] else 1)

    def _menu_carpetas(self):
        if not self.b["carpetas"]:
            return self.anadir_carpeta()
        bajo(self.b_carp, menu(self, ("Añadir carpeta…", "mas", self.anadir_carpeta), None, *[(f"Quitar {c.replace(str(Path.home()), '~')}", "basura", lambda c=c: self._quita_carpeta(c)) for c in self.b["carpetas"]]))

    def anadir_carpeta(self):
        d = elegir_carpeta(self, "Carpeta con música", carpeta_musica())
        if d and d not in self.b["carpetas"]:
            self.b["carpetas"].append(d)
            self._rotulo()
            self.escanear()

    def _quita_carpeta(self, c):
        self.b["carpetas"].remove(c)
        self._rotulo()
        self.escanear()

    def escanear(self):
        cs, v = list(self.b["carpetas"]), [dict(c) for c in self.b["canciones"]]
        faltan = [c for c in cs if not os.path.isdir(c)]
        if not cs:
            return self._escaneado([])
        self.decir("Buscando canciones…")
        # una memoria USB desconectada no borra sus canciones de la biblioteca
        fuera = [c for c in v if any(c["r"].startswith(f + os.sep) for f in faltan)]
        tarea(lambda: escanear(cs, v, lambda n: self.estado.emit(f"Leyendo etiquetas: {n} canciones")) + fuera, self._escaneado, lambda e: self.decir(f"No se pudo escanear: {e}"), self)

    def _escaneado(self, cs):
        vistos = {}
        for c in cs:
            vistos[c["r"]] = c
        antes = [(c["r"], c["m"]) for c in self.b["canciones"]]
        self.b["canciones"] = sorted(vistos.values(), key=lambda c: (plano(c["ar"]), plano(c["al"]), c["n"], plano(c["t"])))
        self._indexa()
        if antes != [(c["r"], c["m"]) for c in self.b["canciones"]]:
            self._guarda()
        al = {(c.get("aa") or c["c"], c["al"]) for c in self.b["canciones"]}
        self.decir(f"Biblioteca: {len(al)} {'álbum' if len(al) == 1 else 'álbumes'}, {len(self.b['canciones'])} canciones")
        self._rotulo()
        self.filtrar()

    def ver(self, v):
        self.v = v
        self.seg.poner(v)
        self.grupo = None
        self.grupos_v.setVisible(v > 0)
        self.b_nl.setVisible(v == 5)
        self.filtrar()

    def _agrupa(self, cs, v):
        if v == 5:
            o = [dict(k=FAV, t=FAV, s=f"{len(self.fav)} canciones", icono="cora", r=list(self.fav)), dict(k=NUEVAS, t=NUEVAS, s="30 días", icono="mas", r=None)]
            for n, rs in self.b["listas"].items():
                c = next((self.por_r[r] for r in rs if r in self.por_r), None)
                o.append(dict(k=n, t=n, s=f"{len(rs)} canciones", r=rs, c=c, icono=None if c else "lista"))
            return o
        k, g = CLAVE[v], {}
        for c in cs:
            # un álbum es su nombre más su artista: así no se mezclan dos «Grandes éxitos»
            kk = f"{c['al']}\0{c.get('aa') or (c['c'] if c['al'] != SIN['al'] else '')}" if v == 1 else c[k]
            g.setdefault(kk, []).append(c)
        o = []
        for kk, l in g.items():
            c = next((x for x in l if x["p"]), l[0])
            ars = {x["ar"] for x in l}
            s = (c.get("aa") or (c["ar"] if len(ars) == 1 else "Varios artistas")) if v == 1 else f"{len(l)} canci{'ón' if len(l) == 1 else 'ones'}"
            o.append(dict(k=kk, t=c["al"] if v == 1 else os.path.basename(kk) or kk if v == 3 else kk, s=s, c=c, r=[x["r"] for x in l]))
        return sorted(o, key=lambda x: (x["t"] in SIN.values(), plano(x["t"])))

    def filtrar(self):
        q = plano(self.q.text()).split()
        cs = [c for c in self.b["canciones"] if all(p in c["_"] for p in q)] if q else self.b["canciones"]
        self.por_disco = self.v == 1 and bool(self.grupo)
        tit = "Todas las canciones" if not q else f"Resultados de «{self.q.text().strip()}»"
        if self.v:
            gs = self._agrupa(cs, self.v)
            self.grupos.poner(gs)
            x = next((x for x in gs if x["k"] == self.grupo), None)
            if x:
                tit = x["t"]
                if x["r"] is None:
                    l = time.time() - 30 * 86400
                    cs = sorted((c for c in cs if c["m"] > l), key=lambda c: -c["m"])
                elif self.v == 5:
                    cs = [self.por_r[r] for r in x["r"] if r in self.por_r]
                else:
                    cs = [self.por_r[r] for r in x["r"]]
                    if self.v == 1:
                        cs.sort(key=lambda c: (c["n"], plano(c["t"])))
        self.modelo.poner(list(cs))
        tot = sum(c["d"] for c in cs)
        self.t_g.setText(f"{tit} · {len(cs)} canci{'ón' if len(cs) == 1 else 'ones'}" + (f" · {mmss(tot)}" if tot else ""))

    def _grupo(self, k):
        self.grupo = None if self.grupo == k else k
        self.filtrar()
        self.lista.scrollToTop()

    def _clic(self, i):
        x = self.lista.viewport().mapFromGlobal(self.lista.cursor().pos()).x()
        r = self.lista.visualRect(i)
        if x < r.x() + 42:
            c = self.modelo.d[i.row()]
            self.play_pause() if self.cur and self.cur["r"] == c["r"] else self._desde(i.row())
        elif r.right() - 112 < x < r.right() - 76:
            self._gusta(self.modelo.d[i.row()])

    def _gusta(self, c):
        if not c:
            return
        self.fav ^= {c["r"]}
        self._guarda()
        self._cora()
        self.lista.viewport().update()
        if self.v == 5:
            self.filtrar()

    def _cora(self):
        on = bool(self.cur) and self.cur["r"] in self.fav
        self.b_cora._col = "ac" if on else None
        self.b_cora._pintar_icono()
        self.b_cora.setToolTip("Quitar de Me gusta" if on else "Me gusta")

    def _elegidas(self, pos=None):
        rs = sorted({i.row() for i in self.lista.selectedIndexes()})
        if pos is not None:
            i = self.lista.indexAt(pos)
            if i.isValid() and i.row() not in rs:
                rs = [i.row()]
        return [self.modelo.d[r] for r in rs]

    def _menu_cancion(self, pos):
        cs = self._elegidas(pos)
        if not cs:
            return
        rs = [c["r"] for c in cs]
        m = menu(self, ("Reproducir", "play", lambda: self.reproducir(rs[0], rs if len(rs) > 1 else [c["r"] for c in self.modelo.d])), ("Poner a continuación", "sig", lambda: self._encola(rs, True)), ("Añadir a la cola", "lista", lambda: self._encola(rs)), None)
        s = m.addMenu("Añadir a una lista")
        for n in self.b["listas"]:
            s.addAction(n, lambda n=n: self._a_lista(n, rs))
        s.addAction("Nueva lista…", lambda: self.nueva_lista(rs))
        if self.v == 5 and self.grupo in self.b["listas"]:
            m.addAction("Quitar de esta lista", lambda: self._de_lista(self.grupo, rs))
        m.addSeparator()
        m.addAction("Mostrar en Archivos", lambda: bus.abrir("archivos", "abrir_ruta", rs[0]))
        m.addAction("Editar etiquetas…", lambda: self.editar(cs))
        m.exec(self.lista.viewport().mapToGlobal(pos))

    def _menu_grupo(self, pos):
        i = self.grupos_v.indexAt(pos)
        if not i.isValid():
            return
        x = self.grupos.d[i.row()]
        rs = x["r"] or []
        ops = [("Reproducir", "play", lambda: rs and self.reproducir(rs[0], rs)), ("Añadir a la cola", "lista", lambda: self._encola(rs))]
        if x["k"] in self.b["listas"] and self.v == 5:
            ops += [None, ("Cambiar nombre…", "lapiz", lambda: self._renombra(x["k"])), ("Guardar como .m3u…", "baja", lambda: self._m3u(x["k"])), ("Borrar lista", "basura", lambda: self._borra_lista(x["k"]))]
        menu(self, *ops).exec(self.grupos_v.viewport().mapToGlobal(pos))

    # ------------------------------------------------------------ listas de reproducción
    def nueva_lista(self, rs=()):
        n, ok = QInputDialog.getText(self, "Nueva lista", "Nombre:")
        n = n.strip()
        if ok and n and n not in (FAV, NUEVAS):
            self.b["listas"].setdefault(n, [])
            self._a_lista(n, rs)

    def _a_lista(self, n, rs):
        l = self.b["listas"][n]
        l += [r for r in rs if r not in l]
        self._guarda()
        self.decir(f"{len(rs)} en «{n}»" if rs else f"Lista «{n}» creada")
        if self.v == 5:
            self.filtrar()

    def _de_lista(self, n, rs):
        self.b["listas"][n] = [r for r in self.b["listas"][n] if r not in rs]
        self._guarda()
        self.filtrar()

    def _renombra(self, n):
        m, ok = QInputDialog.getText(self, "Cambiar nombre", "Nombre:", text=n)
        if ok and m.strip() and m.strip() not in self.b["listas"]:
            self.b["listas"] = {m.strip() if k == n else k: v for k, v in self.b["listas"].items()}
            self._guarda()
            self.ver(5)

    def _borra_lista(self, n):
        if confirma(self, "Borrar lista", f"¿Borrar «{n}»? Las canciones no se borran.", "Borrar"):
            del self.b["listas"][n]
            self._guarda()
            self.ver(5)

    def _m3u(self, n):
        r = guardar_como(self, "Guardar lista", os.path.join(carpeta_musica(), n + ".m3u8"), "Lista (*.m3u8)")
        if r:
            Path(r).write_text("#EXTM3U\n" + "\n".join(f"#EXTINF:{self.por_r[x]['d'] // 1000},{self.por_r[x]['ar']} - {self.por_r[x]['t']}\n{x}" for x in self.b["listas"][n] if x in self.por_r) + "\n", "utf-8")

    # ------------------------------------------------------------ cola
    def _cola_r(self):
        return [self.cola_l.item(i).data(Qt.UserRole) for i in range(self.cola_l.count())]

    def _pinta_cola(self):
        self.cola_l.clear()
        for r in self.cola:
            c = self.por_r.get(r)
            if c:
                it = QListWidgetItem(f"{c['t']}\n{c['ar']}")
                it.setData(Qt.UserRole, r)
                if self.cur and r == self.cur["r"]:
                    it.setForeground(theme.color("ac"))
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                self.cola_l.addItem(it)
                if self.cur and r == self.cur["r"]:
                    self.cola_l.setCurrentItem(it)

    def _encola(self, rs, ya=False):
        rs = [r for r in rs if not self.cur or r != self.cur["r"]]
        self.cola = [r for r in self.cola if r not in rs]
        k = self.cola.index(self.cur["r"]) + 1 if ya and self.cur and self.cur["r"] in self.cola else len(self.cola)
        self.cola[k:k] = rs
        self._pinta_cola()
        self.decir(f"{len(rs)} en la cola")
        if not self.cur and rs:
            self.reproducir(rs[0], self.cola)

    def _vacia_cola(self):
        self.cola = [self.cur["r"]] if self.cur else []
        self._pinta_cola()

    def _cola_lista(self):
        self.nueva_lista(list(self.cola))

    # ------------------------------------------------------------ reproducción
    def _desde(self, i):
        rs = [c["r"] for c in self.modelo.d]
        if not rs:
            return
        if i is None:
            self.b_az.setChecked(True)
            self._op("azar", True)
            i = random.randrange(len(rs))
        self.reproducir(rs[i], rs)

    def reproducir_ruta(self, r):
        """Lo usan el buscador, Archivos y la línea de órdenes."""
        if r not in self.por_r:
            if not os.path.exists(r):
                return self.decir("Ese archivo ya no está")
            c = leer_cancion(r)
            c["_"] = ""
            self.por_r[r] = c
            self.reproducir(r, [r])
        else:
            c = self.por_r[r]
            rs = [x["r"] for x in self.b["canciones"] if x["al"] == c["al"] and x["c"] == c["c"]] if c["al"] != SIN["al"] else [r]
            self.reproducir(r, rs if r in rs else [r])

    def reproducir(self, r, cola=None, arranca=True):
        c = self.por_r.get(r)
        if not c:
            return
        if not os.path.exists(r):
            self.decir(f"No encuentro {os.path.basename(r)}. ¿Está conectado el disco?")
            return
        if cola is not None:
            self.cola = list(cola)
            self.hist = []
        self.cur = c
        self.p.setSource(QUrl.fromLocalFile(r))
        self.p.setPlaybackRate(self.vel.valor())
        pm = QPixmap(c["p"]) if c["p"] else None
        sem = c["al"] if c["al"] != SIN["al"] else c["r"]
        for w in (self.por, self.m_p):
            w.poner(sem, pm)
        for a, b in ((self.n_t, self.n_s), (self.b_t, self.b_s)):
            a.setText(c["t"])
            b.setText(c["ar"] + (f" · {c['al']}" if a is self.n_t and c["al"] != SIN["al"] else ""))
        self._cora()
        self._pinta_cola()
        self._trae_letra(c)
        self._pinta_fila()
        if arranca:
            self.p.play()
            bus.reciente("musica", f"{c['t']} · {c['ar']}", "reproducir_ruta", r)
        bus.suena(dict(app="musica", titulo=c["t"], artista=c["ar"], pixmap=pm, pausa=self.play_pause, parar=self.p.pause,
                       estado=lambda: (self.p.position(), self.p.duration(), self.toca())))

    def _pinta_fila(self):
        self.lista.viewport().update()

    def toca(self):
        return self.p.playbackState() == QMediaPlayer.PlayingState

    def play_pause(self):
        if not self.cur:
            return self._desde(0)
        self.p.pause() if self.toca() else self.p.play()

    def _sig(self, paso, auto=False):
        if not self.cola or not self.cur:
            return None
        r = self.cur["r"]
        if self.o["azar"] and len(self.cola) > 1:
            if paso < 0:
                return self.hist.pop() if self.hist else r
            self.hist.append(r)
            quedan = [x for x in self.cola if x not in self.hist]
            if not quedan:
                if auto and not self.o["rep"]:
                    return None
                self.hist = [r]
                quedan = [x for x in self.cola if x != r]
            return random.choice(quedan)
        i = (self.cola.index(r) if r in self.cola else -1) + paso
        if auto and i >= len(self.cola) and not self.o["rep"]:
            return None
        return self.cola[i % len(self.cola)]

    def next_song(self):
        r = self._sig(1)
        if r:
            self.reproducir(r)

    def prev_song(self):
        if self.p.position() > 4000:
            return self.p.setPosition(0)
        r = self._sig(-1)
        if r:
            self.reproducir(r)

    def _medio(self, s):
        if s == QMediaPlayer.EndOfMedia:
            if self.dormir_a == "fin":
                self.dormir_a = None
                return self._pinta_dormir()
            if self.o["rep"] == 2:
                self.p.setPosition(0)
                return self.p.play()
            r = self._sig(1, True)
            if r:
                QTimer.singleShot(0, lambda: self.reproducir(r))

    def _estado(self, _):
        self.b_play.icono("pausa" if self.toca() else "play")
        self._pinta_fila()
        bus.bus.sonando.emit()

    def _error(self, e, t=""):
        if e != QMediaPlayer.NoError:
            self.decir(f"No se pudo reproducir {self.cur['t'] if self.cur else ''}: {t}")

    def _pos(self, ms):
        d = self.p.duration() or (self.cur or {}).get("d") or 0
        self.seg_p.poner(ms / d if d else 0)
        self.t_a.setText(mmss(ms))
        self.t_b.setText(mmss(d))
        if self.letra and self.letra[0].ms is not None:
            i = -1
            for j, w in enumerate(self.letra):
                if w.ms > ms + 150:
                    break
                i = j
            if i != self.l_i:
                if 0 <= self.l_i < len(self.letra):
                    self.letra[self.l_i].encender(False)
                self.l_i = i
                if i >= 0:
                    self.letra[i].encender(True)
                    self.let_s.verticalScrollBar().setValue(self.letra[i].y() - self.let_s.height() // 3)

    def _repetir(self):
        self._op("rep", (self.o["rep"] + 1) % 3)
        self._pinta_rep()

    def _pinta_rep(self):
        n = self.o["rep"]
        self.b_rep._col = [None, "ac", "warm"][n]
        self.b_rep.icono("rep", ["Repetir: no", "Repetir: toda la cola", "Repetir: esta canción"][n])
        self.b_rep._pintar_icono()

    def _volumen(self, v):
        self.salida.setVolume((v / 100) ** 1.8)  # el oído no es lineal
        self.salida.setMuted(False)
        self.b_vol.icono("vol")
        self.b_vol._col = None
        if v != self.o["vol"]:
            self._op("vol", v)

    def _silencio(self):
        m = not self.salida.isMuted()
        self.salida.setMuted(m)
        self.b_vol._col = "danger" if m else None
        self.b_vol.setToolTip("Quitar silencio" if m else "Silenciar")
        self.b_vol._pintar_icono()

    # ------------------------------------------------------------ apagado automático
    def _menu_dormir(self):
        bajo(self.b_dor, menu(self, *[(f"En {n} minutos", "pomodoro", lambda n=n: self._dormir(time.time() + n * 60)) for n in (15, 30, 45, 60, 90)], ("Al terminar esta canción", "musica", lambda: self._dormir("fin")),
                              None, ("No apagar", "x", lambda: self._dormir(None))))

    def _dormir(self, a):
        self.dormir_a = a
        self._pinta_dormir()

    def _pinta_dormir(self):
        self.b_dor._col = "warm" if self.dormir_a else None
        self.b_dor._pintar_icono()

    def _duerme(self):
        if isinstance(self.dormir_a, float):
            f = self.dormir_a - time.time()
            self.b_dor.setToolTip(f"Se apaga en {mmss(f * 1000)}")
            if f <= 0:
                self.p.pause()
                self._dormir(None)

    # ------------------------------------------------------------ letras y sonido
    def _panel(self, i):
        self.pan.setCurrentIndex(i)
        self.por.setVisible(i == 0)

    def _trae_letra(self, c):
        vaciar(self.let_l)
        self.letra, self.l_i = [], -1
        self.let_o.setText("Buscando letra…")
        tarea(lambda: buscar_letra(c), lambda r: self._pinta_letra(c, *r), lambda e: self._pinta_letra(c, None, "", True), self)

    def _pinta_letra(self, c, t, origen, red=False):
        if c is not self.cur:
            return
        vaciar(self.let_l)
        self.letra, self.l_i = [], -1
        if not t:
            self.let_l.addWidget(dim("Sin conexión para buscar la letra." if red else "No encontré la letra de esta canción.", wrap=True))
            self.let_o.setText("")
            return
        for ms, l in leer_lrc(t):
            w = Letra(l, ms, self)
            self.letra.append(w)
            self.let_l.addWidget(w)
        self.let_o.setText(("Letra sincronizada, " if self.letra and self.letra[0].ms is not None else "Letra, ") + origen)
        self.let_s.verticalScrollBar().setValue(0)

    def _otra_letra(self):
        c = self.cur
        if not c:
            return
        q, ok = QInputDialog.getText(self, "Buscar letra", "Título y artista:", text=f"{c['t']} {c['ar'] if c['ar'] != SIN['ar'] else ''}".strip())
        if not ok or not q.strip():
            return

        def listo(r):
            if not r:
                return self.decir("LRCLIB no tiene esa letra")

            def usar(x):
                t = x.get("syncedLyrics") or x.get("plainLyrics")
                guardar_letra(c, t)
                self._pinta_letra(c, t, "LRCLIB")
            menu(self, *[(f"{x['trackName']} · {x['artistName']} · {mmss((x.get('duration') or 0) * 1000)}{' · sincronizada' if x.get('syncedLyrics') else ''}", "texto", lambda x=x: usar(x)) for x in r[:12]]).exec(self.let_o.mapToGlobal(self.let_o.rect().topLeft()))
        tarea(lambda: opciones_letra(q, c), listo, lambda e: self.decir("Sin conexión con LRCLIB"), self)

    def _eq(self):
        v = [s.value() for s in self.bandas]
        self._op("eq", v)
        self.eq.poner(v)

    def _eq_menu(self):
        def pon(v):
            for s, x in zip(self.bandas, v):
                s.blockSignals(True)
                s.setValue(x)
                s.blockSignals(False)
                s.update()
            self._eq()
        menu(self, *[(n, None, lambda v=v: pon(v), v == self.o["eq"]) for n, v in ecualizador.AJUSTES.items()]).exec(self.cursor().pos())

    # ------------------------------------------------------------ etiquetas
    def editar(self, cs):
        from PySide6.QtWidgets import QDialog, QFormLayout, QLineEdit
        d = QDialog(self)
        d.setWindowTitle("Editar etiquetas")
        f, e = QFormLayout(), {}
        for k, n, t in (("t", "Título", "title"), ("ar", "Artista", "artist"), ("al", "Álbum", "album"), ("g", "Género", "genre"), ("a", "Año", "date")):
            if k == "t" and len(cs) > 1:
                continue
            v = {c.get(k) or "" for c in cs}
            w = QLineEdit(v.pop() if len(v) == 1 else "")
            if w.text() in SIN.values():
                w.clear()
            w._ini, w._tag = w.text(), t
            w.setMinimumWidth(300)
            e[k] = w
            f.addRow(n, w)
        d.setLayout(V(dim(f"{len(cs)} archivos: lo que dejes igual no cambia" if len(cs) > 1 else os.path.basename(cs[0]["r"])), f, H(None, btn("Cancelar", None, d.reject), pri("Guardar", "ok", d.accept)), g=12, m=(20, 18, 20, 18)))
        if not d.exec():
            return
        camb = {w._tag: w.text().strip() for w in e.values() if w.text() != w._ini}
        mal = self.etiquetar(cs, camb)
        self._indexa()
        self._guarda()
        self.filtrar()
        self.decir(f"No se pudo escribir en {len(mal)} archivos" if mal else "Etiquetas guardadas")

    def etiquetar(self, cs, camb):
        import mutagen
        mal = []
        for c in cs:
            try:
                m = mutagen.File(c["r"], easy=True)
                if m.tags is None:
                    m.add_tags()
                for k, v in camb.items():
                    m[k] = v
                m.save()
                n = leer_cancion(c["r"])
                c.clear()
                c.update(n)
            except Exception:
                mal.append(c.get("r"))
        return mal

    # ------------------------------------------------------------ eventos
    def abrir(self):
        fs = abrir_archivos(self, "Abrir música", carpeta_musica(), "Audio (" + " ".join("*" + e for e in sorted(EXT)) + ")")
        self._sueltos(fs)

    def _sueltos(self, fs):
        rs = []
        for f in fs:
            if os.path.isdir(f):
                if f not in self.b["carpetas"]:
                    self.b["carpetas"].append(f)
                    self._rotulo()
                    self.escanear()
            elif os.path.splitext(f)[1].lower() in EXT:
                if f not in self.por_r:
                    self.por_r[f] = {**leer_cancion(f), "_": ""}
                rs.append(f)
        if rs:
            self.reproducir(rs[0], rs)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self._sueltos([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key_Space, Qt.Key_MediaPlay, Qt.Key_MediaTogglePlayPause):
            self.play_pause()
        elif k == Qt.Key_MediaNext:
            self.next_song()
        elif k == Qt.Key_MediaPrevious:
            self.prev_song()
        elif k in (Qt.Key_Right, Qt.Key_Left):
            self.p.setPosition(max(0, self.p.position() + (5000 if k == Qt.Key_Right else -5000)))
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.p.stop()
        self.eq._cierra()
        super().closeEvent(e)
