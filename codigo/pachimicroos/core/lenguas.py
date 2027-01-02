"""Servidores de lenguaje (LSP): los que vienen incluidos y los que ya tenga la computadora."""
import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from core.paths import data_dir, resource
from core.system import clean_env, lib

MARCAS = (".git", "compile_commands.json", "compile_flags.txt", "pyproject.toml", "setup.py", "package.json", "go.mod", "Cargo.toml", "pom.xml", "build.gradle", "composer.json", "Gemfile", "CMakeLists.txt", "Makefile", "pubspec.yaml", "stack.yaml", "tsconfig.json")
# lenguaje → (nombre, orden). Solo se usan si la persona ya los tiene
OTROS = {"go": ["gopls"], "rust": ["rust-analyzer"], "java": ["jdtls"], "lua": ["lua-language-server"], "shell": ["bash-language-server start"], "ruby": ["ruby-lsp", "solargraph stdio"], "php": ["phpactor language-server", "intelephense --stdio"], "kotlin": ["kotlin-lsp --stdio", "kotlin-language-server"], "csharp": ["csharp-ls"], "dart": ["dart language-server"], "haskell": ["haskell-language-server-wrapper --lsp"], "zig": ["zls"], "nim": ["nimlangserver", "nimlsp"], "swift": ["sourcekit-lsp"], "elixir": ["elixir-ls"], "scala": ["metals"], "r": ["R --no-echo -e languageserver::run()"], "julia": [], "latex": ["texlab"], "d": ["serve-d"], "vala": ["vala-language-server"], "caml": ["ocamllsp"], "clojure": ["clojure-lsp"], "erlang": ["elp server", "erlang_ls"], "perl": ["perlnavigator --stdio"], "toml": ["taplo lsp stdio"], "cmake": ["neocmakelsp stdio", "cmake-language-server"], "gdscript": []}
IDS = {"shell": "shellscript", "caml": "ocaml", "objective-c": "objective-c"}


def uri(r):
    return "file://" + quote(str(r))


def ruta(u):
    return unquote(urlparse(u).path)


def raiz_de(r):
    """Carpeta del proyecto al que pertenece un archivo."""
    casa = str(Path.home())
    for p in Path(r).parents:
        if str(p) == casa or str(p) == "/":
            break
        if any((p / m).exists() for m in MARCAS):
            return str(p)
    return str(Path(r).parent)


def hay(n):
    return shutil.which(n, path=clean_env().get("PATH"))


def cc(mas=False):
    """Compilador de C o C++: el de la computadora o, si no hay, el incluido."""
    for n in (("g++", "clang++") if mas else ("gcc", "clang")):
        if hay(n) and os.path.exists("/usr/include/stdio.h"):
            return n
    z = lib("codigo/cc/zig")
    if not os.path.exists(z):
        return None
    o = shlex.quote(z) + (" c++" if mas else " cc") + " -target x86_64-linux-gnu.2.31"
    if mas:  # libc++ ya compilada: si no, la prepararía otra vez cada vez que el AppImage cambia de sitio
        d = lib("codigo/cc")
        o += " -nostdinc++ -nostdlib++ " + shlex.join([f"-I{d}/lib/libcxx/include", f"-I{d}/lib/libcxxabi/include", *FIJOS, "-Wno-macro-redefined", "-Wno-unused-command-line-argument", *(f"{d}/cxx/{x}.a" for x in ("libc++", "libc++abi", "libunwind"))])
    return o


def _clangd():
    b = lib("codigo/clangd/bin/clangd")
    if not os.path.exists(b):
        b = hay("clangd")
    if not b:
        return None
    op = {"fallbackFlags": ["-Wall"]}
    if "zig" in (cc(True) or ""):  # sin compilador en el sistema: las bibliotecas estándar incluidas
        d = lib("codigo/cc/lib")
        h = f"{d}/libc/include"
        op["fallbackFlags"] += ["-nostdlibinc", "-nostdinc++", "-isystem", f"{d}/libcxx/include", "-isystem", f"{d}/libcxxabi/include", *[x for i in ("x86-linux-gnu", "generic-glibc", "x86-linux-any", "any-linux-any") for x in ("-isystem", f"{h}/{i}")],
                                "-D__GLIBC_MINOR__=31", *FIJOS]
    return [b, "--background-index=false", "--log=error", "--completion-style=detailed", "--header-insertion=iwyu", "--limit-results=150", "--pch-storage=memory", "-j=3"], op


