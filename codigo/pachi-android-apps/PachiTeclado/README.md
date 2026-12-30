# PachiTeclado

Teclado en español que respeta tu privacidad. De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3. Android 8.0 o superior.

- **Escribir:** ñ, acentos, fila de números, símbolos, emojis y emoticones.
- **Ayuda:** sugerencias, autocorrección que se deshace con borrar y palabras aprendidas en el teléfono.
- **Privacidad:** sin permiso de internet. No aprende en contraseñas ni en modo incógnito, y lo aprendido se puede borrar.
- **Permisos:** ninguno.

Es parte de la familia de apps Pachi. En Opciones se elige el estilo (Terminal, con 8 colores, o Punto) y puede aplicarse a todas a la vez.

## Compilar

Abre la carpeta en Android Studio, espera a que sincronice y pulsa Run. No usa bibliotecas externas. El APK publicado se armó sin Gradle; el proyecto Gradle no se ha probado.

Para que las apps compartan el estilo deben estar firmadas con la misma llave.

## Código

- `app/src/main/java`: parte nativa en Kotlin. La carpeta `comun` es igual en todas las apps de la familia.
- `app/src/main/assets`: interfaz.

## Créditos

Tipografías Figtree y JetBrains Mono (SIL OFL 1.1; las licencias están en `assets`). HeliBoard sirvió de referencia de funciones; el código es propio. El diccionario combina las frecuencias de [FrequencyWords](https://github.com/hermitdave/FrequencyWords) (contenido CC BY-SA 4.0) con el diccionario es_MX de LibreOffice (GPL/LGPL/MPL). Los nombres de emojis son de Emojibase (MIT).
