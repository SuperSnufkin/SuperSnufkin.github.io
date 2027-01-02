"""PachiCut: el proyecto y sus operaciones de edición, igual que en la app de Android.

El proyecto es un diccionario con el mismo formato JSON del teléfono; tiempos en milisegundos.
`Escena` es la lectura que hacen el motor de imagen y el mezclador, en microsegundos."""
import bisect
import copy
import math
import time

TRS = [("Básicas", [(1, "Disolver"), (2, "A negro"), (3, "A blanco"), (4, "Barrido"), (15, "Grumos")]), ("Movimiento", [(5, "Deslizar"), (6, "Empujar"), (8, "Zoom"), (12, "Látigo"), (16, "Giro")]), ("Película", [(9, "Fuga de luz"), (10, "Desenfoque"), (11, "Interferencia")]), ("Máscaras", [(7, "Iris"), (13, "Reloj"), (14, "Persianas")])]
FX = [(1, "Grano"), (10, "Película vieja"), (11, "Fuga de luz"), (2, "Viñeta"), (5, "Resplandor"), (15, "Barras de cine"), (9, "VHS"), (8, "Interferencia"), (6, "Aberración"), (13, "Cámara en mano"), (14, "Pulso"), (3, "Desenfoque"), (4, "Nitidez"), (7, "Pixelado"), (12, "Espejo"), (16, "Negativo"), (17, "Trama")]
FILTROS = [("Natural", None), ("Banqueta", dict(con=22, sat=-12, temp=6, sh=10, bl=-8)), ("Tacuba", dict(con=30, temp=22, sat=8, hl=-20, gain=[.06, .01, -.08, 0])), ("Lluvia", dict(temp=-28, con=18, sat=-18, lift=[-.03, 0, .07, 0])), ("Jacaranda", dict(tint=18, sat=12, vib=25, hl=-12)), ("Neón", dict(con=32, sat=26, temp=-14, tint=14, bl=-14)), ("Desvaído", dict(fade=70, con=-14, sat=-22, temp=10)), ("Cine", dict(con=20, lift=[-.05, .01, .07, 0], gain=[.1, .02, -.09, 0], sat=-6)), ("Dorado", dict(temp=42, sat=10, hl=-24, sh=14)), ("Plata", dict(bn=100, con=26, bnr=40, bng=45, bnb=15)), ("Tri-B/N", dict(bn=100, con=58, bnr=62, bng=32, bnb=6, bl=-12)), ("Niebla", dict(bn=100, con=-18, fade=60, bnr=25, bng=60, bnb=15)), ("Sepia", dict(bn=88, gain=[.16, .04, -.16, 0], con=12, fade=20))]
FUENTES = [("Barlow-Bold.ttf", "Barlow"), ("Montserrat.ttf", "Montserrat"), ("BebasNeue-Regular.ttf", "Bebas"), ("Anton-Regular.ttf", "Anton"), ("LibreCaslonText.ttf", "Caslon"), ("LibreCaslonText-Italic.ttf", "Cursiva"), ("PlayfairDisplay.ttf", "Playfair"), ("SpecialElite-Regular.ttf", "Máquina"), ("SpaceMono-Regular.ttf", "Mono"), ("Caveat.ttf", "A mano")]
COLORES = ["#ffffff", "#101214", "#ffb020", "#ffe14d", "#ff5a4d", "#ff8fb0", "#8f6fe0", "#3f86ff", "#5fc4c9", "#4fc46a"]
EQS = ["Normal", "Voz clara", "Sin graves", "Más graves", "Brillo", "Teléfono", "Lejano"]
LENGUAS = [("es", "Español"), ("en", "Inglés"), ("pt", "Portugués"), ("fr", "Francés"), ("it", "Italiano"), ("de", "Alemán")]
ANIMA = [(0, "Fijo"), (1, "Aparece"), (2, "Sube"), (3, "Baja"), (4, "Crece"), (5, "Desliza"), (6, "Se escribe"), (7, "Cae")]
ASPECTOS = [("16:9", "YouTube"), ("9:16", "Reel"), ("1:1", "Cuadrado"), ("4:5", "Vertical")]
LISTAS = {"clip": "clips", "over": "over", "text": "texts", "fx": "fx", "audio": "audio"}
VACIA = dict(s=1.0, x=0.0, y=0.0, r=0.0, o=1.0)
ESTILO_SUB = dict(font="Barlow-Bold.ttf", size=44, color="#ffffff", y=.36, x=0, shadow=60, mw=86)

