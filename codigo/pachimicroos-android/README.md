# PachiMicroOS 4.0 para Android

El mismo PachiMicroOS de la computadora, hecho de nuevo para el teléfono: 34 apps libres en una sola, con los 8 temas de terminal y la hora Bistrain. Se une por wifi con [PachiMicroOS 4.0.1 de escritorio](../pachimicroos) para seguir tus textos en los dos lados y guardar copias de tus fotos.

Descarga: https://supersnufkin.github.io/apps/pachimicroos.html

Necesita Android 10 o posterior y un procesador ARM de 64 bits. Sin anuncios, sin cuentas y sin rastreadores.

Desarrollado por: Israel G. Bistrain y Pachi (Perrito de peluche)

## Cómo está hecha

- `app/src/main/assets/ui`: la interfaz, en HTML y JavaScript sin bibliotecas.
- `app/src/main/kotlin/org/supersnufkin/pachimicroos`: lo que habla con el teléfono (música, cámara, alarmas, widgets, archivos, Puente, dictado).
- `app/src/main/kotlin/com/supersnufkin`: PachiCut (video) y PachiRAW (fotos RAW).
- `app/src/main/cpp`: la terminal, el revelado RAW y el marco de los emuladores.

## Compilar

Hace falta JDK 17, Gradle 8.14, el SDK de Android 35, el NDK 27.3.13750724 y CMake 3.31.6.

Los archivos grandes no están en este repositorio. Sácalos del APK publicado, desde esta carpeta:

```
unzip PachiMicroOS-4.0-android.apk 'assets/dicta/*' 'assets/libs/py/*' 'assets/libs/trad/*' 'lib/arm64-v8a/libnucleo_*' -d grandes
cp -r grandes/assets/. app/src/main/assets/
mkdir -p app/src/main/jniLibs app/libs && cp -r grandes/lib/. app/src/main/jniLibs/
```

Baja `sherpa-onnx-2.0.4.aar` de https://github.com/k2-fsa/sherpa-onnx/releases y guárdalo como `app/libs/sherpa-onnx.aar`. Después:

```
gradle :app:assembleRelease
```

Para firmar, agrega `-Pfirma=/ruta/firma.properties` con `archivo`, `clave` y `alias`.

Los emuladores también se pueden compilar desde su código con `herramientas/nucleos.sh`: son [Nestopia](https://github.com/libretro/nestopia) y [Mupen64Plus-Next](https://github.com/libretro/mupen64plus-libretro-nx), sin cambios.

## Licencia

GPLv3. Consulta [LICENSE.txt](LICENSE.txt). Las licencias de lo que incluye están en `app/src/main/assets/LICENCIAS.txt`.
