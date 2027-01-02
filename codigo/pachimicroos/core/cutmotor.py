"""PachiCut: motor de imagen y sonido, en un proceso aparte. La vista previa y la exportación usan lo mismo.

Uso: python cutmotor.py vista memoria   |   taller   |   exporta trabajo.json   |   ligera trabajo.json
Las órdenes llegan por la entrada, una lista JSON por línea; las respuestas salen igual."""
import ctypes as C
import json
import mmap
import os
import queue
import struct
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

from core.cutmodelo import Clip, Escena, curva, lim
from core.cuttexto import Guarda, carpeta, rotulo
from core.paths import resource

HZ = 48000
CAB, TOPE = 256, 1920 * 1920 * 4
TAM = CAB + 2 * TOPE
FMT = "<IIIIdI"  # cuadro, ancho, alto, cuál de los dos, posición en ms, toca
INF = 1 << 62


def dice(**k):
    with _cand:
        sys.stdout.write(json.dumps(k) + "\n")
        sys.stdout.flush()


_cand = threading.Lock()


def clave(s):
    import hashlib
    try:
        s += f"|{os.path.getsize(s)}" if os.path.exists(s) else ""
    except OSError:
        pass
    return hashlib.sha1(s.encode()).hexdigest()[:20]


def ruta_pcm(src):
    return os.path.join(carpeta("pcm"), clave(src) + ".pcm")


def ruta_ligera(src):
    return os.path.join(carpeta("ligeras"), clave(src) + ".mp4")


# ------------------------------------------------------------------ OpenGL
class GL:
    """OpenGL ES 3 sin ventana (o OpenGL 3.3, con los mismos sombreadores)."""
    U, I, F, P = C.c_uint, C.c_int, C.c_float, C.c_void_p
    FIRMAS = dict(glCreateShader=(U, U), glShaderSource=(None, U, I, P, P), glCompileShader=(None, U), glGetShaderiv=(None, U, U, P), glGetShaderInfoLog=(None, U, I, P, P), glCreateProgram=(U,), glAttachShader=(None, U, U), glLinkProgram=(None, U), glGetProgramiv=(None, U, U, P), glGetProgramInfoLog=(None, U, I, P, P), glUseProgram=(None, U), glGetUniformLocation=(I, U, C.c_char_p), glUniform1i=(None, I, I), glUniform1f=(None, I, F), glUniform2f=(None, I, F, F), glUniform4f=(None, I, F, F, F, F),
                  glUniform2fv=(None, I, I, P), glUniformMatrix4fv=(None, I, I, C.c_ubyte, P), glGenTextures=(None, I, P), glDeleteTextures=(None, I, P), glBindTexture=(None, U, U), glActiveTexture=(None, U), glTexParameteri=(None, U, U, I), glTexImage2D=(None, U, I, I, I, I, I, U, U, P), glTexSubImage2D=(None, U, I, I, I, I, I, U, U, P), glTexImage3D=(None, U, I, I, I, I, I, I, U, U, P), glPixelStorei=(None, U, I), glGenFramebuffers=(None, I, P), glDeleteFramebuffers=(None, I, P), glBindFramebuffer=(None, U, U),
                  glFramebufferTexture2D=(None, U, U, U, U, I), glViewport=(None, I, I, I, I), glClearColor=(None, F, F, F, F), glClear=(None, U), glEnable=(None, U), glDisable=(None, U), glBlendFunc=(None, U, U), glBlendFuncSeparate=(None, U, U, U, U), glBlendColor=(None, F, F, F, F), glDrawArrays=(None, U, I, I), glReadPixels=(None, I, I, I, I, U, U, P), glGetError=(U,), glGetString=(C.c_char_p, U), glGenVertexArrays=(None, I, P), glBindVertexArray=(None, U))

    def __init__(self):
        from PySide6.QtGui import QOffscreenSurface, QOpenGLContext, QSurfaceFormat
        for es in (True, False):
            f = QSurfaceFormat()
            f.setRenderableType(QSurfaceFormat.OpenGLES if es else QSurfaceFormat.OpenGL)
            f.setVersion(3, 0 if es else 3)
            if not es:
                f.setProfile(QSurfaceFormat.CoreProfile)
            self.c = QOpenGLContext()
            self.c.setFormat(f)
            self.s = QOffscreenSurface()
            if self.c.create() and self.c.format().majorVersion() >= 3 and self.c.isOpenGLES() == es:
                self.s.setFormat(self.c.format())
                self.s.create()
                if self.c.makeCurrent(self.s):
                    break
        else:
            raise RuntimeError("Este equipo no tiene OpenGL 3, necesario para el video")
        self.es = es
        for n, (r, *a) in self.FIRMAS.items():
            d = self.c.getProcAddress(n.encode())
            setattr(self, n[2:], C.CFUNCTYPE(r, *a)(int(d)))
        v = C.c_uint()
        self.GenVertexArrays(1, C.byref(v))
        self.BindVertexArray(v.value)
        self.marca = (self.GetString(0x1F01) or b"?").decode(errors="replace")
        self.PixelStorei(0x0CF5, 1)
        self.PixelStorei(0x0D05, 1)

    def textura(self, obj=0x0DE1):
        t = C.c_uint()
        self.GenTextures(1, C.byref(t))
        self.BindTexture(obj, t.value)
        for k, v in ((0x2801, 0x2601), (0x2800, 0x2601), (0x2802, 0x812F), (0x2803, 0x812F)) + (((0x8072, 0x812F),) if obj == 0x806F else ()):
            self.TexParameteri(obj, k, v)
        return t.value

    def borra(self, t):
        self.DeleteTextures(1, C.byref(C.c_uint(t)))

    def sube(self, t, w, h, d, paso=0, nueva=True):
        """Pone en la textura los píxeles RGBA que hay en la dirección d."""
        self.ActiveTexture(0x84C0)
        self.BindTexture(0x0DE1, t)
        self.PixelStorei(0x0CF2, paso // 4)
        if nueva:
            self.TexImage2D(0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, d)
        else:
            self.TexSubImage2D(0x0DE1, 0, 0, 0, w, h, 0x1908, 0x1401, d)
        self.PixelStorei(0x0CF2, 0)


# ------------------------------------------------------------------ fuentes de imagen
def _segundos(c, s):
    return (c.start_time or 0) / 1e6 if c.start_time else float((s.start_time or 0) * s.time_base)


def _hdr(f):
    t = int(getattr(f, "color_trc", 0) or 0)
    return {18: 1, 16: 2}.get(t, 0)


def a_rgba(f, w, h, formato="rgba"):
    """Convierte un cuadro de video con la matriz de color que le toca."""
    e = int(f.colorspace or 2)
    m = {1: 1, 5: 5, 6: 5, 9: 9, 10: 9}.get(e, 1 if f.height >= 720 else 5)
    return f.reformat(w, h, formato, src_colorspace=m, interpolation="FAST_BILINEAR" if w < f.width else "BILINEAR")


class FuenteVideo:
    def __init__(self, gl, src, tope=None, ligera=None):
        import av
        self.gl, self.tex, self.tam, self.lista = gl, 0, None, False
        d = json.load(open(ligera + ".json")) if ligera else {}
        self.c = av.open(ligera or src)
        self.v = self.c.streams.video[0]
        self.v.codec_context.thread_type = "AUTO"
        self.t0, self.dtb = d.get("t0", _segundos(self.c, self.v)), float(self.v.time_base)
        self.w, self.h, self.giro, self.hdr = d.get("w", self.v.codec_context.width), d.get("h", self.v.codec_context.height), d.get("giro"), d.get("hdr")
        k = min(1, tope / max(1, min(self.v.codec_context.width, self.v.codec_context.height))) if tope else 1
        self.sz = max(2, round(self.v.codec_context.width * k / 2) * 2), max(2, round(self.v.codec_context.height * k / 2) * 2)
        self.cur = self.sig = None
        self.subido, self.it, self.fin = None, None, False

    def _t(self, f):
        return round(((f.pts or 0) * self.dtb - self.t0) * 1e6)

    def _lee(self):
        try:
            while True:
                f = next(self.it)
                if f.pts is not None:
                    return f, self._t(f)
        except (StopIteration, EOFError):
            self.fin = True
        except Exception:  # un pedazo dañado: se salta
            self.fin = True
        return None

    def cuadro(self, us, corta=None):
        """Deja en la textura el cuadro que toca en ese instante. corta() avisa que ya no hace falta exactitud."""
        if self.cur is None or us < self.cur[1] or (us > self.cur[1] + 1500000 and (not self.sig or us > self.sig[1])):
            if self.it is None and us < 400000:
                self.it = self.c.decode(self.v)
            else:
                try:
                    self.c.seek(max(0, int(us + self.t0 * 1e6)), backward=True)
                except Exception:
                    pass
                self.it = self.c.decode(self.v)
            self.cur = self.sig = None
            self.fin = False
        t0 = time.perf_counter()
        while not self.fin and (self.cur is None or self.sig is None or self.sig[1] <= us):
            if self.sig:
                self.cur, self.sig = self.sig, None
            f = self._lee()
            if f and self.cur is None:
                self.cur = f
            else:
                self.sig = f
            if corta and self.cur and time.perf_counter() - t0 > .09 and corta():
                break
        if self.sig and self.sig[1] <= us:
            self.cur, self.sig = self.sig, None
        if not self.cur:
            return self.lista
        if self.subido != self.cur[1]:
            f = self.cur[0]
            if self.giro is None:
                self.giro = round(-(f.rotation or 0)) % 360
            if self.hdr is None:
                self.hdr = _hdr(f)
            q = a_rgba(f, *self.sz)
            p = q.planes[0]
            n = self.tam != (q.width, q.height)
            self.tex = self.tex or self.gl.textura()
            self.gl.sube(self.tex, q.width, q.height, C.c_void_p(p.buffer_ptr), p.line_size, n)
            self.tam, self.subido, self.lista = (q.width, q.height), self.cur[1], True
        return True

    def suelta(self):
        self.cur = self.sig = self.it = None
        self.c.close()
        if self.tex:
            self.gl.borra(self.tex)


class FuenteImagen:
    giro, hdr = 0, 0

    def __init__(self, gl, src, tope):
        self.gl, self.lista = gl, False
        i = abre_imagen(src, tope)
        a = np.asarray(i, np.uint8)
        if a[..., 3].min() < 255:
            a = a.copy()
            a[..., :3] = (a[..., :3].astype(np.uint16) * a[..., 3:] + 127) // 255
        self.w, self.h = i.size
        self.tex = gl.textura()
        a = np.ascontiguousarray(a)
        gl.sube(self.tex, self.w, self.h, C.c_void_p(a.ctypes.data))
        self.lista = True

    def cuadro(self, us, corta=None):
        return True

    def suelta(self):
        self.gl.borra(self.tex)


RAW = (".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2", ".pef", ".srw")
FOTO = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".avif") + RAW


