"""Traducción en tu equipo, sin conexión, con los modelos libres de Mozilla. Español e inglés vienen incluidos."""
import gzip
import hashlib
import json
import os
import re
import threading
from collections import OrderedDict

from core import bus
from core.paths import data_dir, data_file, resource

NOMBRES = dict(es="Español", en="Inglés", fr="Francés", pt="Portugués", it="Italiano", de="Alemán", ja="Japonés", ca="Catalán", gl="Gallego", eu="Vasco", zh="Chino", zh_hant="Chino tradicional", ko="Coreano", ru="Ruso", uk="Ucraniano", ar="Árabe", nl="Neerlandés", pl="Polaco", sv="Sueco", da="Danés", nb="Noruego", no="Noruego",
               fi="Finés", el="Griego", tr="Turco", cs="Checo", sk="Eslovaco", sl="Esloveno", hu="Húngaro", ro="Rumano", bg="Búlgaro", hr="Croata", sr="Serbio", bs="Bosnio", lt="Lituano", lv="Letón", et="Estonio", he="Hebreo", fa="Persa", hi="Hindi", bn="Bengalí", th="Tailandés", vi="Vietnamita", id="Indonesio", ms="Malayo",
               is_="Islandés", af="Afrikáans", sq="Albanés", az="Azerí", be="Bielorruso", ta="Tamil", te="Telugu", ml="Malabar", kn="Canarés", gu="Guyaratí", mr="Maratí", ur="Urdu", tl="Tagalo", ug="Uigur", nn="Noruego nynorsk", hbs="Serbocroata")
NOMBRES["is"] = NOMBRES.pop("is_")
PALABRAS = data_file("traductor_palabras.json")
_cat, _mod, _cierre = None, OrderedDict(), threading.RLock()


def catalogo():
    global _cat
    if _cat is None:
        with open(resource("assets", "trad", "catalogo.json"), encoding="utf-8") as f:
            _cat = json.load(f)
    return _cat


def nombre(k):
    return NOMBRES.get(k, k)


def _dir(par):
    for d in (str(resource("assets", "trad")), os.path.join(str(data_dir()), "trad")):
        if os.path.exists(os.path.join(d, par + ".bin")) and os.path.exists(os.path.join(d, par + ".spm")):
            return d
    return None


def instalado(k):
    """Un idioma está listo si va y viene del inglés."""
    return k == "en" or all(_dir(p) for p in (f"{k}-en", f"en-{k}") if p in catalogo()["pares"]) and bool(_dir(f"{k}-en") or _dir(f"en-{k}"))


def idiomas():
    return [k for k in NOMBRES if k == "en" or f"{k}-en" in catalogo()["pares"] and f"en-{k}" in catalogo()["pares"]]


def peso(k):
    return sum(catalogo()["pares"][p]["z"] for p in (f"{k}-en", f"en-{k}") if p in catalogo()["pares"])


def instalar(k, avance=None):
    """Descarga los dos sentidos de un idioma desde el servidor público de Mozilla y comprueba que llegaron bien."""
    import requests
    c, d = catalogo(), os.path.join(str(data_dir()), "trad")
    os.makedirs(d, exist_ok=True)
    pares = [p for p in (f"{k}-en", f"en-{k}") if p in c["pares"] and not _dir(p)]
    tot, va = sum(c["pares"][p]["z"] for p in pares) * .78 or 1, 0
    for p in pares:
        x = c["pares"][p]
        for s, ext in ((x["v"], ".spm"), (x.get("d"), ".dst.spm"), (x["m"], ".bin")):
            if not s:
                continue
            r = requests.get(f"{c['base']}/{s}", stream=True, timeout=30)
            r.raise_for_status()
            b = bytearray()
            for t in r.iter_content(1 << 17):
                b += t
                va += len(t)
                if avance:
                    avance(min(.99, va / tot))
            b = gzip.decompress(bytes(b)) if b[:2] == b"\x1f\x8b" else bytes(b)
            if ext == ".bin" and x["h"] and hashlib.sha256(b).hexdigest() != x["h"]:
                raise OSError("la descarga llegó dañada")
            f = os.path.join(d, p + ext)
            with open(f + ".part", "wb") as s:
                s.write(b)
            os.replace(f + ".part", f)


