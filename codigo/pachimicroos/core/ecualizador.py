"""Ecualizador de diez bandas para QMediaPlayer: toma el audio decodificado, lo filtra y lo manda a la salida."""
import numpy as np
from PySide6.QtCore import QObject
from PySide6.QtMultimedia import QAudioBufferOutput, QAudioFormat, QAudioSink, QMediaDevices

BANDAS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
AJUSTES = {"Plano": [0] * 10, "Graves": [6, 5, 4, 2, 0, 0, 0, 0, 0, 0], "Agudos": [0, 0, 0, 0, 0, 1, 2, 4, 5, 6], "Voz": [-3, -2, -1, 1, 3, 4, 3, 1, 0, -1],
           "Rock": [4, 3, 2, 0, -1, 0, 1, 2, 3, 3], "Jazz": [3, 2, 1, 2, -1, -1, 0, 1, 2, 3], "Electrónica": [5, 4, 1, 0, -2, 1, 0, 1, 4, 5], "Noche": [-4, -2, 0, 1, 2, 2, 1, 0, -2, -4]}
N, FS = 4096, 48000


class Filtro:
    """Filtro FIR por FFT con solape y suma. No cambia la fase de la música."""

    def __init__(self):
        self.h, self.cola = None, None

    def poner(self, db):
        if not any(db):
            self.h = None
            return
        f = np.fft.rfftfreq(N, 1 / FS)
        g = np.interp(np.log2(np.maximum(f, 10)), np.log2(BANDAS), db)
        g -= max(0, max(db)) * .6  # deja aire para que subir una banda no sature
        h = np.fft.fftshift(np.fft.irfft(10 ** (g / 20), N)) * np.hanning(N)
        self.h = h[N // 4: -N // 4].astype(np.float32)

    def __call__(self, x):
        if self.h is None:
            self.cola = None
            return x
        m = len(self.h)
        n = len(x) + m - 1
        L = 1 << (n - 1).bit_length()
        y = np.fft.irfft(np.fft.rfft(x, L, axis=0) * np.fft.rfft(self.h, L)[:, None], L, axis=0)[:n]
        if self.cola is not None and self.cola.shape[1] == x.shape[1]:
            k = min(len(self.cola), n)
            y[:k] += self.cola[:k]
        self.cola = y[len(x):].copy()
        return y[:len(x)]


class Ecualizador(QObject):
    """Se conecta a un QMediaPlayer solo cuando hay algo que ecualizar; si está plano, suena directo."""

    def __init__(self, player, salida):
        super().__init__(player)
        self.p, self.salida, self.db, self.filtro = player, salida, [0] * 10, Filtro()
        self.fmt = QAudioFormat()
        self.fmt.setSampleRate(FS)
        self.fmt.setChannelCount(2)
        self.fmt.setSampleFormat(QAudioFormat.Float)
        self.buf = self.sink = self.io = None
        self.pend = bytearray()
        salida.volumeChanged.connect(self._vol)
        salida.mutedChanged.connect(self._vol)
        player.playbackStateChanged.connect(self._estado)
        player.sourceChanged.connect(self._limpia)

    def poner(self, db):
        self.db = list(db)
        self.filtro.poner(self.db)
        if any(db) and not self.buf:
            self.buf = QAudioBufferOutput(self.fmt, self)
            self.buf.audioBufferReceived.connect(self._datos)
            self.p.setAudioBufferOutput(self.buf)  # en este orden: al revés Qt deja de entregar audio
            self.p.setAudioOutput(None)
            self._abre()
        elif not any(db) and self.buf:
            self.p.setAudioBufferOutput(None)
            self.p.setAudioOutput(self.salida)
            self.buf.deleteLater()
            self.buf = None
            self._cierra()

    def _abre(self):
        self._cierra()
        self.sink = QAudioSink(QMediaDevices.defaultAudioOutput(), self.fmt, self)
        self.sink.setBufferSize(FS * 8 // 3)
        self._vol()
        self.io = self.sink.start()

    def _cierra(self):
        if self.sink:
            self.sink.stop()
            self.sink.deleteLater()
        self.sink = self.io = None
        self.pend.clear()

    def _vol(self, *_):
        if self.sink:
            self.sink.setVolume(0 if self.salida.isMuted() else self.salida.volume())

    def _limpia(self, *_):
        self.pend.clear()
        self.filtro.cola = None

    def _estado(self, e):
        if self.sink:
            if e == self.p.PlaybackState.PlayingState:
                self.sink.resume()
            else:
                self.sink.suspend()

    def _datos(self, b):
        if not self.io or not b.isValid():
            return
        x = np.frombuffer(bytes(b.constData()), np.float32).reshape(-1, b.format().channelCount())
        y = np.clip(self.filtro(x), -1, 1).astype(np.float32)
        # el reproductor adelanta un poco de audio al empezar: lo que no cabe espera su turno
        self.pend += y.tobytes()
        k = self.io.write(bytes(self.pend[:self.sink.bytesFree() // 8 * 8]))
        if k > 0:
            del self.pend[:k]
        if len(self.pend) > FS * 8:
            del self.pend[:len(self.pend) - FS * 4]
