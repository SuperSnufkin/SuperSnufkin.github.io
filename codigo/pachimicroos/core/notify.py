"""Notificaciones del sistema (bandeja) para Pomodoro, Radio, etc."""
from PySide6.QtWidgets import QSystemTrayIcon

from core import settings

_tray = None


def init(tray: QSystemTrayIcon):
    global _tray
    _tray = tray


def notify(title: str, message: str, ms: int = 6000) -> bool:
    """Muestra una notificación nativa. Devuelve False si no se pudo (sin bandeja o desactivadas)."""
    if not settings.get("notifications"):
        return False
    if _tray is None or not QSystemTrayIcon.isSystemTrayAvailable():
        return False
    _tray.showMessage(title, message, _tray.icon(), ms)
    return True
