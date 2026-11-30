import os
from threading import Lock
from time import monotonic, sleep

import requests

_cache = {}
_bloqueo = Lock()
_ultima_peticion = 0.0


def preparar_resultado(lugar):
    datos = lugar.get("address") or {}
    nombre_completo = lugar["display_name"]
    primer_nombre, _, resto = nombre_completo.partition(",")
    nombre = lugar.get("name") or primer_nombre
    ciudad = next((datos[k] for k in ("city", "town", "village", "municipality", "hamlet")
                   if datos.get(k)), "")
    pais = datos.get("country") or ""
    calle = datos.get("road") or datos.get("pedestrian") or datos.get("footway")
    direccion = ", ".join(filter(None, (calle, datos.get("house_number")))) if calle else ""
    if not direccion:
        fragmentos = resto.split(",") if nombre == primer_nombre else nombre_completo.split(",")
        direccion = ", ".join(parte for fragmento in fragmentos
                              if (parte := fragmento.strip()) and parte not in {ciudad, pais})
    return {
        "nombre": nombre,
        "direccion": direccion,
        "ciudad": ciudad,
        "pais": pais,
        "latitud": float(lugar["lat"]),
        "longitud": float(lugar["lon"]),
    }


def buscar_coordenadas(direccion):
    """Devuelve hasta cinco candidatos de una búsqueda explícita."""
    global _ultima_peticion
    consulta = " ".join(direccion.split())
    if not consulta:
        return []

    servicio = os.environ.get("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")
    clave = servicio, consulta.casefold()
    with _bloqueo:
        if clave not in _cache:
            sleep(max(0, 1.1 - (monotonic() - _ultima_peticion)))
            _ultima_peticion = monotonic()
            respuesta = requests.get(
                servicio,
                params={"q": consulta, "format": "jsonv2", "limit": 5,
                        "addressdetails": 1, "accept-language": "es"},
                headers={"User-Agent": "MapMyTok-ProyectoEducativo/1.0"},
                timeout=8,
            )
            respuesta.raise_for_status()
            _cache[clave] = [preparar_resultado(lugar) for lugar in respuesta.json()]
        return _cache[clave]


def validar_coordenadas(latitud, longitud):
    if latitud is None or longitud is None:
        return False
    return -90 <= latitud <= 90 and -180 <= longitud <= 180


if __name__ == "__main__":
    for lugar in buscar_coordenadas("Plaza del Conde de Casal, 6, Madrid, España"):
        print(lugar["nombre"], lugar["latitud"], lugar["longitud"])
