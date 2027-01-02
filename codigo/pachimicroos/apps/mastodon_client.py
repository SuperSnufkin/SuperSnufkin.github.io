"""Mastodon: líneas de tiempo, hilos, avisos, mensajes, encuestas, listas, borradores, varias cuentas y columnas."""
import hashlib
import html
import os
import re
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QDateTime, QObject, QPoint, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QCursor, QDesktopServices, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import QApplication, QComboBox, QDateTimeEdit, QDialog, QHBoxLayout, QInputDialog, QLineEdit, QPlainTextEdit, QScrollArea, QSizePolicy, QWidget

from core import bus, notify, theme
from core.masto import Api, Entrada, Fallo, falta, hace, largo, mil, rico, servidor, texto
from core.paths import data_dir, data_file
from core.ui import (Boton, Buscar, Fila, H, Icono, Linea, Pagina, Portada, Seg, V, abrir_archivos, bajar_imagen, bajo, btn, caja, card, confirma, dim, guardar_como, h2, ib, lab, menu, pri, scroll, tarea, titulo, vaciar)

DATOS, VIEJO = data_file("mastodon.json"), data_file("mastodon_credentials.json")
VIS = [("Pública", "navegador", "public"), ("Sin destacar", "luna", "unlisted"), ("Seguidores", "contrasenas", "private"), ("Mencionados", "usuario" if False else "persona", "direct")]
NAV = [("inicio", "Inicio", "home"), ("campana", "Avisos", "avisos"), ("mastodon", "Mensajes", "mensajes"), ("buscar", "Explorar", "explorar"), ("estrella", "Favoritos", "favoritos"), ("pin", "Guardados", "guardados"), ("lista", "Listas", "listas"), ("editor", "Borradores", "borradores"), ("persona", "Mi perfil", "yo")]
RUTAS = {"home": "/api/v1/timelines/home", "local": "/api/v1/timelines/public", "federada": "/api/v1/timelines/public", "favoritos": "/api/v1/favourites", "guardados": "/api/v1/bookmarks", "avisos": "/api/v1/notifications", "mensajes": "/api/v1/conversations", "programadas": "/api/v1/scheduled_statuses"}
TIPOS = {"mention": ("te mencionó", "resp", "ac"), "status": ("publicó", "mastodon", "ac"), "reblog": ("impulsó tu publicación", "rep", "ac"), "follow": ("te empezó a seguir", "persona", "alt"), "follow_request": ("quiere seguirte", "persona", "warm"), "favourite": ("marcó tu publicación", "estrella", "warm"),
         "poll": ("terminó una encuesta", "lista", "alt"), "update": ("editó una publicación", "lapiz", "dim"), "quote": ("te citó", "resp", "ac"), "quoted_update": ("editó algo que citaste", "lapiz", "dim")}


