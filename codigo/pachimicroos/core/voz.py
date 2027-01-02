"""Voz sintética con eSpeak NG (GPLv3), incluida en PachiMicroOS. No manda tu texto a ningún lado."""
import ctypes
import re
import threading

from PySide6.QtCore import QBuffer, QByteArray, QObject, Signal
from PySide6.QtMultimedia import QAudio, QAudioFormat, QAudioSink, QMediaDevices

from core.paths import resource
from core.system import lib

VOCES = {"es": "es-419", "en": "en-us", "fr": "fr", "pt": "pt-br", "it": "it", "de": "de"}
_L, _fs, _cierre = None, 22050, threading.Lock()
_CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
_trozos = []


@_CB
def _recibe(w, n, _):
    if w and n > 0:
        _trozos.append(ctypes.string_at(w, n * 2))
    return 0


def _motor():
    global _L, _fs
    if _L is None:
        _L = ctypes.CDLL(lib("libespeak-ng.so"))
        _fs = _L.espeak_Initialize(2, 0, str(resource("assets", "voz")).encode(), 0x8000)
        if _fs <= 0:
            _L = None
            raise OSError("faltan los datos de la voz")
        _L.espeak_SetSynthCallback(_recibe)
    return _L


def idioma(t):
    """Adivina entre español e inglés por las palabras más comunes."""
    p = re.findall(r"[a-záéíóúñü]+", t.lower())
    es = sum(x in {"de", "la", "que", "el", "en", "y", "los", "del", "se", "las", "por", "un", "una", "con", "no", "es", "su"} for x in p) + 2 * len(re.findall("[áéíóúñ¿¡]", t))
    en = sum(x in {"the", "of", "and", "to", "in", "is", "that", "was", "it", "for", "with", "his", "her", "he", "she", "you", "are"} for x in p)
    return "en" if en > es else "es"


def sintetizar(t, lengua=None, vel=165):
    """Devuelve (PCM de 16 bits, muestreo)."""
    with _cierre:
        m = _motor()
        _trozos.clear()
        m.espeak_SetVoiceByName(VOCES.get(lengua or idioma(t), "es-419").encode())
        m.espeak_SetParameter(1, vel, 0)
        b = t.encode("utf-8") + b"\0"
        m.espeak_Synth(b, ctypes.c_size_t(len(b)), 0, 1, 0, 1, None, None)
        m.espeak_Synchronize()
        return b"".join(_trozos), _fs


class Voz(QObject):
    """Dice un texto y avisa al terminar."""
    termino = Signal()

    def __init__(self, padre=None):
        super().__init__(padre)
        _motor()
        self.s = self.b = None

    def decir(self, t, lengua=None, vel=165):
        self._fin()
        d, fs = sintetizar(t, lengua, vel)
        f = QAudioFormat()
        f.setSampleRate(fs)
        f.setChannelCount(1)
        f.setSampleFormat(QAudioFormat.Int16)
        self.b = QBuffer(self)
        self.b.setData(QByteArray(d))
        self.b.open(QBuffer.ReadOnly)
        self.s = QAudioSink(QMediaDevices.defaultAudioOutput(), f, self)
        self.s.stateChanged.connect(self._estado)
        self.s.start(self.b)

    def _estado(self, e):
        if e == QAudio.IdleState and self.s:
            self._fin()
            self.termino.emit()

    def _fin(self):
        if self.s:
            s, self.s = self.s, None
            s.stateChanged.disconnect()
            s.stop()
            s.deleteLater()
            self.b.deleteLater()

    def callar(self):
        self._fin()
