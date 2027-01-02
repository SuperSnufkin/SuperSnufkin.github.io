"""Almacén de RSS: fuentes, entradas y su texto, en una base SQLite para leer sin conexión."""
import calendar
import hashlib
import html
import os
import re
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

from core import articulo, bus
from core.paths import data_dir, data_file
from core.ui import pedir

INICIALES = {"FSF - Free Software Foundation": "https://www.fsf.org/static/fsforg/rss/news.xml", "GNU.org en Español": "https://www.gnu.org/rss/whatsnew.rss",
             "Trisquel OS (Español)": "https://trisquel.info/es/rss.xml", "Low-Tech Magazine": "https://solar.lowtechmagazine.com/es/posts/index.xml"}
TIPOS = ("rss", "atom", "xml", "json")


class Base:
    def __init__(self):
        r = data_file("rss.db")
        nueva = not os.path.exists(r)
        self.c, self.l = sqlite3.connect(r, check_same_thread=False), threading.RLock()
        self.c.row_factory = sqlite3.Row
        self.c.executescript("""PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS fuente(id INTEGER PRIMARY KEY, url TEXT UNIQUE, nombre TEXT, carpeta TEXT DEFAULT '', sitio TEXT DEFAULT '', etag TEXT, modif TEXT, falla TEXT DEFAULT '', visto REAL DEFAULT 0, completo INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS entrada(id INTEGER PRIMARY KEY, fuente INT REFERENCES fuente(id) ON DELETE CASCADE, guid TEXT, titulo TEXT, enlace TEXT, autor TEXT, fecha REAL, html TEXT, texto TEXT, imagen TEXT, audio TEXT, dura INT DEFAULT 0, leida INT DEFAULT 0, guardada INT DEFAULT 0, completo TEXT, va REAL DEFAULT 0, UNIQUE(fuente, guid));
            CREATE INDEX IF NOT EXISTS i_fecha ON entrada(fecha DESC);""")
        if nueva:
            f = bus.leer_json(data_file("rss_feeds.json"), None)
            for n, u in (f if isinstance(f, dict) and f else INICIALES).items():
                self.x("INSERT OR IGNORE INTO fuente(url,nombre) VALUES(?,?)", u, n)
        v = bus.leer_json(data_file("rss_leidos.json"), {})
        self.viejos = set(v) if isinstance(v, (dict, list)) else set()  # lo que ya habías leído en la 3.0

    def x(self, s, *a):
        with self.l, self.c:
            return self.c.execute(s, a)

    def q(self, s, *a):
        with self.l:
            return [dict(r) for r in self.c.execute(s, a).fetchall()]

    def fuentes(self):
        return self.q("SELECT f.*, (SELECT COUNT(*) FROM entrada e WHERE e.fuente=f.id AND NOT leida) n FROM fuente f ORDER BY nombre COLLATE NOCASE")

    def entradas(self, que="todo", sin=True, buscar="", tope=300, guarda=None):
        """que: todo, guardadas, podcasts, ('f', id) o ('c', carpeta)."""
        w, a = [], []
        if que == "guardadas":
            w.append("guardada")
        elif que == "podcasts":
            w.append("audio<>''")
        elif isinstance(que, tuple):
            w.append("fuente=?" if que[0] == "f" else "fuente IN (SELECT id FROM fuente WHERE carpeta=?)")
            a.append(que[1])
        if sin and que != "guardadas" and not buscar:
            w.append("(NOT leida OR e.id=?)")
            a.append(guarda or 0)
        for p in buscar.split():
            w.append("(titulo LIKE ? OR texto LIKE ?)")
            a += [f"%{p}%"] * 2
        return self.q("SELECT e.id,fuente,titulo,enlace,autor,fecha,imagen,audio,dura,leida,guardada,va,substr(texto,1,160) resumen,length(texto) largo,f.nombre FROM entrada e JOIN fuente f ON f.id=fuente" + (" WHERE " + " AND ".join(w) if w else "") + " ORDER BY fecha DESC LIMIT ?", *a, tope)

    def entrada(self, i):
        r = self.q("SELECT e.*, f.nombre, f.completo siempre FROM entrada e JOIN fuente f ON f.id=fuente WHERE e.id=?", i)
        return r[0] if r else None

    def cuentas(self):
        return self.q("SELECT (SELECT COUNT(*) FROM entrada WHERE NOT leida) todo, (SELECT COUNT(*) FROM entrada WHERE guardada) guardadas, (SELECT COUNT(*) FROM entrada WHERE audio<>'' AND NOT leida) podcasts")[0]

    # ------------------------------------------------------------ traer
    def trae(self, f):
        """Actualiza una fuente; devuelve cuántas entradas nuevas hubo."""
        h = {k: v for k, v in (("If-None-Match", f["etag"]), ("If-Modified-Since", f["modif"])) if v}
        try:
            r = pedir(f["url"], timeout=20, headers=h)
            if r.status_code == 304:
                self.x("UPDATE fuente SET visto=?, falla='' WHERE id=?", time.time(), f["id"])
                return 0
            p = lee(r.content, r.url)
            if not p["entradas"] and not p["titulo"]:
                raise ValueError("no parece una fuente RSS")
        except Exception as e:
            self.x("UPDATE fuente SET falla=? WHERE id=?", str(e)[:200], f["id"])
            raise
        n = 0
        with self.l, self.c:
            for e in p["entradas"][:200]:
                c = self.c.execute("INSERT OR IGNORE INTO entrada(fuente,guid,titulo,enlace,autor,fecha,html,texto,imagen,audio,dura,leida) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                                   (f["id"], e["guid"], e["titulo"], e["enlace"], e["autor"], e["fecha"], e["html"], e["texto"], e["imagen"], e["audio"], e["dura"], int(e["enlace"] in self.viejos)))
                if c.rowcount:
                    n += 1
                else:
                    self.c.execute("UPDATE entrada SET titulo=?,html=?,texto=?,imagen=? WHERE fuente=? AND guid=?", (e["titulo"], e["html"], e["texto"], e["imagen"], f["id"], e["guid"]))
            self.c.execute("UPDATE fuente SET etag=?,modif=?,visto=?,falla='',sitio=? WHERE id=?", (r.headers.get("ETag"), r.headers.get("Last-Modified"), time.time(), p["sitio"], f["id"]))
            # lo leído hace más de tres meses se va, salvo lo guardado y lo que la fuente sigue publicando
            vig = {e["guid"] for e in p["entradas"]}
            for v in self.c.execute("SELECT id,guid FROM entrada WHERE fuente=? AND leida AND NOT guardada AND fecha<?", (f["id"], time.time() - 90 * 86400)).fetchall():
                if v["guid"] not in vig:
                    self.c.execute("DELETE FROM entrada WHERE id=?", (v["id"],))
        return n

    def trae_todo(self, avance=None):
        fs, n, mal = self.q("SELECT * FROM fuente"), 0, []

        def una(f):
            try:
                return f, self.trae(f)
            except Exception:
                return f, None
        with ThreadPoolExecutor(6) as p:
            for i, (f, k) in enumerate(p.map(una, fs)):
                n += k or 0
                mal += [f["nombre"]] if k is None else []
                if avance:
                    avance((i + 1) / len(fs))
        return n, mal

    def agregar(self, url, nombre="", carpeta=""):
        """Añade una fuente desde su dirección o desde la de una página normal (busca su RSS). Devuelve su fila."""
        u, p = descubre(url)
        self.x("INSERT OR IGNORE INTO fuente(url,nombre,carpeta) VALUES(?,?,?)", u, nombre or p["titulo"] or urlsplit(u).netloc, carpeta)
        f = self.q("SELECT * FROM fuente WHERE url=?", u)[0]
        self.trae(f)
        return f

    def texto_completo(self, e):
        """Baja la página original y se queda con el artículo."""
        r = pedir(e["enlace"], timeout=20)
        t = articulo.extraer(r.content, r.url)[3]
        if not t:
            raise ValueError("esa página no tiene un artículo que se pueda extraer")
        self.x("UPDATE entrada SET completo=? WHERE id=?", t, e["id"])
        return t

    # ------------------------------------------------------------ guardar para siempre
    def carpeta(self, i):
        return os.path.join(str(data_dir()), "rss", str(i))

    def guarda_fotos(self, e):
        """Las imágenes de lo que guardas quedan en tu equipo."""
        for k in ("html", "completo"):
            t = e.get(k) or ""
            for u in dict.fromkeys(re.findall(r'<img[^>]+src="(https?://[^"]+)"', t)):
                try:
                    d = pedir(html.unescape(u), timeout=20).content
                except Exception:
                    continue
                if len(d) > 12e6:
                    continue
                os.makedirs(self.carpeta(e["id"]), exist_ok=True)
                f = os.path.join(self.carpeta(e["id"]), hashlib.sha1(u.encode()).hexdigest()[:16])
                with open(f, "wb") as s:
                    s.write(d)

    def con_fotos(self, e, t):
        d = self.carpeta(e["id"])
        if not os.path.isdir(d):
            return t

        def pon(m):
            f = os.path.join(d, hashlib.sha1(m[2].encode()).hexdigest()[:16])
            return f'{m[1]}file://{f}"' if os.path.exists(f) else m[0]
        return re.sub(r'(<img[^>]+src=")(https?://[^"]+)"', pon, t)

    # ------------------------------------------------------------ OPML
    def opml(self):
        o = ['<?xml version="1.0" encoding="UTF-8"?>\n<opml version="2.0"><head><title>PachiMicroOS</title></head><body>']
        c = None
        for f in sorted(self.fuentes(), key=lambda f: (f["carpeta"] or "")):
            if (f["carpeta"] or "") != (c or ""):
                if c:
                    o.append("</outline>")
                c = f["carpeta"]
                o.append(f'<outline text="{html.escape(c)}">')
            o.append(f'<outline type="rss" text="{html.escape(f["nombre"])}" title="{html.escape(f["nombre"])}" xmlUrl="{html.escape(f["url"])}" htmlUrl="{html.escape(f["sitio"] or "")}"/>')
        return "\n".join(o + (["</outline>"] if c else []) + ["</body></opml>"])

    def importa(self, ruta):
        from lxml import etree
        n = 0
        for e in etree.parse(ruta, etree.XMLParser(recover=True, resolve_entities=False, no_network=True)).iter("outline"):
            u = e.get("xmlUrl") or e.get("xmlurl")
            if not u:
                continue
            p = e.getparent()
            n += self.x("INSERT OR IGNORE INTO fuente(url,nombre,carpeta,sitio) VALUES(?,?,?,?)", u, e.get("title") or e.get("text") or urlsplit(u).netloc, (p.get("text") or p.get("title") or "") if p.tag == "outline" else "", e.get("htmlUrl") or "").rowcount
        return n


def lee(b, url):
    import feedparser
    p = feedparser.parse(b)
    o = []
    for e in p.entries:
        t = max([c.get("value", "") for c in e.get("content", [])] + [e.get("summary", "")], key=len)
        enl = urljoin(url, e.get("link") or next((l.get("href") for l in e.get("links", []) if l.get("href")), "") or "")
        try:
            h = articulo.fragmento(t, enl or url)
        except Exception:
            h = f"<p>{html.escape(re.sub('<[^>]+>', ' ', t))}</p>"
        txt = articulo.solo_texto(h)
        au = next((x for x in [*e.get("enclosures", []), *e.get("media_content", [])] if (x.get("type") or "").startswith("audio") or re.search(r"\.(mp3|m4a|ogg|opus)(\?|$)", x.get("href") or x.get("url") or "")), {})
        im = next((x.get("url") or x.get("href") for x in [*e.get("media_thumbnail", []), *e.get("media_content", []), *e.get("enclosures", [])] if (x.get("type") or x.get("medium") or "").startswith("image") or x in e.get("media_thumbnail", [])), "")
        m = re.search(r'<img[^>]+src="(https?://[^"]+)"', h)
        im = im or (html.unescape(m[1]) if m else "") or (e.get("image") or {}).get("href", "")
        f = e.get("published_parsed") or e.get("updated_parsed")
        d = [int(x) for x in re.findall(r"\d+", e.get("itunes_duration") or "")][:3]
        tit = html.unescape(re.sub(r"<[^>]+>", "", e.get("title", ""))).strip() or txt[:80] or "Sin título"
        o.append(dict(guid=e.get("id") or enl or hashlib.sha1((tit + txt[:200]).encode()).hexdigest(), titulo=tit, enlace=enl, autor=e.get("author", ""), fecha=min(calendar.timegm(f), time.time()) if f else time.time(), html=h, texto=txt, imagen=urljoin(url, im) if im else "",
                      audio=au.get("href") or au.get("url") or "", dura=sum(x * 60 ** i for i, x in enumerate(reversed(d)))))
    return dict(titulo=html.unescape(p.feed.get("title", "")).strip(), sitio=p.feed.get("link", ""), entradas=o)


def descubre(u):
    """Encuentra la fuente de un sitio: (dirección, contenido ya leído)."""
    u = u.strip()
    if not re.match(r"https?://", u):
        u = "https://" + re.sub(r"^feed:/*", "", u)
    m = re.match(r"https?://(?:www\.)?youtube\.com/channel/([\w-]+)", u)
    if m:
        u = f"https://www.youtube.com/feeds/videos.xml?channel_id={m[1]}"
    r = pedir(u, timeout=20)
    p = lee(r.content, r.url)
    if p["entradas"]:
        return r.url, p
    from lxml import html as LH
    d, l = LH.document_fromstring(r.content), []
    for e in d.xpath("//link[@rel='alternate' and @href]"):
        if any(t in (e.get("type") or "") for t in TIPOS[:2]) and "comment" not in (e.get("title") or e.get("href")).lower():
            l.append(urljoin(r.url, e.get("href")))
    l += [urljoin(r.url, e.get("href")) for e in d.xpath("//a[@href]") if re.search(r"(rss|atom|feed)[^/]*(\.xml)?/?$", e.get("href"), re.I)][:4]
    l += [urljoin(r.url.rstrip("/") + "/", x) for x in ("feed.xml", "rss.xml", "index.xml", "atom.xml", "feed/", "rss/")]
    for x in dict.fromkeys(l):
        try:
            r = pedir(x, timeout=12)
            p = lee(r.content, r.url)
            if p["entradas"]:
                return r.url, p
        except Exception:
            continue
    raise ValueError("no encontré ninguna fuente RSS en ese sitio")
