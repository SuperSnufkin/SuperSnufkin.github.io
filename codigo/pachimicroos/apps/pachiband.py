"""PachiBand: estudio con instrumentos grabados, micrófono, efectos y mezcla.

El estudio es una página propia (assets/web/ensayo) que suena con Web Audio; aquí se
guardan las canciones, se exporta, se convierte el audio y se escucha el teclado MIDI.
"""
import json
import os
import re
import tempfile
import time
import wave
from pathlib import Path

from PySide6.QtCore import QEventLoop, QObject, Qt, QTimer, QStandardPaths, Signal
from PySide6.QtWidgets import QVBoxLayout

from core import bus, local, theme
from core.midi import Midi
from core.paths import data_dir
from core.ui import Pagina, falla

HZ = 48000
_ID = re.compile(r"[a-z0-9]{1,24}")


def carpeta(*p):
    d = Path(data_dir(), "pachiband", *p)
    d.mkdir(parents=True, exist_ok=True)
    return d


def musica():
    d = Path(QStandardPaths.writableLocation(QStandardPaths.MusicLocation) or Path.home() / "Música", "PachiBand")
    d.mkdir(parents=True, exist_ok=True)
    return d


def _escribe(r, datos):
    """Nunca deja un archivo a medias."""
    t = r.with_name(r.name + ".tmp")
    t.write_bytes(datos)
    os.replace(t, r)


def _libre(nombre, ext):
    base = re.sub(r"[^\w \-.,()¡!¿?]", "", nombre).strip(" .") or "Canción"
    r, n = musica() / f"{base}.{ext}", 2
    while r.exists():
        r, n = musica() / f"{base} {n}.{ext}", n + 1
    return r


def a_wav(ruta):
    """Cualquier audio o video → WAV de una pista a 48 kHz."""
    import av
    import numpy as np
    r = os.path.join(tempfile.mkdtemp(prefix="pachi-band-"), "a.wav")
    with av.open(str(ruta)) as c, wave.open(r, "wb") as w:
        if not c.streams.audio:
            raise ValueError("ese archivo no tiene sonido")
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(HZ)
        m = av.AudioResampler("s16", "mono", HZ)
        total = 0
        for f in [*c.decode(audio=0), None]:
            for q in m.resample(f):
                a = q.to_ndarray()
                total += a.size
                if total > HZ * 60 * 30:
                    raise ValueError("el audio dura más de 30 minutos")
                w.writeframes(a.astype(np.int16).tobytes())
    datos = Path(r).read_bytes()
    os.unlink(r)
    os.rmdir(os.path.dirname(r))
    return datos


def convierte(wav, ruta, forma):
    import io
    import soundfile as sf
    a, hz = sf.read(io.BytesIO(wav), dtype="float32")
    if forma == "mp3":
        sf.write(ruta, a, hz, format="MP3", subtype="MPEG_LAYER_III", bitrate_mode="CONSTANT", compression_level=.2)
    elif forma == "ogg":
        # por trozos: libsndfile se cae con bloques enormes de Vorbis
        with sf.SoundFile(ruta, "w", hz, a.shape[1] if a.ndim > 1 else 1, format="OGG", subtype="VORBIS") as f:
            for i in range(0, len(a), 65536):
                f.write(a[i:i + 65536])
    else:
        sf.write(ruta, a, hz, format="FLAC", subtype="PCM_16")


class _Puerta(QObject):
    """Lleva a la ventana lo que la página pide desde los hilos del servidor."""
    pide = Signal(str, object)


puerta = None


def _sirve(metodo, ruta, datos):
    que, _, n = ruta.partition("/")
    if que in ("cancion", "audio"):
        ext = ".json" if que == "cancion" else ".wav"
        d = carpeta("canciones" if que == "cancion" else "audio")
        if not n:
            if que == "audio":
                return json.dumps([x.stem for x in d.glob("*.wav")])
            r = []
            for x in d.glob("*.json"):
                try:
                    r.append(json.loads(x.read_text()))
                except ValueError:
                    continue
            return json.dumps(r)
        if not _ID.fullmatch(n):
            raise ValueError("nombre no válido")
        r = d / (n + ext)
        if metodo == "PUT":
            return _escribe(r, datos)
        if metodo == "DELETE":
            return r.unlink(missing_ok=True)
        if not r.exists():
            raise FileNotFoundError(n)
        return r
    if que == "gustos":
        r = carpeta() / "gustos.json"
        if metodo == "PUT":
            return _escribe(r, datos)
        return r if r.exists() else "{}"
    if que == "importa":
        with tempfile.NamedTemporaryFile(prefix="pachi-band-", suffix=Path(n).suffix) as f:
            f.write(datos)
            f.flush()
            return a_wav(f.name)
    if que == "trae":  # un audio que otra app mandó abrir
        return a_wav(_cola.pop(n))
    if que == "exporta":
        forma, _, nombre = n.partition("/")
        if forma not in ("wav", "mp3", "flac", "ogg", "mid"):
            raise ValueError("formato no válido")
        r = _libre(nombre, forma)
        if forma in ("wav", "mid"):
            _escribe(r, datos)
        else:
            convierte(datos, str(r), forma)
        return str(r)
    if que == "di" and puerta:
        puerta.pide.emit(n, json.loads(datos or b"null"))
        return None
    raise FileNotFoundError(que)


