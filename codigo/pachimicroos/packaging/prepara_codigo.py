#!/usr/bin/env python3
"""Arma lo que PachiCode lleva dentro a partir de las descargas oficiales.

    python3 -I packaging/prepara_codigo.py CARPETA_DE_DESCARGAS

La carpeta tiene: mon/ (monaco-editor), emm/ (emmet-monaco-es), gsrc/ (fuente de Geany),
nt/ (@types de Node y React) y w/ (clangd y ruff desempacados). ZIG=carpeta de ziglang.
"""
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "assets/web/codigo"
# nombre en Geany → id en Monaco, cuando no es el mismo en minúsculas
MON = {"C++": "cpp", "C#": "csharp", "CUDA": "cpp", "Arduino": "cpp", "Sh": "shell", "Conf": "ini", "Batch": "bat", "FreeBasic": "vb", "CoffeeScript": "coffeescript", "HCL": "hcl", "Objective-C": "objective-c", "Matlab/Octave": "matlab", "Clojure": "clojure", "Make": "makefile", "JSON": "json", "Markdown": "markdown", "F77": "fortran", "Cython": "python", "Docbook": "xml", "Verilog": "verilog"}
ARCH = {"cpp": "cpp", "csharp": "cs", "shell": "sh", "ini": "conf", "bat": "batch", "vb": "freebasic", "objective-c": "objectivec"}
QUITA = {"None", "Abaqus", "Abc", "SINEX", "CIL", "Zephir", "Genie", "Txt2tags", "Smalltalk", "Cython", "CUDA", "F77", "Docbook"}
NOMBRE = {"shell": "Bash / Shell", "ini": "Configuración", "bat": "Batch", "vb": "BASIC", "makefile": "Makefile", "javascript": "JavaScript", "matlab": "Matlab / Octave", "latex": "LaTeX", "asm": "Ensamblador", "caml": "OCaml", "cpp": "C++"}
# lo que Geany no trae
MAS = {"Vue": ("vue", ["*.vue"]), "Svelte": ("svelte", ["*.svelte"]), "GraphQL": ("graphql", ["*.graphql", "*.gql"]), "Protobuf": ("proto", ["*.proto"]), "Elixir": ("elixir", ["*.ex", "*.exs"]), "F#": ("fsharp", ["*.fsx"]), "Solidity": ("sol", ["*.sol"]), "WGSL": ("wgsl", ["*.wgsl"]), "Handlebars": ("handlebars", ["*.hbs", "*.handlebars"]), "Twig": ("twig", ["*.twig"]), "Pug": ("pug", ["*.pug"]), "MDX": ("mdx", ["*.mdx"])}


def seccion(t, s):
    m = re.search(rf"^\[{re.escape(s)}\]\n(.*?)(?=^\[|\Z)", t, re.M | re.S)
    return dict(x.split("=", 1) for x in (m[1] if m else "").splitlines() if "=" in x and not x.startswith("#"))


def tipos(g):
    ext = seccion((g / "data/filetype_extensions.conf").read_text(), "Extensions")
    defs = {p.name.split(".")[1].lower(): p for p in (g / "data/filedefs").iterdir()}
    con_mon = {p.name for p in (WEB / "vs/basic-languages").iterdir()} | {"json", "objective-c", "coffeescript", "proto", "sol"}
    T = {}
    for n, e in ext.items():
        if n in QUITA:
            continue
        i = MON.get(n, n.lower())
        p = defs.get(ARCH.get(i, i))
        t = p.read_text(errors="replace") if p else ""
        s, k = seccion(t, "settings"), seccion(t, "keywords")
        pats = [x for x in e.split(";") if x and x not in ("*.erb", "config", "*.h" if i == "objective-c" else "", "*.m" if i == "objective-c" else "", "*.vbs", "*.vue")]
        kw = [w for c, v in k.items() if c not in ("docComment", "doccomment", "userdefined") for w in v.split() if re.fullmatch(r"[\w$@.?!-]+", w)]
        if i in T:
            T[i]["p"] += pats
            continue
        T[i] = {"n": NOMBRE.get(i, n), "p": pats, "c": s.get("comment_single", "").replace("\\s", " "), "k": sorted(set(kw))[:2500], "m": i in con_mon}
        if s.get("comment_open"):
            T[i]["b"] = [s["comment_open"], s.get("comment_close", "")]
    for n, (i, e) in MAS.items():
        T[i] = {"n": n, "p": e, "c": "//", "k": [], "m": i in con_mon}
    T["vue"]["m"] = T["svelte"]["m"] = False
    T["plaintext"] = {"n": "Texto", "p": ["*.txt", "*.log", "README", "LICENSE"], "c": "", "k": [], "m": True}
    T["json"]["p"] += ["*.jsonc", "*.webmanifest", ".prettierrc", ".eslintrc", "*.ipynb"]
    T["html"]["p"] += ["*.xhtml"]
    T["ini"]["p"] += [".editorconfig", ".gitconfig", ".npmrc", "*.service", "*.env", ".env", ".gitignore"]
    T["c"]["c"] = T["cpp"]["c"] = "//"
    T["cpp"]["p"].sort(key=lambda x: x in ("*.ino", "*.pde"))
    return T


