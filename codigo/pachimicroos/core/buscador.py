"""Buscador global (Ctrl+K): apps, canciones, haikús, notas, archivos y ajustes."""
import os
import unicodedata
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import QDialog, QListWidget, QListWidgetItem

from core import bus, icons, theme
from core.paths import data_file
from core.ui import H, V, Buscar, caja, dim, tarea

_archivos = []  # se llena una vez por sesión, en segundo plano
_SALTAR = {"node_modules", "__pycache__", "venv", "build", "dist", "snap"}
_CARPETAS = ("Escritorio", "Desktop", "Documentos", "Documents", "Descargas", "Downloads", "Música", "Music",
             "Imágenes", "Pictures", "Vídeos", "Videos", "Libros", "Books")


def plano(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")


def _indexar(limite=60000):
    vistos, casa = [], Path.home()
    for n in _CARPETAS:
        for raiz, dirs, files in os.walk(casa / n):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in _SALTAR]
            for f in files:
                if not f.startswith("."):
                    vistos.append((plano(f), f, os.path.join(raiz, f)))
            if len(vistos) > limite:
                return vistos
    return vistos


def indexar():
    def listo(r):
        _archivos[:] = r
    tarea(_indexar, listo)


def fuentes(apps, acciones):
    """Junta todo lo buscable: (texto plano, nombre, tipo, icono, función)."""
    o = [(plano(a[1] + " " + a[2]), a[1], "app", a[0], lambda i=a[0]: bus.abrir(i)) for a in apps]
    o += [(plano(t), t, "acción", ic, f) for t, ic, f in acciones]
    for c in bus.leer_json(data_file("musica_biblioteca.json"), {}).get("canciones", []):
        o.append((plano(f"{c['t']} {c['ar']} {c['al']}"), f"{c['t']} · {c['ar']}", "canción", "musica",
                  lambda r=c["r"]: bus.abrir("musica", "reproducir_ruta", r)))
    for h in bus.leer_json(data_file("haikus.json"), []):
        o.append((plano(" ".join(h["lineas"])), h["lineas"][0] or "Haikú", "haikú", "haiku",
                  lambda i=h["id"]: bus.abrir("haiku", "cargar_id", i)))
    notas = bus.leer_json(data_file("calendario.json"), {})
    for dia, n in notas.items():
        t = n if isinstance(n, str) else " · ".join(x.get("t", "") for x in n)
        o.append((plano(t + " " + dia), t.replace("\n", " ")[:80], dia, "calendario",
                  lambda d=dia: bus.abrir("calendario", "ir_a", d)))
    for r in bus.recientes():
        o.append((plano(r["nombre"]), r["nombre"], "reciente", r["app"],
                  lambda r=r: bus.abrir(r["app"], r["metodo"], *r["args"])))
    return o


class Buscador(QDialog):
    def __init__(self, launcher, apps, acciones):
        super().__init__(launcher, Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setModal(True)
        self.resize(640, 480)
        self.todo = fuentes(apps, acciones)
        self.q = Buscar("Abre una app, una canción, una nota o un archivo", self.filtrar)
        self.q.returnPressed.connect(self.abrir)
        self.q.installEventFilter(self)
        self.l = QListWidget()
        self.l.itemClicked.connect(lambda _: self.abrir())
        self.pie = dim("↑ ↓ para moverte · Intro para abrir · Esc para cerrar")
        f = caja(V(self.q, (self.l, 1), self.pie, g=10, m=(14, 14, 14, 12)), role="card")
        self.setLayout(V(f, m=(1, 1, 1, 1)))
        self.filtrar("")
        if not _archivos:
            indexar()

    def eventFilter(self, o, e):
        if e.type() == QEvent.KeyPress and e.key() in (Qt.Key_Down, Qt.Key_Up):
            n = self.l.count()
            if n:
                self.l.setCurrentRow((self.l.currentRow() + (1 if e.key() == Qt.Key_Down else -1)) % n)
            return True
        return super().eventFilter(o, e)

    def filtrar(self, texto):
        pal = plano(texto).split()
        self.l.clear()
        res = []
        for x in self.todo:
            if all(w in x[0] for w in pal):
                res.append((0 if not pal or x[0].startswith(pal[0]) else 1, x[1:]))
        if pal:
            n = 0
            for pl, nom, ruta in _archivos:
                if all(w in pl for w in pal):
                    res.append((0.5 if pl.startswith(pal[0]) else 2,
                                (nom, "archivo", "archivos", lambda r=ruta: bus.abrir("archivos", "abrir_ruta", r))))
                    n += 1
                    if n > 60:
                        break
            res.append((9, (f"Buscar «{texto.strip()}» en la web", "web", "navegador",
                            lambda t=texto.strip(): bus.abrir("navegador", "ir", t))))
        res.sort(key=lambda r: r[0])
        for _, (nom, tipo, ic, f) in res[:80]:
            it = QListWidgetItem(icons.icon(ic, theme.current()["ac"], 18), nom)
            it.setData(Qt.UserRole, f)
            it.setData(Qt.UserRole + 1, tipo)
            self.l.addItem(it)
            d = dim(tipo)
            d.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.l.setItemWidget(it, caja(H(None, d, m=(0, 0, 10, 0))))
        self.l.setCurrentRow(0)

    def abrir(self):
        it = self.l.currentItem()
        if it:
            f = it.data(Qt.UserRole)
            self.accept()
            QTimer.singleShot(0, f)
