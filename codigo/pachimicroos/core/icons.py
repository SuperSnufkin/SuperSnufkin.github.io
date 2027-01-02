"""Iconos lineales (SVG) que se pintan con el color del tema. Sustituyen a los emojis."""
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    "inicio": "M3 10l9-7 9 7v11H3z M9 21v-7h6v7",
    "haiku": "M12 20h9 M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z",
    "compila": "M14 6l4 4 M12.5 7.5L4 16a2 2 0 0 0 0 3l1 1a2 2 0 0 0 3 0l8.5-8.5 M11 5l3-2 7 7-2 3-3-1-4-4z",
    "codigo": "M8 7l-5 5 5 5 M16 7l5 5-5 5 M13.5 4.5l-3 15",
    "editor": "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z M14 3v6h6 M8 13h8 M8 17h5",
    "calendario": "M3 5h18v16H3z M3 10h18 M8 3v4 M16 3v4",
    "pomodoro": "M12 9v4l3 2 M10 2h4 M12 22a8 8 0 1 0 0-16 8 8 0 0 0 0 16z",
    "calculadora": "M5 2h14v20H5z M8 6h8v4H8z M8 14h.01 M12 14h.01 M16 14h.01 M8 18h.01 M12 18h.01 M16 18h.01",
    "ahora": "M13 2L3 14h9l-1 8 10-12h-9z",
    "musica": "M9 18V5l12-2v13 M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0z M21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z",
    "grabadora": "M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z M19 10v2a7 7 0 0 1-14 0v-2 M12 19v3",
    "pachiband": "M4 21v-7 M4 10V3 M12 21v-9 M12 8V3 M20 21v-5 M20 12V3 M1 14h6 M9 8h6 M17 16h6",
    "radio": "M3 9h18v12H3z M7 3l10 6 M8 15h.01 M14 13h4 M14 17h4",
    "video": "M3 5h14v14H3z M17 10l5-3v10l-5-3",
    "lector": "M4 19.5A2.5 2.5 0 0 1 6.5 17H20V2H6.5A2.5 2.5 0 0 0 4 4.5z M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5",
    "paint": "M18 2l4 4-11 11-4-4z M7 13l-3 3c-1 1-1 5-2 6 3 0 5 0 6-1l3-3",
    "darkroom": "M3 7h4l2-3h6l2 3h4v13H3z M12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    "watermark": "M12 2.7l5.7 5.7a8 8 0 1 1-11.4 0z",
    "navegador": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M2 12h20 M12 2a15 15 0 0 1 0 20 M12 2a15 15 0 0 0 0 20",
    "mastodon": "M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z",
    "rss": "M4 11a9 9 0 0 1 9 9 M4 4a16 16 0 0 1 16 16 M5 19h.01",
    "traductor": "M5 8l6 6 M4 14l6-6 2-3 M2 5h12 M7 2h1 M22 22l-5-10-5 10 M14 18h6",
    "clima": "M12 2v2 M4.9 4.9l1.4 1.4 M20 12h2 M19.1 4.9l-1.4 1.4 M16 12a4 4 0 0 0-7.6-1.7 M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6z",
    "archivos": "M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
    "contrasenas": "M5 11h14v10H5z M8 11V7a4 4 0 0 1 8 0v4",
    "terminal": "M4 17l6-6-6-6 M12 19h8",
    "co2": "M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10z M2 21c0-3 1.9-5.4 5.1-6",
    "acerca": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 16v-4 M12 8h.01",
    "ajustes": "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
    "tema": "M12 22a10 10 0 1 1 10-10c0 2-2 3-4 3h-2a2 2 0 0 0-1 3.7A2 2 0 0 1 12 22z",
    "buscar": "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M21 21l-4.3-4.3",
    # acciones de la 4.0
    "play": "M7 4l13 8-13 8z",
    "pausa": "M8 5v14 M16 5v14",
    "sig": "M5 4l10 8-10 8z M19 5v14",
    "ant": "M19 20L9 12l10-8z M5 19V5",
    "stop": "M6 6h12v12H6z",
    "mas": "M12 5v14 M5 12h14",
    "x": "M6 6l12 12 M18 6L6 18",
    "der": "M9 6l6 6-6 6",
    "izq": "M15 6l-6 6 6 6",
    "abajo": "M6 9l6 6 6-6",
    "arriba": "M6 15l6-6 6 6",
    "cora": "M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-3 4.5 4.5 0 0 1 8 3c0 6-8 11-8 11z",
    "lista": "M8 6h12 M8 12h12 M8 18h12 M4 6h.01 M4 12h.01 M4 18h.01",
    "cuad": "M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M13 13h7v7h-7z",
    "vol": "M4 9v6h4l5 4V5L8 9z M17 9a4 4 0 0 1 0 6",
    "azar": "M3 7h4l10 10h4 M3 17h4l3-3 M14 10l3-3h4 M18 4l3 3-3 3 M18 14l3 3-3 3",
    "rep": "M4 12V9a3 3 0 0 1 3-3h13 M17 3l3 3-3 3 M20 12v3a3 3 0 0 1-3 3H4 M7 21l-3-3 3-3",
    "baja": "M12 4v12 M7 11l5 5 5-5 M5 20h14",
    "sube": "M12 20V8 M7 13l5-5 5 5 M5 4h14",
    "pin": "M9 4h6l-1 6 3 3H7l3-3z M12 13v7",
    "mapa": "M12 21s7-6 7-12a7 7 0 1 0-14 0c0 6 7 12 7 12z M12 11a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
    "deshacer": "M9 7L4 12l5 5 M4 12h10a6 6 0 0 1 6 6",
    "rehacer": "M15 7l5 5-5 5 M20 12H10a6 6 0 0 0-6 6",
    "estrella": "M12 3l2.7 6 6.3.6-4.8 4.3 1.4 6.4L12 17l-5.6 3.3 1.4-6.4L3 9.6 9.3 9z",
    "ojo": "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    "copiar": "M9 9h11v11H9z M5 15H4V4h11v1",
    "escudo": "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z",
    "menu": "M4 7h16 M4 12h16 M4 17h16",
    "puntos": "M5 12h.01 M12 12h.01 M19 12h.01",
    "campana": "M6 9a6 6 0 0 1 12 0c0 6 2 7 2 7H4s2-1 2-7 M10 20h4",
    "tel": "M7 2h10v20H7z M11 18h2",
    "puente": "M7 2h10v20H7z M11 18h2",
    "dividir": "M3 4h18v16H3z M12 4v16",
    "nube": "M7 18a5 5 0 1 1 1-9.9A6 6 0 0 1 19.5 10 4 4 0 0 1 19 18z",
    "recargar": "M20 11a8 8 0 1 0-2 6 M20 5v6h-6",
    "juegos": "M7 8h10a5 5 0 0 1 5 5c0 3-1 5-3 5s-2-3-4-3H9c-2 0-2 3-4 3s-3-2-3-5a5 5 0 0 1 5-5z M8 11v3 M6.5 12.5h3 M16 12h.01 M18 14h.01",
    "sol": "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M12 2v2 M12 20v2 M4 12H2 M22 12h-2 M5 5l1.5 1.5 M17.5 17.5L19 19 M19 5l-1.5 1.5 M6.5 17.5L5 19",
    "gota": "M12 3l5.5 7a7 7 0 1 1-11 0z",
    "curva": "M4 4v16h16 M5 18C10 18 11 6 19 6",
    "mezcla": "M9 14a5 5 0 1 0 0-10 5 5 0 0 0 0 10z M15 20a5 5 0 1 0 0-10 5 5 0 0 0 0 10z",
    "efecto": "M12 3v18 M3 12h18 M6 6l12 12 M18 6L6 18",
    "detalle": "M12 4l9 16H3z",
    "pachicut": "M4 3h16v18H4z M8 3v18 M16 3v18 M4 7.5h4 M4 12h4 M4 16.5h4 M16 7.5h4 M16 12h4 M16 16.5h4",
    "tijera": "M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M8.5 7.5L20 19 M8.5 16.5L20 5",
    "cini": "M5 4v16 M20 12H10 M14 7l-5 5 5 5",
    "cfin": "M19 4v16 M4 12h10 M10 7l5 5-5 5",
    "hielo": "M12 2v20 M3.3 7l17.4 10 M20.7 7L3.3 17 M9 4l3 2 3-2 M9 20l3-2 3 2",
    "rombo": "M12 3l9 9-9 9-9-9z",
    "veloz": "M4 18a9 9 0 1 1 16 0 M12 14l4-5",
    "trans": "M4 5l8 7-8 7z M20 5l-8 7 8 7z",
    "iman": "M5 3v9a7 7 0 0 0 14 0V3h-4v9a3 3 0 0 1-6 0V3z M5 7h4 M15 7h4",
    "recorte": "M6 2v16h16 M2 6h16v16",
    "mascara": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 3v18",
    "lente": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    "B": "M7 4h6a4 4 0 0 1 0 8H7z M7 12h7a4 4 0 0 1 0 8H7z",
    "I": "M10 4h8 M6 20h8 M14 4l-4 16",
    "U": "M7 4v7a5 5 0 0 0 10 0V4 M5 21h14",
    "ali": "M4 6h16 M4 10h10 M4 14h16 M4 18h10",
    "alc": "M4 6h16 M7 10h10 M4 14h16 M7 18h10",
    "ald": "M4 6h16 M10 10h10 M4 14h16 M10 18h10",
    "alj": "M4 6h16 M4 10h16 M4 14h16 M4 18h16",
    "img": "M3 4h18v16H3z M3 16l5-5 4 4 3-3 6 6 M15 9h.01",
    "tabla": "M3 4h18v16H3z M3 10h18 M3 15h18 M10 4v16",
    "enlace": "M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1 M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1",
    "lapiz": "M4 20l1-4L16 5l3 3L8 19z",
    "borrador": "M8 20h12 M4 15L14 5l6 6-9 9H8z",
    "cubo": "M5 11l7-7 8 8-7 7a2 2 0 0 1-3 0l-5-5a2 2 0 0 1 0-3z M4 12h15 M21 17v2",
    "linea": "M5 19L19 5",
    "rect": "M4 6h16v12H4z",
    "elip": "M12 18c5 0 9-3 9-6s-4-6-9-6-9 3-9 6 4 6 9 6z",
    "texto": "M5 6V4h14v2 M12 4v16 M9 20h6",
    "varita": "M5 19L16 8 M14 4v3 M19 9h3 M18 4l2-2 M20 14l1 1",
    "selec": "M4 4h3 M10 4h4 M17 4h3v3 M20 10v4 M20 17v3h-3 M14 20h-4 M7 20H4v-3 M4 14v-4 M4 7V4",
    "aero": "M9 10h6v11H9z M10 10V7h4v3 M17 4h.01 M19 6h.01 M17 8h.01",
    "gotero": "M14 6l4 4 M12 8l4 4-8 8H4v-4z M16 4l4 4",
    "capas": "M12 3l9 5-9 5-9-5z M3 13l9 5 9-5",
    "usb": "M12 3v14 M8 7l4-4 4 4 M7 10v3l5 3 M17 9v3l-5 3 M12 20h.01",
    "reenviar": "M7 4L3 8l4 4 M3 8h11a5 5 0 0 1 5 5v1 M17 20l4-4-4-4",
    "resp": "M9 7L4 12l5 5 M4 12h9a7 7 0 0 1 7 7",
    "persona": "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21c0-5 4-7 8-7s8 2 8 7",
    "ok": "M4 12l5 5L20 6",
    "carro": "M4 16v-4l2-5h12l2 5v4z M7 19v-3 M17 19v-3",
    "arbol": "M12 22v-6 M12 3l6 7h-3l4 6H5l4-6H6z",
    "casa": "M3 10l9-7 9 7v11H3z",
    "rayo": "M13 2L3 14h9l-1 8 10-12h-9z",
    "subt": "M3 5h18v14H3z M6 14h5 M13 14h5 M6 11h3",
    "luna": "M20 14A8 8 0 1 1 10 4a7 7 0 0 0 10 10z",
    "menos": "M5 12h14",
    "negrita": "M7 4h6a4 4 0 0 1 0 8H7z M7 12h7a4 4 0 0 1 0 8H7z",
    "guardar": "M5 3h11l4 4v14H5z M8 3v6h7V3 M8 21v-7h8v7",
    "disco": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 13a1 1 0 1 0 0-2 1 1 0 0 0 0 2z",
    "basura": "M4 7h16 M9 7V4h6v3 M6 7l1 14h10l1-14",
    "sello": "M8 3h8v4c0 2-2 3-2 6h5v4H5v-4h5c0-3-2-4-2-6z M5 21h14",
    "pincel": "M18 2l4 4-11 11-4-4z M7 13l-3 3c-1 1-1 5-2 6 3 0 5 0 6-1l3-3",
    "full": "M4 9V4h5 M15 4h5v5 M20 15v5h-5 M9 20H4v-5",
    "lupa": "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M21 21l-4.3-4.3",
}


def svg(name: str, color: str, width: float = 1.8) -> bytes:
    d = PATHS.get(name, PATHS["acerca"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"><path d="{d}"/></svg>').encode()


def pixmap(name: str, color: str, size: int = 20, width: float = 1.8, ratio: float = 2.0) -> QPixmap:
    px = QPixmap(int(size * ratio), int(size * ratio))
    px.fill(Qt.transparent)
    r = QSvgRenderer(QByteArray(svg(name, color, width)))
    p = QPainter(px)
    r.render(p, QRectF(0, 0, size * ratio, size * ratio))
    p.end()
    px.setDevicePixelRatio(ratio)
    return px


def icon(name: str, color: str, size: int = 20, active_color: str = None) -> QIcon:
    ic = QIcon(pixmap(name, color, size))
    if active_color:
        ic.addPixmap(pixmap(name, active_color, size), QIcon.Normal, QIcon.On)
    return ic