_n = 0
cl = copy.deepcopy


def nid():
    global _n
    _n += 1
    v, s = int(time.time() * 1000) * 1000 + _n % 1000, ""
    while v:
        v, r = divmod(v, 36)
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    return s


def lim(v, a, b):
    return max(a, min(b, v))


def fmt(t, d=1):
    t = max(0, t)
    return f"{int(t // 60000)}:{int(t // 1000) % 60:02}" + (f".{int(t % 1000 // 100)}" if d else "")


def dur_c(c):
    return (c["out"] - c["in"]) / (c.get("speed") or 1)


def con_src(k):
    return k in ("clip", "over", "audio")


def largo(k, o):
    return dur_c(o) if con_src(k) else o["end"] - o["start"]


def _mezcla(ks, d, campos):
    if d <= ks[0]["t"]:
        return {n: ks[0][n] for n in campos}
    for a, b in zip(ks, ks[1:]):
        if d < b["t"]:
            z = (d - a["t"]) / max(1, b["t"] - a["t"])
            if len(campos) > 1:
                z = z * z * (3 - 2 * z)
            return {n: a[n] + (b[n] - a[n]) * z for n in campos}
    return {n: ks[-1][n] for n in campos}


def pose_en(c, d):
    k = c.get("keys")
    return _mezcla(k, d, "sxyro") if k else {n: VACIA[n] if c.get(n) is None else c[n] for n in "sxyro"}


def vol_en(c, d):
    k = c.get("vk")
    return _mezcla(k, d, "v")["v"] if k else 100


def _mueve(k, o, t):
    d = o.get("end", 0) - o["start"]
    o["start"] = max(0, round(t))
    if not con_src(k):
        o["end"] = o["start"] + d