def etiquetas(r):
    """tags de ctags → [nombre, firma, qué devuelve]"""
    vistos = {}
    for l in r.read_text(errors="replace").splitlines():
        if l.startswith("!") or not l:
            continue
        if "\t" in l:
            n = l.split("\t")[0]
            f = re.search(r"signature:(\([^\t]*\))", l)
            d = re.search(r"typeref:unknown:(\S*)", l)
            k = re.search(r"kind:(\w+)", l)
            x = [n, f[1] if f else "", d[1] if d else "", k[1][0] if k else ""]
        else:
            n = re.split(r"[\xcc-\xff\ufffd]", l)[0]
            x = [n, "", "", ""]
        if re.fullmatch(r"\$?[A-Za-z_]\w*", n) and (n not in vistos or len(x[1]) > len(vistos[n][1])):
            vistos[n] = x
    return sorted(vistos.values())


def copia(a, b, **k):
    if b.exists():
        shutil.rmtree(b)
    shutil.copytree(a, b, **k)


def main(d):
    d = Path(d)
    if os.environ.get("SOLO") == "tipos":
        return json.dump(tipos(d / "gsrc"), open(WEB / "tipos.json", "w"), ensure_ascii=False, separators=(",", ":"))
    copia(d / "mon/min/vs", WEB / "vs", ignore=lambda r, n: [x for x in n if x.startswith("nls.messages.") and ".es." not in x])
    shutil.copy(d / "emm/dist/emmet-monaco.min.js", WEB / "emmet.js")
    json.dump(tipos(d / "gsrc"), open(WEB / "tipos.json", "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump(etiquetas(d / "gsrc/data/tags/std.php.tags"), open(WEB / "php.json", "w"), ensure_ascii=False, separators=(",", ":"))
    paq = WEB / "paquetes"
    for o, n in (("types-node", "@types/node"), ("types-react-dom", "@types/react-dom"), ("types-react-1", "@types/react"), ("csstype", "csstype"), ("undici-types", "undici-types")):
        a = next((d / "nt").glob(o + "*"))
        copia(a, paq / n, ignore=lambda r, l: [x for x in l if not x.endswith((".d.ts", "package.json", "LICENSE")) and not os.path.isdir(os.path.join(r, x)) or x in ("ts5.6", "ts5.7", "ts4.8", "ts5.0")])
    lib = RAIZ / "lib/codigo"
    copia(d / "w/clangd/data/bin", lib / "clangd/bin")
    copia(d / "w/clangd/data/lib", lib / "clangd/lib")
    shutil.copy(next((d / "w").glob("ruff-*.data/scripts/ruff")), lib / "ruff")
    z = os.environ.get("ZIG")
    if z:
        z = Path(z)
        quita = {"docs", "init", "lldb", "build-web", "libtsan", "fuzzer", "fuzzer.zig"}
        inc = {"generic-glibc", "x86_64-linux-gnu", "x86-linux-gnu", "x86-linux-any", "any-linux-any"}

        def ig(r, n):
            q = os.path.relpath(r, z / "lib")
            if q == ".":
                return [x for x in n if x in quita]
            if q == "libc":
                return [x for x in n if x not in ("include", "glibc", "musl")]
            if q == "libc/include":
                return [x for x in n if x not in inc]
            if q == "libc/musl":
                return [x for x in n if x != "libc.S"]
            return []
        copia(z / "lib", lib / "cc/lib", ignore=ig)
        shutil.copy(z / "zig", lib / "cc/zig")
        os.chmod(lib / "cc/zig", 0o755)
    for x in (lib / "clangd/bin/clangd", lib / "ruff"):
        os.chmod(x, 0o755)


if __name__ == "__main__":
    main(sys.argv[1])
