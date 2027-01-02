#!/usr/bin/env bash
# Arma dist/PachiMicroOS-4.0.1-x86_64.AppImage. Sirve en cualquier distro con glibc 2.28 o posterior, sin instalar nada.
#
#   PY=…       Python 3.12 reubicable (python-build-standalone) con requirements.txt instalado
#   BIB=…      carpeta para las bibliotecas; se llena sola la primera vez (paquetes de Ubuntu 18.04 y 20.04)
#   ZIG=…      compilador zig (pip download ziglang)
#   HERR=…     carpeta con «runtime», el arranque oficial (github.com/AppImage/type2-runtime)
#
# Hace falta mksquashfs (squashfs-tools). Antes, una sola vez: packaging/prepara_codigo.py y packaging/prepara_cc.sh (PachiCode) y android/puente/construye.sh.
set -euo pipefail
cd "$(dirname "$0")"
: "${PY:?}" "${BIB:?}" "${ZIG:?}" "${HERR:?}"
V=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' core/paths.py); S=dist/PachiMicroOS-$V-x86_64.AppImage; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p dist build
printf '#!/bin/sh\nexec "%s" cc "$@"\n' "$ZIG" > "$T/cc"; printf '#!/bin/sh\nexec "%s" cc -target x86_64-linux-gnu.2.28 "$@"\n' "$ZIG" > "$T/cc228"; chmod +x "$T"/cc*
[ -d "$BIB/siempre" ] || python3 -I packaging/bibliotecas.py "$BIB" "$T/cc228"
python3 packaging/arma.py "$PY" build/PachiMicroOS.AppDir "$BIB"
# bloques de 1 MB y el nivel máximo: un cuarto menos de tamaño que lo habitual, y se abre igual de rápido
mksquashfs build/PachiMicroOS.AppDir "$T/img" -root-owned -noappend -no-progress -quiet -comp zstd -Xcompression-level 22 -b 1M
cat "$HERR/runtime" "$T/img" > "$S"
python3 packaging/arranque/pon.py "$T/cc" "$HERR/runtime" "$S"
echo "Listo: $S"
