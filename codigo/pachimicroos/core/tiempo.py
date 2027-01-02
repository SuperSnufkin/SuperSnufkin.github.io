"""Ciudad y clima: Open-Meteo, sin cuenta ni clave. Lo usan Inicio, El Ahora y Clima."""
import time

from core import settings
from core.ui import pedir

# código WMO -> (texto, dibujo)
WMO = {0: ("Despejado", "sol"), 1: ("Casi despejado", "sol"), 2: ("Parcialmente nublado", "nubes"),
       3: ("Nublado", "nubes"), 45: ("Niebla", "niebla"), 48: ("Niebla con escarcha", "niebla"),
       51: ("Llovizna ligera", "lluvia"), 53: ("Llovizna", "lluvia"), 55: ("Llovizna densa", "lluvia"),
       56: ("Llovizna helada", "lluvia"), 57: ("Llovizna helada", "lluvia"), 61: ("Lluvia ligera", "lluvia"),
       63: ("Lluvia", "lluvia"), 65: ("Lluvia fuerte", "lluvia"), 66: ("Lluvia helada", "lluvia"),
       67: ("Lluvia helada", "lluvia"), 71: ("Nieve ligera", "nieve"), 73: ("Nieve", "nieve"),
       75: ("Nieve fuerte", "nieve"), 77: ("Granos de nieve", "nieve"), 80: ("Chubascos ligeros", "lluvia"),
       81: ("Chubascos", "lluvia"), 82: ("Chubascos fuertes", "lluvia"), 85: ("Chubascos de nieve", "nieve"),
       86: ("Chubascos de nieve", "nieve"), 95: ("Tormenta", "tormenta"), 96: ("Tormenta con granizo", "tormenta"),
       99: ("Tormenta con granizo", "tormenta")}
ICONO = {"sol": "sol", "nubes": "clima", "niebla": "nube", "lluvia": "gota", "nieve": "estrella", "tormenta": "rayo"}
_cache = {}


def ciudad():
    return dict(nombre=settings.get("city_name"), lat=settings.get("city_lat"), lon=settings.get("city_lon"),
                tz=settings.get("city_tz"))


def fijar(c, auto=False):
    settings.set("city_name", c["nombre"])
    settings.set("city_lat", c["lat"])
    settings.set("city_lon", c["lon"])
    settings.set("city_tz", c.get("tz") or "auto")
    settings.set("city_auto", auto)


def buscar(nombre, n=8):
    r = pedir("https://geocoding-api.open-meteo.com/v1/search", dict(name=nombre, count=n, language="es")).json()
    return [dict(nombre=x["name"], lat=x["latitude"], lon=x["longitude"], tz=x.get("timezone"),
                 region=", ".join(y for y in (x.get("admin1"), x.get("country")) if y)) for x in r.get("results") or []]


def ubicar():
    """Ciudad aproximada según la conexión. Solo se pregunta si el usuario la dejó en automático."""
    for url, f in (("https://ipwho.is/?lang=es", lambda d: (d["city"], d["latitude"], d["longitude"], d["timezone"]["id"])),
                   ("https://ipapi.co/json/", lambda d: (d["city"], d["latitude"], d["longitude"], d["timezone"]))):
        try:
            n, la, lo, tz = f(pedir(url, timeout=7).json())
            return dict(nombre=n, lat=la, lon=lo, tz=tz)
        except Exception:
            continue
    return None


def _con_cache(clave, seg, f):
    t, v = _cache.get(clave, (0, None))
    if v is None or time.time() - t > seg:
        v = f()
        _cache[clave] = (time.time(), v)
    return v


def clima(c, dias=7):
    def f():
        return pedir("https://api.open-meteo.com/v1/forecast", dict(
            latitude=c["lat"], longitude=c["lon"], timezone=c.get("tz") or "auto", forecast_days=dias,
            current="temperature_2m,apparent_temperature,relative_humidity_2m,dew_point_2m,weather_code,is_day,"
                    "wind_speed_10m,wind_direction_10m,precipitation,surface_pressure",
            hourly="temperature_2m,precipitation_probability,precipitation,weather_code,uv_index",
            daily="weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset,"
                  "uv_index_max")).json()
    return _con_cache(("clima", round(c["lat"], 3), round(c["lon"], 3)), 600, f)


def aire(c):
    def f():
        return pedir("https://air-quality-api.open-meteo.com/v1/air-quality", dict(
            latitude=c["lat"], longitude=c["lon"], current="us_aqi,pm2_5,pm10,ozone", timezone="auto")).json()["current"]
    return _con_cache(("aire", round(c["lat"], 3), round(c["lon"], 3)), 1800, f)


def nivel_aire(v):
    for lim, t, c in ((50, "buena", "Buen día para salir."), (100, "aceptable", "Bien para casi todos."),
                      (150, "mala para sensibles", "Si tienes asma, ejercicio ligero."),
                      (200, "mala", "Mejor ejercicio en interiores."), (300, "muy mala", "Evita estar afuera.")):
        if v <= lim:
            return t, c
    return "peligrosa", "Quédate en interiores."


def viento(g):
    return ["norte", "noreste", "este", "sureste", "sur", "suroeste", "oeste", "noroeste"][round(g / 45) % 8]
