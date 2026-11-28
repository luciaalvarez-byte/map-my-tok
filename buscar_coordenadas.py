import os
from threading import Lock
from time import monotonic, sleep

import requests

_cache = {}
_bloqueo = Lock()
_ultima_peticion = 0.0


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
                params={"q": consulta, "format": "jsonv2", "limit": 5},
                headers={"User-Agent": "MapMyTok-ProyectoEducativo/1.0"},
                timeout=8,
            )
            respuesta.raise_for_status()
            _cache[clave] = [
                {"nombre": lugar["display_name"], "latitud": float(lugar["lat"]),
                 "longitud": float(lugar["lon"])}
                for lugar in respuesta.json()
            ]
        return _cache[clave]


def validar_coordenadas(latitud, longitud):
    if latitud is None or longitud is None:
        return False
    return -90 <= latitud <= 90 and -180 <= longitud <= 180


if __name__ == "__main__":
    for lugar in buscar_coordenadas("Plaza del Conde de Casal, 6, Madrid, España"):
        print(lugar["nombre"], lugar["latitud"], lugar["longitud"])
