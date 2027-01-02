"""Lo que Archivos sabe hacer con los archivos: tipos, miniaturas, copiar, mover, papelera, comprimir, etiquetas y deshacer."""
import configparser
import hashlib
import io
import json
import mimetypes
import os
import re
import shlex
import shutil
import stat
import subprocess
import tarfile
import time
import zipfile
from datetime import datetime
from urllib.parse import quote, unquote

from core import bus
from core.paths import data_dir, data_file
from core.system import clean_env

IMG = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
SVG = {".svg", ".svgz"}
RAW = {".cr2", ".cr3", ".nef", ".nrw", ".arw", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw"}
LIENZO = {".ora", ".xcf", ".kra", ".krz", ".psd"}
AUD = {".mp3", ".ogg", ".oga", ".opus", ".flac", ".wav", ".m4a", ".aac", ".wma", ".aiff", ".ape"}
VID = {".mp4", ".mkv", ".webm", ".avi", ".mov", ".ogv", ".m4v", ".mpg", ".mpeg", ".flv", ".ts", ".3gp"}
LEC = {".pdf", ".epub", ".cbz"}
EDI = {".txt", ".md", ".odt", ".docx", ".html", ".htm", ".rtf"}
COD = {".py", ".js", ".ts", ".css", ".json", ".xml", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".sh", ".c", ".h", ".cpp", ".rs", ".go", ".java", ".kt", ".rb", ".php", ".lua", ".sql", ".log", ".csv", ".tex", ".desktop", ".srt", ".vtt", ".lrc"}
COMP = {".zip", ".tar", ".gz", ".tgz", ".xz", ".txz", ".bz2", ".tbz2"}
ROM = {".nes", ".n64", ".z64", ".v64"}
NOMBRES = {".jpg": "Imagen JPEG", ".jpeg": "Imagen JPEG", ".png": "Imagen PNG", ".webp": "Imagen WebP", ".gif": "Imagen GIF", ".svg": "Dibujo SVG", ".ora": "Dibujo OpenRaster", ".xcf": "Dibujo de GIMP", ".kra": "Dibujo de Krita", ".psd": "Dibujo de Photoshop", ".pdf": "Documento PDF", ".epub": "Libro EPUB", ".odt": "Documento OpenDocument", ".docx": "Documento de Word",
           ".txt": "Texto", ".md": "Texto Markdown", ".html": "Página web", ".py": "Código Python", ".sh": "Guion de shell", ".zip": "Archivo comprimido", ".nes": "Juego de NES", ".n64": "Juego de N64", ".z64": "Juego de N64", ".v64": "Juego de N64", ".appimage": "AppImage", ".deb": "Paquete Debian", ".opml": "Lista de fuentes RSS", ".pachi": "Bóveda de Pachi"}


def ext(r):
    return os.path.splitext(r)[1].lower()


def clase(r, es_dir=None):
    if es_dir if es_dir is not None else os.path.isdir(r):
        return "dir"
    e = ext(r)
    return next((n for n, s in (("img", IMG | SVG), ("raw", RAW), ("lienzo", LIENZO), ("aud", AUD), ("vid", VID), ("lec", LEC), ("edi", EDI), ("cod", COD), ("comp", COMP), ("rom", ROM)) if e in s), "otro")


def tipo(r, es_dir=False):
    if es_dir:
        return "Carpeta"
    e = ext(r)
    if e in NOMBRES:
        return NOMBRES[e]
    c = clase(r, False)
    g = {"img": "Imagen", "raw": "Foto RAW", "aud": "Audio", "vid": "Video", "cod": "Código", "comp": "Archivo comprimido", "edi": "Documento"}.get(c)
    return f"{g} {e[1:].upper()}" if g else f"Archivo {e[1:].upper()}" if e else "Archivo"


def parece_texto(r):
    try:
        with open(r, "rb") as f:
            b = f.read(2048)
    except OSError:
        return False
    return b"\0" not in b and (not b or sum(c < 9 or 13 < c < 32 and c != 27 for c in b) < len(b) * .02)


def apps_para(r):
    """Apps de Pachi que abren ese archivo, la mejor primero: [(texto, icono, app, método)]."""
    c = clase(r, False)
    L = {"img": [("Editar en Darkroom", "darkroom", "darkroom", "abrir_ruta"), ("Dibujar encima en Paint", "paint", "paint", "abrir_ruta"), ("Poner marca de agua", "watermark", "watermark", "agregar"), ("Leer y traducir su texto", "traductor", "traductor", "abrir_ruta")],
         "raw": [("Revelar en Darkroom", "darkroom", "darkroom", "abrir_ruta")], "lienzo": [("Abrir en Paint", "paint", "paint", "abrir_ruta")],
         "aud": [("Escuchar en Música", "musica", "musica", "reproducir_ruta"), ("Editar en Grabadora", "grabadora", "grabadora", "reproducir")], "vid": [("Ver en Video", "video", "video", "load_file"), ("Editar en PachiCut", "pachicut", "pachicut", "abrir_ruta")],
         "lec": [("Leer", "lector", "lector", "abrir_ruta"), ("Traducir", "traductor", "traductor", "abrir_ruta")], "edi": [("Abrir en el Editor", "editor", "editor", "abrir_archivo"), ("Traducir", "traductor", "traductor", "abrir_ruta")], "cod": [("Editar en PachiCode", "codigo", "codigo", "abrir_archivo"), ("Abrir en el Editor", "editor", "editor", "abrir_archivo")], "rom": [("Jugar", "juegos", "juegos", "abrir_ruta")]}.get(c, [])
    if ext(r) in SVG:
        L = [("Ver en el Navegador", "navegador", "navegador", "abrir_url"), ("Editar en PachiCode", "codigo", "codigo", "abrir_archivo")]
    elif ext(r) in (".html", ".htm"):
        L = [("Ver en el Navegador", "navegador", "navegador", "abrir_url")] + L
    elif c == "otro" and parece_texto(r):
        L = [("Abrir en el Editor", "editor", "editor", "abrir_archivo"), ("Editar en PachiCode", "codigo", "codigo", "abrir_archivo")]
    return L


def abrir_en(r, a):
    _, _, app, met = a
    bus.abrir(app, met, [r] if met == "agregar" else "file://" + quote(r) if met == "abrir_url" else r)


def abrir_con_pachi(r):
    """Abre el archivo en la app de Pachi que le toca. False si ninguna lo abre."""
    if os.path.isdir(r):
        bus.abrir("archivos", "abrir_ruta", r)
        return True
    a = apps_para(r)
    if a:
        abrir_en(r, a[0])
    return bool(a)


# ------------------------------------------------------------------ miniaturas
def mini(r, lado=256):
    """QImage de la vista previa, con caché en disco; None si no tiene."""
    from PySide6.QtCore import QSize, Qt
    from PySide6.QtGui import QImage
    c, e = clase(r, False), ext(r)
    if c not in ("img", "raw", "lienzo", "aud", "lec"):
        return None
    s = os.stat(r)
    f = data_dir() / "cache" / "mini" / (hashlib.sha1(f"{r}|{s.st_mtime_ns}|{s.st_size}|{lado}".encode()).hexdigest() + ".png")
    if f.exists():
        im = QImage(str(f))
        return im if not im.isNull() else None
    im = None
    if e in SVG:
        from PySide6.QtGui import QPainter
        from PySide6.QtSvg import QSvgRenderer
        v = QSvgRenderer(r)
        if v.isValid():
            z = v.defaultSize().scaled(QSize(lado, lado), Qt.KeepAspectRatio)
            im = QImage(z, QImage.Format_ARGB32)
            im.fill(0)
            p = QPainter(im)
            v.render(p)
            p.end()
    elif c == "img":
        from core import foto
        im = foto.abrir(r, lado)[0]
    elif c == "raw":
        from core import revelado
        im = revelado.miniatura(r) if hasattr(revelado, "miniatura") else None
    elif c == "lienzo":
        from core import gimpkrita
        im = gimpkrita.miniatura(r)
    elif c == "aud":
        import mutagen
        m = mutagen.File(r)
        d = None
        if m is not None:
            if getattr(m, "pictures", None):
                d = m.pictures[0].data
            elif m.tags is not None:
                d = next((m.tags[k].data for k in m.tags.keys() if str(k).startswith("APIC")), None) or next((bytes(x) for x in (m.tags.get("covr") or [])), None) if hasattr(m.tags, "keys") else None
        im = QImage.fromData(d) if d else None
    elif e in (".pdf", ".epub", ".cbz"):
        import pymupdf
        with pymupdf.open(r) as d:
            if e == ".epub":
                with zipfile.ZipFile(r) as z:
                    n = next((n for n in z.namelist() if re.search(r"(cover|portada)[^/]*\.(jpe?g|png)$", n, re.I)), None)
                    if n:
                        im = QImage.fromData(z.read(n))
            if im is None and not d.needs_pass:
                g = d[0]
                k = lado / max(g.rect.width, g.rect.height)
                x = g.get_pixmap(matrix=pymupdf.Matrix(k, k), alpha=False)
                im = QImage(x.samples, x.width, x.height, x.stride, QImage.Format_RGB888).copy()
    if im is None or im.isNull():
        return None
    if max(im.width(), im.height()) > lado:
        im = im.scaled(lado, lado, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    f.parent.mkdir(parents=True, exist_ok=True)
    im.save(str(f), "PNG", 60)
    return im


def datos(r):
    """Detalles que se ven al lado: [(nombre, valor)]."""
    c, o = clase(r, False), []
    try:
        if c == "img" and ext(r) not in SVG:
            from PIL import Image
            with Image.open(r) as im:
                o.append(("Medidas", f"{im.width} × {im.height}"))
                x = im.getexif()
                if x.get(0x0110):
                    ma, mo = str(x.get(0x010F, "")).strip("\0 ").split(" ")[0].title(), str(x[0x0110]).strip("\0 ")
                    o.append(("Cámara", mo if ma.lower() in mo.lower() else f"{ma} {mo}"))
                y = x.get_ifd(0x8769)
                if y.get(0x9003):
                    o.append(("Tomada", str(y[0x9003])[:16].replace(":", "-", 2)))
                if y.get(0x829D) and y.get(0x829A):
                    t = float(y[0x829A])
                    o.append(("Exposición", f"{f'1/{1 / t:.0f}' if t < 1 else f'{t:g}'} s · f/{float(y[0x829D]):g}" + (f" · ISO {y[0x8827]}" if y.get(0x8827) else "")))
        elif c == "aud":
            import mutagen
            from core.ui import mmss
            m = mutagen.File(r, easy=True)
            if m:
                o.append(("Duración", mmss(m.info.length * 1000)))
                o += [(n, str(m[k][0])) for n, k in (("Título", "title"), ("Artista", "artist"), ("Disco", "album")) if m.tags and m.get(k)]
        elif ext(r) == ".pdf":
            import pymupdf
            with pymupdf.open(r) as d:
                o.append(("Páginas", str(d.page_count)))
        elif c == "comp":
            o.append(("Contiene", f"{len(contenido(r))} elementos"))
        elif os.path.getsize(r) < 4e6 and (c in ("cod", "otro") or ext(r) in (".txt", ".md")) and parece_texto(r):
            with open(r, "rb") as f:
                o.append(("Líneas", str(f.read().count(b"\n") + 1)))
    except Exception:
        pass
    return o


# ------------------------------------------------------------------ operaciones
class Cancelado(Exception):
    pass


def libre(d, n):
    """Un nombre que no exista ya: «foto (2).jpg»."""
    r = os.path.join(d, n)
    if not os.path.lexists(r):
        return r
    b, e = (n, "") if os.path.isdir(r) else os.path.splitext(n)
    if b.endswith(".tar"):
        b, e = b[:-4], ".tar" + e
    b, k = re.sub(r" \(\d+\)$", "", b), 2
    while os.path.lexists(r := os.path.join(d, f"{b} ({k}){e}")):
        k += 1
    return r


def peso(rs, para=lambda: False):
    t = n = 0
    for r in rs:
        if os.path.isdir(r) and not os.path.islink(r):
            for d, _, fs in os.walk(r):
                if para():
                    return t, n
                for f in fs:
                    try:
                        t += os.lstat(os.path.join(d, f)).st_size
                        n += 1
                    except OSError:
                        pass
        else:
            t += os.lstat(r).st_size
            n += 1
    return t, n


def _copia(a, b, paso):
    if os.path.islink(a):
        return os.symlink(os.readlink(a), b)
    if os.path.isdir(a):
        os.mkdir(b)
        for x in os.scandir(a):
            _copia(x.path, os.path.join(b, x.name), paso)
        shutil.copystat(a, b)
        return
    if not stat.S_ISREG(os.stat(a).st_mode):
        return
    try:
        with open(a, "rb") as f, open(b, "xb") as g:
            while t := f.read(1 << 20):
                g.write(t)
                paso(len(t))
        shutil.copystat(a, b)
    except BaseException:
        if os.path.exists(b):
            os.remove(b)  # nada de archivos a medias
        raise


def pasar(rs, d, mueve=False, choque="ambos", avance=None, para=lambda: False):
    """Copia o mueve a la carpeta d. choque: ambos, reemplaza u omite. Devuelve [(origen, destino)]."""
    rs = [os.path.abspath(r) for r in rs]
    for r in rs:
        if os.path.isdir(r) and not os.path.islink(r) and (os.path.realpath(d) + "/").startswith(os.path.realpath(r) + "/"):
            raise OSError(f"no se puede poner «{os.path.basename(r)}» dentro de sí misma")
    tot, va, hechos = peso(rs)[0] or 1, [0], []

    def paso(n):
        va[0] += n
        if para():
            raise Cancelado()
        if avance:
            avance(min(1, va[0] / tot))
    for r in rs:
        if para():
            raise Cancelado()
        n = os.path.basename(r)
        b = os.path.join(d, n)
        if mueve and os.path.dirname(r) == os.path.abspath(d):
            continue
        if os.path.lexists(b):
            if choque == "omite":
                continue
            if choque == "reemplaza" and not os.path.samefile(r, b):
                a_papelera([b])
            else:
                b = libre(d, n)
        if mueve:
            try:
                os.rename(r, b)
            except OSError:  # otro disco: se copia y solo al terminar se borra
                _deshecha(lambda: _copia(r, b, paso), b)
                shutil.rmtree(r) if os.path.isdir(r) and not os.path.islink(r) else os.remove(r)
        else:
            _deshecha(lambda: _copia(r, b, paso), b)
        hechos.append((r, b))
    return hechos


def _deshecha(f, b):
    try:
        f()
    except BaseException:
        if os.path.isdir(b) and not os.path.islink(b):
            shutil.rmtree(b, ignore_errors=True)
        raise


# papelera (norma de freedesktop)
def _papeleras():
    l = [os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "Trash")]
    u = os.getuid()
    for d in discos():
        l += [x for x in (os.path.join(d["ruta"], f".Trash-{u}"), os.path.join(d["ruta"], ".Trash", str(u))) if os.path.isdir(x)]
    return l


def a_papelera(rs):
    from send2trash import send2trash
    antes = {x["aqui"] for x in papelera()}
    for r in rs:
        send2trash(r)
    return [(x["de"], x["aqui"]) for x in papelera() if x["aqui"] not in antes]


def papelera():
    o = []
    for p in _papeleras():
        d = os.path.join(p, "info")
        for n in os.listdir(d) if os.path.isdir(d) else ():
            a = os.path.join(p, "files", n[:-10])
            if not n.endswith(".trashinfo") or not os.path.lexists(a):
                continue
            try:
                with open(os.path.join(d, n), encoding="utf-8", errors="replace") as f:
                    t = f.read()
                r = unquote(re.search(r"^Path=(.*)$", t, re.M)[1])
                m = re.search(r"^DeletionDate=(.*)$", t, re.M)
                o.append(dict(aqui=a, info=os.path.join(d, n), de=r if r.startswith("/") else os.path.join(os.path.dirname(p.replace("/.Trash/", "/.Trash-")), r), t=datetime.fromisoformat(m[1]).timestamp() if m else 0))
            except (OSError, TypeError, ValueError):
                continue
    return sorted(o, key=lambda x: -x["t"])


def restaurar(aqui):
    o = []
    for x in papelera():
        if x["aqui"] in aqui:
            os.makedirs(os.path.dirname(x["de"]), exist_ok=True)
            b = libre(os.path.dirname(x["de"]), os.path.basename(x["de"]))
            shutil.move(x["aqui"], b)
            os.remove(x["info"])
            o.append(b)
    return o


def borrar(rs):
    """Para siempre."""
    inf = {x["aqui"]: x["info"] for x in papelera()} if any("/files/" in r for r in rs) else {}
    for r in rs:
        shutil.rmtree(r) if os.path.isdir(r) and not os.path.islink(r) else os.remove(r)
        if r in inf:
            os.remove(inf[r])


# comprimir
def comprimir(rs, sal, avance=None, para=lambda: False):
    base = os.path.dirname(rs[0])
    l = []
    for r in rs:
        l.append(r)
        if os.path.isdir(r) and not os.path.islink(r):
            for d, ds, fs in os.walk(r):
                l += [os.path.join(d, x) for x in ds + fs]
    t = sal + ".parte"
    try:
        z = zipfile.ZipFile(t, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) if sal.endswith(".zip") else tarfile.open(t, "w:xz" if sal.endswith("xz") else "w:gz")
        with z:
            for i, r in enumerate(l):
                if para():
                    raise Cancelado()
                n = os.path.relpath(r, base)
                if isinstance(z, zipfile.ZipFile):
                    if not os.path.islink(r) or os.path.exists(r):
                        z.write(r, n)
                else:
                    z.add(r, n, recursive=False)
                if avance:
                    avance((i + 1) / len(l))
        os.replace(t, sal)
    except BaseException:
        if os.path.exists(t):
            os.remove(t)
        raise


def contenido(r):
    if zipfile.is_zipfile(r):
        with zipfile.ZipFile(r) as z:
            return z.namelist()
    if tarfile.is_tarfile(r):
        with tarfile.open(r) as t:
            return t.getnames()
    return [os.path.basename(os.path.splitext(r)[0])]


def extraer(r, d, avance=None, para=lambda: False):
    """Extrae en una carpeta nueva y devuelve su ruta. Nada puede salirse de ella."""
    b = re.sub(r"\.(tar\.\w+|\w+)$", "", os.path.basename(r)) or "extraído"
    f = libre(d, b)
    os.mkdir(f)
    try:
        if zipfile.is_zipfile(r):
            with zipfile.ZipFile(r) as z:
                l = z.infolist()
                if any(i.flag_bits & 1 for i in l):
                    raise OSError("tiene contraseña; todavía no se puede abrir aquí")
                for i, x in enumerate(l):
                    if para():
                        raise Cancelado()
                    if not x.flag_bits & 0x800:  # nombres de Windows viejo
                        try:
                            x.filename = x.filename.encode("cp437").decode("utf-8")
                        except UnicodeError:
                            pass
                    p = z.extract(x, f)
                    m = x.external_attr >> 16 & 0o777
                    if m and not x.is_dir():
                        os.chmod(p, m | 0o600)
                    if avance:
                        avance((i + 1) / len(l))
        elif tarfile.is_tarfile(r):
            with tarfile.open(r) as t:
                l = t.getmembers()
                for i, x in enumerate(l):
                    if para():
                        raise Cancelado()
                    t.extract(x, f, filter="data")
                    if avance:
                        avance((i + 1) / len(l))
        else:
            import bz2
            import gzip
            import lzma
            a = {".gz": gzip, ".xz": lzma, ".bz2": bz2}.get(ext(r))
            if not a:
                raise OSError("no conozco ese formato")
            with a.open(r, "rb") as g, open(os.path.join(f, os.path.basename(os.path.splitext(r)[0])), "wb") as s:
                shutil.copyfileobj(g, s)
    except BaseException:
        shutil.rmtree(f, ignore_errors=True)
        raise
    h = os.listdir(f)
    if len(h) == 1 and os.path.isdir(os.path.join(f, h[0])):  # ya traía su carpeta: no se anida
        t = f + ".tmp"
        os.rename(f, t)
        b = libre(d, h[0])
        os.rename(os.path.join(t, h[0]), b)
        os.rmdir(t)
        return b
    return f


def renombrar_lote(rs, patron="{nombre}", busca="", pon="", ini=1, caja=0):
    """[(ruta, nombre nuevo)]. {nombre}, {n}, {nn}, {nnn}, {fecha}."""
    o = []
    for i, r in enumerate(rs):
        b, e = os.path.splitext(os.path.basename(r)) if not os.path.isdir(r) else (os.path.basename(r), "")
        n = b.replace(busca, pon) if busca else b
        f = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(r)))
        s = re.sub(r"\{(nombre|n+|fecha)\}", lambda m: n if m[1] == "nombre" else f if m[1] == "fecha" else str(ini + i).zfill(len(m[1])), patron)
        s = [s, s.lower(), s.upper(), s.capitalize()][caja].replace("/", "-").strip()
        o.append((r, s + (e.lower() if caja == 1 else e)))
    return o


