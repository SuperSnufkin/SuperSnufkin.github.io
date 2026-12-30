# PachiGrabadora

Grabadora de voz con acceso de un toque. De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3. Android 10 o superior.

- **Grabar:** pausa, seguir, descartar y onda en vivo. Calidad ligera, alta (M4A) o sin pérdida (WAV).
- **Un toque:** botón de ajustes rápidos, widget y acceso directo al mantener presionado el ícono.
- **Escuchar:** avanzar, regresar y velocidad de 0.75× a 2×, también con la pantalla apagada.
- **Orden por fecha:** en `Recordings/PachiGrabadora/AAAA-MM` (`Music/PachiGrabadora` en Android 10 y 11).
- **Permisos:** micrófono, avisos y vibración. No usa internet.

Es parte de la familia de apps Pachi. En Opciones se elige el estilo (Terminal, con 8 colores, o Punto) y puede aplicarse a todas a la vez.

## Compilar

Abre la carpeta en Android Studio, espera a que sincronice y pulsa Run. No usa bibliotecas externas. El APK publicado se armó sin Gradle; el proyecto Gradle no se ha probado.

Para que las apps compartan el estilo deben estar firmadas con la misma llave.

## Código

- `app/src/main/java`: parte nativa en Kotlin. La carpeta `comun` es igual en todas las apps de la familia.
- `app/src/main/assets`: interfaz.

## Créditos

Tipografías Figtree y JetBrains Mono (SIL OFL 1.1; las licencias están en `assets`). Fossify sirvió de referencia de funciones; el código es propio.
