
from dash import Dash, html, dcc, Input, Output, State, no_update
import plotly.express as px
import pandas as pd
from requests import RequestException
from probar_tiktok import normalizar_url, obtener_descripcion
from procesar_texto import extraer_pista_ubicacion
from buscar_coordenadas import buscar_coordenadas, validar_coordenadas

app = Dash(__name__)

# Lugares de ejemplo para probar la aplicación
lugares = pd.DataFrame([
    {
        "nombre": "Chocolatería San Ginés",
        "latitud": 40.4167,
        "longitud": -3.7074,
        "categoria": "Cafeterías"
    },
    {
        "nombre": "Parque del Retiro",
        "latitud": 40.4153,
        "longitud": -3.6844,
        "categoria": "Naturaleza"
    },
    {
        "nombre": "Museo del Prado",
        "latitud": 40.4138,
        "longitud": -3.6921,
        "categoria": "Cultura"
    },
    {
        "nombre": "Hotel Claridge",
        "latitud": 40.4062862,
        "longitud": -3.6693722,
        "categoria": "Restaurantes"
    }
])

mapa = px.scatter_map(
    lugares,
    lat="latitud",
    lon="longitud",
    hover_name="nombre",
    color="categoria",
    zoom=12,
    center={"lat": 40.4168, "lon": -3.7038},
    map_style="carto-positron"
)


app.layout = html.Div([
    html.H1("MapMyTok"),
    html.P("Organiza tus lugares guardados de TikTok en un mapa interactivo."),

    html.H3("Añadir un lugar"),

    dcc.Input(
        id="url-tiktok",
        type="url",
        placeholder="Pega aquí la URL de TikTok",
        style={"width": "350px"}
    ),

    html.Button("Añadir lugar", id="boton-anadir"),
    html.Div(id="mensaje-url"),
    html.H3("Buscar ubicación del lugar"),

    dcc.Input(
        id="direccion-busqueda",
        type="text",
        placeholder="Ej. Hotel Claridge, Madrid",
        style={"width": "350px"}
    ),

    dcc.Input(id="ciudad", type="text", placeholder="Ciudad"),
    html.Button("Buscar ubicación", id="boton-buscar"),
    html.P(html.A("Datos de ubicación © OpenStreetMap", href="https://www.openstreetmap.org/copyright")),
    dcc.RadioItems(id="opciones-ubicacion"),
    html.P("También puedes introducir las coordenadas manualmente."),
    dcc.Input(id="latitud", type="number", placeholder="Latitud"),
    dcc.Input(id="longitud", type="number", placeholder="Longitud"),

    html.Div(id="resultado-busqueda"),
    dcc.Store(id="ubicacion-encontrada"),
    dcc.Store(id="lugares-confirmados", data=[]),
    html.Button("Confirmar ubicación", id="boton-confirmar"),
    html.Div(id="mensaje-confirmacion"),
    dcc.Graph(id="mapa-lugares", figure=mapa)
])


@app.callback(
    Output("mensaje-url", "children"),
    Output("direccion-busqueda", "value"),
    Input("boton-anadir", "n_clicks"),
    State("url-tiktok", "value"),
    prevent_initial_call=True
)

def comprobar_url(n_clicks, url):
    if not url:
        return "Introduce primero una URL de TikTok.", no_update

    url = normalizar_url(url)
    if not url:
        return "El enlace debe apuntar a un vídeo de TikTok.", no_update

    # Intentar obtener la descripción del vídeo
    descripcion = obtener_descripcion(url)

    
    if descripcion:

        # Buscar una posible ubicación en la descripción
        pista = extraer_pista_ubicacion(descripcion)

        return html.Div([
            html.H4("Descripción del vídeo:"),
            html.P(descripcion),

            html.H4("Posible ubicación:"),
            html.P(
                pista if pista
                else "Introduce el nombre del lugar y su ciudad."
            )
        ]), pista if pista else no_update

    else:
        return "No se ha podido obtener la descripción. Puedes introducir el nombre del lugar y su ciudad.", no_update


@app.callback(
    Output("resultado-busqueda", "children"),
    Output("ubicacion-encontrada", "data"),
    Output("opciones-ubicacion", "options"),
    Output("opciones-ubicacion", "value"),
    Input("boton-buscar", "n_clicks"),
    State("direccion-busqueda", "value"),
    State("ciudad", "value"),
    prevent_initial_call=True
)
def buscar_ubicacion(n_clicks, direccion, ciudad):
    if not (direccion or "").strip():
        return "Introduce el nombre o dirección del lugar y su ciudad.", [], [], None
    consulta = ", ".join(parte.strip() for parte in (direccion, ciudad) if parte and parte.strip())
    try:
        resultados = buscar_coordenadas(consulta)
    except (RequestException, ValueError, KeyError, TypeError):
        return "El servicio de ubicaciones no está disponible. Puedes introducir coordenadas.", [], [], None
    opciones = [{"label": lugar["nombre"], "value": i} for i, lugar in enumerate(resultados)]
    mensaje = "Selecciona una ubicación." if opciones else "Sin resultados. Introduce las coordenadas manualmente."
    return mensaje, resultados, opciones, None


@app.callback(
    Output("mensaje-confirmacion", "children"),
    Output("lugares-confirmados", "data"),
    Input("boton-confirmar", "n_clicks"),
    State("ubicacion-encontrada", "data"),
    State("opciones-ubicacion", "value"),
    State("latitud", "value"),
    State("longitud", "value"),
    State("direccion-busqueda", "value"),
    State("lugares-confirmados", "data"),
    prevent_initial_call=True
)
def confirmar_ubicacion(n_clicks, resultados, opcion, latitud, longitud, nombre, confirmados):
    if latitud is not None or longitud is not None:
        if not validar_coordenadas(latitud, longitud) or not (nombre or "").strip():
            return "Comprueba el nombre y las coordenadas manuales.", no_update
        ubicacion = {"nombre": nombre.strip(), "latitud": latitud, "longitud": longitud}
    elif resultados and opcion is not None and 0 <= opcion < len(resultados):
        ubicacion = resultados[opcion]
    else:
        return "Selecciona una ubicación o introduce sus coordenadas.", no_update
    return "Ubicación confirmada.", [*(confirmados or []), {**ubicacion, "categoria": "Sin categoría"}]


# Actualizar el mapa con los lugares confirmados
@app.callback(
    Output("mapa-lugares", "figure"),
    Input("lugares-confirmados", "data")
)
def actualizar_mapa(confirmados):

    # Empezar con los lugares de ejemplo
    lugares_mapa = lugares.copy()

    # Añadir los lugares confirmados por el usuario
    if confirmados:
        nuevos_lugares = pd.DataFrame(confirmados)

        lugares_mapa = pd.concat(
            [lugares_mapa, nuevos_lugares],
            ignore_index=True
        )

    # Evitar marcadores duplicados en las mismas coordenadas
    lugares_mapa = lugares_mapa.drop_duplicates(
        subset=["latitud", "longitud"]
    )

    # Crear el mapa actualizado
    mapa_actualizado = px.scatter_map(
        lugares_mapa,
        lat="latitud",
        lon="longitud",
        hover_name="nombre",
        color="categoria",
        zoom=12,
        center={"lat": 40.4168, "lon": -3.7038},
        map_style="carto-positron"
    )

    return mapa_actualizado

if __name__ == "__main__":
    app.run(debug=True)
