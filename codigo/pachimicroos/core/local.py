"""Páginas que viven dentro de PachiMicroOS (PachiBand, PachiCode): un servidor que solo responde a esta computadora."""
import mimetypes
import os
import secrets
import shutil
import threading
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from core.paths import data_dir, resource

PUERTOS = (47413, 47414, 47415, 0)
_s = None
CLAVE = secrets.token_urlsafe(18)  # solo las páginas que abre PachiMicroOS la conocen
SERVICIOS = {}  # nombre → función(metodo, ruta, bytes) que responde bytes, str, None o una ruta (Path)
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("text/javascript", ".js")


class _Sirve(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(resource("assets", "web")), **k)

    def log_message(self, *a):
        pass

    def list_directory(self, ruta):
        self.send_error(404)

    def end_headers(self):
        # Godot usa hilos y los navegadores solo los dan con estas dos cabeceras
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self):
        if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
            return self.send_error(403)
        if self.path.startswith("/_/"):
            return self._servicio()
        letras = self.path.startswith("/_f/")  # las letras de la suite
        self.directory = str(resource("assets", "fonts" if letras else "web"))  # la conexión se reutiliza
        if letras:
            self.path = self.path[3:]
        super().do_GET()

    def _servicio(self):
        """Lo que una página propia le pide al programa: guardar, leer, exportar."""
        from pathlib import Path
        from urllib.parse import unquote
        n = int(self.headers.get("Content-Length") or 0)
        datos = self.rfile.read(n) if n else b""
        _, _, nombre, *r = unquote(self.path.split("?")[0]).split("/", 3)
        f = SERVICIOS.get(nombre)
        if not f or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost") or not secrets.compare_digest(self.headers.get("X-Pachi", ""), CLAVE):
            return self.send_error(403)
        try:
            a, tipo = f(self.command, r[0] if r else "", datos), "application/octet-stream"
            ok = 200
        except FileNotFoundError:
            a, ok = "no existe", 404
        except Exception as e:
            a, ok = str(e) or type(e).__name__, 500
        if isinstance(a, str):
            a, tipo = a.encode(), "text/plain; charset=utf-8"
        largo = a.stat().st_size if isinstance(a, Path) else len(a or b"")
        self.send_response(ok)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(largo))
        self.end_headers()
        if isinstance(a, Path):
            with open(a, "rb") as x:
                shutil.copyfileobj(x, self.wfile)
        elif a:
            self.wfile.write(a)

    do_PUT = do_POST = do_DELETE = _servicio


class _Casa(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *a):
        pass  # una página que se cierra a media descarga no es un error


def base():
    """http://127.0.0.1:puerto — siempre el mismo puerto si está libre, para no perder lo guardado en la página."""
    global _s
    if _s is None:
        for p in PUERTOS:
            try:
                _s = _Casa(("127.0.0.1", p), _Sirve)
                break
            except OSError:
                continue
        threading.Thread(target=_s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{_s.server_address[1]}"


@lru_cache(1)
def perfil():
    from PySide6.QtWebEngineCore import QWebEngineProfile
    from PySide6.QtWidgets import QApplication
    p = QWebEngineProfile("pachi-local", QApplication.instance())
    d = os.path.join(str(data_dir()), "web-local")
    p.setPersistentStoragePath(d)
    p.setCachePath(os.path.join(d, "cache"))
    p.setHttpCacheType(QWebEngineProfile.NoCache)
    return p


def vista(ruta, fuera=None):
    """QWebEngineView con una página propia. Los enlaces que salen de aquí van a fuera(url)."""
    from PySide6.QtCore import QUrl, Qt
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    casa = base()

    class Pagina(QWebEnginePage):
        def acceptNavigationRequest(self, u, tipo, principal):
            if u.toString().startswith(casa) or u.scheme() in ("blob", "data", "about"):
                return True
            if principal and fuera and u.scheme() in ("http", "https"):
                fuera(u.toString())
            return False

        def createWindow(self, t):
            p = QWebEnginePage(self.profile(), self)
            p.urlChanged.connect(lambda u: (fuera(u.toString()) if fuera and u.scheme() in ("http", "https") and not u.toString().startswith(casa) else None, p.deleteLater()))
            return p

        def javaScriptConsoleMessage(self, n, t, l, f):
            if os.environ.get("PACHI_JS") and (n != self.JavaScriptConsoleMessageLevel.InfoMessageLevel or t.startswith("PRU")):
                print("JS", t[:400], os.path.basename(f), l)
    v = QWebEngineView()
    p = Pagina(perfil(), v)
    v.setPage(p)
    p.setBackgroundColor(Qt.black)
    s = p.settings()
    for k, x in ((QWebEngineSettings.PlaybackRequiresUserGesture, False), (QWebEngineSettings.FullScreenSupportEnabled, True), (QWebEngineSettings.ScrollAnimatorEnabled, False), (QWebEngineSettings.JavascriptCanAccessClipboard, True)):
        s.setAttribute(k, x)
    p.permissionRequested.connect(lambda q: q.grant() if q.origin().toString().startswith(casa) else q.deny())
    v.setUrl(QUrl(f"{casa}/{ruta}"))
    return v
