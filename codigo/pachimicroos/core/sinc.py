"""Lo que se sigue entre la computadora y el teléfono: textos, código, haikús, calendario, favoritos y fuentes.

Cada cosa tiene una clave («texto/Carta.html», «dia/2027-01-02») y una marca de su contenido. El teléfono compara
marcas y decide; aquí solo se lee y se escribe lo que pide, y nunca encima de algo que cambió mientras tanto.
"""
import datetime as dt
import hashlib
import json
import os
import re
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Qt, Signal

from core import bus
from core.paths import data_file

TEXTO_TOPE, CODIGO_TOPE = 30_000_000, 2_000_000
BINARIO = re.compile(r"\.(ora|png|jpe?g|webp|gif|zip|so|bin|sqlite|db|wasm|ttf|woff2?|mp3|ogg|wav|mp4|pyc|o|tmp|parte)$", re.I)
SALTA = {"node_modules", "__pycache__", "venv", "build", "dist"}


def base():
    return os.path.join(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or str(Path.home()), "PachiMicroOS")


def textos():
    return os.path.join(base(), "Textos")


def codigo():
    return os.path.join(base(), "Codigo")


def copias(tel=""):
    return os.path.join(base(), "Copias", limpio(tel)) if tel else os.path.join(base(), "Copias")


def limpio(n):
    return re.sub(r'[\x00-\x1f/\\:*?"<>|]', " ", n).strip().strip(".") or "Teléfono"


def es_texto(r):
    """¿Ese archivo es uno de los textos que también están en el teléfono?"""
    return bool(r) and os.path.dirname(os.path.abspath(r)) == os.path.abspath(textos()) and str(r).endswith(".html")


def dentro(d, rel):
    """Ruta de [rel] sin salirse de [d]."""
    ps = rel.split("/")
    if not rel or any(p in ("", ".", "..") or p.startswith(".") or re.search(r"[\x00-\x1f\\]", p) or len(p.encode()) > 240 for p in ps):
        raise ValueError("nombre no válido")
    r = os.path.join(d, *ps)
    real = os.path.realpath(r)
    if os.path.commonpath([os.path.realpath(d), real]) != os.path.realpath(d):
        raise ValueError("nombre no válido")
    return r


