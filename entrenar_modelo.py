"""Entrena, evalúa y guarda el clasificador de categorías de MapMyTok."""

import csv
import json
import pickle
from collections import Counter
from pathlib import Path

from sklearn import __version__ as version_sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

from base_datos import CATEGORIAS
from modelo_lugares import CARPETA_MODELO, RUTA_EVALUACION, RUTA_MODELO, texto_del_lugar

RUTA_DATOS = Path(__file__).resolve().parent / "datos" / "lugares_etiquetados.csv"
SEMILLA = 42
ALGORITMO = "TF-IDF de palabras y pares de palabras + regresión logística"


def preparar_datos():
    with RUTA_DATOS.open(encoding="utf-8", newline="") as archivo:
        filas = list(csv.DictReader(archivo))
    textos = [texto_del_lugar(fila["descripcion"], fila["nombre"]) for fila in filas]
    etiquetas = [fila["categoria"] for fila in filas]
    distribucion = Counter(etiquetas)
    if set(distribucion) != set(CATEGORIAS) or min(distribucion.values()) < 5:
        raise ValueError("El CSV debe tener al menos cinco ejemplos por categoría.")
    if not all(textos) or len(set(texto.casefold() for texto in textos)) != len(textos):
        raise ValueError("El CSV contiene ejemplos vacíos o duplicados.")
    return textos, etiquetas, Counter(fila["origen"] for fila in filas)


def crear_pipeline():
    return make_pipeline(
        TfidfVectorizer(strip_accents="unicode", ngram_range=(1, 2), sublinear_tf=True),
        LogisticRegression(C=4.0, max_iter=1000, random_state=SEMILLA),
    )


def entrenar_y_evaluar():
    textos, etiquetas, origenes = preparar_datos()
    x_entrena, x_prueba, y_entrena, y_prueba = train_test_split(
        textos, etiquetas, test_size=0.2, stratify=etiquetas, random_state=SEMILLA
    )
    pipeline = crear_pipeline()
    pipeline.fit(x_entrena, y_entrena)
    predicciones = pipeline.predict(x_prueba)
    informe = classification_report(
        y_prueba, predicciones, labels=list(CATEGORIAS), output_dict=True, zero_division=0
    )
    resultados = {
        "algoritmo": ALGORITMO,
        "scikit_learn": version_sklearn,
        "semilla": SEMILLA,
        "categorias": CATEGORIAS,
        "origenes": origenes,
        "total": len(textos),
        "entrenamiento_evaluacion": len(x_entrena),
        "prueba": len(x_prueba),
        "entrenamiento_final": len(textos),
        "distribucion": dict(Counter(etiquetas)),
        "distribucion_entrenamiento_evaluacion": dict(Counter(y_entrena)),
        "accuracy": accuracy_score(y_prueba, predicciones),
        "macro": informe["macro avg"],
        "por_categoria": {categoria: informe[categoria] for categoria in CATEGORIAS},
        "matriz_confusion": confusion_matrix(
            y_prueba, predicciones, labels=list(CATEGORIAS)
        ).tolist(),
    }

    # El modelo de la app aprovecha todos los ejemplos una vez cerrada la evaluación.
    pipeline.fit(textos, etiquetas)
    CARPETA_MODELO.mkdir(exist_ok=True)
    with RUTA_MODELO.open("wb") as archivo:
        pickle.dump(pipeline, archivo)
    RUTA_EVALUACION.write_text(json.dumps(resultados, ensure_ascii=False, indent=2) + "\n",
                              encoding="utf-8")
    return resultados


if __name__ == "__main__":
    print(json.dumps(entrenar_y_evaluar(), ensure_ascii=False, indent=2))
