"""Ayuda para escribir Python: un servidor de lenguaje (LSP) hecho con Jedi y Ruff.

PachiCode lo arranca en otro proceso, así la ventana nunca espera.
    python3 core/pyls.py /ruta/a/ruff
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

import jedi

jedi.settings.case_insensitive_completion = True
RUFF = sys.argv[1] if len(sys.argv) > 1 else shutil.which("ruff")
CLASE = {"module": 9, "class": 7, "instance": 6, "function": 3, "param": 6, "path": 17, "keyword": 14, "property": 10, "statement": 6}
SIMB = {"module": 2, "class": 5, "instance": 13, "function": 12, "param": 13, "property": 7, "statement": 13}
# reglas que avisan de errores de verdad; el estilo se arregla con «Dar formato»
REGLAS = "E9,F,B006,B018,PLE,W605"
AVISO = {"F401": "«{}» se importa pero no se usa", "F841": "La variable «{}» no se usa", "F821": "«{}» no está definido", "F811": "«{}» ya estaba definido más arriba", "F541": "Este f-string no tiene nada que sustituir", "F632": "Para comparar textos o números usa == y no is", "B006": "No uses una lista o diccionario como valor por defecto: se comparte entre llamadas"}
# los errores de escritura más comunes, en español
DICHO = (("Expected an identifier", "Aquí falta un nombre"), ("Expected an expression", "Aquí falta un valor o una expresión"), ("Expected an indented block after", "Falta el bloque con sangría después de"), ("Unexpected indentation", "Esta línea tiene sangría de más"), ("unindent does not match any outer indentation level", "La sangría no coincide con ningún bloque"), ("missing closing quote in string literal", "Falta cerrar las comillas"), ("unterminated triple-quoted string", "Falta cerrar las comillas triples"), ("unexpected EOF while parsing", "El archivo termina antes de tiempo: falta cerrar algo"), ("Expected a statement", "Aquí falta una instrucción"), ("Expected ", "Se esperaba "), (", found ", " y hay "), ("newline", "un salto de línea"), ("end of file", "el fin del archivo"))
docs, entornos = {}, {}


def dicho(m):
    for a, b in DICHO:
        m = m.replace(a, b)
    return m


def uri(r):
    return "file://" + quote(str(r))


def ruta(u):
    return unquote(urlparse(u).path)


def manda(**k):
    b = json.dumps({"jsonrpc": "2.0", **k}).encode()
    sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(b) + b)
    sys.stdout.buffer.flush()


def entorno(raiz):
    """El Python del proyecto si tiene uno propio, el del sistema, o el que viene incluido."""
    if raiz not in entornos:
        e = None
        for d in (".venv", "venv", "env"):
            if os.path.exists(os.path.join(raiz, d, "bin", "python")):
                e = e or _prueba(os.path.join(raiz, d), True)
        s = shutil.which("python3")
        e = e or s and _prueba(s, False) or jedi.InterpreterEnvironment()
        entornos[raiz] = e
    return entornos[raiz]


def _prueba(r, v):
    try:
        e = jedi.create_environment(r, safe=False)
        e.get_sys_path()
        return e
    except Exception:
        return None


def raiz_de(r):
    for p in Path(r).parents:
        if any((p / x).exists() for x in ("pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", ".git", ".venv", "venv")):
            return str(p)
    return str(Path(r).parent)


def guion(u):
    r = ruta(u)
    d = raiz_de(r)
    return jedi.Script(docs.get(u) or "", path=r, environment=entorno(d), project=jedi.Project(d, added_sys_path=[str(Path(r).parent)]))


def lc(p):
    return p["position"]["line"] + 1, p["position"]["character"]


def ran(l, c, l2, c2):
    return {"start": {"line": l, "character": c}, "end": {"line": l2, "character": c2}}


def lugar(n):
    return {"uri": uri(n.module_path), "range": ran(n.line - 1, n.column, n.line - 1, n.column + len(n.name))}


def doc_de(n, corto=False):
    try:
        t = n.docstring(raw=True)
    except Exception:
        return ""
    return t[:400] if corto else t[:4000]


def completa(p):
    u, (l, c) = p["textDocument"]["uri"], lc(p)
    lin = (docs.get(u) or "").split("\n")[l - 1] if docs.get(u) else ""
    antes = lin[:c]
    r = []
    decl = re.match(r"\s*(async\s+)?(def|class)\s+\w*$", antes)
    if decl:
        return {"isIncomplete": False, "items": []}
    for i, n in enumerate(guion(u).complete(l, c, fuzzy=False)[:400]):
        k = CLASE.get(n.type, 6)
        nom = n.name_with_symbols
        x = {"label": nom, "kind": k, "sortText": f"{'z' if n.name.startswith('__') else 'y' if n.name.startswith('_') else 'a'}{i:04}", "data": [u, l, c, n.name]}
        pre = n.get_completion_prefix_length()
        x["textEdit"] = {"range": ran(l - 1, c - pre, l - 1, c), "newText": nom}
        if n.type == "function" and lin[c:c + 1] != "(" and not re.match(r"\s*(from|import|@)", antes):
            x["textEdit"]["newText"], x["insertTextFormat"] = nom.replace("$", "\\$") + "($0)", 2
            x["command"] = {"command": "parametros"}
        r.append(x)
    ult[:] = [u, {}]
    return {"isIncomplete": False, "items": r}


ult = ["", {}]


def resuelve(x):
    """El detalle se pide hasta que se mira: así la lista sale de inmediato."""
    u, l, c, nom = x["data"]
    if not ult[1].get((l, c)):
        ult[1].clear()
        ult[1][(l, c)] = {n.name: n for n in guion(u).complete(l, c)}
    n = ult[1][(l, c)].get(nom)
    if n:
        try:
            f = n.get_signatures()
            x["detail"] = f[0].to_string() if f else n.description
        except Exception:
            x["detail"] = n.type
        x["documentation"] = {"kind": "plaintext", "value": doc_de(n)}
    return x


def encima(p):
    L = guion(p["textDocument"]["uri"]).help(*lc(p))
    for n in L[:1]:
        try:
            f = [s.to_string() for s in n.get_signatures()]
        except Exception:
            f = []
        cab = ("class " if n.type == "class" else "def " if n.type == "function" else "") + f[0] if f else n.description
        d = doc_de(n)
        return {"contents": {"kind": "markdown", "value": f"```python\n{cab}\n```\n" + (f"\n```text\n{d}\n```" if d else "")}}


def firmas(p):
    L = guion(p["textDocument"]["uri"]).get_signatures(*lc(p))
    if L:
        return {"signatures": [{"label": s.to_string(), "documentation": doc_de(s, True), "parameters": [{"label": q.to_string()} for q in s.params]} for s in L], "activeSignature": 0, "activeParameter": L[0].index or 0}


def define(p):
    return [lugar(n) for n in guion(p["textDocument"]["uri"]).goto(*lc(p), follow_imports=True, follow_builtin_imports=True) if n.module_path and n.line]


def usos(p):
    return [lugar(n) for n in guion(p["textDocument"]["uri"]).get_references(*lc(p)) if n.module_path and n.line]


def renombra(p):
    u = p["textDocument"]["uri"]
    s = guion(u)
    L = [n for n in s.get_references(*lc(p), include_builtins=False) if n.module_path and n.line]
    d = raiz_de(ruta(u))
    if not L:
        raise ValueError("Ahí no hay un nombre que se pueda cambiar")
    if any(not str(n.module_path).startswith(d) for n in L if n.is_definition()):
        raise ValueError("Ese nombre es de una biblioteca, no de tu proyecto")
    c = {}
    for n in L:
        x = lugar(n)
        c.setdefault(x["uri"], []).append({"range": x["range"], "newText": p["newName"]})
    return {"changes": c}


def simbolos(p):
    def pon(n, prof):
        a, b = n.get_definition_start_position() or (n.line, n.column), n.get_definition_end_position() or (n.line, n.column + len(n.name))
        met = n.type == "function" and prof
        x = {"name": n.name, "kind": 6 if met else 14 if n.type == "statement" and n.name.isupper() else SIMB.get(n.type, 13), "range": ran(a[0] - 1, a[1], b[0] - 1, b[1]), "selectionRange": ran(n.line - 1, n.column, n.line - 1, n.column + len(n.name)), "children": []}
        if n.type == "class":
            vistos = set()
            for h in n.defined_names():
                if h.type in ("function", "class", "property") or h.type == "statement" and h.name not in vistos:
                    vistos.add(h.name)
                    x["children"].append(pon(h, 1))
        return x
    r, vistos = [], set()
    for n in guion(p["textDocument"]["uri"]).get_names(all_scopes=False, definitions=True):
        if n.type == "module" or n.type == "statement" and n.name in vistos or _importado(n):
            continue
        vistos.add(n.name)
        r.append(pon(n, 0))
    return r


def _importado(n):
    return n.get_line_code().lstrip().startswith(("import ", "from "))


def ruff(u, *a):
    return subprocess.run([RUFF, *a, "--stdin-filename", ruta(u), "-"], input=docs[u].encode(), capture_output=True, timeout=10, cwd=os.path.dirname(ruta(u)) if os.path.isdir(os.path.dirname(ruta(u))) else None)


def revisa(u):
    if not RUFF or u not in docs:
        return
    r = ruff(u, "check", "--no-cache", "--exit-zero", "--output-format", "json", "--select", REGLAS)
    L = []
    for x in json.loads(r.stdout or b"[]"):
        cod = x.get("code") or ""
        n = re.search(r"`([^`]+)`", x["message"])
        m = AVISO[cod].format(n[1] if n else "") if cod in AVISO else re.sub(r"`([^`]*)`", r"«\1»", dicho(x["message"]))
        a, b = x["location"], x["end_location"]
        d = {"range": ran(a["row"] - 1, a["column"] - 1, b["row"] - 1, b["column"] - 1), "message": m, "code": cod, "source": "Python", "severity": 2 if cod in ("F401", "F841", "F541", "B006", "B018", "F811") else 1}
        if cod in ("F401", "F841"):
            d["tags"] = [1]
        if x.get("fix"):
            d["data"] = {"t": "Quitar lo que no se usa" if cod in ("F401", "F841") else "Arreglar", "e": [{"range": ran(e["location"]["row"] - 1, e["location"]["column"] - 1, e["end_location"]["row"] - 1, e["end_location"]["column"] - 1), "newText": e["content"]} for e in x["fix"]["edits"]]}
        L.append(d)
    manda(method="textDocument/publishDiagnostics", params={"uri": u, "diagnostics": L})


def arreglos(p):
    u = p["textDocument"]["uri"]
    r = [{"title": d["data"]["t"] + f": {d['message']}", "kind": "quickfix", "diagnostics": [d], "edit": {"changes": {u: d["data"]["e"]}}} for d in p["context"]["diagnostics"] if d.get("data")]
    return r


def formato(p):
    u = p["textDocument"]["uri"]
    r = ruff(u, "format", "--no-cache", "--line-length", "100")
    if r.returncode:
        raise ValueError("No se puede dar formato mientras haya un error de escritura")
    t = r.stdout.decode()
    return [] if t == docs[u] else [{"range": ran(0, 0, docs[u].count("\n") + 1, 0), "newText": t}]


HACE = {"textDocument/completion": completa, "completionItem/resolve": resuelve, "textDocument/hover": encima, "textDocument/signatureHelp": firmas, "textDocument/definition": define, "textDocument/references": usos, "textDocument/rename": renombra, "textDocument/documentSymbol": simbolos, "textDocument/formatting": formato, "textDocument/codeAction": arreglos,
        "initialize": lambda p: {"capabilities": {"textDocumentSync": 1, "completionProvider": {"triggerCharacters": ["."], "resolveProvider": True}, "signatureHelpProvider": {"triggerCharacters": ["(", ","]}, **{k + "Provider": True for k in "hover definition references rename documentSymbol documentFormatting codeAction".split()}}}, "shutdown": lambda p: None}


def main():
    f = sys.stdin.buffer
    while True:
        n = 0
        while True:
            l = f.readline()
            if not l:
                return
            if l == b"\r\n":
                break
            if l.lower().startswith(b"content-length:"):
                n = int(l.split(b":")[1])
        m = json.loads(f.read(n))
        k, p = m.get("method"), m.get("params") or {}
        try:
            if k == "textDocument/didOpen":
                docs[p["textDocument"]["uri"]] = p["textDocument"]["text"]
                revisa(p["textDocument"]["uri"])
            elif k == "textDocument/didChange":
                docs[p["textDocument"]["uri"]] = p["contentChanges"][-1]["text"]
                revisa(p["textDocument"]["uri"])
            elif k == "textDocument/didClose":
                docs.pop(p["textDocument"]["uri"], None)
            elif k == "exit":
                return
            elif "id" in m:
                manda(id=m["id"], result=HACE[k](p))
        except Exception as e:
            if "id" in m:
                manda(id=m["id"], error={"code": -32603, "message": str(e) or type(e).__name__})


if __name__ == "__main__":
    main()
