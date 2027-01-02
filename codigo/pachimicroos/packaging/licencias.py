"""Reúne las licencias dentro del AppDir: las de packaging/licencias, las de cada paquete de Python y las del sistema."""
import re
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
AD, PY = Path(sys.argv[1]), Path(sys.argv[2])
D = AD / "usr/share/pachimicroos/licencias"
shutil.copytree(RAIZ / "packaging/licencias", D, dirs_exist_ok=True)
shutil.copy2(RAIZ / "LICENSE.txt", D / "PachiMicroOS.txt")
for f in (AD / "usr/python/lib/python3.12/site-packages").glob("*.dist-info"):
    n = f.name.split("-")[0]
    for x in f.rglob("*"):
        if x.is_file() and re.search(r"(?i)licen[cs]e|copying|notice|authors", x.name):
            (D / "python" / n).mkdir(parents=True, exist_ok=True)
            shutil.copy2(x, D / "python" / n / (x.name if x.suffix else x.name + ".txt"))
for f in (PY / "lib/python3.12/LICENSE.txt",):
    if f.exists():
        shutil.copy2(f, D / "python/Python.txt")
s = AD / "usr/lib/licencias"
if s.exists():
    shutil.move(s, D / "sistema")
for n, r in (("PachiCut", "assets/pachicut/LICENSE"), ("glibc", "lib/codigo/cc/lib/libc/glibc/LICENSES"), ("libcxx", "lib/codigo/cc/lib/libcxx/LICENSE.TXT"), ("tipos-node", "assets/web/codigo/paquetes/@types/node/LICENSE")):
    shutil.copy2(RAIZ / r, D / (n + ".txt"))
