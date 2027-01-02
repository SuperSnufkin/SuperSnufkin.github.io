"""Cliente de la API de Mastodon (y de lo que la habla: Pleroma, GoToSocial…), pequeño y sin dependencias raras."""
import html
import http.server
import mimetypes
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlencode, urlparse

import requests

PERMISOS = "read write follow"
NOMBRE, WEB = "PachiMicroOS", "https://supersnufkin.github.io/"


class Fallo(Exception):
    pass


def servidor(t):
    """«@yo@mastodon.social», «mastodon.social» o la dirección completa -> https://mastodon.social"""
    t = t.strip().rstrip("/")
    if "://" in t:
        p = urlparse(t)
        return f"{p.scheme}://{p.netloc}"
    t = t.split("@")[-1].split("/")[0]
    return f"https://{t}" if "." in t or t.startswith("localhost") else ""


class Api:
    def __init__(self, url, token=None):
        self.url, self.s = url.rstrip("/"), requests.Session()
        self.s.headers["User-Agent"] = f"{NOMBRE}/4.0"
        if token:
            self.s.headers["Authorization"] = f"Bearer {token}"

    def __call__(self, m, ruta, tope=20, **k):
        try:
            r = self.s.request(m, self.url + ruta, timeout=tope, **k)
        except requests.RequestException:
            raise Fallo("No hay conexión con " + urlparse(self.url).netloc) from None
        if not r.ok:
            try:
                e = r.json().get("error_description") or r.json().get("error")
            except ValueError:
                e = ""
            raise Fallo({401: "La sesión ya no es válida; vuelve a entrar", 404: "No existe o ya se borró", 429: "El servidor pide esperar un momento"}.get(r.status_code) or str(e or f"Error {r.status_code}")[:200])
        self.sig = (r.links.get("next") or {}).get("url")
        return r.json() if r.content else {}

    def get(self, ruta, **p):
        return self("GET", ruta, params=p)

    def post(self, ruta, **d):
        return self("POST", ruta, json=d)

    def pagina(self, ruta, sig=None, **p):
        """(lista, enlace a la siguiente página)"""
        r = self("GET", sig[len(self.url):]) if sig and sig.startswith(self.url) else self("GET", ruta, params=p)
        return r, self.sig

    def subir(self, ruta, texto=""):
        with open(ruta, "rb") as f:
            m = self("POST", "/api/v2/media", 300, files={"file": (os.path.basename(ruta), f, mimetypes.guess_type(ruta)[0] or "application/octet-stream")}, data={"description": texto})
        import time
        for _ in range(60):  # los videos se procesan allá
            if m.get("url"):
                break
            time.sleep(1)
            m = self("GET", f"/api/v1/media/{m['id']}")
        return m["id"]


class Entrada:
    """Inicio de sesión con tu navegador: el servidor regresa el permiso a un puerto de este equipo."""

    def __init__(self, url, listo):
        self.url, self.estado = url, secrets.token_urlsafe(16)
        yo = self

        class M(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                q = parse_qs(urlparse(self.path).query)
                ok = q.get("state", [""])[0] == yo.estado and "code" in q
                self.send_response(200 if ok else 400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(f"<!doctype html><meta charset=utf-8><body style='background:#04090a;color:#dff5e6;font:18px system-ui;display:grid;place-items:center;height:90vh'><p>{'Listo. Ya puedes volver a PachiMicroOS.' if ok else 'No se dio permiso.'}".encode())
                if ok or "error" in q:
                    threading.Thread(target=yo.srv.shutdown, daemon=True).start()
                    listo(q["code"][0] if ok else None)

            def log_message(self, *a):
                pass
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), M)
        self.vuelta = f"http://127.0.0.1:{self.srv.server_port}/"
        self.app = Api(url).post("/api/v1/apps", client_name=NOMBRE, redirect_uris=self.vuelta, scopes=PERMISOS, website=WEB)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def enlace(self):
        return f"{self.url}/oauth/authorize?" + urlencode(dict(client_id=self.app["client_id"], redirect_uri=self.vuelta, response_type="code", scope=PERMISOS, state=self.estado))

    def token(self, codigo):
        return Api(self.url).post("/oauth/token", client_id=self.app["client_id"], client_secret=self.app["client_secret"], redirect_uri=self.vuelta, grant_type="authorization_code", code=codigo, scope=PERMISOS)["access_token"]

    def cerrar(self):
        threading.Thread(target=self.srv.shutdown, daemon=True).start()


# ------------------------------------------------------------------ presentación
def fecha(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone()


def hace(t):
    d = fecha(t)
    s = (datetime.now(timezone.utc) - d).total_seconds()
    if s < 60:
        return "ahora"
    for n, u in ((3600, 60), (86400, 3600), (604800, 86400)):
        if s < n:
            return f"{int(s // u)} {({60: 'min', 3600: 'h', 86400: 'd'})[u]}"
    return f"{d.day} {'ene feb mar abr may jun jul ago sep oct nov dic'.split()[d.month - 1]}" + (f" {d.year}" if d.year != datetime.now().year else "")


def falta(t):
    s = (fecha(t) - datetime.now(timezone.utc)).total_seconds()
    for n, u in ((86400, "día"), (3600, "hora"), (60, "minuto")):
        if s >= n:
            k = int(s // n)
            return f"queda{'n' if k > 1 else ''} {k} {u}{'s' if k > 1 else ''}"
    return "a punto de cerrar"


def mil(n):
    return str(n) if n < 1000 else f"{n / 1000:.1f} k".replace(".0", "") if n < 1e6 else f"{n / 1e6:.1f} M".replace(".0", "")


def texto(h):
    h = re.sub(r"<br\s*/?>|</p>\s*<p[^>]*>", lambda m: "\n" if "br" in m[0] else "\n\n", h or "")
    return html.unescape(re.sub("<[^>]+>", "", h)).strip()


def rico(h, color, emojis=(), caras=None):
    """Lo que llega del servidor -> HTML sencillo para una etiqueta. Solo pasan párrafos, saltos, listas, énfasis y enlaces."""
    h = re.sub(r'<span class="invisible">.*?</span>', "", h or "", flags=re.S)
    h = re.sub(r'<span class="ellipsis">(.*?)</span>', r"\1…", h, flags=re.S)
    o = []
    for p in re.split(r"(<[^>]+>)", h):
        if not p.startswith("<"):
            o.append(html.escape(html.unescape(p), quote=False))
            continue
        m = re.match(r"<(/?)(p|br|a|em|i|strong|b|del|s|code|pre|blockquote|ul|ol|li|u)\b", p, re.I)
        if not m:
            continue
        t = m[2].lower()
        if t == "a" and not m[1]:
            u = re.search(r'href="([^"]*)"', p)
            u = html.unescape(u[1]) if u else ""
            o.append(f'<a href="{html.escape(u)}" style="color:{color};text-decoration:none">' if u.startswith(("http://", "https://")) else "<a>")
        else:
            o.append(f"<{m[1]}{t}>")
    r = re.sub(r"</p>\s*<p>", "<br><br>", "".join(o).strip())
    r = re.sub(r"^<p>|</p>$", "", r)
    for e in emojis:
        f = caras and caras(e)
        if f:
            r = r.replace(f":{e['shortcode']}:", f'<img src="{f}" width="18" height="18">')
    return r


def largo(t, url=23):
    """Cuenta como Mastodon: cada enlace 23, y de @yo@servidor solo @yo."""
    return len(re.sub(r"(@\w+)@[\w.-]+\w", r"\1", re.sub(r"https?://\S+", "x" * url, t)))
