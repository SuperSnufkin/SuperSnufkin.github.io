"""Lectura y escritura de documentos para el Editor: ODT, DOCX, HTML, Markdown y texto."""
import base64
import html
import mimetypes
import posixpath
import re
import zipfile

from lxml import etree

CODIGO = {".py", ".js", ".ts", ".css", ".json", ".c", ".h", ".cpp", ".sh", ".java", ".kt", ".xml", ".yml", ".yaml", ".toml", ".ini", ".sql", ".rs", ".go",
          ".lua", ".php", ".rb", ".html", ".htm", ".svg", ".csv", ".log", ".conf", ".desktop"}


def html_limpio(h, tam=12):
    """El HTML de Qt sin lo que es propio de la hoja: letra, tinta y medidas de siempre. Así se lee igual en el teléfono."""
    from lxml import html as H
    x = H.document_fromstring(h)
    b = x.find("body")
    if b is None:
        return ""
    for m in [m for m in b.iter("table") if "-qt-table-type: root" in m.get("style", "")]:  # el marco de la página no es una tabla
        td = next(m.iter("td"), None)
        if td is not None:
            for e in list(td):
                m.addprevious(e)
            m.drop_tree()
    for e in b.iter():
        if not isinstance(e.tag, str):
            continue
        s = dict((k.strip().lower(), v.strip()) for k, _, v in (p.partition(":") for p in e.get("style", "").split(";")) if v.strip())
        o = {k: v for k, v in s.items() if k in ("font-weight", "font-style", "text-decoration", "color", "background-color", "text-align")}
        if s.get("font-size") and e.tag == "span" and not any(a.tag in ("h1", "h2", "h3", "h4", "h5", "h6") for a in e.iterancestors()) and s["font-size"] not in (f"{tam}pt", f"{tam:.1f}pt"):
            o["font-size"] = s["font-size"]
        if o.get("color", "").lower() in ("#1b1b1b", "#000000", "#000"):
            o.pop("color")
        if o.get("font-weight") in ("400", "normal") or e.tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            o.pop("font-weight", None)
        if any(a.tag in ("h1", "h2", "h3", "h4", "h5", "h6") for a in e.iterancestors()):
            o.pop("font-weight", None)
        ml = s.get("margin-left", "0px")
        ind = float((re.match(r"[\d.]+", ml) or [0])[0]) + 40 * int(s.get("-qt-block-indent") or 0)
        if ind and e.tag in ("p", "h1", "h2", "h3"):
            o["margin-left"] = f"{ind:.0f}px"
        for k in [k for k in e.attrib if k not in ("href", "src", "width", "height", "align", "colspan", "rowspan", "alt", "border", "cellpadding", "cellspacing")]:
            del e.attrib[k]
        if o:
            e.set("style", ";".join(f"{k}:{v}" for k, v in o.items()))
    for e in [e for e in b.iter("span") if not e.attrib]:
        e.drop_tag()
    return ((b.text or "") + "".join(H.tostring(e, encoding="unicode", method="html") for e in b)).strip()


def _n(e):
    return etree.QName(e).localname if isinstance(e.tag, str) else ""


def _at(e, nombre):
    for k, v in e.attrib.items():
        if etree.QName(k).localname == nombre:
            return v
    return None


_SEGURO = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)


def _img(z, ruta):
    try:
        d = z.read(ruta)
    except KeyError:
        return ""
    return f"data:{mimetypes.guess_type(ruta)[0] or 'image/png'};base64,{base64.b64encode(d).decode()}"


def _px(v):
    try:
        for u, k in (("cm", 37.8), ("mm", 3.78), ("in", 96), ("pt", 1.333), ("px", 1)):
            if v and v.endswith(u):
                return round(float(v[:-2]) * k)
    except ValueError:
        pass
    return None


