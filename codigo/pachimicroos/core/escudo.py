"""Bloqueo de anuncios y rastreadores con las listas EasyList, EasyPrivacy y StevenBlack (incluidas, sin conexión)."""
import json
import lzma
from functools import lru_cache

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtWebEngineCore import QWebEngineUrlRequestInfo, QWebEngineUrlRequestInterceptor

from core.paths import resource

_cache = {}


def lista(n):
    if n not in _cache:
        try:
            with lzma.open(resource("assets", "listas", n + ".xz"), "rt", encoding="utf-8") as f:
                _cache[n] = frozenset(f.read().split("\n"))
        except OSError:
            _cache[n] = frozenset()
    return _cache[n]


@lru_cache(20000)
def _en(host, n):
    s, p = lista(n), host.split(".")
    return any(".".join(p[k:]) in s for k in range(len(p) - 1))


def local(host):
    return host in ("localhost", "") or host.endswith((".local", ".lan", ".home")) or host.replace(".", "").isdigit() or ":" in host


def base(host):
    """Dominio del sitio, para saber si algo viene de un tercero."""
    p = host.split(".")
    return ".".join(p[-3:] if len(p) > 2 and len(p[-1]) == 2 and len(p[-2]) <= 3 else p[-2:])


class Escudo(QWebEngineUrlRequestInterceptor):
    class _S(QObject):
        bloqueo = Signal(str, str)  # sitio de la página, lo bloqueado

    def __init__(self, op, padre=None):
        super().__init__(padre)
        self.op, self.s = op, self._S()
        self.sin_cifrar = set()  # sitios donde aceptaste http en esta sesión

    def interceptRequest(self, i):
        u = i.requestUrl()
        h, o = u.host(), self.op
        i.setHttpHeader(b"DNT", b"1")
        i.setHttpHeader(b"Sec-GPC", b"1")
        principal = i.resourceType() == QWebEngineUrlRequestInfo.ResourceTypeMainFrame
        if principal:
            if o["https"] and u.scheme() == "http" and not local(h) and h not in self.sin_cifrar and u.port() in (-1, 80):
                n = QUrl(u)
                n.setScheme("https")
                n.setPort(-1)
                i.redirect(n)
            return
        if u.scheme() not in ("http", "https", "ws", "wss"):
            return
        p = i.firstPartyUrl().host()
        if p in o["sin"] or not p or base(p) == base(h):
            return
        if o["anuncios"] and _en(h, "anuncios") or o["rastreo"] and _en(h, "rastreo"):
            i.block(True)
            self.s.bloqueo.emit(p, h)


def ocultar(sin):
    """Guion que esconde los huecos de anuncios; no corre en los sitios donde apagaste el escudo."""
    s = sorted(lista("ocultar") - {""})
    css = "".join(",".join(s[k:k + 200]) + "{display:none!important}" for k in range(0, len(s), 200))
    return f"if(!{json.dumps(sorted(sin))}.includes(location.hostname)){{try{{const h=new CSSStyleSheet();h.replaceSync({json.dumps(css)});document.adoptedStyleSheets=[...document.adoptedStyleSheets,h]}}catch(e){{}}}}"
