#!/usr/bin/env python3
"""Arma el AppDir de PachiMicroOS: el programa, su Python y lo que Qt necesita, sin lo que no se usa.

    python3 packaging/arma.py PYTHON_RELOCATABLE SALIDA.AppDir CARPETA_BIBLIOTECAS

CARPETA_BIBLIOTECAS la prepara packaging/bibliotecas.py (paquetes de Ubuntu 18.04, para servir en distros viejas).
"""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PY, AD, BIB = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
VERSION = re.search(r'VERSION = "([^"]+)"', (RAIZ / "core/paths.py").read_text())[1]
# paquetes de Python que no usa nadie dentro de la suite
FUERA = {"ctranslate2", "ctranslate2.libs", "mastodon", "Mastodon.py", "pip", "pymupdf4llm", "tests", "share", "bin", "decorator", "dateutil", "google", "README.txt", "setuptools", "wheel", "licensing"}
MODULOS = "Core Gui Widgets Network Svg OpenGL OpenGLWidgets DBus PrintSupport Multimedia MultimediaWidgets Quick QuickWidgets Qml WebChannel WebEngineCore WebEngineWidgets Positioning".split()
PLUG = {"platforms": ["qxcb", "qwayland-egl", "qwayland-generic", "qoffscreen"], "imageformats": None, "iconengines": None, "multimedia": None, "networkinformation": None, "platforminputcontexts": ["composeplatforminputcontextplugin", "ibusplatforminputcontextplugin"],
        "platformthemes": ["qxdgdesktopportal"], "printsupport": None, "tls": None, "wayland-decoration-client": None, "wayland-graphics-integration-client": None, "wayland-shell-integration": None, "xcbglintegrations": None, "egldeviceintegrations": []}
QML = ["QtMultimedia", "QtQml", "QtQuick/Window", "QtQuick/qmldir", "QtQuick/libqtquick2plugin.so", "QtQuick/plugins.qmltypes", "QtQuick/Layouts", "QtQuick/Shapes", "QtQuick/Effects"]


