#!/bin/bash
# Construye y firma Puente Pachi sin Gradle: aapt2, javac, dalvik-exchange, zipalign y apksigner (paquetes de Debian/Ubuntu).
# Uso: LLAVE=ruta.jks CLAVE=archivo_con_la_contraseña ANDROID_JAR=android.jar [MARCO=recursos.apk] android/puente/construye.sh
set -euo pipefail
cd "$(dirname "$0")"; RAIZ=$(cd ../.. && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
unset JAVA_TOOL_OPTIONS _JAVA_OPTIONS
mkdir -p "$W/assets" "$W/gen" "$W/cls" "$W/dex"
cp "$RAIZ/assets/puente/index.html" "$RAIZ/assets/puente/icono.png" "$W/assets/"; cp "$RAIZ/assets/puente/jetbrains.woff2" "$W/assets/letra.woff2"
aapt2 compile --dir res -o "$W/res.zip"
aapt2 link -o "$W/a.apk" -I "${MARCO:-$ANDROID_JAR}" --manifest AndroidManifest.xml -A "$W/assets" --java "$W/gen" --min-sdk-version 29 --target-sdk-version 35 "$W/res.zip"
javac -nowarn -Xlint:-options --release 8 -encoding UTF-8 -cp "$ANDROID_JAR" -d "$W/cls" $(find java "$W/gen" -name '*.java')
dalvik-exchange --dex --min-sdk-version=29 --output="$W/dex/classes.dex" "$W/cls"
(cd "$W/dex" && zip -qX "$W/a.apk" classes.dex)
zipalign -f -p 4 "$W/a.apk" "$W/b.apk"
apksigner sign --ks "$LLAVE" --ks-pass "file:$CLAVE" --min-sdk-version 29 --out "$RAIZ/assets/puente/puente-pachi.apk" "$W/b.apk"
rm -f "$RAIZ/assets/puente/puente-pachi.apk.idsig"
apksigner verify --print-certs "$RAIZ/assets/puente/puente-pachi.apk" | head -3; ls -la "$RAIZ/assets/puente/puente-pachi.apk"
