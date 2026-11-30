"""Carga del clasificador entrenado y preparación del texto."""

import logging
import pickle
import re
from functools import cache
from pathlib import Path

from base_datos import CATEGORIAS

CARPETA_MODELO = Path(__file__).resolve().parent / "artefactos_ml"
RUTA_MODELO = CARPETA_MODELO / "clasificador.pkl"
RUTA_EVALUACION = CARPETA_MODELO / "evaluacion.json"
logger = logging.getLogger(__name__)


def texto_del_lugar(descripcion, nombre=""):
    descripcion = re.sub(r"https?://\S+|(?<!\w)@\w+", "", descripcion or "")
    return f"{descripcion.strip()}\n{(nombre or '').strip()}".strip()


@cache
def cargar_modelo():
    """Carga una vez por proceso el archivo generado por el script del proyecto."""
    try:
        with RUTA_MODELO.open("rb") as archivo:
            return pickle.load(archivo)
    except FileNotFoundError:
        return None
    except Exception:
        logger.exception("No se pudo cargar el clasificador de lugares.")
        return None


def sugerir_categoria(descripcion, nombre=""):
    """Devuelve la mejor categoría y si su puntuación debe marcarse como baja."""
    if len(re.findall(r"[^\W\d_]{2,}", texto_del_lugar(descripcion))) < 4:
        return None
    modelo = cargar_modelo()
    if modelo is None:
        return None
    try:
        texto = [texto_del_lugar(descripcion, nombre)]
        variables = modelo[0].transform(texto)
        if variables.nnz < 2:
            return None
        puntuaciones = modelo[1].predict_proba(variables)[0]
        mejor = int(puntuaciones.argmax())
        categoria = modelo.classes_[mejor]
        # El umbral solo cambia el aviso. La puntuación no estima el acierto en producción.
        if categoria in CATEGORIAS:
            return str(categoria), puntuaciones[mejor] < 0.28
    except Exception:
        logger.exception("No se pudo predecir la categoría del lugar.")
    return None
