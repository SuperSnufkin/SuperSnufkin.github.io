"""PachiCode: editor de código con la sencillez de Geany y la ayuda de los editores modernos.

La ventana es una página propia (assets/web/codigo) con el editor Monaco. Aquí se abren y guardan
los archivos, se habla con los servidores de lenguaje (core/lenguas.py), se compila y se ejecuta.
"""
import codecs
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QEventLoop, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QVBoxLayout

from core import bus, icons, lenguas, local, theme
from core.paths import data_dir, resource
from core.system import clean_env, lib
from core.ui import Pagina, abrir_archivos, confirma, elegir_carpeta, guardar_como, menu

TOPE = 20_000_000
SALTA = {".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", "env", "dist", "build", "target", ".cache", ".idea", ".vscode", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".gradle", ".tox", "vendor", ".next"}
# lenguaje → (compilar, ejecutar). {f} archivo, {e} sin extensión, {d} carpeta
ORDENES = {"python": ("{py} -m py_compile {f}", "{py} {f}"), "c": ("{cc} -Wall -Wextra -g {f} -o {e} -lm", "./{e}"), "cpp": ("{cxx} -std=c++20 -Wall -Wextra -g {f} -o {e}", "./{e}"), "java": ("javac {f}", "java {f}"), "go": ("go build {f}", "go run {f}"),
           "rust": ("rustc {f}", "./{e}"), "ruby": ("ruby -wc {f}", "ruby {f}"), "perl": ("perl -cw {f}", "perl {f}"), "php": ("php -l {f}", "php {f}"), "lua": ("luac -p {f}", "lua {f}"), "shell": ("bash -n {f}", "bash {f}"), "r": ("", "Rscript {f}"), "julia": ("", "julia {f}"), "kotlin": ("kotlinc {f} -include-runtime -d {e}.jar", "java -jar {e}.jar"),
           "swift": ("swiftc {f} -o {e}", "swift {f}"), "dart": ("dart analyze {f}", "dart run {f}"), "csharp": ("dotnet build", "dotnet run"), "fsharp": ("", "dotnet fsi {f}"), "haskell": ("ghc --make {f}", "runghc {f}"), "pascal": ("fpc {f}", "./{e}"), "nim": ("nim c {f}", "nim r {f}"), "zig": ("{zig} build-exe {f}", "{zig} run {f}"), "d": ("dmd {f}", "rdmd {f}"), "groovy": ("", "groovy {f}"), "scala": ("scalac {f}", "scala {f}"),
           "elixir": ("elixirc {f}", "elixir {f}"), "erlang": ("erlc {f}", "escript {f}"), "tcl": ("", "tclsh {f}"), "vala": ("valac {f}", "vala {f}"), "fortran": ("gfortran {f} -o {e}", "./{e}"), "makefile": ("make -n -f {f}", "make -f {f}"), "latex": ("pdflatex -file-line-error -interaction=nonstopmode {f}", "xdg-open {e}.pdf"), "powershell": ("", "pwsh {f}"), "clojure": ("", "clojure {f}"), "lisp": ("", "sbcl --script {f}"),
           "caml": ("ocamlfind ocamlopt -package str -linkpkg {f} -o {e}", "ocaml {f}"), "matlab": ("", "octave {f}"), "sql": ("", "{py} {sql} {f}"), "coffeescript": ("coffee -c {f}", "coffee {f}"), "graphviz": ("dot -Tsvg {f} -o {e}.svg", "xdg-open {e}.svg"), "javascript": ("", "node {f}"), "typescript": ("tsc --noEmit {f}", "deno run -A {f}"), "ada": ("gnatmake {f}", "./{e}"), "cobol": ("cobc -x {f} -o {e}", "./{e}"), "asm": ("{cc} -nostdlib {f} -o {e}", "./{e}"), "raku": ("raku -c {f}", "raku {f}"), "prolog": ("", "swipl {f}"), "vb": ("fbc {f}", "./{e}"), "systemverilog": ("iverilog -g2012 {f} -o {e}", "./{e}"), "verilog": ("iverilog {f} -o {e}", "./{e}"), "cmake": ("", "cmake -B build"), "meson": ("", "meson setup build"), "haxe": ("", "haxe --run {e}"), "forth": ("", "gforth {f}")}