def odt_a_html(ruta):
    """Devuelve (html, página) donde página es dict con tamaño y márgenes en cm, si el archivo los trae."""
    z = zipfile.ZipFile(ruta)
    cont = etree.fromstring(z.read("content.xml"), _SEGURO)
    hojas = [cont]
    if "styles.xml" in z.namelist():
        hojas.insert(0, etree.fromstring(z.read("styles.xml"), _SEGURO))
    est, pagina, listas = {}, {}, {}
    for h in hojas:
        for s in h.iter():
            n = _n(s)
            if n == "style":
                css, d = [], {"padre": _at(s, "parent-style-name"), "nivel": _at(s, "default-outline-level")}
                for pr in s:
                    a = {etree.QName(k).localname: v for k, v in pr.attrib.items()}
                    if _n(pr) == "text-properties":
                        for k in ("font-weight", "font-style", "color", "font-size", "background-color"):
                            if a.get(k) and a[k] != "transparent":
                                css.append(f"{k}:{a[k]}")
                        fam = a.get("font-family") or a.get("font-name")
                        if fam:
                            css.append("font-family:'%s'" % fam.strip("'"))
                        dec = [t for c, t in (("text-underline-style", "underline"), ("text-line-through-style", "line-through")) if a.get(c, "none") != "none"]
                        if dec:
                            css.append("text-decoration:" + " ".join(dec))
                        if a.get("text-position", "").startswith(("super", "3", "5")):
                            css.append("vertical-align:super")
                    elif _n(pr) == "paragraph-properties":
                        al = {"center": "center", "end": "right", "right": "right", "justify": "justify"}.get(a.get("text-align"))
                        if al:
                            css.append("text-align:" + al)
                        for k in ("margin-left", "margin-right", "margin-top", "margin-bottom", "text-indent"):
                            p = _px(a.get(k))
                            if p is not None:
                                css.append(f"{k}:{p}px")
                        if a.get("line-height", "").endswith("%"):
                            css.append("line-height:" + a["line-height"])
                        if a.get("break-before") == "page":
                            css.append("page-break-before:always")
                d["css"] = ";".join(css)
                est[_at(s, "name")] = d
            elif n == "list-style":
                listas[_at(s, "name")] = "ol" if any(_n(x) == "list-level-style-number" for x in s) else "ul"
            elif n == "page-layout-properties":
                for k, o in (("page-width", "ancho"), ("page-height", "alto"), ("margin-left", "izq"), ("margin-right", "der"), ("margin-top", "sup"), ("margin-bottom", "inf")):
                    v = _px(_at(s, k))
                    if v:
                        pagina[o] = round(v / 37.8, 2)

    def css(nombre, prof=0):
        d = est.get(nombre)
        if not d or prof > 8:
            return ""
        p = css(d["padre"], prof + 1) if d["padre"] else ""
        return ";".join(x for x in (p, d["css"]) if x)

    def txt(t):
        """Los saltos de línea del XML son solo sangría del archivo."""
        import re
        return html.escape(re.sub(r"[ \t]*\n\s*", "", t or ""))

    def dentro(e):
        o = txt(e.text)
        for h in e:
            o += uno(h) + txt(h.tail)
        return o

    def uno(e):
        n = _n(e)
        if n == "p":
            return f'<p style="{html.escape(css(_at(e, "style-name")))}">{dentro(e) or "<br/>"}</p>'
        if n == "h":
            k = min(6, int(_at(e, "outline-level") or 1))
            return f'<h{k} style="{html.escape(css(_at(e, "style-name")))}">{dentro(e)}</h{k}>'
        if n == "span":
            return f'<span style="{html.escape(css(_at(e, "style-name")))}">{dentro(e)}</span>'
        if n == "a":
            return f'<a href="{html.escape(_at(e, "href") or "", True)}">{dentro(e)}</a>'
        if n == "s":
            return "&nbsp;" * int(_at(e, "c") or 1)
        if n == "tab":
            return "\t"
        if n == "line-break":
            return "<br/>"
        if n == "list":
            t = listas.get(_at(e, "style-name"), "ul")
            return f"<{t}>{dentro(e)}</{t}>"
        if n in ("list-item", "list-header"):
            return f"<li>{dentro(e)}</li>"
        if n == "table":
            return f'<table border="1" cellspacing="0" cellpadding="4" width="100%">{dentro(e)}</table>'
        if n == "table-row":
            return f"<tr>{dentro(e)}</tr>"
        if n == "table-cell":
            return f'<td colspan="{_at(e, "number-columns-spanned") or 1}" rowspan="{_at(e, "number-rows-spanned") or 1}">{dentro(e)}</td>'
        if n == "image":
            s = _img(z, posixpath.normpath(_at(e, "href") or ""))
            w = _px(_at(e.getparent(), "width"))
            return f'<img src="{s}"{f" width={w}" if w else ""}/>' if s else ""
        if n in ("annotation", "tracked-changes", "sequence-decls", "forms", "note"):
            return ""
        return dentro(e)
    cuerpo = next(x for x in cont.iter() if _n(x) == "text" and _n(x.getparent()) == "body")
    return f"<html><body>{dentro(cuerpo)}</body></html>", pagina