def fijo(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def marca(t):
    return hashlib.sha256(t if isinstance(t, bytes) else t.encode()).hexdigest()[:24]


_marcas, _leidos = {}, {}  # para no leer otra vez lo que no cambió


def _de_archivo(r, st):
    k = (st.st_mtime_ns, st.st_size)
    v = _marcas.get(r)
    if not v or v[0] != k:
        v = _marcas[r] = (k, marca(Path(r).read_bytes()))
    return v[1]


def _json(n, defecto):
    r = str(data_file(n))
    try:
        st = os.stat(r)
    except OSError:
        return defecto
    v = _leidos.get(r)
    if not v or v[0] != (st.st_mtime_ns, st.st_size):
        v = _leidos[r] = ((st.st_mtime_ns, st.st_size), bus.leer_json(r, defecto))
    return v[1]


def _dias():
    o = {}
    for k, v in _json("calendario.json", {}).items():
        if isinstance(v, list) and v and re.fullmatch(r"\d{4}-\d\d-\d\d", k):
            o[k] = v
    return o


def _fuentes():
    import sqlite3
    r = str(data_file("rss.db"))
    if not os.path.exists(r):
        return {}
    try:
        with sqlite3.connect(f"file:{r}?mode=ro", uri=True, timeout=3) as c:
            return {u: {"n": n, "u": u} for u, n in c.execute("SELECT url,nombre FROM fuente")}
    except sqlite3.Error:
        return {}


def _sueltos():
    """Lo que no es un archivo: clave → texto."""
    o = {f"haiku/{h['id']}": fijo(h) for h in _json("haikus.json", []) if h.get("id")}
    o |= {f"dia/{d}": fijo(v) for d, v in _dias().items()}
    o |= {f"fav/{f['u']}": fijo({"n": f["n"], "u": f["u"]}) for f in _json("navegador.json", {}).get("fav", []) if f.get("u")}
    o |= {f"rss/{u}": fijo(f) for u, f in _fuentes().items()}
    return o


def indice():
    o = {k: {"h": marca(t), "b": len(t)} for k, t in _sueltos().items()}
    try:
        for e in os.scandir(textos()):
            if e.is_file() and e.name.endswith(".html") and not e.name.startswith("."):
                st = e.stat()
                if st.st_size < TEXTO_TOPE:
                    o["texto/" + e.name] = {"h": _de_archivo(e.path, st), "b": st.st_size, "t": int(st.st_mtime * 1000)}
    except OSError:
        pass
    d, n = codigo(), 0
    for raiz, ds, fs in os.walk(d):
        ds[:] = [x for x in ds if not x.startswith(".") and x not in SALTA]
        for f in fs:
            if f.startswith(".") or BINARIO.search(f) or n > 3000:
                continue
            r = os.path.join(raiz, f)
            try:
                st = os.stat(r)
                if st.st_size < CODIGO_TOPE:
                    n += 1
                    o["codigo/" + os.path.relpath(r, d).replace(os.sep, "/")] = {"h": _de_archivo(r, st), "b": st.st_size, "t": int(st.st_mtime * 1000)}
            except OSError:
                pass
    return o


def version():
    """Un número que cambia cuando cambia cualquier cosa de las que se siguen."""
    return int(marca(fijo({k: v["h"] for k, v in indice().items()}))[:12], 16)


def ruta(clave):
    a, _, b = clave.partition("/")
    if a == "texto":
        if "/" in b or not b.endswith(".html"):
            raise ValueError("nombre no válido")
        return dentro(textos(), b)
    return dentro(codigo(), b) if a == "codigo" else None


def lee(clave):
    """(texto, marca) o (None, '')."""
    r = ruta(clave)
    if r:
        try:
            b = Path(r).read_bytes()
        except OSError:
            return None, ""
        return b.decode("utf-8", "replace"), marca(b)
    t = _sueltos().get(clave)
    return t, marca(t) if t is not None else ""


class Cambio(Exception):
    """Aquí también cambió: que el teléfono vuelva a mirar."""


def escribe(clave, t, antes):
    """Guarda [t] (o borra, si es None) solo si aquí sigue lo que el teléfono vio. Corre en el hilo de la ventana."""
    hoy, h = lee(clave)
    if h != antes and not (t is not None and hoy is not None and (hoy == t or marca(t) == h)):
        raise Cambio
    a, _, b = clave.partition("/")
    r = ruta(clave)
    if r:
        if t is None:
            if os.path.exists(r):
                os.remove(r)
        else:
            os.makedirs(os.path.dirname(r), exist_ok=True)
            tmp = os.path.join(os.path.dirname(r), ".~" + os.path.basename(r)[:80] + ".tmp")
            with open(tmp, "w", encoding="utf-8", newline="") as f:
                f.write(t)
            os.replace(tmp, r)
    elif a == "haiku":
        i, l = int(b), list(bus.leer_json(data_file("haikus.json"), []))
        l = [x for x in l if x["id"] != i]
        if t is not None:
            x = json.loads(t)
            x = {**x, "id": i, "t": float(x.get("t") or i / 1000), "lineas": [str(q)[:200] for q in (list(x.get("lineas") or []) + ["", "", ""])[:3]]}
            l = sorted([x, *l], key=lambda q: -q.get("t", 0))
        bus.guardar_json(data_file("haikus.json"), l)
    elif a == "dia":
        dt.date.fromisoformat(b)
        d = bus.leer_json(data_file("calendario.json"), {})
        if t is None:
            d.pop(b, None)
        else:
            d[b] = [{**x, "t": str(x["t"]), "h": str(x.get("h") or ""), "ok": bool(x.get("ok"))} for x in json.loads(t)]
        bus.guardar_json(data_file("calendario.json"), d)
    elif a == "fav":
        d = bus.leer_json(data_file("navegador.json"), {})
        d.setdefault("fav", [])
        _fav(d["fav"], b, None if t is None else json.loads(t))
        bus.guardar_json(data_file("navegador.json"), d)
    elif a == "rss":
        from core.fuentes import Base
        q = Base()
        if t is None:
            q.x("DELETE FROM fuente WHERE url=?", b)
        else:
            x = json.loads(t)
            if not re.match(r"https?://", b):
                raise ValueError("dirección no válida")
            q.x("INSERT OR IGNORE INTO fuente(url,nombre,carpeta) VALUES(?,?,?)", b, str(x.get("n") or b)[:200], "")
            q.x("UPDATE fuente SET nombre=? WHERE url=?", str(x.get("n") or b)[:200], b)
    else:
        raise ValueError("clave no válida")
    avisa(clave, t)
    return lee(clave)[1]


def _fav(l, u, x):
    y = next((f for f in l if f.get("u") == u), None)
    if x is None:
        if y:
            l.remove(y)
    elif y:
        y["n"] = str(x.get("n") or u)[:200]
    elif re.match(r"https?://", u):
        l.append({"n": str(x.get("n") or u)[:200], "u": u, "c": ""})


def avisa(clave, t):
    """Las apps abiertas guardan copia en memoria: que tomen lo nuevo."""
    a, _, b = clave.partition("/")
    w = bus.vivo({"texto": "editor", "codigo": "codigo", "haiku": "haiku", "dia": "calendario", "fav": "navegador", "rss": "rss"}.get(a))
    if w is not None and hasattr(w, "del_telefono"):
        w.del_telefono(ruta(clave) or b, t)


class _Ventana(QObject):
    """Corre una función en el hilo de la ventana y devuelve su resultado al que la pidió."""
    pide = Signal(object)

    def __init__(self):
        super().__init__()
        self.pide.connect(lambda f: f(), Qt.QueuedConnection)

    def corre(self, f, seg=12):
        if threading.current_thread() is threading.main_thread():
            return f()
        listo, r = threading.Event(), {}

        def va():
            if r.get("tarde"):
                return
            try:
                r["v"] = f()
            except BaseException as e:  # noqa: BLE001 se lo lleva el hilo que preguntó
                r["e"] = e
            listo.set()
        self.pide.emit(va)
        if not listo.wait(seg):
            r["tarde"] = True
            raise OSError("La computadora está ocupada.")
        if "e" in r:
            raise r["e"]
        return r["v"]


ventana = _Ventana()


# ---- copias de seguridad
def lista_copias(tel):
    o, d = {}, copias(tel)
    for raiz, _, fs in os.walk(d):
        for f in fs:
            if f.endswith(".parte"):
                continue
            r = os.path.join(raiz, f)
            try:
                st = os.stat(r)
                o[os.path.relpath(r, d).replace(os.sep, "/")] = {"b": st.st_size, "t": int(st.st_mtime * 1000)}
            except OSError:
                pass
    return o


def ruta_copia(tel, rel):
    ps = [re.sub(r"[\x00-\x1f\\]", "_", p) for p in rel.split("/") if p not in ("", ".", "..")]
    if not ps:
        raise ValueError("nombre no válido")
    return os.path.join(copias(tel), *ps)


# ---- mandos y buscar
hallado = {}


def busca(q):
    """Archivos, textos, haikús y notas que tienen todas las palabras. El teléfono solo puede traer lo que salió aquí."""
    from core import buscador as B
    pal, o = B.plano(q).split(), []
    if not pal:
        return []
    for k, t in _sueltos().items():
        a, _, b = k.partition("/")
        if a in ("haiku", "dia") and all(w in B.plano(t) for w in pal):
            x = json.loads(t)
            o.append({"id": "", "n": " / ".join(x["lineas"]) if a == "haiku" else " · ".join(y["t"] for y in x), "d": "Haikú" if a == "haiku" else b, "i": a if a == "haiku" else "calendario"})
    if not B._archivos:
        B._archivos[:] = B._indexar()
    vistos = []
    for pl, nom, r in B._archivos:
        if all(w in pl for w in pal):
            vistos.append((0 if pl.startswith(pal[0]) else 1, nom, r))
            if len(vistos) > 400:
                break
    for _, nom, r in sorted(vistos)[:40]:
        if os.path.isfile(r):
            i = marca(r)
            hallado[i] = r
            o.append({"id": i, "n": nom, "d": os.path.dirname(r).replace(str(Path.home()), "~"), "i": "archivos"})
    return o[:50]
