"""Intermediario local para radios: reproduce, lee el título de la canción y graba sin volver a comprimir.

El reproductor pide el audio a 127.0.0.1; aquí se descarga de la estación, se separan los títulos (ICY o
comentarios de Ogg) y se entrega limpio. Así hay una sola conexión con la estación.
"""
import os
import re
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urljoin

import requests
from PySide6.QtCore import QObject, Signal

AG = {"User-Agent": "PachiMicroOS/4.0", "Icy-MetaData": "1"}


def resolver(url):
    """Sigue listas .pls y .m3u hasta la dirección del audio. Devuelve (url, es_hls)."""
    for _ in range(3):
        b = url.split("?")[0].lower()
        if not b.endswith((".pls", ".m3u", ".m3u8", ".asx")):
            return url, False
        t = requests.get(url, headers={"User-Agent": AG["User-Agent"]}, timeout=10).text
        if "#EXT-X-" in t:
            return url, True
        m = re.search(r"^(?:File\d+=)?\s*(https?://\S+)", t, re.M | re.I) or re.search(r'href="(https?://[^"]+)"', t, re.I)
        if not m:
            r = [l for l in t.splitlines() if l.strip() and not l.startswith(("#", "["))]
            if not r:
                raise OSError("la lista está vacía")
            url = urljoin(url, r[0].strip())
        else:
            url = m[1]
    return url, False


class _Ogg:
    """Separa páginas Ogg para leer los comentarios y guardar el encabezado de cada canción."""

    def __init__(self):
        self.b, self.cab, self.en_cab = bytearray(), b"", False

    def meter(self, d):
        """Devuelve (páginas completas, título o None)."""
        self.b += d
        sal, tit = [], None
        while True:
            i = self.b.find(b"OggS")
            if i < 0:
                del self.b[:-3]
                break
            if i:
                del self.b[:i]
            if len(self.b) < 27 or len(self.b) < 27 + self.b[26]:
                break
            n = 27 + self.b[26]
            n += sum(self.b[27:n])
            if len(self.b) < n:
                break
            p = bytes(self.b[:n])
            del self.b[:n]
            if p[5] & 2:
                self.cab, self.en_cab = b"", True
            gran = int.from_bytes(p[6:14], "little", signed=True)
            if self.en_cab:
                if gran > 0:
                    self.en_cab = False
                else:
                    self.cab += p
                    tit = self._titulo(p) or tit
            sal.append(p)
        return sal, tit

    @staticmethod
    def _titulo(p):
        i = p.find(b"\x03vorbis")
        i = i + 7 if i >= 0 else p.find(b"OpusTags") + 8 if b"OpusTags" in p else -1
        if i < 0:
            return None
        try:
            i += 4 + int.from_bytes(p[i:i + 4], "little")
            n = int.from_bytes(p[i:i + 4], "little")
            i += 4
            d = {}
            for _ in range(min(n, 40)):
                k = int.from_bytes(p[i:i + 4], "little")
                a, _, v = p[i + 4:i + 4 + k].decode("utf-8", "replace").partition("=")
                d[a.lower()] = v
                i += 4 + k
            return " - ".join(x for x in (d.get("artist"), d.get("title")) if x) or None
        except (IndexError, ValueError):
            return None


class Emisora(QObject):
    titulo = Signal(str)
    info = Signal(dict)
    fallo = Signal(str)

    def __init__(self):
        super().__init__()
        self.url, self.clave, self.arch, self.grab_n, self.ogg, self.tipo = None, secrets.token_urlsafe(12), None, 0, None, ""
        self.cierre, self.turno = threading.Lock(), 0
        em = self

        class M(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path.split("?")[0] != f"/{em.clave}":
                    return self.send_error(404)
                em._pasar(self)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), M)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def preparar(self, url):
        """Devuelve la dirección local que debe abrir el reproductor."""
        self.turno += 1
        self.url = url
        return f"http://127.0.0.1:{self.srv.server_port}/{self.clave}?{self.turno}"

    def parar(self):
        self.turno += 1
        self.dejar_de_grabar()

    def _pasar(self, h):
        yo, intentos, mandado = self.turno, 0, False
        while yo == self.turno and intentos < 4:
            try:
                with requests.get(self.url, headers=AG, stream=True, timeout=(8, 12)) as r:
                    r.raise_for_status()
                    self.tipo = r.headers.get("Content-Type", "audio/mpeg").split(";")[0]
                    self.ogg = _Ogg() if "ogg" in self.tipo or "opus" in self.tipo else None
                    self.info.emit({"nombre": r.headers.get("icy-name", ""), "kbps": r.headers.get("icy-br", "").split(",")[0], "genero": r.headers.get("icy-genre", ""), "tipo": self.tipo})
                    if not mandado:
                        h.send_response(200)
                        h.send_header("Content-Type", self.tipo)
                        h.end_headers()
                        mandado = True
                    intentos = 0
                    self._copiar(r, h, yo)
            except (BrokenPipeError, ConnectionResetError, socket.timeout):
                return  # el reproductor cerró
            except requests.RequestException as e:
                intentos += 1
                if intentos >= 4 or not mandado and intentos >= 2:
                    self.fallo.emit(self._claro(e))
                    return
                time.sleep(intentos)

    @staticmethod
    def _claro(e):
        r = getattr(e, "response", None)
        if r is not None:
            return f"la estación respondió con el error {r.status_code}"
        return "la estación no contesta" if isinstance(e, requests.Timeout) else "no hay conexión con la estación"

    def _copiar(self, r, h, yo):
        cada = int(r.headers.get("icy-metaint") or 0)
        f, falta, ult = r.raw, cada, None
        while yo == self.turno:
            d = f.read(min(4096, falta) if cada else 4096)
            if not d:
                raise requests.ConnectionError("se cortó")
            if self.ogg:
                pags, t = self.ogg.meter(d)
                if t:
                    self.titulo.emit(t)
                d = b"".join(pags)
            h.wfile.write(d)
            with self.cierre:
                if self.arch:
                    self.arch.write(d)
                    self.grab_n += len(d)
            if cada:
                falta -= len(d)
                if falta <= 0:
                    falta = cada
                    n = f.read(1)
                    n = n[0] * 16 if n else 0
                    if n:
                        b = f.read(n).rstrip(b"\0")
                        try:
                            b = b.decode("utf-8")
                        except UnicodeDecodeError:
                            b = b.decode("latin-1")
                        m = re.search(r"StreamTitle='(.*?)';", b + ";")
                        if m and m[1].strip() and m[1] != ult:
                            ult = m[1]
                            self.titulo.emit(ult.strip())

    # ------------------------------------------------------------ grabar
    def extension(self):
        t = self.tipo
        return "ogg" if "ogg" in t else "opus" if "opus" in t else "aac" if "aac" in t else "flac" if "flac" in t else "mp3"

    def grabar(self, ruta):
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with self.cierre:
            self.arch, self.grab_n = open(ruta, "wb"), 0
            if self.ogg and self.ogg.cab:
                self.arch.write(self.ogg.cab)

    def dejar_de_grabar(self):
        with self.cierre:
            a, self.arch = self.arch, None
        if a:
            a.close()
        return a.name if a else None

    def cerrar(self):
        self.parar()
        self.srv.shutdown()
        self.srv.server_close()