class Curva(QWidget):
    def __init__(self, v):
        super().__init__()
        self.v = v or [0, 0]
        self.setFixedSize(66, 24)

    def paintEvent(self, e):
        p, m = QPainter(self), max(1, *self.v)
        p.setRenderHint(QPainter.Antialiasing)
        c, n = QPainterPath(), max(1, len(self.v) - 1)
        for i, x in enumerate(self.v):
            q = (2 + i * 62 / n, 21 - 18 * x / m)
            c.lineTo(*q) if i else c.moveTo(*q)
        p.setPen(QPen(theme.color("ac"), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(c)


class Opcion(QWidget):
    """Una respuesta de encuesta: barra con su porcentaje o botón para votar."""
    clic = Signal()

    def __init__(self, t, f, mia, abierta):
        super().__init__()
        self.t, self.f, self.mia, self.ab, self.sel = t, f, mia, abierta, False
        self.setFixedHeight(34)
        self.setAccessibleName(t)
        if abierta:
            self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if self.ab:
            self.clic.emit()

    def paintEvent(self, e):
        p, r = QPainter(self), QRectF(self.rect())
        p.setRenderHint(QPainter.Antialiasing)
        c = QPainterPath()
        c.addRoundedRect(r, 6, 6)
        p.fillPath(c, theme.color("up"))
        p.setClipPath(c)
        if self.f:
            q = QPainterPath()
            q.addRoundedRect(QRectF(0, 0, r.width() * self.f, r.height()), 6, 6)
            p.fillPath(q, theme.color("up2"))
        if self.sel:
            p.setPen(QPen(theme.color("ac"), 3))
            p.drawPath(c)
        p.setPen(theme.color("ink"))
        f = p.font()
        f.setBold(self.mia or self.sel)
        p.setFont(f)
        d = "" if self.f is None else f"{self.f * 100:.0f} %"
        w = p.fontMetrics().horizontalAdvance(d) + 24 if d else 12
        p.drawText(r.adjusted(12, 0, -w, 0), Qt.AlignVCenter, p.fontMetrics().elidedText(("✓ " if self.mia else "") + self.t, Qt.ElideRight, int(r.width() - w - 12)))
        p.drawText(r.adjusted(0, 0, -12, 0), Qt.AlignVCenter | Qt.AlignRight, d)


class Visor(QDialog):
    """Foto grande, con su descripción."""

    def __init__(self, w, fotos, i):
        super().__init__(w)
        self.l, self.i, self.pm = fotos, i, None
        self.setWindowTitle("Imagen")
        self.im = lab("")
        self.im.setAlignment(Qt.AlignCenter)
        self.im.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.t, self.n = lab("", "dim", wrap=True), dim("")
        v = len(fotos) > 1
        self.setLayout(V((self.im, 1), H(*([ib("izq", "Anterior", lambda: self.ver(-1)), self.n, ib("der", "Siguiente", lambda: self.ver(1))] if v else []), (self.t, 1), btn("Guardar", "guardar", self.guardar)), g=10, m=(14, 14, 14, 12)))
        g = w.window().size()
        self.resize(int(g.width() * .8), int(g.height() * .86))
        self.ver(0)

    def ver(self, d):
        self.i = (self.i + d) % len(self.l)
        m = self.l[self.i]
        self.n.setText(f"{self.i + 1} de {len(self.l)}")
        self.t.setText(m.get("description") or "Sin descripción")
        self.im.setText("Cargando…")
        bajar_imagen(m["url"] or m["preview_url"], lambda pm, m=m: self._pon(pm) if self.l[self.i] is m else None, self)

    def _pon(self, pm):
        self.pm = pm
        self.resizeEvent(None)

    def resizeEvent(self, e):
        if self.pm:
            self.im.setPixmap(self.pm.scaled(self.im.size().boundedTo(self.pm.size()), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Left, Qt.Key_Right):
            self.ver(1 if e.key() == Qt.Key_Right else -1)
        else:
            super().keyPressEvent(e)

    def guardar(self):
        u = self.l[self.i]["url"]
        r = guardar_como(self, "Guardar imagen", Path.home() / os.path.basename(QUrl(u).path()), "Imagen (*)")
        if r and self.pm:
            self.pm.save(r) or self.pm.save(r + ".png")


class Toot(QWidget):
    def __init__(self, n, s, grande=False, sub=False):
        super().__init__()
        self.n, self.s0, self.g, self.sub, self.ab = n, s, grande, sub, False
        self.pinta()

    def pinta(self):
        n, s0 = self.n, self.s0
        s = self.s = s0.get("reblog") or s0
        a = s["account"]
        if self.layout():
            vaciar(self.cu)
        else:
            self.cu = V(g=6)
            self.setLayout(V(H(V(n.ava(a, 44 if not self.sub else 30), None), (self.cu, 1), g=14), 6, *([] if self.sub else [Linea()]), g=4, m=(4, 8, 4, 2)))
        L = self.cu
        if s is not s0:
            L.addWidget(caja(H(Icono("rep", 13, "dim"), (dim(f"{n.nombre(s0['account'])} lo impulsó", corta=True), 1), g=6)))
        elif s.get("in_reply_to_id") and not self.g and not self.sub:
            L.addWidget(caja(H(Icono("resp", 13, "dim"), dim("En respuesta a otra publicación"), None, g=6)))
        nom = lab(n.nombre(a)[:36], "b")
        t = dim(hace(s["created_at"]) + (" · editado" if s.get("edited_at") else ""))
        t.setToolTip(s["created_at"][:16].replace("T", " ") + " UTC")
        v = next(x for x in VIS if x[2] == s.get("visibility", "public") or x[2] == "direct")
        iv = Icono(v[1], 12, "dim")
        iv.setToolTip(v[0])
        L.addWidget(caja(H(nom, (dim("@" + a["acct"], corta=True), 1), *([iv] if v[2] != "public" else []), t, g=8)))
        filt = next((f["filter"]["title"] for f in s.get("filtered") or [] if f["filter"]["filter_action"] == "warn"), None)
        cw = s.get("spoiler_text") or (f"Filtro: {filt}" if filt else "")
        if cw:
            b = btn("Ocultar" if self.ab else "Ver", "ojo", self._abre)
            L.addWidget(caja(H((lab(cw, "b", wrap=True), 1), b, m=(12, 6, 6, 6)), "up"))
            if not self.ab:
                return self._acciones(L)
        tx = s.get("traducido") or rico(s["content"], theme.current()["ac"], s.get("emojis") or [], n.cara)
        if tx:
            e = lab("", wrap=True, z=2 if self.g else 0)
            e.setTextFormat(Qt.RichText)
            e.setText(tx)
            e.setTextInteractionFlags(Qt.TextBrowserInteraction)
            e.setOpenExternalLinks(False)
            e.linkActivated.connect(lambda u: n.enlace(u, s))
            L.addWidget(e)
            if s.get("traducido"):
                L.addWidget(caja(H(dim("Traducido en tu equipo"), btn("Ver original", None, lambda: (s.pop("traducido"), self.pinta()), "ghost"), None)))
        self._medios(L)
        if s.get("poll"):
            self._encuesta(L, s["poll"])
        c, q = s.get("card"), (s.get("quote") or {}).get("quoted_status")
        if q and not self.sub:
            w = caja(V(Toot(n, q, sub=True), m=(6, 0, 6, 4)), "pan")
            L.addWidget(w)
        elif c and not s.get("media_attachments") and c.get("title") and not self.sub:
            im = Portada(c["url"], lado=78, radio=6) if c.get("image") else None
            if im:
                bajar_imagen(c["image"], lambda pm: im.poner(pm=pm), im, 200)
            f = Fila(*([im] if im else []), (V(lab(c["title"], "b", corta=True), dim((c.get("description") or "")[:120], corta=True), dim(c.get("provider_name") or QUrl(c["url"]).host(), corta=True), g=2), 1), sel=True)
            f.clic.connect(lambda: bus.abrir("navegador", "abrir_url", c["url"]))
            L.addWidget(f)
        self._acciones(L)

    def _abre(self):
        self.ab = not self.ab
        self.pinta()

    def _medios(self, L):
        s, ms = self.s, self.s.get("media_attachments") or []
        if not ms:
            return
        if s.get("sensitive") and not s.get("spoiler_text") and not self.ab:
            L.addWidget(caja(H(Icono("ojo", 16, "dim"), (dim(f"{len(ms)} {'archivo' if len(ms) == 1 else 'archivos'} con contenido delicado"), 1), btn("Ver", None, self._abre), m=(12, 8, 8, 8)), "up"))
            return
        fotos = [m for m in ms if m["type"] in ("image", "unknown")]
        fila = None
        for k, m in enumerate(ms):
            if m["type"] == "audio":
                L.addWidget(btn(m.get("description") or "Escuchar audio", "play", lambda m=m: self.n.medio(m)))
                continue
            r = ((m.get("meta") or {}).get("small") or {}).get("aspect") or 1.5
            p = Portada(m["id"], prop=1 / max(.62, min(2.6, r)) if len(ms) == 1 else .66, radio=10)
            p.setMaximumHeight(430)
            p.setCursor(Qt.PointingHandCursor)
            p.setToolTip(m.get("description") or "Sin descripción")
            p.setAccessibleName(m.get("description") or "Imagen")
            bajar_imagen(m.get("preview_url") or m["url"], lambda pm, p=p: p.poner(pm=pm), p, 900)
            if m in fotos:
                p.clic.connect(lambda *_, m=m: Visor(self, fotos, fotos.index(m)).exec())
            else:
                p.clic.connect(lambda *_, m=m: self.n.medio(m))
                p.setLayout(V(None, H(None, ib("play", "Ver video", lambda m=m: self.n.medio(m), "pri", 46, 20), None), None))
            if len(ms) == 1:
                L.addWidget(p)
            else:
                if fila is None or fila.count() == 2:
                    fila = H(g=6)
                    L.addLayout(fila)
                fila.addWidget(p, 1)

    def _encuesta(self, L, p):
        ab = not p.get("expired") and not p.get("voted") and self.s["account"]["id"] != self.n.yo["id"]
        tot, ws = p.get("voters_count") or p["votes_count"] or 0, []

        def marca(k):
            for i, w in enumerate(ws):
                w.sel = (not w.sel if i == k else w.sel) if p["multiple"] else i == k
                w.update()
            b.setEnabled(any(w.sel for w in ws))

        def votar():
            b.setEnabled(False)
            self.n.pide(lambda a: a.post(f"/api/v1/polls/{p['id']}/votes", choices=[i for i, w in enumerate(ws) if w.sel]), lambda r: (self.s.update(poll=r), self.pinta()))
        for i, o in enumerate(p["options"]):
            w = Opcion(o["title"], None if ab or o.get("votes_count") is None else o["votes_count"] / max(1, tot), i in (p.get("own_votes") or []), ab)
            w.clic.connect(lambda i=i: marca(i))
            ws.append(w)
            L.addWidget(w)
        b = pri("Votar", "ok", votar)
        b.setEnabled(False)
        L.addWidget(caja(H(dim(f"{mil(tot)} {'persona' if tot == 1 else 'personas'} · {'cerrada' if p.get('expired') else falta(p['expires_at']) if p.get('expires_at') else 'sin límite'}" + (" · puedes elegir varias" if ab and p["multiple"] else "")), None, *([b] if ab else []))))

    def _acciones(self, L):
        s, n = self.s, self.n

        def b(ic, t, tip, f, on=False, c="ac"):
            x = btn(mil(t) if t else "", ic, f, "ghost", tip)
            x._col = c if on else "dim"
            x._pintar_icono()
            x.setStyleSheet("QPushButton { padding: 3px 6px; min-height: 22px; }")
            if not t:
                x.setFixedWidth(34)
            return x
        m = b("puntos", 0, "Más", lambda: bajo(m, self._menu()))
        L.addWidget(caja(H(b("resp", s.get("replies_count"), "Responder", lambda: n.responder(s)), b("rep", s.get("reblogs_count"), "Impulsar", lambda: self._da("reblog", "reblogged", "reblogs_count"), s.get("reblogged")), b("estrella", s.get("favourites_count"), "Favorito", lambda: self._da("favourite", "favourited", "favourites_count"), s.get("favourited"), "warm"),
                           b("pin", 0, "Guardar", lambda: self._da("bookmark", "bookmarked"), s.get("bookmarked")), b("traductor", 0, "Traducir en tu equipo", self.traducir, bool(s.get("traducido"))), m, None, g=3)))

    def _da(self, que, campo, cuenta=None):
        s = self.s
        on = not s.get(campo)
        s[campo] = on
        if cuenta:
            s[cuenta] = max(0, s[cuenta] + (1 if on else -1))
        self.pinta()

        def mal(e):
            s[campo] = not on
            self.pinta()
            self.n.decir(str(e))
        self.n.pide(lambda a: a.post(f"/api/v1/statuses/{s['id']}/{'' if on else 'un'}{que}"), None, mal)

    def traducir(self):
        from core import traduce
        s = self.s
        if s.get("traducido"):
            s.pop("traducido")
            return self.pinta()
        t = texto(s["content"])

        def ok(r):
            s["traducido"] = html.escape(r).replace("\n", "<br>")
            self.pinta()
        self.n.decir("Traduciendo…")
        tarea(lambda: traduce.traducir(t, s.get("language") or None), lambda r: (ok(r), self.n.decir("Traducido sin salir de tu equipo")), lambda e: self.n.decir(str(e)), self)

    def _menu(self):
        s, n = self.s, self.n
        u, mio = s.get("url") or s["uri"], s["account"]["id"] == n.yo["id"]
        o = [("Abrir hilo", "mastodon", lambda: n.ir("hilo", s["id"])), ("Copiar enlace", "enlace", lambda: (QApplication.clipboard().setText(u), n.decir("Enlace copiado"))), ("Copiar texto", "copiar", lambda: QApplication.clipboard().setText(texto(s["content"]))), ("Abrir en el navegador", "navegador", lambda: bus.abrir("navegador", "abrir_url", u)), ("Enviar al editor", "editor", lambda: bus.abrir("editor", "abrir_texto", f"> {texto(s['content'])}\n\n{u}\n")), ("Impulsar con comentario", "reenviar", lambda: n.citar(s)), None]
        if mio:
            o += [("Editar", "lapiz", lambda: n.editar(s)), ("Quitar de mi perfil" if s.get("pinned") else "Fijar en mi perfil", "pin", lambda: n.pide(lambda a: a.post(f"/api/v1/statuses/{s['id']}/{'un' if s.get('pinned') else ''}pin"), lambda r: (s.update(pinned=not s.get("pinned")), n.decir("Hecho")))), ("Borrar y volver a redactar", "deshacer", lambda: self._borra(True)), ("Borrar", "basura", lambda: self._borra(False))]
        else:
            a = s["account"]
            o += [(f"Silenciar a @{a['acct']}", "vol", lambda: n.sobre(a, "mute")), (f"Bloquear a @{a['acct']}", "x", lambda: n.sobre(a, "block")), ("Silenciar la conversación", "campana", lambda: n.pide(lambda p: p.post(f"/api/v1/statuses/{s['id']}/mute"), lambda r: n.decir("Ya no recibirás avisos de este hilo"))), ("Reportar…", "acerca", lambda: n.reportar(s))]
        return menu(self, *o)

    def _borra(self, re_):
        if re_ or confirma(self, "Borrar publicación", "Se borra de tu servidor y de los demás. No se puede deshacer.", "Borrar"):
            s = self.s
            self.n.pide(lambda a: a("DELETE", f"/api/v1/statuses/{s['id']}"), lambda r: (self.hide(), self.n.decir("Publicación borrada"), self.n.redactar(r.get("text") or texto(s["content"]), s.get("spoiler_text", ""), s["visibility"]) if re_ else None))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and not self.g:
            self.n.ir("hilo", self.s["id"])

    def contextMenuEvent(self, e):
        self._menu().exec(e.globalPos())


class Lugar(QWidget):
    """Una lista que se llena sola: línea de tiempo, avisos, hilo, perfil… Sirve suelta o como columna."""

    def __init__(self, n, que="", *arg):
        super().__init__()
        self.n, self.que, self.arg, self.sig, self.ocupa, self.vistos, self.nuevos, self.turno = n, "", (), None, False, set(), [], 0
        self.cab, self.lis = V(g=8), V(g=0)
        self.b_n = pri("", "arriba", self._mete)
        self.b_n.hide()
        self.pie = dim("")
        self.pie.setAlignment(Qt.AlignCenter)
        self.sc = scroll(V(self.cab, self.b_n, self.lis, self.pie, None, g=6, m=(0, 0, 8, 20)))
        self.sc.verticalScrollBar().valueChanged.connect(self._baja)
        self.setLayout(V((self.sc, 1)))
        if que:
            self.ir(que, *arg)

    def ir(self, que, *arg):
        self.que, self.arg, self.sig, self.ocupa, self.vistos, self.nuevos = que, arg, None, False, set(), []
        self.turno += 1
        vaciar(self.cab)
        vaciar(self.lis)
        self.b_n.hide()
        self.sc.verticalScrollBar().setValue(0)
        f = getattr(self, "_" + que, None)
        f(*arg) if f else self.mas()

    def ruta(self):
        q, a = self.que, self.arg
        p = {"limit": 20}
        if q == "local":
            p["local"] = "true"
        if q in RUTAS:
            return RUTAS[q], p
        if q == "tema":
            return f"/api/v1/timelines/tag/{a[0]}", p
        if q == "lista":
            return f"/api/v1/timelines/list/{a[0]}", p
        if q == "gente":
            return a[0], {"limit": 40}
        if q == "perfil":
            return f"/api/v1/accounts/{a[0]}/statuses", {**p, **self.filtro}
        return None, p

    def _baja(self, v):
        b = self.sc.verticalScrollBar()
        if v > b.maximum() - 900 and self.sig:
            self.mas()

    def mas(self):
        r, p = self.ruta()
        if self.ocupa or not r:
            return
        self.ocupa, t, s = True, self.turno, self.sig
        self.pie.setText("Cargando…")

        def ok(x):
            if t != self.turno:
                return
            self.ocupa = False
            l, self.sig = x
            self.pone(l)
            self.pie.setText("" if self.sig else "Nada más por aquí" if self.lis.count() else VACIO.get(self.que, "Aquí no hay nada todavía"))
            if self.que == "avisos" and l and not s:
                self.n.leidos(l[0]["id"])
            QTimer.singleShot(200, lambda: self._baja(self.sc.verticalScrollBar().value()) if self.sc.verticalScrollBar().maximum() < 50 else None)

        def mal(e):
            if t == self.turno:
                self.ocupa = False
                self.pie.setText(str(e))
        self.n.pide(lambda a: a.pagina(r, s, **p), ok, mal)

    def hace_w(self, x):
        q, n = self.que, self.n
        if q == "avisos":
            return self._aviso(x)
        if q == "gente":
            return n.persona(x)
        if q == "mensajes":
            s = x.get("last_status")
            if not s:
                return None
            f = Fila(n.ava(x["accounts"][0] if x["accounts"] else n.yo, 44), (V(lab(", ".join(n.nombre(a) for a in x["accounts"]) or "Tú", "b" if not x["unread"] else "warm", corta=True), dim(texto(s["content"]).replace("\n", " ")[:160], corta=True), g=2), 1), dim(hace(s["created_at"])), sel=True, linea=True)
            f.clic.connect(lambda: (n.pide(lambda a: a.post(f"/api/v1/conversations/{x['id']}/read"), lambda r: n.cuenta()) if x["unread"] else None, n.ir("hilo", s["id"])))
            return f
        if q == "programadas":
            p = x["params"]
            return Fila((V(lab(p.get("text") or "(solo archivos)", wrap=True), dim("Sale el " + x["scheduled_at"][:16].replace("T", " a las ") + " UTC"), g=2), 1), ib("basura", "Cancelar", lambda: n.pide(lambda a: a("DELETE", f"/api/v1/scheduled_statuses/{x['id']}"), lambda r: self.ir("programadas"))), linea=True)
        if any(f["filter"]["filter_action"] == "hide" for f in x.get("filtered") or []):
            return None
        return Toot(n, x)

    def pone(self, l, arriba=False):
        k = 0
        for x in l:
            i = x.get("id")
            if i in self.vistos:
                continue
            self.vistos.add(i)
            w = self.hace_w(x)
            if w:
                if arriba:
                    self.lis.insertWidget(k, w)
                    k += 1
                else:
                    self.lis.addWidget(w)
        while arriba and self.lis.count() > 220:
            w = self.lis.takeAt(self.lis.count() - 1).widget()
            w.hide()
            w.deleteLater()

    def _aviso(self, x):
        n, a = self.n, x.get("account")
        t, ic, c = TIPOS.get(x["type"], (x["type"].replace("_", " "), "acerca", "dim"))
        if not a:
            return None
        s = x.get("status")
        if x["type"] in ("mention", "status", "quote") and s:
            return Toot(n, s)
        b = []
        if x["type"] == "follow_request":
            def da(q, f):
                n.pide(lambda p: p.post(f"/api/v1/follow_requests/{a['id']}/{q}"), lambda r: (f.hide(), n.decir("Listo")))
            b = [btn("Aceptar", "ok", lambda: da("authorize", f)), btn("Rechazar", "x", lambda: da("reject", f))]
        f = Fila(Icono(ic, 17, c), n.ava(a, 36), (V(H(lab(n.nombre(a)[:36], "b"), (dim(t, corta=True), 1), g=6), *([dim(texto(s["content"]).replace("\n", " ")[:200], corta=True)] if s else []), g=2), 1), *b, dim(hace(x["created_at"])), sel=True, linea=True)
        f.clic.connect(lambda: n.ir("hilo", s["id"]) if s else n.ir("perfil", a["id"], a["acct"]))
        return f

    # ---- novedades sin mover lo que lees
    def revisa(self):
        if self.que not in ("home", "local", "federada", "lista", "tema", "avisos") or self.ocupa or not self.vistos or not self.isVisible():
            return
        r, p = self.ruta()
        t = self.turno
        p = {**p, "since_id": max(self.vistos, key=lambda i: (len(i), i))}

        def ok(x):
            if t != self.turno:
                return
            l = [y for y in x[0] if y["id"] not in self.vistos and y["id"] not in [z["id"] for z in self.nuevos]]
            self.nuevos = l + self.nuevos
            if self.nuevos:
                if self.sc.verticalScrollBar().value() < 20:
                    return self._mete()
                k = len(self.nuevos)
                self.b_n.setText(f"{k} {'nueva' if k == 1 else 'nuevas'}")
                self.b_n.show()
        self.n.pide(lambda a: a.pagina(r, None, **p), ok, lambda e: None)

    def _mete(self):
        l, self.nuevos = self.nuevos, []
        self.b_n.hide()
        self.pone(l, True)
        self.sc.verticalScrollBar().setValue(0)

    # ---- lugares con cabecera propia
    def _hilo(self, i):
        self.pie.setText("Cargando…")
        t = self.turno

        def ok(r):
            if t != self.turno:
                return
            s, c = r
            self.pie.setText("")
            self.s = s
            for x in c["ancestors"]:
                self.lis.addWidget(Toot(self.n, x))
            p = Toot(self.n, s, True)
            w = caja(V(p, m=(8, 2, 8, 2)), "pan")
            self.lis.addWidget(w)
            nivel = {s["id"]: 0}
            for x in c["descendants"]:
                k = nivel[x["id"]] = min(4, nivel.get(x.get("in_reply_to_id"), 0) + 1)
                q = Toot(self.n, x)
                q.layout().setContentsMargins(4 + 22 * (k - 1), 8, 4, 2)
                self.lis.addWidget(q)
            if c["ancestors"]:
                QTimer.singleShot(150, lambda: self.sc.ensureWidgetVisible(w, 0, 10) if t == self.turno else None)
        self.n.pide(lambda a: (a.get(f"/api/v1/statuses/{i}"), a.get(f"/api/v1/statuses/{i}/context")), ok, lambda e: self.pie.setText(str(e)))

    def _perfil(self, i, acct=""):
        self.filtro = {"exclude_replies": "true"}
        t, n = self.turno, self.n

        def ok(r):
            if t != self.turno:
                return
            a, rel = r
            rel = rel[0] if rel else {}
            yo = a["id"] == n.yo["id"]
            cab = Portada(a["id"], prop=.28, radio=12)
            cab.setMaximumHeight(190)
            if a.get("header_static") and "missing" not in a["header_static"]:
                bajar_imagen(a["header_static"], lambda pm: cab.poner(pm=pm), cab, 1000)
            nota = lab("", wrap=True)
            nota.setTextFormat(Qt.RichText)
            nota.setText(rico(a["note"], theme.current()["ac"], a.get("emojis") or [], n.cara))
            nota.linkActivated.connect(lambda u: n.enlace(u))
            self.rel = rel
            if yo:
                bs = [btn("Editar perfil", "lapiz", n.editar_perfil)]
            else:
                def segui():
                    s = self.rel.get("following") or self.rel.get("requested")
                    n.pide(lambda p: p.post(f"/api/v1/accounts/{i}/{'unfollow' if s else 'follow'}"), lambda x: (setattr(self, "rel", x), pon()))

                def pon():
                    s = self.rel
                    b.setText("Siguiendo" if s.get("following") else "Solicitado" if s.get("requested") else "Seguir de vuelta" if s.get("followed_by") else "Seguir")
                    b.tono("sec" if s.get("following") or s.get("requested") else "pri")
                b = pri("Seguir", "persona", segui)
                pon()
                m = ib("puntos", "Más", lambda: bajo(m, menu(self, ("Mencionar", "resp", lambda: n.redactar(f"@{a['acct']} ")), ("Mensaje directo", "mastodon", lambda: n.redactar(f"@{a['acct']} ", vis="direct")), ("Añadir a una lista", "lista", lambda: n.a_lista(a)), ("Avisarme cuando publique", "campana", lambda: n.pide(lambda p: p.post(f"/api/v1/accounts/{i}/follow", notify=not self.rel.get("notifying")), lambda x: (setattr(self, "rel", x), n.decir("Listo"))), bool(self.rel.get("notifying"))), ("Abrir en el navegador", "navegador", lambda: bus.abrir("navegador", "abrir_url", a["url"])), None,
                                                                     ("Dejar de silenciar" if self.rel.get("muting") else "Silenciar", "vol", lambda: n.sobre(a, "unmute" if self.rel.get("muting") else "mute")), ("Desbloquear" if self.rel.get("blocking") else "Bloquear", "x", lambda: n.sobre(a, "unblock" if self.rel.get("blocking") else "block")))))
                bs = [b, m]
            campos = []
            for f in a.get("fields") or []:
                v = lab("", wrap=True)
                v.setTextFormat(Qt.RichText)
                v.setText(("✓ " if f.get("verified_at") else "") + rico(f["value"], theme.current()["ac"]))
                v.linkActivated.connect(lambda u: n.enlace(u))
                campos.append(H(dim(texto(f["name"])[:30]), (v, 1), g=10))
            g = lambda tx, r: btn(tx, None, lambda: n.ir("gente", f"/api/v1/accounts/{i}/{r}"), "ghost")
            sg = Seg(["Publicaciones", "Con respuestas", "Multimedia"], lambda k: self._filtra([{"exclude_replies": "true"}, {}, {"only_media": "true"}][k]))
            self.cab.addWidget(caja(V(cab, H(n.ava(a, 64), (V(lab(n.nombre(a), "b", z=4, corta=True), dim(f"@{a['acct']}" + (" · te sigue" if rel.get("followed_by") else "") + (" · cuenta automática" if a.get("bot") else ""), corta=True), g=1), 1), *bs, g=12), nota, *campos,
                                            H(dim(f"{mil(a['statuses_count'])} publicaciones"), g(f"{mil(a['following_count'])} siguiendo", "following"), g(f"{mil(a['followers_count'])} seguidores", "followers"), None), H(sg, None), g=10)))
            self.mas()
        self.n.pide(lambda p: (p.get(f"/api/v1/accounts/{i}"), p.get("/api/v1/accounts/relationships", **{"id[]": i})), ok, lambda e: self.pie.setText(str(e)))

    def _filtra(self, f):
        self.filtro, self.sig, self.ocupa, self.vistos = f, None, False, set()
        self.turno += 1
        vaciar(self.lis)
        self.mas()

    def _tema(self, t):
        def pon(s):
            vaciar(self.cab)
            self.cab.addWidget(caja(H((lab("#" + t, "b", z=5), 1), (btn if s else pri)("Siguiendo" if s else "Seguir etiqueta", "ok" if s else "mas", lambda: self.n.pide(lambda a: a.post(f"/api/v1/tags/{t}/{'unfollow' if s else 'follow'}"), lambda r: (pon(not s), self.n.etiquetas()))))))
        self.n.pide(lambda a: a.get(f"/api/v1/tags/{t}"), lambda r: pon(r.get("following")), lambda e: pon(False))
        self.mas()

    def _explorar(self, k=0):
        sg = Seg(["Publicaciones", "Etiquetas", "Noticias", "Gente"], lambda i: self.ir("explorar", i), k)
        self.cab.addLayout(H(sg, None))
        t, n = self.turno, self.n
        self.pie.setText("Cargando…")

        def ok(l):
            if t != self.turno:
                return
            self.pie.setText("" if l else "Tu servidor no comparte tendencias")
            for x in l:
                if k == 0:
                    self.lis.addWidget(Toot(n, x))
                elif k == 1:
                    self.lis.addWidget(n.etiqueta(x, True))
                elif k == 2:
                    im = Portada(x["url"], lado=64, radio=6)
                    if x.get("image"):
                        bajar_imagen(x["image"], lambda pm, im=im: im.poner(pm=pm), im, 200)
                    f = Fila(im, (V(lab(x["title"], "b", wrap=True), dim(x.get("provider_name") or "", corta=True), g=2), 1), sel=True, linea=True)
                    f.clic.connect(lambda u=x["url"]: bus.abrir("navegador", "abrir_url", u))
                    self.lis.addWidget(f)
                else:
                    self.lis.addWidget(n.persona(x.get("account") or x))
        n.pide(lambda a: a.get(["/api/v1/trends/statuses", "/api/v1/trends/tags", "/api/v1/trends/links", "/api/v2/suggestions"][k], limit=30), ok, lambda e: self.pie.setText(str(e)))

    def _buscar(self, q):
        self.pie.setText("Buscando…")
        t, n = self.turno, self.n

        def ok(r):
            if t != self.turno:
                return
            self.pie.setText("" if any(r.values()) else f"Nada con «{q}»")
            if len(r["statuses"]) == 1 and q.startswith("http"):
                return n.ir("hilo", r["statuses"][0]["id"])
            for h, l, f in (("Personas", r["accounts"], n.persona), ("Etiquetas", r["hashtags"], lambda x: n.etiqueta(x, True)), ("Publicaciones", r["statuses"], lambda x: Toot(n, x))):
                if l:
                    self.lis.addWidget(h2(h))
                    for x in l:
                        self.lis.addWidget(f(x))
        n.pide(lambda a: a.get("/api/v2/search", q=q, resolve="true", limit=12), ok, lambda e: self.pie.setText(str(e)))

    def _listas(self):
        n = self.n

        def nueva():
            t, ok = QInputDialog.getText(self, "Lista nueva", "Nombre:")
            if ok and t.strip():
                n.pide(lambda a: a.post("/api/v1/lists", title=t.strip()), lambda r: self.ir("listas"))

        def borra(x):
            if confirma(self, "Borrar lista", f"Se borra «{x['title']}». Sigues siguiendo a su gente.", "Borrar"):
                n.pide(lambda a: a("DELETE", f"/api/v1/lists/{x['id']}"), lambda r: self.ir("listas"))

        def ok(l):
            n.listas = l
            for x in l:
                f = Fila(Icono("lista", 17), (lab(x["title"], "b", corta=True), 1), ib("persona", "Quién está", lambda x=x: n.ir("gente", f"/api/v1/lists/{x['id']}/accounts")), ib("basura", "Borrar", lambda x=x: borra(x)), sel=True, linea=True)
                f.clic.connect(lambda x=x: n.ir("lista", x["id"], x["title"]))
                self.lis.addWidget(f)
            self.pie.setText("" if l else "Las listas separan tu inicio por temas. Añade gente desde su perfil.")
        self.cab.addLayout(H(h2("Tus listas"), None, btn("Lista nueva", "mas", nueva)))
        n.pide(lambda a: a.get("/api/v1/lists"), ok, lambda e: self.pie.setText(str(e)))

    def _borradores(self):
        n = self.n
        self.cab.addLayout(H(h2("Borradores"), None, btn("Ver programadas", "calendario", lambda: n.ir("programadas"))))
        for b in n.d["borr"]:
            f = Fila((V(lab(b["t"][:300] or "(vacío)", wrap=True), dim(time.strftime("%d/%m/%Y %H:%M", time.localtime(b["f"]))), g=2), 1), ib("basura", "Borrar", lambda b=b: (n.d["borr"].remove(b), n.guarda(), n.cuenta(), self.ir("borradores"))), sel=True, linea=True)
            f.clic.connect(lambda b=b: (n.d["borr"].remove(b), n.guarda(), n.cuenta(), n.redactar(b["t"], b.get("cw", ""), b.get("v"), b.get("r"))))
            self.lis.addWidget(f)
        self.pie.setText("" if n.d["borr"] else "Lo que dejes a medias al redactar lo puedes guardar aquí.")


VACIO = {"home": "Tu inicio está vacío. Busca personas o etiquetas y síguelas.", "avisos": "Sin avisos", "mensajes": "Sin mensajes directos", "guardados": "Lo que guardes con el alfiler aparece aquí", "favoritos": "Lo que marques con la estrella aparece aquí", "programadas": "Nada programado"}


class Texto(QPlainTextEdit):
    """Campo para redactar: crece con el texto, acepta imágenes pegadas y completa @personas y #etiquetas."""
    archivos = Signal(list)
    enviar = Signal()

    def __init__(self, n):
        super().__init__()
        self.n, self.pop = n, None
        self.setProperty("plano", True)
        self.setStyleSheet("QPlainTextEdit { background: transparent; border: 0; padding: 2px; }")
        self.setPlaceholderText("¿Qué está pasando?")
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.document().contentsChanged.connect(self._alto)
        self.t = QTimer(self, singleShot=True, interval=280)
        self.t.timeout.connect(self._completa)
        self.textChanged.connect(self.t.start)
        self._alto()

    def _alto(self):
        h = self.fontMetrics().lineSpacing()
        self.setFixedHeight(max(h * 2 + 14, min(h * 12, int(self.document().size().height() * h) + 14)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._alto()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and e.modifiers() & Qt.ControlModifier:
            return self.enviar.emit()
        super().keyPressEvent(e)

    def insertFromMimeData(self, m):
        f = [u.toLocalFile() for u in m.urls() if u.isLocalFile()]
        if f:
            return self.archivos.emit(f)
        if m.hasImage():
            r = os.path.join(tempfile.mkdtemp(prefix="pachi-"), "pegada.png")
            m.imageData().save(r)
            return self.archivos.emit([r])
        super().insertFromMimeData(m)

    def _completa(self):
        c = self.textCursor()
        m = re.search(r"(?:^|\s)([@#])([\w@.-]{2,})$", c.block().text()[:c.positionInBlock()])
        if not m or not self.hasFocus() or not self.n.api:
            return
        q = m[2]

        def ok(r):
            l = [("@" + a["acct"], self.n.nombre(a)) for a in r["accounts"]] if m[1] == "@" else [("#" + h["name"], "") for h in r["hashtags"]]
            if not l or not self.hasFocus() or not self.textCursor().block().text()[:self.textCursor().positionInBlock()].endswith(m[1] + q):
                return

            def pon(t):
                k = self.textCursor()
                k.movePosition(k.MoveOperation.Left, k.MoveMode.KeepAnchor, len(q) + 1)
                k.insertText(t + " ")
            x = menu(self, *[(f"{t}   {n[:28]}", None, lambda t=t: pon(t)) for t, n in l[:6]])
            x.setFocusPolicy(Qt.NoFocus)
            x.popup(self.mapToGlobal(self.cursorRect().bottomLeft() + QPoint(0, 4)))
        self.n.pide(lambda a: a.get("/api/v2/search", q=q, type="accounts" if m[1] == "@" else "hashtags", limit=6), ok, lambda e: None)


class Redactor(QWidget):
    def __init__(self, n):
        super().__init__()
        self.n, self.arch, self.resp, self.ed, self.cuando, self.rec = n, [], None, None, None, None
        self.av = Portada("yo", lado=44, radio=8)
        self.t = Texto(n)
        self.t.textChanged.connect(self._n)
        self.t.archivos.connect(self.adjunta)
        self.t.enviar.connect(self.publicar)
        self.a_q = lab("", "dim", corta=True)
        self.w_r = caja(H(Icono("resp", 14, "dim"), (self.a_q, 1), ib("x", "Cancelar", self.limpia, d=26), g=6))
        self.cw = QLineEdit()
        self.cw.setPlaceholderText("Aviso de contenido: se ve esto antes que el texto")
        self.cw.textChanged.connect(self._n)
        self.l_a, self.l_e = V(g=5), V(g=5)
        self.w_e = caja(self.l_e)
        self.ops = []
        self.dur = QComboBox()
        for t, s in (("5 minutos", 300), ("1 hora", 3600), ("1 día", 86400), ("3 días", 259200), ("7 días", 604800)):
            self.dur.addItem(t, s)
        self.dur.setCurrentIndex(2)
        self.multi = btn("Varias respuestas", "ok", None, check=True)
        self.b_i, self.b_e = ib("darkroom", "Imagen, video o audio (también puedes pegar)", self.elegir), ib("lista", "Encuesta", self._encuesta, check=True)
        self.b_c = ib("ojo", "Aviso de contenido", self._cw, check=True)
        self.b_m = ib("grabadora", "Grabar voz", self._graba)
        self.vis = QComboBox()
        for t, i, v in VIS:
            self.vis.addItem(t, v)
        self.vis.setAccessibleName("Quién puede verla")
        self.b_d = ib("guardar", "Guardar borrador", self._borrador)
        self.cta = dim("500")
        self.b_p = btn("Programar", None, self._programa, "ghost")
        self.b_x = pri("Publicar", None, self.publicar, "Ctrl+Enter")
        for w in (self.w_r, self.cw, self.w_e):
            w.hide()
        c = card(H(V(self.av, None), (V(self.w_r, self.cw, self.t, self.w_e, self.l_a), 1), g=14), H(50, self.b_i, self.b_e, self.b_c, self.b_m, self.b_d, self.vis, None, self.cta, self.b_p, self.b_x, g=4), g=8)
        self.setLayout(V(c))
        self._pon_encuesta(["", ""])
        self._n()

    def _pon_encuesta(self, ts):
        vaciar(self.l_e)
        self.ops = []
        for k, t in enumerate(ts):
            e = QLineEdit(t)
            e.setPlaceholderText(f"Respuesta {k + 1}")
            e.setMaxLength(50)
            e.textChanged.connect(self._n)
            self.ops.append(e)
            self.l_e.addWidget(e)
        mx = self.n.conf.get("polls", {}).get("max_options", 4)
        self.dur, v = QComboBox(), self.dur
        for i in range(v.count()):
            self.dur.addItem(v.itemText(i), v.itemData(i))
        self.dur.setCurrentIndex(v.currentIndex())
        m = self.multi.isChecked()
        self.multi = btn("Varias", "ok", None, check=True, tip="Se pueden elegir varias")
        self.multi.setChecked(m)
        self.l_e.addLayout(H(*([btn("Respuesta", "mas", lambda: self._pon_encuesta([o.text() for o in self.ops] + [""]))] if len(ts) < mx else []), self.multi, self.dur, None))

    def _encuesta(self):
        self.w_e.setVisible(self.b_e.isChecked())
        self._n()

    def _cw(self):
        self.cw.setVisible(self.b_c.isChecked())
        self._n()

    def tope(self):
        return self.n.conf.get("statuses", {}).get("max_characters", 500)

    def _n(self):
        if not hasattr(self, "b_x"):
            return
        k = self.tope() - largo(self.t.toPlainText()) - (len(self.cw.text()) if self.b_c.isChecked() else 0)
        self.cta.setText(str(k))
        self.cta.setStyleSheet(f"color: {theme.current()['danger' if k < 0 else 'dim']};")
        en = self.b_e.isChecked()
        self.b_x.setEnabled(k >= 0 and bool(self.t.toPlainText().strip() or self.arch) and (not en or sum(bool(o.text().strip()) for o in self.ops) > 1))
        self.b_i.setEnabled(not en)
        self.b_e.setEnabled(not self.arch)

    def elegir(self):
        self.adjunta(abrir_archivos(self, "Adjuntar", self.n.d.get("dir") or Path.home(), "Multimedia (*.jpg *.jpeg *.png *.gif *.webp *.heic *.avif *.mp4 *.webm *.mov *.mp3 *.ogg *.wav *.flac *.opus *.m4a);;Todo (*)"))

    def adjunta(self, l):
        mx = self.n.conf.get("statuses", {}).get("max_media_attachments", 4)
        for r in l:
            if len(self.arch) >= mx:
                self.n.decir(f"Tu servidor acepta hasta {mx} archivos")
                break
            self.arch.append([r, "", None])
            self.n.d["dir"] = os.path.dirname(r)
        self._archs()

    def _archs(self):
        vaciar(self.l_a)
        for a in self.arch:
            p = Portada(a[0], lado=46, radio=6)
            pm = QPixmap(a[0]) if isinstance(a[0], str) else QPixmap()
            if not pm.isNull():
                p.poner(pm=pm.scaled(120, 120, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
            e = QLineEdit(a[1])
            e.setPlaceholderText("Descríbela para quien no puede verla")
            e.textChanged.connect(lambda t, a=a: a.__setitem__(1, t))
            self.l_a.addLayout(H(p, (V(dim(os.path.basename(a[0]), corta=True), e, g=3), 1), ib("x", "Quitar", lambda a=a: (self.arch.remove(a), self._archs()), d=28)))
        self._n()

    def _graba(self):
        """Nota de voz: clic empieza, clic termina y la adjunta."""
        import numpy as np
        if self.rec:
            s, buf, t, hilo = self.rec
            self.rec = None
            self.t_rec.stop()
            hilo.join(2)
            self.b_m.icono("grabadora", "Grabar voz")
            self.b_m.tono("ghost")
            if buf:
                import soundfile as sf
                r = os.path.join(tempfile.mkdtemp(prefix="pachi-"), "nota-de-voz.ogg")
                x = np.concatenate(buf)
                with sf.SoundFile(r, "w", 48000, 1, format="OGG", subtype="VORBIS") as f:
                    for k in range(0, len(x), 48000):
                        f.write(x[k:k + 48000])
                self.adjunta([r])
            return
        try:
            import threading

            from core.sonido import Hilo
            s, buf = Hilo(48000, 1, graba=True), []
        except Exception:
            return self.n.decir("No encontré un micrófono")

        def lee():
            while self.rec and self.rec[0] is s:
                try:
                    buf.append(np.array(s.lee(4800)).reshape(-1))
                except Exception:
                    break
            s.cierra()
        h = threading.Thread(target=lee, daemon=True)
        self.rec = (s, buf, time.time(), h)
        h.start()
        self.b_m.icono("stop", "Terminar la grabación")
        self.b_m.tono("rec")
        self.t_rec = QTimer(self, interval=500)
        self.t_rec.timeout.connect(lambda: self.n.decir(f"Grabando tu voz · {int(time.time() - self.rec[2])} s"))
        self.t_rec.start()

    def _programa(self):
        d = QDialog(self)
        d.setWindowTitle("Programar")
        e = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
        e.setDisplayFormat("dd/MM/yyyy HH:mm")
        e.setCalendarPopup(True)
        e.setMinimumDateTime(QDateTime.currentDateTime().addSecs(360))
        d.setLayout(V(dim("Tu servidor la publica aunque apagues el equipo. Mínimo, dentro de 5 minutos.", wrap=True), e, H(btn("Publicar ya", None, d.reject), None, pri("Programar", "calendario", d.accept)), g=12, m=(20, 18, 20, 16)))
        self.cuando = e.dateTime().toUTC().toString("yyyy-MM-ddTHH:mm:ss.000Z") if d.exec() else None
        self.b_x.setText("Programar" if self.cuando else "Publicar")
        self.b_p.setText(e.dateTime().toString("dd/MM HH:mm") if self.cuando else "Programar")

    def _borrador(self):
        t = self.t.toPlainText().strip()
        if t:
            self.n.d["borr"].insert(0, dict(t=t, cw=self.cw.text(), v=self.vis.currentData(), r=self.resp, f=time.time()))
            self.n.guarda()
            self.limpia()
            self.n.cuenta()
            self.n.decir("En borradores")

    def limpia(self):
        self.resp = self.ed = self.cuando = None
        self.arch.clear()
        self.t.clear()
        self.cw.clear()
        self.w_r.hide()
        for b in (self.b_c, self.b_e):
            b.setChecked(False)
        self._cw()
        self._encuesta()
        self._pon_encuesta(["", ""])
        self._archs()
        self.b_x.setText("Publicar")
        self.b_p.setText("Programar")
        self.b_p.show()
        self.vis.setCurrentIndex(max(0, self.vis.findData(self.n.d.get("vis", "public"))))

    def publicar(self):
        if not self.b_x.isEnabled():
            return
        t, arch = self.t.toPlainText().strip(), [list(a) for a in self.arch]
        d = dict(status=t, visibility=self.vis.currentData(), language="es")
        from core.voz import idioma
        d["language"] = idioma(t) if len(t) > 30 else "es"
        if self.b_c.isChecked() and self.cw.text().strip():
            d.update(spoiler_text=self.cw.text().strip(), sensitive=True)
        if self.resp:
            d["in_reply_to_id"] = self.resp[0]
        if self.b_e.isChecked():
            d["poll"] = dict(options=[o.text().strip() for o in self.ops if o.text().strip()], expires_in=self.dur.currentData(), multiple=self.multi.isChecked())
        if self.cuando:
            d["scheduled_at"] = self.cuando
        ed, cu = self.ed, self.cuando
        self.b_x.setEnabled(False)
        self.n.decir("Subiendo archivos…" if arch else "Publicando…")

        def envia(a):
            ids = [x[2] or a.subir(x[0], x[1]) for x in arch]
            if ids:
                d["media_ids"] = ids
            if ed:
                d.pop("visibility")
                return a("PUT", f"/api/v1/statuses/{ed}", json=d)
            return a("POST", "/api/v1/statuses", json=d, headers={"Idempotency-Key": hashlib.sha1(repr((t, arch, int(time.time() / 30))).encode()).hexdigest()})

        def ok(r):
            if not self.resp and not ed:
                self.n.d["vis"] = d["visibility"]
            self.limpia()
            self.n.decir("Programada" if cu else "Cambios guardados" if ed else "Publicada")
            if not cu:
                self.n.publicada(r)
        self.n.pide(envia, ok, lambda e: (self._n(), self.n.decir(f"No se publicó: {e}")))


class _Senal(QObject):
    codigo = Signal(object)


class MastodonClient(Pagina):
    def __init__(self):
        super().__init__()
        self.d = {"cuentas": [], "cur": 0, "borr": [], "vis": "public", "cols": ["home", "avisos", "local"], **bus.leer_json(DATOS, {})}
        v = bus.leer_json(VIEJO, {})
        if not self.d["cuentas"] and v.get("instance_url") and v.get("token"):
            self.d["cuentas"] = [dict(url=servidor(v["instance_url"]), token=v["token"])]
        self.api, self.yo, self.conf, self.listas, self.atras, self.ult_av, self.caras, self.entra, self.sin = None, {}, {}, [], [], None, {}, None, {}
        self.raiz = V(g=0)
        self.setLayout(self.raiz)
        self.r = QTimer(self, interval=45000)
        self.r.timeout.connect(self._revisa)
        self.r.start()
        QShortcut(QKeySequence("F5"), self, activated=lambda: self.lugar.ir(self.lugar.que, *self.lugar.arg) if self.api else None, context=Qt.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence("Alt+Left"), self, activated=self.vuelve, context=Qt.WidgetWithChildrenShortcut)
        self.conecta() if self.d["cuentas"] else self.pide_entrada()

    def guarda(self):
        bus.guardar_json(DATOS, self.d)
        os.chmod(DATOS, 0o600)

    def pide(self, f, ok=None, mal=None):
        a = self.api
        if a:
            tarea(lambda: f(a), ok, mal or (lambda e: self.decir(str(e))), self)

    # ------------------------------------------------------------ entrar
    def pide_entrada(self):
        vaciar(self.raiz)
        u = QLineEdit()
        u.setPlaceholderText("mastodon.social o @tu@servidor")
        e, tk = dim("", wrap=True), QLineEdit()
        tk.setPlaceholderText("Token de acceso")
        tk.setEchoMode(QLineEdit.Password)
        w_t = caja(V(dim("Lo creas en tu servidor: Preferencias › Desarrollo › Nueva aplicación, con permisos read, write y follow.", wrap=True), H((tk, 1), btn("Conectar", None, lambda: con_token()))))
        w_t.hide()

        def sv():
            s = servidor(u.text())
            if not s:
                e.setText("Escribe el nombre de tu servidor, por ejemplo mastodon.social")
            return s

        def con_token(s=None, t=None):
            s, t = s or sv(), t or tk.text().strip()
            if s and t:
                e.setText("Conectando…")

                def ok(y):
                    self.d["cuentas"] = [c for c in self.d["cuentas"] if (c["url"], c.get("acct")) != (s, y["acct"])] + [dict(url=s, token=t, acct=y["acct"], id=y["id"], n=self.nombre(y), av=y["avatar_static"])]
                    self.d["cur"] = len(self.d["cuentas"]) - 1
                    self.guarda()
                    self.conecta()
                tarea(lambda: Api(s, t).get("/api/v1/accounts/verify_credentials"), ok, lambda x: e.setText(str(x)), self)

        def abre(fuera):
            s = sv()
            if not s:
                return
            e.setText("Hablando con el servidor…")
            self.sen = _Senal()
            self.sen.codigo.connect(lambda c: tarea(lambda: self.entra.token(c), lambda t: con_token(s, t), lambda x: e.setText(str(x)), self) if c else e.setText("No diste permiso en la página."))

            def ok(x):
                if self.entra:
                    self.entra.cerrar()
                self.entra = x
                e.setText("Da permiso en la página que se abrió. Aquí seguimos en cuanto termines.")
                QDesktopServices.openUrl(QUrl(x.enlace())) if fuera else bus.abrir("navegador", "abrir_url", x.enlace())
            tarea(lambda: Entrada(s, self.sen.codigo.emit), ok, lambda x: e.setText(str(x)), self)
        u.returnPressed.connect(lambda: abre(False))
        c = card(H(Icono("mastodon", 34), (V(lab("Entra a Mastodon", "b", z=7), dim("Una red social libre, sin anuncios, hecha de miles de servidores."), g=2), 1), g=14), 4, lab("Tu servidor", "b"), u, H(pri("Entrar con el Navegador", "navegador", lambda: abre(False)), btn("Con el del sistema", "full", lambda: abre(True)), None), e, H(btn("Tengo un token", "contrasenas", lambda: w_t.setVisible(not w_t.isVisible()), "ghost"), btn("Crear una cuenta", "persona", lambda: bus.abrir("navegador", "abrir_url", "https://joinmastodon.org/es/servers"), "ghost"), None, *([btn("Cancelar", "x", self.conecta, "ghost")] if self.d["cuentas"] else [])), w_t, g=10, m=(26, 24, 26, 22))
        c.setMaximumWidth(560)
        self.raiz.addLayout(V(H(titulo("mastodon"), None), None, H(None, (c, 5), None), None, None, g=0, m=(20, 8, 20, 14)), 1)
        self.decir("PachiMicroOS nunca ve tu contraseña: la escribes en la página de tu servidor", "")

    def conecta(self, *_):
        c = self.d["cuentas"][min(self.d["cur"], len(self.d["cuentas"]) - 1)]
        self.api = Api(c["url"], c["token"])
        self.yo = {"id": c.get("id", ""), "acct": c.get("acct", ""), "display_name": c.get("n", ""), "username": c.get("acct", ""), "avatar_static": c.get("av", "")}
        self.atras, self.ult_av = [], None
        self._arma(c)
        self.decir("Conectando…")

        def ok(r):
            y, i = r
            self.yo = y
            self.conf = i.get("configuration") or {}
            c.update(acct=y["acct"], id=y["id"], n=self.nombre(y), av=y["avatar_static"])
            self.guarda()
            self._pinta_yo(c)
            self.red._n()
            self.decir("Conectado a " + QUrl(c["url"]).host(), f"@{y['acct']}@{QUrl(c['url']).host()}")
            self.ir("home")
            self.etiquetas()
            self._revisa(True)

        def junta():
            a = Api(c["url"], c["token"])
            y = a.get("/api/v1/accounts/verify_credentials")
            try:
                i = a.get("/api/v2/instance")
            except Fallo:
                i = {}
            return y, i
        tarea(junta, ok, lambda e: (self.decir(str(e)), self.lugar.pie.setText(f"{e}. F5 vuelve a intentar."), setattr(self.lugar, "que", "home")), self)

    def _cuentas(self):
        cs = self.d["cuentas"]

        def cambia(i):
            self.d["cur"] = i
            self.guarda()
            self.conecta()

        def sal():
            if confirma(self, "Salir", f"Se quita @{self.yo['acct']} de este equipo. Tu cuenta sigue en el servidor.", "Salir"):
                a, t = self.api, cs[self.d["cur"]]["token"]
                tarea(lambda: a("POST", "/oauth/revoke", data=dict(token=t, client_id="", client_secret="")), None, lambda e: None, self)
                cs.pop(self.d["cur"])
                self.d["cur"] = 0
                if os.path.exists(VIEJO) and not cs:
                    os.remove(VIEJO)
                self.guarda()
                self.conecta() if cs else (setattr(self, "api", None), self.pide_entrada())
        bajo(self.b_cta, menu(self, *[(f"@{c.get('acct', '…')}@{QUrl(c['url']).host()}", "persona", lambda i=i: cambia(i), i == self.d["cur"]) for i, c in enumerate(cs)], None, ("Añadir cuenta", "mas", self.pide_entrada), ("Salir de esta cuenta", "x", sal)))

    # ------------------------------------------------------------ interfaz
    def _arma(self, c):
        vaciar(self.raiz)
        self.av = Portada("yo", lado=52, radio=8)
        self.nom, self.dir = lab("", "b", z=2, corta=True), dim("", wrap=True)
        self.navs, self.gl = {}, {}
        nav = V(g=2)
        for i, t, k in NAV:
            b = Boton(t, i, "lado", lambda k=k: self.ir(*(("perfil", self.yo["id"], self.yo["acct"]) if k == "yo" else (k,))), check=True)
            g = lab("", w=800, z=-2)
            g.setStyleSheet(f"background: {theme.current()['warm']}; color: {theme.current()['onw']}; border-radius: 8px; padding: 0 7px;")
            g.setFixedHeight(18)
            g.hide()
            b.setLayout(H(None, g, m=(0, 0, 10, 0)))
            self.navs[k], self.gl[k] = b, g
            nav.addWidget(b)
        self.b_cta = btn("Cuentas", "persona", self._cuentas, "ghost")
        self.w_izq = caja(V(H(self.av, (V(self.nom, self.dir, g=1), 1), g=12), 6, nav, self.b_cta, None, g=8), ancho=230)
        self.seg = Seg(["Inicio", "Local", "Federada", "Listas"], lambda i: self.ir(("home", "local", "federada", "listas")[i]))
        self.b_v = ib("izq", "Volver (Alt + ←)", self.vuelve)
        self.t_l = lab("", "b", z=2, corta=True)
        self.b_r = ib("recargar", "Actualizar (F5)", lambda: self.lugar.ir(self.lugar.que, *self.lugar.arg))
        self.red = Redactor(self)
        self.lugar = Lugar(self)
        self.b_nav = ib("menu", "Secciones", lambda: bajo(self.b_nav, menu(self, *[(t, i, self.navs[k].click) for i, t, k in NAV], None, ("Cuentas", "persona", self._cuentas))))
        centro = V(H(self.b_nav, self.b_v, self.seg, (self.t_l, 1), self.b_r), self.red, (self.lugar, 1), g=10)
        self.q = Buscar("Personas, #etiquetas…", None, lambda t: t and self.ir("buscar", t))
        self.l_av, self.l_et = V(g=2), V(g=2)
        self.w_et = card(h2("Etiquetas que sigues"), self.l_et)
        self.w_et.hide()
        self.b_col = btn("Ver en columnas", "cuad", self._columnas)
        self.w_der = caja(V(self.q, card(h2("Avisos"), self.l_av), self.w_et, self.b_col, None, g=12), ancho=256)
        self.w_cen = QWidget()
        self.w_cen.setLayout(centro)
        self.cuerpo = H(self.w_izq, (self.w_cen, 1), self.w_der, g=22)
        self.raiz.addLayout(V(H(titulo("mastodon"), None), (self.cuerpo, 1), g=8, m=(20, 8, 20, 10)), 1)
        self.cols = None
        self._pinta_yo(c)
        self._ancho()

    def _pinta_yo(self, c):
        y = self.yo
        self.nom.setText(self.nombre(y) or "…")
        self.dir.setText(f"@{y['acct']}\n@{QUrl(c['url']).host()}")
        for p in (self.av, self.red.av):
            if y.get("avatar_static"):
                bajar_imagen(y["avatar_static"], lambda pm, p=p: p.poner(pm=pm), p, 120)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._ancho()

    def _ancho(self):
        if self.api:
            w = self.width()
            self.w_izq.setVisible(w > 860)
            self.b_nav.setVisible(w <= 860)
            self.w_der.setVisible(w > 1060 and not self.cols)
            self.red.b_p.setVisible(w > 640 and not self.red.ed)

    def ir(self, que, *arg, vuelta=False):
        if self.cols:
            self._columnas()
        l = self.lugar
        if l.que and not vuelta and (l.que, l.arg) != (que, arg):
            self.atras = self.atras[-20:] + [(l.que, *l.arg)]
        for k, b in self.navs.items():
            on = k == que or k == "yo" and que == "perfil" and arg and arg[0] == self.yo["id"]
            b.setChecked(bool(on))
        tl = que in ("home", "local", "federada", "listas")
        self.seg.setVisible(tl)
        if tl:
            self.seg.poner(("home", "local", "federada", "listas").index(que))
        self.b_v.setVisible(bool(self.atras) and not tl)
        self.t_l.setText({"lista": arg[1] if len(arg) > 1 else "", "hilo": "Conversación", "buscar": f"«{arg[0]}»" if arg else "", "gente": "Personas", "programadas": "Programadas", "perfil": "@" + arg[1] if len(arg) > 1 else ""}.get(que, next((t for _, t, k in NAV if k == que), "")) if not tl else "")
        self.red.setVisible(que in ("home", "local", "federada", "hilo", "lista", "tema"))
        l.ir(que, *arg)

    def vuelve(self):
        if self.api and self.atras:
            self.ir(*self.atras.pop(), vuelta=True)

    def _columnas(self):
        if self.cols:
            self.cols.hide()
            self.cols.deleteLater()
            self.cols = None
            self.w_cen.show()
            return self._ancho()
        T = {"home": "Inicio", "avisos": "Avisos", "local": "Local", "federada": "Federada", "guardados": "Guardados", "favoritos": "Favoritos", "mensajes": "Mensajes"}
        fila = QHBoxLayout()
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(14)

        def col(k):
            que, *arg = k.split(":", 2)
            l = Lugar(self, que, *arg)

            def cambia():
                def pon(x):
                    self.d["cols"][self.d["cols"].index(k)] = x
                    self.guarda()
                    self._columnas()
                    self._columnas()
                bajo(b, menu(self, *[(t, None, lambda x=x: pon(x)) for x, t in T.items()], *[(x["title"], "lista", lambda x=x: pon(f"lista:{x['id']}:{x['title']}")) for x in self.listas], None, ("Quitar columna", "x", lambda: (self.d["cols"].remove(k), self._columnas(), self._columnas()) if len(self.d["cols"]) > 1 else None)))
            b = btn(T.get(k) or arg[-1], "abajo", cambia, "ghost")
            w = caja(V(H(b, None, ib("recargar", "Actualizar", lambda: l.ir(l.que, *l.arg), d=28)), (l, 1), g=4, m=(12, 8, 6, 6)), role="card")
            w.setMinimumWidth(390)
            return w
        for k in self.d["cols"]:
            fila.addWidget(col(k), 1)
        w = QWidget()
        w.setLayout(fila)
        s = QScrollArea()
        s.setWidgetResizable(True)
        s.setWidget(w)
        s.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        q = QWidget()
        q.setLayout(V(H(btn("Salir de columnas", "izq", self._columnas), btn("Columna", "mas", lambda: (self.d["cols"].append(next((k for k in T if k not in self.d["cols"]), "home")), self._columnas(), self._columnas()) if len(self.d["cols"]) < 6 else None), None), (s, 1), g=8))
        self.cols = q
        self.w_cen.hide()
        self.cuerpo.insertWidget(2, q, 1)
        self._ancho()

    # ------------------------------------------------------------ piezas
    def nombre(self, a):
        return re.sub(r":\w+:", "", a.get("display_name") or "").strip() or a.get("username", "")

    def cara(self, e):
        """Emoji propio del servidor, guardado en disco. Mientras baja se ve su nombre."""
        u = e.get("static_url") or e.get("url")
        r = os.path.join(str(data_dir()), "web", "emojis", hashlib.sha1(u.encode()).hexdigest()[:20] + ".png")
        if os.path.exists(r):
            return r
        if u not in self.caras:
            self.caras[u] = 1
            os.makedirs(os.path.dirname(r), exist_ok=True)
            bajar_imagen(u, lambda pm: pm.save(r), self, 48)
        return None

    def ava(self, a, z):
        p = Portada(a["id"], lado=z, radio=8)
        p.setCursor(Qt.PointingHandCursor)
        p.setToolTip("@" + a["acct"])
        p.clic.connect(lambda *_: self.ir("perfil", a["id"], a["acct"]))
        if a.get("avatar_static"):
            bajar_imagen(a["avatar_static"], lambda pm: p.poner(pm=pm), p, z * 2)
        return p

    def persona(self, a):
        f = Fila(self.ava(a, 40), (V(lab(self.nombre(a), "b", corta=True), dim(f"@{a['acct']}", corta=True), g=1), 1), dim(f"{mil(a['followers_count'])} seguidores"), sel=True, linea=True)
        f.clic.connect(lambda: self.ir("perfil", a["id"], a["acct"]))
        return f

    def etiqueta(self, x, sub=False):
        h = x.get("history") or []
        k = sum(int(d["accounts"]) for d in h[:2])
        f = Fila((V(lab("#" + x["name"], corta=True), *([dim(f"{k} personas en dos días")] if sub else []), g=0), 1), Curva([int(d["uses"]) for d in h[::-1]]), m=(4, 5, 4, 5))
        f.clic.connect(lambda: self.ir("tema", x["name"]))
        return f

    def etiquetas(self):
        def ok(l):
            vaciar(self.l_et)
            for x in l[:8]:
                self.l_et.addWidget(self.etiqueta(x))
            self.w_et.setVisible(bool(l))
        self.pide(lambda a: a.get("/api/v1/followed_tags", limit=20), ok, lambda e: None)
        self.pide(lambda a: a.get("/api/v1/lists"), lambda l: setattr(self, "listas", l), lambda e: None)

    def enlace(self, u, s=None):
        """Menciones y etiquetas se abren aquí; lo demás en el Navegador."""
        for m in (s or {}).get("mentions") or []:
            if u.rstrip("/") == m["url"].rstrip("/"):
                return self.ir("perfil", m["id"], m["acct"])
        m = re.search(r"/(?:tags?|explore/tags|discover)/([^/?#]+)$", u)
        if m:
            return self.ir("tema", QUrl.fromPercentEncoding(m[1].encode()))
        if re.search(r"^https://[^/]+/(@[\w.@-]+(/\d+)?|users/\w+(/statuses/\d+)?)$", u):
            return self.ir("buscar", u)
        bus.abrir("navegador", "abrir_url", u)

    def medio(self, m):
        """Video y audio se ven en la app Video."""
        u = m["url"] or m.get("remote_url")
        r = os.path.join(tempfile.gettempdir(), "pachi-" + os.path.basename(QUrl(u).path()))
        self.decir("Bajando…")

        def baja():
            import requests
            if not os.path.exists(r):
                with requests.get(u, timeout=60, stream=True) as q, open(r + ".part", "wb") as f:
                    q.raise_for_status()
                    for b in q.iter_content(1 << 16):
                        f.write(b)
                os.replace(r + ".part", r)
        tarea(baja, lambda _: (self.decir(""), bus.abrir("video", "load_file", r)), lambda e: self.decir("No se pudo bajar"), self)

    # ------------------------------------------------------------ redactar
    def redactar(self, t="", cw="", vis=None, resp=None):
        if self.cols:
            self._columnas()
        r = self.red
        if self.lugar.que not in ("home", "local", "federada", "hilo"):
            self.ir("home")
        r.limpia()
        r.t.setPlainText(t)
        r.t.moveCursor(r.t.textCursor().MoveOperation.End)
        if cw:
            r.b_c.setChecked(True)
            r.cw.setText(cw)
            r._cw()
        if vis:
            r.vis.setCurrentIndex(max(0, r.vis.findData(vis)))
        if resp:
            r.resp = resp
            r.a_q.setText(f"Respondes a {resp[1]}")
            r.w_r.show()
        r.t.setFocus()

    def responder(self, s):
        q = dict.fromkeys([s["account"]["acct"], *[m["acct"] for m in s.get("mentions") or []]])
        q.pop(self.yo["acct"], None)
        o = ["public", "unlisted", "private", "direct"]
        v = max(s.get("visibility", "public"), self.d.get("vis", "public"), key=lambda x: o.index(x) if x in o else 0)
        self.redactar("".join(f"@{a} " for a in q), s.get("spoiler_text", ""), v, [s["id"], self.nombre(s["account"])])

    def citar(self, s):
        self.redactar(f"\n\n{s.get('url') or s['uri']}")
        self.red.t.moveCursor(self.red.t.textCursor().MoveOperation.Start)

    def editar(self, s):
        def ok(r):
            self.redactar(r["text"], r.get("spoiler_text", ""), s["visibility"])
            self.red.ed = s["id"]
            self.red.arch = [[m.get("preview_url") or "archivo", m.get("description") or "", m["id"]] for m in s["media_attachments"]]
            self.red._archs()
            self.red.a_q.setText("Editas tu publicación")
            self.red.w_r.show()
            self.red.b_x.setText("Guardar cambios")
            self.red.b_p.hide()
        self.pide(lambda a: a.get(f"/api/v1/statuses/{s['id']}/source"), ok)

    def publicada(self, s):
        if self.lugar.que == "hilo":
            self.lugar.ir("hilo", *self.lugar.arg)
        elif self.lugar.que in ("home", "local", "federada"):
            self.lugar.pone([s], True)

    def sobre(self, a, que):
        t = {"mute": "silenciar", "block": "bloquear", "unmute": "dejar de silenciar", "unblock": "desbloquear"}[que]
        if que.startswith("un") or confirma(self, t.capitalize(), f"¿{t.capitalize()} a @{a['acct']}? Puedes deshacerlo desde su perfil.", t.capitalize()):
            self.pide(lambda p: p.post(f"/api/v1/accounts/{a['id']}/{que}"), lambda r: (self.decir("Hecho"), self.lugar.ir(self.lugar.que, *self.lugar.arg)))

    def reportar(self, s):
        t, ok = QInputDialog.getMultiLineText(self, "Reportar", f"Cuenta a quienes moderan tu servidor qué pasa con @{s['account']['acct']}:")
        if ok:
            self.pide(lambda a: a.post("/api/v1/reports", account_id=s["account"]["id"], status_ids=[s["id"]], comment=t[:1000]), lambda r: self.decir("Reporte enviado a tu servidor"))

    def a_lista(self, a):
        if not self.listas:
            return self.ir("listas")
        menu(self, *[(x["title"], "lista", lambda x=x: self.pide(lambda p: p.post(f"/api/v1/lists/{x['id']}/accounts", account_ids=[a["id"]]), lambda r: self.decir(f"En la lista {x['title']}"))) for x in self.listas]).exec(QCursor.pos())

    def editar_perfil(self):
        y = self.yo
        d = QDialog(self)
        d.setWindowTitle("Editar perfil")
        n, t, f = QLineEdit(y.get("display_name", "")), QPlainTextEdit((y.get("source") or {}).get("note", "")), {}
        t.setFixedHeight(120)

        def foto(k, b):
            r = abrir_archivos(d, "Elegir imagen", Path.home(), "Imágenes (*.jpg *.jpeg *.png *.gif *.webp)", False)
            if r:
                f[k] = r
                b.setText(os.path.basename(r)[:24])
        b1, b2 = btn("Cambiar retrato", "persona", lambda: foto("avatar", b1)), btn("Cambiar portada", "paisaje" if False else "darkroom", lambda: foto("header", b2))
        d.setLayout(V(lab("Nombre", "b"), n, lab("Sobre ti", "b"), t, H(b1, b2, None), H(None, btn("Cancelar", None, d.reject), pri("Guardar", "ok", d.accept)), g=10, m=(20, 18, 20, 16)))
        d.resize(460, 340)
        if d.exec():
            def envia(a):
                ab = {k: open(r, "rb") for k, r in f.items()}
                try:
                    return a("PATCH", "/api/v1/accounts/update_credentials", 90, data=dict(display_name=n.text(), note=t.toPlainText()), files=ab or None)
                finally:
                    for x in ab.values():
                        x.close()
            self.pide(envia, lambda r: (setattr(self, "yo", r), self._pinta_yo(self.d["cuentas"][self.d["cur"]]), self.ir("perfil", r["id"], r["acct"]), self.decir("Perfil actualizado")))

    # ------------------------------------------------------------ novedades
    def leidos(self, i):
        self.d["cuentas"][self.d["cur"]]["leido"] = i
        self.sin["avisos"] = 0
        self.guarda()
        self.cuenta()
        self.pide(lambda a: a.post("/api/v1/markers", notifications=dict(last_read_id=i)), None, lambda e: None)

    def cuenta(self):
        self.sin["borradores"] = len(self.d["borr"])
        for k, g in self.gl.items():
            n = self.sin.get(k, 0)
            g.setText(str(n) if n < 40 else "40+")
            g.setVisible(bool(n))

    def _revisa(self, primera=False):
        if not self.api or not self.yo.get("id"):
            return
        c = self.d["cuentas"][self.d["cur"]]

        def ok(r):
            av, con = r
            vaciar(self.l_av)
            for x in [x for x in av if x.get("account")][:4]:
                t, ic, co = TIPOS.get(x["type"], ("", "acerca", "dim"))
                f = Fila(self.ava(x["account"], 34), (V(lab(self.nombre(x["account"]), "b", corta=True), dim(t, corta=True), g=0), 1), Icono(ic, 15, co), m=(2, 5, 2, 5))
                f.clic.connect(lambda x=x: self.ir("hilo", x["status"]["id"]) if x.get("status") else self.ir("perfil", x["account"]["id"], x["account"]["acct"]))
                self.l_av.addWidget(f)
            if not av:
                self.l_av.addWidget(dim("Sin avisos"))
            le = c.get("leido", "0")
            nv = [x for x in av if (len(x["id"]), x["id"]) > (len(le), le)]
            self.sin.update(avisos=len(nv), mensajes=sum(x["unread"] for x in con))
            self.cuenta()
            if av and not primera and self.ult_av and not self.isVisible() | 0:
                for x in [x for x in nv if (len(x["id"]), x["id"]) > (len(self.ult_av), self.ult_av) and x["type"] in ("mention", "follow", "poll", "quote") and x.get("account")][:3]:
                    notify.notify(self.nombre(x["account"]) + " " + TIPOS[x["type"]][0], texto((x.get("status") or {}).get("content"))[:140])
            self.ult_av = av[0]["id"] if av else "0"
        self.pide(lambda a: (a.get("/api/v1/notifications", limit=40), a.get("/api/v1/conversations", limit=20)), ok, lambda e: None)
        if not primera:
            for l in self.cols.findChildren(Lugar) if self.cols else [self.lugar]:
                l.revisa()

    def compartir(self, t):
        """Otra app manda un texto o enlace para publicarlo."""
        self.redactar(t) if self.api else None
        return bool(self.api)

    def closeEvent(self, e):
        t = self.red.t.toPlainText().strip() if self.api else ""
        if t and not self.red.resp and not self.red.ed:
            self.red._borrador()
        if self.entra:
            self.entra.cerrar()
        self.guarda()
        e.accept()
