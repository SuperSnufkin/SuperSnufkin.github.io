"""Puente con el teléfono: un servidor en tu propia red wifi. Nada pasa por internet.

Cada teléfono se une con una llave de un solo uso (el código QR) y recibe la suya. El navegador del teléfono
usa http; la app Puente Pachi usa un canal cifrado y comprueba el certificado de esta computadora.
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import threading
import time
from base64 import urlsafe_b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from PySide6.QtCore import QObject, Signal

from core import settings, theme
from core.bus import guardar_json, leer_json
from core.paths import data_dir, resource

PUERTO, SEGURO = 5077, 5078
CARPETA = data_dir() / "puente"
ARCHIVO = CARPETA / "puente.json"
TEXTO_MAX = 1_000_000


class _Senal(QObject):
    cambio = Signal()           # lista, teléfonos o llave
    avance = Signal(str, int, int)  # nombre, llevado, total
    llego = Signal(str, str)    # "archivo" | "texto", ruta o texto


def _resumen(x):
    return hashlib.sha256(x.encode()).hexdigest()


def destino():
    """Carpeta donde caen los archivos del teléfono."""
    d = settings.get("puente_carpeta")
    if not d:
        from PySide6.QtCore import QStandardPaths
        d = os.path.join(QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or str(Path.home()), "Puente")
    os.makedirs(d, exist_ok=True)
    return d


def direcciones():
    """IPv4 de la red de casa, primero la que usa la computadora para salir."""
    import ipaddress

    import psutil
    buena = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # no manda nada: solo pregunta por dónde saldría
            buena = s.getsockname()[0]
    except OSError:
        pass
    est, r = psutil.net_if_stats(), []
    for n, ds in psutil.net_if_addrs().items():
        if not est.get(n) or not est[n].isup or re.match(r"lo|docker|br-|veth|virbr|vmnet|vboxnet|tun|tap|wg|lxc|podman", n):
            continue
        for d in ds:
            if d.family == socket.AF_INET and not ipaddress.ip_address(d.address).is_loopback:
                r.append((d.address, d.netmask, n))
    return sorted(r, key=lambda x: x[0] != buena)


def nombre_libre(d, n):
    n = re.sub(r"[\x00-\x1f/\\]", "_", os.path.basename(n.replace("\\", "/"))).strip().lstrip(".") or "archivo"
    while len(n.encode()) > 200:
        a, e = os.path.splitext(n)
        n = a[:-1] + e if a else n[:-1]
    a, e = os.path.splitext(n)
    i, r = 2, os.path.join(d, n)
    while os.path.lexists(r) or os.path.lexists(r + ".parte"):
        r = os.path.join(d, f"{a} ({i}){e}")
        i += 1
    return r


class _Atiende(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "Puente", ""
    timeout = 60

    def log_message(self, *a):
        pass

    # ---- respuestas
    def _di(self, cod, x=b"", tipo="application/json; charset=utf-8", **cab):
        if isinstance(x, (dict, list)):
            x = json.dumps(x, ensure_ascii=False).encode()
        elif isinstance(x, str):
            x = x.encode()
        self.send_response(cod)
        self._cabs(tipo, len(x))
        for k, v in cab.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(x)

    def _cabs(self, tipo, n):
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(n))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def _no(self, cod, t):
        self.close_connection = True  # puede quedar cuerpo sin leer
        self._di(cod, {"error": t}, Connection="close")

    def _cuerpo(self, tope):
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 <= n <= tope:
            raise ValueError("demasiado grande")
        return json.loads(self.rfile.read(n) or b"{}")

    def _quien(self):
        """El teléfono que pregunta, o None."""
        t = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not t:
            m = re.search(r"(?:^|;\s*)pachi=([\w-]+)", self.headers.get("Cookie", ""))
            t = m.group(1) if m else ""
        return puente.reconoce(t) if t else None

    # ---- entradas
    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionError, TimeoutError, ssl.SSLError, socket.timeout):
            self.close_connection = True

    def _va(self):
        if not puente.activo:
            return self._no(503, "El Puente está apagado en la computadora.")
        # solo por dirección IP: así una página de internet no puede hacerse pasar por esta (DNS rebinding)
        if not re.fullmatch(r"(\d{1,3}\.){3}\d{1,3}(:\d+)?", self.headers.get("Host", "")):
            return self._no(403, "dirección no válida")
        u = urlsplit(self.path)
        p, q = unquote(u.path), parse_qs(u.query)
        if self.command in ("GET", "HEAD"):
            if p in ("/", "/index.html"):
                return self._di(200, (resource("assets", "puente") / "index.html").read_bytes(), "text/html; charset=utf-8",
                                Content_Security_Policy="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src 'self'; img-src 'self' data:; connect-src 'self'; manifest-src 'self'; form-action 'none'; frame-ancestors 'none'")
            if p == "/letra.woff2":
                return self._di(200, (resource("assets", "puente") / "jetbrains.woff2").read_bytes(), "font/woff2")
            if p == "/icono.png":
                return self._di(200, (resource("assets", "puente") / "icono.png").read_bytes(), "image/png")
            if p == "/puente-pachi.apk" and APK.exists():
                return self._archivo(APK, "puente-pachi.apk", "application/vnd.android.package-archive")
        if not p.startswith("/p/"):
            return self._no(404, "no existe")
        if self.command != "GET" and self.headers.get("X-Pachi") != "1":
            return self._no(403, "falta una cabecera")
        p = p[3:]
        if p == "unir" and self.command == "POST":
            return self._unir()
        t = self._quien()
        if not t:
            return self._no(401, "Este teléfono ya no está unido. Vuelve a leer el código.")
        a, _, b = p.partition("/")
        f = {("GET", "estado"): self._estado, ("PUT", "sube"): self._sube, ("POST", "texto"): self._texto, ("GET", "baja"): self._baja, ("DELETE", "lista"): self._quita, ("POST", "salir"): self._salir}.get((self.command, a))
        return f(t, b, q) if f else self._no(404, "no existe")

    def _segura(self):
        try:
            self._va()
        except (ConnectionError, TimeoutError, ssl.SSLError):
            self.close_connection = True
        except (ValueError, KeyError, AttributeError, TypeError) as e:
            self._no(400, str(e) or "petición no válida")
        except OSError as e:
            self._no(507 if e.errno == 28 else 500, "No queda espacio en la computadora." if e.errno == 28 else e.strerror or "error")

    do_GET = do_HEAD = do_PUT = do_POST = do_DELETE = _segura

    def _unir(self):
        d = self._cuerpo(4000)
        r = puente.une(str(d.get("clave", "")), str(d.get("nombre", "")), isinstance(self.connection, ssl.SSLSocket))
        if not r:
            time.sleep(.6)
            return self._no(403, "Ese código ya se usó o no es correcto. Lee el que muestra ahora la computadora.")
        ll, t = r
        self._di(200, {"llave": ll, "id": t["id"], "equipo": EQUIPO}, Set_Cookie=f"pachi={ll}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Strict")

    def _estado(self, t, _, q):
        v = int(q.get("v", ["-1"])[0])
        puente.espera(v, 25, t["id"])
        if not puente.reconoce_id(t["id"]):
            return self._no(401, "La computadora desunió este teléfono.")
        self._di(200, puente.para(t["id"]))

    def _sube(self, t, _, q):
        largo = self.headers.get("Content-Length")
        if largo is None:
            return self._no(411, "falta el tamaño")
        n, d = int(largo), destino()
        if n < 0 or n > shutil.disk_usage(d).free - 50_000_000:
            return self._no(507, "No queda espacio en la computadora.")
        with _candado:
            fin = nombre_libre(d, q.get("nombre", ["archivo"])[0])
            x = open(fin + ".parte", "xb")
        ok, quedan, ult = False, n, 0
        try:
            with x:
                while quedan:
                    b = self.rfile.read(min(quedan, 1 << 18))
                    if not b:
                        raise ConnectionError
                    x.write(b)
                    quedan -= len(b)
                    if time.monotonic() - ult > .15:
                        ult = time.monotonic()
                        puente.s.avance.emit(os.path.basename(fin), n - quedan, n)
            os.replace(fin + ".parte", fin)
            ok = True
        finally:
            puente.s.avance.emit("", 0, 0)
            if not ok:
                try:
                    os.remove(fin + ".parte")
                except OSError:
                    pass
        puente.anota("archivo", fin, t["nombre"])
        self._di(200, {"nombre": os.path.basename(fin)})

    def _texto(self, t, _, q):
        x = str(self._cuerpo(TEXTO_MAX * 4).get("texto", ""))[:TEXTO_MAX].strip()
        if x:
            puente.anota("texto", x, t["nombre"])
        self._di(200, {})

    def _baja(self, t, i, q):
        x = puente.cosa(i, t["id"])
        if not x or x["que"] != "archivo" or not os.path.isfile(x["ruta"]):
            return self._no(404, "Ese archivo ya no está en la computadora.")
        import mimetypes
        self._archivo(Path(x["ruta"]), x["nombre"], mimetypes.guess_type(x["nombre"])[0] or "application/octet-stream", lambda: puente.entregado(i, t["id"]))

    def _archivo(self, r, nombre, tipo, al_final=None):
        with open(r, "rb") as f:
            n = os.fstat(f.fileno()).st_size
            a, b = 0, n
            m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))  # para seguir una descarga cortada
            if m and int(m[1]) < n:
                a, b = int(m[1]), min(int(m[2]) + 1, n) if m[2] else n
                if b <= a:
                    return self._no(416, "rango no válido")
            self.send_response(206 if m and (a or b < n) else 200)
            self._cabs(tipo, b - a)
            self.send_header("Accept-Ranges", "bytes")
            if m and (a or b < n):
                self.send_header("Content-Range", f"bytes {a}-{b - 1}/{n}")
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(nombre)}")
            self.end_headers()
            if self.command == "HEAD":
                return
            f.seek(a)
            q = b - a
            while q:
                x = f.read(min(q, 1 << 18))
                if not x:
                    self.close_connection = True
                    return
                self.wfile.write(x)
                q -= len(x)
        if al_final and b == n:
            al_final()

    def _quita(self, t, i, q):
        puente.quita(i, t["id"])
        self._di(200, {})

    def _salir(self, t, _, q):
        puente.desune(t["id"])
        self._di(200, {}, Set_Cookie="pachi=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")


class _Casa(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    tls = None

    def finish_request(self, pet, dire):  # ya en su propio hilo: un saludo TLS lento no frena a los demás
        if self.tls:
            pet.settimeout(15)
            try:
                pet = self.tls.wrap_socket(pet, server_side=True)
            except (OSError, ssl.SSLError):
                return
        self.RequestHandlerClass(pet, dire, self)
        if self.tls:
            try:
                pet.unwrap()
            except (OSError, ssl.SSLError, ValueError):
                pass
            pet.close()

    def handle_error(self, *a):
        pass


_candado = threading.Lock()
EQUIPO = socket.gethostname().split(".")[0] or "computadora"
APK = resource("assets", "puente") / "puente-pachi.apk"


class Puente:
    def __init__(self):
        self.s = _Senal()
        self.c = threading.Condition(threading.RLock())
        self.v = 1
        self.casas, self.udp, self.error = [], None, ""
        self.viendo = {}  # id → (última vez, conexiones esperando)
        self.fallos = 0
        d = leer_json(ARCHIVO, {})
        self.tels = d.get("telefonos", [])
        self.lista = []  # lo que espera al teléfono: solo mientras PachiMicroOS está abierto
        self.hist = d.get("recibido", [])
        self.huella = ""
        self.nueva_clave()

    # ---- encender
    @property
    def activo(self):
        return bool(self.casas)

    def enciende(self):
        if self.casas:
            return True
        CARPETA.mkdir(parents=True, exist_ok=True)
        try:
            tls = self._certificado()
            for p, t in ((PUERTO, None), (SEGURO, tls)):
                c = _Casa(("0.0.0.0", p), _Atiende)
                c.tls = t
                self.casas.append(c)
                threading.Thread(target=c.serve_forever, daemon=True).start()
            self.error = ""
        except OSError as e:
            self.apaga()
            self.error = "Otro programa usa los puertos 5077 o 5078 de la computadora. ¿Hay otro PachiMicroOS abierto?" if e.errno == 98 else str(e)
            return False
        threading.Thread(target=self._escucha, daemon=True).start()
        self.toca()
        return True

    def apaga(self):
        cs, self.casas = self.casas, []
        for c in cs:
            threading.Thread(target=lambda c=c: (c.shutdown(), c.server_close()), daemon=True).start()
        if self.udp:
            self.udp.close()
            self.udp = None
        self.toca()

    def _certificado(self):
        c, k = CARPETA / "cert.pem", CARPETA / "llave.pem"
        if not (c.exists() and k.exists()):
            import datetime as dt

            from cryptography import x509
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import ec
            ll = ec.generate_private_key(ec.SECP256R1())
            n = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Puente Pachi")])
            h = dt.datetime.now(dt.timezone.utc)
            x = x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(ll.public_key()).serial_number(x509.random_serial_number()).not_valid_before(h - dt.timedelta(days=2)).not_valid_after(h + dt.timedelta(days=7300)).sign(ll, hashes.SHA256())
            with open(os.open(k, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
                f.write(ll.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            c.write_bytes(x.public_bytes(serialization.Encoding.PEM))
        der = ssl.PEM_cert_to_DER_cert(c.read_text())
        self.huella = urlsafe_b64encode(hashlib.sha256(der).digest()).decode().rstrip("=")
        t = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        t.minimum_version = ssl.TLSVersion.TLSv1_2
        t.load_cert_chain(c, k)
        return t

    def _escucha(self):
        """Cuando la dirección de la computadora cambia, la app pregunta en la red y esto responde."""
        try:
            self.udp = s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.bind(("0.0.0.0", PUERTO))
            while True:
                m, d = s.recvfrom(200)
                if m.decode("ascii", "ignore") == "pachi?" + self.huella[:16]:
                    s.sendto(b"pachi!" + self.huella[:16].encode(), d)
        except OSError:
            pass

    # ---- unir teléfonos
    def nueva_clave(self):
        self.clave, self.t_clave = secrets.token_urlsafe(12), time.time()
        self.codigo, self.fallos = f"{secrets.randbelow(10**8):08d}", 0

    def url(self, ip):
        return f"http://{ip}:{PUERTO}/#{self.clave}.{self.huella}"

    def une(self, clave, nombre, seguro):
        clave = re.sub(r"[\s-]", "", clave) if len(clave) < 14 and re.fullmatch(r"[\d\s-]+", clave) else clave
        with self.c:
            buena = secrets.compare_digest(clave.encode(), self.clave.encode()) or secrets.compare_digest(clave.encode(), self.codigo.encode())
            if not buena:
                self.fallos += 1
                if self.fallos >= 8:  # alguien prueba números: cambia el código
                    self.nueva_clave()
                    self.s.cambio.emit()
                return None
            ll = secrets.token_urlsafe(24)
            nombre = re.sub(r"[\x00-\x1f]", "", nombre).strip()[:40] or "Teléfono"
            iguales = {t["nombre"] for t in self.tels}
            n, i = nombre, 2
            while n in iguales:
                n, i = f"{nombre} {i}", i + 1
            t = {"id": secrets.token_hex(4), "nombre": n, "h": _resumen(ll), "app": seguro, "desde": time.time(), "visto": time.time()}
            self.tels.append(t)
            self.nueva_clave()
            self._guarda()
        self.toca()
        return ll, t

    def reconoce(self, ll):
        h = _resumen(ll)
        t = next((t for t in self.tels if secrets.compare_digest(t["h"], h)), None)
        if t:
            t["visto"] = time.time()
        return t

    def reconoce_id(self, i):
        return next((t for t in self.tels if t["id"] == i), None)

    def desune(self, i):
        with self.c:
            self.tels = [t for t in self.tels if t["id"] != i]
            self.lista = [x for x in self.lista if x["para"] != i]
            self._guarda()
        self.toca()

    def renombra(self, i, n):
        t = self.reconoce_id(i)
        if t and n.strip():
            t["nombre"] = n.strip()[:40]
            self._guarda()
            self.toca()

    def conectado(self, i):
        t, n = self.viendo.get(i, (0, 0))
        return n > 0 or time.time() - t < 6

    def _guarda(self):
        CARPETA.mkdir(parents=True, exist_ok=True)
        guardar_json(ARCHIVO, {"telefonos": self.tels, "recibido": self.hist[:60]})
        os.chmod(ARCHIVO, 0o600)

    # ---- lo que va y lo que viene
    def toca(self):
        with self.c:
            self.v += 1
            self.c.notify_all()
        self.s.cambio.emit()

    def espera(self, v, seg, i):
        with self.c:
            era = self.conectado(i)
            self.viendo[i] = (time.time(), self.viendo.get(i, (0, 0))[1] + 1)
        if not era:
            self.s.cambio.emit()
        try:
            with self.c:
                self.c.wait_for(lambda: self.v != v or not self.casas, seg)
        finally:
            with self.c:
                self.viendo[i] = (time.time(), self.viendo[i][1] - 1)

    def para(self, i):
        t = theme.current()
        with self.c:
            return {"v": self.v, "equipo": EQUIPO, "nombre": (self.reconoce_id(i) or {}).get("nombre"), "tema": {k: t[k] for k in ("bg", "pan", "up", "up2", "hair", "line", "ac", "on", "ink", "dim", "warm", "danger")},
                    "lista": [{k: x.get(k) for k in ("id", "que", "nombre", "tam", "texto", "listo")} for x in reversed(self.lista) if x["para"] == i]}

    def cosa(self, c, i):
        return next((x for x in self.lista if x["id"] == c and x["para"] == i), None)

    def manda(self, i, que, **k):
        x = {"id": secrets.token_hex(6), "que": que, "para": i, "listo": False, "t": time.time(), **k}
        with self.c:
            self.lista.append(x)
        self.toca()
        return x

    def quita(self, c, i):
        with self.c:
            x = self.cosa(c, i)
            if x:
                self.lista.remove(x)
        self.toca()
        if x and x.get("mio"):  # un .zip hecho para mandar una carpeta
            shutil.rmtree(os.path.dirname(x["ruta"]), ignore_errors=True)

    def entregado(self, c, i):
        x = self.cosa(c, i)
        if x and not x["listo"]:
            x["listo"] = True
            self.toca()

    def anota(self, que, dato, de):
        with self.c:
            self.hist.insert(0, {"que": que, "dato": dato[:20000], "de": de, "t": time.time()})
            del self.hist[60:]
            self._guarda()
        self.s.llego.emit(que, dato)
        self.s.cambio.emit()


puente = Puente()


def enviar(i, rutas):
    """Pone archivos en la lista de un teléfono. Las carpetas van en un .zip."""
    for r in rutas:
        mio = False
        if os.path.isdir(r):
            d = CARPETA / "envios" / secrets.token_hex(6)
            d.mkdir(parents=True)
            r = shutil.make_archive(str(d / (os.path.basename(r.rstrip("/")) or "carpeta")), "zip", os.path.dirname(r.rstrip("/")), os.path.basename(r.rstrip("/")))
            mio = True
        puente.manda(i, "archivo", nombre=os.path.basename(r), ruta=r, tam=os.path.getsize(r), mio=mio)


# ---- cortafuegos
def cortafuegos():
    """'ufw', 'firewalld' o None: el que puede estar tapando la entrada."""
    try:
        if re.search(r"^\s*ENABLED\s*=\s*yes", Path("/etc/ufw/ufw.conf").read_text(), re.M | re.I) and shutil.which("ufw", path="/usr/sbin:/sbin:/usr/bin"):
            return "ufw"
    except OSError:
        pass
    if os.path.isdir("/run/firewalld") and shutil.which("firewall-cmd"):
        return "firewalld"


def orden_cortafuegos(cual):
    import ipaddress
    ds = direcciones()
    red = str(ipaddress.ip_network(f"{ds[0][0]}/{ds[0][1]}", strict=False)) if ds else "192.168.0.0/16"
    if cual == "ufw":
        u = shutil.which("ufw", path="/usr/sbin:/sbin:/usr/bin")
        return f"{u} allow from {red} to any port {PUERTO}:{SEGURO} proto tcp comment 'PachiMicroOS' && {u} allow from {red} to any port {PUERTO} proto udp comment 'PachiMicroOS'"
    a = " ".join(f"--add-rich-rule='rule family=ipv4 source address={red} port port={p} protocol={t} accept'" for p, t in ((f"{PUERTO}-{SEGURO}", "tcp"), (PUERTO, "udp")))
    return f"firewall-cmd {a} && firewall-cmd --permanent {a}"


def abre_cortafuegos(cual):
    from core.system import clean_env
    if not shutil.which("pkexec"):
        raise OSError("Falta pkexec. Escribe esto en la terminal:\n\nsudo sh -c \"" + orden_cortafuegos(cual) + '"')
    r = subprocess.run(["pkexec", "sh", "-c", orden_cortafuegos(cual)], capture_output=True, text=True, env=clean_env())
    if r.returncode in (126, 127):
        return False
    if r.returncode:
        raise OSError(r.stderr.strip() or "No se pudo abrir el paso.")
    settings.set("puente_cortafuegos", True)
    return True
