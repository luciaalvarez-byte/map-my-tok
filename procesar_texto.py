import re

from probar_tiktok import obtener_descripcion

def extraer_pista_ubicacion(descripcion):
    """Conserva únicamente texto con una señal explícita de ubicación."""
    for linea in (descripcion or "").splitlines():
        coincidencia = re.search(
            r"(?:📍|^\s*(?:ubicación|dirección|ciudad|lugar|dónde)\s*:)\s*([^#💶💰]+)",
            linea, re.IGNORECASE
        )
        if coincidencia and (pista := coincidencia[1].strip(" ,.-")):
            return pista[:200]
    return None


if __name__ == "__main__":

    url = "https://www.tiktok.com/@lara_mamaestra/video/7711448032939707680"

    descripcion = obtener_descripcion(url)

    if descripcion:
        lugar = extraer_pista_ubicacion(descripcion)

        if lugar:
            print("Información de ubicación detectada:")
            print(lugar)
        else:
            print("No se ha encontrado una pista de ubicación.")
    else:
        print("No se ha podido obtener la descripción del vídeo.")
