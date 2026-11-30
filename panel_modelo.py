"""Presenta la evaluación del modelo a partir del informe generado."""

import json

import plotly.graph_objects as go
from dash import dcc, html

from modelo_lugares import RUTA_EVALUACION


def porcentaje(valor):
    return f"{valor:.1%}".replace(".", ",")


def matriz_confusion(informe):
    categorias = informe["categorias"]
    matriz = informe["matriz_confusion"]
    figura = go.Figure(go.Heatmap(
        x=categorias, y=categorias, z=matriz, zmin=0,
        colorscale=[[0, "#f3f8f4"], [1, "#4d9471"]],
        showscale=False, texttemplate="%{z}",
        hovertemplate="Real: %{y}<br>Predicha: %{x}<br>Ejemplos: %{z}<extra></extra>",
    ))
    figura.update_xaxes(title="Categoría predicha", side="bottom", tickangle=-25, automargin=True)
    figura.update_yaxes(title="Categoría real", autorange="reversed", automargin=True)
    return figura.update_layout(
        height=375, margin={"l": 5, "r": 20, "t": 10, "b": 5},
        font={"family": "system-ui, sans-serif", "color": "#172b25"},
    )


def tabla_categoria(informe):
    filas = []
    for categoria in informe["categorias"]:
        metricas = informe["por_categoria"][categoria]
        filas.append(html.Tr([
            html.Th(categoria, scope="row"),
            html.Td(informe["distribucion"][categoria]),
            html.Td(informe["distribucion_entrenamiento_evaluacion"][categoria]),
            html.Td(int(metricas["support"])),
            *[html.Td(porcentaje(metricas[k])) for k in ("precision", "recall", "f1-score")],
        ]))
    return html.Table([
        html.Caption("Distribución y resultados por categoría"),
        html.Thead(html.Tr([
            html.Th(columna, scope="col") for columna in
            ("Categoría", "Total", "Entrenamiento", "Prueba", "Precisión", "Recall", "F1")
        ])),
        html.Tbody(filas),
    ], className="tabla-modelo")


def contenido_modelo(informe):
    macro = informe["macro"]
    metricas = [
        ("Exactitud (accuracy)", informe["accuracy"]),
        ("Precisión macro", macro["precision"]),
        ("Recall macro", macro["recall"]),
        ("F1 macro", macro["f1-score"]),
    ]
    return [
        html.P(informe["algoritmo"], className="algoritmo-modelo"),
        html.P(
            f"Evaluación: {informe['entrenamiento_evaluacion']} ejemplos de entrenamiento y "
            f"{informe['prueba']} de prueba. Modelo de la aplicación: "
            f"{informe['entrenamiento_final']} ejemplos. Semilla: {informe['semilla']}."
        ),
        html.P(
            "La evaluación usa textos sintéticos y calcula las métricas asignando una categoría "
            "a cada texto de prueba. El conjunto es pequeño. Estos resultados no miden el "
            "rendimiento con vídeos reales, donde la aplicación también puede dejar la categoría sin sugerir."
        ),
        html.Dl([
            html.Div([html.Dt(etiqueta), html.Dd(porcentaje(valor))]) for etiqueta, valor in metricas
        ], className="metricas-modelo"),
        html.Div(tabla_categoria(informe), className="desplazamiento-modelo"),
        html.H3("Matriz de confusión"),
        html.Div(dcc.Graph(figure=matriz_confusion(informe), responsive=True,
                           config={"displayModeBar": False}, className="matriz-modelo"),
                 className="desplazamiento-modelo"),
    ]


def panel_modelo():
    try:
        informe = json.loads(RUTA_EVALUACION.read_text(encoding="utf-8"))
        contenido = contenido_modelo(informe)
    except (OSError, ValueError, TypeError, KeyError):
        contenido = [html.P("La evaluación estará disponible después de ejecutar el entrenamiento.")]
    return html.Section([
        html.P("MapMyTok puede sugerir una categoría a partir de la descripción del TikTok. "
               "Puedes cambiarla antes de guardar."),
        html.Details([
            html.Summary("Ver detalles del modelo"),
            html.Div(contenido, className="contenido-modelo"),
        ]),
    ], className="panel-modelo")
