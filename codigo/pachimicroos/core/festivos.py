"""Festivos y días señalados de México."""
import datetime as dt


def _lunes(a, m, n):
    d = dt.date(a, m, 1)
    return d + dt.timedelta(days=(7 - d.weekday()) % 7 + 7 * (n - 1))


def _pascua(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e, g = b // 4, b % 4, (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    k = (32 + 2 * e + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    x = h + k - 7 * m + 114
    return dt.date(y, x // 31, x % 31 + 1)


_FIJOS = {(1, 1): "Año Nuevo", (1, 6): "Día de Reyes", (2, 2): "Día de la Candelaria", (2, 14): "San Valentín", (2, 24): "Día de la Bandera",
          (4, 30): "Día del Niño", (5, 1): "Día del Trabajo", (5, 5): "Batalla de Puebla", (5, 10): "Día de las Madres",
          (9, 16): "Independencia de México", (11, 1): "Día de Todos los Santos", (11, 2): "Día de Muertos", (12, 12): "Virgen de Guadalupe",
          (12, 24): "Nochebuena", (12, 25): "Navidad", (12, 31): "Fin de año"}


def de(d):
    if (d.month, d.day) in _FIJOS:
        return _FIJOS[(d.month, d.day)]
    if d == _lunes(d.year, 2, 1):
        return "Día de la Constitución"
    if d == _lunes(d.year, 3, 3):
        return "Natalicio de Benito Juárez"
    if d == _lunes(d.year, 11, 3):
        return "Revolución Mexicana"
    n = (d - _pascua(d.year)).days
    return {-3: "Jueves Santo", -2: "Viernes Santo", 0: "Domingo de Pascua"}.get(n)
