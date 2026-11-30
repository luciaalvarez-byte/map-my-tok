"""Extrae pistas geográficas editables de descripciones de TikTok."""

import re
from unicodedata import category, normalize

from probar_tiktok import obtener_descripcion

CALLE = re.compile(
    r"\b(?:calle|c/|avenida|av\.?|plaza|paseo|carretera|rua|calçada|travessa|largo|praça|estrada)"
    r"\s+[^,;:\n]+?(?:\s*[,]\s*|\s+)(?:n[.º°]+\s*)?\d+[a-z]?\b"
    r"|\b\d+[a-z]?\s+[^,;:\n]+?\s+(?:street|road|avenue|lane|drive|square|way|st\.?|rd\.?)\b",
    re.IGNORECASE,
)
PALABRA_PROPIA = r"[A-ZÁÉÍÓÚÀÂÃÊÔÇÑÜ][^\W\d_]*(?:[-’'][^\W\d_]+)*"
GRUPO_PROPIO = rf"{PALABRA_PROPIA}(?:(?:\s+(?:de|del|do|da|dos|das|la|las|of|the|and))*\s+{PALABRA_PROPIA}){{0,5}}"
PORTAL = re.compile(rf"^{GRUPO_PROPIO}\s*,?\s+\d+[a-z]?\b(?=\s*(?:,|$))")
LOCAL = re.compile(
    r"^(?:hotel|museo|museum|museu|fundación|foundation|fundação|parque|park|ruta|"
    r"teatro|theatre|restaurante|restaurant|cafetería|cafeteria|mercado|galería)\b", re.I
)
NOMBRE_EXPLICITO = re.compile(r"^(?:nombre|nome|name|lugar|local)\s*:\s*(.+)$", re.I)
DIRECCION_EXPLICITA = re.compile(r"^(?:dirección|endereço|address|ubicación|location)\s*:\s*(.+)$", re.I)
NOMBRE_EN_FRASE = re.compile(
    rf"\b(?i:se llama|llamad[oa]|called|chamad[oa]|visitar|visitamos|visit|visited|conocer|conhecer|"
    rf"fuimos a|comimos en|cenamos en|desayunamos en|fomos a|we went to)\s+"
    rf"(?:(?:el|la|o|a|the)\s+)?({GRUPO_PROPIO})"
)
POSTAL = re.compile(r"^\d{4}(?:-\d{3}|\d)\s+(.+)$")
NOMBRES_HASHTAG = {"brunchelectronik": "Brunch Electronik"}
CIUDADES_HASHTAG = {
    "madrid": "Madrid", "barcelona": "Barcelona", "valencia": "Valencia",
    "sevilla": "Sevilla", "lisboa": "Lisboa", "lisbon": "Lisboa",
    "porto": "Porto", "london": "Londres", "londres": "Londres",
}
ACTIVIDADES = {"brunch", "desayuno", "comida", "cena", "rave", "senderismo", "ocio", "plan", "photobooth"}
PAISES_FRECUENTES = {"españa", "spain", "portugal", "reino unido", "united kingdom", "france", "francia"}


def segmentos(descripcion):
    texto = normalize("NFKC", descripcion or "")
    texto = re.sub(r"https?://\S+|#\w+|\(?@\w+\)?", "", texto)
    texto = "".join(c if c == "📍" or category(c) not in {"So", "Sk"} else "\n" for c in texto)
    for segmento in re.split(r"\n|(?=📍)|\s{2,}|[!?;]|(?<=\.)\s+|\s+[–—]\s+", texto):
        limpio = segmento.strip(" \t\ufe0f.,:–—")
        if limpio:
            yield limpio


def nombre_valido(texto):
    ambiguos = ACTIVIDADES | CIUDADES_HASHTAG.keys() | PAISES_FRECUENTES
    return texto and 1 <= len(texto.split()) <= 12 and texto.casefold() not in ambiguos