def aplicar_lote(l):
    """Renombra todo en dos pasos para que los intercambios (a→b, b→a) no se pisen."""
    l = [(r, os.path.join(os.path.dirname(r), n)) for r, n in l if n and os.path.basename(r) != n]
    nu = [b for _, b in l]
    if len(set(nu)) < len(nu):
        raise OSError("habría dos con el mismo nombre")
    vie = {r for r, _ in l}
    for _, b in l:
        if os.path.lexists(b) and b not in vie:
            raise OSError(f"ya existe «{os.path.basename(b)}»")
    t = [(r, f"{r}.pachi{os.getpid()}", b) for r, b in l]
    for r, m, _ in t:
        os.rename(r, m)
    for _, m, b in t:
        os.rename(m, b)
    return l


# ------------------------------------------------------------------ etiquetas
ETI = data_file("etiquetas.json")
COLORES = ("#3dff7c", "#ff8a7a", "#ffd76a", "#8fd3ff", "#c49bff", "#ffb04d", "#8fe3cf")


class Etiquetas:
    """Índice propio y, además, el atributo que ya usa Dolphin (user.xdg.tags)."""

    def __init__(self):
        self.d = bus.leer_json(ETI, {"Blog": [COLORES[0], []], "Urgente": [COLORES[1], []], "Familia": [COLORES[2], []]})

    def guarda(self):
        bus.guardar_json(ETI, self.d)

    def de(self, r):
        return [t for t, (_, l) in self.d.items() if r in l]

    def rutas(self, t):
        return [r for r in self.d.get(t, ["", []])[1] if os.path.lexists(r)]

    def pon(self, t, rs, si=True):
        c = self.d.setdefault(t, [COLORES[len(self.d) % len(COLORES)], []])
        for r in rs:
            if si and r not in c[1]:
                c[1].append(r)
            elif not si and r in c[1]:
                c[1].remove(r)
            try:
                v = set(filter(None, os.getxattr(r, "user.xdg.tags").decode().split(",")))
            except (OSError, UnicodeError):
                v = set()
            v = v | {t} if si else v - {t}
            try:
                os.setxattr(r, "user.xdg.tags", ",".join(sorted(v)).encode())
            except OSError:
                pass
        self.guarda()

    def quita(self, t):
        self.pon(t, self.rutas(t), False)
        self.d.pop(t, None)
        self.guarda()

    def movido(self, a, b):
        c = False
        for _, l in self.d.values():
            for i, r in enumerate(l):
                if r == a or r.startswith(a + "/"):
                    l[i] = b + r[len(a):]
                    c = True
        if c:
            self.guarda()


