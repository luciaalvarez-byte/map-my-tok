import re

from probar_tiktok import obtener_descripcion

PREFIJO_CALLE = (
    r"\b(?:calle|c/|avenida|av\.?|plaza|paseo|carretera|rua|calçada|travessa|largo|praça|estrada)"
    r"\s+[^,;\n]+?\s+\d+[a-z]?\b"
)
CALLE_INGLESA = (
    r"\b\d+[a-z]?\s+[^,;\n]+?\s+(?:street|road|avenue|lane|drive|square|way|st\.?|rd\.?)\b"
)
TRAMO_CALLE = re.compile(f"{PREFIJO_CALLE}|{CALLE_INGLESA}", re.IGNORECASE)
PISTA = re.compile(
    r"(?:📍|^\s*(ubicación|dirección|lugar|dónde|nome|nombre|name|endereço|address|location|local)\s*:)"
    r"\s*([^#💶💰]+)", re.IGNORECASE
)
NOMBRES_HASHTAG = {"brunchelectronik": "Brunch Electronik"}
CIUDADES_HASHTAG = {
    "madrid": "Madrid", "barcelona": "Barcelona", "valencia": "Valencia",
    "sevilla": "Sevilla", "lisboa": "Lisboa", "lisbon": "Lisboa",
    "porto": "Porto", "london": "Londres", "londres": "Londres",
}


def extraer_lugar_y_direccion(descripcion):
    """Separa pistas explícitas y tramos reconocibles de calle con portal."""
    nombre = direccion = ""
    for linea in (descripcion or "").splitlines():
        pista = PISTA.search(linea)
        texto = (pista[2] if pista else linea.split("#", 1)[0]).strip(" ,.-")
        etiqueta = (pista[1] or "").casefold() if pista else ""
        if etiqueta in {"nome", "nombre", "name"}:
            nombre = nombre or texto
            continue
        tramo = TRAMO_CALLE.search(texto)
        if tramo and (pista or tramo.start() == 0):
            direccion = direccion or texto[tramo.start():].strip()
            if tramo.start():
                nombre = nombre or texto[:tramo.start()].strip(" ,.-–—:|")
        elif etiqueta in {"dirección", "endereço", "address"}:
            direccion = direccion or texto
        elif pista and etiqueta in {"", "lugar", "local"} and "," not in texto and len(texto.split()) <= 12 and not re.search(r"\d", texto):
            nombre = nombre or texto
    hashtags = dict.fromkeys(re.findall(r"#(\w+)", (descripcion or "").casefold()))
    marcas = {NOMBRES_HASHTAG[tag] for tag in hashtags if tag in NOMBRES_HASHTAG}
    if not nombre and len(marcas) == 1:
        nombre = marcas.pop()
    return nombre, direccion


def extraer_ciudad(descripcion, direccion=""):
    descripcion = descripcion or ""
    explicita = re.search(r"^\s*(?:ciudad|cidade|city)\s*:\s*([^,;\n#]+)", descripcion, re.I | re.M)
    if explicita:
        return explicita[1].strip()
    postal = re.search(r",\s*\d{4}(?:-\d{3}|\d)\s+([^,;\n]+)", direccion)
    if postal:
        return postal[1].strip()
    hashtags = re.findall(r"#(\w+)", descripcion.casefold())
    ciudades = {CIUDADES_HASHTAG[tag] for tag in hashtags if tag in CIUDADES_HASHTAG}
    return ciudades.pop() if len(ciudades) == 1 else ""


def extraer_pista_ubicacion(descripcion):
    nombre, direccion = extraer_lugar_y_direccion(descripcion)
    return ", ".join(filter(None, (nombre, direccion))) or None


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