class Edicion:
    """Operaciones sobre un proyecto abierto."""

    def __init__(self, p):
        self.p = p

    @staticmethod
    def nuevo(asp, nombre):
        return dict(v=1, id=nid(), name=nombre, aspect=asp, res=1080, fps=30, bg="#000000", link=True, clips=[], over=[], texts=[], fx=[], audio=[], subs=None, tr={}, media={}, dur=0)

    @property
    def ancho_mayor(self):
        a, b = map(int, self.p["aspect"].split(":"))
        return a >= b

    # ------------------------------------------------------------ tiempos
    def inicios(self):
        r, t, a = [], 0, None
        for c in self.p["clips"]:
            if a and (a.get("tr") or {}).get("t"):
                t -= min(a["tr"]["d"], dur_c(a) / 2, dur_c(c) / 2)
            r.append(t)
            t += dur_c(c)
            a = c
        self.fin = t
        return r

    def total(self):
        self.inicios()
        t = self.fin
        for o in self.p["over"]:
            t = max(t, o["start"] + dur_c(o))
        if not self.p["clips"]:
            for o in self.p["audio"]:
                t = max(t, o["start"] + dur_c(o))
        return t

    def lista(self, k):
        return (self.p["subs"]["items"] if self.p.get("subs") else []) if k == "sub" else self.p[LISTAS[k]]

    def busca(self, s):
        return next((x for x in self.lista(s[0]) if x["id"] == s[1]), None) if s else None

    def inicio(self, k, o):
        return self.inicios()[self.p["clips"].index(o)] if k == "clip" else o["start"]

    def clip_en(self, t):
        s = self.inicios()
        for i in range(len(s) - 1, -1, -1):
            if s[i] - .5 <= t <= s[i] + dur_c(self.p["clips"][i]) + .5:
                return i
        return -1

    def carril(self, k, s, d, no=None):
        n = 0
        while any(o is not no and o.get("lane", 0) == n and s < o["start"] + largo(k, o) - 1 and s + d > o["start"] + 1 for o in self.lista(k)):
            n += 1
        return n

    def compacta(self, k):
        u = sorted({o.get("lane", 0) for o in self.lista(k)})
        for o in self.lista(k):
            o["lane"] = u.index(o.get("lane", 0))

    # ------------------------------------------------------------ edición
    def con_ancla(self, fn, deja=False):
        """Edita la pista principal y deja lo demás pegado al mismo momento de cada clip."""
        C = self.p["clips"]
        if self.p.get("link") is False:
            return fn()
        s, an = self.inicios(), []

        def pon(k, o):
            i = self.clip_en(o["start"])
            if i >= 0:
                c = C[i]
                an.append((k, o, c["id"], c["src"], c["in"] + (o["start"] - s[i]) * (c.get("speed") or 1), [x["id"] for x in C[i + 1:]]))
        for k in ("text", "fx", "over", "sub"):
            for o in self.lista(k):
                pon(k, o)
        for o in self.p["audio"]:
            if o.get("voz"):
                pon("audio", o)
        r = fn()
        C, n = self.p["clips"], self.inicios()
        cabe = lambda c, f: c["in"] - 1 <= f <= c["out"] + 1
        for k, o, ide, src, f, sig in an:
            i = next((i for i, c in enumerate(C) if c["id"] == ide and cabe(c, f)), -1)
            if i < 0:
                i = next((i for i, c in enumerate(C) if c["src"] == src and cabe(c, f) and c.get("de") == ide), -1)
            if i >= 0:
                _mueve(k, o, n[i] + (f - C[i]["in"]) / (C[i].get("speed") or 1))
                continue
            if k == "sub":
                if not deja:
                    self.p["subs"]["items"] = [x for x in self.p["subs"]["items"] if x is not o]
                continue
            i = next((i for i, c in enumerate(C) if c["id"] == ide), -1)
            if i >= 0:
                _mueve(k, o, n[i] if f < C[i]["in"] else max(n[i], n[i] + dur_c(C[i]) - largo(k, o)))
                continue
            q = next((j for x in sig for j, c in enumerate(C) if c["id"] == x), None)
            _mueve(k, o, n[q] if q is not None else max(0, self.fin - largo(k, o)))
        return r

    def parte(self, k, o, t):
        """Corta en el tiempo t de la línea; devuelve la segunda mitad."""
        s = self.inicio(k, o)
        d = t - s
        if d < 60 or d > largo(k, o) - 60:
            return None
        b = cl(o)
        b["id"] = nid()
        if con_src(k):
            f = o["in"] + d * (o.get("speed") or 1)
            b["in"] = o["out"] = f
            b["de"] = o["id"]
            self._reparte(o, b, d)
            o["fout"] = b["fin"] = o["fo"] = b["fi"] = 0
        if k == "clip":
            o.pop("tr", None)
            C = self.p["clips"]
            C.insert(C.index(o) + 1, b)
            return b
        if not con_src(k):
            o["end"] = t
        if k == "text":
            b["ai"] = o["ao"] = 0
        b["start"] = t
        if k == "sub":
            for c in ("text", "en"):
                w = (o.get(c) or "").split()
                n = max(1, round(len(w) * d / (b["end"] - s)))
                o[c], b[c] = " ".join(w[:n]), " ".join(w[n:]) or ("…" if c == "text" else "")
        lis = self.lista(k)
        lis.insert(lis.index(o) + 1, b)
        return b

    @staticmethod
    def _reparte(o, b, d):
        if o.get("keys"):
            m = pose_en(o, d)
            ks = o["keys"]
            b["keys"] = [{"t": 0, **m}] + [{**q, "t": q["t"] - d} for q in ks if q["t"] > d]
            o["keys"] = [q for q in ks if q["t"] < d] + [{"t": d, **m}]
        if o.get("vk"):
            v, vs = vol_en(o, d), o["vk"]
            b["vk"] = [{"t": 0, "v": v}] + [{"t": q["t"] - d, "v": q["v"]} for q in vs if q["t"] > d]
            o["vk"] = [q for q in vs if q["t"] < d] + [{"t": d, "v": v}]

    def recorta(self, k, o, lado, t):
        """Quita lo que está antes ('l') o después ('r') del tiempo t."""
        s = self.inicio(k, o)
        d = t - s
        if d < 60 or d > largo(k, o) - 60:
            return False

        def f():
            if not con_src(k):
                o["start" if lado == "l" else "end"] = t
                return
            v = o.get("speed") or 1
            b = cl(o)
            self._reparte(o, b, d)
            if lado == "l":
                o["keys"], o["vk"] = b.get("keys") or [], b.get("vk") or []
                if o.get("kind") == "image":
                    o["out"] -= d * v
                else:
                    o["in"] += d * v
                if k != "clip":
                    o["start"] = t
            else:
                o["out"] = o["in"] + d * v
        self.con_ancla(f) if k == "clip" else f()
        return True

    def quita(self, k, o):
        if k == "clip":
            def f():
                C = self.p["clips"]
                i = C.index(o)
                C.pop(i)
                if i and i == len(C):
                    C[i - 1].pop("tr", None)
            self.con_ancla(f)
        elif k == "sub":
            self.p["subs"]["items"] = [x for x in self.p["subs"]["items"] if x is not o]
        else:
            self.p[LISTAS[k]] = [x for x in self.lista(k) if x is not o]
            self.compacta(k)

    def clip_de(self, m):
        c = dict(id=nid(), src=m["src"], kind=m["kind"], name=m["name"], out=3000 if m["kind"] == "image" else m["dur"], speed=1, vol=100)
        c["in"] = 0
        c["fit"] = "blur" if m.get("w") and m.get("h") and (m["w"] > m["h"]) != self.ancho_mayor else "fit"
        return c

    def duplica(self, k, o):
        b = cl(o)
        b["id"] = nid()
        if k == "clip":
            C = self.p["clips"]
            self.con_ancla(lambda: C.insert(C.index(o) + 1, b))
        else:
            d = largo(k, o)
            _mueve(k, b, o["start"] + d)
            b["lane"] = self.carril(k, b["start"], d)
            self.lista(k).append(b)
        return b

    def velocidad(self, k, o, v):
        def f():
            r = (o.get("speed") or 1) / v
            for q in (o.get("keys") or []) + (o.get("vk") or []):
                q["t"] *= r
            o["speed"] = v
        self.con_ancla(f) if k == "clip" else f()

    def pon_pose(self, k, o, t, **x):
        """Cambia la pose; si hay fotogramas clave, crea o ajusta el de este momento."""
        if not o.get("keys"):
            return o.update(x)
        d = lim(t - self.inicio(k, o), 0, dur_c(o))
        q = next((z for z in o["keys"] if abs(z["t"] - d) < 60), None)
        if not q:
            q = {"t": d, **pose_en(o, d)}
            o["keys"].append(q)
            o["keys"].sort(key=lambda a: a["t"])
        q.update(x)

    def llave(self, k, o, t):
        """Pone o quita un fotograma clave. Devuelve False si t está fuera del clip."""
        d = t - self.inicio(k, o)
        if d < -1 or d > dur_c(o) + 1:
            return False
        ks = o["keys"] = o.get("keys") or []
        q = next((z for z in ks if abs(z["t"] - d) < 60), None)
        if q:
            if len(ks) == 1:
                o.update(pose_en(o, 0))
            ks.remove(q)
        else:
            ks.append({"t": max(0, d), **pose_en(o, d)})
            ks.sort(key=lambda a: a["t"])
        return True

    def subs(self):
        if not self.p.get("subs"):
            self.p["subs"] = dict(items=[], show="o", lang="es", style=dict(ESTILO_SUB))
        return self.p["subs"]

    def texto_sub(self, o):
        m = self.p["subs"].get("show", "o")
        a, b = o.get("text", ""), o.get("en", "")
        return (b or a) if m == "en" else a + "\n" + b if m == "both" and b else a

    def srt(self, en=False):
        def h(t):
            t = round(t)
            return f"{t // 3600000:02}:{t // 60000 % 60:02}:{t // 1000 % 60:02},{t % 1000:03}"
        return "\n".join(f"{i + 1}\n{h(o['start'])} --> {h(o['end'])}\n{(o.get('en') or o['text']) if en else o['text']}\n" for i, o in enumerate(sorted(self.lista("sub"), key=lambda o: o["start"])))

    def desde_srt(self, t):
        import re
        r = []
        ms = lambda s: (lambda h, m, x: (int(h) * 3600 + int(m) * 60 + float(x.replace(",", "."))) * 1000)(*s.split(":"))
        for b in re.split(r"\n\s*\n", t.replace("\r", "")):
            m = re.search(r"(\d+:\d\d:\d\d[,.]\d+)\s*-->\s*(\d+:\d\d:\d\d[,.]\d+)[^\n]*\n(.+)", b, re.S)
            if m:
                r.append(dict(id=nid(), start=ms(m[1]), end=ms(m[2]), text=re.sub(r"<[^>]+>", "", m[3]).strip().replace("\n", " "), en=""))
        return r

    def copia_otro(self):
        """Copia para reel de un proyecto horizontal, o al revés."""
        q, h = cl(self.p), self.ancho_mayor
        q.update(id=nid(), aspect="9:16" if h else "16:9", name=self.p["name"] + (" · reel" if h else " · horizontal"))
        for c in q["clips"]:
            m = q["media"].get(c["src"], {})
            if not c.get("keys") and c.get("fit", "fit") != "fill":
                c["fit"] = "fill" if h and m.get("w", 1) > m.get("h", 1) else "blur"
        if q.get("subs"):
            q["subs"]["style"] = {**q["subs"]["style"], "y": .27 if h else .36, "size": 56 if h else 44}
        return q


