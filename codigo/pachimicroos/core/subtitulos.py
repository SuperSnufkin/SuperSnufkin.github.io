"""Lee subtítulos .srt, .vtt y .ass en cualquier codificación común."""
import os
import re

EXT = (".srt", ".vtt", ".ass", ".ssa")


def _texto(ruta):
    with open(ruta, "rb") as f:
        b = f.read()
    for c in ("utf-8-sig", "utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252"):
        try:
            return b.decode(c)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1")


def _ms(h, m, s, f):
    return ((int(h or 0) * 60 + int(m)) * 60 + int(s)) * 1000 + int(f.ljust(3, "0")[:3])


def leer(ruta):
    """[(inicio, fin, texto)] en milisegundos."""
    t, o = _texto(ruta).replace("\r", ""), []
    if ruta.lower().endswith((".ass", ".ssa")):
        for l in t.splitlines():
            m = re.match(r"Dialogue:\s*[^,]*,(\d+):(\d+):(\d+)\.(\d+),(\d+):(\d+):(\d+)\.(\d+),(?:[^,]*,){6}(.*)", l)
            if m:
                x = re.sub(r"\{[^}]*\}", "", m[9]).replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ").strip()
                if x:
                    o.append((_ms(*m.groups()[:4]), _ms(*m.groups()[4:8]), x))
    else:
        for b in re.split(r"\n\s*\n", t):
            m = re.search(r"(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{1,3})\s*-->\s*(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{1,3})[^\n]*\n?(.*)", b, re.S)
            if m:
                x = re.sub(r"<[^>]+>|\{\\[^}]*\}", "", m[9]).strip()
                if x:
                    o.append((_ms(*m.groups()[:4]), _ms(*m.groups()[4:8]), x))
    return sorted(o)


def de_video(ruta):
    """Subtítulos junto al video, primero los que están en español."""
    base, d = os.path.splitext(os.path.basename(ruta))[0].lower(), os.path.dirname(ruta)
    o = []
    for c in (d, os.path.join(d, "Subs"), os.path.join(d, "subs"), os.path.join(d, "Subtítulos")):
        try:
            o += [os.path.join(c, n) for n in os.listdir(c) if n.lower().endswith(EXT) and n.lower().startswith(base)]
        except OSError:
            pass
    return sorted(set(o), key=lambda r: (not re.search(r"[._ -](es|spa|esp|español|spanish|lat)[._ -]", os.path.basename(r).lower()), r))