def copia(a, b, *fuera):
    b.parent.mkdir(parents=True, exist_ok=True)
    if a.is_dir():
        shutil.copytree(a, b, symlinks=True, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyi", *fuera))
    elif a.exists() or a.is_symlink():
        shutil.copy2(a, b, follow_symlinks=False)


def necesita(f):
    r = subprocess.run(["readelf", "-d", str(f)], capture_output=True, text=True).stdout
    return re.findall(r"\(NEEDED\).*\[(.+?)\]", r)


def es_elf(f):
    try:
        with open(f, "rb") as x:
            return x.read(4) == b"\x7fELF"
    except OSError:
        return False


def programa():
    d = AD / "usr/share/pachimicroos"
    for n in ("apps", "core", "assets", "lib", "main.py", "pachimicroos_icon.png", "LICENSE.txt", "android"):
        copia(RAIZ / n, d / n)
    for f in (d / "lib/codigo").rglob("*"):
        if f.is_file() and es_elf(f):
            f.chmod(0o755)


def python():
    d = AD / "usr/python"
    for n in ("python3.12",):
        copia(PY / "bin" / n, d / "bin" / n)
    (d / "bin/python3").unlink(missing_ok=True)
    (d / "bin/python3").symlink_to("python3.12")
    for f in (PY / "lib").iterdir():
        if f.name.startswith("libncursesw"):
            copia(f, d / "lib" / f.name)
    L = d / "lib/python3.12"
    for f in (PY / "lib/python3.12").iterdir():
        if f.name not in ("site-packages", "test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "pydoc_data", "turtle.py", "__pycache__") and not f.name.startswith("config-3"):
            copia(f, L / f.name, "test", "tests", "_tkinter*", "_test*", "_ctypes_test*", "_xxtestfuzz*")
    S, T = PY / "lib/python3.12/site-packages", L / "site-packages"
    for f in S.iterdir():
        if f.name in FUERA or f.name == "__pycache__" or f.name == "PySide6" or any(f.name.lower().startswith(x.lower() + "-") for x in FUERA) or re.match(r"(ctranslate2|mastodon|python_dateutil|pip)", f.name, re.I):
            continue
        copia(f, T / f.name, "tests", "test", "*.a", "*.h", "*.pxd", "*.hpp", "libsherpa-onnx-c*-api.so", *(["layout"] if f.name == "pymupdf" else []))  # layout: modelos que no usamos
    qt(S / "PySide6", T / "PySide6")


def qt(s, t):
    for f in s.iterdir():
        if f.suffix == ".py" or f.name in ("support", "LICENSES") or re.match(r"lib(pyside6|pyside6qml)\.", f.name) or f.name.split(".")[0] in {"Qt" + m for m in MODULOS} and f.name.endswith(".so"):
            copia(f, t / f.name)
    q, u = s / "Qt", t / "Qt"
    for k, v in PLUG.items():
        for f in (q / "plugins" / k).glob("*.so"):
            if v is None or f.stem.removeprefix("lib") in v:
                copia(f, u / "plugins" / k / f.name)
    for n in QML:
        copia(q / "qml" / n, u / "qml" / n, "*.qmltypes", "designer")
    copia(q / "libexec/QtWebEngineProcess", u / "libexec/QtWebEngineProcess")
    for f in (q / "libexec").glob("qt.conf"):
        copia(f, u / "libexec/qt.conf")
    for f in (q / "resources").iterdir():
        if "devtools" not in f.name and ".debug." not in f.name:
            copia(f, u / "resources" / f.name)
    for f in (q / "translations").glob("*_es.qm"):
        copia(f, u / "translations" / f.name)
    for n in ("es", "es-419", "en-US"):
        copia(q / f"translations/qtwebengine_locales/{n}.pak", u / f"translations/qtwebengine_locales/{n}.pak")
    # solo las bibliotecas de Qt a las que llega lo anterior
    todas = {f.name: f for f in (q / "lib").iterdir() if ".so" in f.name}
    cola, listas = [f for f in t.rglob("*") if f.is_file() and es_elf(f)], set()
    while cola:
        for n in necesita(cola.pop()):
            if n in todas and n not in listas:
                listas.add(n)
                copia(todas[n], u / "lib" / n)
                cola.append(todas[n])


def bibliotecas():
    copia(BIB / "siempre", AD / "usr/lib")
    copia(BIB / "respaldo", AD / "usr/respaldo")
    copia(BIB / "respaldo.licencias", AD / "usr/lib/licencias")
    copia(BIB / "xkb", AD / "usr/share/X11/xkb")


def remata():
    d = AD / "usr/share"
    for n in ("applications", "icons/hicolor/256x256/apps", "metainfo"):
        (d / n).mkdir(parents=True, exist_ok=True)
    e = (RAIZ / "packaging/pachimicroos.desktop").read_text()
    (AD / "pachimicroos.desktop").write_text(e)
    (d / "applications/pachimicroos.desktop").write_text(e)
    for r in (AD / "pachimicroos.png", d / "icons/hicolor/256x256/apps/pachimicroos.png"):
        shutil.copy2(RAIZ / "packaging/pachimicroos.png", r)
    (AD / ".DirIcon").unlink(missing_ok=True)
    (AD / ".DirIcon").symlink_to("pachimicroos.png")
    shutil.copy2(RAIZ / "packaging/AppRun", AD / "AppRun")
    (AD / "AppRun").chmod(0o755)
    subprocess.run([sys.executable, "-I", str(RAIZ / "packaging/licencias.py"), str(AD), str(PY)], check=True)
    # los .pyc van hechos: el AppImage es de solo lectura y así arranca antes
    subprocess.run([str(AD / "usr/python/bin/python3.12"), "-I", "-m", "compileall", "-q", "-j4", "--invalidation-mode", "unchecked-hash", str(AD / "usr/python/lib/python3.12"), str(AD / "usr/share/pachimicroos")], stdout=subprocess.DEVNULL)


def aligera():
    """Quita los símbolos de depuración. Las carpetas .libs no se tocan: las retocó auditwheel y podrían romperse."""
    F = [f for f in (AD / "usr/python").rglob("*") if f.is_file() and not f.is_symlink() and not f.parent.name.endswith(".libs") and es_elf(f)]
    with ThreadPoolExecutor(4) as x:
        for f, r in zip(F, x.map(lambda f: subprocess.run(["strip", "--strip-unneeded", str(f)], capture_output=True, text=True), F)):
            if r.returncode:
                print("sin aligerar:", f.name, r.stderr.strip()[:120])


def falta():
    """Lo que algún binario pide y no viene dentro ni es del sistema base."""
    F = [f for f in AD.rglob("*") if f.is_file() and not f.is_symlink() and es_elf(f)]
    hay = {f.name for f in AD.rglob("*.so*")}
    base = re.compile(r"(ld-linux.*|lib(c|m|dl|rt|pthread|resolv|util|crypt|stdc\+\+|gcc_s|GL|EGL|GLX|GLdispatch|OpenGL|nsl)\.so\.?\d*|linux-vdso.*)")
    R = {}
    with ThreadPoolExecutor(4) as x:
        for f, n in zip(F, x.map(necesita, F)):
            for k in n:
                if k not in hay and not base.fullmatch(k):
                    R.setdefault(k, []).append(str(f.relative_to(AD)))
    return R


def vieja():
    """La glibc más nueva que pide algo de adentro: con esa o una posterior arranca."""
    F = [f for f in AD.rglob("*") if f.is_file() and not f.is_symlink() and es_elf(f)]

    def pide(f):
        r = subprocess.run(["readelf", "-W", "--version-info", str(f)], capture_output=True, text=True).stdout
        r = r.split("Version needs section")[-1] if "Version needs section" in r else ""
        return max((tuple(map(int, v.split("."))) for v in re.findall(r"Name: GLIBC_([\d.]+)", r)), default=(0,))
    with ThreadPoolExecutor(4) as x:
        return sorted(zip(x.map(pide, F), (str(f.relative_to(AD)) for f in F)), reverse=True)


if __name__ == "__main__":
    if "--revisa" in sys.argv:
        for k, v in sorted(falta().items()):
            print("FALTA", k, "←", v[0])
        print(*vieja()[:6], sep="\n")
        sys.exit()
    if AD.exists():
        shutil.rmtree(AD)
    with ThreadPoolExecutor(3) as x:
        for r in [x.submit(f) for f in (programa, python, bibliotecas)]:
            r.result()
    aligera()
    remata()
    for k, v in sorted(falta().items()):
        print("FALTA", k, "←", v[0], f"(y {len(v) - 1} más)" if len(v) > 1 else "")
    print("PachiMicroOS", VERSION, "en", AD)
