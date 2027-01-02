"""Rutas de PachiMicroOS: recursos empaquetados y carpeta única de datos del usuario.

- Recursos (iconos, fuentes): junto al código, o dentro del ejecutable de PyInstaller.
- Datos: %APPDATA%\\PachiMicroOS en Windows, ~/.local/share/PachiMicroOS en Linux.
"""
import os
import shutil
import sys
from pathlib import Path

APP_NAME = "PachiMicroOS"
VERSION = "4.0.1"


def resource_dir() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base)
    return Path(__file__).resolve().parent.parent


def resource(*parts) -> Path:
    return resource_dir().joinpath(*parts)


def data_dir() -> Path:
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    d = base / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def data_file(name: str) -> str:
    """Ruta (str) a un archivo dentro de la carpeta de datos."""
    return str(data_dir() / name)


# Archivos de la versión 2.x que vivían sueltos en el home del usuario.
_LEGACY = {
    ".pachi_browser_favoritos.json": "browser_favoritos.json",
    ".pachi_calendario.json": "calendario.json",
    ".pachi_mastodon_credentials.json": "mastodon_credentials.json",
    ".pachi_rss_feeds.json": "rss_feeds.json",
    ".pachi_rss_leidos.json": "rss_leidos.json",
}


def migrate_legacy_files() -> None:
    """Copia (sin borrar) los datos de PachiMicroOS 2.x a la nueva carpeta."""
    home = Path.home()
    for old, new in _LEGACY.items():
        src, dst = home / old, data_dir() / new
        if src.exists() and not dst.exists():
            try:
                shutil.copy2(src, dst)
            except OSError:
                pass


def system_font_dirs() -> list:
    """Carpetas de fuentes: las incluidas con PachiMicroOS y las del sistema (Windows y Linux)."""
    dirs = [str(resource("assets", "fonts"))]
    if sys.platform.startswith("win"):
        windir = os.environ.get("WINDIR", "C:/Windows")
        dirs += [os.path.join(windir, "Fonts"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
    else:
        dirs += [os.path.expanduser("~/.fonts"), os.path.expanduser("~/.local/share/fonts"),
                 "/usr/share/fonts", "/usr/local/share/fonts"]
    return dirs


def default_ttf():
    """Una fuente TTF que exista en cualquier sistema, para dibujar texto con Pillow."""
    candidates = [
        resource("assets", "fonts", "DejaVuSans.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "segoeui.ttf"),
        os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "arial.ttf"),
    ]
    for c in candidates:
        if os.path.isfile(str(c)):
            return str(c)
    return None


def memoria(nombre: str, tam: int):
    """Archivo de memoria compartida con otro proceso. Borra los que dejó un cierre forzado. Devuelve (ruta, mmap)."""
    import mmap
    import tempfile
    d = "/dev/shm" if os.access("/dev/shm", os.W_OK) else tempfile.gettempdir()
    for x in os.listdir(d):
        q = x.split("-")
        if q[0] == "pachi" and len(q) == 4 and q[2].isdigit() and not os.path.exists(f"/proc/{q[2]}"):
            try:
                os.unlink(os.path.join(d, x))
            except OSError:
                pass
    f, r = tempfile.mkstemp(prefix=f"pachi-{nombre}-{os.getpid()}-", dir=d)
    os.truncate(f, tam)
    m = mmap.mmap(f, tam)
    os.close(f)
    return r, m
