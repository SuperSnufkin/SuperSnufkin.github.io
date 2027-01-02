#!/bin/bash
# Compila una vez libc++ con el compilador incluido: así compilar C++ sin gcc no la prepara en cada equipo.
# Uso: packaging/prepara_cc.sh   (después de prepara_codigo.py)
set -e
D=$(cd "$(dirname "$0")/../lib/codigo/cc" && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cd "$W"
T="-target x86_64-linux-gnu.2.31"; export ZIG_GLOBAL_CACHE_DIR=$W/a ZIG_LOCAL_CACHE_DIR=$W/a
printf '#include <iostream>\nint main(){std::cout<<1;}\n' > a.cpp; 
"$D/zig" c++ $T -g a.cpp -o a1
mkdir -p "$D/cxx"
for l in libc++ libc++abi libunwind; do
  mkdir $l; python3 -I - "$(find a/o -name $l.a | head -1)" $l <<'P'
import os, sys
b, i, nn, n = open(sys.argv[1], "rb").read(), 8, b"", 0
while i < len(b):
    h = b[i:i + 60]; m, s = h[:16].decode().strip(), int(h[48:58]); d = b[i + 60:i + 60 + s]; i += 60 + s + (s & 1)
    if m == "//":
        nn = d
    elif m not in ("/", "/SYM64/"):
        if m[0] == "/":
            k = int(m[1:]); m = nn[k:nn.index(b"\n", k)].decode()
        n += 1; open(os.path.join(sys.argv[2], f"{n:03}_" + os.path.basename(m.rstrip("/"))), "wb").write(d)
P
  strip -g $l/*.o; rm -f "$D/cxx/$l.a"; (cd $l && ar rcsD "$D/cxx/$l.a" ./*.o)
done