# ------------------------------------------------------------------ lo que lee el motor
us = lambda ms: round((ms or 0) * 1000)


class Sonido:
    def __init__(self, j, ini):
        g = j.get
        self.id, self.src, self.ini, self.ent, self.sal = g("id", ""), g("src", ""), ini, us(g("in")), us(g("out"))
        self.vel = lim(g("speed") or 1, .1, 10)
        self.vol = (100 if g("vol") is None else g("vol")) / 100
        self.mudo, self.f_in, self.f_out, self.eq = bool(g("mute")), us(g("fin")), us(g("fout")), g("eq") or 0
        self.baja, self.voz, self.tono = (g("duck") or 0) / 100, bool(g("voz")), g("pitch") is not False
        self.puntos = sorted((us(q["t"]), q["v"] / 100) for q in g("vk") or [])
        self.dur = round((self.sal - self.ent) / self.vel)
        self.cruce_in = self.cruce_out = 0
        self.carril = g("lane") or 0

    @property
    def fin(self):
        return self.ini + self.dur

    @property
    def clave(self):
        return f"e:{self.src}:{self.ent}:{self.sal}:{self.vel}"


class Clip(Sonido):
    def __init__(self, j, ini):
        super().__init__(j, ini)
        g = j.get
        self.j, self.imagen, self.ajuste = j, g("kind") == "image", g("fit") or "fit"
        self.fh, self.fv, self.giro, self.corte = bool(g("fh")), bool(g("fv")), g("q") or 0, g("crop") or [0, 0, 0, 0]
        self.color = g("color") or None
        t = g("tr") or {}
        self.tr, self.tr_dur0, self.tr_suave, self.tr_dur = t.get("t") or 0, us(t.get("d", 800)), t.get("s", 50) / 100, 0
        self.a_in, self.a_out = us(g("fi")), us(g("fo"))

    def fuente(self, t):
        return self.ent + round((t - self.ini) * self.vel)

    def pose(self, t):
        d = t - self.ini
        p = pose_en(self.j, d / 1000)
        if self.a_in and d < self.a_in:
            p["o"] *= d / self.a_in
        if self.a_out and d > self.dur - self.a_out:
            p["o"] *= (self.dur - d) / self.a_out
        p["o"] = lim(p["o"], 0, 1)
        return p


