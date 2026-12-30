# Pachi Android Apps

Ocho apps libres para lo que más se usa en un teléfono: archivos, galería, teclado, calculadora, grabadora, reloj, notas y música. Ninguna pide permiso de internet.

De Israel G. Bistrain y Pachi. Software libre, GNU GPL v3.

| App | Versión | Android |
|---|---|---|
| [PachiArchivos](PachiArchivos/) | 1.0 | 11 o superior |
| [PachiGalería](PachiGaleria/) | 1.0 | 11 o superior |
| [PachiTeclado](PachiTeclado/) | 1.0.1 | 8.0 o superior |
| [PachiCalc](PachiCalc/) | 1.0 | 8.0 o superior |
| [PachiGrabadora](PachiGrabadora/) | 1.0 | 10 o superior |
| [PachiReloj](PachiReloj/) | 1.0.1 | 10 o superior |
| [PachiNotas](PachiNotas/) | 1.0 | 10 o superior |
| [PachiMusicPlayer](PachiMusicPlayer/) | 2.0 | 8.0 o superior |

## Cómo está organizado

Cada carpeta es un proyecto completo de Android Studio, sin bibliotecas externas.

- `app/src/main/java`: la parte nativa, en Kotlin. La carpeta `comun` es la base que comparten las ocho; `medios` es el visor de fotos, videos y RAW que comparten PachiArchivos y PachiGalería.
- `app/src/main/assets`: la interfaz.

Para que las apps compartan el estilo (Terminal o Punto) deben estar firmadas con la misma llave. Los detalles y créditos de cada una están en su README.

Página y descargas: https://supersnufkin.github.io/apps/pachi-android-apps.html
