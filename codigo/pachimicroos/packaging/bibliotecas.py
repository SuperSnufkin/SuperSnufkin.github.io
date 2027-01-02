#!/usr/bin/env python3
"""Baja de Ubuntu 18.04 (glibc 2.27) las bibliotecas que Qt y el sonido piden y que una distro puede no traer.

    python3 -I packaging/bibliotecas.py SALIDA
"""
import gzip
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SAL = Path(sys.argv[1])
M = "http://archive.ubuntu.com/ubuntu/"
# van siempre: no dependen del controlador gráfico ni del sistema
SIEMPRE = """libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-util1 libxcb-render-util0 libxcb-xinerama0 libxcb-xkb1 libxkbcommon0 libxkbcommon-x11-0
 libnss3 libnspr4 libportaudio2 libxkbfile1 libjack-jackd2-0 libdb5.3""".split()
# solo si el sistema no las tiene
RESPALDO = """libpulse0 libasyncns0 libx11-6 libx11-xcb1 libxcb1 libxau6 libxdmcp6 libbsd0 libxext6 libxfixes3 libxi6 libxrandr2 libxrender1 libxtst6 libxcomposite1 libxdamage1 libxcb-dri3-0 libxcb-randr0 libxcb-render0 libxcb-shape0 libxcb-shm0 libxcb-sync1 libxcb-xfixes0 libxcb-glx0 libxshmfence1
 libfontconfig1 libfreetype6 libexpat1 libpng16-16 libuuid1 libdbus-1-3 libasound2 libdrm2 libgbm1 libglib2.0-0 libpcre3 libffi6 zlib1g libbz2-1.0 liblzma5 libsystemd0 libgcrypt20 libgpg-error0 liblz4-1 libudev1 libwayland-client0 libwayland-cursor0 libwayland-egl1 libwayland-server0
 libgssapi-krb5-2 libkrb5-3 libk5crypto3 libkrb5support0 libkeyutils1 libsndfile1 libflac8 libogg0 libvorbis0a libvorbisenc2 libstdc++6 libgcc1 libatomic1 libgl1 libglvnd0 libglx0 libegl1 libsqlite3-0 libapparmor1 libsamplerate0 libzstd1 libselinux1 libmount1 libblkid1 libcom-err2 libva2 libva-drm2 libva-x11-2 libvdpau1""".split()


def baja(u):
    with urllib.request.urlopen(u, timeout=60) as r:
        return r.read()


# la de 18.04 es demasiado vieja para Qt
DE_2004 = {"libfreetype6"}


def indice():
    P = {}
    for s in ("bionic", "bionic-updates", "bionic-security", "focal", "focal-updates"):
        for c in ("main", "universe"):
            for b in gzip.decompress(baja(f"{M}dists/{s}/{c}/binary-amd64/Packages.gz")).decode().split("\n\n"):
                d = dict(x.split(": ", 1) for x in b.splitlines() if ": " in x and x[0] != " ")
                if d.get("Package") in TODOS and s.startswith("focal") == (d["Package"] in DE_2004):
                    P[d["Package"]] = d  # el último gana: las actualizaciones
    return P


TODOS = set(SIEMPRE) | set(RESPALDO) | {"xkb-data"}
P = indice()
for n in TODOS - set(P):
    print("no está:", n)
T = Path(tempfile.mkdtemp())


def saca(n):
    b = baja(M + P[n]["Filename"])
    if hashlib.sha256(b).hexdigest() != P[n]["SHA256"]:
        raise SystemExit("huella incorrecta: " + n)
    (T / (n + ".deb")).write_bytes(b)
    subprocess.run(["dpkg-deb", "-x", T / (n + ".deb"), T / n], check=True)


with ThreadPoolExecutor(6) as x:
    list(x.map(saca, P))
if SAL.exists():
    shutil.rmtree(SAL)
for n in P:
    for f in (T / n).rglob("*.so*"):
        if "/gconv" in str(f) or "/alsa-lib" in str(f) or not f.exists() or f.is_dir():
            continue
        r = subprocess.run(["readelf", "-d", f], capture_output=True, text=True).stdout
        m = re.search(r"SONAME.*\[(.+?)\]", r)
        so = m[1] if m else f.name
        if f.name != so and not f.is_symlink() and (f.parent / so).exists():
            continue
        d = SAL / "siempre" if n in SIEMPRE else SAL / "respaldo" / so
        d.mkdir(parents=True, exist_ok=True)
        if not (d / so).exists():
            shutil.copy2(f.resolve(), d / so)
            (d / so).chmod(0o755)
    for f in (T / n / "usr/share/doc" / n).glob("copyright*"):
        (SAL / "siempre/licencias" if n in SIEMPRE else SAL / "respaldo.licencias").mkdir(parents=True, exist_ok=True)
        if f.exists():
            shutil.copy2(f.resolve(), (SAL / "siempre/licencias" if n in SIEMPRE else SAL / "respaldo.licencias") / (n + ".txt"))
# el mismo archivo con el nombre que le da Fedora
(SAL / "respaldo/libbz2.so.1").mkdir()
shutil.copy2(SAL / "respaldo/libbz2.so.1.0/libbz2.so.1.0", SAL / "respaldo/libbz2.so.1/libbz2.so.1")
for f in (SAL / "respaldo").glob("*gdb.py"):
    shutil.rmtree(f)
shutil.copytree(T / "xkb-data/usr/share/X11/xkb", SAL / "xkb", symlinks=True)
# buscan a sus vecinas al lado, y nunca a las del sistema
# libpulse pide libwrap, que pide una parte de glibc que Fedora ya no trae. Un cliente de sonido nunca la usa.
(SAL / "respaldo/libwrap.so.0").mkdir()
(T / "w.c").write_text("int allow_severity, deny_severity; void *request_init(void *r, ...) { return r; } void sock_host(void *r) { (void)r; } int hosts_access(void *r) { (void)r; return 0; }\n")
subprocess.run([*(sys.argv[2:] or ["cc"]), "-shared", "-fPIC", "-O2", "-Wl,-soname,libwrap.so.0", "-o", SAL / "respaldo/libwrap.so.0/libwrap.so.0", T / "w.c"], check=True)
# QtWebEngine pide una función de Mesa 21.1; en Debian 11 o Ubuntu 20.04 se pone esta en su lugar
(T / "g.c").write_text("""#define _GNU_SOURCE
#include <dlfcn.h>
int gbm_bo_get_fd_for_plane(void *bo, int plano) {
    int (*f)(void *) = (int (*)(void *))dlsym(RTLD_DEFAULT, "gbm_bo_get_fd");
    return plano || !f ? -1 : f(bo);
}
""")
subprocess.run([*(sys.argv[2:] or ["cc"]), "-shared", "-fPIC", "-O2", "-o", SAL / "siempre/libpachi-gbm.so", T / "g.c", "-ldl"], check=True)
for f in SAL.rglob("*.so*"):
    if f.is_dir():
        continue
    v = re.findall(r"GLIBC_2\.(\d+)", subprocess.run(["readelf", "-V", f], capture_output=True, text=True).stdout)
    if v and max(map(int, v)) > 28:
        print("pide una glibc nueva:", f.name, max(map(int, v)))
shutil.rmtree(T)
print(len(list((SAL / "siempre").glob("*.so*"))), "siempre ·", len(list((SAL / "respaldo").iterdir())), "de respaldo")