def quitar(k):
    d = os.path.join(str(data_dir()), "trad")
    for p in (f"{k}-en", f"en-{k}"):
        _mod.pop(p, None)
        for e in (".bin", ".spm", ".dst.spm"):
            if os.path.exists(os.path.join(d, p + e)):
                os.remove(os.path.join(d, p + e))


def _modelo(p):
    if p not in _mod:
        d = _dir(p)
        if not d:
            k = p.replace("en-", "").replace("-en", "")
            raise LookupError(f"Falta descargar {nombre(k).lower()} en el Traductor")
        from core.marian import Modelo
        b = os.path.join(d, p)
        _mod[p] = Modelo(b + ".bin", b + ".spm", b + ".dst.spm" if os.path.exists(b + ".dst.spm") else None)
        while len(_mod) > 3:  # unos 130 MB cada uno
            _mod.popitem(last=False)
    _mod.move_to_end(p)
    return _mod[p]


# ------------------------------------------------------------------ idioma
_COMUNES = dict(es="de la que el en y los del se las por un para con no una su al lo como más pero sus le ya o este sí porque esta entre cuando muy sin sobre también me hasta hay donde quien desde todo nos hola gracias es está tu tus mi mis te quiero quiere tengo tiene tienen voy va fue son ser estar hacer puede puedo esto eso ese esa aquí allí ahora hoy ayer mañana bien mal dos tres otro otra cada uno ni así pues tan", en="the of and to in is you that it he was for on are as with his they at be this have from or had by not but what all were we when your can said there use an each which she do how their if will up hello thanks my",
                fr="le la les de des et est un une du en que qui dans ce il pas pour sur au avec plus ne se son par je vous nous mais ou être cette sont aux comme bonjour merci c'est", pt="de a o que e do da em um para é com não uma os no se na por mais as dos como mas foi ao ele das tem à seu sua ou ser quando muito há nos já está eu também só pelo olá obrigado você são",
                it="di che è la il un a per in una sono mi ho non ma lo ha le si ti i con cosa se io come da ci no questo qui e hai sei del bene tu sì me più al mio c'è anche della gli ciao grazie", de="der die und in den von zu das mit sich des auf für ist im dem nicht ein eine als auch es an werden aus er hat dass sie nach wird bei einer um am sind noch wie einem über ich hallo danke",
                ca="de la i el que a en un per és no les amb del una els es al ha com més però va o si són hi aquest ser també gràcies", nl="de het een en van ik te dat die in je is niet op aan met als voor er maar om hem dan zou of wat mijn men dit zo door over ze zich bij ook tot", pl="i w nie na się z do to jest że o jak ale po co tak za od jego jej czy już dla są ma być", sv="och i att det som en på är av för med till den har de inte om ett han men var jag sig från vi så kan", gl="de a o que e do da en un para é con non unha os no se na por máis as dos como pero foi ao el das ten seu súa ou ser cando moi hai nos xa está eu tamén só polo ola grazas")
_COMUNES = {k: set(v.split()) for k, v in _COMUNES.items()}


def detectar(t):
    t = t[:3000]
    for k, r in (("ja", "[\u3040-\u30ff]"), ("ko", "[\uac00-\ud7af]"), ("zh", "[\u4e00-\u9fff]"), ("el", "[\u0370-\u03ff]"), ("he", "[\u0590-\u05ff]"), ("th", "[\u0e00-\u0e7f]"), ("hi", "[\u0900-\u097f]"), ("ar", "[\u0600-\u06ff]")):
        if len(re.findall(r, t)) > max(1, len(t) * .12):
            return k
    if len(re.findall("[\u0400-\u04ff]", t)) > len(t) * .2:
        return "uk" if re.search("[іїєґ]", t.lower()) else "ru"
    p = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", t.lower())
    pts = {k: sum(x in s for x in p) for k, s in _COMUNES.items()}
    for k, r, n in (("es", "[ñ¿¡]|ción\\b", 2), ("pt", "[ãõ]|ção\\b|nh", 2), ("fr", "[êèçœ]|\\b[ldj]'", 1), ("de", "[ßäü]", 2), ("it", "[ìò]|zione\\b|gli", 1), ("ca", "l·l|ny\\b|ç", 1), ("sv", "å", 3), ("pl", "[łżźćśęą]", 3), ("gl", "x[eao]|ñ", 1)):
        pts[k] += n * len(re.findall(r, t.lower())[:20])
    pts["it"] -= sum(bool(re.search("[srtm]$", x)) for x in p if x not in _COMUNES["it"] and len(x) > 2)  # casi toda palabra italiana acaba en vocal
    pts["es"] += sum(bool(re.search("(ar|er|ir|ado|ando|iendo|dad|os|as|ue..?|ie..?)$", x)) for x in p) * .4
    k = max(pts, key=pts.get)
    c = max(("es", "en"), key=pts.get)
    if k not in ("es", "en") and not instalado(k) and pts[c] >= pts[k] * .7:  # en caso de duda, lo que sí podemos traducir
        k = c
    return k if pts[k] else "es"