_cola = {}
local.SERVICIOS["banda"] = _sirve


class PachiBand(Pagina):
    def __init__(self, padre=None):
        super().__init__(padre)
        global puerta
        self.listo, self.fin, self.al_abrir, self.cancion = False, False, [], None
        puerta = self.puerta = _Puerta(self)
        self.puerta.pide.connect(self._pide, Qt.QueuedConnection)
        self.v = local.vista(f"ensayo/index.html#{local.CLAVE}", lambda u: bus.abrir("navegador", "abrir_url", u))
        c = QVBoxLayout(self)
        c.setContentsMargins(0, 0, 0, 0)
        c.addWidget(self.v)
        self.setFocusProxy(self.v)
        self.midi = Midi(self)
        self.midi.llega.connect(self._midi)
        self.midi.cambio.connect(lambda n: self.js("midiHay", n))
        theme.manager.changed.connect(self._tema)
        self._tema()
        self.v.page().fullScreenRequested.connect(lambda q: q.reject())
        self.decir("Preparando el estudio…", "teclado, ratón y MIDI a la vez")

    # ---- página
    def js(self, f, *a):
        if self.listo:
            self.v.page().runJavaScript(f"{f}({','.join(json.dumps(x) for x in a)})")

    def _tema(self, *_):
        from PySide6.QtGui import QColor
        t = theme.current()
        self.v.page().setBackgroundColor(QColor(t["bg"]))
        self.js("tema", self._colores())

    @staticmethod
    def _colores():
        t = theme.current()
        return {k: t[k] for k in "bg pan up up2 line hair ac on ink dim alt warm onw danger".split()}

    def _midi(self, m):
        self.js("midiLlega", *m)

    def _pide(self, que, d):
        if que == "hola":
            self.listo = True
            self.js("tema", self._colores())
            self.js("midiHay", self.midi.nombres)
            if self.cancion:
                self.js("abreCancion", self.cancion)
            for r in self.al_abrir:
                self.abrir_ruta(r)
            self.al_abrir = []
        elif que == "estado":
            self.decir(d)
        elif que == "suena":
            # el estudio sigue sonando aunque se cambie de pestaña: Inicio lo muestra
            if not d:
                return self._calla()
            bus.suena(dict(app="pachiband", titulo=d["n"], artista="PachiBand", pixmap=None, pausa=lambda: self.js("pausa"), parar=lambda: self.js("pausa", False), estado=lambda: (d["p"], d["t"], True)))
        elif que == "cancion":
            bus.reciente("pachiband", d["n"], "abre", d["id"])
        elif que == "muestra":
            bus.abrir("archivos", "abrir_ruta", d)
        elif que == "oye":
            bus.abrir("musica", "reproducir_ruta", d)
        elif que == "fin":
            self.fin = True

    @staticmethod
    def _calla():
        if bus.actual and bus.actual.get("app") == "pachiband":
            bus.suena(None)

    def abre(self, i):
        """Abre una canción guardada."""
        if self.listo:
            self.js("abreCancion", i)
        else:
            self.cancion = i

    def abrir_ruta(self, r):
        """Mete un audio en la canción abierta, en una pista nueva."""
        for x in [r] if isinstance(r, (str, os.PathLike)) else r:
            if not self.listo:
                self.al_abrir.append(x)
                continue
            if not os.path.exists(x):
                falla(self, "Ese archivo ya no está en su lugar.")
                continue
            k = f"{time.time_ns():x}"
            _cola[k] = str(x)
            self.js("traeAudio", k, Path(x).stem)

    def closeEvent(self, e):
        global puerta
        if self.listo:
            # lo último que se tocó alcanza a guardarse
            self.v.page().runJavaScript("cierra()")
            lazo, t = QEventLoop(), QTimer()
            t.timeout.connect(lambda: self.fin and lazo.quit())
            t.start(20)
            QTimer.singleShot(4000, lazo.quit)
            lazo.exec(QEventLoop.ExcludeUserInputEvents)
            self.listo = False
        self.midi.cierra()
        self._calla()
        if puerta is self.puerta:
            puerta = None
        self.v.setPage(None)
        self.v.deleteLater()
        super().closeEvent(e)
