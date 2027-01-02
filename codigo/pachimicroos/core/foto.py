"""Fotos: abrir con su orientación, guardar sin perder datos, y marca de agua. Lo usan Watermark, Darkroom y Paint."""
import io
import math
import os

from PIL import Image, ImageOps
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QTransform

Image.MAX_IMAGE_PIXELS = 400_000_000
EXT = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".gif")
FILTRO = "Imágenes (*.jpg *.jpeg *.png *.webp *.tif *.tiff *.bmp *.gif)"


def a_qimage(im):
    im = im.convert("RGBA")
    return QImage(im.tobytes(), im.width, im.height, im.width * 4, QImage.Format_RGBA8888).copy()


def a_pil(q):
    q = q.convertToFormat(QImage.Format_RGBA8888)
    return Image.frombytes("RGBA", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGBA", q.bytesPerLine(), 1)


def abrir(ruta, lado=None):
    """(QImage derecha, datos para guardar). Con lado, la abre ya reducida: mucho más rápido en fotos grandes."""
    with Image.open(ruta) as im:
        med = im.size
        datos = dict(exif=im.info.get("exif"), icc=im.info.get("icc_profile"), dpi=im.info.get("dpi"))
        if lado and im.format == "JPEG":
            im.draft("RGB", (lado, lado))
        im = ImageOps.exif_transpose(im)
        if (im.width > im.height) != (med[0] > med[1]):
            med = med[::-1]
        if lado:
            im.thumbnail((lado, lado), Image.LANCZOS)
        datos["medida"] = med if lado else im.size
        return a_qimage(im), datos


def guardar(q, ruta, datos=None, calidad=92, sin_lugar=True, sin_datos=False):
    """Guarda según la extensión, con perfil de color y datos de la cámara. Puede quitar la ubicación."""
    datos = datos or {}
    im = a_pil(q)
    e = os.path.splitext(ruta)[1].lower()
    k = {}
    if datos.get("icc"):
        k["icc_profile"] = datos["icc"]
    if datos.get("dpi"):
        k["dpi"] = tuple(float(x) for x in datos["dpi"])
    if datos.get("exif") and not sin_datos:
        try:
            x = Image.Exif()
            x.load(datos["exif"])
            x.pop(0x0112, None)  # la imagen ya va derecha
            if sin_lugar:
                x.pop(0x8825, None)
                x._ifds.pop(0x8825, None)
            k["exif"] = x.tobytes()
        except Exception:
            pass
    tmp = ruta + ".parte"
    if e in (".jpg", ".jpeg"):
        f = Image.new("RGB", im.size, "white")
        f.paste(im, mask=im.getchannel("A"))
        f.save(tmp, "JPEG", quality=calidad, subsampling=0 if calidad >= 90 else 2, optimize=True, **k)
    elif e == ".webp":
        k.pop("dpi", None)
        im.save(tmp, "WEBP", quality=calidad, method=4, **k)
    elif e in (".tif", ".tiff"):
        im.save(tmp, "TIFF", compression="tiff_lzw", **{a: b for a, b in k.items() if a != "exif"})
    else:
        if im.getchannel("A").getextrema()[0] == 255:
            im = im.convert("RGB")
        im.save(tmp, {".bmp": "BMP", ".gif": "GIF"}.get(e, "PNG"), **(k if e == ".png" else {}))
    os.replace(tmp, ruta)


# ------------------------------------------------------------------ marca de agua
MARCA = dict(tipo=0, texto="© 2027", fam="Inter", negrita=True, cursiva=False, color="#ffffff", imagen="", qr="https://supersnufkin.github.io", pos=8, libre=None, tam=5.0, op=85, giro=0, margen=3.0, sombra=True, mosaico=False, sep=60)


def _pieza(m, base):
    """Dibuja la marca sola, sin girar, a la medida que le toca según el lado corto de la foto."""
    alto = max(6.0, base * m["tam"] / 100)
    if m["tipo"] == 0:
        ls = (m["texto"] or " ").split("\n")
        f = QFont(m["fam"])
        f.setPixelSize(max(4, round(alto)))
        f.setBold(m["negrita"])
        f.setItalic(m["cursiva"])
        fm = QFontMetricsF(f)
        w, h = max(fm.horizontalAdvance(l) for l in ls) + alto * .3, fm.lineSpacing() * len(ls)
        o = QImage(math.ceil(w), math.ceil(h), QImage.Format_ARGB32_Premultiplied)
        o.fill(0)
        p = QPainter(o)
        p.setRenderHint(QPainter.Antialiasing)
        for i, l in enumerate(ls):
            q = QPainterPath()
            q.addText(QPointF(alto * .12, fm.lineSpacing() * i + fm.ascent()), f, l)
            if m["sombra"]:
                for k in (.05, .035, .02):
                    p.fillPath(q.translated(alto * k, alto * k * 1.2), QColor(0, 0, 0, 70))
            p.fillPath(q, QColor(m["color"]))
        p.end()
        return o
    if m["tipo"] == 1:
        if not m["imagen"] or not os.path.exists(m["imagen"]):
            return None
        o = QImage(m["imagen"])
        if o.isNull():
            try:
                o = abrir(m["imagen"])[0]
            except Exception:
                return None
        return o.convertToFormat(QImage.Format_ARGB32_Premultiplied).scaledToHeight(max(8, round(alto * 3)), Qt.SmoothTransformation)
    import segno
    if not m["qr"].strip():
        return None
    mat = list(segno.make(m["qr"], error="m").matrix)
    n = len(mat) + 4
    k = max(1, round(alto * 3.2 / n))
    o = QImage(n * k, n * k, QImage.Format_ARGB32_Premultiplied)
    c = QColor(m["color"])
    claro = c.lightness() > 128
    o.fill(c if claro else QColor("white"))
    p = QPainter(o)
    for y, f in enumerate(mat):
        for x, v in enumerate(f):
            if v:
                p.fillRect((x + 2) * k, (y + 2) * k, k, k, QColor("#111111") if claro else c)
    p.end()
    return o


def caja_marca(m, w, h):
    """(pieza girada, rectángulo) de la marca sobre una foto de w × h."""
    o = _pieza(m, min(w, h))
    if o is None:
        return None, QRectF()
    if m["giro"]:
        o = o.transformed(QTransform().rotate(m["giro"]), Qt.SmoothTransformation)
    g = min(w, h) * m["margen"] / 100
    if m.get("libre"):
        x, y = m["libre"][0] * w - o.width() / 2, m["libre"][1] * h - o.height() / 2
    else:
        i, j = m["pos"] % 3, m["pos"] // 3
        x = (g, (w - o.width()) / 2, w - o.width() - g)[i]
        y = (g, (h - o.height()) / 2, h - o.height() - g)[j]
    return o, QRectF(x, y, o.width(), o.height())


def marcar(q, m):
    """Pone la marca sobre la imagen (modifica q) y devuelve el rectángulo que ocupa."""
    o, r = caja_marca(m, q.width(), q.height())
    if o is None:
        return r
    p = QPainter(q)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.setOpacity(m["op"] / 100)
    if m["mosaico"]:
        s = min(q.width(), q.height()) * m["sep"] / 400
        dx, dy = o.width() + s, o.height() + s
        y, k = -dy / 2, 0
        while y < q.height():
            x = -dx * (.5 if k % 2 else 1)
            while x < q.width():
                p.drawImage(QPointF(x, y), o)
                x += dx
            y += dy
            k += 1
        r = QRectF()
    else:
        p.drawImage(r.topLeft(), o)
    p.end()
    return r


def a_bytes(q, formato="PNG"):
    b = io.BytesIO()
    a_pil(q).save(b, formato)
    return b.getvalue()