# ------------------------------------------------------------------ traducir
def _parte(t):
    """Una línea en frases de tamaño razonable; guarda los espacios que había entre ellas."""
    o = []
    for f in re.findall(r".+?(?:[.!?…]+[\"'»”)\]]*(?=\s+[\"'«“(\[¿¡—-]*[A-ZÁÉÍÓÚÑÜ0-9À-ÖØ-ÞА-Я])|[。！？]+[」』]?|$)\s*", t):
        while len(f) > 700:  # frases eternas: se cortan en una coma
            k = max(f.rfind(c, 200, 600) for c in (", ", "; ", ": ", " "))
            k = k + 1 if k > 0 else 600
            o.append(f[:k])
            f = f[k:]
        if f:
            o.append(f)
    return o


def glosario():
    return bus.leer_json(PALABRAS, [])


def _tramo(l, de, a, avance=None):
    """Lista de líneas de un idioma a otro con un solo modelo."""
    with _cierre:
        m = _modelo(f"{de}-{a}")
        fs, don = [], []
        for i, t in enumerate(l):
            for f in _parte(t):
                don.append((i, len(f) - len(f.lstrip()), f[len(f.rstrip()):], len(fs) if re.search(r"[^\W\d_]", f) else None, f))
                if re.search(r"[^\W\d_]", f):
                    fs.append(re.sub(r"\s+", " ", f.strip()))
        r = m.frases(fs, avance) if fs else []
    o = [""] * len(l)
    sin = a in ("ja", "zh", "zh_hant", "th")
    for i, n, fin, k, f in don:
        o[i] += f if k is None else f[:n] + r[k] + ("" if sin else fin or (" " if de in ("ja", "zh", "zh_hant") else ""))
    return [x.rstrip() if not y.endswith(" ") else x for x, y in zip(o, l)]


def lista(l, de=None, a=None, avance=None):
    """Traduce una lista de textos conservando sus saltos de línea. Entre dos idiomas que no son inglés pasa por el inglés."""
    de = de if de and de in NOMBRES else (de or "").split("-")[0] or None
    de = de if de in NOMBRES else detectar(" ".join(l))
    a = a or ("en" if de == "es" else "es")
    if de == a:
        return list(l)
    lin = [x for t in l for x in t.split("\n")]
    if "en" in (de, a):
        r = _tramo(lin, de, a, avance)
    else:
        r = _tramo(lin, de, "en", avance and (lambda f: avance(f / 2)))
        r = _tramo(r, "en", a, avance and (lambda f: avance(.5 + f / 2)))
    g = [(x["o"], x["t"]) for x in glosario() if x["de"] == de and x["a"] == a]
    for o, t in g:
        rx = re.compile(rf"(?<!\w){re.escape(o)}(?!\w)", re.I)
        q = [i for i, x in enumerate(lin) if rx.search(x)]
        if q:
            v = re.sub(r"[.!?]$", "", _tramo([o], de, a)[0]) if "en" in (de, a) else ""
            for i in q:
                if t.lower() in r[i].lower():
                    continue
                n = re.sub(rf"(?<!\w){re.escape(v)}(?!\w)", lambda m: t, r[i], flags=re.I) if v else r[i]
                if n == r[i]:  # no apareció su traducción usual: se pide otra vez con la palabra ya puesta
                    n = _tramo([rx.sub(t, lin[i])], de, a)[0] if "en" in (de, a) else r[i]
                # «dark room» cuando pediste «darkroom»
                r[i] = n if t.lower() in n.lower() else re.sub(r"(?<!\w)" + r"[\s-]?".join(map(re.escape, t.replace(" ", ""))) + r"(?!\w)", lambda m: t, n, flags=re.I)
    o, k = [], 0
    for t in l:
        n = t.count("\n") + 1
        o.append("\n".join(r[k:k + n]))
        k += n
    return o


def traducir(t, de=None, a=None, avance=None):
    return lista([t], de, a, avance)[0]


