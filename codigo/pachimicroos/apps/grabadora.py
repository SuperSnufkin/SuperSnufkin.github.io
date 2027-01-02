"""Grabadora: graba del micrófono y guarda una lista para volver a oír."""
import os
import queue
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QPainter
from PySide6.QtMultimedia import QAudioFormat, QAudioOutput, QAudioSource, QMediaDevices, QMediaPlayer
from PySide6.QtWidgets import QComboBox, QInputDialog, QWidget

from core import bus, settings, theme
from core.buscador import plano
from core.paths import data_file
from core.ui import (Buscar, Fila, H, Icono, Onda, Pagina, V, bajo, btn, cabeza, card, confirma, cuando, dim, h2, ib, lab, menu, mmss, scroll, sw, tam, tarea, vaciar)

EXT = {".ogg", ".flac", ".wav", ".mp3", ".opus"}
FORMATOS = [("OGG, calidad alta", "ogg"), ("FLAC, sin pérdida", "flac"), ("WAV, sin comprimir", "wav"), ("MP3, para compartir", "mp3")]
META = data_file("grabaciones.json")


def carpeta():
    for n in ("Música", "Music"):
        if (Path.home() / n).is_dir():
            return Path.home() / n / "Grabaciones"
    return Path.home() / "Grabaciones"


