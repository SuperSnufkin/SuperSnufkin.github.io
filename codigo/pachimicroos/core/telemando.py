"""Lo que hace el teléfono cuando es mando: juegos, piano, música y páginas."""
from PySide6.QtCore import QTimer

from core import bus
from core.mandos import Remoto, remotos

_reloj, _ult = None, {}


def _musica():
    """Lo que suena ahora, para la pantalla del teléfono."""
    a, w = bus.actual, bus.vivo("musica")
    x = {"t": "", "ar": "", "toca": False, "v": w.o["vol"] if w else 70}
    if a:
        try:
            x.update(t=a.get("titulo") or "", ar=a.get("artista") or "", toca=bool(a["estado"]()[2]))
        except (RuntimeError, KeyError, TypeError):
            pass
    return x


def _late(puente):
    global _reloj
    if not puente.mandos:
        _reloj.stop()
        return
    m = _musica()
    for i, q in list(puente.mandos.items()):
        if not i.startswith("inv") and _ult.get(i) != m:
            _ult[i] = m
            q.append({"mus": m})


def llega(puente, i, nombre, x):
    global _reloj
    if x is None:
        _ult.pop(i, None)
        if remotos.l.pop(i, None):
            remotos.lista.emit()
            remotos.cambio.emit()
        return
    t = x.get("t")
    if t == "hola":
        if _reloj is None:
            _reloj = QTimer(interval=700)
            _reloj.timeout.connect(lambda: _late(puente))
        _reloj.start()
        if i.startswith("inv"):
            remotos.l[i] = Remoto(nombre)
            remotos.lista.emit()
    elif t in ("b", "eje"):
        r = remotos.l.get(i)
        if r is None:  # el teléfono cuenta como jugador desde que aprieta algo
            r = Remoto(nombre)
            inv = {k: v for k, v in remotos.l.items() if k.startswith("inv")}
            remotos.l = {**{k: v for k, v in remotos.l.items() if k not in inv}, i: r, **inv}
            remotos.lista.emit()
        r.boton(str(x.get("b")), x.get("v")) if t == "b" else r.eje(x.get("x", 0), x.get("y", 0))
        remotos.cambio.emit()
    elif t == "modo":
        a = {"juegos": "juegos", "piano": "pachiband", "pag": "lector", "musica": "musica"}.get(x.get("m"))
        if a and not (a == "musica" and bus.actual):
            bus.abrir(a)
    elif t == "nota":
        w = bus.vivo("pachiband") or bus.abrir("pachiband")
        n = int(x.get("n", 60))
        if w and 0 <= n < 128:
            w._midi((0x90, n, 96 if x.get("v") else 0))
    elif t == "mus":
        o, w = x.get("o"), bus.vivo("musica")
        if o == "pausa":
            if bus.actual and bus.actual.get("pausa"):
                bus.actual["pausa"]()
            else:
                w = w or bus.abrir("musica")
                w and w.play_pause()
        elif w and o in ("sig", "ant"):
            w.next_song() if o == "sig" else w.prev_song()
        elif w and o == "vol":
            w.s_vol.setValue(max(0, min(100, int(x.get("v", 70)))))
    elif t == "pag":
        w = bus.vivo("lector")
        if w and w.l:
            {"sig": lambda: w.v.paso(1), "ant": lambda: w.v.paso(-1), "ini": lambda: w.v.ir(0), "llena": w.pantalla}.get(x.get("o"), lambda: None)()
