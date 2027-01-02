"""El modelo que reconoce la voz en PachiCut (Whisper small, 357 MB).

No va en el AppImage para que quepa en un solo archivo: se baja una vez, la primera que se piden
subtítulos, del APK de PachiCut para Android. Solo esa parte del APK, y se comprueba su huella.
"""
import hashlib
import os
import struct

from core.paths import data_dir, resource

APK = "https://github.com/SuperSnufkin/SuperSnufkin.github.io/releases/download/pachicut-1.0/pachicut-1.0.apk"
PIEZAS = {"encoder.onnx": (112442483, "4cbe7b22fa9026b843b60a68640c747de05bafb1a11b57edc0e66c232d9f33a9"),
          "decoder.onnx": (262226114, "acad50b5c782696e91b55914cc5ab4f756f1532f76e22aa6fc615f39fb69a8ee")}
TOTAL = sum(n for n, _ in PIEZAS.values())


def ruta(n):
    r = str(resource("assets", "pachicut", "modelo", n))
    return r if n not in PIEZAS or os.path.exists(r) else os.path.join(str(data_dir()), "pachicut", "modelo", n)


def falta():
    return [n for n, (z, _) in PIEZAS.items() if not os.path.exists(ruta(n)) or os.path.getsize(ruta(n)) != z]


def _donde(s):
    """Posición de cada pieza dentro del APK (un zip que las guarda sin comprimir)."""
    def lee(a, b):
        r = s.get(APK, headers={"Range": f"bytes={a}-{b}"}, timeout=30)
        r.raise_for_status()
        return r.content
    r = s.head(APK, allow_redirects=True, timeout=30)
    r.raise_for_status()
    n = int(r.headers["Content-Length"])
    fin = lee(n - 65600, n - 1)
    z, o = struct.unpack_from("<II", fin, fin.rindex(b"PK\5\6") + 12)
    c, p, v = lee(o, o + z - 1), 0, {}
    while p < len(c):
        a, b, k = struct.unpack_from("<HHH", c, p + 28)
        nom = c[p + 46:p + 46 + a].decode("utf-8", "replace").split("assets/modelo/")[-1]
        if nom in PIEZAS and struct.unpack_from("<H", c, p + 10)[0] == 0:
            q = struct.unpack_from("<I", c, p + 42)[0]
            v[nom] = q + 30 + sum(struct.unpack("<HH", lee(q + 26, q + 29)))
        p += 46 + a + b + k
    return v


def baja(avance):
    """avance(0..1). Si se corta, la siguiente vez sigue donde iba."""
    import requests
    fa = falta()
    if not fa:
        return
    s = requests.Session()
    s.headers["Accept-Encoding"] = "identity"
    pos, va = _donde(s), sum(z for n, (z, _) in PIEZAS.items() if n not in fa)
    for n in fa:
        z, h = PIEZAS[n]
        f = ruta(n)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        t = f + ".part"
        hay = os.path.getsize(t) if os.path.exists(t) else 0
        if hay > z:
            hay = 0
        if hay < z:
            with s.get(APK, headers={"Range": f"bytes={pos[n] + hay}-{pos[n] + z - 1}"}, stream=True, timeout=30) as r, open(t, "ab" if hay else "wb") as g:
                r.raise_for_status()
                if r.status_code != 206:
                    raise OSError("el servidor no dejó bajar solo el modelo")
                for b in r.iter_content(1 << 18):
                    g.write(b)
                    hay += len(b)
                    avance((va + hay) / TOTAL)
        m = hashlib.sha256()
        with open(t, "rb") as g:
            while b := g.read(1 << 22):
                m.update(b)
        if m.hexdigest() != h:
            os.remove(t)
            raise OSError("la descarga llegó dañada; intenta otra vez")
        os.replace(t, f)
        va += z