BLOQUES = ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "td", "th", "figcaption", "caption", "blockquote", "dt", "dd", "title", "summary", "div", "section", "article")


def en_arbol(raiz, de=None, a=None, avance=None, ns=""):
    """Traduce un árbol HTML en su sitio, bloque por bloque; conserva imágenes y enlaces de una sola frase."""
    b = [e for e in raiz.iter() if isinstance(e.tag, str) and e.tag.split("}")[-1] in BLOQUES and not any(isinstance(h.tag, str) and h.tag.split("}")[-1] in BLOQUES + ("ul", "ol", "table", "pre", "img", "svg", "video", "figure") for h in e.iterdescendants()) and "".join(e.itertext()).strip()]
    r = lista([re.sub(r"\s+", " ", "".join(e.itertext())).strip() for e in b], de, a, avance)
    for e, t in zip(b, r):
        h = list(e)
        if len(h) == 1 and not (e.text or "").strip() and not (h[0].tail or "").strip() and not len(h[0]):
            h[0].text = t
            continue
        for x in h:
            e.remove(x)
        e.text = t
    return raiz


def en_html(h, de=None, a=None, avance=None):
    from lxml import etree
    from lxml import html as LH
    d = LH.fragment_fromstring(h or "", create_parent="div")
    return etree.tostring(en_arbol(d, de, a, avance), encoding="unicode", method="html")


