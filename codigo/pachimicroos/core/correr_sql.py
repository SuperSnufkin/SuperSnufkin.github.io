"""Ejecuta un archivo .sql en una base SQLite vacía (o en la .db del mismo nombre) y muestra las tablas."""
import os
import sqlite3
import sys

r = sys.argv[1]
b = os.path.splitext(r)[0] + ".db"
c = sqlite3.connect(b if os.path.exists(b) else ":memory:")
t, mal = "", 0
for l in open(r, encoding="utf-8").read().splitlines(True) + [";"]:
    t += l
    if not sqlite3.complete_statement(t):
        continue
    q, t = t.strip(), ""
    if not q.strip("; \n"):
        continue
    try:
        k = c.execute(q)
    except sqlite3.Error as e:
        print(f"\033[31mError: {e}\033[0m\n  {q[:200]}")
        mal = 1
        continue
    if k.description:
        f = [[x[0] for x in k.description], *[["NULL" if x is None else str(x) for x in y] for y in k.fetchall()]]
        a = [min(40, max(len(y[i]) for y in f)) for i in range(len(f[0]))]
        for i, y in enumerate(f):
            print("  ".join(x[:40].ljust(n) for x, n in zip(y, a)))
            if not i:
                print("  ".join("─" * n for n in a))
        print(f"({len(f) - 1} filas)\n")
c.commit()
sys.exit(mal)