class Texto:
    def __init__(self, j, st=None, texto=None):
        e = (st or j).get
        n = lambda k, d: d if e(k) is None else e(k)
        self.ini, self.fin, self.texto = us(j["start"]), us(j["end"]), j.get("text", "") if texto is None else texto
        self.fuente, self.tam, self.color, self.fondo, self.borde = n("font", "Barlow-Bold.ttf"), n("size", 54), n("color", "#ffffff"), e("bg") or "", e("stroke") or ""
        self.borde_ancho, self.sombra, self.x, self.y, self.giro = n("sw", 6), n("shadow", 40), n("x", 0), n("y", 0), n("r", 0)
        self.alinea, self.espacio, self.mayus, self.entra, self.sale, self.ancho = n("al", 1), n("ls", 0), bool(e("up")), e("ai") or 0, e("ao") or 0, n("mw", 88)
        self.orden = j.get("lane") or 0


class Efecto:
    def __init__(self, j):
        self.ini, self.fin, self.tipo, self.amt = us(j["start"]), us(j["end"]), j.get("t", 0), j.get("amt", 60) / 100


class Escena:
    def __init__(self, j):
        g = j.get
        self.j, self.fps, self.fondo, self.pistas = j, lim(g("fps") or 30, 10, 120), g("bg") or "#000000", g("tr") or {}
        aw, ah = map(int, (g("aspect") or "16:9").split(":"))
        lado = int(g("res") or 1080)  # el lado corto, como en «1080p»
        if aw >= ah:
            self.alto, self.ancho = lado & ~1, round(lado * aw / ah / 2) * 2
        else:
            self.ancho, self.alto = lado & ~1, round(lado * ah / aw / 2) * 2
        t, self.clips = 0, []
        for i, c in enumerate(g("clips") or []):
            x = Clip(c, t)
            if i and self.clips[-1].tr:
                p = self.clips[-1]
                d = min(p.tr_dur0, p.dur // 2, x.dur // 2)
                p.tr_dur = p.cruce_out = x.cruce_in = d
                x.ini = t - d
            self.clips.append(x)
            t = x.fin
        self.capas = [Clip(o, us(o["start"])) for o in sorted(g("over") or [], key=lambda o: o.get("lane") or 0)]
        t = max([t, *(c.fin for c in self.capas)])
        self.audios = [Sonido(o, us(o["start"])) for o in g("audio") or []]
        if not self.clips:
            t = max([t, *(s.fin for s in self.audios)])
        self.textos = [] if self.apagada("text") else sorted((Texto(o) for o in g("texts") or []), key=lambda x: x.orden)
        sub = g("subs")
        if sub and not self.apagada("subs"):
            e = Edicion(j)
            self.textos += [Texto(o, sub.get("style") or {}, s) for o in sub["items"] if (s := e.texto_sub(o)).strip()]
        self.efectos = [Efecto(o) for o in g("fx") or []]
        self.dur = t
        self._ini = [c.ini for c in self.clips]

    def apagada(self, p):
        return bool(self.pistas.get(p))

    def principal(self, t):
        """Clip principal en t y, si hay transición, el siguiente."""
        i = bisect.bisect_right(self._ini, t) - 1
        if i < 0 or t > self.clips[i].fin:
            return -1, -1
        if i and self.clips[i - 1].tr_dur and t < self.clips[i - 1].fin:
            return i - 1, i
        return i, -1


def curva(p):
    """Curva monótona por los puntos dados; devuelve una función de 0–1 a 0–1."""
    if not p or len(p) < 4:
        return lambda q: q
    x, y = p[::2], p[1::2]
    n = len(x)
    d = [(y[i + 1] - y[i]) / max(1e-4, x[i + 1] - x[i]) for i in range(n - 1)]
    m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]

    def f(q):
        if q <= x[0]:
            return y[0]
        if q >= x[-1]:
            return y[-1]
        k = bisect.bisect_left(x, q) - 1
        h = x[k + 1] - x[k]
        s = (q - x[k]) / h
        a, b = s * s, s * s * s
        return lim((2 * b - 3 * a + 1) * y[k] + (b - 2 * a + s) * h * m[k] + (3 * a - 2 * b) * y[k + 1] + (b - a) * h * m[k + 1], 0, 1)
    return f


def curva_de_color(v):
    """Punto de la rueda de color (de −1 a 1) desde r,g,b."""
    a, g, z = v[:3]
    return a - (g + z) / 2, (g - z) * .866


def de_rueda(u, v):
    m = math.hypot(u, v)
    if m > .42:
        u, v = u * .42 / m, v * .42 / m
    return [u * 2 / 3, -u / 3 + v / 1.732, -u / 3 - v / 1.732]