def onda(ruta, n=90):
    """Forma de onda en n barras, leyendo por trozos."""
    import soundfile as sf
    with sf.SoundFile(ruta) as f:
        paso = max(1, f.frames // n)
        o = []
        for _ in range(n):
            x = f.read(min(paso, 4096), dtype="float32", always_2d=True)
            if not len(x):
                break
            o.append(float(np.abs(x).max()))
            if paso > 4096:
                f.seek(paso - 4096, sf.SEEK_CUR)
        m = max(o or [1]) or 1
        return [round(min(1, v / max(m, .05)), 3) for v in o], f.frames / f.samplerate * 1000


def quitar_ruido(x, fs):
    """Resta espectral: aprende el ruido de los momentos más callados y lo baja, sin silenciarlo del todo."""
    N, P = 1024, 256
    if len(x) < N * 8:
        return x
    v = np.hanning(N).astype(np.float32)
    o = np.zeros_like(x)
    for c in range(x.shape[1]):
        y = np.pad(x[:, c], (N, N))
        m = 1 + (len(y) - N) // P
        ruido, sal, peso = None, np.zeros(len(y), np.float32), np.zeros(len(y), np.float32)
        e = np.array([np.mean(y[i * P:i * P + N] ** 2) for i in range(m)])
        reales = np.flatnonzero(e > 1e-10)
        if not len(reales):
            return x
        calla = reales[np.argsort(e[reales])[:max(8, len(reales) // 12)]]
        ruido = np.mean([np.abs(np.fft.rfft(y[i * P:i * P + N] * v)) for i in calla[:200]], axis=0)
        g0 = np.ones(len(ruido))
        for i in range(m):
            F = np.fft.rfft(y[i * P:i * P + N] * v)
            a = np.abs(F)
            g = np.clip(1 - (1.6 * ruido / np.maximum(a, 1e-9)) ** 2, .08, 1)
            g0 = np.maximum(g, g0 * .75)  # suelta despacio: evita el sonido metálico
            sal[i * P:i * P + N] += np.fft.irfft(F * g0, N).astype(np.float32) * v
            peso[i * P:i * P + N] += v * v
        o[:, c] = (sal / np.maximum(peso, .05))[N:N + len(x)]
    return o


def saltar_silencios(x, fs, umbral=.012, deja=.35):
    b = int(fs * .05)
    n = len(x) // b
    if n < 4:
        return x
    alto = np.abs(x[:n * b]).reshape(n, -1).max(1) > umbral
    k = int(deja / .05)
    vivo = np.convolve(alto, np.ones(2 * k + 1), "same") > 0
    return x[:n * b].reshape(n, b, -1)[vivo].reshape(-1, x.shape[1]) if vivo.any() else x


class EnVivo(QWidget):
    """Onda que avanza mientras grabas, con las marcas encima."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(112)
        self.v, self.marcas, self.n = [], [], 0

    def meter(self, x):
        self.v.append(x)
        self.n += 1
        self.v = self.v[-400:]
        self.update()

    def limpia(self):
        self.v, self.marcas, self.n = [], [], 0
        self.update()

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        m = self.width() // 5
        v = self.v[-m:]
        v = [0] * (m - len(v)) + v
        for i, x in enumerate(v):
            h = max(3, min(1, x ** .6) * self.height())
            idx = self.n - m + i
            c = "warm" if idx in self.marcas else "ac" if x else "up2"
            p.fillRect(i * 5, int((self.height() - h) / 2), 3, int(h), QColor(t[c]))


class Medidor(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(9)
        self.db, self.pico = -60, -60

    def poner(self, db):
        self.db = max(db, self.db - 1.6)
        self.pico = max(db, self.pico - .4)
        self.update()

    def paintEvent(self, e):
        p, t = QPainter(self), theme.current()
        n = self.width() // 12
        for i in range(n):
            d = -60 + 60 * i / n
            c = QColor(t["danger" if d > -6 else "warm" if d > -18 else "ac"])
            if d >= self.db and not abs(d - self.pico) < 60 / n:
                c.setAlpha(60)
            p.fillRect(i * 12, 0, 9, 8, c)


class Grabadora(Pagina):
    def __init__(self):
        super().__init__()
        self.o = {"fmt": 0, "hz": 44100, "can": 1, "ruido": False, "sil": False, "mic": "", **(settings.get("grabadora") or {})}
        self.src = self.io = self.proc = None
        self.grabando = self.pausada = False
        self.cola, self.n, self.marcas, self.tmp = queue.Queue(), 0, [], None
        self.meta = bus.leer_json(META, {})
        self.dir = Path(self.o.get("dir") or carpeta())
        self.rol_i, self.rol_t = Icono("grabadora", 15, "dim"), lab("Lista para grabar", "b")
        self.que = dim("", corta=True)
        self.que.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.reloj = lab("00:00", "ac", z=72, w=800)
        self.reloj.setAlignment(Qt.AlignCenter)
        self.viva, self.med = EnVivo(), Medidor()
        self.b_1 = btn("Grabar", "grabadora", self.boton, "rec")
        self.b_2 = btn("Guardar", "ok", self.guardar, "warm")
        for b in (self.b_1, self.b_2):
            b.setMinimumHeight(46)
        self.b_m, self.b_x = btn("Marcar este momento", "pin", self.marcar, "ghost"), btn("Descartar", None, self.descartar, "peligro")
        g = card(H(self.rol_i, self.rol_t, (self.que, 1)), self.reloj, self.viva, 4, self.med, H(dim("-60 dB", z=-1), None, dim("-18", z=-1), None, dim("0", z=-1)), H((self.b_1, 1), (self.b_2, 1)), H(self.b_m, None, self.b_x), g=8, m=(20, 16, 20, 14))
        self.c_mic, self.c_fmt, self.c_hz, self.c_can = (QComboBox() for _ in range(4))
        self._mics()
        self.c_fmt.addItems([n for n, _ in FORMATOS])
        self.c_fmt.setCurrentIndex(self.o["fmt"])
        for h in (16000, 44100, 48000):
            self.c_hz.addItem(f"{h / 1000:g} kHz", h)
        self.c_hz.setCurrentIndex(self.c_hz.findData(self.o["hz"]))
        self.c_can.addItems(["Mono", "Estéreo"])
        self.c_can.setCurrentIndex(self.o["can"] - 1)
        self.c_mic.activated.connect(lambda _: (self._op("mic", self.c_mic.currentText()), self._pinta()))
        self.c_fmt.activated.connect(lambda i: self._op("fmt", i))
        self.c_hz.activated.connect(lambda i: self._op("hz", self.c_hz.itemData(i)))
        self.c_can.activated.connect(lambda i: self._op("can", i + 1))
        for c, n in ((self.c_mic, "Entrada"), (self.c_fmt, "Formato"), (self.c_hz, "Muestreo"), (self.c_can, "Canales")):
            c.setAccessibleName(n)
            c.setMinimumWidth(60)
        r, _ = sw("Quitar ruido de fondo", self.o["ruido"], lambda v: self._op("ruido", v), "Se aplica al guardar.")
        s, _ = sw("Saltar los silencios", self.o["sil"], lambda v: self._op("sil", v))
        izq = scroll(V(g, 4, h2("Ajustes de grabación"), H((self.c_mic, 1), (self.c_fmt, 1)), H((self.c_hz, 1), (self.c_can, 1)), r, s, None, g=10))
        izq.setFixedWidth(430)
        self.q = Buscar("Buscar grabación", lambda _: self._lista())
        self.orden = QComboBox()
        self.orden.addItems(["Más recientes", "Más antiguas", "Por nombre", "Más largas"])
        self.orden.activated.connect(lambda _: self._lista())
        self.l = V(g=0)
        der = V(H((self.q, 1), self.orden), (scroll(V(self.l, None)), 1), g=10)
        self.b_dir = btn("", "archivos", lambda: bajo(self.b_dir, menu(self, ("Abrir en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", str(self.dir))), ("Cambiar carpeta…", "lapiz", self._cambia_dir))))
        self.setLayout(V(cabeza("grabadora", self.b_dir), (H(izq, (der, 1), g=22), 1), g=8, m=(20, 8, 20, 14)))
        self.p = QMediaPlayer(self)
        self.sal = QAudioOutput(self)
        self.p.setAudioOutput(self.sal)
        self.p.positionChanged.connect(self._pos)
        self.p.playbackStateChanged.connect(lambda _: self._iconos())
        self.cual, self.filas = None, {}
        self.t = QTimer(self)
        self.t.timeout.connect(self._tic)
        self._pinta()
        self._lista()

    def _op(self, k, v):
        self.o[k] = v
        settings.set("grabadora", self.o)

    def _mics(self):
        self.c_mic.clear()
        for d in QMediaDevices.audioInputs():
            self.c_mic.addItem(d.description(), d)
        if not self.c_mic.count():
            self.c_mic.addItem("No hay micrófono", None)
        i = self.c_mic.findText(self.o["mic"])
        if i < 0:
            df = QMediaDevices.defaultAudioInput().id()
            i = next((j for j in range(self.c_mic.count()) if self.c_mic.itemData(j) and self.c_mic.itemData(j).id() == df), 0)
        self.c_mic.setCurrentIndex(i)

    def _cambia_dir(self):
        from core.ui import elegir_carpeta
        d = elegir_carpeta(self, "Carpeta de grabaciones", self.dir)
        if d:
            self.dir = Path(d)
            self._op("dir", d)
            self._lista()

    # ------------------------------------------------------------ grabar
    def _pinta(self):
        g, p = self.grabando, self.pausada
        self.rol_t.setText("Lista para grabar" if not g else "En pausa" if p else "Grabando")
        self.rol_i.poner("grabadora", "dim" if not g else "warm" if p else "danger")
        self.que.setText(self.c_mic.currentText())
        self.b_1.setText("Grabar" if not g else "Seguir" if p else "Pausa")
        self.b_1.tono("rec" if not g else "sec")
        self.b_1.icono("grabadora" if not g or p else "pausa")
        self.b_2.setVisible(g)
        for b in (self.b_m, self.b_x):
            b.setEnabled(g)
        for c in (self.c_mic, self.c_hz, self.c_can):
            c.setEnabled(not g)

    def boton(self):
        if not self.grabando:
            return self.empezar()
        self.pausada = not self.pausada
        self._pinta()

    def empezar(self):
        dev = self.c_mic.currentData()
        if dev is None:
            self._mics()
            dev = self.c_mic.currentData()
            if dev is None:
                return self.decir("No encuentro ningún micrófono. Conéctalo y vuelve a intentar.")
        import soundfile as sf
        f = QAudioFormat()
        f.setSampleRate(self.o["hz"])
        f.setChannelCount(self.o["can"])
        f.setSampleFormat(QAudioFormat.Int16)
        if not dev.isFormatSupported(f):
            f = dev.preferredFormat()
            f.setSampleFormat(QAudioFormat.Int16)
        self.fs, self.can = f.sampleRate(), f.channelCount()
        if bus.actual and bus.actual.get("parar"):
            bus.actual["parar"]()
        # se escribe a disco mientras grabas: si se va la luz no se pierde nada
        self.dir.mkdir(parents=True, exist_ok=True)
        self.tmp = self.dir / f".en-curso-{int(time.time())}.wav"
        self.wav = sf.SoundFile(str(self.tmp), "w", self.fs, self.can, "PCM_16")
        self.n, self.marcas, self.resto = 0, [], b""
        self.viva.limpia()
        self.src = QAudioSource(dev, f, self)
        self.io = self.src.start()
        if self.io is None or self.src.error() != self.src.error().NoError:
            self.wav.close()
            self.tmp.unlink(missing_ok=True)
            self.src = None
            return self.decir("El sistema no dejó abrir el micrófono")
        self.grabando, self.pausada = True, False
        self.t.start(40)
        self._pinta()
        self.decir("Grabando")

    def _tic(self):
        d = bytes(self.io.readAll()) if self.io else b""
        d = self.resto + d
        k = len(d) // (2 * self.can) * 2 * self.can
        self.resto, d = d[k:], d[:k]
        if not d:
            self.med.poner(-60)
            return
        x = np.frombuffer(d, np.int16)
        pico = float(np.abs(x.astype(np.int32)).max()) / 32768
        self.med.poner(20 * np.log10(max(pico, 1e-3)))
        if self.pausada:
            return
        self.wav.write(x.reshape(-1, self.can))
        self.n += len(x) // self.can
        self.viva.meter(pico)
        s = self.n // self.fs
        t = f"{s // 60:02}:{s % 60:02}" if s < 3600 else f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}"
        if t != self.reloj.text():
            self.reloj.setText(t)

    def marcar(self):
        if not self.grabando:
            return
        self.marcas.append(int(self.n / self.fs * 1000))
        self.viva.marcas.append(self.viva.n)
        self.decir(f"Marca en {mmss(self.marcas[-1])}")

    def _para(self):
        self.t.stop()
        if self.src:
            self._tic()
            self.src.stop()
            self.src.deleteLater()
        self.src = self.io = None
        self.grabando = self.pausada = False
        self.wav.close()
        self.reloj.setText("00:00")
        self.med.db = self.med.pico = -60
        self.med.update()
        self._pinta()

    def descartar(self, pregunta=True):
        if not self.grabando:
            return
        if pregunta and self.n > self.fs * 3 and not confirma(self, "Descartar", "¿Borrar lo que llevas grabado?", "Descartar"):
            return
        self._para()
        self.viva.limpia()
        self.tmp.unlink(missing_ok=True)
        self.decir("Grabación descartada")

    def guardar(self, nombre=None):
        if not self.grabando:
            return
        self._para()
        tmp, marcas = self.tmp, self.marcas
        if not self.n:
            tmp.unlink(missing_ok=True)
            return self.decir("No llegó sonido del micrófono")
        ext, ruido, sil = FORMATOS[self.o["fmt"]][1], self.o["ruido"], self.o["sil"]
        base = nombre or time.strftime("Grabación %Y-%m-%d %H.%M.%S")
        dest = self.dir / f"{base}.{ext}"
        self.decir("Guardando…")

        def f():
            import soundfile as sf
            x, fs = sf.read(str(tmp), dtype="float32", always_2d=True)
            if ruido:
                x = quitar_ruido(x, fs)
            if sil:
                x = saltar_silencios(x, fs)
            fm = dict(ogg=("OGG", "VORBIS"), flac=("FLAC", "PCM_16"), wav=("WAV", "PCM_16"), mp3=("MP3", "MPEG_LAYER_III"))[ext]
            with sf.SoundFile(str(dest), "w", fs, x.shape[1], fm[1], format=fm[0], **({"compression_level": .35} if ext in ("ogg", "mp3") else {})) as o:
                for i in range(0, len(x), 65536):  # por trozos: libsndfile se cae con bloques enormes en OGG
                    o.write(x[i:i + 65536])
            tmp.unlink(missing_ok=True)
            return str(dest)

        def ok(r):
            if marcas and not sil:
                self.meta[r] = {"marcas": marcas}
                bus.guardar_json(META, self.meta)
            self.viva.limpia()
            self.decir(f"Guardada: {os.path.basename(r)}")
            bus.reciente("grabadora", Path(r).stem, "reproducir", r)
            self._lista()
        tarea(f, ok, lambda e: self.decir(f"No se pudo convertir ({e}). Tu grabación sigue en {tmp}"), self)

    # ------------------------------------------------------------ lista
    def _lista(self):
        q, o = plano(self.q.text()), []
        self.b_dir.setText(str(self.dir).replace(str(Path.home()), "~"))
        try:
            for e in os.scandir(self.dir):
                if e.is_file() and os.path.splitext(e.name)[1].lower() in EXT and not e.name.startswith(".") and q in plano(e.name):
                    s = e.stat()
                    o.append((e.path, s.st_mtime, s.st_size))
        except OSError:
            pass
        k = self.orden.currentIndex()
        o.sort(key=[lambda x: -x[1], lambda x: x[1], lambda x: plano(os.path.basename(x[0])), lambda x: -self.meta.get(x[0], {}).get("d", 0)][k])
        vaciar(self.l)
        self.filas, dia = {}, None
        for r, t, n in o[:400]:
            if k < 2:
                d = cuando(t)
                d = "hoy" if ":" in d else d
                if d != dia:
                    dia = d
                    self.l.addSpacing(6)
                    self.l.addWidget(h2(d))
            self.l.addWidget(self._fila(r, t, n))
        if not o:
            self.l.addWidget(dim("No hay grabaciones con ese nombre." if q else "Aquí aparecerán tus grabaciones. Aprieta Grabar para hacer la primera.", wrap=True))
        self.decir(f"{len(o)} grabaci{'ón' if len(o) == 1 else 'ones'} · {self.dir}")

    def _fila(self, r, t, n):
        b = ib("play", "Reproducir", lambda: self.reproducir(r), "sec", 38)
        on = Onda(34, (), lambda f: self._salta(r, f))
        du = lab("")
        du.setFixedWidth(64)
        du.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        m = self.meta.get(r, {})
        ma = m.get("marcas", [])
        pu = ib("puntos", "Más opciones", lambda: bajo(pu, self._menu(r)), d=30)
        f = Fila(b, (V(lab(Path(r).stem, "b", corta=True), dim(f"{time.strftime('%H:%M', time.localtime(t))} · {tam(n)}" + (f" · {len(ma)} marca{'s' if len(ma) > 1 else ''}" if ma else ""), corta=True), g=1), 4), (on, 5), du, pu, linea=True, g=12)
        f.menu.connect(lambda p: self._menu(r).exec(p))
        f.doble.connect(lambda: self.reproducir(r))
        self.filas[r] = (b, on, f)

        def pon(x):
            on.poner(x[0])
            du.setText(mmss(x[1]))
            if self.meta.get(r, {}).get("o") != x[0]:
                self.meta[r] = {**self.meta.get(r, {}), "o": x[0], "d": x[1], "m": t}
                bus.guardar_json(META, self.meta)
        if m.get("o") and m.get("m") == t:
            pon((m["o"], m["d"]))
        else:
            tarea(lambda: onda(r), pon, None, f)
        return f

    def _menu(self, r):
        ms = self.meta.get(r, {}).get("marcas", [])
        return menu(self, ("Reproducir", "play", lambda: self.reproducir(r)), *[(f"Ir a la marca {i + 1}, {mmss(x)}", "pin", lambda x=x: (self.reproducir(r, True), self.p.setPosition(x))) for i, x in enumerate(ms)], None,
                    ("Cambiar nombre…", "lapiz", lambda: self._nombre(r)), ("Exportar como…", "baja", lambda: self._exporta(r)), ("Mostrar en Archivos", "archivos", lambda: bus.abrir("archivos", "abrir_ruta", r)), None, ("Mover a la papelera", "basura", lambda: self._borra(r)))

    def _nombre(self, r):
        n, ok = QInputDialog.getText(self, "Cambiar nombre", "Nombre:", text=Path(r).stem)
        n = n.strip().replace("/", "-")
        d = Path(r).with_name(n + Path(r).suffix)
        if ok and n and str(d) != r:
            if d.exists():
                return self.decir("Ya hay una grabación con ese nombre")
            self._suelta(r)
            os.rename(r, d)
            if r in self.meta:
                self.meta[str(d)] = self.meta.pop(r)
                bus.guardar_json(META, self.meta)
            self._lista()

    def _exporta(self, r):
        from core.ui import guardar_como
        d = guardar_como(self, "Exportar", str(Path(r).with_suffix(".mp3")), "MP3 (*.mp3);;FLAC (*.flac);;WAV (*.wav);;OGG (*.ogg)")
        if d:
            def f():
                import soundfile as sf
                x, fs = sf.read(r, dtype="float32", always_2d=True)
                with sf.SoundFile(d, "w", fs, x.shape[1]) as o:
                    for i in range(0, len(x), 65536):
                        o.write(x[i:i + 65536])
            tarea(f, lambda _: self.decir(f"Exportada: {d}"), lambda e: self.decir(f"No se pudo exportar: {e}"), self)

    def _suelta(self, r):
        if self.cual == r:
            self.p.stop()
            self.p.setSource(QUrl())
            self.cual = None

    def _borra(self, r):
        from send2trash import send2trash
        self._suelta(r)
        try:
            send2trash(r)
        except Exception as e:
            return self.decir(f"No se pudo mover a la papelera: {e}")
        self._lista()
        self.decir("En la papelera: puedes recuperarla desde Archivos")

    def reproducir(self, r, fuerza=False):
        if not os.path.exists(r):
            return self.decir("Esa grabación ya no está")
        if self.cual != r:
            self.cual = r
            self.p.setSource(QUrl.fromLocalFile(r))
            self.p.play()
            bus.suena(dict(app="grabadora", titulo=Path(r).stem, artista="Grabadora", pixmap=None, pausa=lambda: self.reproducir(r), parar=self.p.pause, estado=lambda: (self.p.position(), self.p.duration(), self.p.playbackState() == QMediaPlayer.PlayingState)))
        elif self.p.playbackState() == QMediaPlayer.PlayingState and not fuerza:
            self.p.pause()
        else:
            self.p.play()
        for k, (_, on, f) in self.filas.items():
            on.poner(f=0)
            f.marcar(k == r)

    def _salta(self, r, f):
        if self.cual != r:
            self.reproducir(r)
        QTimer.singleShot(60, lambda: self.p.setPosition(int(f * self.p.duration())))

    def _pos(self, ms):
        x = self.filas.get(self.cual)
        if x and self.p.duration():
            x[1].poner(f=ms / self.p.duration())

    def _iconos(self):
        for k, (b, _, _) in self.filas.items():
            on = k == self.cual and self.p.playbackState() == QMediaPlayer.PlayingState
            b.icono("pausa" if on else "play", "Pausar" if on else "Reproducir")
            b.tono("pri" if on else "sec")
        bus.bus.sonando.emit()

    def closeEvent(self, e):
        if self.grabando:
            self.guardar()  # cerrar la pestaña no tira lo grabado
        self.p.stop()
        super().closeEvent(e)
