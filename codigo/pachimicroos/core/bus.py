"""Comunicación entre apps: abrir una app con un archivo, recientes y lo que está sonando."""
import json
import time

from PySide6.QtCore import QObject, Signal

from core.paths import data_file

launcher = None


class _Bus(QObject):
    sonando = Signal()
    recientes = Signal()


bus = _Bus()
# Lo que suena: dict(titulo, artista, pixmap, pausa: callable, estado: callable -> (ms, total, tocando))
actual = None
_RECIENTES = data_file("recientes.json")


def abrir(app_id, metodo=None, *args):
    """Abre la app (o va a su pestaña) y, si se pide, llama a uno de sus métodos."""
    w = launcher.open_app(app_id) if launcher else None
    if w is not None and metodo:
        getattr(w, metodo)(*args)
    return w


def vivo(app_id):
    """La app, si está abierta en alguna pestaña."""
    return next((w for w, i in launcher.tab_ids.items() if i == app_id), None) if launcher and app_id else None


def leer_json(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def guardar_json(ruta, datos):
    """Escribe a un lado y reemplaza: si se va la luz no se pierde el archivo anterior."""
    import os
    tmp = f"{ruta}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)


def reciente(app_id, nombre, metodo, *args):
    lista = [r for r in leer_json(_RECIENTES, []) if r["args"] != list(args) or r["app"] != app_id]
    lista.insert(0, dict(app=app_id, nombre=nombre, metodo=metodo, args=list(args), t=time.time()))
    guardar_json(_RECIENTES, lista[:40])
    bus.recientes.emit()


def recientes():
    return leer_json(_RECIENTES, [])


def suena(info):
    """Anuncia lo que suena. Si otra app estaba sonando, la pausa con su función «parar»."""
    global actual
    antes = actual
    if info and antes and antes.get("app") != info.get("app") and antes.get("parar"):
        try:
            antes["parar"]()
        except RuntimeError:
            pass
    actual = info
    bus.sonando.emit()
