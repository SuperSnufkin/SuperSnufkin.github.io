#!/bin/bash
# Compila los emuladores (Nestopia y Mupen64Plus-Next) para el teléfono y para el emulador de pruebas.
# No toca las carpetas de origen: los objetos van a $SAL.
NDK=${NDK:?Di dónde está el NDK 27: NDK=/ruta}
SRC=${SRC:?Carpeta con nestopia-master y mupen64plus-libretro-nx-develop}
SAL=${SAL:-/tmp/nucleos}
LIB=$(cd "$(dirname "$0")/../app/src/main" && pwd)/jniLibs
mkdir -p "$SAL" "$LIB"
haz() { # nombre, carpeta, abi, opciones
  cd "$2/libretro"
  "$NDK/ndk-build" -j4 NDK_ROOT="$NDK" NDK_PROJECT_PATH="$2/libretro" APP_BUILD_SCRIPT="$2/libretro/jni/Android.mk" NDK_APPLICATION_MK="$2/libretro/jni/Application.mk" APP_PLATFORM=android-29 \
    APP_ABI="$3" NDK_OUT="$SAL/$1" NDK_LIBS_OUT="$SAL/$1-lib" APP_LDFLAGS="-Wl,-z,max-page-size=16384" $4 > "$SAL/$1-$3.log" 2>&1
  mkdir -p "$LIB/$3"
  cp "$SAL/$1-lib/$3/libretro.so" "$LIB/$3/libnucleo_$1.so" && echo "$1 $3 listo" || tail -15 "$SAL/$1-$3.log"
}
for a in ${ABIS:-arm64-v8a x86_64}; do haz nes "$SRC/nestopia-master" $a; done
for a in ${ABIS:-arm64-v8a x86_64}; do haz n64 "$SRC/mupen64plus-libretro-nx-develop" $a GLES3=1; done
ls -la "$LIB"/*
