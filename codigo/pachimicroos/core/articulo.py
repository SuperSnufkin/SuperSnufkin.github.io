"""Saca el texto principal de una página (vista de lectura) y lo presenta con el tema actual. Lo usan Navegador y RSS."""
import html
import re
from urllib.parse import urljoin

from lxml import etree
from lxml import html as LH

from core import theme

FUERA = "script style noscript template iframe form button input select textarea nav aside footer header svg canvas object embed dialog link meta".split()
MAL = re.compile(r"comment|coment|sidebar|share|compart|social|related|relacionad|promo|banner|\bads?\b|advert|cookie|newsletter|subscri|suscri|footer|breadcrumb|menu|popup|modal|paginat|widget|hidden|sr-only", re.I)
BIEN = re.compile(r"article|articulo|content|contenido|entry|entrada|post|story|body|main|texto|prose", re.I)
DEJA = set("p br hr h1 h2 h3 h4 h5 h6 ul ol li dl dt dd blockquote pre code em strong b i u s sub sup mark small a img figure figcaption table thead tbody tr th td caption video audio source abbr cite q time span div section kbd samp var ruby rt rp picture".split())
ATR = {"a": ("href", "title"), "img": ("src", "alt", "width", "height"), "video": ("src", "poster"), "audio": ("src",), "source": ("src", "type"), "td": ("colspan", "rowspan"), "th": ("colspan", "rowspan"), "ol": ("start",)}


def _texto(n):
    return re.sub(r"\s+", " ", " ".join(n.itertext())).strip()


def limpia(nodo, base=""):
    """Quita todo lo que no sea contenido: guiones, estilos, rastreadores de 1 px…"""
    for e in list(nodo.iter()):
        if not isinstance(e.tag, str):
            e.drop_tree() if e.getparent() is not None else None
            continue
        t = e.tag.lower()
        if t in FUERA and e is not nodo:
            e.drop_tree()
            continue
        if t == "img":
            s = next((e.get(k) for k in ("data-src", "data-lazy-src", "data-original") if e.get(k)), None) or e.get("src") or ""
            if (not s or s.startswith("data:image/gif") or s.startswith("data:image/svg")) and e.get("srcset"):
                s = e.get("srcset").split(",")[-1].split()[0]
            if not s or e.get("width") == "1" or e.get("height") == "1":
                e.drop_tree()
                continue
            e.set("src", urljoin(base, s))
        elif t == "a":
            h = e.get("href") or ""
            if h.lower().startswith(("javascript:", "data:")):
                e.attrib.pop("href")
            elif h and not h.startswith("#"):
                e.set("href", urljoin(base, h))
        elif t in ("video", "audio", "source") and e.get("src"):
            e.set("src", urljoin(base, e.get("src")))
        if t in ("video", "audio"):
            e.set("controls", "")
        for k in list(e.attrib):
            if k not in ATR.get(t, ()) and k != "controls":
                del e.attrib[k]
        if t not in DEJA and e is not nodo:
            e.drop_tag()
    return nodo


def fragmento(t, base=""):
    """HTML suelto (por ejemplo de un RSS) ya limpio."""
    if not (t or "").strip():
        return ""
    if "<" not in t:
        return "".join(f"<p>{html.escape(p)}</p>" for p in re.split(r"\n\s*\n", html.unescape(t)) if p.strip())
    d = limpia(LH.fragment_fromstring(t, create_parent="div"), base)
    return etree.tostring(d, encoding="unicode", method="html")


def solo_texto(t):
    """De HTML a texto con sus párrafos."""
    if "<" not in (t or ""):
        return html.unescape(t or "").strip()
    d = LH.fragment_fromstring(t, create_parent="div")
    for e in d.iter("br", "p", "li", "h1", "h2", "h3", "h4", "blockquote", "tr", "figure", "div", "pre"):
        e.tail = "\n" + (e.tail or "")
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t\xa0]+", " ", d.text_content())).strip()