PAQUETE = {"java": "default-jdk", "javac": "default-jdk", "go": "golang", "rustc": "rustc", "php": "php-cli", "lua": "lua5.4", "luac": "lua5.4", "Rscript": "r-base", "runghc": "ghc", "ghc": "ghc", "fpc": "fp-compiler", "tclsh": "tcl", "vala": "valac", "valac": "valac", "pdflatex": "texlive-latex-base", "dot": "graphviz", "sbcl": "sbcl", "ocaml": "ocaml", "gnatmake": "gnat", "cobc": "gnucobol", "swipl": "swi-prolog", "escript": "erlang", "erlc": "erlang", "node": "nodejs", "gfortran": "gfortran", "octave": "octave", "dotnet": "dotnet-sdk-8.0", "raku": "rakudo", "kotlinc": "kotlin"}


def carpeta(*p):
    d = Path(data_dir(), "pachicode", *p)
    d.mkdir(parents=True, exist_ok=True)
    return d


# ------------------------------------------------------------------ archivos
def lee(r):
    """Texto de un archivo con su codificación y sus saltos de línea."""
    q = Path(r)
    if q.is_dir():
        raise ValueError("eso es una carpeta")
    if q.stat().st_size > TOPE:
        raise ValueError("es demasiado grande para editarlo (más de 20 MB)")
    b = q.read_bytes()
    bom = ""
    for m, c in ((codecs.BOM_UTF8, "utf-8"), (codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be")):
        if b.startswith(m):
            bom, t = c, b[len(m):].decode(c, "replace")
            break
    else:
        if b"\0" in b[:8192]:
            raise ValueError("no es un archivo de texto")
        try:
            t, c = b.decode("utf-8"), "utf-8"
        except UnicodeDecodeError:
            t, c = b.decode("cp1252", "replace"), "cp1252"
            if "\ufffd" in t:
                t, c = b.decode("latin-1"), "latin-1"
    return dict(ruta=str(q), nom=q.name, texto=t, cod=c, bom=bool(bom), eol="\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n", m=q.stat().st_mtime_ns // 1000, solo=not os.access(q, os.W_OK))


def guarda(d):
    """Guarda sin dejar nunca el archivo a medias y sin perder permisos ni enlaces."""
    r = Path(os.path.realpath(d["ruta"]))
    try:
        b = d["texto"].encode(d["cod"])
    except UnicodeEncodeError as e:
        raise ValueError(f"«{e.object[e.start]}» no existe en {d['cod']}: guarda como UTF-8") from None
    if d.get("bom"):
        b = {"utf-8": codecs.BOM_UTF8, "utf-16-le": codecs.BOM_UTF16_LE, "utf-16-be": codecs.BOM_UTF16_BE}.get(d["cod"], b"") + b
    if r.exists() and d.get("m") and not d.get("encima") and r.stat().st_mtime_ns // 1000 != d["m"]:
        raise ValueError("CAMBIO")
    t = r.with_name(f".{r.name}.pachi")
    try:
        t.write_bytes(b)
        if r.exists():
            shutil.copymode(r, t)
        elif b.startswith(b"#!"):
            t.chmod(0o755)
        os.replace(t, r)
    except PermissionError:
        t.unlink(missing_ok=True)
        if not os.access(r, os.W_OK):
            raise ValueError("no tienes permiso para escribir ahí") from None
        r.write_bytes(b)
    return {"m": r.stat().st_mtime_ns // 1000, "nom": r.name}


def camina(d, tope=20000):
    n = 0
    for b, ds, fs in os.walk(d):
        ds[:] = sorted(x for x in ds if x not in SALTA and not x.startswith("."))
        for f in sorted(fs):
            n += 1
            if n > tope:
                return
            yield os.path.join(b, f)


def busca(d):
    """Busca en todos los archivos de texto de la carpeta."""
    t = d["texto"]
    e = re.compile(("" if d.get("mayus") else "(?i)") + (r"\b{}\b" if d.get("palabra") else "{}").format(t if d.get("regex") else re.escape(t)))
    L, n, fin = [], 0, time.monotonic() + 20
    for r in camina(d["dir"]):
        if n >= 2000 or time.monotonic() > fin:
            break
        try:
            if os.path.getsize(r) > 2_000_000:
                continue
            b = Path(r).read_bytes()
        except OSError:
            continue
        if b"\0" in b[:2048]:
            continue
        h = []
        for i, l in enumerate(b.decode("utf-8", "replace").split("\n"), 1):
            m = e.search(l)
            if m:
                a = max(0, m.start() - 60)
                h.append([i, m.start() + 1, m.end() - m.start(), l[a:a + 220].rstrip("\r"), m.start() - a])
                n += 1
                if n >= 2000:
                    break
        if h:
            L.append([r, h])
    return {"l": L, "n": n}


def vecinos(d):
    """Los otros archivos del proyecto en ese lenguaje: de ahí salen nombres que completar."""
    raiz, L, n = lenguas.raiz_de(d["ruta"]), {}, 0
    ext = tuple(d["ext"])
    for r in camina(raiz, 6000):
        if r.endswith(ext) and r != d["ruta"]:
            try:
                s = os.path.getsize(r)
                if s > 300_000:
                    continue
                L[r] = Path(r).read_text(errors="replace")
            except OSError:
                continue
            n += s
            if len(L) >= 200 or n > 3_000_000:
                break
    return L


def paquetes(d):
    """Tipos (.d.ts) de los paquetes de JavaScript que usa un archivo: los del proyecto o los incluidos."""
    L, n = {}, 0
    for p in d["paquetes"][:30]:
        if not re.fullmatch(r"(@[\w.-]+/)?[\w.-]+", p) or ".." in p:
            continue
        sitios = []
        for b in Path(d["ruta"]).parents:
            sitios += [b / "node_modules" / p, b / "node_modules/@types" / p.replace("@", "").replace("/", "__")]
        w = Path(resource("assets", "web", "codigo", "paquetes"))
        for q in [*sitios, w / p, w / "@types" / p]:
            if not q.is_dir():
                continue
            h = [f for f in q.rglob("*.d.*ts") if "node_modules" not in f.relative_to(q).parts][:500]
            if not h:
                continue
            base = "/node_modules/" + (f"@types/{q.name}" if "@types" in q.parts else p)
            for f in [q / "package.json", *h]:
                if f.exists() and n < 6_000_000:
                    t = f.read_text(errors="replace")
                    n += len(t)
                    L[f"{base}/{f.relative_to(q)}"] = t
            break
    return L


# ------------------------------------------------------------------ compilar y ejecutar
def llena(o, r):
    """Pone el nombre del archivo y el programa que toca en una orden."""
    r = Path(r)
    v = next((p / x / "bin/python" for p in r.parents for x in (".venv", "venv") if (p / x / "bin/python").exists()), None)
    q = shlex.quote
    return re.sub(r"\{(\w+)\}", lambda m: {"f": q(r.name), "e": q(r.stem), "d": q(str(r.parent)), "py": q(str(v or lenguas.hay("python3") or sys.executable)), "cc": lenguas.cc() or "gcc", "cxx": lenguas.cc(True) or "g++", "zig": "zig" if lenguas.hay("zig") else q(lib("codigo/cc/zig")), "sql": q(str(resource("core", "correr_sql.py")))}.get(m[1], m[0]), o)


def falta(o):
    """Cómo instalar el programa que pide una orden, si no está."""
    p = shlex.split(o)[0]
    if p.startswith("./") or lenguas.hay(p) or os.path.exists(p):
        return None
    n = PAQUETE.get(p, p)
    for g, c in (("apt", "sudo apt install"), ("dnf", "sudo dnf install"), ("pacman", "sudo pacman -S"), ("zypper", "sudo zypper install")):
        if lenguas.hay(g):
            return p, f"{c} {n if g == 'apt' else p}"
    return p, f"instala «{p}» con el gestor de programas de tu sistema"


def entorno():
    z = str(carpeta("zig"))
    return {"ZIG_GLOBAL_CACHE_DIR": z, "ZIG_LOCAL_CACHE_DIR": z}


def ordenes(l, r, suyas):
    c, e = ORDENES.get(l, ("", ""))
    raiz = lenguas.raiz_de(r)
    if l == "rust" and os.path.exists(os.path.join(raiz, "Cargo.toml")):
        c, e = "cargo build", "cargo run"
    if l == "typescript" and not lenguas.hay("deno"):
        e = "bun {f}" if lenguas.hay("bun") else ""
    if l == "javascript" and not lenguas.hay("node"):
        e = "deno run -A {f}" if lenguas.hay("deno") else ""
    s = suyas.get(l) or ["", ""]
    return s[0] or c, s[1] or e


def prepara(d):
    """Qué orden toca para compilar o ejecutar este archivo."""
    r, l = Path(d["ruta"]), d["leng"]
    if d.get("texto") is not None:  # todavía sin guardar: se prueba desde una copia
        r.parent.mkdir(parents=True, exist_ok=True)
        r.write_text(d["texto"])
    c, e = ordenes(l, str(r), d.get("suyas") or {})
    o = c if d["que"] == "compila" else e
    if not o:
        return {"nada": 1}
    o = llena(o, r)
    x = falta(o)
    if x:
        return {"falta": x[0], "como": x[1]}
    R = {"orden": o, "dir": str(r.parent)}
    if d["que"] == "ejecuta" and e.startswith("./") or d["que"] == "ejecuta" and l == "kotlin":  # lo compilado debe estar al día
        b = r.with_suffix(".jar" if l == "kotlin" else "")
        if not b.exists() or b.stat().st_mtime < r.stat().st_mtime:
            R["antes"] = llena(c, r)
            x = falta(R["antes"])
            if x:
                return {"falta": x[0], "como": x[1]}
    return R


_proc = None


def compila(d):
    """Corre una orden y junta lo que dice, para poder saltar a cada error."""
    global _proc
    t = time.monotonic()
    _proc = p = subprocess.Popen(["/bin/sh", "-c", d["orden"]], cwd=d["dir"], env={**clean_env(), **entorno()}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        b = p.communicate(timeout=600)[0]
    except subprocess.TimeoutExpired:
        para()
        b = b"Se detuvo: llevaba 10 minutos."
    _proc = None
    return {"c": p.returncode, "t": b[-400_000:].decode("utf-8", "replace"), "s": round(time.monotonic() - t, 2)}


def para():
    import signal
    if _proc and _proc.poll() is None:
        os.killpg(_proc.pid, signal.SIGKILL)


# ------------------------------------------------------------------ lo que pide la página
class _Puerta(QObject):
    """Lleva a la ventana lo que la página pide desde los hilos del servidor."""
    pide = Signal(str, object)


puerta = None
L = lenguas.Lenguas(lambda r, d: puerta and puerta.pide.emit("diag", [r, d]))


def _lsp(met, d):
    s = L.de(d["leng"], d["ruta"])
    if s is None:
        return {"no": 1}
    s.doc(d["ruta"], d["v"], d.get("texto"))
    if met == "doc":
        return {"cap": {k: bool(v) for k, v in s.cap.items()}, "sig": [(s.cap.get(k) or {}).get("triggerCharacters") or [] for k in ("completionProvider", "signatureHelpProvider")]}
    s.listo(d["ruta"])
    try:
        return {"r": s.completa(d["ruta"], d["p"]) if met == "textDocument/completion" else s.pide(met, d["p"])}
    except Exception as e:
        return {"error": str(e)}


def _sirve(metodo, que, datos):
    que, _, n = que.partition("/")
    if que == "di":
        if puerta:
            puerta.pide.emit(n, json.loads(datos or b"null"))
        return None
    if que == "sesion" or que == "gustos":
        r = carpeta() / f"{que}.json"
        if metodo == "PUT":
            t = r.with_suffix(f".{threading.get_ident()}.tmp")
            t.write_bytes(datos)
            return os.replace(t, r)
        return r if r.exists() else "{}"
    d = json.loads(datos or b"{}")
    if que == "lsp":
        return json.dumps(_lsp(n, d))
    if que == "cierra":
        for s in L.s.values():
            s.cierra_doc(d["ruta"])
        return None
    f = {"abre": lambda: lee(d["ruta"]), "guarda": lambda: guarda(d), "busca": lambda: busca(d), "vecinos": lambda: vecinos(d), "paquetes": lambda: paquetes(d), "prepara": lambda: prepara(d), "compila": lambda: compila(d), "para": para,
         "ordenes": lambda: ordenes(d["leng"], d["ruta"], {}), "raiz": lambda: lenguas.raiz_de(d["ruta"]), "fechas": lambda: {r: os.stat(r).st_mtime_ns // 1000 if os.path.exists(r) else 0 for r in d["l"]},
         "lista": lambda: sorted(([x.name, x.is_dir()] for x in os.scandir(d["dir"]) if x.name not in ("__pycache__", ".git") and (d.get("ocultos") or not x.name.startswith("."))), key=lambda x: (not x[1], x[0].lower())),
         "todos": lambda: list(camina(d["dir"])), "iconos": lambda: {k: icons.PATHS[k] for k in d["l"] if k in icons.PATHS},
         "nuevo": lambda: str(carpeta("nuevos", f"{time.time_ns():x}"))}.get(que)
    if not f:
        raise FileNotFoundError(que)
    return json.dumps(f())


local.SERVICIOS["codigo"] = _sirve


class _Mando:
    """Lo que la terminal le pregunta a su app; aquí hay una sola."""
    def __init__(self, c):
        self.c = c
        self.conf = {"gama": "Tema", "tam": 0, "letra": "", "cursor": 0, "parpadeo": True, "brillo": True, "historial": 5000, "shell": "", **{k: v for k, v in bus.leer_json(str(data_dir() / "terminal.json"), {}).items() if k != "sesion"}}

    def suena(self, v):
        pass

    def zoom(self, d):
        self.conf["tam"] = max(8, min(40, (self.conf["tam"] or theme.font_size() + 1) + d)) if d else 0
        self.c.ter.letra()

    def teclea(self, v, b):
        v.escribe(b)

    def renace(self, v):
        self.c.terminal()

    def tecla(self, k, m):
        C, S, v = Qt.ControlModifier, Qt.ShiftModifier, self.c.ter
        f = {(Qt.Key_C, C | S): v._copia_sel, (Qt.Key_V, C | S): lambda: v.pega(QApplication.clipboard().text()), (Qt.Key_F5, Qt.NoModifier): lambda: self.c.js("ejecuta"), (Qt.Key_PageUp, S): lambda: v.mueve(v.s.lines - 1), (Qt.Key_PageDown, S): lambda: v.mueve(1 - v.s.lines)}.get((k, m & ~Qt.KeypadModifier))
        if f:
            f()
        return bool(f)

    def menu_de(self, v, p, u=None):
        menu(self.c, ("Copiar", "copiar", v._copia_sel, None, "Ctrl+Shift+C"), ("Pegar", "copiar", lambda: v.pega(QApplication.clipboard().text()), None, "Ctrl+Shift+V"), ("Seleccionar todo", "selec", v.todo), None, ("Reiniciar terminal", "recargar", self.c.terminal)).exec(p)


class PachiCode(Pagina):
    def __init__(self, padre=None):
        super().__init__(padre)
        global puerta
        self.listo, self.fin, self.al_abrir, self.ter, self.rect, self.corre = False, False, [], None, None, None
        puerta = self.puerta = _Puerta(self)
        self.puerta.pide.connect(self._pide, Qt.QueuedConnection)
        self.v = local.vista(f"codigo/index.html#{local.CLAVE}", lambda u: bus.abrir("navegador", "abrir_url", u))
        c = QVBoxLayout(self)
        c.setContentsMargins(0, 0, 0, 0)
        c.addWidget(self.v)
        self.setFocusProxy(self.v)
        self.mando = _Mando(self)
        self.setAcceptDrops(True)
        theme.manager.changed.connect(self._tema)
        self._tema()
        self.decir("Abriendo el editor…")

    def js(self, f, *a):
        if self.listo:
            self.v.page().runJavaScript(f"{f}({','.join(json.dumps(x) for x in a)})")

    def _tema(self, *_):
        from PySide6.QtGui import QColor
        self.v.page().setBackgroundColor(QColor(theme.current()["bg"]))
        self.js("tema", self._colores())

    @staticmethod
    def _colores():
        t = theme.current()
        return {k: t[k] for k in "bg pan up up2 line hair ac on ink dim alt warm onw danger".split()}

    def atajo(self, k):
        """Ctrl+W y Ctrl+Tab son de las pestañas del editor mientras haya archivos abiertos."""
        if k in ("Ctrl+W", "Ctrl+Tab", "Ctrl+Shift+Tab") and self.listo and self.docs:
            self.js("atajo", k)
            return True
        return False

    docs = 0

    def _pide(self, que, d):
        if que == "hola":
            self.listo = True
            self.js("tema", self._colores())
            self.js("empieza", self.al_abrir)
            self.al_abrir = []
        elif que == "diag":
            self.js("diagnosticos", *d)
        elif que == "estado":
            self.decir(d[0], d[1])
        elif que == "docs":
            self.docs = d
        elif que == "elige":
            r = [str(x) for x in abrir_archivos(self, "Abrir archivos", d or Path.home(), "Todos (*)")]
            self.js("abreVarios", r)
        elif que == "carpeta":
            r = elegir_carpeta(self, "Abrir carpeta", d or Path.home())
            if r:
                self.js("ponCarpeta", str(r))
        elif que == "como":
            r = guardar_como(self, "Guardar como", d["ruta"], "Todos (*)")
            self.js("guardaComo", d["id"], str(r) if r else None)
        elif que == "reciente":
            bus.reciente("codigo", os.path.basename(d), "abrir_archivo", d)
        elif que == "muestra":
            bus.abrir("archivos", "abrir_ruta", d)
        elif que == "ve":
            from urllib.parse import quote
            bus.abrir("navegador", "abrir_url", "file://" + quote(d))
        elif que == "lee":
            bus.abrir("editor", "abrir_archivo", d)
        elif que == "ter":
            self._pon(d)
        elif que == "corre":
            self._corre(d)
        elif que == "foco":
            self.v.setFocus()
        elif que == "fin":
            self.fin = True

    # ------------------------------------------------------------ terminal
    def _pon(self, d):
        """La terminal es de verdad y se acomoda en el hueco que le deja la página."""
        self.rect = d
        if not d:
            if self.ter:
                self.ter.hide()
            return
        if not self.ter:
            self.terminal(d.get("dir"))
        z = self.v.zoomFactor()
        o = self.v.pos()
        self.ter.setGeometry(round(o.x() + d["x"] * z), round(o.y() + d["y"] * z), max(120, round(d["w"] * z)), max(60, round(d["h"] * z)))
        self.ter.show()
        self.ter.raise_()
        if d.get("foco"):
            self.ter.setFocus()

    def terminal(self, dir_=None, orden=None):
        from apps.terminal import Vista
        v, self.ter = self.ter, None
        if v:
            dir_ = dir_ or v.dir()
            v.matar()
            v.hide()
            v.deleteLater()
        self.ter = Vista(self.mando, dir_, orden)
        self.ter.setParent(self)
        self.ter.fin.connect(lambda t=self.ter: t is self.ter and self.terminal(t.dir() if t.p.isalive() else None))
        if self.rect:
            self._pon({**self.rect, "foco": bool(orden)})

    def _corre(self, d):
        t = self.ter
        if t and t.ocupada() and not t.property("nuestra") and not confirma(self, "Ejecutar", f"«{t.frente()[1]}» sigue trabajando en la terminal y se detendrá.", "Ejecutar"):
            return
        env = " ".join(f"{k}={shlex.quote(v)}" for k, v in entorno().items())
        o = f"{env} {d['antes']} && {d['orden']}" if d.get("antes") else d["orden"]
        s = f"{o}\nc=$?\nprintf '\\n\\033[2m── terminó con código %s ──\\033[0m\\n' $c\nexec \"${{SHELL:-/bin/sh}}\""
        self.terminal(d["dir"], "exec sh -c " + shlex.quote(s))
        self.ter.setProperty("nuestra", True)

    # ------------------------------------------------------------ lo que piden otras apps
    def abrir_archivo(self, r, linea=None):
        r = [str(r), linea]
        if self.listo:
            self.js("abre", *r)
        else:
            self.al_abrir.append(r)

    def abrir_ruta(self, r):
        for x in [r] if isinstance(r, (str, os.PathLike)) else r:
            self.abrir_archivo(x)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.abrir_ruta([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def closeEvent(self, e):
        global puerta
        if self.listo:  # lo que no se guardó queda apuntado y vuelve la próxima vez
            self.v.page().runJavaScript("cierra()")
            lazo, t = QEventLoop(), QTimer()
            t.timeout.connect(lambda: self.fin and lazo.quit())
            t.start(20)
            QTimer.singleShot(3000, lazo.quit)
            lazo.exec(QEventLoop.ExcludeUserInputEvents)
            self.listo = False
        if self.ter:
            self.ter.matar()
        if puerta is self.puerta:
            puerta = None
        para()
        threading.Thread(target=L.fin, daemon=True).start()
        self.v.setPage(None)
        self.v.deleteLater()
        super().closeEvent(e)
