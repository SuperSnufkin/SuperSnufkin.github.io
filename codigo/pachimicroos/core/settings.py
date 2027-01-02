"""Ajustes persistentes de PachiMicroOS (JSON en la carpeta de datos)."""
import json
import os

from core.paths import data_file

DEFAULTS = {
    "theme": "hacker",
    "font_size": 13,
    "open_tabs": ["inicio"],
    "current_tab": "inicio",
    "restore_tabs": True,
    "notifications": True,
    "city_name": "Ciudad de México",
    "city_lat": 19.43,
    "city_lon": -99.13,
    "city_tz": "America/Mexico_City",
    "city_auto": True,
}

_FILE = data_file("settings.json")
_data = None


def _load():
    global _data
    if _data is None:
        _data = dict(DEFAULTS)
        try:
            with open(_FILE, "r", encoding="utf-8") as f:
                _data.update(json.load(f))
        except (OSError, ValueError):
            pass
    return _data


def get(key):
    return _load().get(key, DEFAULTS.get(key))


def set(key, value):  # noqa: A001 - API simple
    _load()[key] = value
    save()


def save():
    try:
        with open(_FILE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(_load(), f, ensure_ascii=False, indent=2)
        os.replace(_FILE + ".tmp", _FILE)
    except OSError:
        pass
