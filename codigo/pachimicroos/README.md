# PachiMicroOS 4.0

PachiMicroOS es un entorno ligero y modular que reúne 28 aplicaciones libres en una sola ventana: escribir, hacer música, editar video, dibujar, navegar, programar y jugar. Creado con Python y Qt.

Desarrollado por: Israel G. Bistrain y Pachi (Perrito de peluche)

![Inicio](PachiMicroOS-captura.png)

## Descargar y usar (no hay que instalar nada)

1. Descarga `PachiMicroOS-4.0-x86_64.AppImage`.
2. Dale permiso de ejecución: clic derecho → Propiedades → Permitir ejecutar, o `chmod +x PachiMicroOS-4.0-x86_64.AppImage`.
3. Ábrelo con doble clic.

Funciona en cualquier distro GNU/Linux de 64 bits (Intel o AMD) con glibc 2.28 o posterior: Debian 10, MX Linux 19, Ubuntu 20.04, Linux Mint 20, Fedora 29 y todas las más nuevas. Todo va incluido: Python, Qt, el motor del navegador, los códecs, los instrumentos, el traductor y los emuladores.

Si tu sistema no tiene FUSE, PachiMicroOS se prepara solo la primera vez (ocupa unos 1.5 GB en `~/.cache/PachiMicroOS-app`) y después abre directo.

Tus datos se guardan en `~/.local/share/PachiMicroOS`. Al actualizar desde la 3.0 se conservan.

## Aplicaciones

**Productividad y escritura**
- **Haiku Writer**: poesía 5-7-5 con contador de sílabas y plantillas.
- **Editor de texto**: documentos ODT, PDF y TXT con estilos, tablas, imágenes y corrector en español.
- **PachiCode**: editor de código basado en Geany. Completa, avisa de errores, da formato y ejecuta. Incluye compilador de C y C++.
- **Calendario**, **Pomodoro**, **Calculadora** científica y **El Ahora** (clima, luna, sismos, noticias y la hora Bistrain).

**Audio y música**
- **Música**: tu biblioteca con portadas, letras y ecualizador.
- **Grabadora**: notas de voz con marcas y reducción de ruido.
- **PachiBand**: estudio con 38 instrumentos que se tocan con el teclado, el ratón o MIDI.
- **Radio**: tus estaciones, con historial de canciones y grabación.

**Multimedia y lectura**
- **Video**: series, listas y subtítulos.
- **PachiCut**: editor de video completo, con subtítulos automáticos hechos en tu equipo (la primera vez baja el reconocimiento de voz, 357 MB).
- **Lector**: PDF, EPUB, MOBI, CBZ, FB2 y XPS con notas.
- **Paint**: dibujo con capas; abre archivos de GIMP (.xcf) y Krita (.kra).
- **Darkroom**: revelado de fotos RAW.
- **Watermark**: marca de agua en lote.

**Internet y comunicación**
- **Navegador** con bloqueo de anuncios, **Mastodon**, **RSS**, **Clima** y **Traductor** sin conexión.

**Juegos**
- Abre archivos `.nes`, `.n64`, `.z64` y `.v64` (pon los tuyos: no se incluye ninguno) y ajedrez contra Stockfish.

**Utilidades y sistema**
- **Archivos**: pestañas, vista previa, y abre imágenes, música y video dentro de PachiMicroOS.
- **Contraseñas**: bóveda cifrada (AES-256-GCM y scrypt) con códigos de dos pasos. Importa de Bitwarden, Proton Pass y Firefox.
- **Terminal**: tu shell, en mosaico.
- **Puente**: manda archivos y texto entre tu computadora y tu teléfono Android por wifi, sin nube.
- **Pachi CO2**: tu huella de carbono.

## Novedades de la versión 4.0

- **Buscar en todo** (Ctrl+K): apps, archivos, canciones, haikús, notas del calendario, lo reciente y los temas.
- **Puente con el teléfono**: escanea un código y listo. La app para Android se descarga desde el propio Puente.
- Apps nuevas: PachiCode, PachiCut, Juegos y Puente.
- Todas las apps rediseñadas con los 8 temas de siempre: hacker, ámbar, DOS, red, candy, gold, lime y cyan.
- Un solo AppImage para cualquier distro, sin FUSE ni bibliotecas que instalar.

Atajos: Ctrl+K buscar · Ctrl+W cerrar pestaña · Ctrl+Tab siguiente pestaña · Ctrl+, ajustes.

La versión 4.0 es para GNU/Linux. En Windows sigue disponible la 3.0.

## Puente y privacidad

Con la app de Android la conexión va cifrada. Desde el navegador del teléfono también funciona, pero sin cifrar: úsalo solo en tu wifi. Cada teléfono se une con un código de un solo uso y puedes desunirlo cuando quieras. Si tu sistema tiene cortafuegos, Puente te ofrece un botón para abrirle paso.

PachiMicroOS no rastrea, no muestra anuncios y no depende de programas privativos.

## Ejecutar desde el código fuente

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Las piezas compiladas (`lib/`: emuladores, motor RAW, voces y herramientas de PachiCode) y los modelos del traductor (`assets/trad`) no están en este repositorio. Para sacarlas, ejecuta `./PachiMicroOS-4.0-x86_64.AppImage --appimage-extract` y copia `lib` y `assets/trad` desde `squashfs-root/usr/share/pachimicroos`.

## Compilar

`build_appimage.sh` explica lo que necesita y deja el AppImage en `dist/`. La app de Android está en `android/puente` y se arma con `construye.sh`, sin Gradle.

Autoprueba: `./PachiMicroOS-4.0-x86_64.AppImage --autoprueba carpeta` abre todas las apps, prueba audio, radio, micrófono y navegador, y deja capturas e `informe.txt` en esa carpeta.

## Enlaces

- Blog: https://supersnufkin.github.io/
- Mastodon: @supersnufkin@mastodon.social
- Un café: https://ko-fi.com/supersnufkin

## Licencia

PachiMicroOS está licenciado bajo la Licencia Pública General GNU versión 3 (GPLv3). Consulta [LICENSE.txt](LICENSE.txt). Las licencias de los programas que incluye están en `packaging/licencias` y dentro del AppImage en `usr/share/pachimicroos/licencias`.
