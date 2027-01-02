"""Abrir enlaces y programas externos de forma segura dentro del .exe / AppImage."""
import os
import subprocess
import sys

IS_WIN = sys.platform.startswith("win")
# El AppImage define PACHI_APPDIR al arrancar.
APPDIR = os.environ.get("PACHI_APPDIR")
FROZEN = bool(APPDIR) or getattr(sys, "frozen", False)


def clean_env() -> dict:
    """Entorno para programas externos: el del usuario, sin las rutas internas del AppImage."""
    env = dict(os.environ)
    if FROZEN and not IS_WIN:
        for k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "QTWEBENGINEPROCESS_PATH", "PYTHONHOME",
                  "PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "PYTHONNOUSERSITE", "APPDIR", "APPIMAGE", "ARGV0", "OWD",
                  "PACHI_APPDIR", "QTWEBENGINE_CHROMIUM_FLAGS", "QTWEBENGINE_DISABLE_SANDBOX", "QT_XCB_GL_INTEGRATION", "QT_QUICK_BACKEND", "QT_SCALE_FACTOR", "TARGET_APPIMAGE", "APPIMAGE_EXTRACT_AND_RUN", "XKB_CONFIG_ROOT",
                  "FONTCONFIG_FILE", "ALSA_CONFIG_PATH", "SSL_CERT_FILE", "QT_QPA_PLATFORM"):
            orig = env.pop("PACHI_ORIG_" + k, None)
            if orig is not None:
                env[k] = orig
            else:
                env.pop(k, None)
    return env


def open_url(url, *args, **kwargs) -> bool:
    """Reemplazo de webbrowser.open que funciona dentro del AppImage."""
    try:
        if not IS_WIN and sys.platform != "darwin":
            subprocess.Popen(["xdg-open", str(url)], env=clean_env(),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        u = QUrl(str(url)) if "://" in str(url) else QUrl.fromLocalFile(str(url))
        return QDesktopServices.openUrl(u)
    except Exception:
        return False


def reabrir():
    """Abre otra vez PachiMicroOS; quien llama se cierra enseguida."""
    a = os.environ.get("APPIMAGE")
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    e = clean_env()
    if not FROZEN:
        e.pop("QT_SCALE_FACTOR", None)
    subprocess.Popen([a] if a and os.path.exists(a) else [os.path.join(APPDIR, "AppRun")] if APPDIR else [sys.executable, main], env=e, start_new_session=True)


def install():
    import webbrowser
    webbrowser.open = open_url
    webbrowser.open_new = open_url
    webbrowser.open_new_tab = open_url


def lib(nombre) -> str:
    """Ruta de una biblioteca propia (emuladores, motor RAW)."""
    from core.paths import resource
    return str(resource("lib", nombre))


def use_bundled_libs():
    """Que sounddevice use la PortAudio incluida en vez de buscarla en el sistema."""
    import ctypes.util
    original = ctypes.util.find_library

    def find_library(name):
        if name == "portaudio" and APPDIR:
            return os.path.join(APPDIR, "usr/lib/libportaudio.so.2")
        return original(name)

    ctypes.util.find_library = find_library
