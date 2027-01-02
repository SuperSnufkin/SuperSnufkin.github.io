# Licencias de PachiMicroOS 4.0

PachiMicroOS es software libre bajo la GNU GPL versión 3 (`PachiMicroOS.txt`). Hecho por Israel G. Bistrain y Pachi.
Código fuente: https://git.disroot.org/supersnufkin/PachiMicroOS

El AppImage incluye estas piezas de otras personas. Cada licencia está en esta carpeta; las de Python, en `python/`.

| Pieza | Para qué | Licencia | Código fuente |
|---|---|---|---|
| Python 3.12 (python-build-standalone) | el lenguaje de la suite | PSF-2.0 | https://github.com/astral-sh/python-build-standalone |
| Qt 6.9 y PySide6 | la interfaz | LGPL-3.0 | https://code.qt.io |
| Chromium, dentro de QtWebEngine | Navegador, PachiBand, PachiCode, juegos | BSD y otras | https://code.qt.io/cgit/qt/qtwebengine-chromium.git |
| FFmpeg, x264, x265 y demás códecs (PyAV) | PachiCut | GPL-2.0 o posterior | https://github.com/PyAV-Org/pyav-ffmpeg |
| FFmpeg (en Qt) | Música, Video, Radio | LGPL-2.1 | https://code.qt.io |
| MuPDF / PyMuPDF | Lector, Watermark | AGPL-3.0 | https://github.com/pymupdf/PyMuPDF |
| LibRaw 0.21 y 0.22, libjpeg-turbo, zlib | Darkroom | LGPL-2.1 o CDDL; BSD; zlib | https://www.libraw.org |
| Nestopia UE (libretro) | juegos .nes | GPL-2.0 | https://github.com/libretro/nestopia |
| mupen64plus-next, GLideN64, angrylion | juegos .n64 | GPL-2.0 | https://github.com/libretro/mupen64plus-libretro-nx |
| Stockfish 11 | Ajedrez | GPL-3.0 | https://github.com/official-stockfish/Stockfish/tree/sf_11 |
| python-chess | Ajedrez | GPL-3.0 | https://github.com/niklasf/python-chess |
| eSpeak NG 1.52 | voz que lee | GPL-3.0 | https://github.com/espeak-ng/espeak-ng |
| Modelos de Firefox Translations | Traductor | MPL-2.0 / CC-BY-SA-4.0 | https://github.com/mozilla/firefox-translations-models |
| Tesseract y sus datos | leer texto en imágenes | Apache-2.0 | https://github.com/tesseract-ocr |
| Whisper (modelo), sherpa-onnx, ONNX Runtime, Silero VAD | subtítulos de PachiCut | MIT; Apache-2.0; MIT; MIT | https://github.com/k2-fsa/sherpa-onnx |
| EasyList y EasyPrivacy | bloqueo de anuncios | GPL-3.0 / CC-BY-SA-3.0 | https://easylist.to |
| StevenBlack/hosts | bloqueo de rastreadores | MIT | https://github.com/StevenBlack/hosts |
| Monaco Editor, emmet-monaco-es | PachiCode | MIT | https://github.com/microsoft/monaco-editor |
| Geany (lista de lenguajes y plantillas) | PachiCode | GPL-2.0 o posterior | https://github.com/geany/geany |
| Jedi, parso, Ruff | ayuda de Python en PachiCode | MIT | https://github.com/davidhalter/jedi · https://github.com/astral-sh/ruff |
| clangd (LLVM) | ayuda de C y C++ | Apache-2.0 con excepción LLVM | https://github.com/llvm/llvm-project |
| Zig, libc++, cabeceras de glibc | compilador de C y C++ | MIT; Apache-2.0 con excepción LLVM; LGPL-2.1 | https://ziglang.org |
| Tipos de Node, React, csstype y undici | PachiCode | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped |
| Bibliotecas de sistema (Xlib, NSS, PulseAudio, PortAudio, JACK…) | para no instalar nada | ver `sistema/` | https://packages.ubuntu.com/bionic |
| JetBrains Mono, Inter, Literata, Source Serif, Caveat; DejaVu; Special Elite | letras | OFL-1.1; Bitstream Vera; Apache-2.0 | https://fonts.google.com |

Sonidos de PachiBand: piano Salamander Grand (Alexander Holm, CC BY 3.0); piano eléctrico jRhodes3d (Jeff Learman, CC BY 4.0);
VSCO 2 Community Edition, VCSL, Karoryfer y FreePats (CC0). Se recortaron y comprimieron para esta suite.

Los programas con licencia GPL o LGPL se pueden cambiar por otra versión: con `PachiMicroOS.AppImage --appimage-extract`
se abre la carpeta, se reemplaza la pieza y se ejecuta `AppRun`.
