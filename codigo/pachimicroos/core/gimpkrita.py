"""Abre con sus capas los archivos de GIMP (.xcf), Krita (.kra) y Photoshop (.psd)."""
import io
import os
import struct
import zipfile
import zlib
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image
from PySide6.QtCore import QByteArray, QPoint
from PySide6.QtGui import QImage, QPainter

from core import foto
from core import lienzo as Z

EXT = (".xcf", ".kra", ".krz", ".psd")
# modos de GIMP (viejos y de la 2.10 en adelante) y de Krita, al índice de los nuestros
M_XCF = {3: 1, 4: 2, 5: 3, 6: 10, 7: 11, 9: 4, 10: 5, 16: 7, 17: 6, 18: 8, 19: 9, 23: 3, 30: 1, 31: 2, 32: 10, 33: 11, 35: 4, 36: 5, 42: 7, 43: 6, 44: 8, 45: 9}
M_KRA = {"multiply": 1, "screen": 2, "overlay": 3, "darken": 4, "lighten": 5, "burn": 6, "dodge": 7, "hard_light": 8, "soft_light": 9, "soft_light_svg": 9, "diff": 10, "add": 11, "linear_dodge": 11}


def _srgb(a):
    """De luz lineal (0 a 1) a sRGB."""
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - .055)


def _qimage(a):
    """RGBA de 8 bits sin multiplicar -> QImage de capa."""
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format_RGBA8888).convertToFormat(Z.FMT)


def _poner(d, q, x, y):
    """Coloca un pedazo en una capa del tamaño del documento."""
    if (x, y, q.width(), q.height()) == (0, 0, d[0], d[1]):
        return q
    n = Z.vacia(*d)
    p = QPainter(n)
    p.setCompositionMode(QPainter.CompositionMode_Source)
    p.drawImage(QPoint(x, y), q)
    p.end()
    return n


def _masc(d, g, x, y, fuera=0):
    """Máscara gris de 8 bits, a la medida del documento."""
    m = np.full((d[1], d[0]), fuera, np.uint8)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(d[0], x + g.shape[1]), min(d[1], y + g.shape[0])
    if x1 > x0 and y1 > y0:
        m[y0:y1, x0:x1] = g[y0 - y:y1 - y, x0 - x:x1 - x]
    return Z.gris(m)


def _doc(w, h, ruta, capas, i=None):
    if not capas:
        raise ValueError("el archivo no tiene capas que se puedan leer")
    d = Z.Doc(w, h, nombre=os.path.basename(ruta), ruta=ruta)
    d.capas = capas
    d.i = len(capas) - 1 if i is None else min(max(0, i), len(capas) - 1)
    d.recomponer()
    return d


