"""Teclados MIDI por USB o Bluetooth: escucha el secuenciador de ALSA, sin instalar nada.

El aparato puede conectarse antes o después; también pueden conectarse otros programas
(el puerto se llama «PachiBand»).
"""
import ctypes as C
import os
import threading
import time

from PySide6.QtCore import QObject, Signal

NOTA, SUELTA, PRESION, MANDO, PROG, CANAL, TONO = 6, 7, 8, 10, 11, 12, 13
_ALTA, _BAJA = 63, 64  # puerto nuevo, puerto quitado


class _Dir(C.Structure):
    _fields_ = [("c", C.c_ubyte), ("p", C.c_ubyte)]


class _Nota(C.Structure):
    _fields_ = [("canal", C.c_ubyte), ("nota", C.c_ubyte), ("vel", C.c_ubyte), ("suelta", C.c_ubyte), ("dur", C.c_uint)]


class _Ctl(C.Structure):
    _fields_ = [("canal", C.c_ubyte), ("_", C.c_ubyte * 3), ("num", C.c_uint), ("valor", C.c_int)]


class _Dato(C.Union):
    _fields_ = [("nota", _Nota), ("ctl", _Ctl), ("dir", _Dir)]


class Evento(C.Structure):
    _fields_ = [("tipo", C.c_ubyte), ("flags", C.c_ubyte), ("tag", C.c_ubyte), ("cola", C.c_ubyte), ("tiempo", C.c_uint * 2), ("de", _Dir), ("a", _Dir), ("d", _Dato)]


def lee(e):
    """Evento de ALSA → (tipo, a, b): nota (tono, fuerza), mando (número, valor), tono (-1…1), o None."""
    if e.tipo == NOTA:
        return ("nota", e.d.nota.nota, e.d.nota.vel)
    if e.tipo == SUELTA:
        return ("nota", e.d.nota.nota, 0)
    if e.tipo == MANDO:
        return ("mando", e.d.ctl.num, e.d.ctl.valor)
    if e.tipo == TONO:
        return ("tono", round(e.d.ctl.valor / 8192, 4), 0)
    return None


class Midi(QObject):
    llega = Signal(object)  # (tipo, a, b)
    cambio = Signal(object)  # nombres de los aparatos conectados

    def __init__(self, padre=None):
        super().__init__(padre)
        self.vive, self.h = True, None
        self.nombres = []
        if os.path.exists("/dev/snd/seq"):
            threading.Thread(target=self._corre, daemon=True).start()

    def cierra(self):
        self.vive = False

    def _corre(self):
        try:
            L = C.CDLL("libasound.so.2")
        except OSError:
            return
        h = C.c_void_p()
        if L.snd_seq_open(C.byref(h), b"default", 2, 1) < 0:
            return
        L.snd_seq_set_client_name(h, b"PachiBand")
        self.L, self.h = L, h
        # escribir y dejar que otros se conecten; es un puerto de programa
        self.puerto = L.snd_seq_create_simple_port(h, b"PachiBand", (1 << 1) | (1 << 6), (1 << 1) | (1 << 20))
        L.snd_seq_connect_from(h, self.puerto, 0, 1)  # avisos del sistema
        self._busca()
        ev = C.POINTER(Evento)()
        while self.vive:
            if L.snd_seq_event_input(h, C.byref(ev)) < 0:
                time.sleep(.004)
                continue
            e = ev.contents
            if e.tipo in (_ALTA, _BAJA):
                time.sleep(.15)
                self._busca()
                continue
            r = lee(e)
            if r and self.vive:
                try:
                    self.llega.emit(r)
                except RuntimeError:
                    break
        L.snd_seq_close(h)

    def _busca(self):
        """Conecta todo lo que pueda mandar notas."""
        L, h, n = self.L, self.h, []
        ci, pi = C.c_void_p(), C.c_void_p()
        L.snd_seq_client_info_malloc(C.byref(ci))
        L.snd_seq_port_info_malloc(C.byref(pi))
        L.snd_seq_client_info_get_name.restype = C.c_char_p
        yo = L.snd_seq_client_id(h)
        L.snd_seq_client_info_set_client(ci, -1)
        while L.snd_seq_query_next_client(h, ci) >= 0:
            c = L.snd_seq_client_info_get_client(ci)
            nombre = (L.snd_seq_client_info_get_name(ci) or b"").decode(errors="replace")
            if c in (0, yo) or nombre in ("Midi Through", "PipeWire-System", "PipeWire-RT-Event"):
                continue
            L.snd_seq_port_info_set_client(pi, c)
            L.snd_seq_port_info_set_port(pi, -1)
            while L.snd_seq_query_next_port(h, pi) >= 0:
                cap, tipo = L.snd_seq_port_info_get_capability(pi), L.snd_seq_port_info_get_type(pi)
                if cap & 1 and cap & (1 << 5) and not cap & (1 << 7) and tipo & (1 << 1):
                    L.snd_seq_connect_from(h, self.puerto, c, L.snd_seq_port_info_get_port(pi))
                    if nombre not in n:
                        n.append(nombre)
        L.snd_seq_client_info_free(ci)
        L.snd_seq_port_info_free(pi)
        if n != self.nombres:
            self.nombres = n
            try:
                self.cambio.emit(n)
            except RuntimeError:
                pass
