"""PachiCut: editor de video. Es la misma app de tu teléfono, con los proyectos en el mismo formato, pensada para pantalla grande, teclado y ratón."""
import json
import math
import os
import shutil
import time
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import QComboBox, QInputDialog, QListWidget, QListWidgetItem, QPlainTextEdit, QSizePolicy, QStackedWidget, QWidget

from core import bus, cutmodelovoz, cutvoz, theme
from core.cutlinea import Tiempo
from core.cutmodelo import (ANIMA, ASPECTOS, EQS, FILTROS, FUENTES, FX, LENGUAS, TRS, Edicion, Sonido, cl, dur_c, fmt, largo, lim, nid, pose_en, vol_en)
from core.cutmotor import FOTO
from core.cutpiezas import Curva, Herr, Letra, Lienzo, Maquina, Muestras, Opcion, Rueda
from core.cuttexto import Guarda, carpeta
from core.paths import resource
from core.ui import (MESES, Ajuste, Barra, H, Linea, Pagina, Portada, Rejilla, Seg, V, abrir_archivos, aviso, btn, cabeza, caja, card, confirma, cuando, dim, falla, guardar_como, h2, ib, lab, menu, pri, scroll, sep_v, sw, tam, vaciar)

VID = (".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v", ".mpg", ".mpeg", ".ts", ".m2ts", ".mts", ".wmv", ".flv", ".3gp", ".ogv")
SON = (".mp3", ".wav", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac", ".wma", ".aif", ".aiff")
SONIDOS = ["Obturador", "Clic", "Barrido", "Subida", "Golpe", "Campana", "Globo", "Máquina de escribir", "Proyector", "Vinilo", "Lluvia"]
HOJAS = [("medios", "Medios", "archivos"), ("musica", "Sonido", "musica"), ("texto", "Texto", "texto"), ("subs", "Subtítulos", "subt"), ("fx", "Efectos", "efecto"), ("formato", "Formato", "recorte")]
AJ = ["exp", "con", "hl", "sh", "wh", "bl", "temp", "tint", "sat", "vib", "fade"]
NOMBRE = {"clip": "Clip", "over": "Capa", "audio": "Sonido", "text": "Texto", "sub": "Subtítulo", "fx": "Efecto"}


def filtro(*g):
    return " ".join("*" + e + " *" + e.upper() for x in g for e in x)


def video_dir():
    for n in ("Vídeos", "Videos"):
        if (Path.home() / n).is_dir():
            return Path.home() / n
    return Path.home()


def nota(t):
    return dim(t, wrap=True)


class PachiCut(Pagina):
    def __init__(self):
        super().__init__()
        self.e = self.sel = None
        self.t, self.toca, self.hoja, self.sub = 0, False, "medios", {}
        self.H, self.hi, self.minis, self.mpend, self.pend, self.mues, self.nm = [], -1, Guarda(500), set(), {}, {}, 0
        self.listos, self.exp, self.vozp, self.grab, self.tr, self.cara, self.full = set(), None, None, None, None, None, None
        self.conf = {"ligera": True, "res": 1080, "cal": 1, "hevc": False, "voz_v": True, **bus.leer_json(self._conf(), {})}
        self.maq = Maquina(self)
        self.maq.evento.connect(self._ev)
        self.maq.cuadro.connect(self._cuadro)
        self.tm = QTimer(self, singleShot=True, interval=12, timeout=self._manda)
        self.tl = QTimer(self, singleShot=True, interval=450, timeout=self.hecho)
        self.tg = QTimer(self, singleShot=True, interval=600, timeout=self.guarda)
        self.ta = QTimer(self, singleShot=True, interval=70, timeout=self._sincroniza)
        self.pila = QStackedWidget()
        self.pila.addWidget(self._inicio())
        self.pila.addWidget(self._editor())
        self.setLayout(V(self.pila))
        self.setAcceptDrops(True)
        for k, f in (("Space", self.reproduce), ("S", self.dividir), ("Shift+S", self.dividir_todo), ("Q", lambda: self.recorta("l")), ("W", lambda: self.recorta("r")), ("K", self.llave), ("Delete", self.borra), ("Backspace", self.borra), ("Ctrl+Z", lambda: self.historial(-1)), ("Ctrl+Shift+Z", lambda: self.historial(1)), ("Ctrl+Y", lambda: self.historial(1)), ("Ctrl+D", self.duplica), ("Ctrl+E", lambda: self.ve("exportar")), ("Ctrl+I", self.importa), ("F11", self.completa), ("+", lambda: self.li.zoom(self.li.z * 1.4)), ("-", lambda: self.li.zoom(self.li.z / 1.4)), ("Shift+Z", self.li_todo)):
            QShortcut(QKeySequence(k), self, activated=lambda f=f: self.e and f(), context=Qt.WidgetWithChildrenShortcut)
        self.lista()

    # ------------------------------------------------------------------ proyectos
    @staticmethod
    def _conf():
        return os.path.join(os.path.dirname(carpeta("proyectos")), "ajustes.json")

    def ajusta(self, k, v):
        self.conf[k] = v
        bus.guardar_json(self._conf(), self.conf)

    @staticmethod
    def ruta(ide, x="json"):
        return os.path.join(carpeta("proyectos"), f"{ide}.{x}")

    def _inicio(self):
        fs = Rejilla(150, 12, 4)
        cs = []
        for a, t in ASPECTOS:
            w, h = map(int, a.split(":"))
            k = 42 / max(w, h)
            d = QWidget()
            d.setFixedSize(round(w * k), round(h * k))
            d.setObjectName("fo")
            d.setStyleSheet(f"#fo {{ border: 2px solid {theme.current()['ac']}; border-radius: 4px; }}")
            b = card(H(None, d, V(None, lab({"16:9": "Horizontal", "9:16": "Reel"}.get(a, t), "b"), dim(a, z=-1), None, g=1), None, g=14), m=(12, 10, 12, 10))
            b.setFixedHeight(78)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.TabFocus)
            b.setAccessibleName(f"Proyecto nuevo {a}")
            b.mouseReleaseEvent = lambda e, a=a: self.nuevo(a)
            b.keyPressEvent = lambda e, a=a: self.nuevo(a) if e.key() in (Qt.Key_Return, Qt.Key_Space) else e.ignore()
            cs.append(b)
        fs.poner(cs)
        self.rp = Rejilla(210, 14)
        self.tp = h2("Tus proyectos")
        s = scroll(caja(V(H(h2("Empezar un video"), None, dim("Elige la forma de la pantalla; puedes cambiarla después")), fs, 10, self.tp, self.rp, None, g=12, m=(0, 0, 8, 0))))
        return caja(V(cabeza("pachicut", ib("archivos", "Abrir un proyecto guardado en un archivo", self.abre_archivo), ib("ajustes", "Ajustes y espacio", self._ajustes)), (s, 1), g=10, m=(22, 18, 16, 14)))

    def _ajustes(self):
        b = self.sender()
        n = ("pcm", "ligeras", "minis")
        t = sum(x.stat().st_size for d in n for x in Path(carpeta(d)).glob("*") if x.is_file())
        menu(self, ("Copias ligeras para editar 4K con fluidez", None, lambda: self.ajusta("ligera", not self.conf["ligera"]), self.conf["ligera"]), (f"Liberar espacio · {tam(t)}", "basura", self._limpia), None, ("Acerca de PachiCut", "acerca", lambda: aviso(self, "PachiCut", "Editor de video libre (GPLv3), hecho por Israel G. Bistrain y Pachi.\n\nTus videos no salen de este equipo. Los subtítulos usan Whisper (MIT) con sherpa-onnx (Apache 2.0). Tipografías con licencia abierta OFL y Apache."))).exec(b.mapToGlobal(b.rect().bottomLeft()) if b else self.mapToGlobal(self.rect().center()))

    def _limpia(self):
        for d in ("pcm", "ligeras", "minis"):
            shutil.rmtree(carpeta(d), ignore_errors=True)
        self.listos.clear()
        self.minis.clear()
        self.li.pk.clear()
        self.decir("Espacio liberado. Se vuelve a preparar cuando haga falta")

    def lista(self):
        l = []
        for r in Path(carpeta("proyectos")).glob("*.json"):
            p = bus.leer_json(r, None)
            if isinstance(p, dict) and "clips" in p:
                l.append((r.stat().st_mtime, p))
        l.sort(key=lambda x: -x[0])
        cs = []
        for m, p in l:
            f = self.ruta(p["id"], "jpg")
            im = Portada(p["name"], QPixmap(f) if os.path.exists(f) else None, prop=.5625, radio=8)
            b = ib("puntos", f"Opciones de {p['name']}", None, d=30)
            b.clicked.connect(lambda _=False, b=b, p=p: self._m_proy(p).exec(b.mapToGlobal(b.rect().bottomLeft())))
            c = card(im, H((V(lab(p["name"], "b", corta=True), dim(f"{p['aspect']} · {fmt(p.get('dur') or 0, 0)} · {cuando(m)}", corta=True, z=-1), g=1), 1), b, g=4), g=8, m=(10, 10, 10, 8))
            c.setCursor(Qt.PointingHandCursor)
            im.clic.connect(lambda i=p["id"]: self.abre(i))
            c.mouseReleaseEvent = lambda e, i=p["id"]: self.abre(i) if e.button() == Qt.LeftButton else None
            c.contextMenuEvent = lambda e, p=p: self._m_proy(p).exec(e.globalPos())
            cs.append(c)
        self.tp.setVisible(bool(cs))
        self.rp.poner(cs)
        self.decir(f"{len(cs)} proyecto{'s' * (len(cs) != 1)}" if cs else "Edita tus videos sin subirlos a ningún lado", "PachiCut")

    def _m_proy(self, p):
        def nombre():
            n, ok = QInputDialog.getText(self, "Cambiar nombre", "Nombre del proyecto:", text=p["name"])
            if ok and n.strip():
                bus.guardar_json(self.ruta(p["id"]), {**p, "name": n.strip()})
                self.lista()

        def dup():
            q = {**cl(p), "id": nid(), "name": p["name"] + " (copia)"}
            bus.guardar_json(self.ruta(q["id"]), q)
            if os.path.exists(self.ruta(p["id"], "jpg")):
                shutil.copy(self.ruta(p["id"], "jpg"), self.ruta(q["id"], "jpg"))
            self.lista()

        def quita():
            if confirma(self, "Borrar proyecto", f"¿Borrar «{p['name']}»? Tus videos originales no se tocan.", "Borrar"):
                for x in ("json", "jpg"):
                    os.path.exists(self.ruta(p["id"], x)) and os.unlink(self.ruta(p["id"], x))
                self.lista()

        def saca():
            r = guardar_como(self, "Guardar el proyecto en un archivo", video_dir() / (p["name"].replace("/", "-") + ".pachicut"), "Proyecto de PachiCut (*.pachicut)")
            r and bus.guardar_json(r if r.endswith(".pachicut") else r + ".pachicut", p)
        return menu(self, ("Abrir", "play", lambda: self.abre(p["id"])), ("Cambiar nombre…", "lapiz", nombre), ("Duplicar", "copiar", dup), ("Guardar en un archivo…", "guardar", saca), None, ("Borrar", "basura", quita))

    def abre_archivo(self, r=None):
        r = r or abrir_archivos(self, "Abrir proyecto", video_dir(), "Proyecto de PachiCut (*.pachicut *.json)", False)
        if not r:
            return
        p = bus.leer_json(r, None)
        if not isinstance(p, dict) or not isinstance(p.get("clips"), list):
            return falla(self, "PachiCut", "Ese archivo no es un proyecto de PachiCut.")
        p = {**Edicion.nuevo("16:9", "Proyecto"), **p, "id": nid()}
        d = os.path.dirname(r)
        cam = {}  # si los videos están junto al proyecto, se encuentran solos
        for s in p["media"]:
            q = os.path.join(d, os.path.basename(s))
            if not os.path.exists(s) and os.path.exists(q):
                cam[s] = q
        for s, q in cam.items():
            p["media"][q] = {**p["media"].pop(s), "src": q}
        for o in p["clips"] + p["over"] + p["audio"]:
            o["src"] = cam.get(o["src"], o["src"])
        bus.guardar_json(self.ruta(p["id"]), p)
        self.abre(p["id"])

    def nuevo(self, a, rutas=None):
        h = time.localtime()
        p = Edicion.nuevo(a, f"{'Reel' if a == '9:16' else 'Video'} {h.tm_mday} {MESES[h.tm_mon - 1][:3]}")
        bus.guardar_json(self.ruta(p["id"]), p)
        self.abre(p["id"])
        self.mete(rutas) if rutas else self.importa()

    def abre(self, ide):
        p = bus.leer_json(self.ruta(ide), None)
        if not p:
            return falla(self, "PachiCut", "No se pudo abrir el proyecto.")
        if self.e:
            self.cierra()
        self.maq.enciende()
        self.e, self.sel, self.t = Edicion(p), None, 0
        self.H, self.hi = [json.dumps(p)], 0
        usa = {c["src"] for c in p["clips"] + p["over"] + p["audio"]}
        f = 0
        for s, m in p["media"].items():
            m.pop("falta", None)
            if s in usa and not os.path.exists(s):
                m["falta"] = True
                f += 1
        for m in p["media"].values():
            self._ligera(m)
        self.hoja = "medios"
        self.lz.im = None
        self.b_n.setText(p["name"])
        self.pila.setCurrentIndex(1)
        self._formato()
        self._manda()
        self.orden("ve", 0)
        self.li.todo()
        self.prepara()
        self.panel()
        self.botones()
        self.decir("Falta un archivo: usa Cambiar en el clip rayado" if f == 1 else f"Faltan {f} archivos: usa Cambiar en los clips rayados" if f else p["name"], "PachiCut")
        self.setFocus()

    def cierra(self):
        if not self.e:
            return
        self.pausa()
        self.tl.isActive() and self.hecho()
        self.guarda()
        self.graba_fin(False)
        self.e = self.sel = None
        self.maq.cancela("voz")
        self.vozp = None
        self.pila.setCurrentIndex(0)
        self.lista()

    def abrir_ruta(self, r):
        """Desde otras apps: un proyecto, o un video con el que se empieza uno nuevo."""
        rs = [r] if isinstance(r, str) else list(r)
        if rs[0].endswith(".pachicut"):
            return self.abre_archivo(rs[0])
        if self.e:
            return self.mete(rs)
        self.maq.enciende()

        def listo(l):
            m = next((x for x in l if x.get("w")), None)
            self.nuevo("9:16" if m and m["h"] > m["w"] else "16:9", rs)
        self.datos(rs, listo)

    # ------------------------------------------------------------------ editor
    def _editor(self):
        self.b_n = btn("", None, self._nombre, "ghost", "Cambiar el nombre")
        self.b_f = btn("", "recorte", lambda: self.ve("formato"), "sec", "Formato y cuadros por segundo")
        self.b_u, self.b_r = ib("deshacer", "Deshacer (Ctrl+Z)", lambda: self.historial(-1)), ib("rehacer", "Rehacer (Ctrl+Shift+Z)", lambda: self.historial(1))
        self.b_x = pri("Exportar", "baja", lambda: self.ve("exportar"), "Exportar el video (Ctrl+E)")
        cab = H(ib("izq", "Volver a los proyectos", self.cierra), self.b_n, None, self.b_u, self.b_r, self.b_f, self.b_x, g=6)
        self.hs = {}
        tira = V(g=4)
        for k, n, i in HOJAS:
            b = self.hs[k] = Herr(n, i)
            b.clic.connect(lambda k=k: self.ve(k))
            tira.addWidget(b)
        tira.addStretch()
        self.lp = V(g=9, m=(12, 12, 8, 14))
        self.cp = QWidget()
        self.cp.setLayout(self.lp)
        self.cp.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.sp = scroll(self.cp)
        self.izq = caja(H(caja(tira, None, 82), caja(V((self.sp, 1), g=0), "pan"), g=6), None, 424)
        self.lz = Lienzo(self)
        self.lz.talla.connect(lambda w, h: self.orden("talla", w, h))
        self.b_p = ib("play", "Reproducir (espacio)", self.reproduce, "pri", 40)
        self.l_t, self.l_f = lab("0:00.0", "b"), dim("0:00.0")
        self.b_k = ib("rombo", "Fotograma clave (K): anima tamaño, lugar, giro y opacidad", self.llave)
        tr = H((H(self.l_t, lab("/", "dim"), self.l_f, None, g=5), 1), self.b_k, ib("ant", "Ir al principio (Inicio)", lambda: self.ir(0)), self.b_p, ib("sig", "Ir al final (Fin)", lambda: self.ir(self.e.total())), (H(None, ib("full", "Pantalla completa (F11)", self.completa)), 1), g=4)
        self.la = H(g=2)
        self.z = Barra(0, 100, 50, lambda v: self.li.zoom(.002 * 500 ** (v / 100)))
        self.z.setFixedWidth(90)
        self.z.setAccessibleName("Zoom de la línea de tiempo")
        self.b_i = ib("iman", "Imán: pega los cortes entre sí y al ritmo", lambda: setattr(self.li, "pegar", self.b_i.isChecked()), check=True, d=32)
        self.b_i.setChecked(True)
        ac = H(self.la, None, self.b_i, ib("lupa", "Ver todo (Shift+Z)", self.li_todo, d=32), self.z, g=4)
        self.li = Tiempo(self)
        self.li.soltaron.connect(lambda r, t, k: (self.ir(t), self.mete(r, k)))
        return caja(V(cab, (H(self.izq, (V((self.lz, 1), tr, g=6), 1), g=12), 5), ac, (self.li, 3), g=8, m=(14, 12, 14, 8)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.izq.setFixedWidth(424 if self.width() > 900 else 404)

    def _nombre(self):
        n, ok = QInputDialog.getText(self, "PachiCut", "Nombre del proyecto:", text=self.e.p["name"])
        if ok and n.strip():
            self.e.p["name"] = n.strip()
            self.b_n.setText(n.strip())
            self.hecho()

    def _formato(self):
        a, b = map(int, self.e.p["aspect"].split(":"))
        self.b_f.setText(f"{self.e.p['aspect']} · {self.e.p['fps']}")
        for z in (self.lz, self.full):
            if z:
                z.asp = a / b
                z._avisa()
                z.update()

    def li_todo(self):
        self.li.todo()

    def zoom_cambio(self, z):
        self.z.blockSignals(True)
        self.z.setValue(round(math.log(z / .002, 500) * 100))
        self.z.blockSignals(False)
        self.z.update()

    def mini(self, src, ms, im):
        k = (src, round(ms))
        if k in self.minis:
            return self.minis[k]
        if k not in self.mpend and not self.e.p["media"].get(src, {}).get("falta"):
            self.mpend.add(k)
            self.maq.taller("mini", src, round(ms), im)
        return None

    # ------------------------------------------------------------------ motor
    def orden(self, *a):
        self.maq.vista(*a)

    def _manda(self):
        self.tm.stop()
        self.e and self.orden("proyecto", self.e.p)

    def manda(self):
        self.tm.isActive() or self.tm.start()

    def vivo(self, linea=True):
        """Cambio en curso: se ve, pero todavía no entra al historial."""
        self.manda()
        self.lz.update()
        linea and self.li.arma()

    def luego(self):
        self.tl.start()

    def hecho(self):
        self.tl.stop()
        if not self.e:
            return
        s = json.dumps(self.e.p)
        if s != self.H[self.hi]:
            self.H = self.H[:self.hi + 1][-79:] + [s]
            self.hi = len(self.H) - 1
        self.t = min(self.t, self.e.total())
        self._manda()
        self.li.arma()
        self.lz.update()
        self.prepara()
        self.botones()
        self.tg.start()

    def cambia(self, f=None, panel=True):
        r = f() if f else None
        self.hecho()
        panel and self.panel()
        return r

    def historial(self, d):
        self.tl.isActive() and self.hecho()
        n = self.hi + d
        if not 0 <= n < len(self.H):
            return
        self.pausa()
        self.hi = n
        self.e = Edicion(json.loads(self.H[n]))
        if not self.e.busca(self.sel):
            self.sel = None
        self._formato()
        self.hecho()
        self.ir(self.t)
        self.panel()

    def guarda(self):
        self.tg.stop()
        if not self.e:
            return
        p = self.e.p
        p["dur"] = self.e.total()
        try:
            bus.guardar_json(self.ruta(p["id"]), p)
        except OSError as x:
            return self.decir(f"No se pudo guardar el proyecto: {x}")
        bus.reciente("pachicut", p["name"], "abre", p["id"])
        c = (p["clips"] or p["over"] or [None])[0]
        if c:
            im = c.get("kind") == "image"
            ms = 0 if im else round((c["in"] + min(1000, dur_c(c) / 2)) / 500) * 500
            k = (c["src"], ms)
            if self.cara != (p["id"], k):
                pm = self.mini(*k, im)
                if pm:
                    pm.save(self.ruta(p["id"], "jpg"), "JPG", 88)
                    self.cara = (p["id"], k)
                else:
                    self.cara = ("espera", k)

    def prepara(self):
        """Pide al taller el sonido que falta: ondas y velocidades."""
        m = self.e.p["media"]
        for k in ("clip", "over", "audio"):
            for o in self.e.lista(k):
                q = m.get(o["src"], {})
                if o.get("kind") == "image" or q.get("falta") or q.get("sound") is False:
                    continue
                if o["src"] not in self.listos:
                    self.listos.add(o["src"])
                    self.maq.taller("onda", o["src"])
                if (o.get("speed") or 1) != 1 and o.get("pitch") is not False:
                    s = Sonido(o, 0).clave
                    if s not in self.listos:
                        self.listos.add(s)
                        self.maq.taller("estira", o)

    def _ligera(self, m):
        if self.conf["ligera"] and m.get("kind") == "video" and not m.get("falta") and (max(m.get("w", 0), m.get("h", 0)) > 1920 or m.get("fps", 0) > 61):
            self.maq.ligera(m["src"])

    def botones(self):
        if not self.e:
            return
        self.b_u.setEnabled(self.hi > 0)
        self.b_r.setEnabled(self.hi < len(self.H) - 1)
        self.relojes()
        vaciar(self.la)
        o = self.e.busca(self.sel)
        k = self.sel[0] if o else None
        n = self.width()
        p = lambda i, t, f, c=None: self.la.addWidget(ib(i, t, f, d=32, color=c))
        d = btn("Dividir", "tijera", self.dividir, "sec", "Dividir aquí (S). Con Mayús+S se dividen todas las pistas")
        self.la.addWidget(d)
        p("cini", "Quitar lo de antes (Q)", lambda: self.recorta("l"))
        p("cfin", "Quitar lo de después (W)", lambda: self.recorta("r"))
        if not o:
            return self.la.addWidget(dim("  Elige un clip para ajustarlo" if n > 900 else ""))
        p("basura", "Borrar (Supr)", self.borra, "danger")
        if k != "sub":
            p("copiar", "Duplicar (Ctrl+D)", self.duplica)
        if k in ("clip", "over"):
            self.la.addWidget(sep_v())
            if o.get("kind") != "image":
                p("hielo", "Congelar este cuadro dos segundos", self.congela)
                p("musica", "Sacar el sonido a su propia pista", self.extrae)
            p("rep", "Cambiar por otro archivo, con los mismos ajustes", self.cambia_src)
            p("sube" if k == "clip" else "baja", "Pasar a una capa encima del video" if k == "clip" else "Pasar a la pista principal", self.a_capa if k == "clip" else self.a_principal)
        if k == "audio":
            self.la.addWidget(sep_v())
            p("rayo", "Quitar las marcas de ritmo" if o.get("beats") else "Marcar el ritmo: los cortes se pegan a los golpes", self.ritmo, "warm" if o.get("beats") else None)

    def relojes(self):
        if not self.e:
            return
        self.l_t.setText(fmt(self.t))
        self.l_f.setText(fmt(self.e.total()))
        self.b_p.icono("pausa" if self.toca else "play", "Pausar (espacio)" if self.toca else "Reproducir (espacio)")
        o, on = self.e.busca(self.sel), False
        if o and self.sel[0] in ("clip", "over"):
            d = self.t - self.e.inicio(self.sel[0], o)
            on = any(abs(q["t"] - d) < 60 for q in o.get("keys") or [])
        if self.b_k._col != ("warm" if on else None):
            self.b_k._col = "warm" if on else None
            self.b_k._pintar_icono()

    def ir(self, t, arr=False):
        if not self.e:
            return
        self.t = lim(t, 0, self.e.total())
        self.orden("ve", self.t)
        self.relojes()
        self.lz.update()
        self.li.viewport().update() if arr else self.li.sigue()
        self.ta.start()

    def reproduce(self, hasta=None):
        if self.toca:
            return self.pausa()
        if not self.e or not self.e.total():
            return
        if self.t >= self.e.total() - 50:
            self.ir(0)
        self.tm.isActive() and self._manda()
        self.toca = True
        self.orden("toca", *([hasta] if hasta else []))
        self.relojes()
        self.lz.update()
        bus.suena(dict(app="pachicut", titulo=self.e.p["name"], artista="PachiCut", pixmap=None, pausa=self.reproduce, parar=self.pausa, estado=lambda: (self.t, self.e.total() if self.e else 0, self.toca)))

    def pausa(self):
        if self.toca:
            self.toca = False
            self.orden("pausa")
            self.orden("ve", self.t)
            self.relojes()
            self.lz.update()
            self.ta.start()

    def _cuadro(self):
        im, pos, toca = self.maq.imagen()
        if not im or not self.e:
            return
        for z in (self.lz, self.full):
            if z:
                z.im = im
                z.update()
        if toca and self.toca:
            self.t = min(pos, self.e.total())
            self.l_t.setText(fmt(self.t))
            self.li.sigue()
            if self.hoja == "subs":
                self._marca_sub()

    def _ev(self, j):
        f = getattr(self, "ev_" + j["ev"], None)
        f and f(j)

    def ev_listo(self, j):
        self.gpu = j["gpu"]
        for z in (self.lz, self.full):
            z and z._avisa()

    def ev_motor(self, j):
        self.toca = False
        self.relojes()
        if j["ok"]:
            self._manda()
            self.orden("ve", self.t)
            self.lz._avisa()
        else:
            self.decir(f"La vista previa no pudo arrancar: {j['t'] or 'revisa el controlador de video'}")

    def ev_fin(self, j):
        if self.toca:
            self.toca = False
            self.t = min(j["pos"], self.e.total()) if self.e else 0
            self.relojes()
            self.lz.update()
            self.li.sigue()
            self.ta.start()

    def ev_falla(self, j):
        self.mues.clear()
        self.decir(f"{ {'dibujo': 'No se pudo mostrar un cuadro', 'o_mini': 'Un archivo no se puede leer'}.get(j['que'], 'Algo falló')}: {j['t'][:150]}")

    def ev_mini(self, j):
        k = (j["src"], j["ms"])
        self.mpend.discard(k)
        pm = QPixmap(j["r"]) if j["r"] else None
        self.minis.pon(k, pm)
        if self.cara == ("espera", k) and self.e:
            self.cara = None
            self.tg.start()
        self.li.viewport().update()
        for w in getattr(self, "_mm", {}).get(j["src"], []):
            try:
                w.pm = w.pm or pm
                w.update()
            except RuntimeError:
                pass

    def ev_onda(self, j):
        self.li.pk.pop(j["src"], None)
        self.li.viewport().update()
        self.orden("refresca")

    def ev_ligera(self, j):
        n = os.path.basename(j["src"])
        if j["p"] == 100:
            self.orden("suelta")
            self.decir(f"Copia ligera de {n} lista")
        elif j["p"] >= 0:
            self.decir(f"Preparando una copia ligera de {n} para editar con fluidez · {j['p']} %")

    def datos(self, rs, fn):
        self.nm += 1
        self.pend[self.nm] = fn
        self.maq.taller("datos", self.nm, [str(r) for r in rs])

    def ev_datos(self, j):
        f = self.pend.pop(j["id"], None)
        f and f(j["items"])

    def ev_muestras(self, j):
        for w, im in zip(self.mues.pop(j["id"], []), j["im"]):
            try:
                w.pon(im)
            except RuntimeError:
                pass

    def muestra(self, pares):
        """pares: (opción, proyecto chico, momento en ms)."""
        self.nm += 1
        self.mues = {self.nm: [x[0] for x in pares]}
        self.orden("muestras", self.nm, [[p, t] for _, p, t in pares])

    def chico(self, clips, **k):
        p = self.e.p
        return dict(v=1, id="m", name="", aspect=p["aspect"], res=180, fps=30, bg=p["bg"], clips=clips, over=[], texts=[], fx=[], audio=[], subs=None, tr={}, media={}, **k) if "fx" not in k else {**self.chico(clips), **k}

    # ------------------------------------------------------------------ acciones
    def elige(self, s):
        if s == self.sel:
            return
        self.tl.isActive() and self.hecho()
        self.sel, self.tr = s, None
        if s:
            self.hoja = "subs" if s[0] == "sub" else "sel"
        elif self.hoja in ("sel", "trans"):
            self.hoja = "medios"
        self.botones()
        self.panel()
        self.li.viewport().update()
        self.lz.update()

    def ve(self, h):
        """Abre una hoja de herramientas."""
        self.tl.isActive() and self.hecho()
        self.pausa()
        self.hoja, self.tr = h, None
        if h != "sel" and self.sel:
            if not (h == "subs" and self.sel[0] == "sub"):
                self.sel = None
            self.botones()
            self.li.viewport().update()
            self.lz.update()
        self.panel()

    def abre_ajustes(self):
        if self.sel:
            self.hoja = "subs" if self.sel[0] == "sub" else "sel"
            self.panel()
            t = self.cp.findChild(QPlainTextEdit)
            t and (t.setFocus(), t.selectAll())

    def ve_trans(self, i):
        self.tl.isActive() and self.hecho()
        self.sel, self.hoja, self.tr = None, "trans", self.e.p["clips"][i]["id"]
        self.botones()
        self.panel()
        self.li.viewport().update()

    def apaga(self, p):
        t = self.e.p["tr"]
        self.cambia(lambda: t.pop(p) if t.get(p) else t.update({p: 1}))

    def _dentro(self):
        """Lo elegido si la línea está encima; si no, el clip principal."""
        o = self.e.busca(self.sel)
        if o:
            s = self.e.inicio(self.sel[0], o)
            if s + 50 < self.t < s + largo(self.sel[0], o) - 50:
                return self.sel[0], o
        i = self.e.clip_en(self.t)
        return ("clip", self.e.p["clips"][i]) if i >= 0 else (None, None)

    def dividir(self):
        self.pausa()
        k, o = self._dentro()
        if not o:
            return self.decir("Pon la línea blanca sobre un clip")
        r = []
        f = lambda: r.append(self.e.parte(k, o, self.t))
        self.e.con_ancla(f) if k == "clip" else f()
        if not r[0]:
            return self.decir("Muy cerca de la orilla")
        self.sel = (k, r[0]["id"])
        self.cambia()

    def dividir_todo(self):
        self.pausa()
        n, t = [], self.t

        def f():
            i = self.e.clip_en(t)
            if i >= 0 and self.e.parte("clip", self.e.p["clips"][i], t):
                n.append(1)
        self.e.con_ancla(f)
        for k in ("over", "text", "fx", "audio", "sub"):
            for o in list(self.e.lista(k)):
                if o["start"] + 50 < t < o["start"] + largo(k, o) - 50 and self.e.parte(k, o, t):
                    n.append(1)
        self.cambia() if n else self.decir("No hay nada que cortar aquí")

    def recorta(self, lado):
        self.pausa()
        k, o = self._dentro()
        if not o or not self.e.recorta(k, o, lado, self.t):
            return self.decir("Pon la línea blanca dentro del clip")
        self.hecho()
        s = self.e.inicio(k, o)
        self.ir(s if lado == "l" else s + largo(k, o) - 1)
        self.panel()

    def borra(self):
        o = self.e.busca(self.sel)
        if o:
            self.pausa()
            self.e.quita(self.sel[0], o)
            self.sel = None
            self.hoja = "medios" if self.hoja == "sel" else self.hoja
            self.cambia()
            self.ir(self.t)

    def duplica(self):
        o = self.e.busca(self.sel)
        if o and self.sel[0] != "sub":
            b = self.e.duplica(self.sel[0], o)
            self.sel = (self.sel[0], b["id"])
            self.cambia()
            self.ir(self.e.inicio(self.sel[0], b) + 1)

    def llave(self):
        o = self.e.busca(self.sel)
        if not o or self.sel[0] not in ("clip", "over"):
            return self.decir("Elige un clip para animarlo con fotogramas clave")
        if not self.e.llave(self.sel[0], o, self.t):
            return self.decir("Pon la línea blanca sobre el clip")
        self.cambia()
        self.decir("Fotograma clave puesto: avanza y cambia el encuadre para animar" if len(o["keys"]) == 1 else f"{len(o['keys'])} fotogramas clave")

    def congela(self):
        o = self.e.busca(self.sel)
        f = o["in"] + (self.t - self.e.inicio(self.sel[0], o)) * (o.get("speed") or 1)
        if not o["in"] <= f <= o["out"]:
            return self.decir("Pon la línea blanca sobre el clip")
        self.decir("Guardando el cuadro…")
        self.maq.taller("congela", o["src"], f, o["id"])

    def ev_congelo(self, j):
        m, e = j["item"], self.e
        if not e or not m or m.get("error"):
            return self.decir("No se pudo congelar el cuadro")
        e.p["media"][m["src"]] = m
        i = next((i for i, c in enumerate(e.p["clips"]) if c["id"] == j["id"]), -1)
        c = e.clip_de(m)
        if i < 0:
            c.update(start=self.t, s=.5, x=0, y=0, lane=e.carril("over", self.t, 3000))
            e.p["over"].append(c)
        else:
            o = e.p["clips"][i]

            def f():
                b = e.parte("clip", o, self.t)
                c["out"] = 2000
                for k in ("fit", "s", "x", "y", "r", "q", "fh", "crop", "color"):
                    if k in o:
                        c[k] = cl(o[k])
                n = i + 1 if b or self.t - e.inicios()[i] >= dur_c(o) / 2 else i
                e.p["clips"].insert(n, c)
            e.con_ancla(f)
        self.cambia()
        self.decir("Cuadro congelado por 2 segundos")

    def extrae(self):
        k, o = self.sel[0], self.e.busca(self.sel)
        if self.e.p["media"].get(o["src"], {}).get("sound") is False:
            return self.decir("Este clip no tiene sonido")
        s = self.e.inicio(k, o)
        a = {"id": nid(), "src": o["src"], "name": "Sonido de " + o["name"], "start": s, "voz": True, "vk": cl(o.get("vk") or []), **{c: o[c] for c in ("in", "out", "speed", "pitch", "vol", "fin", "fout", "eq") if c in o}}
        a["lane"] = self.e.carril("audio", s, dur_c(a))
        self.e.p["audio"].append(a)
        o["mute"] = True
        self.sel = ("audio", a["id"])
        self.cambia()
        self.decir("El sonido ahora está en su propia pista")

    def a_capa(self):
        e, o = self.e, self.e.busca(self.sel)
        C = e.p["clips"]
        if len(C) < 2:
            return self.decir("Deja al menos un clip en la pista principal")
        t = e.inicio("clip", o)
        e.con_ancla(lambda: C.remove(o), True)
        o.pop("tr", None)
        C[-1].pop("tr", None)
        e.inicios()
        o.update(start=min(t, max(0, e.fin - 500)), s=.45, x=.24, y=-.24, keys=[])
        o.pop("fit", None)
        o["lane"] = e.carril("over", o["start"], dur_c(o))
        e.p["over"].append(o)
        self.sel = ("over", o["id"])
        self.cambia()

    def a_principal(self):
        e, o = self.e, self.e.busca(self.sel)
        C, s = e.p["clips"], e.inicios()
        e.p["over"].remove(o)
        i = next((n for n, c in enumerate(C) if s[n] + dur_c(c) / 2 > o["start"]), len(C))
        e.con_ancla(lambda: C.insert(i, o))
        o.update(s=1, x=0, y=0, r=0, keys=[], fit="fit")
        o.pop("start", 0), o.pop("lane", 0)
        e.compacta("over")
        self.sel = ("clip", o["id"])
        self.cambia()

    def cambia_src(self):
        k, o = self.sel[0], self.e.busca(self.sel)
        r = abrir_archivos(self, "Cambiar por…", os.path.dirname(o["src"]) if os.path.isdir(os.path.dirname(o["src"])) else video_dir(), f"Videos y fotos ({filtro(VID, FOTO)})", False)

        def listo(l):
            m = l[0]
            if m.get("error") or m["kind"] == "audio":
                return falla(self, "PachiCut", m.get("error") or "Elige un video o una foto.")
            self.e.p["media"][m["src"]] = m
            L, v = dur_c(o), o.get("speed") or 1

            def f():
                o.update(src=m["src"], name=m["name"], kind=m["kind"])
                if m["kind"] == "image":
                    o.update({"in": 0, "out": L, "speed": 1})
                elif o["in"] + L * v > m["dur"]:
                    o.update({"in": 0, "out": min(m["dur"], L * v)})
                else:
                    o["out"] = o["in"] + L * v
            self.e.con_ancla(f) if k == "clip" else f()
            self.cambia()
            self._ligera(m)
        r and self.datos([r], listo)

    def ritmo(self):
        o = self.e.busca(self.sel)
        if o.get("beats"):
            self.cambia(lambda: o.pop("beats"))
            return self.decir("Marcas quitadas")
        self.decir("Buscando el ritmo…")
        self.maq.taller("ritmo", o["src"])

    def ev_ritmo(self, j):
        if not self.e:
            return
        if not j["b"]:
            return self.decir("No encontré un ritmo claro")
        for o in self.e.p["audio"]:
            if o["src"] == j["src"]:
                o["beats"] = j["b"]
        self.cambia()
        self.decir("Listo: los cortes se pegan a los golpes")

    def ev_nivel(self, j):
        o = self.e and next((x for k in ("clip", "over", "audio") for x in self.e.lista(k) if x["id"] == j["id"]), None)
        if o:
            o["vol"] = j["v"]
            self.cambia()
            self.decir(f"Volumen parejo: {j['v']} %")

    def menu_de(self, k, o, g):
        """Menú del clic derecho."""
        l = [("Ajustes", "ajustes", self.abre_ajustes), ("Dividir aquí", "tijera", self.dividir, None, "S"), ("Quitar lo de antes", "cini", lambda: self.recorta("l"), None, "Q"), ("Quitar lo de después", "cfin", lambda: self.recorta("r"), None, "W"), None]
        if k in ("clip", "over"):
            if o.get("kind") != "image":
                l += [("Congelar este cuadro", "hielo", self.congela), ("Sacar el sonido", "musica", self.extrae), ("Silenciar", "vol", lambda: self.cambia(lambda: o.update(mute=not o.get("mute"))), bool(o.get("mute")))]
            l += [("Cambiar por otro archivo…", "rep", self.cambia_src), ("Pasar a una capa", "sube", self.a_capa) if k == "clip" else ("Pasar a la pista principal", "baja", self.a_principal), ("Mostrar en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", o["src"])), None]
        if k == "audio":
            l += [("Marcar el ritmo", "rayo", self.ritmo, bool(o.get("beats"))), ("Es narración", "grabadora", lambda: self.cambia(lambda: o.update(voz=not o.get("voz"))), bool(o.get("voz"))), ("Silenciar", "vol", lambda: self.cambia(lambda: o.update(mute=not o.get("mute"))), bool(o.get("mute"))), None]
        if k != "sub":
            l.append(("Duplicar", "copiar", self.duplica, None, "Ctrl+D"))
        menu(self, *l, ("Borrar", "basura", self.borra, None, "Del")).exec(g)

    # ------------------------------------------------------------------ importar
    def importa(self, donde="clip"):
        self.pausa()
        t = {"clip": ("Agregar videos, fotos o música", f"Videos, fotos y sonido ({filtro(VID, FOTO, SON)})"), "over": ("Agregar encima del video", f"Videos y fotos ({filtro(VID, FOTO)})"), "audio": ("Agregar música o sonido", f"Sonido y videos ({filtro(SON, VID)})")}[donde]
        m = list(self.e.p["media"])
        c = os.path.dirname(m[-1]) if m and os.path.isdir(os.path.dirname(m[-1])) and "/PachiMicroOS/" not in m[-1] else video_dir()
        r = abrir_archivos(self, t[0], c, t[1] + ";;Todos (*)")
        r and self.mete(r, donde)

    def mete(self, rs, donde="clip"):
        self.decir("Leyendo los archivos…")
        self.datos(rs, lambda l: self.e and self.agrega(l, donde))

    def agrega(self, l, donde="clip"):
        mal = [x for x in l if x.get("error")]
        l = [x for x in l if not x.get("error")]
        e, M = self.e, self.e.p["media"]
        for m in l:
            M[m["src"]] = m
        so = [m for m in l if m["kind"] == "audio" or donde == "audio" and m.get("sound")]
        im = [m for m in l if m not in so and m["kind"] != "audio"]
        vacio = not e.p["clips"]
        if im and donde == "over":
            t = self.t
            for m in im:
                c = e.clip_de(m)
                c.pop("fit")
                c.update(start=t, s=.5, x=0, y=0, lane=e.carril("over", t, dur_c(c)))
                e.p["over"].append(c)
                self.sel = ("over", c["id"])
                t += dur_c(c)
        elif im:
            i, s, C = e.clip_en(self.t), e.inicios(), e.p["clips"]
            i = len(C) if i < 0 or self.t >= e.fin - 60 else i + 1 if self.t - s[i] > dur_c(C[i]) / 2 else i
            e.con_ancla(lambda: C.__setitem__(slice(i, i), [e.clip_de(m) for m in im]))
        if so:
            self._sonidos(so)
        for m in im:
            self._ligera(m)
        self.hecho()
        if so or donde == "over":
            self.hoja = "sel"
            self.botones()
        self.panel()
        self.ir(self.t)
        vacio and self.li.todo()
        self.decir(mal[0]["error"] if mal else f"{len(l)} archivo{'s' * (len(l) != 1)} en el proyecto")

    def _sonidos(self, l):
        e, t = self.e, self.t
        for m in l:
            o = dict(id=nid(), src=m["src"], name=m["name"], out=m["dur"], start=t, speed=1, vol=100 if m["kind"] == "video" else 80)
            o["in"], f = 0, e.total()
            if e.p["clips"] and t < f - 500 and t + m["dur"] > f and m["dur"] > 8000:  # la música termina con el video
                o.update(out=f - t, fout=1500)
            o["lane"] = e.carril("audio", t, dur_c(o))
            e.p["audio"].append(o)
            self.sel = ("audio", o["id"])
            t += dur_c(o)

    def dragEnterEvent(self, e):
        e.mimeData().hasUrls() and e.acceptProposedAction()

    def dropEvent(self, e):
        rs = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if rs:
            self.mete(rs) if self.e else self.abrir_ruta(rs)
            e.acceptProposedAction()

    # ------------------------------------------------------------------ panel
    def panel(self):
        if not self.e:
            return
        if self.hoja == "sel" and not self.e.busca(self.sel):
            self.hoja = "medios"
        y = self.sp.verticalScrollBar().value()
        mismo = getattr(self, "_hoja", None) == (self.hoja, self.sel, self.tr)
        self._hoja = (self.hoja, self.sel, self.tr)
        self._act, self._mm = None, {}
        for k, b in self.hs.items():
            b.marca(k == self.hoja)
        self.cp.setUpdatesEnabled(False)
        vaciar(self.lp)
        getattr(self, "h_" + self.hoja)()
        self.lp.addStretch()
        self.cp.setUpdatesEnabled(True)
        QTimer.singleShot(0, lambda: self.sp.verticalScrollBar().setValue(y if mismo else 0))

    def pon(self, *cs):
        for c in cs:
            self.lp.addLayout(c) if not isinstance(c, QWidget) else self.lp.addWidget(c)

    def _sincroniza(self):
        """La línea se movió: los controles muestran el valor de este momento."""
        if self.e and not self.toca:
            self._act and self._act()
            self.hoja == "subs" and self._marca_sub()

    def aj(self, n, lo, hi, v, f, fmt_="{:.0f}", div=1, centro=None, d=0, linea=False, ancho=88):
        """Deslizador que cambia el proyecto en vivo."""
        def c(x):
            f(x)
            self.vivo(linea)
            self.luego()
        a = Ajuste(n, lo, hi, v, c, fmt_, div, lo < 0 if centro is None else centro, ancho, 50)
        a.s._ini = round(d * div)
        return a

    def op(self, l, v, f, llena=True):
        """Opciones segmentadas: l es [(valor, texto)]."""
        i = next((i for i, (k, _) in enumerate(l) if k == v), 0)
        return Seg([t for _, t in l], lambda i: f(l[i][0]), i, llena)

    def rej(self, cs, n=3):
        r = Rejilla(84 if n == 3 else 62, 8, n)
        r.poner(cs)
        return r

    def pestañas(self, k, l):
        """Pestañas con icono; devuelve la elegida."""
        v = self.sub.get(k, l[0][0])
        v = v if any(x[0] == v for x in l) else l[0][0]
        f = H(g=2)
        for i, n, ic in l:
            b = Herr(n, ic)
            b.marca(i == v)
            b.clic.connect(lambda i=i: (self.sub.update({k: i}), self.panel()))
            f.addWidget(b, len(n) + 2)
        self.pon(f, Linea())
        return v

    def chips(self, k, l):
        v = self.sub.get(k, 0)
        v = v if v < len(l) else 0
        bs = []
        for i, n in enumerate(l):
            b = btn(n, None, lambda i=i: (self.sub.update({k: i}), self.panel()), "pri" if i == v else "sec")
            b.setStyleSheet("padding: 4px 2px;")
            bs.append(b)
        self.pon(self.rej(bs))
        return v

    # ---------------------------------------- medios y sonido
    def h_medios(self):
        self.pon(h2("Medios"), pri("Agregar videos, fotos o música", "mas", self.importa, "También puedes arrastrarlos a la línea de tiempo (Ctrl+I)"), btn("Agregar encima del video", "capas", lambda: self.importa("over"), tip="Logotipos, cámara en cámara, fotos…"))
        cs = []
        for m in self.e.p["media"].values():
            if m["kind"] == "audio" and "/PachiMicroOS/assets/" in m["src"]:
                continue
            o = Opcion(m["name"], "musica" if m["kind"] == "audio" else "video", False, 56)
            o.setToolTip(f"{m['name']}\n{'Falta el archivo' if m.get('falta') else m['src']}\n" + (f"{m['w']} × {m['h']}" if m.get("w") else "") + (f" · {fmt(m['dur'], 0)}" if m.get("dur") else "") + (" · HDR" if m.get("hdr") else ""))
            if m["kind"] != "audio" and not m.get("falta"):
                im = m["kind"] == "image"
                ms = 0 if im else round(min(1000, m["dur"] / 2) / 500) * 500
                o.pm = self.mini(m["src"], ms, im)
                self._mm.setdefault(m["src"], []).append(o)
            o.clic.connect(lambda m=m: self.agrega([m]))
            o.contextMenuEvent = lambda e, m=m: menu(self, ("Poner aquí", "mas", lambda: self.agrega([m])), *([("Poner encima del video", "capas", lambda: self.agrega([m], "over"))] if m["kind"] != "audio" else []), *([("Poner sólo su sonido", "musica", lambda: self.agrega([m], "audio"))] if m["kind"] == "video" and m.get("sound") else []), ("Mostrar en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", m["src"]))).exec(e.globalPos())
            cs.append(o)
        if cs:
            self.pon(nota("Un clic lo pone donde está la línea blanca"), self.rej(cs))
        else:
            self.pon(nota("Arrastra aquí tus archivos desde la app Archivos o desde tu escritorio. Los originales nunca se modifican."))

    def h_musica(self):
        self.pon(h2("Música y sonido"), pri("Importar música o sonido", "mas", lambda: self.importa("audio")), nota("Si eliges un video, se usa sólo su sonido."), Linea(), lab("Grabar mi voz", "b"))
        g = self.grab
        self.l_g = lab("0:00.0", "grande")
        self.l_g.setAlignment(Qt.AlignCenter)
        self.b_g = btn("Detener" if g and g["on"] else "Grabar", "stop" if g and g["on"] else "grabadora", self.graba, "rec")
        self.n_g = Barra(0, 100, 0)
        self.n_g.setEnabled(False)
        self.pon(H(self.b_g, (self.l_g, 1)), sw("Reproducir mientras grabo", self.conf["voz_v"], lambda v: self.ajusta("voz_v", v), "Con audífonos, para que no se cuele el sonido")[0], Linea(), lab("Efectos de sonido", "b"))
        cs = []
        for s in SONIDOS:
            o = Opcion(s, "vol", False, 40)
            o.clic.connect(lambda s=s: self.mete([str(resource("assets", "pachicut", "snd", s + ".m4a"))], "audio"))
            cs.append(o)
        self.pon(self.rej(cs))

    def graba(self):
        if self.grab:
            return self.graba_fin()
        self.grab = dict(on=False, t=self.t)
        self.b_g.setEnabled(False)
        self.maq.taller("graba", True)

    def graba_fin(self, queda=True):
        if self.grab:
            self.grab["queda"] = queda
            self.pausa()
            self.maq.taller("graba", False)

    def ev_grabando(self, j):
        g = self.grab
        g.update(on=True, t=self.t, t0=time.monotonic())
        self.conf["voz_v"] and self.t < self.e.total() - 200 and self.reproduce()
        self.hoja == "musica" and self.panel()

    def ev_nivelmic(self, j):
        if self.grab and self.grab["on"] and self.hoja == "musica":
            self.l_g.setText(fmt((time.monotonic() - self.grab["t0"]) * 1000))
            theme_ = theme.current()
            self.l_g.setStyleSheet(f"color: {theme_['danger'] if j['v'] > .97 else theme_['ac'] if j['v'] > .03 else theme_['dim']};")

    def ev_grabo(self, j):
        g, self.grab, m = self.grab, None, j["item"]
        if j.get("t"):
            self.hoja == "musica" and self.panel()
            return falla(self, "Grabar mi voz", j["t"])
        if self.e and g and g.get("queda", True) and m and not m.get("error") and m["dur"] > 200:
            self.e.p["media"][m["src"]] = m
            o = dict(id=nid(), src=m["src"], name="Narración", out=m["dur"], start=g["t"], speed=1, vol=100, voz=True, eq=1, lane=self.e.carril("audio", g["t"], m["dur"]))
            o["in"] = 0
            self.e.p["audio"].append(o)
            self.sel, self.hoja = ("audio", o["id"]), "sel"
            self.hecho()
            self.ir(g["t"])
            self.maq.taller("nivel", m["src"], 0, m["dur"], o["id"])
        self.panel()

    # ---------------------------------------- texto
    def nuevo_texto(self, **k):
        e = self.e
        o = {**dict(id=nid(), text="Tu texto", start=self.t, end=self.t + 3000, font="Montserrat.ttf", size=60, color="#ffffff", x=0, y=0, shadow=40, ai=1, ao=1), **k}
        o["lane"] = e.carril("text", o["start"], 3000)
        e.p["texts"].append(o)
        self.hecho()
        self.elige(("text", o["id"]))
        self.ir(self.t + 500)
        self.abre_ajustes()

    def h_texto(self):
        self.pon(h2("Texto"), pri("Agregar texto", "mas", self.nuevo_texto), nota("O empieza con uno ya armado:"))
        pl = [("Título", dict(font="Anton-Regular.ttf", size=96, up=True, ai=4)), ("Rótulo", dict(font="Barlow-Bold.ttf", size=46, x=-.26, y=.34, al=0, bg="#cc101214", shadow=0, ai=5, ao=5, mw=44)), ("Cita", dict(font="LibreCaslonText-Italic.ttf", size=58, mw=70, ai=1)), ("Máquina", dict(font="SpecialElite-Regular.ttf", size=52, ai=6)), ("Contorno", dict(font="Montserrat.ttf", size=84, stroke="#101214", sw=8, color="#ffe14d", shadow=0, ai=7)), ("A mano", dict(font="Caveat.ttf", size=92, ai=2))]
        cs, pr = [], []
        i = self.e.clip_en(self.t)
        for n, k in pl:
            o = Opcion(n, "texto", False, 54)
            o.clic.connect(lambda k=k: self.nuevo_texto(**k))
            cs.append(o)
            c = [{**cl(self.e.p["clips"][i]), "tr": None, "keys": []}] if i >= 0 else []
            x = dict(id="t", text="Tu texto", start=0, end=3000, color="#ffffff", x=0, y=0, shadow=40, font="", size=60)
            pr.append((o, {**self.chico(c), "over": [] if c else [], "texts": [{**x, **k, "size": k["size"] * 1.5, "ai": 0, "ao": 0, "x": 0, "y": 0, "al": 1, "mw": 100}]}, 500))
        self.pon(self.rej(cs))
        if i >= 0:
            self.muestra(pr)

    def _texto(self, o, s, n):
        """Hojas de texto. s es donde se guarda el estilo (el propio texto, o el de todos los subtítulos)."""
        def p(k, v, linea=False, panel=False):
            s[k] = v
            self.cambia(panel=panel)
        g = s.get
        v = lambda k, d: d if g(k) is None else g(k)
        pon = lambda k, f=lambda x: x: (lambda x: s.__setitem__(k, f(x)))
        if n == "texto":
            t = QPlainTextEdit(o["text"])
            t.setFixedHeight(88)
            t.setTabChangesFocus(True)
            t.setAccessibleName("Texto")

            def cam():
                o["text"] = t.toPlainText()
                self.vivo()
                self.luego()
            t.textChanged.connect(cam)
            self.pon(t, self.op([(0, "Izquierda"), (1, "Centro"), (2, "Derecha")], v("al", 1), lambda x: p("al", x)), sw("Todo en mayúsculas", v("up", False), lambda x: p("up", x))[0], nota("Arrastra el texto en la vista previa para moverlo. Las esquinas cambian su tamaño y el punto de arriba lo gira."))
        elif n == "letra":
            cs = []
            own = [(x.name, x.stem) for x in sorted(Path(carpeta("tipos")).glob("*")) if x.suffix.lower() in (".ttf", ".otf")]
            for a, t in FUENTES + own:
                w = Letra(t, a, v("font", "Barlow-Bold.ttf") == a)
                w.clic.connect(lambda a=a: p("font", a, panel=True))
                cs.append(w)
            self.pon(self.rej(cs, 4), self.aj("Tamaño", 12, 200, v("size", 54), pon("size", round), d=54), self.aj("Espacio", -10, 60, v("ls", 0), pon("ls", round)), btn("Usar mi tipografía…", "mas", lambda: self._trae("tipos", "Tipografías (*.ttf *.otf *.TTF *.OTF)", lambda a: p("font", a, panel=True))))
        elif n == "color":
            bg = g("bg") or ""
            al = lambda: f"#{round(v('bo', 80) * 2.55):02x}"
            self.pon(lab("Letra", "b"), Muestras(v("color", "#ffffff"), lambda c: p("color", c)), lab("Fondo", "b"), Muestras("#" + bg[-6:] if bg else "", lambda c: p("bg", c and al() + c[1:]), True),
                     self.aj("Fondo opaco", 10, 100, v("bo", 80), lambda x: s.update(bo=round(x), **({"bg": f"#{round(x * 2.55):02x}" + s["bg"][-6:]} if s.get("bg") else {})), d=80), lab("Contorno", "b"), Muestras(g("stroke"), lambda c: p("stroke", c), True), self.aj("Grosor", 1, 24, v("sw", 6), pon("sw", round), d=6), self.aj("Sombra", 0, 100, v("shadow", 40), pon("shadow", round), d=40))
        elif n == "lugar":
            self.pon(self.op([(-.38, "Arriba"), (0, "Centro"), (.36, "Abajo")], g("y") if g("y") in (-.38, .36) else 0, lambda y: (s.update(y=y, x=0), self.cambia())),
                     self.aj("Horizontal", -60, 60, v("x", 0) * 100, pon("x", lambda x: x / 100)), self.aj("Vertical", -60, 60, v("y", 0) * 100, pon("y", lambda x: x / 100)), self.aj("Giro", -180, 180, v("r", 0), pon("r"), "{:.0f}°"), self.aj("Ancho", 20, 100, v("mw", 88), pon("mw", round), "{:.0f} %", d=88))
        elif n == "anima":
            for k, t in (("ai", "Cómo entra"), ("ao", "Cómo sale")):
                cs = []
                for i, a in ANIMA:
                    if k == "ao" and i == 6:
                        continue
                    w = Opcion(a, ["menos", "ojo", "sube", "baja", "full", "der", "lapiz", "abajo"][i], (g(k) or 0) == i, 38)

                    def f(k=k, i=i):
                        p(k, i, panel=True)
                        if i:
                            self.ir(o["start"] if k == "ai" else max(o["start"], o["end"] - 900))
                            self.reproduce(min(o["end"], o["start"] + 1200) if k == "ai" else o["end"])
                    w.clic.connect(f)
                    cs.append(w)
                self.pon(lab(t, "b"), self.rej(cs, 4))

    def _trae(self, d, fil, fn):
        r = abrir_archivos(self, "Importar", Path.home(), fil, False)
        if r:
            n = os.path.basename(r)
            try:
                shutil.copy(r, os.path.join(carpeta(d), n))
            except (OSError, shutil.SameFileError) as x:
                return falla(self, "Importar", x)
            d == "luts" and self.orden("olvida", n)
            fn(n)

    # ---------------------------------------- lo elegido
    def h_sel(self):
        k, o = self.sel[0], self.e.busca(self.sel)
        n = o["text"].replace("\n", " ") if k == "text" else dict(FX).get(o.get("t"), "") if k == "fx" else o.get("name", "")
        self.pon(H(lab(NOMBRE[k], "h2"), (dim(n, corta=True), 1), ib("x", "Quitar la selección", lambda: self.elige(None), d=28)))
        if self.e.p["media"].get(o.get("src"), {}).get("falta"):
            self.pon(nota("No encuentro este archivo: se movió o se borró. Búscalo con el botón:"), pri("Buscar el archivo…", "buscar", self.cambia_src) if k != "audio" else dim(o["src"], wrap=True))
        if k in ("clip", "over"):
            v = self.pestañas("clip", [("enc", "Encuadre", "recorte"), ("color", "Color", "tema"), *([("son", "Sonido", "vol"), ("vel", "Velocidad", "veloz")] if o.get("kind") != "image" else [("dur", "Duración", "pomodoro")]), ("mov", "Mover", "full")])
            {"enc": self.p_enc, "color": self.p_color, "son": self.p_son, "vel": self.p_vel, "mov": self.p_mov, "dur": self.p_dur}[v](k, o)
        elif k == "audio":
            v = self.pestañas("audio", [("son", "Volumen", "vol"), ("duck", "Con voz", "grabadora"), ("vel", "Velocidad", "veloz")])
            {"son": self.p_son, "vel": self.p_vel, "duck": self.p_duck}[v](k, o)
        elif k == "text":
            self._texto(o, o, self.pestañas("text", [("texto", "Texto", "texto"), ("letra", "Letra", "B"), ("color", "Color", "gota"), ("lugar", "Lugar", "recorte"), ("anima", "Animar", "efecto")]))
        elif k == "fx":
            self.pon(self.aj("Intensidad", 0, 100, o.get("amt", 60), lambda x: o.update(amt=round(x)), d=60))
            self._fx(o)

    def p_enc(self, k, o):
        e = self.e
        f = lambda n, d=1: (lambda x: e.pon_pose(k, o, self.t, **{n: x / d}))
        ps = pose_en(o, self.t - e.inicio(k, o))
        if k == "clip":
            self.pon(self.op([("fit", "Completo"), ("fill", "Llenar"), ("blur", "Borroso")], o.get("fit") or "fit", lambda v: self.cambia(lambda: o.update(fit=v), False)))
        a = dict(s=self.aj("Tamaño", 10, 400, ps["s"] * 100, f("s", 100), "{:.0f} %", d=100, centro=False), x=self.aj("Horizontal", -100, 100, ps["x"] * 100, f("x", 100)), y=self.aj("Vertical", -100, 100, ps["y"] * 100, f("y", 100)), r=self.aj("Giro", -180, 180, ps["r"], f("r"), "{:.1f}°", 10), o=self.aj("Opacidad", 0, 100, ps["o"] * 100, f("o", 100), "{:.0f} %", d=100))

        def act():
            q = pose_en(o, self.t - e.inicio(k, o))
            for n, w in a.items():
                w.poner(q[n] * (1 if n == "r" else 100))
        self._act = act if o.get("keys") else None
        cen = lambda: self.cambia(lambda: o.update(s=.5 if k == "over" else 1, x=0, y=0, r=0, o=1, q=0, fh=False, crop=[0, 0, 0, 0], keys=[]))
        self.pon(*a.values(), H((btn("Girar 90°", "rehacer", lambda: self.cambia(lambda: o.update(q=((o.get("q") or 0) + 1) % 4), False)), 1), (btn("Espejo", None, lambda: self.cambia(lambda: o.update(fh=not o.get("fh")), False)), 1), (btn("Centrar", None, cen), 1), g=6), Linea(), lab("Recortar orillas", "b"))
        cr = o.setdefault("crop", [0, 0, 0, 0])
        for i, t in enumerate(("Izquierda", "Arriba", "Derecha", "Abajo")):
            self.pon(self.aj(t, 0, 48, cr[i] * 100, lambda x, i=i: cr.__setitem__(i, x / 100), "{:.0f} %"))
        if k == "clip" and len(e.p["clips"]) > 1:
            self.pon(btn("Mismo encuadre en todos", "copiar", lambda: (self.cambia(lambda: [c.update({q: o.get(q, d) for q, d in (("fit", "fit"), ("s", 1), ("x", 0), ("y", 0), ("r", 0))}) for c in e.p["clips"] if c is not o], False), self.decir("Encuadre aplicado a todos"))))
        if o.get("keys"):
            self.pon(nota(f"Este clip tiene {len(o['keys'])} fotogramas clave: cada cambio anima hacia el momento donde está la línea."))

    def p_color(self, k, o):
        n = self.chips("color", ["Filtros", "Ajustes", "Ruedas", "Curvas", "Log y LUT", "B y N"])
        x = o.get("color") or {}

        def col():
            if not o.get("color"):
                o["color"] = x
            return x
        a = lambda q, t, lo=-100, d=0, f="{:.0f}": self.aj(t, lo, 100, d if x.get(q) is None else x[q], lambda v: col().__setitem__(q, v), f, d=d)
        todos = btn("Aplicar a todos los clips", "copiar", lambda: (self.cambia(lambda: [c.update(color=cl(x)) for c in self.e.p["clips"] if c is not o], False), self.decir("Color aplicado a todos")))

        def limpia():
            for q in AJ:
                x.pop(q, None)
        if n == 0:
            base = {c: x[c] for c in ("log", "lut", "lutAmt") if x.get(c) is not None}
            if x.get("f0"):
                def fuerza(v):
                    w = col()
                    w["fa"] = v
                    for q, z in FILTROS[x["f0"]][1].items():
                        if q not in ("bnr", "bng", "bnb"):
                            w[q] = [y * v / 100 for y in z] if isinstance(z, list) else lim(z * v / 100, -100, 100)
                self.pon(self.aj("Fuerza", 0, 150, x.get("fa", 100), fuerza, "{:.0f} %", d=100))
            cs, pr = [], []
            m = 0 if o.get("kind") == "image" else lim(self.t - self.e.inicio(k, o), 0, dur_c(o) - 50)
            for i, (t, f) in enumerate(FILTROS):
                w = Opcion(t, None, (x.get("f0") or 0) == i and (i > 0 or len(x) <= 1 + len(base)))
                w.clic.connect(lambda i=i, f=f: self.cambia(lambda: o.update(color={**(cl(f) if f else {}), "f0": i, **({"fa": 100} if f else {}), **base})))
                cs.append(w)
                c = {**o, "color": {**(f or {}), **base}, "tr": None, "keys": [], "s": 1, "x": 0, "y": 0, "r": 0, "o": 1, "fit": "fill", "fi": 0, "fo": 0}
                pr.append((w, self.chico([c]), m))
            self.pon(self.rej(cs), todos)
            self.muestra(pr)
        elif n == 1:
            self.pon(a("exp", "Exposición", f=lambda v: f"{v / 50:+.2f}"), a("con", "Contraste"), a("hl", "Luces"), a("sh", "Sombras"), a("wh", "Blancos"), a("bl", "Negros"), a("temp", "Temperatura"), a("tint", "Tinte"), a("sat", "Saturación"), a("vib", "Viveza"), a("fade", "Desvaído", 0), H((btn("Restablecer", "deshacer", lambda: self.cambia(limpia)), 1), (todos, 1), g=6))
            todos.setText("A todos")
        elif n == 2:
            f = H(g=8)
            for q, t in (("lift", "Sombras"), ("gam", "Medios"), ("gain", "Luces")):
                v = x.setdefault(q, [0, 0, 0, 0])
                w = Rueda(v)
                w.cambio.connect(lambda: (col(), self.vivo(False), self.luego()))
                b = Barra(-50, 50, round(v[3] * 100), lambda z, v=v: (v.__setitem__(3, z / 100), col(), self.vivo(False), self.luego()), True)
                b._ini = 0
                b.setAccessibleName(f"Brillo de {t.lower()}")
                f.addLayout(V(H(None, lab(t, z=-1), None), w, b, g=5), 1)
            self.pon(f, nota("Arrastra el punto para teñir y la barra para aclarar u oscurecer. Doble clic en la rueda la centra."), a("temp", "Temperatura"), a("con", "Contraste"), a("sat", "Saturación"))
        elif n == 3:
            cs = x.get("cur") or [None] * 4
            w = Curva(cs)
            w.c = self.sub.get("canal", 0)
            w.cambio.connect(lambda: (col().update(cur=cs), self.vivo(False), self.luego()))
            self.pon(self.op([(0, "General"), (1, "Rojo"), (2, "Verde"), (3, "Azul")], w.c, lambda i: (self.sub.update(canal=i), setattr(w, "c", i), w.update())), w, nota("Un clic agrega un punto; arrástralo para moverlo y sácalo del cuadro para quitarlo."), btn("Restablecer esta curva", "deshacer", lambda: (cs.__setitem__(w.c, None), w.update(), self.cambia(panel=False))))
        elif n == 4:
            cb = QComboBox()
            lg = [(0, "No"), (3, "Suave"), (1, "Tipo S-Log3"), (2, "Tipo LogC")]
            cb.addItems([t for _, t in lg])
            cb.setCurrentIndex(next((i for i, z in enumerate(lg) if z[0] == (x.get("log") or 0)), 0))
            cb.activated.connect(lambda i: self.cambia(lambda: col().update(log=lg[i][0]), False))
            self.pon(H(lab("Video en log"), (cb, 1), g=10), nota("Úsalo con clips planos y grises. Si tu cámara da un LUT propio, ese será más fiel: impórtalo abajo."), Linea(), lab("LUT .cube", "b"))
            cs = []
            for z in [""] + sorted(p.name for p in Path(carpeta("luts")).glob("*") if p.suffix.lower() == ".cube"):
                w = Opcion(z[:-5] or "Ninguno", "tema" if z else "menos", (x.get("lut") or "") == z, 40)
                w.clic.connect(lambda z=z: self.cambia(lambda: col().update(lut=z)))
                cs.append(w)
            self.pon(self.rej(cs), self.aj("Fuerza", 0, 100, x.get("lutAmt", 100), lambda v: col().update(lutAmt=v), "{:.0f} %", d=100), btn("Importar LUT…", "mas", lambda: self._trae("luts", "LUT (*.cube *.CUBE)", lambda a: self.cambia(lambda: col().update(lut=a)))))
        else:
            self.pon(a("bn", "Blanco y negro", 0), lab("Cuánto aclara cada color", "b"), a("bnr", "Rojos", 0, 30), a("bng", "Verdes", 0, 59), a("bnb", "Azules", 0, 11), a("con", "Contraste"), a("fade", "Desvaído", 0), lab("Filtros de lente", "b"),
                     self.rej([btn(t, None, lambda r=r, g=g, b=b: self.cambia(lambda: col().update(bn=100, bnr=r, bng=g, bnb=b))) for t, r, g, b in (("Neutro", 30, 59, 11), ("Rojo", 85, 12, 3), ("Amarillo", 50, 46, 4), ("Verde", 15, 78, 7), ("Azul", 8, 22, 70))]))

    def p_son(self, k, o):
        e, v = self.e, lambda x: 100 if x is None else x
        tope = min(10, dur_c(o) / 2000)
        self.pon(self.aj("Volumen", 0, 400, v(o.get("vol")), lambda x: o.update(vol=round(x)), "{:.0f} %", d=100, linea=True), sw("Silenciar", o.get("mute"), lambda x: self.cambia(lambda: o.update(mute=x), False))[0],
                 self.aj("Entrada", 0, tope, (o.get("fin") or 0) / 1000, lambda x: o.update(fin=x * 1000), "{:.1f} s", 10, linea=True), self.aj("Salida", 0, tope, (o.get("fout") or 0) / 1000, lambda x: o.update(fout=x * 1000), "{:.1f} s", 10, linea=True),
                 H((btn("Emparejar", "mezcla", lambda: (self.decir("Midiendo…"), self.maq.taller("nivel", o["src"], o["in"], o["out"], o["id"])), tip="Lleva la voz a un volumen cómodo"), 1), *([(btn("Igual en todos", "copiar", lambda: (self.cambia(lambda: [c.update(vol=v(o.get("vol")), mute=bool(o.get("mute"))) for c in e.p["clips"]], False), self.decir("Volumen aplicado a todos"))), 1)] if k == "clip" else []), g=6))
        cb = QComboBox()
        cb.addItems(EQS)
        cb.setCurrentIndex(o.get("eq") or 0)
        cb.activated.connect(lambda i: self.cambia(lambda: o.update(eq=i), False))
        self.pon(H(lab("Ecualizar"), (cb, 1), g=10), Linea(), lab("Puntos de volumen", "b"))
        aqui = lambda: lim(self.t - e.inicio(k, o), 0, dur_c(o))
        punto = lambda: next((q for q in o.get("vk") or [] if abs(q["t"] - aqui()) < 120), None)

        def pone(x=None):
            q = punto()
            if not q:
                q = dict(t=aqui(), v=vol_en(o, aqui()))
                o["vk"] = sorted((o.get("vk") or []) + [q], key=lambda z: z["t"])
            if x is not None:
                q["v"] = x
        a = self.aj("Aquí", 0, 200, vol_en(o, aqui()), lambda x: (pone(x), act()), "{:.0f} %", d=100, linea=True)
        b = btn("Poner punto", "mas", lambda: self.cambia(lambda: o["vk"].remove(punto()) if punto() else pone()))

        def act():
            b.setText("Quitar punto" if punto() else "Poner punto")
            a.poner(vol_en(o, aqui()))
        self._act = act
        act()
        self.pon(a, H((b, 1), (btn("Quitar todos", "basura", lambda: self.cambia(lambda: o.update(vk=[]))), 1), g=6), nota("Mueve la línea a otro momento y cambia el valor: el volumen sube o baja entre un punto y otro."))

    def p_duck(self, k, o):
        self.pon(self.aj("Cuánto baja", 0, 100, o.get("duck") or 0, lambda x: o.update(duck=round(x)), "{:.0f} %"), H(*[(btn(t, None, lambda v=v: self.cambia(lambda: o.update(duck=v))), 1) for t, v in (("No", 0), ("Poco", 45), ("Medio", 70), ("Mucho", 88))], g=6),
                 nota("Esta música baja sola cuando suenan tus clips o tu narración, y regresa en los silencios."), Linea(), sw("Es narración", o.get("voz"), lambda x: self.cambia(lambda: o.update(voz=x), False), "Se transcribe en los subtítulos y sigue a los clips")[0])

    def p_vel(self, k, o):
        e = self.e
        pon = lambda v: e.velocidad(k, o, v)
        a = self.aj("Velocidad", -3, 3, math.log2(o.get("speed") or 1), lambda x: pon(round(2 ** x, 2)), lambda x: f"{2 ** x:.2f}×", 20, True, linea=True)
        self.pon(a, self.rej([btn(f"{v:g}×", None, lambda v=v: self.cambia(lambda: pon(v))) for v in (.25, .5, 1, 1.5, 2, 4)]), sw("Conservar el tono de la voz", o.get("pitch") is not False, lambda x: self.cambia(lambda: o.update(pitch=x), False))[0])
        f = e.p["media"].get(o["src"], {}).get("fps")
        if f and k != "audio":
            self.pon(nota(f"Este clip se grabó a {round(f)} cuadros por segundo. Para cámara lenta fluida conviene grabar a 60 o más."))

    def p_dur(self, k, o):
        def f(x):
            g = lambda: o.update(out=o["in"] + x * 1000)
            self.e.con_ancla(g) if k == "clip" else g()
        self.pon(self.aj("Duración", .2, 30, lim(dur_c(o) / 1000, .2, 30), f, "{:.1f} s", 10, False, 3, True), nota("También puedes jalar la orilla de la foto en la línea de tiempo."))
        if k == "clip":
            self.pon(btn("Igual en todas las fotos", "copiar", lambda: self.cambia(lambda: self.e.con_ancla(lambda: [c.update(out=c["in"] + o["out"] - o["in"]) for c in self.e.p["clips"] if c.get("kind") == "image"]))))

    def p_mov(self, k, o):
        L, B = dur_c(o), 1 if o.get("s") is None else o["s"]
        z = lambda a, c: [dict(t=t, s=B * q[0], x=q[1], y=q[2], r=(q + [0])[3], o=1) for t, q in ((0, a), (L, c))]
        l = [("Ninguno", "menos", None), ("Acercar", "mas", ([1, 0, 0], [1.25, 0, 0])), ("Alejar", "menos", ([1.25, 0, 0], [1, 0, 0])), ("A la izquierda", "izq", ([1.22, .1, 0], [1.22, -.1, 0])), ("A la derecha", "der", ([1.22, -.1, 0], [1.22, .1, 0])), ("Hacia arriba", "arriba", ([1.22, 0, .1], [1.22, 0, -.1])), ("Hacia abajo", "abajo", ([1.22, 0, -.1], [1.22, 0, .1])), ("Acercar y girar", "rehacer", ([1.1, 0, 0, -2], [1.35, 0, 0, 3]))]
        cs = []
        for n, i, q in l:
            w = Opcion(n, i, not q and not o.get("keys"), 44)

            def f(q=q):
                self.cambia(lambda: o.update(keys=z(*q) if q else []))
                s = self.e.inicio(k, o)
                self.ir(s)
                q and self.reproduce(s + L)
            w.clic.connect(f)
            cs.append(w)
        self.pon(self.rej(cs), nota("Para un movimiento a tu gusto: pon un fotograma clave con el rombo (K), avanza y cambia el encuadre. Cada cambio queda como fotograma clave."))

    # ---------------------------------------- efectos y transiciones
    def h_fx(self):
        self.pon(h2("Efectos"), nota("El efecto cubre el clip actual. En su pista puedes alargarlo o moverlo."))
        self._fx(None)

    def _fx(self, o):
        e, cs, pr = self.e, [], []
        i = e.clip_en(self.t)
        c = e.p["clips"][i] if i >= 0 else None
        for k, t in FX:
            w = Opcion(t, "efecto", bool(o) and o["t"] == k)

            def f(k=k):
                if o:
                    o["t"] = k
                    self.cambia()
                    return self.ir(lim(self.t, o["start"], o["end"] - 40))
                s, d = (e.inicios()[i], dur_c(c)) if c else (self.t, 3000)
                n = dict(id=nid(), t=k, start=s, end=s + d, amt=60, lane=e.carril("fx", s, d))
                e.p["fx"].append(n)
                self.hecho()
                self.elige(("fx", n["id"]))
                self.ir(lim(self.t, s, s + d - 40))
            w.clic.connect(f)
            cs.append(w)
            if c:
                m = self.t - e.inicios()[i]
                pr.append((w, self.chico([{**c, "tr": None}], fx=[dict(t=k, start=0, end=1e7, amt=70)]), lim(m, 0, dur_c(c) - 50)))
        self.pon(self.rej(cs))
        pr and self.muestra(pr)

    def h_trans(self):
        e, C = self.e, self.e.p["clips"]
        i = next((i for i, c in enumerate(C[:-1]) if c["id"] == self.tr), None)
        if i is None:
            self.hoja = "medios"
            return self.h_medios()
        c, t = C[i], C[i].get("tr") or dict(t=0, d=800, s=40)

        def ver(d=None):
            s = e.inicios()[i + 1]
            self.ir(max(0, s - 400))
            self.reproduce(s + t["d"] + 400)

        def pone(k):
            def f():
                t["t"] = k
                c["tr"] = t
                if not k:
                    c.pop("tr")
            self.cambia(lambda: e.con_ancla(f))
            k and ver()
        cam = lambda **q: e.con_ancla(lambda: t.update(q))
        self.pon(H((lab("Transición", "h2"), 1), ib("x", "Cerrar", lambda: self.ve("medios"), d=28)), self.aj("Duración", .1, 3, t["d"] / 1000, lambda v: cam(d=v * 1000), "{:.1f} s", 10, d=.8, linea=True), self.aj("Suavidad", 0, 100, t.get("s", 40), lambda v: cam(s=v), d=40),
                 H((btn("A todos los cortes", "copiar", lambda: (self.cambia(lambda: e.con_ancla(lambda: [x.update(tr=cl(t)) if t["t"] else x.pop("tr", 0) for x in C[:-1]]), False), self.decir("Aplicada a todos los cortes"))), 1), (btn("Ver", "play", ver), 1), g=6))
        pr = []
        a = {**cl(c), "in": max(c["in"], c["out"] - 1000), "keys": [], "speed": 1}
        b = {**cl(C[i + 1]), "keys": [], "tr": None, "speed": 1}
        b["out"] = min(b["out"], b["in"] + 1000)
        for n, l in [("", [(0, "Ninguna")])] + TRS:
            cs = []
            for k, tx in l:
                w = Opcion(tx, "menos", t["t"] == k)
                w.clic.connect(lambda k=k: pone(k))
                cs.append(w)
                if k:
                    d = min(900, (a["out"] - a["in"]) / 2, (b["out"] - b["in"]) / 2)
                    pr.append((w, self.chico([{**a, "tr": dict(t=k, d=d, s=40)}, b]), a["out"] - a["in"] - d * .5))
            self.pon(*([lab(n, "b")] if n else []), self.rej(cs))
        self.muestra(pr)

    # ---------------------------------------- subtítulos
    def h_subs(self):
        s = self.e.p.get("subs")
        v = self.vozp
        if v:
            self.b_v = Barra(0, 1000, round(v["p"] * 1000))
            self.b_v.setEnabled(False)
            self.l_v = dim(v["t"])
            return self.pon(h2("Creando subtítulos"), self.b_v, self.l_v, btn("Cancelar", "x", self._voz_cancela), nota("Tu video no sale de este equipo. Puedes seguir editando mientras tanto."))
        if s and s["items"]:
            return self._subs_lista(s)
        self.pon(h2("Subtítulos"), lab("¿En qué idioma se habla?"))
        L = self.sub.setdefault("len", (s or {}).get("lang") or "es")
        r = self.rej([btn(t, None, lambda k=k: (self.sub.update(len=k), self.panel()), "pri" if k == L else "sec") for k, t in LENGUAS])
        self.pon(r)
        if L != "en":
            self.pon(sw("Traducir también al inglés", self.sub.setdefault("trad", True), lambda x: self.sub.update(trad=x))[0])
        self.pon(pri("Crear subtítulos automáticos", "subt", self.transcribe), H((btn("Escribirlos yo", "lapiz", self._sub_nuevo), 1), (btn("Abrir .srt", "archivos", self._sub_abre), 1), g=6), nota(("La primera vez baja el reconocimiento de voz (357 MB); después funciona sin internet. " if cutmodelovoz.falta() else "Se reconocen en tu equipo, sin internet. ") + "Un minuto de voz tarda cerca de un minuto. Después puedes corregir cada línea."))

    def transcribe(self):
        if not self.e.total():
            return self.decir("Agrega primero un video con voz")
        self.vozp = dict(p=0, t="Preparando…")
        L = self.sub["len"]
        self.maq.trabajo("voz", dict(p=self.e.p, lengua=L, traduce=self.sub.get("trad", True), largo=44 if self.e.ancho_mayor else 26), cutvoz)
        self.panel()

    def _voz_cancela(self):
        self.maq.cancela("voz")
        self.vozp = None
        self.panel()

    def ev_subs(self, j):
        if self.vozp:
            self.vozp.update(p=j["p"], t=f"{j['t']} · {round(j['p'] * 100)} %")
            if self.hoja == "subs":
                self.b_v.setValue(round(j["p"] * 1000))
                self.b_v.update()
                self.l_v.setText(self.vozp["t"])

    def ev_subsfin(self, j):
        self.vozp = None
        if not self.e:
            return
        if j.get("error") or not j["items"]:
            self.panel()
            return falla(self, "Subtítulos", j.get("error") or "No encontré voz en el video.")
        s = self.e.subs()
        s.update(items=j["items"], lang=self.sub["len"])
        if not self.e.ancho_mayor:
            s["style"].update(y=.27, size=56)
        self.hoja = "subs"
        self.cambia()
        self.decir(f"{len(j['items'])} líneas listas para revisar")

    def _sub_nuevo(self):
        s = self.e.subs()
        f = min((o["start"] for o in s["items"] if o["start"] > self.t), default=1e12)
        if any(o["start"] <= self.t < o["end"] for o in s["items"]):
            return self.decir("Aquí ya hay una línea: mueve la línea blanca")
        o = dict(id=nid(), start=self.t, end=max(self.t + 300, min(self.t + 2000, f)), text="Escribe aquí", en="")
        s["items"].append(o)
        s["items"].sort(key=lambda o: o["start"])
        self.sel, self.hoja = ("sub", o["id"]), "subs"
        self.cambia()
        self.ed_s and (self.ed_s.setFocus(), self.ed_s.selectAll())

    def _sub_abre(self):
        r = abrir_archivos(self, "Abrir subtítulos", video_dir(), "Subtítulos (*.srt *.SRT)", False)
        if r:
            d = Path(r).read_bytes()
            try:
                t = d.decode("utf-8-sig")
            except UnicodeDecodeError:
                t = d.decode("cp1252", "replace")
            l = self.e.desde_srt(t)
            if not l:
                return falla(self, "Subtítulos", "No encontré líneas en ese archivo.")
            self.e.subs()["items"] = l
            self.cambia()

    def _subs_lista(self, s):
        it = s["items"]
        hay = any(o.get("en") for o in it)
        self.pon(H((h2("Subtítulos"), 1), ib("guardar", "Guardar como .srt", lambda: menu(self, ("Idioma original…", "subt", lambda: self._srt(False)), *([("Inglés…", "subt", lambda: self._srt(True))] if hay else [])).exec(self.cursor().pos()), d=30), ib("recargar", "Borrar y volver a crear", lambda: confirma(self, "Subtítulos", "¿Borrar estos subtítulos y crearlos otra vez?", "Borrar") and (it.clear(), self.cambia()), d=30)))
        v = self.pestañas("subs", [("lineas", "Líneas", "lista"), ("letra", "Letra", "B"), ("color", "Color", "gota"), ("lugar", "Lugar", "recorte")])
        self.ed_s = self.ls = None
        if v != "lineas":
            return self._texto(None, s["style"], v)
        if hay:
            self.pon(self.op([("o", "Original"), ("en", "Inglés"), ("both", "Los dos")], s.get("show", "o"), lambda x: self.cambia(lambda: s.update(show=x), False)))
        self.cs = V(g=6)
        self.pon(self.cs)
        L = self.ls = QListWidget()
        L.setWordWrap(True)
        L.setMinimumHeight(240)
        L.setResizeMode(QListWidget.Adjust)
        L.setAccessibleName("Líneas de subtítulos")
        for o in it:
            x = QListWidgetItem(f"{fmt(o['start'])}   {o['text']}")
            x.setData(Qt.UserRole, o["id"])
            L.addItem(x)
        L.itemClicked.connect(lambda x: self._sub_ve(x.data(Qt.UserRole)))
        self.pon(L, btn("Agregar línea aquí", "mas", self._sub_nuevo))
        self._marca_sub()
        self._sub_edita()

    def _sub_ve(self, ide):
        o = self.e.busca(("sub", ide))
        if o:
            self.sel = ("sub", ide)
            self.botones()
            self.ir(o["start"] + 40)
            self._sub_edita()

    def _marca_sub(self):
        if getattr(self, "ls", None) is None or self.sub.get("subs", "lineas") != "lineas":
            return
        try:
            i = next((i for i, o in enumerate(self.e.lista("sub")) if o["start"] <= self.t < o["end"]), -1)
            if i != self.ls.currentRow():
                self.ls.setCurrentRow(i)
        except RuntimeError:
            self.ls = None

    def _sub_edita(self):
        vaciar(self.cs)
        it = self.e.lista("sub")
        o = self.e.busca(self.sel) if self.sel and self.sel[0] == "sub" else None
        if not o:
            return self.cs.addWidget(nota("Elige una línea para corregirla."))
        i = it.index(o)

        def campo(k, h, pista):
            t = QPlainTextEdit(o.get(k) or "")
            t.setFixedHeight(h)
            t.setPlaceholderText(pista)
            t.setTabChangesFocus(True)

            def c():
                o[k] = t.toPlainText().replace("\n", " ")
                k == "text" and self.ls.item(i).setText(f"{fmt(o['start'])}   {o[k]}")
                self.vivo()
                self.luego()
            t.textChanged.connect(c)
            return t
        self.ed_s = campo("text", 56, "Texto")

        def une():
            a = it[i - 1]
            a.update(text=(a["text"] + " " + o["text"]).strip(), en=((a.get("en") or "") + " " + (o.get("en") or "")).strip(), end=o["end"])
            it.remove(o)
            self.sel = ("sub", a["id"])

        def parte():
            m = (o["start"] + o["end"]) / 2
            b = self.e.parte("sub", o, self.t if o["start"] + 60 < self.t < o["end"] - 60 and self.t - o["start"] > 200 else m)
            self.sel = ("sub", (b or o)["id"])
        u = ib("enlace", "Unir con la anterior", lambda: self.cambia(une), d=30)
        u.setEnabled(i > 0)
        for w in (self.ed_s, *([campo("en", 46, "Inglés")] if any(x.get("en") for x in it) else []), caja(H(dim(f"{fmt(o['start'])} – {fmt(o['end'])}"), None, u, ib("tijera", "Partir en dos", lambda: self.cambia(parte), d=30), ib("basura", "Borrar esta línea", self.borra, d=30, color="danger"), g=2)), Linea()):
            self.cs.addWidget(w)

    def _srt(self, en):
        r = guardar_como(self, "Guardar subtítulos", video_dir() / (self.e.p["name"].replace("/", "-") + (".en.srt" if en else ".srt")), "Subtítulos (*.srt)")
        if r:
            Path(r).write_text(self.e.srt(en), encoding="utf-8")
            self.decir(f"Subtítulos guardados en {r}")

    # ---------------------------------------- formato y exportar
    def h_formato(self):
        e, p = self.e, self.e.p
        cs = []
        for a, t in ASPECTOS:
            o = btn(f"{a} {t}", None, lambda a=a: (p.update(aspect=a), self._formato(), self.cambia()), "pri" if p["aspect"] == a else "sec")
            cs.append(o)
        r = Rejilla(120, 8, 2)
        r.poner(cs)

        def copia():
            self.guarda()
            q = e.copia_otro()
            bus.guardar_json(self.ruta(q["id"]), q)
            self.abre(q["id"])
            self.decir("Copia creada. Revisa el encuadre de cada clip")
        self.pon(h2("Formato"), r, btn("Hacer una copia para reel (9:16)" if e.ancho_mayor else "Hacer una copia horizontal (16:9)", "copiar", copia), nota("La copia conserva cortes, música, textos y subtítulos."), Linea(), lab("Cuadros por segundo", "b"), self.op([(x, str(x)) for x in (24, 25, 30, 60)], p["fps"], lambda v: (p.update(fps=v), self._formato(), self.cambia(panel=False))),
                 lab("Color de fondo", "b"), Muestras("#101214" if p["bg"] == "#000000" else p["bg"], lambda c: self.cambia(lambda: p.update(bg="#000000" if c == "#101214" else c), False)), sw("Textos y subtítulos siguen a los clips", p.get("link") is not False, lambda v: self.cambia(lambda: p.update(link=v), False))[0])

    def h_exportar(self):
        if not self.exp or self.exp.get("r"):
            self.b_x.setText("Exportar")
            self.b_x.tono("pri")
        x, c, p = self.exp, self.conf, self.e.p
        self.pon(h2("Exportar"))
        if x and x.get("r"):
            r = x["r"]
            self.pon(lab("Video listo", "b"), nota(f"{os.path.basename(r)} · {x['mb']:.1f} MB · en {x['s']:.0f} s\n{os.path.dirname(r)}"), pri("Ver el video", "play", lambda: bus.abrir("video", "load_file", r)), H((btn("Mostrar en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", r)), 1), (btn("Al teléfono", "tel", lambda: bus.abrir("puente", "enviar", [r])), 1), g=6), Linea())
            x = None
        if x:
            self.b_v = Barra(0, 1000, round(x["p"] * 10))
            self.b_v.setEnabled(False)
            self.l_v = dim(x["t"], wrap=True)
            self.l_x = lab(f"{x['p']:.0f} %", "grande")
            return self.pon(self.l_x, self.b_v, self.l_v, btn("Cancelar", "x", self._exp_cancela), nota("Puedes seguir editando o usar otras apps mientras termina."))
        w, h = map(int, p["aspect"].split(":"))

        def mb():
            px = c["res"] ** 2 * max(w, h) / min(w, h) * p["fps"]
            return (lim(px * (.11 if c["hevc"] else .17) * c["cal"], 2e6, 160e6) / 8e6 + .032) * self.e.total() / 1000
        l = nota("")
        txt = lambda: l.setText(f"Pesará {max(1, round(mb()))} MB como máximo; con imagen tranquila, menos.")
        pon = lambda k: lambda v: (self.ajusta(k, v), txt())
        txt()
        self.pon(lab("Resolución", "b"), self.op([(720, "720p"), (1080, "1080p"), (1440, "2K"), (2160, "4K")], c["res"], pon("res")), lab("Calidad", "b"), self.op([(.6, "Ligera"), (1, "Buena"), (1.8, "Máxima")], c["cal"], pon("cal")), lab("Cuadros por segundo", "b"), self.op([(x, str(x)) for x in (24, 25, 30, 60)], p["fps"], lambda v: (p.update(fps=v), self._formato(), self.cambia(panel=False), txt())),
                 sw("HEVC (H.265)", c["hevc"], pon("hevc"), "Pesa menos, tarda más en exportar")[0], l, pri("Exportar", "baja", self.exporta))

    def exporta(self):
        if not self.e.p["clips"] and not self.e.p["over"]:
            return self.decir("Agrega primero un clip")
        if any(m.get("falta") for m in self.e.p["media"].values()) and not confirma(self, "Exportar", "Faltan archivos de este proyecto: esos clips saldrán en negro.", "Exportar así"):
            return
        self.guarda()
        d = video_dir() / "PachiCut"
        try:
            d.mkdir(exist_ok=True)
        except OSError as x:
            return falla(self, "Exportar", x)
        b = self.e.p["name"].replace("/", "-").strip(". ") or "Video"
        r, n = d / f"{b}.mp4", 2
        while r.exists():
            r, n = d / f"{b} {n}.mp4", n + 1
        c = self.conf
        self.exp = dict(p=0, t="Preparando…", dest=str(r))
        self.maq.trabajo("exporta", dict(p={**self.e.p, "res": c["res"]}, op=dict(hevc=c["hevc"], cal=c["cal"]), dest=str(r)))
        self.panel()

    def _exp_cancela(self):
        self.maq.cancela("exporta")
        f = self.exp["dest"] + ".parte"
        os.path.exists(f) and os.unlink(f)
        self.exp = None
        self.b_x.setText("Exportar")
        self.panel()
        self.decir("Exportación cancelada")

    def ev_exp(self, j):
        if self.exp:
            f = j.get("falta")
            self.exp.update(p=j["p"], t=j["t"] + (f" · faltan {math.ceil(f / 60)} min" if f and f > 75 else f" · faltan {round(f)} s" if f else ""))
            self.b_x.setText(f"{j['p']:.0f} %")
            if self.e and self.hoja == "exportar":
                self.b_v.setValue(round(j["p"] * 10))
                self.b_v.update()
                self.l_v.setText(self.exp["t"])
                self.l_x.setText(f"{j['p']:.0f} %")

    def ev_expfin(self, j):
        if not self.exp:
            return
        self.b_x.setText("Exportar")
        if j.get("error"):
            f = self.exp["dest"] + ".parte"
            os.path.exists(f) and os.unlink(f)
            self.exp = None
            falla(self, "No se pudo exportar", j["error"])
        else:
            self.exp = j
            self.decir(f"Video listo: {j['r']}")
            if self.hoja != "exportar":
                self.b_x.setText("Video listo")
                self.b_x.tono("warm")
        self.hoja == "exportar" and self.panel()

    # ------------------------------------------------------------------ teclado y pantalla completa
    def keyPressEvent(self, e):
        if not self.e:
            return super().keyPressEvent(e)
        k, m = e.key(), e.modifiers() & Qt.ShiftModifier
        if k in (Qt.Key_Left, Qt.Key_Right):
            self.pausa()
            self.ir(self.t + (1 if k == Qt.Key_Right else -1) * (1000 if m else 1000 / self.e.p["fps"]))
        elif k in (Qt.Key_Home, Qt.Key_End):
            self.pausa()
            self.ir(0 if k == Qt.Key_Home else self.e.total())
        elif k in (Qt.Key_Up, Qt.Key_Down):  # de corte en corte
            self.pausa()
            s = self.e.inicios() + [self.e.fin]
            self.ir(max((x for x in s if x < self.t - 2), default=0) if k == Qt.Key_Up else min((x for x in s if x > self.t + 2), default=self.e.total()))
        elif k == Qt.Key_Escape:
            self.completa() if self.full else self.elige(None)
        else:
            super().keyPressEvent(e)

    def completa(self):
        if self.full:
            f, self.full = self.full, None
            f.close()
            f.deleteLater()
            self.lz._avisa()
            return
        self.full = f = Lienzo(self)
        f.setWindowFlag(Qt.Window)
        f.setWindowTitle("PachiCut")
        f.im, f.asp = self.lz.im, self.lz.asp
        f.talla.connect(lambda w, h: self.orden("talla", w, h))
        f.installEventFilter(self)
        f.showFullScreen()
        f.setFocus()

    def eventFilter(self, o, e):
        if o is self.full:
            if e.type() == QEvent.KeyPress:
                if e.key() in (Qt.Key_F11, Qt.Key_Escape):
                    self.completa()
                elif e.key() == Qt.Key_Space:
                    self.reproduce()
                else:
                    self.keyPressEvent(e)
                return True
            if e.type() == QEvent.Close and self.full:
                e.ignore()
                self.completa()
                return True
        return False

    def hideEvent(self, e):
        self.full or self.pausa()
        super().hideEvent(e)

    def closeEvent(self, e):
        if self.exp and not self.exp.get("r"):
            if not confirma(self, "PachiCut", "Se está exportando un video. ¿Cancelarlo y cerrar?", "Cancelar y cerrar"):
                return e.ignore()
            self._exp_cancela()
        self.cierra()
        self.maq.apaga()
        super().closeEvent(e)
