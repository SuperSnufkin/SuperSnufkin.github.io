"""Genera ui/iconos.js con los mismos trazos que la versión de escritorio. Uso: iconos.py <core/icons.py> [más trazos.json] <salida>"""
import json, re, sys
d = {}
for a in sys.argv[1:-1]:
    s = open(a, encoding="utf-8").read()
    d.update(json.loads(s) if a.endswith(".json") else dict(re.findall(r'^    "(\w+)": "(M[^"]+)"', s, re.M)))
open(sys.argv[-1], "w", encoding="utf-8").write("const IC=" + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(len(d), " ".join(sorted(d)))