# ---------------------------------------------------------------- GIMP
class _Xcf:
    def __init__(self, ruta):
        self.b = open(ruta, "rb").read()
        if self.b[:9] != b"gimp xcf ":
            raise ValueError("no es un archivo de GIMP")
        v = self.b[9:13]
        self.v = 0 if v == b"file" else int(v[1:])
        self.o = 14
        self.w, self.h, self.tipo = self.u(), self.u(), self.u()
        self.pre = 150
        if self.v >= 4:
            p = self.u()
            self.pre = p if self.v >= 7 else {0: 150, 1: 250, 2: 350, 3: 500, 4: 600}.get(p, 150) if self.v == 4 else p
        self.pal, self.comp = None, 1
        for t, d in self.props():
            if t == 1:
                n = struct.unpack(">I", d[:4])[0]
                self.pal = np.frombuffer(d[4:4 + 3 * n], np.uint8).reshape(-1, 3)
            elif t == 17:
                self.comp = d[0]

    def u(self):
        self.o += 4
        return struct.unpack_from(">I", self.b, self.o - 4)[0]

    def ptr(self):
        if self.v < 11:
            return self.u()
        self.o += 8
        return struct.unpack_from(">Q", self.b, self.o - 8)[0]

    def txt(self):
        n = self.u()
        self.o += n
        return self.b[self.o - n:self.o - 1].decode("utf-8", "replace") if n else ""

    def props(self):
        o = []
        while True:
            t, n = self.u(), self.u()
            if t == 0:
                return o
            o.append((t, self.b[self.o:self.o + n]))
            self.o += n

    def punteros(self):
        o = []
        while (p := self.ptr()):
            o.append(p)
        return o

    def _rle(self, o, n, bpp):
        b, s = self.b, np.empty((bpp, n), np.uint8)
        for c in range(bpp):
            f, k = s[c], 0
            while k < n:
                x = b[o]
                o += 1
                if x <= 127:
                    if x == 127:
                        m = b[o] << 8 | b[o + 1]
                        o += 2
                    else:
                        m = x + 1
                    f[k:k + m] = b[o]
                    o += 1
                else:
                    if x == 128:
                        m = b[o] << 8 | b[o + 1]
                        o += 2
                    else:
                        m = 256 - x
                    f[k:k + m] = np.frombuffer(b, np.uint8, m, o)
                    o += m
                k += m
        return s.T

    def pixeles(self, p):
        """Arreglo h × w × bytes de una jerarquía de cuadros."""
        self.o = p
        w, h, bpp = self.u(), self.u(), self.u()
        self.o = self.ptr()
        self.o += 8
        ts = self.punteros()
        o = np.zeros((h, w, bpp), np.uint8)
        k = 0
        for y in range(0, h, 64):
            for x in range(0, w, 64):
                tw, th = min(64, w - x), min(64, h - y)
                n, q = tw * th, ts[k]
                if self.comp == 0:
                    t = np.frombuffer(self.b, np.uint8, n * bpp, q).reshape(n, bpp)
                elif self.comp == 2:
                    t = np.frombuffer(zlib.decompressobj().decompress(self.b[q:q + n * bpp * 2 + 4096]), np.uint8, n * bpp).reshape(n, bpp)
                else:
                    t = self._rle(q, n, bpp)
                o[y:y + th, x:x + tw] = t.reshape(th, tw, bpp)
                k += 1
        return o

    def a8(self, a, canales, alfa):
        """Cualquier precisión -> 8 bits. Los canales de color en lineal pasan a sRGB."""
        P = self.pre
        t = {1: "u1", 2: "u2", 3: "u4", 5: "f2", 6: "f4", 7: "f8"}[P // 100]
        lin = P % 100 < 50
        if t == "u1" and not lin:
            return a
        a = np.ascontiguousarray(a).view((">" if self.v >= 12 else "<") + t if t != "u1" else t).reshape(a.shape[0], a.shape[1], canales).astype(np.float32)
        if t[0] == "u":
            a /= {"u1": 255, "u2": 65535, "u4": 4294967295}[t]
        if lin:
            n = canales - 1 if alfa else canales
            a[..., :n] = _srgb(a[..., :n])
        return (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)


def abrir_xcf(ruta):
    x = _Xcf(ruta)
    d, capas, grupos, act = (x.w, x.h), [], {}, None
    ls = x.punteros()
    for n, p in enumerate(ls):
        x.o = p
        x.u(), x.u()
        tipo, nombre, op, modo, ver, ap, xy, grupo, camino, alfa = x.u(), x.txt(), 1.0, 0, True, True, (0, 0), False, None, False
        for t, v in x.props():
            if t == 6 and op == 1.0:
                op = struct.unpack(">I", v)[0] / 255
            elif t == 33:
                op = struct.unpack(">f", v)[0]
            elif t == 7:
                modo = struct.unpack(">I", v)[0]
            elif t == 8:
                ver = struct.unpack(">I", v)[0] != 0
            elif t == 2:
                act = n
            elif t == 10:
                alfa = struct.unpack(">I", v)[0] != 0
            elif t == 11:
                ap = struct.unpack(">I", v)[0] != 0
            elif t == 15:
                xy = struct.unpack(">ii", v)
            elif t == 29:
                grupo = True
            elif t == 30:
                camino = struct.unpack(f">{len(v) // 4}I", v)
        h, m = x.ptr(), x.ptr()
        camino = camino or (n,)
        for k in range(1, len(camino)):  # lo que aporta cada grupo que la contiene
            g = grupos.get(camino[:k])
            if g:
                op, ver = op * g[0], ver and g[1]
        if grupo:
            grupos[camino] = (op, ver)
            continue
        a = x.pixeles(h)
        c, al = {0: (3, 0), 1: (4, 1), 2: (1, 0), 3: (2, 1), 4: (1, 0), 5: (2, 1)}[tipo]
        if tipo < 4:
            a = x.a8(a, c, al)
        o = np.full((a.shape[0], a.shape[1], 4), 255, np.uint8)
        if tipo < 2:
            o[..., :c] = a
        elif tipo < 4:
            o[..., :3] = a[..., :1]
        else:
            o[..., :3] = x.pal[np.minimum(a[..., 0], len(x.pal) - 1)]
        if al and tipo > 1:
            o[..., 3] = a[..., 1]
        cp = Z.Capa(nombre, _poner(d, _qimage(o), *xy), round(op * 100), M_XCF.get(modo, 0), ver)
        cp.alfa = alfa
        if m:
            x.o = m
            x.u(), x.u(), x.txt(), x.props()
            g = x.a8(x.pixeles(x.ptr()), 1, False)[..., 0]
            if ap:
                cp.masc = _masc(d, g, *xy)
        capas.insert(0, cp)
        if act == n:
            act = cp
    return _doc(*d, ruta, capas, capas.index(act) if isinstance(act, Z.Capa) else None)


# ---------------------------------------------------------------- Krita
def _lzf(b, n):
    o, i, L = bytearray(), 0, len(b)
    while i < L:
        c = b[i]
        i += 1
        if c < 32:
            o += b[i:i + c + 1]
            i += c + 1
        else:
            l, r = c >> 5, (c & 31) << 8
            if l == 7:
                l += b[i]
                i += 1
            r = len(o) - r - b[i] - 1
            i += 1
            l += 2
            if r + l <= len(o):
                o += o[r:r + l]
            else:  # se copia a sí mismo: un patrón que se repite
                p = bytes(o[r:])
                o += (p * (l // len(p) + 1))[:l]
    if len(o) != n:
        raise ValueError("cuadro dañado")
    return bytes(o)


def _krita(b, w, h, x0, y0, fondo):
    """Cuadros de una capa de Krita -> arreglo h × w × bytes por píxel."""
    o, cab = 0, {}
    while True:
        e = b.index(b"\n", o)
        k, v = b[o:e].split()
        o = e + 1
        cab[k] = int(v)
        if k == b"DATA":
            break
    tw, th, ps = cab[b"TILEWIDTH"], cab[b"TILEHEIGHT"], cab[b"PIXELSIZE"]
    a = np.empty((h, w, ps), np.uint8)
    a[:] = np.frombuffer(fondo[:ps].ljust(ps, b"\0"), np.uint8)
    for _ in range(cab[b"DATA"]):
        e = b.index(b"\n", o)
        x, y, _, n = b[o:e].split(b",")
        x, y, n = int(x) + x0, int(y) + y0, int(n)
        o = e + 1
        t, o = b[o:o + n], o + n
        cx, cy, fx, fy = max(0, x), max(0, y), min(w, x + tw), min(h, y + th)
        if fx <= cx or fy <= cy:
            continue
        q = np.frombuffer(_lzf(t[1:], tw * th * ps), np.uint8).reshape(ps, -1).T if t[0] == 1 else np.frombuffer(t, np.uint8, tw * th * ps, 1)
        a[cy:fy, cx:fx] = q.reshape(th, tw, ps)[cy - y:fy - y, cx - x:fx - x]
    return a


def _color_kra(a, esp):
    """Del espacio de color de Krita a RGBA de 8 bits."""
    if esp == "RGBA":
        return a[..., [2, 1, 0, 3]]
    if esp == "RGBA16":
        return (a.view("<u2")[..., [2, 1, 0, 3]] >> 8).astype(np.uint8)
    if esp in ("RGBAF16", "RGBAF32"):
        f = a.view("<f2" if esp == "RGBAF16" else "<f4").astype(np.float32)
        return (np.concatenate([_srgb(f[..., :3]), np.clip(f[..., 3:], 0, 1)], -1) * 255 + .5).astype(np.uint8)
    if esp in ("GRAYA", "GRAYA16"):
        g = a if esp == "GRAYA" else (a.view("<u2") >> 8).astype(np.uint8)
        return g[..., [0, 0, 0, 1]]
    if esp == "CMYK":
        c = a[..., :4].astype(np.uint16)
        k = 255 - c[..., 3:4]
        return np.concatenate([((255 - c[..., :3]) * k // 255).astype(np.uint8), a[..., 4:5]], -1)
    raise ValueError(f"espacio de color {esp}")


def abrir_kra(ruta):
    with zipfile.ZipFile(ruta) as z:
        ns = set(z.namelist())
        raiz = ET.fromstring(z.read("maindoc.xml"))
        pre = raiz.tag[:raiz.tag.index("}") + 1] if "}" in raiz.tag else ""
        im = raiz.find(f".//{pre}IMAGE")
        w, h, base = int(im.get("width")), int(im.get("height")), im.get("name")
        d, capas, falta, act = (w, h), [], [], [None]

        def leer(n, x, y, esp=None):
            f = next((p for p in (f"{base}/layers/{n}", *(q for q in ns if q.endswith(f"/layers/{n}"))) if p in ns), None)
            if not f:
                raise KeyError(n)
            a = _krita(z.read(f), w, h, x, y, z.read(f + ".defaultpixel") if f + ".defaultpixel" in ns else b"")
            return _color_kra(a, esp) if esp else a[..., 0], f

        def recorre(L, op=1.0, ver=True):
            if L is None:
                return
            for e in reversed(L.findall(f"{pre}layer")):  # Krita guarda primero la de arriba
                t, n = e.get("nodetype"), e.get("filename")
                x, y = int(e.get("x") or 0), int(e.get("y") or 0)
                o, v = op * int(e.get("opacity") or 255) / 255, ver and e.get("visible") == "1"
                try:
                    if t == "grouplayer":
                        recorre(e.find(f"{pre}layers"), o, v)
                        continue
                    if t == "paintlayer":
                        q = _qimage(leer(n, x, y, e.get("colorspacename") or "RGBA")[0])
                    elif t == "shapelayer":
                        from PySide6.QtCore import QRectF
                        from PySide6.QtSvg import QSvgRenderer
                        s = next(p for p in ns if p.endswith(f"/{n}.shapelayer/content.svg"))
                        q = Z.vacia(w, h)
                        p = QPainter(q)
                        p.setRenderHint(QPainter.Antialiasing)
                        QSvgRenderer(QByteArray(z.read(s))).render(p, QRectF(x, y, w, h))
                        p.end()
                    elif t == "filelayer":
                        s = os.path.join(os.path.dirname(os.path.abspath(ruta)), e.get("source") or "")
                        q = _poner(d, foto.abrir(s)[0].convertToFormat(Z.FMT), x, y)
                    else:
                        raise ValueError(t)
                except Exception:
                    if v:
                        falta.append(e.get("name") or t)
                    continue
                c = Z.Capa(e.get("name") or "Capa", q, round(o * 100), M_KRA.get(e.get("compositeop"), 0), v)
                fl = e.get("channelflags") or ""
                c.clip = len(fl) > 1 and fl[-1] == "0" and "1" in fl
                lk = e.get("channellockflags") or ""
                c.alfa = len(lk) > 1 and lk[-1] == "0" and "1" in lk
                for m in e.findall(f"{pre}masks/{pre}mask"):
                    if m.get("nodetype") == "transparencymask" and m.get("visible", "1") == "1":
                        try:
                            g = leer(m.get("filename") + ".pixelselection", int(m.get("x") or 0), int(m.get("y") or 0))[0]
                            c.masc = Z.gris(g) if c.masc is None else Z.gris((Z.de_gris(c.masc).astype(np.uint16) * g // 255).astype(np.uint8))
                        except Exception:
                            falta.append(m.get("name") or "máscara")
                    elif m.get("visible", "1") == "1" and m.get("nodetype") != "selectionmask":
                        falta.append(m.get("name") or m.get("nodetype"))
                capas.append(c)
                if e.get("selected") == "true":
                    act[0] = c
        recorre(im.find(f"{pre}layers"))
        if (falta or not capas) and "mergedimage.png" in ns:
            # lo que no sabemos dibujar (filtros, clones…) se ve en la imagen final que guarda Krita
            q = foto.a_qimage(Image.open(io.BytesIO(z.read("mergedimage.png")))).convertToFormat(Z.FMT)
            capas.append(Z.Capa("Imagen final de Krita", _poner(d, q, 0, 0)))
        r = _doc(w, h, ruta, capas, capas.index(act[0]) if act[0] in capas else None)
        r.falta = falta
        return r


# ---------------------------------------------------------------- Photoshop
M_PSD = {b"mul ": 1, b"scrn": 2, b"over": 3, b"dark": 4, b"lite": 5, b"idiv": 6, b"div ": 7, b"hLit": 8, b"sLit": 9, b"diff": 10, b"lddg": 11}


_AJUSTES = {b"SoCo", b"GdFl", b"PtFl", b"brit", b"levl", b"curv", b"expA", b"vibA", b"hue2", b"blnc", b"blwh", b"phfl", b"mixr", b"clrL", b"nvrt", b"post", b"thrs", b"grdm", b"selc", b"lfx2"}


def _packbits(b, n):
    o, i = bytearray(), 0
    while len(o) < n:
        c = b[i]
        i += 1
        if c < 128:
            o += b[i:i + c + 1]
            i += c + 1
        elif c > 128:
            o += b[i:i + 1] * (257 - c)
            i += 1
    return bytes(o[:n])


def _canal(b, w, h, prof):
    """Un canal de una capa de Photoshop."""
    k, n = struct.unpack_from(">H", b)[0], prof // 8
    if k == 1:
        ls = struct.unpack_from(f">{h}H", b, 2)
        o, f = 2 + 2 * h, []
        for l in ls:
            f.append(_packbits(b[o:o + l], w * n))
            o += l
        d = b"".join(f)
    elif k == 0:
        d = b[2:2 + w * h * n]
    else:
        d = zlib.decompress(b[2:])
    a = np.frombuffer(d, {1: ">u1", 2: ">u2", 4: ">f4"}[n]).reshape(h, w)
    if k == 3 and n < 4:  # guarda diferencias entre vecinos
        a = np.cumsum(a, 1, dtype=a.dtype.newbyteorder("="))
    return a.astype(np.uint8) if n == 1 else (a >> 8).astype(np.uint8) if n == 2 else (_srgb(a) * 255).astype(np.uint8)


def _psd_capas(ruta):
    b = open(ruta, "rb").read()
    u = lambda o, f=">I": struct.unpack_from(f, b, o)
    h, w, prof, modo = u(14, ">IIHH")
    if b[:4] != b"8BPS" or u(4, ">H")[0] != 1 or modo not in (1, 3) or prof not in (8, 16):
        raise ValueError("solo se leen las capas de PSD en RGB o gris")
    o = 26
    for _ in range(2):
        o += 4 + u(o)[0]
    fin = o + 4 + u(o)[0]
    o += 4
    if not u(o)[0]:  # en 16 bits las capas van en un bloque aparte
        o += 4
        o += 4 + u(o)[0]
        while b[o + 4:o + 8] not in (b"Lr16", b"Layr"):
            o += 12 + (u(o + 8)[0] + 3 & ~3)
            if o >= fin:
                raise ValueError("sin capas")
        o += 8
    o += 4
    n = abs(u(o, ">h")[0])
    o += 2
    rs = []
    for _ in range(n):
        t, l, a, r, c = u(o, ">4iH")
        o += 18
        cs = [u(o + 6 * k, ">hI") for k in range(c)]
        o += 6 * c
        x = dict(caja=(l, t, r, a), cs=cs, modo=b[o + 4:o + 8], op=b[o + 8] / 255, clip=b[o + 9] == 1, ver=not b[o + 10] & 2, alfa=bool(b[o + 10] & 1), masc=None, grupo=0)
        o += 12
        e = o + 4 + u(o)[0]
        m = u(o + 4)[0]
        if m >= 18:
            mt, ml, ma, mr = u(o + 8, ">4i")
            if not b[o + 25] & 2:
                x["masc"] = (ml, mt, mr, ma, b[o + 24])
        k = o + 8 + m
        k += 4 + u(k)[0]
        x["n"] = b[k + 1:k + 1 + b[k]].decode("latin-1")
        k += (b[k] + 4) & ~3
        while k + 12 <= e:
            c, l = b[k + 4:k + 8], u(k + 8)[0]
            if c == b"luni":
                x["n"] = b[k + 16:k + 16 + 2 * u(k + 12)[0]].decode("utf-16-be", "replace").strip("\0")
            elif c in _AJUSTES:
                x["falta"] = True
            elif c in (b"lsct", b"lsdk"):
                x["grupo"] = u(k + 12)[0]
            k += 12 + (l + 1 & ~1)
        o = e
        rs.append(x)
    for x in rs:
        for i, l in x["cs"]:
            x[i], o = b[o:o + l], o + l
    grupos, capas, falta = [], [], []
    for x in reversed(rs):  # de arriba abajo, para saber en qué grupo va cada una
        if x["grupo"] in (1, 2):
            grupos.append((x["op"], x["ver"]))
            continue
        if x["grupo"] == 3:
            if grupos:
                grupos.pop()
            continue
        l, t, r, a = x["caja"]
        if x.get("falta") and x["ver"]:
            falta.append(x["n"])
            if r <= l:
                continue
        q = Z.vacia(w, h)
        if r > l and a > t:
            k = [_canal(x[i], r - l, a - t, prof) for i in ((0, 1, 2) if modo == 3 else (0, 0, 0))]
            k.append(_canal(x[-1], r - l, a - t, prof) if x.get(-1) else np.full_like(k[0], 255))
            q = _poner((w, h), _qimage(np.stack(k, -1)), l, t)
        op, ver = x["op"], x["ver"]
        for g in grupos:
            op, ver = op * g[0], ver and g[1]
        c = Z.Capa(x["n"] or "Capa", q, round(op * 100), M_PSD.get(x["modo"], 0), ver)
        c.clip, c.alfa = x["clip"], x["alfa"]
        if x["masc"] and x.get(-2):
            ml, mt, mr, ma, fuera = x["masc"]
            c.masc = _masc((w, h), _canal(x[-2], mr - ml, ma - mt, prof) if mr > ml and ma > mt else np.zeros((0, 0), np.uint8), ml, mt, fuera)
        capas.insert(0, c)
    return w, h, capas, falta


def abrir_psd(ruta):
    try:
        w, h, capas, falta = _psd_capas(ruta)
        if falta or not capas:
            capas.append(Z.Capa("Imagen final de Photoshop", foto.abrir(ruta)[0].convertToFormat(Z.FMT)))
        d = _doc(w, h, ruta, capas)
        d.falta = falta
        return d
    except Exception:  # formatos raros: al menos la imagen ya unida
        q = foto.abrir(ruta)[0]
        d = Z.Doc(q.width(), q.height(), nombre=os.path.basename(ruta), ruta=ruta, im=q)
        d.falta = ["las capas"]
        return d


def abrir(ruta):
    e = ruta.lower()
    return abrir_xcf(ruta) if e.endswith(".xcf") else abrir_psd(ruta) if e.endswith(".psd") else abrir_kra(ruta)


def miniatura(ruta):
    """Vista rápida para Archivos: Krita y OpenRaster ya traen una; las demás se abren."""
    if zipfile.is_zipfile(ruta):
        with zipfile.ZipFile(ruta) as z:
            n = next((n for n in ("preview.png", "Thumbnails/thumbnail.png", "mergedimage.png") if n in z.namelist()), None)
            if n:
                return foto.a_qimage(Image.open(io.BytesIO(z.read(n))))
    return abrir(ruta).plana()
