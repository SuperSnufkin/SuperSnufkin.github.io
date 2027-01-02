"""PachiCut: la línea de tiempo. Dibujo, zoom, recorte y mover con el ratón, e imanes."""
import os
import time

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QAbstractScrollArea, QFrame

from core import icons, theme
from core.cutmodelo import FX, cl, con_src, dur_c, fmt, largo, lim, vol_en, _mueve
from core.cutmotor import ruta_pcm
from core.cuttexto import Guarda

IZQ, REGLA = 44, 28
ALTOS = {"clip": 64, "over": 44, "text": 28, "sub": 28, "fx": 28, "audio": 44}
TINTE = {"text": "#2f6fe0", "sub": "#9a6412", "fx": "#7d4cc9", "audio": "#14735f", "voz": "#8f3a4f", "clip": "#33424e"}
PASOS = [100, 200, 500, 1000, 2000, 5000, 10000, 15000, 30000, 60000, 120000, 300000, 600000]


class Tiempo(QAbstractScrollArea):
    """ed: el editor, con ed.e (Edicion), ed.t, ed.sel, ed.mini(src, ms, imagen) y las acciones."""
    soltaron = Signal(list, float, str)  # rutas, tiempo, pista

    def __init__(self, ed):
        super().__init__()
        self.ed, self.z, self.arr, self.iman, self.filas, self.pk = ed, .06, None, None, [], Guarda(60)
        self.pegar = True
        self.setFrameShape(QFrame.NoFrame)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setMinimumHeight(150)
        self.viewport().setMouseTracking(True)
        self.setAcceptDrops(True)
        self.auto = QTimer(self, interval=16, timeout=self._auto)
        for b in (self.horizontalScrollBar(), self.verticalScrollBar()):
            b.valueChanged.connect(self.viewport().update)
        self.setAccessibleName("Línea de tiempo")

    # ------------------------------------------------------------ medidas
    def X(self, t):
        return IZQ + 6 + t * self.z - self.horizontalScrollBar().value()

    def t_en(self, x):
        return (x - IZQ - 6 + self.horizontalScrollBar().value()) / self.z

    def arma(self):
        """Vuelve a calcular las pistas después de un cambio."""
        e = self.ed.e
        self.filas, y = [], REGLA + 2
        if not e:
            return self.viewport().update()
        for k in ("clip", "over", "text", "sub", "fx", "audio"):
            l = e.lista(k)
            if not l and k != "clip":
                continue
            m = max((o.get("lane", 0) for o in l), default=0) if k != "clip" else 0
            for n in range(m + 1):
                p = {"clip": "main", "over": "over", "text": "text", "sub": "subs", "fx": "fx", "audio": f"a{n}"}[k]
                self.filas.append((k, n, y, ALTOS[k], p))
                y += ALTOS[k] + 5
        self.alto, self.ini, self.tot = y, e.inicios(), e.total()
        h, v = self.horizontalScrollBar(), self.verticalScrollBar()
        w = self.viewport().width() - IZQ
        h.setPageStep(w)
        h.setSingleStep(40)
        h.setRange(0, max(0, int(self.tot * self.z + w * .5 - w)) if self.tot * self.z > w * .8 else 0)
        v.setPageStep(self.viewport().height())
        v.setRange(0, max(0, y - self.viewport().height()))
        self.viewport().update()

    def resizeEvent(self, e):
        self.arma()

    def zoom(self, z, x=None):
        x = self.X(self.ed.t) if x is None else x
        if not IZQ <= x <= self.viewport().width():
            x = self.viewport().width() / 2
        t = self.t_en(x)
        self.z = lim(z, .002, 1)
        self.arma()
        self.horizontalScrollBar().setValue(int(t * self.z - (x - IZQ - 6)))
        self.ed.zoom_cambio(self.z)

    def todo(self):
        if self.ed.e and self.ed.e.total():
            self.zoom((self.viewport().width() - IZQ - 40) / self.ed.e.total())
            self.horizontalScrollBar().setValue(0)

    def sigue(self):
        """Mantiene a la vista la línea de reproducción."""
        x, w = self.X(self.ed.t), self.viewport().width()
        if x > w - 40 or x < IZQ:
            self.horizontalScrollBar().setValue(int(self.ed.t * self.z - (w - IZQ) * .15))
        self.viewport().update()

    def caja(self, k, o, fila=None):
        f = fila or next((f for f in self.filas if f[0] == k and f[1] == (0 if k == "clip" else o.get("lane", 0))), None)
        if not f:
            return QRectF()
        s = self.ini[self.ed.e.p["clips"].index(o)] if k == "clip" else o["start"]
        return QRectF(self.X(s), f[2] - self.verticalScrollBar().value(), max(4, largo(k, o) * self.z - 1.5), f[3])

    def en(self, p):
        """(tipo, elemento, orilla) bajo el ratón."""
        if p.x() < IZQ or p.y() < REGLA:
            return None
        for f in self.filas:
            y = f[2] - self.verticalScrollBar().value()
            if y <= p.y() < y + f[3]:
                mejor = None
                for o in self.ed.e.lista(f[0]):
                    if f[0] != "clip" and o.get("lane", 0) != f[1]:
                        continue
                    r = self.caja(f[0], o, f)
                    m = min(8, r.width() / 3)
                    if r.adjusted(-3, 0, 3, 0).contains(p):
                        mejor = (f[0], o, "l" if p.x() < r.x() + m else "r" if p.x() > r.right() - m else "")
                        if self.ed.sel == (f[0], o["id"]):
                            return mejor
                return mejor
        return None

    def trans_en(self, p):
        C = self.ed.e.p["clips"] if self.ed.e else []
        for i in range(len(C) - 1):
            if self._botra(i).adjusted(-3, -3, 3, 3).contains(p):
                return i
        return None

    def _botra(self, i):
        C = self.ed.e.p["clips"]
        t = C[i].get("tr") or {}
        d = min(t["d"], dur_c(C[i]) / 2, dur_c(C[i + 1]) / 2) if t.get("t") else 0
        x = self.X(self.ini[i + 1] + d / 2)
        y = self.filas[0][2] - self.verticalScrollBar().value() + 20
        return QRectF(x - 12, y, 24, 24)

    # ------------------------------------------------------------ dibujo
    def paintEvent(self, ev):
        t, p = theme.current(), QPainter(self.viewport())
        W, H = self.viewport().width(), self.viewport().height()
        p.fillRect(self.viewport().rect(), QColor(t["pan"]))
        if not self.ed.e:
            return
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont(theme.family())
        f.setPixelSize(11)
        p.setFont(f)
        P, v = self.ed.e.p, self.verticalScrollBar().value()
        p.setClipRect(0, REGLA, W, H - REGLA)
        for k, n, y, al, pi in self.filas:
            y -= v
            p.fillRect(QRectF(IZQ, y, W, al), QColor(t["bg"]))
            off = P["tr"].get(pi)
            p.setOpacity(.35 if off else 1)
            p.setClipRect(QRectF(IZQ, max(REGLA, y), W, al))
            for o in self.ed.e.lista(k):
                if k == "clip" or o.get("lane", 0) == n:
                    r = self.caja(k, o, (k, n, y + v, al, pi))
                    if r.right() > IZQ and r.x() < W and not (self.arr and self.arr.get("on") == "mov" and self.arr["o"] is o):
                        self._item(p, t, k, o, r)
            p.setOpacity(1)
            p.setClipRect(0, REGLA, W, H - REGLA)
            son = pi == "main" or pi[0] == "a"
            p.fillRect(QRectF(0, y, IZQ - 2, al), QColor(t["up"]))
            i = icons.pixmap("menos" if off and not son else "vol" if son else "ojo", t["dim"] if off else t["ac"], 17)
            p.drawPixmap(QPointF(13, y + al / 2 - 8.5), i)
            if off:
                p.setPen(QPen(QColor(t["danger"]), 1.6))
                p.drawLine(QPointF(13, y + al / 2 + 8), QPointF(30, y + al / 2 - 8))
        p.setClipRect(IZQ, REGLA, W, H)
        C = P["clips"]
        if not C and self.filas:
            p.setPen(QColor(t["dim"]))
            p.drawText(QRectF(IZQ, self.filas[0][2] - v, W - IZQ, 64), Qt.AlignCenter, "Agrega videos o fotos, o arrástralos aquí")
        for i in range(len(C) - 1):
            r, on = self._botra(i), (C[i].get("tr") or {}).get("t")
            p.setPen(QPen(QColor(t["bg"]), 2))
            p.setBrush(QColor(t["ac"] if on else t["ink"]))
            p.drawRoundedRect(r, 7, 7)
            p.drawPixmap(QPointF(r.x() + 5, r.y() + 5), icons.pixmap("trans" if on else "mas", t["on"] if on else t["bg"], 14))
        a = self.arr
        if a and a.get("on") == "mov":
            r = QRectF(a["r"])
            p.setOpacity(.85)
            self._item(p, t, a["k"], a["o"], r)
            p.setOpacity(1)
            if a["k"] == "clip" and a.get("dest") is not None:
                x = self.X(self.ini[a["dest"]] if a["dest"] < len(C) else self.ed.e.fin)
                p.fillRect(QRectF(x - 2, self.filas[0][2] - v - 3, 4, 70), QColor(t["ac"]))
        if self.iman is not None:
            p.setPen(QPen(QColor(t["warm"]), 1.4, Qt.DashLine))
            p.drawLine(QPointF(self.X(self.iman), REGLA), QPointF(self.X(self.iman), H))
        self._regla(p, t, W)
        x = self.X(self.ed.t)
        if x >= IZQ - 1:
            p.setClipping(False)
            p.setPen(QPen(QColor(t["ink"]), 1.6))
            p.drawLine(QPointF(x, 10), QPointF(x, H))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t["ink"]))
            p.drawPolygon(QPolygonF([QPointF(x - 6, 6), QPointF(x + 6, 6), QPointF(x + 6, 13), QPointF(x, 20), QPointF(x - 6, 13)]))

    def _regla(self, p, t, W):
        p.setClipRect(0, 0, W, REGLA)
        p.fillRect(0, 0, W, REGLA, QColor(t["pan"]))
        p.setClipRect(IZQ, 0, W, REGLA)
        ps = next((x for x in PASOS if x * self.z >= 66), 1200000)
        sub = ps / (3 if str(ps)[0] == "3" else 5)
        n = max(0, int(self.t_en(IZQ) // sub))
        while self.X(n * sub) < W:
            x, gr = self.X(n * sub), n % round(ps / sub) == 0
            p.setPen(QColor(t["dim"] if gr else t["line"]))
            p.drawLine(QPointF(x, 19 if gr else 23), QPointF(x, REGLA))
            if gr:
                p.drawText(QRectF(x - 40, 3, 80, 14), Qt.AlignCenter, fmt(n * sub, ps < 1000))
            n += 1

    def _item(self, p, t, k, o, r):
        sel, W = self.ed.sel == (k, o["id"]), self.viewport().width()
        m = self.ed.e.p["media"].get(o.get("src"), {})
        p.save()
        c = QPainterPath()
        c.addRoundedRect(r, 5, 5)
        p.setClipPath(c, Qt.IntersectClip)
        base = QColor(TINTE["voz" if k == "audio" and o.get("voz") else "clip" if k == "over" else k])
        p.fillRect(r, base)
        x0, x1 = max(IZQ, r.x()), min(W, r.right())
        v = o.get("speed") or 1
        if k in ("clip", "over"):
            im = o.get("kind") == "image"
            tw = max(24, round(r.height() * lim((m.get("w") or 16) / (m.get("h") or 9), .5, 1.9)))
            n = int((x0 - r.x()) // tw)
            while r.x() + n * tw < x1:
                ms = 0 if im else round(lim(o["in"] + (n + .5) * tw / self.z * v, 0, max(0, (m.get("dur") or 1e12) - 200)) / 500) * 500
                pm = self.ed.mini(o["src"], ms, im)
                if pm:
                    p.drawPixmap(QRectF(r.x() + n * tw, r.y(), tw, r.height()), pm, QRectF(pm.rect()))
                n += 1
        if con_src(k) and o.get("kind") != "image" and not o.get("mute"):
            self._onda(p, k, o, r, x0, x1, v)
        if o.get("beats"):
            p.setPen(QColor(255, 210, 122, 190))
            for b in o["beats"]:
                if o["in"] <= b <= o["out"] and x0 <= (x := r.x() + (b - o["in"]) / v * self.z) <= x1:
                    p.drawLine(QPointF(x, r.y()), QPointF(x, r.y() + 7))
        tx = {"clip": lambda: (f"{v:g}× " if v != 1 else "") + ("Mudo · " if o.get("mute") else "") + fmt(dur_c(o)), "over": lambda: o.get("name", "Capa"), "text": lambda: o["text"].replace("\n", " "), "sub": lambda: self.ed.e.texto_sub(o).split("\n")[0], "fx": lambda: dict(FX).get(o["t"], "Efecto"), "audio": lambda: ("Mudo · " if o.get("mute") else "") + o.get("name", "")}[k]()
        fm = p.fontMetrics()
        lx = max(r.x(), IZQ) + 7
        an = min(fm.horizontalAdvance(tx) + 10, r.right() - lx - 2)
        if an > 14:
            ty = r.y() + (4 if r.height() > 30 else r.height() / 2 - 8)
            if k in ("clip", "over"):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 150))
                p.drawRoundedRect(QRectF(lx - 3, ty, an, 16), 4, 4)
            p.setPen(QColor("#fff"))
            p.drawText(QRectF(lx + 2, ty, an - 6, 16), Qt.AlignVCenter, fm.elidedText(tx, Qt.ElideRight, int(an - 4)))
        p.setPen(Qt.NoPen)
        for q in o.get("vk") or []:
            p.setBrush(QColor("#ffd27a"))
            p.drawEllipse(QPointF(r.x() + q["t"] * self.z, r.bottom() - 5 - lim(q["v"], 0, 150) / 150 * (r.height() - 12)), 3.2, 3.2)
        for q in o.get("keys") or []:
            x = r.x() + q["t"] * self.z
            p.setBrush(QColor("#fff"))
            p.setPen(QPen(QColor("#000"), 1))
            p.drawPolygon(QPolygonF([QPointF(x, r.bottom() - 13), QPointF(x + 5, r.bottom() - 8), QPointF(x, r.bottom() - 3), QPointF(x - 5, r.bottom() - 8)]))
        if m.get("falta"):
            p.fillRect(r, QColor(160, 40, 30, 120))
            p.fillRect(r, Qt.BDiagPattern)
        p.restore()
        if sel:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(t["ac"]), 2.4))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 5, 5)
            if r.width() > 26:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(t["ac"]))
                for x in (r.x(), r.right() - 7):
                    p.drawRoundedRect(QRectF(x, r.y(), 7, r.height()), 3, 3)
                    p.fillRect(QRectF(x + 3, r.center().y() - 5, 1.4, 10), QColor(t["on"]))

    def picos(self, src):
        if src not in self.pk:
            r = ruta_pcm(src)[:-3] + "pk"
            if not os.path.exists(r):
                return None
            self.pk.pon(src, np.fromfile(r, np.uint8).astype(np.float32) / 255)
        return self.pk[src]

    def _onda(self, p, k, o, r, x0, x1, v):
        u = self.picos(o["src"])
        if u is None or not len(u) or x1 - x0 < 2:
            return
        h = r.height() * .72 if k == "audio" else 17 if k == "clip" else 13
        if k != "audio":
            p.fillRect(QRectF(x0, r.bottom() - h, x1 - x0, h), QColor(0, 0, 0, 125))
        d = (np.arange(0, x1 - x0, 3) + x0 - r.x()) / self.z
        i = np.clip(((o["in"] + d * v) / 10).astype(int), 0, len(u) - 1)
        y = np.maximum.reduceat(u, i) if len(i) > 1 and i[-1] > i[0] else u[i]
        y = y * min(1.6, (100 if o.get("vol") is None else o["vol"]) / 100)
        L = dur_c(o)
        if o.get("vk"):
            y = y * np.array([vol_en(o, x) / 100 for x in d])
        if o.get("fin"):
            y = y * np.clip(d / o["fin"], 0, 1)
        if o.get("fout"):
            y = y * np.clip((L - d) / o["fout"], 0, 1)
        y = np.clip(np.sqrt(y) * h, 1, h)
        q = QPainterPath()
        for x, b in zip(x0 + np.arange(len(y)) * 3.0, y):
            q.addRect(QRectF(x, r.bottom() - b, 2, b))
        p.fillPath(q, QColor("#ffb3c0" if o.get("voz") and k == "audio" else "#7fe0c4" if k == "audio" else "#cfe0ff"))

    # ------------------------------------------------------------ ratón
    def mousePressEvent(self, e):
        q = e.position()
        ed = self.ed
        if not ed.e:
            return
        ed.pausa()
        if e.button() == Qt.MiddleButton:
            self.arr = dict(pan=q.x(), s=self.horizontalScrollBar().value())
            return
        if q.y() < REGLA:
            self.arr = dict(regla=1)
            return ed.ir(self.t_en(q.x()))
        if q.x() < IZQ:
            f = next((f for f in self.filas if f[2] <= q.y() + self.verticalScrollBar().value() < f[2] + f[3]), None)
            if f and e.button() == Qt.LeftButton:
                ed.apaga(f[4])
            return
        i = self.trans_en(q)
        if i is not None and e.button() == Qt.LeftButton:
            return ed.ve_trans(i)
        h = self.en(q)
        if not h:
            self.arr = dict(regla=1)
            ed.elige(None)
            return ed.ir(self.t_en(q.x()))
        k, o, lado = h
        nuevo = ed.sel != (k, o["id"])
        if nuevo:
            ed.elige((k, o["id"]))
        if e.button() == Qt.RightButton:
            return ed.menu_de(k, o, e.globalPosition().toPoint())
        if e.button() == Qt.LeftButton:
            s = ed.e.inicio(k, o)
            self.arr = dict(k=k, o=o, lado=lado, p=q, sx=self.horizontalScrollBar().value(), orig=cl(o), ini=s, dur=largo(k, o), im=self._imanes(o), r=self.caja(k, o), t=self.t_en(q.x()))

    def _imanes(self, no):
        e, r = self.ed.e, [0, self.ed.t]
        for c, s in zip(e.p["clips"], self.ini):
            if c is not no:
                r += [s, s + dur_c(c)]
        for k in ("over", "text", "fx", "audio"):
            for o in e.lista(k):
                if o is not no:
                    r += [o["start"], o["start"] + largo(k, o)]
                    r += [o["start"] + (b - o["in"]) / (o.get("speed") or 1) for b in o.get("beats") or [] if o["in"] <= b <= o["out"]]
        return r

    def _pega(self, t, l):
        b = min(l, key=lambda x: abs(x - t), default=None) if self.pegar else None
        self.iman = b if b is not None and abs(b - t) < 9 / self.z else None
        return t if self.iman is None else b

    def mouseMoveEvent(self, e):
        q, a = e.position(), self.arr
        if not a:
            h = self.en(q) if self.ed.e else None
            self.viewport().setCursor(Qt.PointingHandCursor if self.ed.e and (q.x() < IZQ or self.trans_en(q) is not None) else Qt.SizeHorCursor if h and h[2] else Qt.ArrowCursor)
            return
        if "pan" in a:
            return self.horizontalScrollBar().setValue(int(a["s"] + a["pan"] - q.x()))
        if "regla" in a:
            self.ed.ir(self.t_en(q.x()), True)
        else:
            if "on" not in a:
                if (q - a["p"]).manhattanLength() < 5:
                    return
                a["on"] = "rec" if a["lado"] else "mov"
            a["q"] = q
            self._arrastra()
        fuera = q.x() < IZQ + 24 or q.x() > self.viewport().width() - 24
        self._q = q
        self.auto.start() if fuera and not self.auto.isActive() else None if fuera else self.auto.stop()

    def _auto(self):
        q, h = self._q, self.horizontalScrollBar()
        if not self.arr:
            return self.auto.stop()
        h.setValue(h.value() + (-9 if q.x() < IZQ + 30 else 9))
        self.ed.ir(self.t_en(q.x()), True) if "regla" in self.arr else self._arrastra()

    def _arrastra(self):
        a, ed = self.arr, self.ed
        k, o, e = a["k"], a["o"], ed.e
        d, v = self.t_en(a["q"].x()) - a["t"], o.get("speed") or 1
        m = e.p["media"].get(o.get("src"), {}) if con_src(k) else {}
        im = o.get("kind") == "image"
        mx = 6e5 * v if im or not m.get("dur") else m["dur"]
        if a["on"] == "rec":
            g = a["orig"]
            if a["lado"] == "r":
                L = max(100, self._pega(a["ini"] + a["dur"] + d, a["im"]) - a["ini"])
                if con_src(k):
                    o["out"] = max(o["in"] + 60 * v, min(mx, g["in"] + L * v))
                else:
                    o["end"] = a["ini"] + L
            else:
                s = min(self._pega(a["ini"] + d, a["im"]), a["ini"] + a["dur"] - 100)
                if con_src(k):
                    if im:
                        o["out"] = min(6e5, g["out"] - (s - a["ini"]) * v)
                    else:
                        o["in"] = lim(g["in"] + (s - a["ini"]) * v, 0, g["out"] - 60 * v)
                        s = a["ini"] + (o["in"] - g["in"]) / v
                    if k != "clip":
                        o["start"] = max(0, s)
                else:
                    o["start"] = max(0, s)
            self.ini = e.inicios()
            if k == "clip" and time.time() - a.get("pv", 0) > .07:  # muestra el cuadro de la orilla que se recorta
                a["pv"] = time.time()
                s = e.inicio(k, o)
                ed.manda()
                ed.orden("ve", s + 1 if a["lado"] == "l" else s + largo(k, o) - 40)
            elif k != "clip":
                ed.vivo(False)
        elif k == "clip":
            C, t = e.p["clips"], self.t_en(a["q"].x())
            a["dest"] = next((i for i, c in enumerate(C) if t < self.ini[i] + dur_c(c) / 2), len(C))
            a["r"] = self.caja(k, o).translated(a["q"].x() - a["p"].x() + self.horizontalScrollBar().value() - a["sx"], -8)
        else:
            s = a["ini"] + d
            p1 = self._pega(s, a["im"])
            if self.iman is None:
                s = self._pega(s + a["dur"], a["im"]) - a["dur"]
            else:
                s = p1
            _mueve(k, o, max(0, s))
            al = ALTOS[k] + 5
            n = round((a["q"].y() - a["p"].y()) / al)
            a["car"] = 0 if k == "sub" else max(0, a["orig"].get("lane", 0) + n)
            r = self.caja(k, o)
            a["r"] = r.translated(0, (a["car"] - a["orig"].get("lane", 0)) * al)
            ed.vivo(False)
        self.viewport().update()

    def mouseReleaseEvent(self, ev):
        a, self.arr, self.iman = self.arr, None, None
        self.auto.stop()
        if not a or "on" not in a:
            return self.viewport().update()
        e, k, o = self.ed.e, a["k"], a["o"]
        if a["on"] == "rec" and k == "clip":
            fin = o["in"], o["out"]
            o["in"], o["out"] = a["orig"]["in"], a["orig"]["out"]

            def f():
                o["in"], o["out"] = fin
            e.con_ancla(f)
        elif a["on"] == "mov" and k == "clip":
            C, j = e.p["clips"], a.get("dest")
            i = C.index(o)
            if j is not None and j not in (i, i + 1):
                def f():
                    C.pop(i)
                    C.insert(j - 1 if j > i else j, o)
                    C[-1].pop("tr", None)
                e.con_ancla(f)
        elif a["on"] == "mov" and k != "sub":
            n, s, d = a.get("car", 0), o["start"], largo(k, o)
            choca = any(q is not o and q.get("lane", 0) == n and s < q["start"] + largo(k, q) - 1 and s + d > q["start"] + 1 for q in e.lista(k))
            o["lane"] = e.carril(k, s, d, o) if choca else n
            e.compacta(k)
        self.ed.hecho()
        self.ed.ir(self.ed.t)

    def mouseDoubleClickEvent(self, e):
        h = self.en(e.position()) if self.ed.e else None
        h and self.ed.abre_ajustes()

    def wheelEvent(self, e):
        d, q = e.angleDelta(), e.position()
        h, v = self.horizontalScrollBar(), self.verticalScrollBar()
        if e.modifiers() & Qt.ControlModifier:
            return self.zoom(self.z * 1.0016 ** (d.y() or d.x()), q.x())
        if d.x():
            h.setValue(h.value() - d.x())
        if d.y():
            b = h if e.modifiers() & Qt.ShiftModifier or not v.maximum() else v
            b.setValue(b.value() - d.y())

    def keyPressEvent(self, e):
        e.ignore()

    # ------------------------------------------------------------ soltar archivos
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        self.iman = max(0, self.t_en(e.position().x()))
        self.viewport().update()
        e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.iman = None
        self.viewport().update()

    def dropEvent(self, e):
        self.iman = None
        y = e.position().y() + self.verticalScrollBar().value()
        self.soltaron.emit([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()], max(0, self.t_en(e.position().x())), "clip" if y < REGLA + 72 else "over")
        e.acceptProposedAction()


def mapa(r):
    p = QPixmap(r)
    return None if p.isNull() else p
