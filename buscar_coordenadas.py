import os
import re
from threading import Lock
from time import monotonic, sleep
from unicodedata import combining, normalize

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
        "es_direccion": lugar.get("category") == "highway" or lugar.get("addresstype") in
        {"road", "house", "city", "town", "village", "municipality", "postcode", "country"},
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


def clave_texto(texto):
    return " ".join(normalize("NFKC", texto).casefold().split())


def coincide_nombre(nombre, lugar):
    if lugar.get("es_direccion"):
        return False
    # Admite variantes de acentos y sufijos de sucursal, pero exige el nombre completo.
    def palabras(texto):
        normalizado = normalize("NFKD", texto.casefold())
        return " ".join(re.findall(r"[^\W_]+", "".join(c for c in normalizado if not combining(c))))

    buscado = palabras(nombre)
    encontrado = palabras(lugar["nombre"])
    return bool(buscado) and f" {buscado} " in f" {encontrado} "


def buscar_lugar(nombre, direccion, ciudad):
    """Prueba hasta tres consultas distintas y se detiene al encontrar candidatos."""
    partes = [parte.strip() for parte in direccion.split(",") if parte.strip()]
    sin_codigo_postal = [partes[0], *(
        re.sub(r"^\d{4}(?:-\d{3}|\d)(?:\s+|$)", "", parte)
        for parte in partes[1:]
    )] if partes else []
    if ciudad and clave_texto(ciudad) not in {clave_texto(p) for p in sin_codigo_postal}:
        partes.append(ciudad)
        sin_codigo_postal.append(ciudad)
    ubicacion = ", ".join(partes)
    simplificada = ", ".join(filter(None, sin_codigo_postal))
    consultas = dict.fromkeys(filter(None, (
        ", ".join(filter(None, (nombre, ubicacion))),
        ubicacion if direccion else "",
        simplificada if direccion else "",
    )))
    for intento, consulta in enumerate(consultas):
        resultados = buscar_coordenadas(consulta)
        if nombre and intento == 0:
            resultados = [lugar for lugar in resultados if coincide_nombre(nombre, lugar)]
        if resultados:
            return [
                {**lugar, "aproximada": not nombre or intento > 0}
                for lugar in resultados
            ]
    return []


def validar_coordenadas(latitud, longitud):
    if latitud is None or longitud is None:
        return False
    return -90 <= latitud <= 90 and -180 <= longitud <= 180


if __name__ == "__main__":
    for lugar in buscar_coordenadas("Plaza del Conde de Casal, 6, Madrid, España"):
        print(lugar["nombre"], lugar["latitud"], lugar["longitud"])
