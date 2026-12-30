# PachiNotas

Notas y diario con contraseña. De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3. Android 10 o superior.

- **Notas:** texto, listas con casillas, etiquetas, fijar, buscar y papelera de 30 días. Se guardan solas.
- **Adjuntos:** grabaciones de voz, imágenes y enlaces. La vista previa del enlace se arma con su dirección y su título, sin conectarse.
- **Candado y diario:** una contraseña para los dos. AES-256-GCM, PBKDF2 (400,000 vueltas), clave de recuperación y huella opcional. Se cierra al salir de la app y no permite capturas de pantalla.
- **Accesos rápidos:** widget de nota, voz o lista, accesos directos y recibir lo que compartes desde otras apps.
- **Respaldo:** un ZIP. Lo del candado y el diario va cifrado; las demás notas se pueden leer.
- **Límites:** al grabar una nota de voz con candado, el audio existe sin cifrar en la carpeta privada de la app hasta que termina la grabación; después se cifra y se borra.
- **Permisos:** micrófono, huella, avisos e inicio con el teléfono (para el recordatorio). No usa internet.

Es parte de la familia de apps Pachi. En Opciones se elige el estilo (Terminal, con 8 colores, o Punto) y puede aplicarse a todas a la vez.

## Compilar

Abre la carpeta en Android Studio, espera a que sincronice y pulsa Run. No usa bibliotecas externas. El APK publicado se armó sin Gradle; el proyecto Gradle no se ha probado.

Para que las apps compartan el estilo deben estar firmadas con la misma llave.

## Código

- `app/src/main/java`: parte nativa en Kotlin. La carpeta `comun` es igual en todas las apps de la familia.
- `app/src/main/assets`: interfaz.

## Créditos

Tipografías Figtree y JetBrains Mono (SIL OFL 1.1; las licencias están en `assets`). 