def extraer_lugar_y_direccion(descripcion):
    """Prioriza los nombres asociados a una dirección o a una mención explícita."""
    nombres = {}
    direcciones = {}

    def anotar_nombre(prioridad, candidato):
        nombres.setdefault(prioridad, {}).setdefault(candidato.casefold(), candidato)

    def anotar_direccion(candidata):
        candidata = candidata.strip(" ,.")
        direcciones.setdefault(candidata.casefold(), candidata)

    for segmento in segmentos(descripcion):
        marcador = segmento.startswith("📍")
        texto = segmento.removeprefix("📍").strip()
        texto = re.sub(r"^(?:d[oó]nde|where|onde)\s*[:?]?\s+", "", texto, flags=re.I)
        etiqueta_nombre = NOMBRE_EXPLICITO.fullmatch(texto)
        etiqueta_direccion = DIRECCION_EXPLICITA.fullmatch(texto)
        if etiqueta_nombre and nombre_valido(etiqueta_nombre[1]):
            anotar_nombre(0, etiqueta_nombre[1])
            continue

        cabecera, separador, resto = texto.partition(":")
        tramo = CALLE.search(texto)
        if tramo:
            anotar_direccion(texto[tramo.start():])
            candidato = texto[:tramo.start()].strip(" ,.:–—")
            if (not etiqueta_direccion and nombre_valido(candidato)
                    and (re.fullmatch(GRUPO_PROPIO, candidato) or LOCAL.match(candidato))):
                anotar_nombre(0, candidato)
        elif etiqueta_direccion:
            anotar_direccion(etiqueta_direccion[1])
        elif separador and PORTAL.match(resto.strip()) and re.fullmatch(GRUPO_PROPIO, cabecera):
            anotar_direccion(resto)
            if nombre_valido(cabecera):
                anotar_nombre(0, cabecera)
        elif PORTAL.match(texto) and not re.match(r"^(?:top|solo|parte|episodio|día)\b", texto, re.I):
            anotar_direccion(texto)
        else:
            inicial, _, acompanamiento = texto.partition(",")
            if LOCAL.match(inicial) and nombre_valido(inicial) and len(inicial.split()) >= 2:
                anotar_nombre(1, inicial)
            if re.fullmatch(GRUPO_PROPIO, inicial) and re.match(
                r"\s*(?:restaurante|restaurant|cafetería|cafeteria|hotel|museo)\b", acompanamiento, re.I
            ) and nombre_valido(inicial):
                anotar_nombre(1, inicial)
            frase = NOMBRE_EN_FRASE.search(texto)
            if frase and nombre_valido(frase[1]):
                anotar_nombre(2, frase[1])
            if marcador and re.fullmatch(GRUPO_PROPIO, texto) and nombre_valido(texto):
                anotar_nombre(3, texto)

    marcas = {NOMBRES_HASHTAG[tag] for tag in hashtags(descripcion) if tag in NOMBRES_HASHTAG}
    direccion = next(iter(direcciones.values())) if len(direcciones) == 1 else ""
    if not nombres and len(marcas) == 1:
        return marcas.pop(), direccion
    candidatos = nombres.get(min(nombres, default=-1), {})
    nombre = next(iter(candidatos.values())) if len(candidatos) == 1 else ""
    return nombre, direccion


def hashtags(descripcion):
    return re.findall(r"#(\w+)", (descripcion or "").casefold())


def extraer_ciudad(descripcion, direccion=""):
    descripcion = descripcion or ""
    explicita = re.search(r"^\s*(?:ciudad|cidade|city)[ \t]*:[ \t]*([^,;\n#]+)", descripcion, re.I | re.M)
    if explicita:
        return explicita[1].strip()
    for parte in direccion.split(",")[1:]:
        parte = parte.strip()
        postal = POSTAL.fullmatch(parte)
        if postal:
            return postal[1]
        if (re.fullmatch(GRUPO_PROPIO, parte) and not LOCAL.match(parte)
                and parte.casefold() not in PAISES_FRECUENTES):
            return parte
    contextual = re.search(
        rf"\b(?i:ciudad de|cidade de|city of|municipio de|municipality of)\s+({GRUPO_PROPIO})",
        descripcion
    )
    if contextual:
        return contextual[1]
    menciones = re.findall(r"\b(?:en|em|in|de|of)\s+([^\W\d_]+)\b", descripcion.casefold())
    ciudades = {CIUDADES_HASHTAG[k] for k in menciones if k in CIUDADES_HASHTAG}
    if len(ciudades) == 1:
        return ciudades.pop()
    ciudades = {CIUDADES_HASHTAG[tag] for tag in hashtags(descripcion) if tag in CIUDADES_HASHTAG}
    return ciudades.pop() if len(ciudades) == 1 else ""


def extraer_pista_ubicacion(descripcion):
    nombre, direccion = extraer_lugar_y_direccion(descripcion)
    return ", ".join(filter(None, (nombre, direccion))) or None


if __name__ == "__main__":
    url = "https://www.tiktok.com/@lara_mamaestra/video/7711448032939707680"
    descripcion = obtener_descripcion(url)
    nombre, direccion = extraer_lugar_y_direccion(descripcion)
    print(nombre, direccion, extraer_ciudad(descripcion, direccion), sep="\n")
