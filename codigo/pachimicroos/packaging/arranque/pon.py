"""pon.py compilador oficial app.AppImage: cambia el arranque del AppImage por el de arranque.c."""
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

cc, ofi, app = sys.argv[1:]
aqui = Path(__file__).resolve().parent
t = Path(app + ".arranque")
subprocess.run([cc, "-target", "x86_64-linux-musl", "-static", "-Os", "-s", f'-DOFICIAL="{os.path.abspath(ofi)}"', "-o", t, aqui / "arranque.c"], check=True)


def largo(b):
    o, = struct.unpack_from("<Q", b, 40)
    z, n = struct.unpack_from("<HH", b, 58)
    return o + z * n


b = bytearray(t.read_bytes())
b[8:11] = b"AI\x02"
assert largo(b) == len(b), (largo(b), len(b))
with open(app, "rb") as f:
    f.seek(largo(f.read(64)))
    assert f.read(4) == b"hsqs", "no encuentro la imagen"
    f.seek(-4, 1)
    with open(t, "wb") as g:
        g.write(b)
        shutil.copyfileobj(f, g, 1 << 24)
os.chmod(t, 0o755)
os.replace(t, app)