# lo mismo que le dice el compilador incluido a libc++
FIJOS = ["-D_LIBCPP_ABI_VERSION=1", "-D_LIBCPP_ABI_NAMESPACE=__1", "-D_LIBCPP_HAS_THREADS=1", "-D_LIBCPP_HAS_MONOTONIC_CLOCK", "-D_LIBCPP_HAS_TERMINAL", "-D_LIBCPP_HAS_MUSL_LIBC=0", "-D_LIBCPP_DISABLE_VISIBILITY_ANNOTATIONS", "-D_LIBCXXABI_DISABLE_VISIBILITY_ANNOTATIONS", "-D_LIBCPP_HAS_VENDOR_AVAILABILITY_ANNOTATIONS=0", "-D_LIBCPP_HAS_FILESYSTEM=1", "-D_LIBCPP_HAS_RANDOM_DEVICE", "-D_LIBCPP_HAS_LOCALIZATION", "-D_LIBCPP_HAS_UNICODE", "-D_LIBCPP_HAS_WIDE_CHARACTERS", "-D_LIBCPP_HAS_NO_STD_MODULES", "-D_LIBCPP_ASSERTION_SEMANTIC_DEFAULT=_LIBCPP_ASSERTION_SEMANTIC_IGNORE", "-D_LIBCPP_PSTL_BACKEND_SERIAL", "-D_LIBCPP_HARDENING_MODE=_LIBCPP_HARDENING_MODE_NONE"]


def orden(leng):
    """(orden, opciones) del servidor de ese lenguaje, o None."""
    if leng == "python":
        return [sys.executable, str(resource("core", "pyls.py")), lib("codigo/ruff")], {}
    if leng in ("c", "cpp", "objective-c"):
        return _clangd()
    for o in OTROS.get(leng, ()):
        p = shlex.split(o)
        if hay(p[0]):
            return [hay(p[0]), *p[1:]], {}


