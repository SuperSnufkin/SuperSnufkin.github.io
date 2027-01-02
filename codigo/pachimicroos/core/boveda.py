"""Bóveda de contraseñas: scrypt + AES-256-GCM en un solo archivo de tu equipo. La usan Contraseñas y el Navegador."""
import base64
import csv
import hashlib
import hmac
import io
import json
import math
import os
import re
import secrets
import string
import struct
import time
import uuid
import zipfile
from urllib.parse import parse_qs, unquote, urlsplit

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PySide6.QtCore import QObject, Signal

from core.paths import data_file, resource

ARCHIVO = data_file("boveda.pachi")
SCRYPT = dict(n=2 ** 15, r=8, p=1)
NUEVO = dict(n=2 ** 17, r=8, p=1)  # lo que recomienda OWASP hoy; las bóvedas 3.0 suben solas al guardarse
AAD = b"PachiMicroOS-boveda-v1"
SIMB = "!#$%&*+-=?@_"
CAMPOS = ("tipo", "sitio", "usuario", "contraseña", "url", "totp", "notas", "carpeta", "fav", "creada", "cambiada", "usada", "antes", "numero", "titular", "vence", "cvv", "seguridad")


def _deriva(clave, sal, n, r, p):
    return hashlib.scrypt(clave.encode(), salt=sal, n=n, r=r, p=p, maxmem=300 * 1024 * 1024, dklen=32)


def cifra(datos, llave, sal, k=NUEVO):
    nonce = os.urandom(12)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 2, "kdf": "scrypt", **k, "salt": b(sal), "nonce": b(nonce), "data": b(AESGCM(llave).encrypt(nonce, json.dumps(datos, ensure_ascii=False).encode(), AAD))}


def descifra(blob, clave):
    """(datos, llave, sal). Lanza InvalidTag si la contraseña no es."""
    d = lambda k: base64.b64decode(blob[k])
    n, r, p = int(blob.get("n", SCRYPT["n"])), int(blob.get("r", 8)), int(blob.get("p", 1))
    if n * r > 2 ** 21 or p > 4:
        raise ValueError("parámetros imposibles")
    k = _deriva(clave, d("salt"), n, r, p)
    return json.loads(AESGCM(k).decrypt(d("nonce"), d("data"), AAD)), k, d("salt")


def host_de(u):
    u = (u or "").strip().lower()
    if not u:
        return ""
    h = (urlsplit(u if "//" in u else "//" + u).hostname or "").removeprefix("www.")
    return h if "." in h or h == "localhost" else ""


SUFIJOS = set("com.mx org.mx gob.mx edu.mx net.mx com.ar com.co com.pe com.ve com.ec com.uy com.br com.es org.es co.uk org.uk ac.uk com.au co.jp co.nz co.in com.tr com.cn github.io gitlab.io codeberg.page blogspot.com wordpress.com neocities.org".split())


def _base(h):
    p = h.split(".")
    return h if len(p) < 3 or p[-1].isdigit() else ".".join(p[-3:] if ".".join(p[-2:]) in SUFIJOS else p[-2:])