def extraer(pagina, url=""):
    """(título, sitio, autor, html limpio) del artículo de una página; html vacío si no parece tener uno."""
    d = LH.document_fromstring(pagina if isinstance(pagina, bytes) else re.sub(r"^\s*<\?xml[^>]*\?>", "", pagina))
    meta = lambda *n: next((e.get("content").strip() for k in n for e in d.xpath("//meta[@property=$k or @name=$k]", k=k) if e.get("content")), "")
    tit = meta("og:title", "twitter:title") or (d.findtext(".//title") or "").strip()
    h1 = [_texto(e) for e in d.iter("h1") if _texto(e)]
    if len(h1) == 1:
        tit = h1[0]
    sitio, autor = meta("og:site_name"), meta("author", "article:author")
    if autor.startswith("http"):
        autor = ""
    for e in list(d.iter()):
        if isinstance(e.tag, str) and e.tag in FUERA and e.getparent() is not None and e.tag not in ("header",):
            e.drop_tree()
    for e in list(d.xpath("//body//*[@class or @id or @aria-hidden or @hidden]")):
        n = f"{e.get('class') or ''} {e.get('id') or ''}"
        if e.getparent() is not None and (e.get("hidden") is not None or MAL.search(n) and not BIEN.search(n)) and len(_texto(e)) < 4000:
            e.drop_tree()
    pts = {}
    for p in d.iter("p", "pre", "blockquote", "td", "li"):
        t = _texto(p)
        if len(t) < 25:
            continue
        s = 1 + t.count(",") + min(3, len(t) // 100)
        k = p.getparent()
        for f in (1, .5, .25):
            if k is None or k.tag in ("html",):
                break
            if k not in pts:
                n = f"{k.get('class') or ''} {k.get('id') or ''}"
                pts[k] = (25 if BIEN.search(n) else 0) + {"article": 30, "main": 18, "section": 4, "div": 5, "body": -8}.get(k.tag, 0)
            pts[k] += s * f
            k = k.getparent()

    def nota(k):
        t = len(_texto(k)) or 1
        return pts[k] * (1 - min(.95, sum(len(_texto(a)) for a in k.iter("a")) / t))
    if not pts:
        return tit, sitio, autor, ""
    m = max(pts, key=nota)
    # si el padre reúne varios pedazos buenos (secciones sueltas), se queda con el padre
    while m.getparent() is not None and m.getparent().tag not in ("body", "html") and sum(1 for h in m.getparent() if h in pts and nota(h) > nota(m) * .25) > 1:
        m = m.getparent()
    if len(_texto(m)) < 200:
        return tit, sitio, autor, ""
    for h in m.iter("h1"):
        if _texto(h)[:60] == tit[:60]:
            h.drop_tree()
            break
    c = etree.tostring(limpia(m, url), encoding="unicode", method="html")
    img = meta("og:image")
    if img and "<img" not in c[:6000]:
        c = f'<img src="{html.escape(urljoin(url, img))}" alt="">{c}'
    return tit, sitio, autor, c


def pagina(titulo, sub, cuerpo, ancho=680, letra=18, familia="Literata, Lora, Georgia, serif", extra=""):
    """Página de lectura con los colores del tema."""
    t = theme.current()
    return f"""<!doctype html><html lang="es"><meta charset="utf-8"><title>{html.escape(titulo)}</title><style>
:root{{color-scheme:dark}} *{{box-sizing:border-box}}
body{{background:{t['bg']};color:{t['ink']};font:{letra}px/1.7 {familia};margin:0;padding:34px 28px 90px}}
main{{max-width:{ancho}px;margin:auto;overflow-wrap:break-word}}
h1{{font-size:1.9em;line-height:1.22;margin:0 0 .35em}} h2{{font-size:1.35em;line-height:1.3;margin:1.5em 0 .4em}} h3,h4{{font-size:1.1em;margin:1.3em 0 .3em}}
.sub{{color:{t['dim']};font-size:.8em;margin-bottom:1.8em}} a{{color:{t['ac']};text-underline-offset:3px;text-decoration-thickness:1px}}
img,video{{max-width:100%;height:auto;border-radius:10px;display:block;margin:1.2em auto}} figure{{margin:1.4em 0}} figcaption{{color:{t['dim']};font-size:.78em;text-align:center}}
blockquote{{margin:1.2em 0;padding:.1em 0 .1em 1.1em;border-left:3px solid {t['ac']};color:{t['dim']}}} pre,code,kbd{{font-family:"JetBrains Mono",monospace;font-size:.85em}}
pre{{background:{t['up']};padding:14px 16px;border-radius:10px;overflow:auto;line-height:1.5}} table{{border-collapse:collapse;width:100%;font-size:.9em;display:block;overflow:auto}} td,th{{border:1px solid {t['line']};padding:6px 10px;text-align:left}}
hr{{border:0;border-top:1px solid {t['line']};margin:2em 0}} ::selection{{background:{t['ac']};color:{t['on']}}} ::-webkit-scrollbar{{width:10px}} ::-webkit-scrollbar-thumb{{background:{t['up2']};border-radius:5px}}{extra}</style>
<main><h1>{html.escape(titulo)}</h1><div class="sub">{sub}</div>{cuerpo}</main></html>"""