def docx_a_html(ruta):
    z = zipfile.ZipFile(ruta)
    doc = etree.fromstring(z.read("word/document.xml"), _SEGURO)
    rels = {}
    if "word/_rels/document.xml.rels" in z.namelist():
        for r in etree.fromstring(z.read("word/_rels/document.xml.rels"), _SEGURO):
            rels[r.get("Id")] = r.get("Target")
    nombres = {}
    if "word/styles.xml" in z.namelist():
        for s in etree.fromstring(z.read("word/styles.xml"), _SEGURO):
            if _n(s) == "style":
                nombres[_at(s, "styleId")] = next((_at(x, "val") for x in s if _n(x) == "name"), "").lower()

    def run(r):
        css, t = [], ""
        for x in r.iter():
            n, v = _n(x), _at(x, "val")
            if n == "b" and v not in ("0", "false"):
                css.append("font-weight:bold")
            elif n == "i" and v not in ("0", "false"):
                css.append("font-style:italic")
            elif n == "u" and v != "none":
                css.append("text-decoration:underline")
            elif n == "sz" and v:
                css.append(f"font-size:{int(v) / 2}pt")
            elif n == "color" and v and v != "auto":
                css.append(f"color:#{v}")
            elif n == "t":
                t += html.escape(x.text or "")
            elif n == "tab" and _n(x.getparent()) == "r":
                t += "\t"
            elif n == "br":
                t += "<br/>"
            elif n == "blip":
                d = rels.get(_at(x, "embed"), "")
                s = _img(z, posixpath.normpath("word/" + d)) if d else ""
                t += f'<img src="{s}"/>' if s else ""
        return f'<span style="{";".join(css)}">{t}</span>' if css else t

    def uno(e):
        n = _n(e)
        if n == "p":
            st, al, lista = "", "", False
            for x in e.iter():
                if _n(x) == "pStyle":
                    st = nombres.get(_at(x, "val"), "")
                elif _n(x) == "jc":
                    al = {"both": "justify", "center": "center", "right": "right", "end": "right"}.get(_at(x, "val"), "")
                elif _n(x) == "numPr":
                    lista = True
            t = ""
            for x in e:
                if _n(x) == "r":
                    t += run(x)
                elif _n(x) == "hyperlink":
                    t += f'<a href="{html.escape(rels.get(_at(x, "id"), "") or "", True)}">{"".join(run(r) for r in x if _n(r) == "r")}</a>'
            e1 = f' style="text-align:{al}"' if al else ""
            if st.startswith("heading") and st[-1].isdigit():
                return f"<h{st[-1]}{e1}>{t}</h{st[-1]}>"
            if st == "title":
                return f"<h1{e1}>{t}</h1>"
            return f"<ul><li>{t}</li></ul>" if lista else f"<p{e1}>{t or '<br/>'}</p>"
        if n == "tbl":
            fs = "".join("<tr>" + "".join("<td>" + "".join(uno(p) for p in c) + "</td>" for c in f if _n(c) == "tc") + "</tr>" for f in e if _n(f) == "tr")
            return f'<table border="1" cellspacing="0" cellpadding="4" width="100%">{fs}</table>'
        return ""
    cuerpo = next(x for x in doc if _n(x) == "body")
    return "<html><body>" + "".join(uno(x) for x in cuerpo) + "</body></html>"


def _con_titulos(xml, niveles):
    """Qt guarda los títulos como párrafos sueltos: se les devuelve su nivel para que haya índice."""
    r = etree.fromstring(xml, _SEGURO)
    ps = [x for x in r.iter() if _n(x) == "p"]
    if len(ps) == len(niveles):
        for p, n in zip(ps, niveles):
            if n:
                ns = etree.QName(p).namespace
                p.tag = f"{{{ns}}}h"
                p.set(f"{{{ns}}}outline-level", str(n))
    return etree.tostring(r, xml_declaration=True, encoding="UTF-8")


def pagina_en_odt(ruta, pg, encabezado="", numerar=False, niveles=()):
    """Qt escribe el texto del ODT pero no la hoja: aquí se añaden tamaño, márgenes, encabezado y número."""
    ns = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
          'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"')
    hd = f"<style:header><text:p>{html.escape(encabezado)}</text:p></style:header>" if encabezado else ""
    ft = '<style:footer><text:p text:style-name="Pie"><text:page-number text:select-page="current">1</text:page-number></text:p></style:footer>' if numerar else ""
    st = (f'<?xml version="1.0" encoding="UTF-8"?><office:document-styles {ns} office:version="1.2"><office:styles><style:style style:name="Pie" style:family="paragraph">'
          f'<style:paragraph-properties fo:text-align="center"/></style:style></office:styles><office:automatic-styles><style:page-layout style:name="pm1"><style:page-layout-properties '
          f'fo:page-width="{pg["ancho"]}cm" fo:page-height="{pg["alto"]}cm" style:print-orientation="{"landscape" if pg["ancho"] > pg["alto"] else "portrait"}" '
          f'fo:margin-left="{pg["izq"]}cm" fo:margin-right="{pg["der"]}cm" fo:margin-top="{pg["sup"]}cm" fo:margin-bottom="{pg["inf"]}cm"/></style:page-layout></office:automatic-styles>'
          f'<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="pm1">{hd}{ft}</style:master-page></office:master-styles></office:document-styles>')
    with zipfile.ZipFile(ruta) as z:
        partes = [(i, z.read(i.filename)) for i in z.infolist() if i.filename != "styles.xml"]
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        partes.sort(key=lambda p: p[0].filename != "mimetype")
        for i, d in partes:
            if i.filename == "content.xml" and any(niveles):
                d = _con_titulos(d, niveles)
            if i.filename == "META-INF/manifest.xml" and b"styles.xml" not in d:
                d = d.replace(b"</manifest:manifest>", b'<manifest:file-entry manifest:media-type="text/xml" manifest:full-path="styles.xml"/></manifest:manifest>')
            z.writestr(i.filename, d, zipfile.ZIP_STORED if i.filename == "mimetype" else zipfile.ZIP_DEFLATED)
        z.writestr("styles.xml", st)