# ------------------------------------------------------------------ discos
def discos():
    """Sistema, memorias USB y discos, montados o no."""
    import psutil
    o, ya = [], set()
    for p in psutil.disk_partitions(False):
        m = p.mountpoint
        if p.fstype in ("squashfs", "iso9660") and not m.startswith(("/media", "/run/media")) or m.startswith(("/boot", "/snap", "/var/lib", "/etc", "/tmp/.mount", "/live/boot", "/run/live")) or p.device in ya:
            continue
        if m == "/" or m == "/home" or m.startswith(("/media/", "/run/media/", "/mnt")):
            try:
                u = psutil.disk_usage(m)
            except OSError:
                continue
            ya.add(p.device)
            o.append(dict(nombre="Sistema" if m == "/" else "Carpetas personales" if m == "/home" else os.path.basename(m), ruta=m, uso=u.percent, dev=p.device, usb=m.startswith(("/media", "/run/media"))))
    if not any(d["ruta"] == "/" for d in o):
        o.insert(0, dict(nombre="Sistema", ruta="/", uso=psutil.disk_usage("/").percent, dev="", usb=False))
    return o


def sin_montar():
    """Particiones que se pueden montar con un clic (udisks)."""
    if not shutil.which("lsblk") or not shutil.which("udisksctl"):
        return []
    try:
        d = json.loads(subprocess.run(["lsblk", "-J", "-b", "-o", "PATH,LABEL,SIZE,FSTYPE,MOUNTPOINT,TYPE"], capture_output=True, text=True, timeout=5, env=clean_env()).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    o = []

    def ve(l):
        for x in l:
            if x.get("fstype") and not x.get("mountpoint") and x["type"] in ("part", "disk", "crypt") and x["fstype"] not in ("swap", "crypto_LUKS", "LVM2_member", "squashfs", "linux_raid_member") and int(x.get("size") or 0) > 50e6 and not x.get("children"):
                o.append(dict(nombre=x.get("label") or os.path.basename(x["path"]), dev=x["path"], tam=int(x["size"])))
            ve(x.get("children") or [])
    ve(d.get("blockdevices", []))
    return o


def montar(dev):
    r = subprocess.run(["udisksctl", "mount", "-b", dev], capture_output=True, text=True, timeout=60, env=clean_env())
    m = re.search(r" at (.+?)\.?\s*$", r.stdout)
    if r.returncode or not m:
        raise OSError((r.stderr or "no se pudo montar").strip().split(":")[-1].strip())
    return m[1]


def expulsar(dev):
    r = subprocess.run(["udisksctl", "unmount", "-b", dev], capture_output=True, text=True, timeout=120, env=clean_env())
    if r.returncode:
        raise OSError("está en uso: cierra lo que tenga abierto" if "busy" in r.stderr.lower() else r.stderr.strip().split(":")[-1].strip())
    subprocess.run(["udisksctl", "power-off", "-b", dev], capture_output=True, timeout=30, env=clean_env())


def conectar(url, clave):
    """Carpetas de red y nubes WebDAV (davs://, sftp://, smb://) por medio de gvfs. Devuelve la ruta."""
    r = subprocess.run(["gio", "mount", url], input=(clave + "\n") * 2, capture_output=True, text=True, timeout=60, env=clean_env())
    if r.returncode and "already mounted" not in r.stderr and "ya está montad" not in r.stderr:
        raise OSError(r.stderr.strip().split(":", 2)[-1].strip() or "no se pudo conectar")
    i = subprocess.run(["gio", "info", url], capture_output=True, text=True, timeout=30, env={**clean_env(), "LC_ALL": "C"}).stdout
    m = re.search(r"^local path: (.+)$", i, re.M)
    if not m:
        raise OSError("se conectó, pero el sistema no la muestra como carpeta (falta gvfs-fuse)")
    return m[1]


def de_red():
    d = f"/run/user/{os.getuid()}/gvfs"
    o = []
    try:
        for n in os.listdir(d):
            h = re.search(r"(?:host|server)=([^,]+)", n)
            o.append(dict(nombre=(h[1] if h else n.split(":")[0]), ruta=os.path.join(d, n)))
    except OSError:
        pass
    return o


# ------------------------------------------------------------------ programas del sistema
_desk = None


def programas(r):
    """Programas instalados que dicen abrir ese tipo de archivo: [(nombre, orden)]."""
    global _desk
    if _desk is None:
        _desk = []
        for b in [os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"), "/var/lib/flatpak/exports/share"]:
            d = os.path.join(b, "applications")
            for n in os.listdir(d) if os.path.isdir(d) else ():
                if not n.endswith(".desktop"):
                    continue
                c = configparser.ConfigParser(interpolation=None, strict=False)
                try:
                    c.read(os.path.join(d, n), encoding="utf-8")
                    s = c["Desktop Entry"]
                except (configparser.Error, OSError, KeyError, UnicodeError):
                    continue
                if s.get("MimeType") and s.get("Exec") and s.get("Hidden") != "true":
                    _desk.append((s.get("Name[es]") or s.get("Name"), s["Exec"], set(s["MimeType"].split(";"))))
    m = mimetypes.guess_type(r)[0] or ("inode/directory" if os.path.isdir(r) else "text/plain" if parece_texto(r) else "application/octet-stream")
    return list(dict((n, e) for n, e, t in _desk if m in t or m.startswith("text/") and "text/plain" in t).items())[:14]


def lanzar(orden, r):
    a = []
    for x in shlex.split(orden):
        if x in ("%f", "%F"):
            a.append(r)
        elif x in ("%u", "%U"):
            a.append("file://" + quote(r))
        elif not re.fullmatch("%[a-zA-Z]", x):
            a.append(x.replace("%%", "%"))
    subprocess.Popen(a, env=clean_env(), cwd=os.path.dirname(r), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def huella(r):
    h = hashlib.sha256()
    with open(r, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def vista_texto(r, n=6000):
    with io.open(r, encoding="utf-8", errors="replace") as f:
        return f.read(n)