def abre_imagen(src, tope):
    from PIL import Image, ImageOps
    if src.lower().endswith(RAW):
        from core import foto, revelado
        f = revelado.Foto(src)
        p = revelado.aplanar(revelado.nueva(), f.jpg)
        w, h = f.medida(p)
        k = min(1, tope / max(w, h))
        q = f.render(p, max(1, round(w * k)), max(1, round(h * k)))[0]
        f.cerrar()
        return foto.a_pil(q)
    i = Image.open(src)
    i.draft("RGB", (tope, tope))
    i = ImageOps.exif_transpose(i)
    i.thumbnail((tope, tope))
    return i.convert("RGBA")


# ------------------------------------------------------------------ dibujo
class Render:
    P0, T0 = (-1, -1, 1, -1, -1, 1, 1, 1), (0, 0, 1, 0, 0, 1, 1, 1)
    DER = (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
    VOL = (1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 1)

    def __init__(self, gl):
        self.g, self.progs, self.lienzos = gl, {}, {}
        b = lambda t: gl.borra(t[0])
        self.rot, self.luts, self.curvas = Guarda(90, b), Guarda(12, lambda t: t and gl.borra(t[0])), Guarda(24, b)
        self.act = None

    def _prog(self, n):
        if n in self.progs:
            return self.progs[n]
        g, p = self.g, self.g.CreateProgram()
        for tipo, a in ((0x8B31, "base.vert"), (0x8B30, n + ".frag")):
            t = resource("assets", "pachicut", "gl", a).read_text()
            if not g.es:
                t = t.replace("#version 300 es", "#version 330 core")
            s, b = g.CreateShader(tipo), C.c_char_p(t.encode())
            g.ShaderSource(s, 1, C.byref(b), None)
            g.CompileShader(s)
            r = C.c_int()
            g.GetShaderiv(s, 0x8B81, C.byref(r))
            if not r.value:
                m = C.create_string_buffer(2000)
                g.GetShaderInfoLog(s, 2000, None, m)
                raise RuntimeError(f"{a}: {m.value.decode(errors='replace')}")
            g.AttachShader(p, s)
        g.LinkProgram(p)
        g.GetProgramiv(p, 0x8B82, C.byref(r))
        if not r.value:
            raise RuntimeError("no se pudo enlazar " + n)
        self.progs[n] = (p, {})
        return self.progs[n]

    def usa(self, n, P=P0, T=T0, m=DER):
        self.act = self._prog(n)
        self.g.UseProgram(self.act[0])
        self.g.Uniform2fv(self.u("uP"), 4, (C.c_float * 8)(*P))
        self.g.Uniform2fv(self.u("uT"), 4, (C.c_float * 8)(*T))
        self.g.UniformMatrix4fv(self.u("uStm"), 1, 0, (C.c_float * 16)(*m))

    def u(self, n):
        p, d = self.act
        if n not in d:
            d[n] = self.g.GetUniformLocation(p, n.encode())
        return d[n]

    def i(self, **k):
        for n, v in k.items():
            self.g.Uniform1i(self.u(n), v)

    def f(self, **k):
        for n, v in k.items():
            self.g.Uniform1f(self.u(n), v)

    def ata(self, u, t, obj=0x0DE1):
        self.g.ActiveTexture(0x84C0 + u)
        self.g.BindTexture(obj, t)

    def pinta(self):
        self.g.DrawArrays(5, 0, 4)

    def lienzo(self, n, w, h):
        w, h = max(1, w), max(1, h)
        a = self.lienzos.get(n)
        if a and a[2:] == (w, h):
            return a
        g = self.g
        if a:
            g.borra(a[1])
            g.DeleteFramebuffers(1, C.byref(C.c_uint(a[0])))
        g.ActiveTexture(0x84C0)
        t, f = g.textura(), C.c_uint()
        g.TexImage2D(0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, None)
        g.GenFramebuffers(1, C.byref(f))
        g.BindFramebuffer(0x8D40, f.value)
        g.FramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, t, 0)
        self.lienzos[n] = (f.value, t, w, h)
        return self.lienzos[n]

    def en(self, z):
        self.g.BindFramebuffer(0x8D40, z[0])
        self.g.Viewport(0, 0, z[2], z[3])

    def limpia(self, z, c):
        self.en(z)
        self.g.ClearColor(*c, 1)
        self.g.Clear(0x4000)

    def copia(self, t, z, dx=0, dy=0, T=T0):
        self.en(z)
        self.usa("copia", T=T)
        self.ata(0, t)
        self.i(uTex=0)
        self.g.Uniform2f(self.u("uDir"), dx, dy)
        self.f(uOp=1)
        self.pinta()

    def borroso(self, t, amt, n):
        d = 2 + amt * 14
        bw, bh = max(8, int(self.W / d)), max(8, int(self.H / d))
        m = self.lienzo(n + "0", self.W // 2, self.H // 2)
        self.copia(t, m)
        x, y = self.lienzo(n + "1", bw, bh), self.lienzo(n + "2", bw, bh)
        self.copia(m[1], x)
        for _ in range(3):
            self.copia(x[1], y, 1 / bw, 0)
            self.copia(y[1], x, 0, 1 / bh)
        return x[1]

    def dibuja(self, p, t, w, h, da):
        """Pinta el instante t de la escena p en w × h. da(clip) entrega su fuente lista."""
        self.W, self.H, g = w, h, self.g
        g.Disable(0x0BE2)
        g.Disable(0x0B71)
        c = rgb(p.fondo)
        act, otro = self.lienzo("x", w, h), self.lienzo("y", w, h)
        a, b = p.principal(t)
        uno = self.lienzo("a", w, h)
        self.limpia(uno, c)
        ve = not p.apagada("mainv")
        if a >= 0 and ve:
            self.capa(p.clips[a], t, da, uno, True)
        if b >= 0 and ve:
            dos = self.lienzo("b", w, h)
            self.limpia(dos, c)
            self.capa(p.clips[b], t, da, dos, True)
            q = p.clips[a]
            self.en(act)
            self.usa("trans")
            self.ata(0, uno[1])
            self.ata(1, dos[1])
            self.i(uA=0, uB=1, uTipo=q.tr)
            self.f(uK=lim((t - p.clips[b].ini) / max(1, q.tr_dur), 0, 1), uS=q.tr_suave, uAsp=w / h)
            self.pinta()
        else:
            self.copia(uno[1], act)
        if not p.apagada("over"):
            for o in p.capas:
                if o.ini <= t < o.fin:
                    self.capa(o, t, da, act, False)
        if not p.apagada("fx"):
            for e in p.efectos:
                if e.ini <= t < e.fin:
                    ra = min(1, (t - e.ini) / 150000 + .02, (e.fin - t) / 150000)
                    bo = self.borroso(act[1], e.amt if e.tipo == 3 else .45, "f") if e.tipo in (3, 5) else act[1]
                    self.en(otro)
                    self.usa("fx")
                    self.ata(0, act[1])
                    self.ata(1, bo)
                    self.i(uTex=0, uBor=1, uTipo=e.tipo)
                    self.f(uA=e.amt if e.tipo in (12, 17) else e.amt * ra, uTime=(t - e.ini) % 60000000 / 1e6, uAsp=w / h, uAlto=h)
                    self.pinta()
                    act, otro = otro, act
        for x in p.textos:
            if x.ini <= t < x.fin:
                self.rotulo(x, t, act)
        self.res = act

    def lee(self, dest):
        """Copia lo dibujado a la dirección dest, con el primer renglón arriba."""
        z = self.lienzo("s", self.W, self.H)
        self.copia(self.res[1], z, T=(0, 1, 1, 1, 0, 0, 1, 0))
        self.g.ReadPixels(0, 0, self.W, self.H, 0x1908, 0x1401, C.c_void_p(dest))

    def capa(self, c, t, da, dest, principal):
        f = da(c)
        if not f or not f.lista or not f.w:
            return
        ps, g = c.pose(t), ((f.giro or 0) // 90 + c.giro) % 4
        l, a, d, b = c.corte
        cw, ch = max(.02, 1 - l - d), max(.02, 1 - a - b)
        iw, ih = (f.h if g % 2 else f.w) * cw, (f.w if g % 2 else f.h) * ch
        uv = []
        for i in range(4):
            u, v = l + (i % 2) * cw, a + (ch if i < 2 else 0)
            if c.fh:
                u = 2 * l + cw - u
            if c.fv:
                v = 2 * a + ch - v
            x, y = ((u, v), (v, 1 - u), (1 - u, 1 - v), (1 - v, u))[g]
            uv += [x, 1 - y]
        W, H = self.W, self.H
        cabe, cubre = min(W / iw, H / ih), max(W / iw, H / ih)
        if principal and c.ajuste == "blur" and (ps["s"] < 1 or abs(cabe - cubre) > 1e-3):
            m = self.lienzo("m", W // 4, H // 4)
            self.limpia(m, (0, 0, 0))
            self.cuad(c, f, uv, iw * cubre * 1.06, ih * cubre * 1.06, 0, 0, 0, 1, m)
            self.copia(self.borroso(m[1], .9, "b"), dest)
            gl = self.g
            gl.Enable(0x0BE2)
            gl.BlendFuncSeparate(0, 0x8001, 0, 1)
            gl.BlendColor(.72, .72, .72, 1)
            self.pinta()
            gl.Disable(0x0BE2)
        e = (cubre if principal and c.ajuste == "fill" else cabe) * ps["s"]
        self.cuad(c, f, uv, iw * e, ih * e, ps["x"] * W, ps["y"] * H, ps["r"], ps["o"], dest)

    def _esquinas(self, w, h, x, y, r):
        an = np.radians(-r)
        cs, sn, P = float(np.cos(an)), float(np.sin(an)), []
        for i in range(4):
            px, py = (w if i % 2 else -w) / 2, (-h if i < 2 else h) / 2
            P += [(px * cs - py * sn + x) * 2 / self.W, (px * sn + py * cs - y) * 2 / self.H]
        return P

    def _mezcla(self):
        g = self.g
        g.Enable(0x0BE2)
        g.BlendFunc(1, 0x0303)
        self.pinta()
        g.Disable(0x0BE2)

    def cuad(self, c, f, uv, w, h, x, y, r, op, d):
        lut = cur = None
        k = c.color or {}
        if k.get("lut"):
            lut = self.lut(k["lut"])
        if any(k.get("cur") or []):
            cur = self.curva(k["cur"])
        self.en(d)
        self.usa("capa", self._esquinas(w, h, x, y, r), uv, self.VOL)
        self.ata(0, f.tex)
        self.i(uTex=0, uCol=int(bool(k)), uLut=2, uCur=3, uHdr=f.hdr or 0, uHayLut=int(bool(lut)), uHayCur=int(bool(cur)))
        self.f(uOp=op)
        if k:
            v = lambda n, de=0: k[n] if k.get(n) is not None else de
            self.f(uExp=v("exp") / 50, uCon=v("con") / 100, uHl=v("hl") / 100, uSh=v("sh") / 100, uWh=v("wh") / 100, uBl=v("bl") / 100, uTemp=v("temp") / 100, uTint=v("tint") / 100, uSat=v("sat") / 100, uVib=v("vib") / 100, uFade=v("fade") / 100, uLutAmt=v("lutAmt", 100) / 100)
            bn = v("bnr", 30), v("bng", 59), v("bnb", 11)
            s = max(1, sum(bn))
            self.g.Uniform4f(self.u("uBn"), *(q / s for q in bn), v("bn") / 100)
            self.i(uLog=int(v("log")))
            for n, q in (("uLift", "lift"), ("uGam", "gam"), ("uGain", "gain")):
                self.g.Uniform4f(self.u(n), *(k.get(q) or (0, 0, 0, 0)))
            if lut:
                self.ata(2, lut[0], 0x806F)
                self.f(uLutN=lut[1])
            if cur:
                self.ata(3, cur[0])
        self._mezcla()

    def lut(self, n):
        if n not in self.luts:
            d = lee_cube(os.path.join(carpeta("luts"), os.path.basename(n)))
            if d is None:
                return self.luts.pon(n, None)
            s = d.shape[0]
            a = np.full((s, s, s, 4), 255, np.uint8)
            a[..., :3] = np.clip(d * 255 + .5, 0, 255)
            self.g.ActiveTexture(0x84C2)
            t = self.g.textura(0x806F)
            self.g.TexImage3D(0x806F, 0, 0x8058, s, s, s, 0, 0x1908, 0x1401, C.c_void_p(a.ctypes.data))
            self.luts.pon(n, (t, s))
        return self.luts[n]

    def curva(self, cs):
        k = json.dumps(cs)
        if k not in self.curvas:
            t = [np.array([curva(c)(i / 255) for i in range(256)]) for c in (list(cs) + [None] * 4)[:4]]
            g = np.clip(np.round(t[0] * 255), 0, 255).astype(int)
            a = np.full((256, 4), 255, np.uint8)
            for c in range(3):
                a[:, c] = np.clip(t[c + 1][g] * 255 + .5, 0, 255)
            x = self.g.textura()
            self.g.sube(x, 256, 1, C.c_void_p(a.ctypes.data))
            self.curvas.pon(k, (x,))
        return self.curvas[k]

    def rotulo(self, x, t, z):
        tot, op, dx, dy, es, vis = len(x.texto), 1, 0, 0, 1, len(x.texto)
        di = max(1, min(500000, (x.fin - x.ini) // 2))

        def anima(tipo, k0):
            nonlocal op, dx, dy, es
            k = 1 - (1 - k0) ** 3
            if tipo:
                op *= k
            if tipo == 2:
                dy += (1 - k) * .06
            elif tipo == 3:
                dy -= (1 - k) * .06
            elif tipo == 4:
                es *= .6 + .4 * k
            elif tipo == 5:
                dx -= (1 - k) * .12
            elif tipo == 7:
                es *= 1.4 - .4 * k
        if x.entra == 6:
            vis = min(tot, (t - x.ini) // 45000 + 1)
        else:
            anima(x.entra, lim((t - x.ini) / di, 0, 1))
        anima(x.sale, lim((x.fin - t) / di, 0, 1))
        if op <= 0:
            return
        k = (self.W, self.H, x.texto, vis, x.fuente, x.tam, x.color, x.fondo, x.borde, x.borde_ancho, x.sombra, x.alinea, x.espacio, x.mayus, x.ancho)
        if k not in self.rot:
            i = rotulo(x, self.W, self.H, vis)
            tx = self.g.textura()
            b = np.frombuffer(i.constBits(), np.uint8)
            self.g.sube(tx, i.width(), i.height(), C.c_void_p(b.ctypes.data), i.bytesPerLine())
            self.rot.pon(k, (tx, i.width(), i.height()))
        self.rot.move_to_end(k)
        tx, w, h = self.rot[k]
        self.en(z)
        self.usa("copia", self._esquinas(w * es, h * es, (x.x + dx) * self.W, (x.y + dy) * self.H, x.giro), (0, 1, 1, 1, 0, 0, 1, 0))
        self.ata(0, tx)
        self.i(uTex=0)
        self.g.Uniform2f(self.u("uDir"), 0, 0)
        self.f(uOp=op)
        self._mezcla()


def rgb(s):
    s = s.lstrip("#")[-6:]
    try:
        return [int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError:
        return [0, 0, 0]


def lee_cube(r):
    """LUT .cube de 3D como arreglo [azul][verde][rojo][3], o None."""
    try:
        n, v = 0, []
        with open(r, errors="replace") as f:
            for x in f:
                c = x.split()
                if not c or c[0][0] == "#":
                    continue
                if c[0] == "LUT_3D_SIZE":
                    n = int(c[1])
                elif c[0] == "LUT_1D_SIZE":
                    return None
                elif len(c) >= 3 and (c[0][0].isdigit() or c[0][0] in "-."):
                    v.append([float(q) for q in c[:3]])
        return np.array(v).reshape(n, n, n, 3) if 2 <= n <= 129 else None
    except (OSError, ValueError, IndexError):
        return None


# ------------------------------------------------------------------ sonido
class Pcm:
    """Sonido ya abierto: 48 kHz, estéreo, 16 bits."""

    def __init__(self, r):
        self.a = np.memmap(r, np.int16, "r").reshape(-1, 2) if os.path.getsize(r) >= 4 else np.zeros((0, 2), np.int16)
        self.n = len(self.a)

    def lee(self, a, b):
        r = np.zeros((b - a, 2), np.float32)
        x, y = max(0, a), min(self.n, b)
        if y > x:
            r[x - a:y - a] = self.a[x:y] / np.float32(32768)
        return r


def _biq(tipo, fc, q, db=0):
    w, a = 2 * np.pi * fc / HZ, 10 ** (db / 40)
    c, al = np.cos(w), np.sin(w) / (2 * q)
    s = 2 * np.sqrt(a) * al
    return {0: ((1 + c) / 2, -(1 + c), (1 + c) / 2, 1 + al, -2 * c, 1 - al), 1: ((1 - c) / 2, 1 - c, (1 - c) / 2, 1 + al, -2 * c, 1 - al), 2: (1 + al * a, -2 * c, 1 - al * a, 1 + al / a, -2 * c, 1 - al / a),
            3: (a * (a + 1 - (a - 1) * c + s), 2 * a * (a - 1 - (a + 1) * c), a * (a + 1 - (a - 1) * c - s), a + 1 + (a - 1) * c + s, -2 * (a - 1 + (a + 1) * c), a + 1 + (a - 1) * c - s),
            4: (a * (a + 1 + (a - 1) * c + s), -2 * a * (a - 1 + (a + 1) * c), a * (a + 1 + (a - 1) * c - s), a + 1 - (a - 1) * c + s, 2 * (a - 1 - (a + 1) * c), a + 1 - (a - 1) * c - s)}[tipo]


JUEGOS = {1: [(0, 90, .7), (2, 250, 1, -3), (2, 3200, .9, 4)], 2: [(0, 140, .7), (0, 140, .7)], 3: [(3, 110, .7, 7)], 4: [(4, 6000, .7, 6)], 5: [(0, 450, .8), (1, 3000, .8), (2, 1500, 1, 6)], 6: [(1, 900, .7), (1, 1400, .7)]}
COLA = 4096
_resp = {}


def respuesta(eq):
    """Respuesta al impulso del ecualizador: así cada pedazo se calcula sin arrastrar estado."""
    if eq not in _resp:
        z = np.exp(-2j * np.pi * np.fft.rfftfreq(16384))
        h = 1
        for b in JUEGOS.get(eq, []):
            b0, b1, b2, a0, a1, a2 = _biq(*b)
            h = h * (b0 + b1 * z + b2 * z * z) / (a0 + a1 * z + a2 * z * z)
        i = np.fft.irfft(h * np.ones(8193))[:COLA]
        i[-512:] *= np.linspace(1, 0, 512)
        _resp[eq] = i
    return _resp[eq]


def filtra(x, eq):
    """x trae COLA−1 cuadros de más al principio."""
    n = 1 << int(np.ceil(np.log2(len(x))))
    y = np.fft.irfft(np.fft.rfft(x, n, axis=0) * np.fft.rfft(respuesta(eq), n)[:, None], n, axis=0)
    return y[COLA - 1:len(x)].astype(np.float32)


class Mezclador:
    def __init__(self, p, pcm, solo_voz=False):
        self.p, self.pcm, self.sigue, self.env, self.hold = p, pcm, -1, 0.0, 0
        v = [] if p.apagada("main") else [(c, False) for c in p.clips]
        v += [] if p.apagada("over") else [(c, False) for c in p.capas]
        self.v = [(s, m) for s, m in v if not s.imagen and not s.mudo]
        self.v += [(s, not s.voz) for s in p.audios if not s.mudo and not p.apagada(f"a{s.carril}") and (not solo_voz or s.voz)]
        self.baja = not solo_voz and any(s.baja for s, _ in self.v)

    def _ganancia(self, s, q):
        """Volumen de cada cuadro; q va en cuadros desde el inicio del clip."""
        t, g = q * (1e6 / HZ), np.full(len(q), s.vol, np.float32)
        if s.puntos:
            g *= np.interp(t, [x for x, _ in s.puntos], [y for _, y in s.puntos])
        if s.f_in:
            g *= np.clip(t / s.f_in, 0, 1)
        if s.f_out:
            g *= np.clip((s.dur - t) / s.f_out, 0, 1)
        if s.cruce_in:
            g *= np.sin(np.pi / 2 * np.clip(t / s.cruce_in, 0, 1))
        if s.cruce_out:
            g *= np.sin(np.pi / 2 * np.clip((s.dur - t) / s.cruce_out, 0, 1))
        return g * np.clip(np.minimum(q, s.dur * HZ / 1e6 - 1 - q) / 144, 0, 1)  # 3 ms en los cortes para que no truenen

    def _voz(self, s, c0, c1):
        pre = COLA - 1 if s.eq else 0
        a, ent = s.ini * HZ // 1000000, s.ent * HZ / 1e6
        q0, q1 = c0 - a - pre, c1 - a
        e = self.pcm(s.clave) if s.vel != 1 and s.tono else None
        if e:
            x = e.lee(q0, q1)
        else:
            m = self.pcm(s.src)
            if not m:
                return None
            if s.vel == 1:
                x = m.lee(int(ent) + q0, int(ent) + q1)
            else:
                z = ent + np.arange(q0, q1) * s.vel
                b = int(np.floor(z[0]))
                y, k = m.lee(b, int(z[-1]) + 3), z - b
                i = k.astype(int)
                fr = (k - i)[:, None].astype(np.float32)
                x = y[i] * (1 - fr) + y[i + 1] * fr
        if s.eq:
            x = filtra(x, s.eq)
        return x * self._ganancia(s, np.arange(q0 + pre, q1))[:, None]

    def mezcla(self, ini, n):
        """n cuadros desde «ini», en cuadros de 48 kHz."""
        if ini != self.sigue:
            self.env, self.hold = 0.0, 0
        self.sigue = ini + n
        o, llave, luego = np.zeros((n, 2), np.float32), np.zeros(n, np.float32) if self.baja else None, []
        for s, mus in self.v:
            a, b = max(ini, s.ini * HZ // 1000000), min(ini + n, s.fin * HZ // 1000000)
            if b <= a:
                continue
            x = self._voz(s, a, b)
            if x is None:
                continue
            i, j = a - ini, b - ini
            if s.baja:
                luego.append((s, x, i, j))
                continue
            if self.baja and not mus:
                llave[i:j] += np.abs(x).sum(1)
            o[i:j] += x
        if self.baja:
            e = self._seguidor(llave, n)
            for s, x, i, j in luego:
                o[i:j] += x * (1 - s.baja * e[i:j])[:, None]
        y = np.abs(o)
        return np.where(y > .8, np.sign(o) * (.8 + .2 * np.tanh((y - .8) / .2)), o).astype(np.float32)

    def _seguidor(self, c, n):
        """Convierte la voz en una llave de 0 a 1 que baja rápido la música y la sube lento."""
        ps = [self.env]
        for i in range(0, n, 64):
            self.hold = 14400 if c[i:i + 64].max() > .05 else max(0, self.hold - 64)
            m = 1.0 if self.hold else 0.0
            self.env += (m - self.env) * (1 - (1 - (.0006 if m > self.env else .00006)) ** min(64, n - i))
            ps.append(self.env)
        return np.interp(np.arange(n), np.minimum(np.arange(len(ps)) * 64, n), ps).astype(np.float32)


class Altavoz:
    """Hace sonar la mezcla y sirve de reloj para el video."""

    def __init__(self):
        self.mz, self.turno, self.marca, self.mudo = None, 0, None, True

    def arranca(self, us, mz):
        self.turno += 1
        self.mz, self.ini, self.marca, self.mudo = mz, us, None, False
        self.t0 = time.perf_counter()
        threading.Thread(target=self._suena, args=(us * HZ // 1000000, self.turno), daemon=True).start()

    def _suena(self, c, turno):
        from core.sonido import Hilo
        try:
            h = Hilo(HZ, 2, nombre="PachiCut")
        except Exception:
            self.mudo = self.mudo or turno == self.turno  # sin bocinas el video corre con el reloj
            return
        try:
            while turno == self.turno:
                b = self.mz.mezcla(c, 1024)
                h.escribe(b)
                c += 1024
                if turno == self.turno:
                    self.marca = (c / HZ - h.atraso(), time.perf_counter())
        except OSError:
            self.mudo = self.mudo or turno == self.turno
        h.cierra()

    def reloj(self):
        t = time.perf_counter()
        if self.mudo:
            return self.ini + int((t - self.t0) * 1e6)
        if not self.marca:
            return self.ini
        c, d = self.marca
        return max(self.ini, round((c + min(.2, t - d)) * 1e6))

    def para(self):
        self.turno += 1


# ------------------------------------------------------------------ taller: archivos del usuario
def datos(src):
    """Duración, tamaño, nombre y tipo de un archivo."""
    import av
    j = {"src": src, "name": os.path.splitext(os.path.basename(src))[0]}
    if src.lower().endswith(FOTO):
        try:
            return {**j, "kind": "image", **dict(zip("wh", abre_imagen(src, 1024).size))}
        except Exception:
            return {**j, "error": f"No se pudo leer la imagen {j['name']}"}
    try:
        with av.open(src) as c:
            v = next((s for s in c.streams.video if not s.disposition & 0x400), None)  # la carátula de un mp3 no es video
            a = c.streams.audio[0] if c.streams.audio else None
            if not v and not a:
                return {**j, "error": "El archivo no tiene video ni sonido"}
            d = max([float(s.duration * s.time_base) for s in (v, a) if s and s.duration] or [0]) or (c.duration or 0) / 1e6
            if v and v.duration:
                d = float(v.duration * v.time_base)
            if v:
                f = next(c.decode(v))
                w, h = (f.height, f.width) if round(f.rotation or 0) % 180 else (f.width, f.height)
                j.update(w=w, h=h, fps=round(float(v.average_rate or 30), 2), hdr=bool(_hdr(f)))
                if not d:
                    d = sum(1 for _ in c.decode(v)) / j["fps"]
            return {**j, "kind": "video" if v else "audio", "sound": bool(a), "dur": d * 1000}
    except Exception as x:
        return {**j, "error": f"No se pudo abrir {os.path.basename(src)}: {x}"}


_pcms, _cands, _cl = {}, {}, threading.Lock()


def _candado(k):
    with _cl:
        return _cands.setdefault(k, threading.Lock())


def pcm_listo(k):
    """El sonido ya preparado de una fuente o de un clip estirado; None si todavía no está."""
    if k not in _pcms or _pcms[k] is None:
        r = ruta_pcm(k)
        _pcms[k] = Pcm(r) if os.path.exists(r) else None
    return _pcms[k]


def espera(src):
    """Abre el sonido de una fuente y no regresa hasta tenerlo. None si no tiene."""
    import av
    with _candado(src):
        r = ruta_pcm(src)
        if not os.path.exists(r):
            t = r + f".{os.getpid()}"
            try:
                with av.open(src) as c, open(t, "wb") as f:
                    if c.streams.audio:
                        s = c.streams.audio[0]
                        s.codec_context.thread_type = "AUTO"
                        re = av.AudioResampler("s16", "stereo", HZ)
                        t0, n = _segundos(c, s), 0
                        for q in c.decode(s):
                            if not n and q.pts is not None:
                                h = round((float(q.pts * q.time_base) - t0) * HZ)
                                if 900 < h < HZ * 5:
                                    f.write(bytes(h * 4))
                            n += 1
                            for o in re.resample(q):
                                f.write(o.to_ndarray().tobytes())
                        for o in re.resample(None):
                            f.write(o.to_ndarray().tobytes())
            except Exception:
                pass
            os.path.exists(t) and os.replace(t, r)
        p = pcm_listo(src)
        if p and p.n and not os.path.exists(r[:-3] + "pk"):
            n = (p.n + 479) // 480
            k = np.zeros(n, np.uint8)
            for i in range(0, n, 6000):
                b = p.a[i * 480:(i + 6000) * 480:3].astype(np.int32)
                m = np.abs(b).max(1)
                m = np.pad(m, (0, -len(m) % 160)).reshape(-1, 160).max(1)
                k[i:i + len(m)] = np.minimum(255, m // 128)
            with open(r[:-3] + "pk.t", "wb") as f:
                f.write(k.tobytes())
            os.replace(r[:-3] + "pk.t", r[:-3] + "pk")
        return p if p and p.n else None


def estira(s):
    """Cambia la velocidad sin cambiar el tono (WSOLA)."""
    with _candado(s.clave):
        r = ruta_pcm(s.clave)
        p = None if os.path.exists(r) else espera(s.src)
        if not p:
            return
        ic, fc, w, h = s.ent * HZ // 1000000, s.sal * HZ // 1000000, 1920, 960
        tot, v = int((fc - ic) / s.vel), (.5 - .5 * np.cos(2 * np.pi * np.arange(w) / w)).astype(np.float32)[:, None]
        hecho, prev, cola = 0, -1, None
        ds, ix = np.arange(-480, 481, 6), np.arange(0, h, 8)
        t = r + f".{os.getpid()}"
        with open(t, "wb") as f:
            while hecho < tot:
                q = ic + int(hecho * s.vel)
                if prev >= 0:
                    x = p.lee(prev + h, prev + 2 * h).sum(1)[ix]
                    y = p.lee(q - 480, q + 480 + h).sum(1)[(ds + 480)[:, None] + ix]
                    q += int(ds[np.argmax(y @ x / np.sqrt((y * y).sum(1) + 1e-6))])
                b = p.lee(q, q + w)
                z = b[:h] if cola is None else cola + b[:h] * v[:h]
                f.write(np.clip(np.round(z[:tot - hecho] * 32767), -32768, 32767).astype(np.int16).tobytes())
                cola, prev = b[h:] * v[h:], q
                hecho += h
        os.replace(t, r)


def prepara_sonido(p, solo=None):
    """Deja listo todo lo que suena en la escena."""
    for s in [c for c in p.clips + p.capas if not c.imagen and not c.mudo] + p.audios:
        if solo and solo():
            return
        if espera(s.src) and s.vel != 1 and s.tono:
            estira(s)


def nivel(p, a, b):
    """Volumen para dejar este pedazo a un nivel parejo, en porcentaje."""
    x = p.lee(int(a * HZ / 1000), min(p.n, int(b * HZ / 1000)))[::2].mean(1)
    n = len(x) // 2400
    if not n:
        return 100
    r = np.sort((x[:n * 2400].reshape(n, -1) ** 2).mean(1))[n // 2:]
    return lim(min(.126 / max(np.sqrt(r.mean()), 1e-4), .95 / max(.001, np.abs(x).max()) * 1.4) * 100, 10, 400)


def ritmo(p):
    """Golpes de la música, en milisegundos."""
    n = p.n // 480
    if n < 300:
        return []
    e = []
    for i in range(0, n, 3000):  # energía en graves, medios y agudos cada 10 ms
        x = p.a[i * 480:min(n, i + 3000) * 480].astype(np.float32).mean(1) / 32768
        z = np.abs(np.fft.rfft(x.reshape(-1, 480) * np.hanning(480), axis=1)) ** 2
        e.append(np.stack([z[:, 1:3].sum(1), z[:, 3:22].sum(1), z[:, 22:].sum(1)], 1))
    e = np.log1p(np.concatenate(e) * .4)
    fl = np.maximum(0, np.diff(e, axis=0, prepend=e[:1])) @ np.array([1.5, 1, 1])
    u = np.ones(81)
    m = np.maximum(0, fl - np.convolve(fl, u, "same") / np.convolve(np.ones(n), u, "same"))
    k = m[:6000]
    lags = np.arange(33, 87)
    pt = [(k[:-g] @ (k[g:] + .5 * np.pad(k[2 * g:], (0, g))[:len(k) - g] + .25 * k[g - 1:-1] + .25 * np.append(k[g + 1:], 0))) * np.exp(-.5 * np.log2(g / 50) ** 2 / .36) for g in lags]
    mejor = int(lags[np.argmax(pt)])
    sc, de, fu = np.zeros(n), np.full(n, -1), m.mean() * 60
    ks = np.arange(mejor // 2, mejor * 2 + 1)
    cas = fu * 4 * np.log(ks / mejor) ** 2
    for i in range(n):  # sigue el pulso aunque varíe
        c = ks <= i
        if c.any():
            v = sc[i - ks[c]] - cas[c]
            j = int(np.argmax(v))
            if v[j] > 0:
                sc[i], de[i] = m[i] + v[j], i - ks[c][j]
                continue
        sc[i] = m[i]
    i, r = int(np.argmax(sc[-mejor * 2:])) + n - len(sc[-mejor * 2:]), []
    while i >= 0:
        r.append(int(i) * 10)
        i = de[i]
    return r[::-1]


class Minis:
    """Miniaturas en disco, con los videos abiertos a mano."""

    def __init__(self):
        self.a = Guarda(6, lambda c: c.close())
        self.l = threading.Lock()

    def ruta(self, src, ms):
        return os.path.join(carpeta("minis"), clave(f"{src}@{ms}") + ".jpg")

    def saca(self, src, ms, imagen, lado=240, exacto=False, r=None):
        r = r or self.ruta(src, ms)
        if os.path.exists(r):
            return r
        with self.l:
            try:
                if imagen:
                    i = abre_imagen(src, lado).convert("RGB")
                else:
                    import av
                    lig = ruta_ligera(src)
                    s = lig if os.path.exists(lig) and not exacto else src
                    c = self.a.get(s)
                    if not c:
                        c = self.a.pon(s, av.open(s))
                        c.streams.video[0].codec_context.thread_type = "AUTO"
                    v = c.streams.video[0]
                    u = ms * 1000 + _segundos(c, v) * 1e6
                    c.seek(int(u), backward=True)
                    f = None
                    for f in c.decode(v):
                        if not exacto or float(f.pts * f.time_base) * 1e6 + 500 >= u:
                            break
                    d = json.load(open(s + ".json")) if s == lig else {}
                    k = min(1, lado / max(f.width, f.height))
                    i = a_rgba(f, max(2, int(f.width * k)), max(2, int(f.height * k)), "rgb24").to_image()
                    g = d.get("giro", round(-(f.rotation or 0)) % 360)
                    i = i.rotate(-g, expand=True) if g else i
                i.save(r + ".t", "JPEG", quality=95 if exacto else 80)
                os.replace(r + ".t", r)
                return r
            except Exception as x:
                dice(ev="falla", que="o_mini", t=str(x))
                return None


class Microfono:
    def __init__(self):
        self.h = None

    def empieza(self):
        from core.sonido import Hilo
        self.r = os.path.join(carpeta("propios"), time.strftime("Voz_%d%m_%H%M%S.wav"))
        m = Hilo(HZ, 1, True, 20, "PachiCut")
        self.vive = True
        self.h = threading.Thread(target=self._graba, args=(m,))
        self.h.start()

    def _graba(self, m):
        import soundfile as sf
        u = 0
        with sf.SoundFile(self.r, "w", HZ, 1, "PCM_16") as f:
            try:
                while self.vive:
                    b = m.lee(1024)
                    f.write(b)
                    if time.time() - u > .08:
                        u = time.time()
                        dice(ev="nivelmic", v=float(np.abs(b).max()))
            except OSError as x:
                dice(ev="falla", que="microfono", t=str(x))
        m.cierra()

    def para(self):
        if self.h:
            self.vive = False
            self.h.join(2)
            self.h = None
            return self.r


def taller():
    from concurrent.futures import ThreadPoolExecutor
    os.nice(5)
    mano, sonido, mini = ThreadPoolExecutor(2), ThreadPoolExecutor(2), ThreadPoolExecutor(3)
    M, mic, pend = [Minis() for _ in range(3)], Microfono(), {}

    def seguro(f, *a):
        def g():
            try:
                f(*a)
            except Exception as x:
                dice(ev="falla", que=f.__name__, t=str(x))
        return g

    def o_datos(ide, rs):
        j = []
        for r in rs:
            j.append(datos(r))
        dice(ev="datos", id=ide, items=j)

    def o_onda(src):
        dice(ev="onda", src=src, hay=bool(espera(src)))

    def o_estira(c):
        s = Clip(c, 0)
        estira(s)
        dice(ev="onda", src=s.clave, hay=True)

    def o_mini(src, ms, im):
        pend.pop((src, ms), None)
        r = M[hash(src) % 3].saca(src, ms, im)
        dice(ev="mini", src=src, ms=ms, r=r)

    def o_ritmo(src):
        p = espera(src)
        dice(ev="ritmo", src=src, b=ritmo(p) if p else [])

    def o_nivel(src, a, b, ide):
        p = espera(src)
        p and dice(ev="nivel", id=ide, v=round(nivel(p, a, b)))

    def o_congela(src, ms, ide):
        r = M[0].saca(src, ms, False, 8192, True, os.path.join(carpeta("propios"), f"Cuadro_{int(time.time() * 1000)}.jpg"))
        dice(ev="congelo", id=ide, item=datos(r) if r else None)

    def o_graba(si):
        if si:
            try:
                mic.empieza()
                dice(ev="grabando")
            except Exception as x:
                dice(ev="grabo", item=None, t=f"No se pudo usar el micrófono: {x}")
        else:
            r = mic.para()
            dice(ev="grabo", item=datos(r) if r else None)
    for q in sys.stdin:
        try:
            o, *a = json.loads(q)
        except ValueError:
            continue
        if o == "fin":
            break
        if o == "mini":
            if (a[0], a[1]) not in pend:
                pend[a[0], a[1]] = 1
                mini.submit(seguro(o_mini, *a))
        elif o in ("onda", "estira", "ritmo", "nivel"):
            sonido.submit(seguro({"onda": o_onda, "estira": o_estira, "ritmo": o_ritmo, "nivel": o_nivel}[o], *a))
        elif o in ("datos", "congela", "graba"):
            mano.submit(seguro({"datos": o_datos, "congela": o_congela, "graba": o_graba}[o], *a))
    mic.para()
    os._exit(0)


# ------------------------------------------------------------------ vista previa
class Fuentes:
    """Abre por adelantado lo que viene y cierra lo que ya no se usa."""

    def __init__(self, gl, tope, ligeras):
        self.gl, self.tope, self.lig, self.d = gl, tope, ligeras, {}

    def da(self, c, us=None, corta=None):
        k = c.id + "|" + c.src
        lig = ruta_ligera(c.src) if self.lig and not c.imagen else None
        lig = lig if lig and os.path.exists(lig) else None
        f = self.d.get(k)
        if f and f[1] != lig:
            f[0].suelta()
            f = None
        if not f:
            try:
                x = FuenteImagen(self.gl, c.src, 2048 if self.tope else 4096) if c.imagen else FuenteVideo(self.gl, c.src, self.tope, lig)
            except Exception as e:
                x = None
                self.error = str(e)
            f = self.d[k] = [x, lig, 0]
        f[2] = time.time()
        if f[0] is None:
            return None
        if us is not None:
            f[0].cuadro(lim(us, 0, max(0, c.sal - 1000)), corta)
        return f[0]

    def barre(self, p, t):
        cerca = {c.id + "|" + c.src for c in p.clips + p.capas if c.ini - 1500000 < t < c.fin + 200000}
        for k in [k for k, f in self.d.items() if k not in cerca and time.time() - f[2] > (1.5 if len(self.d) < 9 else 0)]:
            self.suelta(k)

    def suelta(self, k=None):
        for x in [k] if k else list(self.d):
            f = self.d.pop(x)
            f[0] and f[0].suelta()


def vista(ruta):
    from PySide6.QtGui import QGuiApplication, QImage
    from PySide6.QtCore import QBuffer, QByteArray
    _app = QGuiApplication(["pachicut"])  # noqa: F841
    with open(ruta, "r+b") as f:
        m = mmap.mmap(f.fileno(), TAM)
    base = C.addressof(C.c_char.from_buffer(m))
    gl = GL()
    r, fs, alta, col = Render(gl), Fuentes(gl, 720, True), Altavoz(), queue.Queue()

    def lee():
        for q in sys.stdin:
            try:
                col.put(json.loads(q))
            except ValueError:
                pass
        col.put(["fin"])
    threading.Thread(target=lee, daemon=True).start()
    p, pos, toca, W, H, n, sucio, hasta = None, 0, False, 640, 360, 0, False, INF
    dice(ev="listo", gpu=gl.marca)
    ult = 0
    while True:
        muestras = []
        while True:
            try:
                o, *a = col.get(block=not (sucio or toca or muestras or not col.empty()), timeout=None)
            except queue.Empty:
                break
            if o == "fin":
                alta.para()
                os._exit(0)
            elif o == "proyecto":
                p = Escena(a[0])
                if toca:
                    alta.mz = Mezclador(p, pcm_listo)
                sucio = True
            elif o == "ve":
                pos = int(a[0] * 1000)
                sucio = True
                if toca and p:
                    alta.arranca(pos, Mezclador(p, pcm_listo))
                    ult = pos
            elif o == "toca" and p and p.dur:
                hasta = int(a[0] * 1000) if a else INF
                if pos >= p.dur - 50000:
                    pos = 0
                alta.arranca(pos, Mezclador(p, pcm_listo))
                toca, ult = True, pos
            elif o == "pausa":
                if toca:
                    toca = False
                    alta.para()
                    sucio = True
            elif o == "talla":
                W, H = (max(2, min(1920, int(x))) for x in a)
                sucio = True
            elif o == "suelta":
                fs.suelta()
                sucio = True
            elif o == "refresca":
                _pcms.clear()
                sucio = True
                if toca:
                    alta.mz = Mezclador(p, pcm_listo)
            elif o == "olvida":
                r.luts.pop(a[0], None)
            elif o == "muestras":
                muestras.append(a)
        for ide, js in muestras:
            if not col.empty():  # llegó algo más urgente
                col.put(["muestras", ide, js])
                break
            s = []
            for j, t in js:
                try:
                    e = Escena(j)
                    k = 150 / max(e.ancho, e.alto)
                    w, h = round(e.ancho * k) // 2 * 2, round(e.alto * k) // 2 * 2
                    r.dibuja(e, int(t * 1000), w, h, lambda c: fs.da(c, c.fuente(int(t * 1000))))
                    b = np.empty((h, w, 4), np.uint8)
                    r.lee(b.ctypes.data)
                    q, d = QBuffer(), QByteArray()
                    q.setBuffer(d)
                    q.open(QBuffer.WriteOnly)
                    QImage(b.ctypes.data and b.data, w, h, w * 4, QImage.Format_RGBX8888).save(q, "JPG", 84)
                    s.append(bytes(d.toBase64()).decode())
                except Exception as x:
                    s.append("")
                    dice(ev="falla", que="muestra", t=str(x))
            dice(ev="muestras", id=ide, im=s)
        if not p or not (sucio or toca):
            continue
        if toca:
            pos = ult = max(ult, alta.reloj())
            if pos >= min(p.dur, hasta):
                alta.para()
                toca, pos = False, min(p.dur, hasta)
                dice(ev="fin", pos=pos / 1000)
        sucio = False
        t = min(pos, max(0, p.dur - 1000))
        e = p.ancho / p.alto
        w, h = (W, max(2, round(W / e))) if W / e <= H else (max(2, round(H * e)), H)
        t0 = time.perf_counter()
        try:
            r.dibuja(p, t, w, h, lambda c: fs.da(c, c.fuente(t), None if toca else lambda: not col.empty()))
            k = (n + 1) & 1
            r.lee(base + CAB + k * TOPE)
            n += 1
            struct.pack_into(FMT, m, 0, n, w, h, k, pos / 1000, int(toca))
            dice(c=1)
        except Exception as x:
            dice(ev="falla", que="dibujo", t=str(x))
            time.sleep(.1)
        if toca:
            for c in p.clips + p.capas:  # lo que viene en un segundo se abre antes
                if c.ini - 1000000 < t < c.ini:
                    fs.da(c, c.fuente(c.ini))
                    break
            d = time.perf_counter() - t0
            time.sleep(max(0, 1 / min(60, max(24, p.fps)) - d - .001))
        fs.barre(p, t)


# ------------------------------------------------------------------ exportar
def exporta(job):
    import av
    from fractions import Fraction
    from PySide6.QtGui import QGuiApplication
    _app = QGuiApplication(["pachicut"])  # noqa: F841
    p, o, tmp = Escena(job["p"]), job["op"], job["dest"] + ".parte"
    dice(ev="exp", p=0, t="Preparando el sonido")
    prepara_sonido(p)
    gl = GL()
    r, fs = Render(gl), Fuentes(gl, None, False)
    w, h, n = p.ancho, p.alto, max(1, round(p.dur * p.fps / 1e6))
    bits = int(lim(w * h * p.fps * (.11 if o.get("hevc") else .17) * o.get("cal", 1), 2e6, 160e6))
    crf = {.6: 26, 1: 20, 1.8: 15}.get(o.get("cal", 1), 20) + (3 if o.get("hevc") else 0)
    try:
        with av.open(tmp, "w", format="mp4", options={"movflags": "+faststart"}) as c:
            v = c.add_stream("libx265" if o.get("hevc") else "libx264", rate=Fraction(p.fps))
            v.codec_context.width, v.codec_context.height, v.codec_context.pix_fmt = w, h, "yuv420p"
            v.codec_context.options = {"crf": str(crf), "preset": "fast", "maxrate": str(bits), "bufsize": str(bits * 2), **({"x265-params": "log-level=none", "tag": "hvc1"} if o.get("hevc") else {"profile": "high"})}
            cc = v.codec_context
            cc.time_base, cc.gop_size = Fraction(1, p.fps), p.fps * 2
            cc.colorspace = cc.color_primaries = cc.color_trc = 1
            cc.color_range = 1
            if o.get("hevc"):
                cc.codec_tag = "hvc1"
            a = c.add_stream("aac", rate=HZ, layout="stereo")
            a.codec_context.bit_rate = 256000
            mz, ca, tot = Mezclador(p, pcm_listo), 0, p.dur * HZ // 1000000
            col, err = queue.Queue(4), []

            def codifica():
                try:
                    while True:
                        q = col.get()
                        if q is None:
                            break
                        i, b = q
                        f = av.VideoFrame.from_ndarray(b, "rgba").reformat(format="yuv420p", dst_colorspace=1, dst_color_range=1)
                        f.pts, f.time_base = i, Fraction(1, p.fps)
                        f.colorspace, f.color_range = 1, 1
                        c.mux(v.encode(f))
                        while ca < tot and ca / HZ <= i / p.fps + .2:
                            suena()
                    while ca < tot:
                        suena()
                    c.mux(v.encode(None))
                    c.mux(a.encode(None))
                except Exception as x:
                    err.append(x)
                    while col.get() is not None:
                        pass

            def suena():
                nonlocal ca
                k = min(1024, tot - ca)
                f = av.AudioFrame.from_ndarray(np.ascontiguousarray(mz.mezcla(ca, k).T), "fltp", "stereo")
                f.sample_rate, f.pts, f.time_base = HZ, ca, Fraction(1, HZ)
                ca += k
                c.mux(a.encode(f))
            th = threading.Thread(target=codifica)
            th.start()
            t0, u = time.time(), -1
            for i in range(n):
                t = i * 1000000 // p.fps

                def da(k):
                    f = fs.da(k, k.fuente(t))
                    if f is None or not f.lista:
                        raise RuntimeError(f"No se pudo leer «{os.path.basename(k.src)}»")
                    return f
                try:
                    r.dibuja(p, t, w, h, da)
                except Exception as x:
                    err.append(x)
                b = np.empty((h, w, 4), np.uint8)
                if err:
                    break
                r.lee(b.ctypes.data)
                col.put((i, b))
                if i % 15 == 0:
                    fs.barre(p, t)
                q = int((i + 1) * 100 / n)
                if q != u or i % 30 == 0:
                    u, d = q, time.time() - t0
                    dice(ev="exp", p=q, t=f"Cuadro {i + 1} de {n}", falta=d / (i + 1) * (n - i - 1) if i > 20 else None)
            col.put(None)
            th.join()
            if err:
                raise err[0]
        os.replace(tmp, job["dest"])
        dice(ev="expfin", r=job["dest"], mb=os.path.getsize(job["dest"]) / 1048576, s=time.time() - t0)
    except Exception as x:
        os.path.exists(tmp) and os.unlink(tmp)
        dice(ev="expfin", error=str(x))
    sys.stdout.flush()
    os._exit(0)


def ligera(src):
    """Copia chica y fácil de recorrer, solo para editar con fluidez; se exporta desde el original."""
    import av
    os.nice(12)
    d = ruta_ligera(src)
    t = d + ".parte"
    if os.path.exists(d):
        return dice(ev="ligera", src=src, p=100)
    try:
        with av.open(src) as e, av.open(t, "w", format="mp4") as s:
            v = e.streams.video[0]
            v.codec_context.thread_type = "AUTO"
            k = min(1, 540 / min(v.codec_context.width, v.codec_context.height))
            w, h = round(v.codec_context.width * k / 2) * 2, round(v.codec_context.height * k / 2) * 2
            x = s.add_stream("libx264", rate=v.average_rate or 30)
            x.codec_context.width, x.codec_context.height, x.codec_context.pix_fmt = w, h, "yuv420p"
            x.codec_context.options = {"preset": "ultrafast", "crf": "19", "g": "8", "bf": "0", "tune": "fastdecode"}
            x.codec_context.time_base = v.time_base
            x.codec_context.colorspace = 1
            t0, tot, u, j = _segundos(e, v), float((v.duration or 0) * v.time_base) or (e.duration or 1) / 1e6, -1, None
            for f in e.decode(v):
                if f.pts is None:
                    continue
                if j is None:
                    j = dict(w=v.codec_context.width, h=v.codec_context.height, giro=round(-(f.rotation or 0)) % 360, hdr=_hdr(f), t0=0)
                    hd = bool(j["hdr"])
                m = {1: 1, 5: 5, 6: 5, 9: 9, 10: 9}.get(int(f.colorspace or 2), 1 if f.height >= 720 else 5)
                q = f.reformat(w, h, "yuv420p", src_colorspace=m, dst_colorspace=1, dst_color_range=1, interpolation="FAST_BILINEAR")
                q.pts, q.time_base = f.pts - round(t0 / v.time_base), v.time_base
                q.colorspace, q.color_range = 1, 1
                q.pict_type = 0
                if hd:
                    q.color_trc = 1
                s.mux(x.encode(q))
                z = int(float(q.pts * v.time_base) * 100 / tot)
                if z != u:
                    u = z
                    dice(ev="ligera", src=src, p=min(99, z))
            s.mux(x.encode(None))
        with open(d + ".json", "w") as f:
            json.dump(j, f)
        os.replace(t, d)
        dice(ev="ligera", src=src, p=100)
    except Exception as x:
        os.path.exists(t) and os.unlink(t)
        dice(ev="ligera", src=src, p=-1, t=str(x))


if __name__ == "__main__":
    q = sys.argv[1]
    if q == "vista":
        vista(sys.argv[2])
    elif q == "taller":
        taller()
    elif q == "exporta":
        with open(sys.argv[2]) as f:
            exporta(json.load(f))
    elif q == "ligera":
        ligera(sys.argv[2])