def documento(r, sal, de=None, a=None, avance=None):
    """Traduce un archivo conservando su formato: texto, Markdown, subtítulos, HTML, EPUB, Word y OpenDocument. Un PDF sale como HTML."""
    import zipfile
    from lxml import etree
    from lxml import html as LH
    e = os.path.splitext(r)[1].lower()
    if e in (".txt", ".md", ".csv", ".srt", ".vtt", ""):
        b = open(r, "rb").read()
        try:
            t = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = b.decode("cp1252", "replace")
        l = t.replace("\r\n", "\n").split("\n")
        fijo = [not x.strip() or e in (".srt", ".vtt") and bool(re.match(r"^(\d+|WEBVTT.*|[\d:.,]+\s*-->.*)\s*$", x)) for x in l]
        if e == ".txt" and sum(1 for x in l if 55 < len(x) < 85) > len(l) * .5:  # texto con renglones cortados a mano: se juntan los párrafos
            l = ["\n".join(p.split("\n")) if re.match(r"^\s*[-*\d]", p) else " ".join(p.split("\n")) for p in re.split(r"\n\s*\n", "\n".join(l))]
            l = [x for p in l for x in (p, "")]
            fijo = [not x.strip() for x in l]
        pre = [re.match(r"^(\s*(?:[#>*+-]+|\d+[.)])?\s*)", x)[1] if e == ".md" else "" for x in l]
        q = [i for i, f in enumerate(fijo) if not f]
        for i, t in zip(q, lista([l[i][len(pre[i]):] for i in q], de, a, avance)):
            l[i] = pre[i] + t
        with open(sal, "w", encoding="utf-8") as f:
            f.write("\n".join(l))
    elif e in (".html", ".htm", ".xhtml"):
        d = LH.parse(r)
        en_arbol(d.getroot(), de, a, avance)
        d.write(sal, encoding="utf-8", method="html")
    elif e == ".pdf":
        import html as H
        import pymupdf
        o = []
        for p in pymupdf.open(r):
            o += [re.sub(r"-\n(?=[a-záéíóúñ])", "", b[4]).replace("\n", " ").strip() for b in p.get_text("blocks", sort=True) if b[6] == 0]
        o = [x for x in o if x]
        if not o:
            raise ValueError("este PDF es una imagen; prueba con la pestaña Imagen")
        t = lista(o, de, a, avance)
        with open(sal, "w", encoding="utf-8") as f:
            f.write("<!doctype html><meta charset=utf-8><style>body{font:18px/1.6 serif;max-width:42em;margin:3em auto;padding:0 1em}</style>" + "\n".join(f"<p>{H.escape(x)}</p>" for x in t))
    elif e in (".epub", ".docx", ".odt"):
        with zipfile.ZipFile(r) as z, zipfile.ZipFile(sal, "w", zipfile.ZIP_DEFLATED) as s:
            ns = z.namelist()
            T = [n for n in ns if (n.lower().endswith((".xhtml", ".html", ".htm")) if e == ".epub" else re.match(r"word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml$", n) if e == ".docx" else n in ("content.xml",))]
            for n in ns:
                d = z.read(n)
                if n in T:
                    k = T.index(n)
                    av = avance and (lambda f, k=k: avance((k + f) / len(T)))
                    x = etree.fromstring(d, etree.XMLParser(recover=True, resolve_entities=False))
                    if e == ".epub":
                        en_arbol(x, de, a, av)
                    else:
                        W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                        O = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
                        ps = [p for p in x.iter(*((W + "p",) if e == ".docx" else (O + "p", O + "h")))]
                        if e == ".docx":
                            ts = [[y for y in p.iter(W + "t")] for p in ps]
                            q = [i for i, t in enumerate(ts) if "".join(y.text or "" for y in t).strip()]
                            for i, t in zip(q, lista(["".join(y.text or "" for y in ts[i]) for i in q], de, a, av)):
                                ts[i][0].text = t
                                ts[i][0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                                for y in ts[i][1:]:
                                    y.text = ""
                        else:
                            q = [p for p in ps if "".join(p.itertext()).strip() and not any(h.tag.startswith("{urn:oasis:names:tc:opendocument:xmlns:drawing") for h in p.iterdescendants() if isinstance(h.tag, str))]
                            for p, t in zip(q, lista(["".join(p.itertext()) for p in q], de, a, av)):
                                h = list(p)
                                solo = h[0] if len(h) == 1 and not (p.text or "").strip() and not (h[0].tail or "").strip() else None
                                for y in h:
                                    if y is not solo:
                                        p.remove(y)
                                if solo is not None:
                                    for y in list(solo):
                                        solo.remove(y)
                                    solo.text = t
                                else:
                                    p.text = t
                    d = etree.tostring(x, encoding="utf-8", xml_declaration=True)
                s.writestr(z.getinfo(n), d, zipfile.ZIP_STORED if n == "mimetype" else zipfile.ZIP_DEFLATED)
    else:
        raise ValueError("ese tipo de archivo todavía no")


# ------------------------------------------------------------------ texto de una imagen
OCR = {"es": "spa", "en": "eng", "fr": "fra", "pt": "por", "it": "ita", "de": "deu", "ja": "jpn", "ca": "cat", "gl": "glg", "zh": "chi_sim", "ko": "kor", "ru": "rus"}


def leer_imagen(im, lenguas=("es", "en")):
    """Lee el texto de una foto con Tesseract. Devuelve sus párrafos: [(texto, (x, y, ancho, alto))]."""
    import shutil
    import requests
    import tesserocr
    from PIL import Image, ImageOps
    base, mia = str(resource("assets", "ocr")), os.path.join(str(data_dir()), "ocr")
    ls = [OCR[k] for k in lenguas if k in OCR] or ["spa", "eng"]
    d = base
    if any(not os.path.exists(os.path.join(base, l + ".traineddata")) for l in ls):
        os.makedirs(mia, exist_ok=True)
        for l in ls:
            f = os.path.join(mia, l + ".traineddata")
            if os.path.exists(f):
                continue
            if os.path.exists(os.path.join(base, l + ".traineddata")):
                shutil.copy(os.path.join(base, l + ".traineddata"), f)
            else:
                r = requests.get(f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/{l}.traineddata", timeout=60)
                r.raise_for_status()
                with open(f, "wb") as s:
                    s.write(r.content)
        d = mia
    g = ImageOps.grayscale(im.convert("RGB"))
    k = max(1, 1600 / max(g.size)) if max(g.size) < 1600 else min(1, 3200 / max(g.size))
    if k != 1:
        g = g.resize((round(g.width * k), round(g.height * k)), Image.LANCZOS)
    g = ImageOps.autocontrast(g, 1)
    o = []
    with tesserocr.PyTessBaseAPI(path=d, lang="+".join(ls), psm=tesserocr.PSM.AUTO) as a:
        a.SetImage(g)
        for _, c, _, _ in a.GetComponentImages(tesserocr.RIL.PARA, True) or []:
            a.SetRectangle(c["x"], c["y"], c["w"], c["h"])
            t = re.sub(r"-\n(?=\w)", "", a.GetUTF8Text()).strip()
            if t and a.MeanTextConf() > 35:
                o.append((re.sub(r"(?<!\n)\n(?!\n)", " ", t), tuple(c[x] / k for x in "xywh")))
    return o
