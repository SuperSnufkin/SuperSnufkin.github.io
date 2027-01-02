"""Autoprueba de PachiMicroOS: funciona igual desde el código y dentro del .exe / AppImage.

    PachiMicroOS.exe --autoprueba [carpeta] [app1,app2,...]

Abre cada app cambiando de tema y guarda una captura de cada una. Después prueba
lo que más falla al empaquetar: reproducir un audio local, una radio por internet,
el micrófono y una página web. Deja el resultado en <carpeta>/informe.txt.
No toca tus ajustes: los guarda antes y los restaura al final.
"""
import math
import struct
import tempfile
import time
import traceback
import wave
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication, QMessageBox

from core import paths, settings, theme

RADIO_URL = "https://ice1.somafm.com/groovesalad-128-mp3"
WEB_URL = "https://supersnufkin.github.io/"


def _tone_wav():
    path = Path(tempfile.mkdtemp(prefix="pachi-")) / "autoprueba.wav"
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(22050)
        wf.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(2 * math.pi * 440 * i / 22050)))
                                for i in range(22050 * 2)))
    return path


class SelfTest:
    def __init__(self, app, launcher_cls, out=None, only=None):
        self.app = app
        self.out = Path(out) if out else paths.data_dir() / "autoprueba"
        self.out.mkdir(parents=True, exist_ok=True)
        self.lines = []
        self.errors = []
        sfile = Path(paths.data_file("settings.json"))
        self._settings_backup = sfile.read_bytes() if sfile.exists() else None
        self._sfile = sfile
        settings._load()["open_tabs"] = ["inicio"]

        QMessageBox.warning = staticmethod(self._warn)
        QMessageBox.critical = staticmethod(self._warn)
        QMessageBox.information = staticmethod(lambda *a, **k: 0)
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
        from PySide6.QtWidgets import QInputDialog
        QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
        QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))

        self.w = launcher_cls()
        self.w._no_save = True
        self.w.resize(1400, 860)
        self.w.show()
        from main import APPS  # import tardío: main ya está cargado
        self.ids = only or (["inicio"] + [a[0] for a in APPS])
        self.i = 0
        self.t0 = time.time()
        self.log(f"PachiMicroOS {paths.VERSION} · autoprueba · empaquetado={'sí' if __import__('core.system', fromlist=['x']).FROZEN else 'no'}")
        QTimer.singleShot(800, self._next_app)

    # ------------------------------------------------------------ util
    def log(self, msg):
        self.lines.append(msg)
        (self.out / "informe.txt").write_text("\n".join(self.lines) + "\n", encoding="utf-8")

    def _warn(self, parent, title, text, *a, **k):
        self.errors.append(f"{title}: {text}")
        self.log(f"  AVISO  {title}: {text}")
        return 0

    # ------------------------------------------------------------ apps
    def _next_app(self):
        themes = theme.ORDER
        if self.i > 0:
            prev = self.ids[self.i - 1]
            self.w.grab().save(str(self.out / f"{self.i - 1:02d}_{prev}_{themes[(self.i - 1) % len(themes)]}.png"))
        if self.i >= len(self.ids):
            self.log(f"Apps abiertas: {len(self.ids)} · avisos: {len(self.errors)}")
            QTimer.singleShot(300, self._media_tests)
            return
        app_id = self.ids[self.i]
        theme.apply(themes[self.i % len(themes)])
        try:
            self.w.open_app(app_id)
            self.log(f"  OK     {app_id}")
        except Exception:
            self.errors.append(app_id)
            self.log(f"  FALLO  {app_id}\n{traceback.format_exc()}")
        self.i += 1
        QTimer.singleShot(1500, self._next_app)

    # ------------------------------------------------------------ medios
    def _media_tests(self):
        self.log("Medios:")
        try:
            self._start_player()
        except Exception as e:
            self.log(f"  FALLO  QtMultimedia: {e}")
            self._mic_and_web()

    def _start_player(self):
        from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer

        outs = QMediaDevices.audioOutputs()
        self.log(f"  Salidas de audio: {len(outs)} ({QMediaDevices.defaultAudioOutput().description() or '—'})")
        self.audio = QAudioOutput()
        self.audio.setVolume(0.05)
        self.player = QMediaPlayer()
        self.player.setAudioOutput(self.audio)
        self._stage = "local"
        self._seen = 0
        self.player.errorOccurred.connect(lambda e, s="": self.log(f"  error QMediaPlayer: {self.player.errorString()}"))
        self.player.setSource(QUrl.fromLocalFile(str(_tone_wav())))
        self.player.play()
        QTimer.singleShot(2500, self._check_local)

    def _check_local(self):
        pos = self.player.position()
        self.log(f"  {'OK' if pos > 300 else 'FALLO':6} audio local (WAV): avanzó {pos} ms")
        self.player.stop()
        self.player.setSource(QUrl(RADIO_URL))
        self.player.play()
        QTimer.singleShot(9000, self._check_radio)

    def _check_radio(self):
        pos = self.player.position()
        st = self.player.mediaStatus().name
        self.log(f"  {'OK' if pos > 500 else 'FALLO':6} radio por internet (MP3): avanzó {pos} ms, estado {st}")
        self.player.stop()
        self._mic_and_web()

    def _mic_and_web(self):
        try:
            import numpy as np

            from core.sonido import Hilo
            h = Hilo(48000, 1, graba=True)
            rec = h.lee(24000)
            h.cierra()
            self.log(f"  OK     micrófono ({'PulseAudio/PipeWire' if h.sd is None else 'ALSA'}) · nivel máx {float(np.abs(rec).max()):.3f}")
        except Exception as e:
            self.log(f"  FALLO  micrófono: {e}")
        try:
            import soundfile  # noqa: F401
            self.log("  OK     soundfile (libsndfile)")
        except Exception as e:
            self.log(f"  FALLO  soundfile: {e}")
        self._web_test()

    def _web_test(self):
        from PySide6.QtWebEngineCore import QWebEnginePage
        self.page = QWebEnginePage()
        self._web_done = False

        def done(ok):
            if self._web_done:
                return
            self._web_done = True
            self.page.runJavaScript("document.title", 0, lambda t: self._finish(ok, t))

        self.page.loadFinished.connect(done)
        self.page.load(QUrl(WEB_URL))
        QTimer.singleShot(20000, lambda: done(False))

    def _finish(self, ok, title):
        self.log(f"  {'OK' if ok else 'FALLO':6} navegador (WebEngine): {title!r}")
        self.log(f"Tiempo total: {time.time() - self.t0:.0f} s")
        if self._settings_backup is not None:
            self._sfile.write_bytes(self._settings_backup)
            settings._load().clear()
            settings._load().update(__import__("json").loads(self._settings_backup))
        self.log("FIN")
        self.w._no_save = True
        if not self.w.close():
            self.log("AVISO: una pestaña no dejó cerrar la ventana")
        QApplication.instance().quit()
