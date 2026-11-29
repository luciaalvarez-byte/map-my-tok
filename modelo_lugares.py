"""Entrada común del clasificador y ubicación de los artefactos generados."""

import re
from pathlib import Path

CARPETA_MODELO = Path(__file__).resolve().parent / "artefactos_ml"
RUTA_MODELO = CARPETA_MODELO / "clasificador.pkl"
RUTA_EVALUACION = CARPETA_MODELO / "evaluacion.json"


def texto_del_lugar(descripcion, nombre=""):
    descripcion = re.sub(r"https?://\S+|(?<!\w)@\w+", "", descripcion or "")
    return f"{descripcion.strip()}\n{(nombre or '').strip()}".strip()