class Boveda(QObject):
    cambio = Signal()

    def __init__(self):
        super().__init__()
        self._e, self._k, self._s, self.par = [], None, None, NUEVO

    @property
    def abierta(self):
        return self._k is not None

    @property
    def existe(self):
        return os.path.exists(ARCHIVO)

    @property
    def entradas(self):
        return self._e

    def crear(self, clave):
        self._s, self.par = os.urandom(16), NUEVO
        self._k, self._e = _deriva(clave, self._s, **NUEVO), []
        self.guardar()

    def leer(self, clave):
        """Parte lenta (fuera de la interfaz); luego se pasa a `entrar`."""
        with open(ARCHIVO, encoding="utf-8") as f:
            b = json.load(f)
        d, k, s = descifra(b, clave)
        vieja = b.get("v", 1) == 1
        par = {x: int(b.get(x, SCRYPT[x])) for x in SCRYPT}
        if par["n"] < NUEVO["n"]:
            par, s = NUEVO, os.urandom(16)
            k = _deriva(clave, s, **NUEVO)
        return d["entradas"] if isinstance(d, dict) else d, k, s, par, vieja

    def entrar(self, r):
        e, self._k, self._s, self.par, vieja = r
        self._e = [self.completa(x) for x in e]
        if vieja:
            import shutil
            shutil.copy2(ARCHIVO, str(ARCHIVO) + ".3.0")  # por si vuelves a la versión anterior
            self.guardar()
        self.cambio.emit()

    def bloquear(self):
        self._e, self._k, self._s = [], None, None
        self.cambio.emit()

    def completa(self, x):
        y = {k: v for k, v in x.items() if k in CAMPOS and v not in (None, "")}
        y["id"] = x.get("id") or uuid.uuid4().hex
        y.setdefault("tipo", "acceso")
        y.setdefault("sitio", "Sin nombre")
        if not y.get("url") and y["tipo"] == "acceso" and host_de(y["sitio"]):
            y["url"] = y["sitio"]
        y.setdefault("creada", time.time())
        return y

    def guardar(self):
        t = f"{ARCHIVO}.tmp"
        with open(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(cifra({"entradas": self._e}, self._k, self._s, self.par), f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(t, ARCHIVO)

    def poner(self, x):
        """Añade o actualiza una entrada y guarda."""
        x = self.completa(x)
        v = next((y for y in self._e if y["id"] == x["id"]), None)
        if v:
            if v.get("contraseña") and v.get("contraseña") != x.get("contraseña"):
                x["antes"] = [[v["contraseña"], time.time()], *v.get("antes", [])][:10]
                x["cambiada"] = time.time()
            self._e[self._e.index(v)] = x
        else:
            x.setdefault("cambiada", time.time())
            self._e.append(x)
        self.guardar()
        self.cambio.emit()
        return x

    def quitar(self, x):
        self._e = [y for y in self._e if y["id"] != x["id"]]
        self.guardar()
        self.cambio.emit()

    def cambiar_clave(self, nueva):
        self._s, self.par = os.urandom(16), NUEVO
        self._k = _deriva(nueva, self._s, **NUEVO)
        self.guardar()
        if os.path.exists(f"{ARCHIVO}.3.0"):
            os.remove(f"{ARCHIVO}.3.0")  # esa copia se abría con la contraseña anterior

    def comprobar(self, clave):
        return self._k is not None and hmac.compare_digest(_deriva(clave, self._s, **self.par), self._k)

    # para el Navegador
    def del_sitio(self, host):
        """Entradas de ese sitio y sus subdominios; nunca de otro que solo se le parezca."""
        h = host_de(host)
        if not h:
            return []
        l = [x for x in self._e if x["tipo"] == "acceso" and host_de(x.get("url")) and _base(host_de(x["url"])) == _base(h)]
        return sorted(l, key=lambda x: (host_de(x["url"]) != h, not x.get("fav")))

    def clave(self, x):
        for y in self._e:
            if y["id"] == x["id"]:
                y["usada"] = time.time()
        return x.get("contraseña", "")


B = Boveda()


# ------------------------------------------------------------------ códigos de un solo uso
def totp(s, t=None):
    """(código, segundos que le quedan, periodo) a partir del secreto o del enlace otpauth://."""
    dig, per, alg = 6, 30, "SHA1"
    s = (s or "").strip()
    if s.lower().startswith("otpauth://"):
        q = parse_qs(urlsplit(s).query)
        dig, per, alg = int(q.get("digits", ["6"])[0]), int(q.get("period", ["30"])[0]), q.get("algorithm", ["SHA1"])[0].upper()
        s = q.get("secret", [""])[0]
    s = re.sub(r"[\s-]", "", s).upper().rstrip("=")
    k = base64.b32decode(s + "=" * (-len(s) % 8))
    if not k or alg not in ("SHA1", "SHA256", "SHA512") or not 4 <= dig <= 10 or per < 1:
        raise ValueError("secreto no válido")
    t = time.time() if t is None else t
    h = hmac.new(k, struct.pack(">Q", int(t // per)), alg.lower()).digest()
    o = h[-1] & 15
    return str((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 10 ** dig).zfill(dig), int(per - t % per), per


# ------------------------------------------------------------------ generador
_pal = None


def palabras():
    global _pal
    if _pal is None:
        with open(resource("assets", "palabras_clave.txt"), encoding="utf-8") as f:
            _pal = f.read().split()
    return _pal


def generar(modo="frase", n=5, numeros=True, mayus=False, simbolos=True):
    """(contraseña, bits de azar)."""
    r = secrets.SystemRandom()
    if modo == "pin":
        return "".join(secrets.choice(string.digits) for _ in range(n)), n * math.log2(10)
    if modo == "frase":
        w = [secrets.choice(palabras()) for _ in range(n)]
        bits = n * math.log2(len(palabras()))
        w = [x.capitalize() for x in w] if mayus else w
        if numeros:
            w.insert(r.randint(1, n), str(r.randint(0, 99)))
            bits += math.log2(100 * n)
        return "-".join(w), bits
    g = [string.ascii_lowercase] + [string.ascii_uppercase] * mayus + [string.digits] * numeros + [SIMB] * simbolos
    a = "".join(g)
    while True:
        t = "".join(secrets.choice(a) for _ in range(n))
        if all(any(c in x for c in t) for x in g) or n < len(g):
            return t, n * math.log2(len(a))


def fuerza(t):
    """Bits aproximados de una contraseña escrita por alguien: descuenta repeticiones, secuencias y palabras."""
    if not t:
        return 0
    s = t.lower()
    for a, b in zip("013457@$", "oieastas"):
        s = s.replace(a, b)
    p = [x for x in re.split(r"[^a-záéíóúñ]+", s) if x]
    obvias = {"password", "contrasena", "clave", "qwerty", "admin", "user", "love", "teamo", "pachi", "welcome", "hola", "dragon", "monkey", "iloveyou"}
    conj = set(palabras()) | obvias
    dicc = [x for x in p if x in conj]
    a = (26 if re.search("[a-z]", t) else 0) + (26 if re.search("[A-Z]", t) else 0) + (10 if re.search(r"\d", t) else 0) + (20 if re.search(r"[^\w]|_", t) else 0) + (30 if re.search("[^\x00-\x7f]", t) else 0)
    n = 0
    for i, c in enumerate(t):  # cuenta menos lo repetido y lo que sigue una secuencia
        n += .25 if i and (c == t[i - 1] or abs(ord(c) - ord(t[i - 1])) == 1) else 1
    b = n * math.log2(max(a, 2))
    if dicc:
        resto = max(0, n - sum(map(len, dicc)))
        b = min(b, sum(4 if x in obvias else 11.5 for x in dicc) + resto * math.log2(max(a, 2)) * .8)
    if re.fullmatch(r"(19|20)\d\d|\d{1,8}", t):
        b = min(b, len(t) * 2.5)
    return b


def filtrada(t):
    """Cuántas veces aparece en filtraciones conocidas (Have I Been Pwned). Solo salen 5 letras de su huella; nunca la contraseña."""
    from core.ui import pedir
    h = hashlib.sha1(t.encode()).hexdigest().upper()
    for l in pedir("https://api.pwnedpasswords.com/range/" + h[:5], headers={"Add-Padding": "true"}).text.splitlines():
        a, _, n = l.partition(":")
        if a == h[5:]:
            return int(n)
    return 0


# ------------------------------------------------------------------ importar y exportar
def _bitwarden(d):
    if d.get("encrypted"):
        raise ValueError("ese archivo está cifrado; exporta en JSON sin cifrar")
    c = {f["id"]: f["name"] for f in d.get("folders", [])}
    for i in d.get("items", []):
        l, k, y = i.get("login") or {}, i.get("card") or {}, {1: "acceso", 2: "nota", 3: "tarjeta"}.get(i.get("type"), "nota")
        n = "\n".join([i.get("notes") or ""] + [f"{f.get('name')}: {f.get('value')}" for f in i.get("fields") or []] + ([f"{a}: {b}" for a, b in i["identity"].items() if b] if i.get("identity") else [])).strip()
        yield {"tipo": y, "sitio": i.get("name"), "usuario": l.get("username"), "contraseña": l.get("password"), "url": next((u.get("uri") for u in l.get("uris") or [] if u.get("uri")), ""), "totp": l.get("totp"), "notas": n, "carpeta": c.get(i.get("folderId"), ""), "fav": bool(i.get("favorite")),
               "numero": k.get("number"), "titular": k.get("cardholderName"), "vence": "/".join(x for x in (k.get("expMonth"), k.get("expYear")) if x), "cvv": k.get("code")}


def _proton(d):
    if d.get("encrypted"):
        raise ValueError("ese archivo está cifrado; exporta sin cifrar")
    vs = d.get("vaults", {})
    for v in vs.values():
        for i in v.get("items", []):
            x = i.get("data", {})
            c, m, t = x.get("content", {}), x.get("metadata", {}), x.get("type")
            n = "\n".join([m.get("note") or ""] + [f"{f.get('fieldName')}: {(f.get('data') or {}).get('content') or (f.get('data') or {}).get('totpUri') or ''}" for f in x.get("extraFields") or []]).strip()
            yield {"tipo": {"login": "acceso", "creditCard": "tarjeta", "wifi": "wifi"}.get(t, "nota"), "sitio": m.get("name") or c.get("ssid"), "usuario": c.get("itemUsername") or c.get("username") or c.get("itemEmail") or i.get("aliasEmail"), "contraseña": c.get("password"), "url": next(iter(c.get("urls") or []), ""), "totp": c.get("totpUri"), "notas": n,
                   "carpeta": v.get("name") if len(vs) > 1 else "", "fav": bool(i.get("pinned")), "numero": c.get("number"), "titular": c.get("cardholderName"), "vence": c.get("expirationDate"), "cvv": c.get("verificationNumber")}


_COL = {"sitio": ("name", "title", "nombre", "sitio", "account"), "url": ("url", "login_uri", "uri", "website", "web site", "origin"), "usuario": ("username", "login_username", "user", "login name", "usuario", "login"), "correo": ("email", "correo"), "contraseña": ("password", "login_password", "contraseña", "contrasena"), "totp": ("totp", "login_totp", "otpauth", "otp", "one-time password"), "notas": ("notes", "note", "notas", "comments", "extra"), "carpeta": ("folder", "group", "grouping", "vault", "carpeta"), "fav": ("favorite", "fav")}


def _csv(t):
    for f in csv.DictReader(io.StringIO(t)):
        f = {(k or "").strip().lower(): (v if isinstance(v, str) else "") or "" for k, v in f.items()}
        x = {c: next((f[k] for k in ks if f.get(k)), "") for c, ks in _COL.items()}
        co = x.pop("correo")
        x["usuario"] = x["usuario"] or co
        x["fav"] = x["fav"] in ("1", "true")
        x["tipo"] = "nota" if f.get("type") == "note" or not x["contraseña"] and not x["usuario"] and x["notas"] else "acceso"
        x["sitio"] = x["sitio"] or host_de(x["url"]) or "Sin nombre"
        if any(x[k] for k in ("usuario", "contraseña", "notas", "totp")):
            yield x


def importar(ruta, clave=None):
    """Lee exportaciones de Bitwarden, Proton Pass, Firefox, Chrome, KeePassXC y bóvedas de Pachi. Lista de entradas."""
    with open(ruta, "rb") as f:
        b = f.read(64 << 20)
    if b[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            n = next((x for x in z.namelist() if x.endswith(("data.json", ".csv"))), None)
            if not n:
                raise ValueError("no encontré datos dentro del zip")
            b = z.read(n)
    t = b.decode("utf-8-sig", "replace").strip()
    if t.startswith(("-----BEGIN PGP", "%PGP")):
        raise ValueError("ese archivo está cifrado con PGP; exporta sin cifrar")
    if t.startswith("{"):
        d = json.loads(t)
        if "nonce" in d:
            r = descifra(d, clave or "")[0]
            return r["entradas"] if isinstance(r, dict) else r
        return [x for x in (_proton(d) if "vaults" in d else _bitwarden(d))]
    if "," not in t.split("\n")[0] and re.fullmatch(r"[A-Za-z0-9+/=\s]+", t):  # PachiMicroOS 2
        k, raw = hashlib.sha256((clave or "").encode()).digest(), base64.b64decode(t)
        try:
            return json.loads(bytes(c ^ k[i % 32] for i, c in enumerate(raw)).decode())
        except ValueError:
            raise InvalidTag() from None
    r = list(_csv(t))
    if not r:
        raise ValueError("no reconozco ese archivo")
    return r


def pide_clave(ruta):
    with open(ruta, "rb") as f:
        b = f.read(4096)
    return b'"nonce"' in b or not b.lstrip().startswith((b"{", b"PK")) and b"," not in b.split(b"\n")[0]


def exportar_csv(ruta):
    with open(os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow("folder favorite type name notes fields reprompt login_uri login_username login_password login_totp".split())
        for x in B.entradas:
            n = "\n".join([x.get("notas", "")] + [f"{k}: {x[k]}" for k in ("numero", "titular", "vence", "cvv", "seguridad") if x.get(k)]).strip()
            w.writerow([x.get("carpeta", ""), int(bool(x.get("fav"))) or "", "login" if x["tipo"] == "acceso" else "note", x["sitio"], n, "", 0, x.get("url", ""), x.get("usuario", ""), x.get("contraseña", ""), x.get("totp", "")])


def de_otpauth(s):
    """Nombre sugerido de un enlace otpauth://."""
    u = urlsplit(s)
    return parse_qs(u.query).get("issuer", [unquote(u.path.strip("/")).split(":")[0]])[0]