class Servidor:
    def __init__(self, leng, raiz, diag):
        o, op = orden(leng)
        self.leng, self.raiz, self.diag, self.n, self.esp, self.docs, self.cap, self.visto = leng, raiz, diag, 0, {}, {}, {}, {}
        self.c, self.cd = threading.Lock(), threading.Lock()
        env = clean_env() if leng != "python" else {**clean_env(), "PYTHONDONTWRITEBYTECODE": "1"}
        self.p = subprocess.Popen(o, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, cwd=raiz if os.path.isdir(raiz) else None, start_new_session=True)
        threading.Thread(target=self._lee, daemon=True).start()
        td = {"synchronization": {"didSave": True}, "completion": {"completionItem": {"snippetSupport": True, "documentationFormat": ["markdown", "plaintext"], "insertReplaceSupport": False, "labelDetailsSupport": True, "resolveSupport": {"properties": ["documentation", "detail", "additionalTextEdits"]}}}, "hover": {"contentFormat": ["markdown", "plaintext"]}, "signatureHelp": {"signatureInformation": {"documentationFormat": ["markdown", "plaintext"], "parameterInformation": {"labelOffsetSupport": True}}}, "definition": {}, "references": {}, "rename": {}, "formatting": {},
              "documentSymbol": {"hierarchicalDocumentSymbolSupport": True}, "codeAction": {"codeActionLiteralSupport": {"codeActionKind": {"valueSet": ["quickfix", "refactor", "source"]}}}, "publishDiagnostics": {"tagSupport": {"valueSet": [1, 2]}}}
        r = self.pide("initialize", {"processId": os.getpid(), "rootUri": uri(raiz), "rootPath": raiz, "workspaceFolders": [{"uri": uri(raiz), "name": os.path.basename(raiz)}], "capabilities": {"textDocument": td, "workspace": {"configuration": True, "workspaceFolders": True}}, "initializationOptions": op}, 40)
        self.cap = r.get("capabilities") or {}
        self.avisa("initialized", {})

    def vivo(self):
        return self.p.poll() is None

    def _manda(self, d):
        b = json.dumps({"jsonrpc": "2.0", **d}).encode()
        with self.c:
            self.p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(b) + b)
            self.p.stdin.flush()

    def avisa(self, m, p):
        self._manda({"method": m, "params": p})

    def pide(self, m, p, espera=8):
        with self.cd:
            self.n += 1
            n = self.n
            e = self.esp[n] = [threading.Event(), None, None]
        self._manda({"id": n, "method": m, "params": p})
        ok = e[0].wait(espera)
        self.esp.pop(n, None)
        if not ok:
            self.avisa("$/cancelRequest", {"id": n})
            raise TimeoutError("tardó demasiado")
        if e[2]:
            raise RuntimeError(e[2].get("message") or "no se pudo")
        return e[1]

    def _lee(self):
        f = self.p.stdout
        try:
            while True:
                n = 0
                while True:
                    l = f.readline()
                    if not l:
                        raise EOFError
                    if l == b"\r\n":
                        break
                    if l.lower().startswith(b"content-length:"):
                        n = int(l.split(b":")[1])
                m = json.loads(f.read(n))
                if "method" not in m:
                    e = self.esp.get(m.get("id"))
                    if e:
                        e[1], e[2] = m.get("result"), m.get("error")
                        e[0].set()
                elif "id" in m:
                    r = [None] * len(m["params"]["items"]) if m["method"] == "workspace/configuration" else None
                    self._manda({"id": m["id"], "result": r})
                elif m["method"] == "textDocument/publishDiagnostics":
                    u, L = ruta(m["params"]["uri"]), [d for d in m["params"]["diagnostics"] if d.get("code") != "unused-includes"]
                    for d in L:
                        d["message"] = d["message"].replace(" (fix available)", "").split("\n\n")[0]
                    self.visto.setdefault(u, threading.Event()).set()
                    self.diag(u, L)
        except (EOFError, ValueError, OSError):
            for e in list(self.esp.values()):
                e[2] = {"message": "el servidor se detuvo"}
                e[0].set()

    def doc(self, r, v, texto):
        """El servidor ve exactamente lo que está en pantalla."""
        with self.cd:
            a = self.docs.get(r)
            if texto is None or a is not None and a >= v:
                return
            self.docs[r] = v
        if a is None:
            self.visto[r] = threading.Event()
            self.abierto = time.monotonic()
            self.avisa("textDocument/didOpen", {"textDocument": {"uri": uri(r), "languageId": IDS.get(self.leng, self.leng), "version": v, "text": texto}})
        else:
            self.avisa("textDocument/didChange", {"textDocument": {"uri": uri(r), "version": v}, "contentChanges": [{"text": texto}]})

    def listo(self, r, s=6):
        """clangd contesta a medias mientras lee las bibliotecas: la primera vez se le espera."""
        if self.leng in ("c", "cpp", "objective-c") and r in self.visto:
            self.visto[r].wait(s)

    def completa(self, r, p):
        """Los nombres de las bibliotecas llegan un poco después de abrir: si aún no hay nada se insiste."""
        self.listo(r)
        while True:
            x = self.pide("textDocument/completion", p)
            L = x.get("items") if isinstance(x, dict) else x
            if L or self.leng not in ("c", "cpp", "objective-c") or time.monotonic() - self.abierto > 4:
                for i in L or ():
                    i["label"] = i["label"].lstrip(" •")
                return x
            time.sleep(.3)

    def cierra_doc(self, r):
        if self.docs.pop(r, None) is not None:
            self.avisa("textDocument/didClose", {"textDocument": {"uri": uri(r)}})

    def fin(self):
        try:
            self.p.stdin.close()
            self.p.terminate()
            self.p.wait(2)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()


class Lenguas:
    """Un servidor por lenguaje y proyecto, que arranca la primera vez que hace falta."""
    def __init__(self, diag):
        self.diag, self.s, self.c, self.no = diag, {}, threading.Lock(), {}

    @staticmethod
    def familia(l):
        return "cpp" if l in ("c", "objective-c") else l

    def de(self, leng, r):
        k = (self.familia(leng), raiz_de(r))
        with self.c:
            s = self.s.get(k)
            if s and s.vivo():
                return s
            if s:  # se cayó: se levanta otra vez, pero no sin fin
                self.no[k] = self.no.get(k, 0) + 1
            if self.no.get(k, 0) > 3 or not orden(leng):
                return None
            try:
                self.s[k] = s = Servidor(leng, k[1], self.diag)
            except Exception:  # está instalado a medias: se sigue sin él
                self.no[k] = 9
                return None
            return s

    def fin(self):
        for s in self.s.values():
            s.fin()
        self.s = {}
