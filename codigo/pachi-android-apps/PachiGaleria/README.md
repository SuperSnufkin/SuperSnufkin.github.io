# PachiGaleria

Galería de fotos y videos con RAW y álbum cifrado. De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3. Android 11 o superior.

- **Ver:** fotos, videos y RAW por fecha o por álbum, favoritos y papelera.
- **Información:** cámara, lente, diafragma, velocidad, ISO, focal, ubicación y más; en video, duración, resolución, cuadros y códec.
- **Candado:** AES-256-GCM con contraseña (PBKDF2, 400,000 vueltas) y clave de recuperación. Se cierra al salir. Respaldo cifrado.
- **Permisos:** fotos, videos y su ubicación. No usa internet.

Es parte de la familia de apps Pachi. En Opciones se elige el estilo (Terminal, con 8 colores, o Punto) y puede aplicarse a todas a la vez.

## Compilar

Abre la carpeta en Android Studio, espera a que sincronice y pulsa Run. No usa bibliotecas externas. El APK publicado se armó sin Gradle; el proyecto Gradle no se ha probado.

Para que las apps compartan el estilo deben estar firmadas con la misma llave.

## Código

- `app/src/main/java`: parte nativa en Kotlin. La carpeta `comun` es igual en todas las apps de la familia.
- `app/src/main/assets`: interfaz.

## Créditos

Tipografías Figtree y JetBrains Mono (SIL OFL 1.1; las licencias están en `assets`). Fossify sirvió de referencia de funciones; el código es propio.
