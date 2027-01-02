"""Ortografía con los diccionarios de LibreOffice. Carga en segundo plano y recuerda lo ya revisado."""
import re
import threading

from core import bus
from core.paths import data_file, resource

PALABRA = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
_dic, _cargando, _cache = {}, set(), {}
_MIAS = data_file("editor_diccionario.json")
mias = set(bus.leer_json(_MIAS, []))


def cargar(idioma="es_MX", listo=None):
    if idioma in _dic:
        return listo() if listo else None
    if idioma in _cargando:
        return None
    _cargando.add(idioma)

    def f():
        from spylls.hunspell import Dictionary
        _dic[idioma] = Dictionary.from_files(str(resource("assets", "dic", idioma)))
        if listo:
            listo()
    threading.Thread(target=f, daemon=True).start()


def bien(p, idioma="es_MX"):
    d = _dic.get(idioma)
    if d is None or p in mias or p.lower() in mias or len(p) < 2:
        return True
    k = (idioma, p)
    if k not in _cache:
        try:
            _cache[k] = d.lookup(p)
        except Exception:
            _cache[k] = True
    return _cache[k]


def sugerencias(p, idioma="es_MX", n=6):
    d, o = _dic.get(idioma), []
    if d:
        for s in d.suggest(p):
            o.append(s)
            if len(o) >= n:
                break
    return o


def aprender(p):
    mias.add(p)
    bus.guardar_json(_MIAS, sorted(mias))
