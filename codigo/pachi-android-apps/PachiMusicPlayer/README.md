# PachiMusicPlayer

Reproductor de la música que ya tienes en el teléfono. De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3. Android 8.0 o superior.

- **Biblioteca:** canciones, álbumes, artistas y carpetas, con búsqueda que no distingue acentos. La música nueva aparece sola. Se eligen las carpetas y se ignoran los audios cortos.
- **Reproducción:** sin silencio entre canciones cuando el teléfono lo permite, controles en el aviso y en la pantalla de bloqueo, y recuerda la cola y el segundo donde te quedaste.
- **Listas:** favoritas y listas propias, con importar y exportar M3U.
- **Cola:** ver lo que sigue, reordenar, quitar y «tocar después».
- **Letras:** las que trae la canción (MP3, FLAC, M4A, OGG y Opus) o archivos `.lrc`, siguiendo la música.
- **Sonido:** ecualizador de 5 bandas y temporizador para dormir.
- **Nombres:** repara en pantalla los que se leyeron con otro alfabeto (cirílico y UTF-8), sin tocar los archivos.
- **Permisos:** leer audio, avisos y reproducir en segundo plano. No usa internet.

La versión 1.0 era otra app (`com.supersnufkin.pachismusic`), hecha con Compose y Media3. Esta se escribió de nuevo sin bibliotecas externas y se instala aparte. El reproductor original en Python está en [PachisMusicPlayer](https://github.com/SuperSnufkin/PachisMusicPlayer).

Es parte de la familia de apps Pachi. En Opciones se elige el estilo (Terminal, con 8 colores, o Punto) y puede aplicarse a todas a la vez.

## Compilar

Abre la carpeta en Android Studio, espera a que sincronice y pulsa Run. No usa bibliotecas externas. El APK publicado se armó sin Gradle; el proyecto Gradle no se ha probado.

Para que las apps compartan el estilo deben estar firmadas con la misma llave.

## Código

- `app/src/main/java`: parte nativa en Kotlin. La carpeta `comun` es igual en todas las apps de la familia.
- `app/src/main/assets`: interfaz.

## Créditos

Tipografías Figtree y JetBrains Mono (SIL OFL 1.1; las licencias están en `assets`). 
