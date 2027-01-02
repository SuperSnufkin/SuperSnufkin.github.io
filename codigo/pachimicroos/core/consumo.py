"""Cuenta los datos de internet del equipo por día, leyendo /proc/net/dev. No mira qué páginas visitas."""
import datetime as dt
import sys

from PySide6.QtCore import QTimer

from core import bus
from core.paths import data_file

ARCHIVO = data_file("consumo.json")
_reloj = None


def _contador():
    if not sys.platform.startswith("linux"):
        return None, 0
    try:
        with open("/proc/sys/kernel/random/boot_id") as f:
            arranque = f.read().strip()
        tot = 0
        with open("/proc/net/dev") as f:
            for l in f.readlines()[2:]:
                n, v = l.split(":", 1)
                n, v = n.strip(), v.split()
                # solo tarjetas reales: las virtuales repiten el mismo tráfico
                if n == "lo" or n.startswith(("docker", "veth", "br-", "virbr", "tun", "tap", "wg", "vmnet", "vbox")):
                    continue
                tot += int(v[0]) + int(v[8])
        return arranque, tot
    except OSError:
        return None, 0


def muestra():
    a, n = _contador()
    d = leer()
    if a and d.get("activo", True):
        if d.get("arranque") == a and n >= d.get("n", 0):
            dia = dt.date.today().isoformat()
            d["dias"][dia] = d["dias"].get(dia, 0) + n - d["n"]
        d.update(arranque=a, n=n)
        bus.guardar_json(ARCHIVO, d)
    return d


def leer():
    return {"dias": {}, **bus.leer_json(ARCHIVO, {})}


def activar(v):
    d = leer()
    d["activo"] = v
    d["arranque"] = None  # al volver a encender no se suma lo de en medio
    bus.guardar_json(ARCHIVO, d)


def iniciar(padre):
    global _reloj
    muestra()
    _reloj = QTimer(padre)
    _reloj.timeout.connect(muestra)
    _reloj.start(60000)
